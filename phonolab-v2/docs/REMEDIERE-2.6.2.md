# Remediere 2.6.2 — CuPy pe hardware real, transfer D2H, precizie adaptivă, UTF-8, tablouri read-only, cercetarea pe GPU

Partea a treia (auditul și remedierea optimizatorului adaptiv) este documentată separat: [REMEDIERE-2.6.2-OPTIMIZATOR](REMEDIERE-2.6.2-OPTIMIZATOR.md).

Arhiva cumulativă 2.6.2 are două părți:
- secțiunile 0–6: prima parte (CuPy, D2H, precizie, UTF-8, read-only);
- secțiunea 7: a doua parte, cu cele două defecte găsite de utilizator în cercetarea pe Quadro M1000M și auditul erorilor software față de respingerile matematice.

## 0. Ce a rulat și unde

- **Pe Quadro M1000M (CC 5.0), rulat de utilizator:** `phonolab doctor` pe versiunea 2.6.1, cu corecția locală `slot["done"].query()` → `slot["done"].done` în `phonolab/pipeline.py`. Valorile din secțiunea 1 sunt cele raportate de utilizator. Nu au fost reproduse în mediul de dezvoltare, care nu are GPU.
- **În mediul de dezvoltare (CPU, fără GPU):**
  - toate corecțiile, testele și comparațiile înainte/după;
  - traseele CUDA, verificate cu simulatorul `tests/fake_cuda.py`. Simulatorul verifică logica de sincronizare, nu placa.
- **Versiunea 2.6.2 nu a rulat încă pe M1000M.** Efectul transferului D2H neblocant asupra timpului pe placă nu este măsurat.

## 1. Măsurătorile reale pe Quadro M1000M (raportate de utilizator)

Cod: 2.6.1 cu corecția `.done`. Fișier: [m1000m-raportat-utilizator.json](rezultate-2.1/remediere-2.6.2/m1000m-raportat-utilizator.json).

| Mărime | Valoare |
|---|---|
| `phonolab doctor` | 9/9 verificări trecute, `passed=true` |
| Cadre FFT (`cupy_streamed_fft_pipeline`) | 32.000 |
| Loturi în pipeline | 125 |
| Secvențial (cel mai bun din 3) | 0,3492427 s |
| Pipeline (cel mai bun din 3) | 0,2858285 s |
| Accelerare | 1,22186× |
| Identitate numerică pipeline vs secvențial | `true` (egalitate exactă) |
| `stream_slot_waits` | 0 |

**Interpretare.** `stream_slot_waits = 0` nu înseamnă că suprapunerea era perfectă. În 2.6.1, copia device→host se lansa cu `ndarray.get(stream=..., out=...)` fără `blocking=False`. În CuPy, `get` blochează implicit gazda până la terminarea copiei. Deci fiecare `launch` aștepta propriul lot (H2D, cuFFT, D2H) înainte să revină. Când un slot era refolosit, evenimentul lui era deja terminat, de unde cele 0 așteptări. Câștigul de 1,22× provenea doar din restul suprapunerii: construirea cadrelor lotului următor după revenirea din `launch`, plus lansarea asincronă H2D/cuFFT.

## 2. Defecte și corecții

### 2.1 Evenimentul CuPy (confirmat pe hardware real)

- **Cauza.** `cupy.cuda.Event` expune terminarea prin proprietatea `done`. Nu are metoda `query()`, care există numai la `torch.cuda.Event`. Pe CuPy real, `StreamedRFFT.launch` cădea cu `AttributeError` la prima refolosire a unui slot. Simulatorul vechi avea `query()` și nu putea detecta asta.
- **Corecția permanentă.**
  - `pipeline.event_done(event)` citește `done` la CuPy și `query()` la PyTorch. Un obiect fără niciuna dintre ele produce `TypeError`.
  - Se folosește în `StreamedRFFT.launch` și în buffer-ul pinned al antrenării comune (`_RowStore.fetch`, evenimente PyTorch).
  - Rezultatul este cel verificat de utilizator pe M1000M (`.done`), iar calea PyTorch rămâne neschimbată.

### 2.2 Transferul device→host blocant

- **Cauza.** Este descrisă în secțiunea 1: copia D2H în buffer-ul pinned bloca gazda la fiecare `launch`.
- **Corecția.** `pipeline.async_download` lansează copia cu `ndarray.get(stream=..., out=..., blocking=False)`.
  - Dacă versiunea CuPy nu cunoaște argumentul `blocking` (`TypeError` care îl numește), revine o singură dată la copia blocantă. Rezultatul rămâne corect, doar fără suprapunere, iar alegerea se reține per instanță.
  - Orice alt `TypeError` se propagă.
