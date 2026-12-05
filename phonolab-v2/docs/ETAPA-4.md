# Etapa 4 — Pipeline GPU: fluxuri CUDA, memorie pinned, dublă bufferizare (2.4.0)

**Pe GPU nu a rulat nimic: mediul de dezvoltare nu are placă video.** Traseele CUDA sunt verificate cu un simulator (secțiunea 3.1), care verifică logica, nu placa. Debitul real se măsoară pe M1000M cu `phonolab doctor` (secțiunea 6). Pe CPU, aceeași structură de pipeline a fost măsurată și dă rezultate identice bit cu bit.

> **Actualizare 2.6.2 (secțiunea 7):** pipeline-ul a rulat pe Quadro M1000M la utilizator. Pe CuPy real, `Event.query()` nu există și a fost înlocuit cu `done`. Copia device→host bloca gazda și se face acum cu `blocking=False`. Simulatorul a fost aliniat la API-ul CuPy.

## 1. Ce lipsea sau era greșit

| Traseu | Înainte (2.3.0) | Efect |
|---|---|---|
| FFT de cercetare pe GPU, nerezident (`FFTBackend.rfft`) | Pe fiecare lot: copiere sincronă din memorie paginabilă, FFT, copiere sincronă înapoi, apoi lotul următor | GPU-ul stătea în timp ce CPU-ul construia cadrele, iar CPU-ul stătea în timpul transferurilor. Fără suprapunere și fără memorie pinned. |
| FFT de cercetare pe CPU | Construirea cadrelor și FFT-ul alternau pe un singur fir | Nicio suprapunere |
| Citirea înregistrărilor (cercetare, predicție, antrenare comună) | Fișierul k+1 se decoda și se resampla abia după analiza lui k | GPU-ul (sau CPU-ul) aștepta decodarea |
| Antrenare comună, intrări PCM directe | Fiecare înregistrare TRAIN era decodată și resamplată **de două ori** | Muncă duplicată |
| `invariance_report` (etapa 2) | Măștile booleene erau recalculate pentru fiecare vorbitor × clasă × permutare | ~10% din timpul unei cercetări clasice pe corpusul sintetic |
| `StreamedRFFT.finish` (găsit de testele noi, înainte de livrare) | Aștepta evenimentul curent al slotului, nu pe cel al lansării proprii | Dacă slotul era relansat înainte de `finish`, rezultatul putea fi citit dintr-o copie ulterioară. Bucla actuală nu ajunge în această ordine, dar defectul era latent. Corectat. |

## 2. Ce s-a schimbat

**`phonolab/pipeline.py`** (nou):

- **`Prefetcher`:** produce în fundal, pe un fir, până la `depth` elemente înainte. Ordinea se păstrează, o excepție apare la poziția elementului care a produs-o, iar oprirea anticipată anulează munca neîncepută.
- **`pipelined_batches`:** buclă de loturi în trei etape.
  - Gazda pregătește lotul k+1 cât timp lotul k e în lucru.
  - Rezultatele se scriu strict în ordine, doar când sunt complete.
  - La lipsă de memorie: pipeline-ul se golește, lotul se înjumătățește, iar lucrul se reia de la primul rând nescris, exact ca `retry_batches`.
  - Fără erori, intervalele sunt identice cu bucla secvențială.
- **`StreamedRFFT` (CUDA):** pe fiecare placă, două sloturi. Fiecare slot are:
  - un buffer pinned de intrare și unul de ieșire;
  - un flux CUDA non-blocking;
  - un eveniment de terminare.
  
  Copierea host→device, cuFFT și copierea device→host ale unui slot rulează pe fluxul lui, cât timp CPU-ul umple celălalt slot. Un slot e rescris doar după ce evenimentul lui s-a terminat (`stream_slot_waits` numără așteptările reale). Cu mai multe plăci, loturile se distribuie pe rând.
- **`ThreadOverlap` (CPU):** FFT-ul lotului k rulează pe un fir de lucru (pocketfft eliberează GIL-ul), cât timp firul principal construiește cadrele lotului k+1. Se activează doar dacă procesul are cel puțin 2 CPU-uri.

**`SpectralEngine`:**

- Calculul nerezident folosește `pipelined_batches` cu etapa potrivită (fluxuri CUDA sau fir CPU).
- Bugetul de memorie e împărțit între loturile aflate simultan în lucru: limita configurată nu crește.
- Traseul rezident (date deja pe GPU) și varianta FFT glisantă rămân secvențiale.

**Cercetarea:** înregistrările se decodează și se resamplează în avans, pentru cercetare, extragerea intrărilor, antrenarea comună și predicție. Antrenarea comună refolosește înregistrarea deja decodată pentru cadrele PCM directe.