- **Siguranța sincronizării.** Evenimentul slotului se înregistrează după copia D2H. `finish` îl așteaptă înainte de a citi `host_out`, iar un slot e rescris doar după evenimentul lui. Valorile sunt deci aceleași. Simulatorul verifică acest lucru: o copie citită înainte de terminare dă coeficienți greșiți.
- **Contoare noi.**
  - `async_downloads` și `blocking_downloads` apar în statisticile spectrale.
  - `doctor` le raportează în `cupy_streamed_fft_pipeline`.
  - Cu 2.6.2 pe M1000M, `async_downloads` ar trebui să fie 125 (câte unul pe lot) și `blocking_downloads` 0. `stream_slot_waits` poate deveni pozitiv, ceea ce e corect, pentru că gazda poate acum să ajungă din urmă dispozitivul.

### 2.3 Precizia adaptivă (`precision="auto"`, folosită automat pe M1000M)

Pe plăcile cu FP64 lent, `hardware_profile="auto"` transformă o cerere Float64 în `precision="auto"`. Float32 trebuia acceptat numai după comparația cu Float64 pe un lot-sondă.

- **Defect 1: sonda era vacuă la configurația implicită.**
  - Cu `warm_start=False` (implicit), decizia pornește de la $W=0$, $b=0$. Toate logiturile sunt 0 în ambele precizii, deci diferența măsurată era **exact 0**, oricât de mult difereau trăsăturile.
  - Float32 era astfel acceptat fără nicio verificare reală.
  - Măsurat înainte de corecție, pe 3 seed-uri: `max_logit_difference = 0.0` la toate rulările fără warm start ([precision_before.json](rezultate-2.1/remediere-2.6.2/precision_before.json)).
- **Corecția.** Sonda (`_precision_probe`) compară și trăsăturile standardizate $z=(f-\mu)/\sigma$, adică exact intrarea deciziei. Logiturile sunt $zW+b$ (plus $(z\odot z)Q$), deci eroarea lor Float32 e mărginită prin cea a lui $z$ pentru orice coeficienți ulteriori.
  - Același criteriu relativ se aplică ambelor mărimi: $\max|a_{64}-a_{32}| \le \tau\,\max(1,\max|a_{64}|)$.
  - Se cer în plus valori finite.
  - **Toleranța nu s-a schimbat:** $\tau$ = `precision_tolerance` = 10⁻⁴.
  - Raportul conține:
    - `max_standardized_feature_difference`, `standardized_feature_scale`;
    - `max_logit_difference`, `logit_scale`;
    - `logit_check_informative`, care e `false` când logiturile nu depind de rânduri;
    - `argmax_agreement`, `finite`, `rows`.
- **Defect 2: decizia se lua o singură dată, la punctul de start.** Antrenarea mută AST-ul, legile spectrale și decizia, iar abaterea Float32 nu era reverificată.
  - Corecție: `_finish` repetă sonda pe starea selectată (`selected_state_check`).
  - Dacă reverificarea eșuează sub `auto`, evaluarea finală a acelui membru rulează în Float64: reprezentarea, obiectivul, invarianța și diagnosticele (`final_evaluation: "float64"`).
  - Apoi motorul revine la Float32, ca ceilalți membri să nu fie afectați.
  - Coeficienții rezultați sunt aceiași, iar modelul exportat folosește oricum Float64.
- **Defect 3: Float32 explicit era raportat ca verificat.**
  - Cu `precision="float32"`, raportul punea `accepted=true` chiar dacă sonda eșua.
  - Acum `accepted` arată rezultatul real, iar `forced=true` marchează o cerere explicită care nu a trecut sonda (și la reverificarea finală).
- **Efect măsurat:**
  - Pe specimenele din teste, sonda nouă acceptă Float32 la fel ca înainte: diferența trăsăturilor e 1,26·10⁻⁶ la start și ≤ 3,2·10⁻⁵ la starea selectată, sub 10⁻⁴·scara.
  - Antrenările sunt identice bit cu bit cu 2.6.1: 6/6 rulări, aceleași pierderi și ponderi.
  - Pe date unde Float32 nu trece, `auto` alege acum Float64, mai lent pe M1000M, dar corect. Înainte ar fi ales Float32 fără verificare.

### 2.4 UTF-8

- **Cauza.**
  - CLI-ul scrie JSON cu `ensure_ascii=False`, astfel încât etichetele IPA și diacriticele apar ca text.
  - Pe Windows, un stdout redirecționat sau într-un pipe folosește pagina de cod ANSI. Pagina cp1252 nu conține `ə`, `ș`, `ț` sau `ă`.
  - Simulat cu `PYTHONIOENCODING=cp1252`: `UnicodeEncodeError: 'charmap' codec can't encode character 'ə'`. Mesajele de eroare românești de pe stderr aveau aceeași problemă.