**Comutatorul `--overlap auto|off`** există la toate comenzile cu opțiuni hardware (implicit `auto`), plus variabila de mediu `PHONOLAB_PIPELINE`. Rezultatele sunt identice în ambele moduri. Jurnalul raportează `profile_last_run.pipeline` (`mode`, `prefetched_records`), iar statisticile spectrale includ `pipelined_batches`, `stream_launches`, `stream_slot_waits` și `pinned_upload_bytes`.

**`invariance_report`:** indicii rândurilor fiecărei clase se calculează o singură dată pe apel. Centroizii mediază aceleași rânduri, în aceeași ordine, deci rapoartele sunt identice.

**`phonolab doctor`:**

- Pe GPU, verificarea nouă `cupy_streamed_fft_pipeline` compară pipeline-ul cu varianta secvențială: egalitate exactă, timp și accelerare.
- Pe CPU, raportul conține mereu `cpu_fft_pipeline`, ca referință.

**Antrenarea comună (PyTorch), analizată și lăsată neschimbată:**

- Bucla pe micro-loturi nu are niciun punct de sincronizare CPU–GPU până la valoarea finală a lotului. Cât GPU-ul calculează micro-lotul k, CPU-ul adună rândurile lui k+1 și lansează copia lor asincronă pe fluxul separat (bufferul pinned dublu, corectat în etapa 3).
- Singura parte nesuprapusă este primul micro-lot al fiecărei actualizări. Câștigul estimat al unei preîncărcări peste actualizări este de câteva procente, nemăsurabil fără placă, deci nu am scris-o.

## 3. Verificare și măsurători

### 3.1 Simulatorul CUDA (`tests/fake_cuda.py`)

Simulatorul înlocuiește CuPy:

- Copierile și FFT-urile intră în coada fluxului lor și rulează abia când codul așteaptă evenimentul.
- O copiere host→device citește bufferul pinned în momentul execuției, nu al lansării.
- O sincronizare lipsă sau plasată greșit produce coeficienți greșiți.

Testele arată:

- FFT-ul în pipeline (Float64 și Float32), pe o placă și pe două, e identic cu varianta secvențială și cu CPU-ul.
- Cu un eveniment care nu așteaptă, testul detectează rezultatele greșite (testul e sensibil).
- La lipsă de memorie în flux, lotul se înjumătățește și toate rândurile rămân, o singură dată.
- Un slot e rescris doar după terminarea copiei lui. Acest test a găsit defectul din `finish`.

### 3.2 Egalitate

| Comparație | Rezultat |
|---|---|
| Spectre CPU, pipeline `off` vs `auto` (ferestre 256–2048, salt 1–16) | identice bit cu bit |
| Spectre CUDA simulate, secvențial vs pipeline vs CPU | identice bit cu bit |
| Cercetare clasică și comună (fișiere de 3 s la 48 kHz, resamplate la 16 kHz): 2.3.0 vs 2.4.0 `auto` vs 2.4.0 `off` | statusuri, scoruri, pierderi și rapoarte de invarianță identice |
| Teste CLI: cercetare clasică și comună, `--overlap off` vs `auto` | identice, inclusiv formule cu scor și pierderi de antrenare |
| `invariance_report` 2.3.0 vs 2.4.0, 30 de probleme aleatoare | rapoarte JSON identice |

### 3.3 Timp (CPU, 4 nuclee, un fir FFT)

| Măsurătoare | 2.3.0 / `off` | 2.4.0 `auto` |
|---|---:|---:|
| STFT 4 s, fereastră 512, salt 16 (4000 de cadre) | 0,037 s | 0,022 s (−41%) |
| STFT 4 s, fereastră 512, salt 1 (64 000 de cadre) | 0,361 s | 0,272 s (−25%) |
| STFT 4 s, fereastră 2048, salt 16 | 0,095 s | 0,068 s (−28%) |
| `doctor`, referință CPU (32 000 de cadre, 512) | 0,173 s | 0,141 s (1,22×) |
| `invariance_report`, 30 de probleme | 3,25 s | 1,83 s (1,78×) |
| Cercetare clasică cap-coadă, fișiere de 3 s, mediana a 3 rulări | 7,56 s (2.3.0); 7,12 s (`off`) | 7,31 s |
| Cercetare comună cap-coadă, mediana a 3 rulări | 7,80 s (2.3.0); 7,40 s (`off`) | 7,42 s |

Pe acest corpus, cercetarea cap-coadă e dominată de validare (Python pe CPU). Extragerea intrărilor reprezintă ~7% din timp, iar fiecare înregistrare are un singur lot FFT. Suprapunerea nu se vede în timpul total; diferențele dintre rulări sunt în limita zgomotului. Câștigul măsurabil apare acolo unde FFT-ul are multe loturi (salt mic, fișiere lungi). Pe GPU, unde transferurile sincrone și decodarea erau timp mort pentru placă, efectul poate fi mai mare, dar **nu a fost măsurat**.