- **Corecția.**
  - `cli.utf8_streams()`, apelat la începutul lui `cli.main`, reconfigurează stdout și stderr la UTF-8 când nu sunt deja UTF-8. Fluxurile fără `reconfigure` rămân neschimbate.
  - `_print` citește `sys.stdout` la apel, nu la importul modulului.
  - `nvidia-smi` se citește cu `encoding="utf-8", errors="replace"`, nu cu pagina de cod locală.
  - Scripturile de rezultate din `docs/rezultate-2.1/` deschid fișierele JSON cu `encoding="utf-8"`.
  - În pachet, toate celelalte citiri și scrieri de text aveau deja codificare explicită (verificat prin căutare).
- **Notă pentru PowerShell 5.1.** Ieșirea este acum UTF-8. Pentru afișare corectă într-un pipe PowerShell, setați `[Console]::OutputEncoding = [Text.UTF8Encoding]::new()` (comenzile din secțiunea 6). Redirecționarea în fișier păstrează octeții UTF-8.

### 2.5 Tablouri NumPy read-only

- **Verificat dinamic.** Toate punctele de intrare numerice publice au primit intrări read-only ([readonly_probe.py](rezultate-2.1/remediere-2.6.2/readonly_probe.py)), iar avertismentul PyTorch „array is not writable” a fost tratat ca eroare. Pe CPU, toate 19 cazurile trec ([readonly_after.log](rezultate-2.1/remediere-2.6.2/readonly_after.log)):
  - STFT batched/sliding/auto cu și fără pipeline, Float32, poziții read-only;
  - FFT complet și inversă;
  - `fit_model` liniar și pătratic, invarianță;
  - antrenarea comună cu PCM, coeficienți și ponderi read-only, Float32;
  - recunoaștere offline și în flux, PCM din `np.frombuffer`.
- **Defectul găsit, pe calea CUDA rezidentă.** `_RowStore._to_tensor` făcea `torch.as_tensor` direct pe tablouri read-only:
  - `np.memmap(mode="r")` din `SpillPool`;
  - coeficienții `SpectralTensor.to_host`, marcați read-only.

  PyTorch emite atunci avertismentul de memorie nescriibilă (comportament nedefinit la scriere). Pentru tablouri ne-contigue, `ascontiguousarray` copia întregul tablou deodată.
- **Corecția.** Tablourile read-only sau ne-contigue se copiază pe dispozitiv în blocuri scriibile de cel mult 64 MiB pe gazdă. Nu se creează niciun alias și niciun avertisment, iar valorile și tipul sunt identice cu calea veche (testat Float64/Float32, real/complex, transpus, scalar, memmap). Tablourile scriibile și contigue folosesc calea veche, neschimbată.

## 3. Simulatorul CUDA actualizat (`tests/fake_cuda.py`)

- `Event` are forma CuPy: proprietatea `done`, fără `query()`. Un apel `query()` dă `AttributeError`, ca pe M1000M.
- `TorchEvent` are forma PyTorch, cu `query()`.
- `ndarray.get(stream, order, out, blocking=True)` blochează gazda implicit, ca în CuPy, și nu blochează cu `blocking=False`.
- `make(legacy_get=True)` modelează o versiune CuPy fără argumentul `blocking`.

Aplicat pe trei variante ale `pipeline.py` ([simulator-variante.log](rezultate-2.1/remediere-2.6.2/simulator-variante.log)):

| Variantă | Rezultat în simulatorul nou |
|---|---|
| 2.6.1 (`query()`) | 9 teste eșuate, `AttributeError: 'Event' object has no attribute 'query'`, același defect ca pe placă |
| corecția utilizatorului (`.done`, `get` blocant) | `launch` revine cu evenimentul deja terminat; testul de slot și testul de sensibilitate eșuează (D2H blocant detectat) |
| 2.6.2 | 15/15 teste trecute |

## 4. Verificare

- **Teste.**
  - Suita completă: **236 trecute, 3 omise** (CUDA real, fără GPU). Înainte: 224 trecute.
  - pyflakes: fără avertismente.
  - Teste noi:
    - `tests/test_hardware_remediation.py`, 10 teste: precizie, read-only, UTF-8;
    - `tests/test_pipeline_overlap.py`: ambele API-uri de eveniment, căderea pe `get` blocant, contoarele `doctor`;
    - testele existente ale simulatorului, adaptate la API-ul CuPy.
- **Teste noi rulate pe codul 2.6.1.** 8 din 10 testele din `test_hardware_remediation.py` eșuează. Celelalte 2 sunt teste de gardă pe căi deja corecte pe CPU: antrenarea comună cu intrări read-only și cazul Float32 al conversiei, unde PyTorch emite avertismentul o singură dată pe proces.
- **Înainte/după pe CPU** ([before.json](rezultate-2.1/remediere-2.6.2/before.json), [after.json](rezultate-2.1/remediere-2.6.2/after.json)):

| Verificare | 2.6.1 | 2.6.2 |
|---|---|---|
| Cercetare clasică (12 formule), jurnal | — | identic |
| Cercetare comună (8 rezultate, cu verificarea gradientului), jurnal | — | identic |
| Antrenare comună Float64: pierdere, ponderi | — | identice bit cu bit |
| Antrenare comună `auto`: precizie aleasă | float32 (sondă vacuă) | float32 (sondă reală, trecută) |
| Antrenare comună `auto`: pierdere, ponderi | — | identice bit cu bit |
| FFT CPU 32.000 cadre, pipeline vs secvențial | identic | identic |

- **Timp** (mediana a 7 rulări, de 2 ori; [timing_*.json](rezultate-2.1/remediere-2.6.2/)):
  - antrenare comună Float64: 0,260/0,285 s înainte, 0,321/0,254 s după;
  - `auto`: 0,303/0,279 s înainte, 0,309/0,266 s după;
  - pipeline FFT CPU: accelerare 1,17/1,19× înainte, 1,34/1,15× după.

  Diferențele sunt în zgomotul măsurării: calea Float64 nu execută cod nou. Sonda `auto` adaugă două reconstrucții ale depozitului de rânduri și o evaluare pe lotul-sondă la final.

### 4.1 Rezultate care lipseau din arhive

Regula `*.log` din `.gitignore` excludea jurnalele de măsurători din `docs/rezultate-2.1/`. 20 de jurnale, din etapele 2, 4, 5, 6 și din remedierea 2.6.1, existau doar în mediul de dezvoltare și lipseau din arhivele livrate, deși documentele le citau. Au fost adăugate neschimbate. O excepție nouă în `.gitignore` le include de acum înainte.

## 5. Ce rămâne neverificat

- **2.6.2 pe M1000M.** Neverificate: accelerarea cu D2H neblocant, valorile `async_downloads`/`stream_slot_waits` și decizia de precizie `auto` pe datele utilizatorului. `doctor` raportează toate acestea (`checks.cupy_streamed_fft_pipeline`, `checks.joint_fit_hardware_profile.precision`).
- **Argumentul `blocking`.** Nu am putut verifica în ce versiune CuPy a apărut. Codul detectează lipsa lui la rulare, iar contorul `blocking_downloads` arată varianta folosită.
- **Antrenarea comună cu PyTorch pe GPU.** Calea D2H nu are buffer pinned propriu, pentru că valorile se copiază doar la metrice, unde sincronizarea e necesară. Calea rezidentă cu tablouri read-only e corectată, dar nu rulată pe placă.
- **Reverificarea finală a preciziei** acoperă evaluarea finală. Dacă Float32 diverge în timpul antrenării, pașii de optimizare au rulat deja în Float32. Nu există comutare în mijlocul antrenării.

## 6. Comenzi (PowerShell)

Comenzile complete pentru arhiva cumulativă, inclusiv cercetarea pe GPU, sunt în secțiunea 7.7. Cele de mai jos verifică prima parte.

```powershell
Expand-Archive .\phonolab-v2.6.2-remediere.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pip install torch --index-url https://download.pytorch.org/whl/cu126
python -m pip install cupy-cuda12x
[Console]::OutputEncoding = [Text.UTF8Encoding]::new()
python -m pytest -q
python -m pytest -q tests\test_pipeline_overlap.py tests\test_hardware_remediation.py

# Pe M1000M: verificările și pipeline-ul FFT cu D2H neblocant
New-Item -ItemType Directory -Force runs | Out-Null
python -m phonolab doctor --output runs\doctor-2.6.2.json
$d = Get-Content runs\doctor-2.6.2.json -Raw -Encoding UTF8 | ConvertFrom-Json
$d.passed
$d.checks.cupy_streamed_fft_pipeline | Select-Object frames,pipelined_batches,sequential_best_seconds,pipelined_best_seconds,speedup,identical,stream_slot_waits,async_downloads,blocking_downloads
$d.checks.joint_fit_hardware_profile.precision | ConvertTo-Json -Depth 5
```

Dacă structura JSON a raportului `doctor` diferă pe mașina dumneavoastră, `Get-Content runs\doctor-2.6.2.json -Encoding UTF8` afișează raportul complet.

## 7. A doua parte: cercetarea pe GPU (defecte raportate de utilizator pe M1000M)

### 7.0 Ce a rulat și unde