## 4. Teste noi

**`tests/test_pipeline_overlap.py`** (14 teste):

- preîncărcarea: ordine, lucru în avans, excepții la poziția corectă, oprire anticipată;
- bucla în pipeline: echivalentă cu cea secvențială și la lipsă de memorie;
- FFT CUDA în pipeline: Float64 și Float32, două plăci, lipsă de memorie, sloturi, sensibilitatea testului;
- egalitate pe CPU;
- cercetare clasică și comună identică între `off` și `auto`;
- `doctor` pe dispozitivul simulat.

`tests/fake_cuda.py` conține simulatorul.

Suita completă: 181 de teste trecute, 3 omise (CUDA, fără GPU).

## 5. Limitări

- **Nimic nu a rulat pe GPU.** Neverificate: accelerarea reală a fluxurilor, lățimea de bandă pinned, concurența copiere/calcul pe M1000M (numărul motoarelor de copiere apare în inventar ca `async_engine_count`) și comportamentul driverului Windows (WDDM grupează lansările, ceea ce poate reduce suprapunerea).
- Pe GPU, cadrele sunt construite în NumPy și copiate apoi în bufferul pinned: o copiere suplimentară pe host, mică față de transfer.
- Traseul rezident (audio deja pe GPU) rămâne secvențial pe fluxul implicit: nu are transferuri de suprapus, doar încărcarea audio (sub 1 MB pe înregistrare).
- Antrenarea comună: primul micro-lot al fiecărei actualizări nu se suprapune (secțiunea 2).
- Preîncărcarea ține în memorie cel mult 2 înregistrări decodate în plus.
- Pe CPU, pipeline-ul folosește un fir în plus (FFT) și unul pentru decodare. Cu `--workers` mare, firele pot concura; `--overlap off` revine la execuția secvențială.

## 6. Comenzi PowerShell

```powershell
Expand-Archive .\phonolab-v2.4.0-etapa4.zip -DestinationPath . -Force
cd .\phonolab-v2
python -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip install -e .
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cu126
& $py -m pip install cupy-cuda12x
New-Item -ItemType Directory -Force runs | Out-Null
# Testele etapei 4 și toată suita
& $py -m pytest -q tests/test_pipeline_overlap.py
& $py -m pytest -q
# Pe M1000M: verificări și măsurători, inclusiv FFT secvențial vs pipeline (cupy_streamed_fft_pipeline)
& $py -m phonolab doctor --output runs/doctor-etapa4.json
# Aceeași cercetare cu și fără pipeline (rezultate identice, timp comparat)
& $py -m phonolab synth --output runs/synth16 --speakers 16 --repeats 2 --sample-rate 16000
Measure-Command { & $py -m phonolab discover --dataset runs/synth16 --results runs/e4-off --device cuda:0 --overlap off --windows 64,128 --properties amplitude,phase --flows fast --depth 1 --experiments 12 --batch-size 6 --quiet }
Measure-Command { & $py -m phonolab discover --dataset runs/synth16 --results runs/e4-auto --device cuda:0 --overlap auto --windows 64,128 --properties amplitude,phase --flows fast --depth 1 --experiments 12 --batch-size 6 --quiet }
# Pe CPU, aceeași comparație
Measure-Command { & $py -m phonolab discover --dataset runs/synth16 --results runs/e4-cpu-off --device cpu --overlap off --windows 64,128 --properties amplitude,phase --flows fast --depth 1 --experiments 12 --batch-size 6 --quiet }
Measure-Command { & $py -m phonolab discover --dataset runs/synth16 --results runs/e4-cpu-auto --device cpu --overlap auto --windows 64,128 --properties amplitude,phase --flows fast --depth 1 --experiments 12 --batch-size 6 --quiet }
```

## 7. Măsurători reale pe Quadro M1000M (actualizare 2.6.2)

Rulat de utilizator pe 2.6.1 cu corecția locală `slot["done"].query()` → `slot["done"].done`; nu a fost reprodus în mediul de dezvoltare.

| `cupy_streamed_fft_pipeline` | Valoare |
|---|---|
| `doctor` | 9/9 verificări trecute, `passed=true` |
| Cadre / loturi | 32.000 / 125 |
| Secvențial / pipeline | 0,3492427 s / 0,2858285 s |
| Accelerare | 1,22186× |
| Identic cu secvențialul | `true` |
| `stream_slot_waits` | 0 |

Cele 0 așteptări de slot se explicau prin copia D2H blocantă: `launch` revenea abia după terminarea lotului său. Din 2.6.2 copia nu mai blochează; accelerarea nouă pe placă nu a fost măsurată. Simulatorul nou detectează ambele defecte ale versiunii 2.6.1. [Remediere 2.6.2](REMEDIERE-2.6.2.md)