- **Pe Quadro M1000M, rulat de utilizator:** cercetarea pe 2.6.1 (codul primei părți 2.6.2 avea aceleași două defecte).
  - Din 100 de formule: 81 „respinse” cu `too many values to unpack (expected 2)`, 14 pentru rezultate AST invalide, 5 pentru proprietăți constante; zero iterații de optimizare.
  - După corecția locală a primului defect: oprire cu `KeyError: 'stream_launches'`.
  - Utilizatorul a verificat independent ambele corecții locale: testul sintetic fără cadre PCM trece 20/20 verificări ale gradientului, iar calculul statisticilor a fost verificat separat.
  - **Cercetarea completă pe GPU cu 2.6.2 nu a rulat încă pe placă.**
- **În mediul de dezvoltare (CPU, fără GPU):**
  - reproducerea ambelor defecte, exact ca pe placă: același mesaj, aceeași linie, aceeași ordine de apariție;
  - corecțiile, auditul și testele;
  - cercetarea completă pe CPU și pe dispozitivul CUDA simulat (`tests/fake_cuda.make_device`, CuPy pe NumPy, PyTorch pe CPU).

  Simulatorul verifică logica traseului: terminale rezidente fără PCM, contoare GPU dinamice, fluxuri. Nu verifică placa.

### 7.1 Defectul 1: verificarea gradientului fără cadre PCM

**Cauza.** `_Engine.features(member, rows, want_spectra=False, pcm_grad=False)` returna trei forme, în funcție de argumente:
- tensorul trăsăturilor;
- perechea (trăsături, spectre);
- perechea (trăsături, PCM), dar numai când `pcm_grad` era adevărat.

`_gradient_checks` despacheta mereu o pereche: `features, pcm = engine.features(member, rows, pcm_grad=bool(engine.time_frames))`.

Pe GPU terminalele sunt rezidente (`direct_pcm = not resident`), deci `time_frames` e gol. Atunci se întorcea doar tensorul, iar despachetarea parcurgea rândurile lui: `ValueError: too many values to unpack (expected 2)`. Pe CPU traseul implicit are cadre PCM, de aceea defectul nu apărea în testele CPU.

**Corecția.** Corecția locală a utilizatorului (un `if` în `_gradient_checks`) este echivalentă cu cea integrată. Am eliminat însă cauza: fiecare funcție are acum o singură formă de retur.
- `features(member, rows)` → tensor.
- `features_with_pcm(member, rows)` → (tensor, listă PCM). Lista e goală fără `time_frames`.
- `features_with_spectra(member, rows)` → (tensor, dicționar de spectre).
- `_Member.shard_features` → tensor, folosit de `torch.compile`; `shard_features_with_spectra` → pereche.
- `FeatureExtractor.inputs(...)` → dicționar. Varianta cu validitate este `inputs_with_validity(...)` → (dicționar, `FeatureValidity`).

**Celelalte funcții cu forme de retur dependente de parametri.** Am scanat AST-ul întregului pachet ([tipuri_returnate_inainte.txt](rezultate-2.1/remediere-2.6.2/audit-cercetare/tipuri_returnate_inainte.txt), [tipuri_returnate_dupa.txt](rezultate-2.1/remediere-2.6.2/audit-cercetare/tipuri_returnate_dupa.txt)). Cele trei de mai sus au fost corectate. Cele rămase au formă consistentă:
- Întorc un tuplu de lungime variabilă, folosit ca valoare și niciodată despachetat: `labels`, `number_grid`, `_concat_components`, `_background_groups`, `oom_types`.
- Întorc mereu o pereche: `fetch_inputs`, `_rank_group`.
- `optimize.evaluate`: forma depinde de un argument, dar toate cele 5 apeluri o despachetează corect.
- `optimize.value_at`: forma depinde de o constantă a închiderii, nu de un argument al apelului.

**Defect de izolare găsit la audit.**
- În `fit_joint_many(errors="collect")`, verificarea inițială a gradientului rula fără izolare per formulă. O excepție la o singură formulă oprea tot grupul, iar cercetarea o atribuia fiecărei formule din grup.
- La fel, când toate formulele eșuau în pregătire, se ridica prima excepție în loc să se întoarcă câte una per formulă.
- Acum fiecare formulă își primește propria excepție, iar celelalte continuă.

### 7.2 Defectul 2: contoarele GPU dinamice

**Cauza.** `discover` calcula `delta = {key: value - prior_stats[key] ...}`. Contoarele GPU, ca `stream_launches`, `stream_slot_waits`, `pinned_upload_bytes` sau `async_downloads`, apar în `engine.stats` abia după primul lot transmis prin fluxuri. Instantaneul de la începutul rulării nu le conține.

Pe CPU cheile nu apar niciodată, de aceea defectul nu se vedea. Pe GPU apare doar după remedierea defectului 1, fiindcă înainte toate antrenările eșuau înainte de primul flux.

**Corecția.** Funcția `state.stats_delta(prior, current)` → (contoare, maxime):
- o cheie absentă înainte valorează 0;
- un contor care scade (motor recreat) contribuie cu valoarea curentă;
- gabaritele (`cache_bytes`) și valorile nenumerice nu se acumulează;
- maximele (`incremental_max_check_error`) se combină în SQLite cu `max`, nu prin adunare. Acesta era un defect separat: suma maximelor pe loturi nu are sens.

**Agregare, raportare, salvare și reluare, verificate.**
- `Journal.commit(counts, maxima)` adună contoarele noi la cele stocate și creează cheile lipsă.
- `summary()["totals"]` și `profile_last_run.spectral` le raportează.
- Reluarea unui jurnal existent fără aceste chei (și a unui jurnal scris de codul anterior) le adaugă fără eroare.
- O a doua reluare continuă suma.
- `_inherit` resetează contoarele numai pentru un jurnal nou.

### 7.3 Auditul: erori software separate de respingerile matematice

**Problema.** Cercetarea prindea `NUMERICAL_ERRORS = (ValueError, FloatingPointError, OverflowError, LinAlgError)` și marca formula `rejected`. Orice `ValueError` intern (despachetare, broadcasting, contract încălcat) devenea astfel o „respingere matematică”. Exact așa au fost „respinse” cele 81 de formule.

**Taxonomia nouă** (`phonolab/failures.py`):
- **Respingeri matematice legitime**, care depind de formulă sau de date:
  - `Rejection` (subclasă `ValueError`, pentru compatibilitate);
  - `FormulaError`: domeniu numeric, tipuri, buget, ieșire vidă sau nefinită;
  - `ConstantFeatures`;
  - `InsufficientData` / `InsufficientEvidence`: o clasă fără negative, un singur vorbitor, canal sau frecvență indisponibile;
  - excepțiile IEEE: `FloatingPointError`, `OverflowError`, `LinAlgError`.

  Primesc statusul `rejected` sau `insufficient_evidence` și câmpul `rejection = {"kind": "mathematical", "type", "stage"}`.
- **Erori software:** orice altă excepție (`ValueError` simplu, `KeyError`, `TypeError`, `AttributeError`, `IndexError`, `RuntimeError` etc.).
  - Statusul este `software_error`, nu `rejected`; formula nu primește scor.
  - Se salvează `software_error`: tip, mesaj, **etapă**, amprenta defectului (`Tip@fișier:linie`, cel mai interior cadru Phonolab), **traceback complet**, **formula**, semnătura, indexul finit, versiunea.
  - Etapele sunt `screening_alignment_parameters`, `window_evaluation`, `invariance_fit_validation`, `joint_group_fit`, `joint_fit`, `joint_validation`.
  - O eroare software într-o fereastră nu mai devine fereastră NaN.
- `MemoryError` rămâne tratată separat, prin împărțirea lucrului.
- Mesajele explicite din cod care descriu date sau formule insuficiente au fost convertite la subclasele de respingere. Celelalte `ValueError` explicite sunt erori de contract sau configurație și sunt tratate ca erori software.

**Oprirea pe defect sistematic.**
- `SoftwareErrorMonitor` numără erorile per amprentă. Când același defect atinge `--software-error-limit` formule (implicit 3), lotul curent se comite, iar `stopped_for_software_error` se scrie în jurnal cu amprenta, numărul, etapa, tipul, mesajul, traceback-ul și formula.
- Se scriu rapoartele: `archive/software_errors.jsonl` și secțiunea „Erori software” din `audit.md`.
- Cercetarea se oprește cu `SystematicSoftwareError`, cod de ieșire 2.
- Cu limita implicită, cele 81 de formule de pe M1000M ar fi oprit cercetarea după primul lot cu 3 erori, în loc să fie respinse.

**Reevaluarea după remediere.**
- `--retry-software-errors`, în `discover` sau `resume`, pe același jurnal.
  - Formulele `software_error` trec în tabela `software_error_history`, cu înregistrarea completă, și se evaluează din nou, înaintea formulelor noi și în afara bugetului `--experiments`.
  - Operația rezistă la întreruperi: o formulă eliberată, dar nejurnalizată din nou, se reia la următorul `--retry-software-errors`.
  - Oprirea înregistrată trece în `software_error_stops`.
- `resume --from-results VECHI --dataset ... --replay-filter software_errors|error:TEXT|all`: reevaluare într-un jurnal nou, a tuturor formulelor selectate, în afara bugetului `--experiments`. Calea aceasta servește jurnalele din altă versiune, inclusiv cele 2.6.1 în care defectul apărea ca `rejected`: `--replay-filter "error:too many values to unpack"` selectează exact formulele respinse eronat. Manifestul `replay_archive.filter` păstrează filtrul.
- `summary()["software_errors"]` raportează: `current`, `retried`, `last_run`, `stopped`, `earlier_stops`.

**Raportarea iterațiilor.** Cercetarea număra iterațiile comune din `steps` (bugetul configurat). Acum folosește `steps_run` (pașii efectiv rulați).

### 7.4 Verificarea traseului complet (CPU și CUDA)

- **`phonolab doctor` are o verificare nouă: `research_end_to_end_cpu_vs_cuda`.** Rulează `discover` pe un corpus sintetic, pe CPU și pe placă:
  - cercetare clasică, 12 formule;
  - cercetare comună, 13 formule, `gradient_check: true`.

  Verificarea trece numai dacă:
  - ambele rulări se termină cu cod 0, fără nicio eroare software;
  - fiecare formulă comună antrenată trece verificarea gradientului;
  - pe placă rulează pași de optimizare;
  - formulele încercate sunt aceleași pe CPU și pe placă, iar cercetarea clasică dă aceleași statusuri (scoruri în 10⁻⁶).

  Raportul include contoarele GPU (`stream_launches`, `pinned_upload_bytes`, `resident_fft_frames`...).
- **Simulatorul** ([cercetare-cuda-simulata.log](rezultate-2.1/remediere-2.6.2/audit-cercetare/cercetare-cuda-simulata.log)), cu `discover --device cuda`:

| Cod | Cercetare clasică | Cercetare comună cu `gradient_check` |
|---|---|---|
| înainte (HEAD) | 12 rezultate, fără eroare | formula antrenabilă `rejected: too many values to unpack (expected 2)`; 0 fluxuri |
| înainte + corecția locală 1 a utilizatorului | — | `KeyError: 'stream_launches'` la `research.py:1094`, lotul pierdut (`batches: 0`) |
| 2.6.2 | 12 rezultate, identice | antrenată, gradient verificat, `stream_launches` = 42, 0 erori software |

- **Pe CPU, înainte/după** ([cpu_cercetare_inainte.json](rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_cercetare_inainte.json), [cpu_cercetare_dupa.json](rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_cercetare_dupa.json)):

| Rulare | Înainte | După |
|---|---|---|
| clasică, 24 de formule | 24 `rejected` | identic (indice, status, scor) |
| comună cu PCM, 13 formule, `gradient_check` | 9 `rejected`, 2 `insufficient_evidence`, 2 `proven_equivalent`; 4/4 gradiente trecute | identic (inclusiv pierderile) |
| comună fără PCM (`direct_pcm: false`, traseul GPU forțat pe CPU) | 4/4 formule antrenabile „respinse” cu `too many values to unpack`, 0 antrenări | 4 antrenate, 4/4 gradiente trecute; statusuri după validare: 2 `rejected`, 2 `insufficient_evidence` |

- **Fără PCM, testul utilizatorului** ([fara_pcm_inainte.log](rezultate-2.1/remediere-2.6.2/audit-cercetare/fara_pcm_inainte.log), [fara_pcm_dupa.log](rezultate-2.1/remediere-2.6.2/audit-cercetare/fara_pcm_dupa.log)): înainte `ValueError: too many values to unpack (expected 2)`; după, 20 de verificări stricte, toate trecute, 0 subgradiente.
- **Toleranțele, verificarea gradientului și principiile matematice sunt neschimbate.** Formulele care trec acum ar fi trecut și înainte, dacă defectul nu le-ar fi oprit.

### 7.5 Teste

Suita completă: **253 de teste trecute, 3 omise** (CUDA real; nu există GPU). pyflakes: fără avertismente.

`tests/test_research_audit.py` are 16 funcții de test noi (17 cazuri; înainte de această parte suita avea 236 de teste trecute):
- **Fără PCM:**
  - `fit_joint` și `fit_joint_many` cu `gradient_check=True`;
  - aceleași blocuri verificate cu și fără PCM;
  - formele de retur ale `features*` și `inputs_with_validity`;
  - izolarea unei formule defecte în grup.
- **Statistici:**
  - `stats_delta` cu chei noi, gabarite, maxime și contoare care scad;
  - `commit` cu chei noi și maxime;
  - contoare apărute în timpul cercetării la reluarea unui jurnal fără ele, urmată de a doua reluare.
- **Audit:**
  - clasificarea fiecărui tip de excepție;
  - cercetarea comună fără PCM pe CPU;
  - defectul 2.6.1 reintrodus: oprire sistematică cu cod 2, traceback, etapă, formulă, rapoarte, apoi `--retry-software-errors` după remediere;
  - `--replay-filter software_errors` și `error:TEXT`.
- **Traseul complet:**
  - cercetare clasică și comună pe dispozitivul CUDA simulat, comparată cu CPU;
  - verificarea `doctor` nouă, pe simulator, și eșecul ei la o eroare software.

### 7.6 Ce rămâne neverificat

- **Cercetarea pe M1000M cu 2.6.2.** Nu a rulat pe placă. Sunt necesare comenzile din 7.7, în special `doctor` (`research_end_to_end_cpu_vs_cuda`) și o cercetare comună reală cu `--device cuda`.
- **Simulatorul** rulează PyTorch pe CPU. Antrenarea comună pe CUDA real (memorie, sincronizare, precizie `auto` pe placă) este verificată doar de `doctor` (`joint_fit_cpu_vs_cuda_float64`) și de cercetarea reală.
- **Pragul „sistematic”** (3 formule cu aceeași amprentă) este o alegere operațională, nu una matematică. O eroare software izolată nu oprește cercetarea, dar rămâne marcată `software_error` și vizibilă în raport.
- **Statusurile reclasificate.** O formulă respinsă înainte pentru date insuficiente în antrenarea clasică (o clasă fără negative, un singur vorbitor) apare acum ca `insufficient_evidence` în loc de `rejected`. În rulările de comparație nu a apărut niciun astfel de caz.

### 7.7 Comenzi (PowerShell) pentru verificarea pe hardware real

```powershell
Expand-Archive .\phonolab-v2.6.2-cumulativ.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pip install torch --index-url https://download.pytorch.org/whl/cu126
python -m pip install cupy-cuda12x
[Console]::OutputEncoding = [Text.UTF8Encoding]::new()
python -m pytest -q
python -m pytest -q tests\test_research_audit.py tests\test_pipeline_overlap.py tests\test_hardware_remediation.py

# 1. doctor: componentele și traseul complet de cercetare CPU vs CUDA
New-Item -ItemType Directory -Force runs | Out-Null
python -m phonolab doctor --output runs\doctor-2.6.2.json
$d = Get-Content runs\doctor-2.6.2.json -Raw -Encoding UTF8 | ConvertFrom-Json
$d.passed
$d.checks.PSObject.Properties | ForEach-Object { "{0}: {1}" -f $_.Name, $_.Value.passed }
$d.checks.research_end_to_end_cpu_vs_cuda | ConvertTo-Json -Depth 6
$d.checks.cupy_streamed_fft_pipeline | Select-Object frames,pipelined_batches,sequential_best_seconds,pipelined_best_seconds,speedup,identical,stream_slot_waits,async_downloads,blocking_downloads

# 2. Cercetare comună reală pe GPU, cu verificarea gradientului (corpusul dumneavoastră în .\foneme)
python -m phonolab discover --dataset .\foneme --results runs\gpu-joint --device cuda `
  --training-mode joint --joint '{"gradient_check":true}' --experiments 100 --batch-size 8
python -m phonolab report --results runs\gpu-joint
$a = Get-Content runs\gpu-joint\audit.json -Raw -Encoding UTF8 | ConvertFrom-Json
$a.statuses
$a.software_errors | ConvertTo-Json -Depth 6
$a.totals | Select-Object batches,stream_launches,stream_slot_waits,pinned_upload_bytes,async_downloads,software_errors
$a.profile_last_run.optimization_iterations
Get-Content runs\gpu-joint\audit.md -Encoding UTF8

# 3. Dacă cercetarea s-a oprit pe un defect sistematic (cod 2): detaliile complete
Get-Content runs\gpu-joint\archive\software_errors.jsonl -Encoding UTF8 -TotalCount 1
# după remediere: reevaluarea formulelor afectate în același jurnal
python -m phonolab resume --results runs\gpu-joint --device cuda --retry-software-errors --experiments 0

# 4. Jurnalul 2.6.1 în care 81 de formule au fost respinse eronat: reevaluare doar a acestora, în jurnal nou
python -m phonolab resume --from-results runs\VECHI-2.6.1 --dataset .\foneme --results runs\reevaluare-2.6.2 `
  --device cuda --replay-filter "error:too many values to unpack" --experiments 0
python -m phonolab report --results runs\reevaluare-2.6.2
(Get-Content runs\reevaluare-2.6.2\audit.json -Raw -Encoding UTF8 | ConvertFrom-Json).statuses
```

Înlocuiți `runs\VECHI-2.6.1` cu directorul cercetării 2.6.1. Opțiunile de domeniu (`--windows`, `--operators` etc.) trebuie să fie cele folosite la cercetarea pe care o verificați; la reevaluare configurația se citește din jurnalul vechi.
- `--retry-software-errors --experiments 0` reevaluează doar formulele cu eroare software, care nu consumă din buget.
- Cu `--from-results` și `--replay-filter`, formulele selectate se evaluează toate, tot în afara bugetului. `--experiments 0` le reevaluează doar pe ele. `replay_archive.stored_structures` din `audit.json` arată câte au fost selectate.
- Fără `--replay-filter`, comportamentul vechi rămâne: toate structurile, în bugetul `--experiments`.
