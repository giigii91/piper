# Etapa 6 — Fuziune manuală de kerneluri (2.6.0)

**Toate măsurătorile sunt pe CPU (4 nuclee, `OMP_NUM_THREADS=2` sau 1 unde e indicat). Fuziunea din această etapă e la nivel NumPy, pe căile CPU. Căile GPU (CuPy/PyTorch CUDA) nu au fost modificate și nu au rulat: pe GPU nu a rulat nimic.**

Regula etapei: se fuzionează doar ce profilarea arată ca loc fierbinte, iar rezultatul fuzionat trebuie să fie **identic bit cu bit** cu calculul nefuzionat din 2.5.0. Nu se acceptă nicio aproximare. Toate jurnalele de cercetare 2.6.0 sunt identice cu cele 2.5.0, după eliminarea câmpurilor de timp.

## 1. Locuri fierbinți găsite prin profilare (2.5.0)

| Loc | Cost măsurat în 2.5.0 | Cauză |
|---|---|---|
| `DecisionRule.decide_status` (decizia per fereastră) | 3,27 s din ~7,2 s în cercetarea clasică; dominant în cercetarea densă | buclă Python pe fiecare rând de scoruri, apoi `np.isin` per fereastră în `research.prediction` |
| `validation._summary` (acumularea metricilor) | zeci de ms per evaluare, apelată de multe ori | buclă Python pe înregistrări, ~12 operații NumPy mici per înregistrare |
| `invariance._loso_accuracy` (leave-one-speaker-out și permutări) | ~1,8 s în raportul de invarianță | centroizi și distanțe recalculate per vorbitor, per clasă, per permutare; etichete ca șiruri |
| Construirea cadrelor STFT pe CPU | 30–50% din timpul STFT | 7 treceri prin memorie: index, mască, clip, gather, cast, zero, fereastră |

## 2. Ce s-a schimbat

### 2.1 Kernel de decizie fuzionat (`phonolab/recognize.py`, `phonolab/research.py`)

- **`DecisionRule.decide_codes(scores, valid, multilabel, target)`** (nou) aplică regula de decizie pe **toate** rândurile deodată. Rezultatul e o mască booleană a etichetelor alese `[rânduri, clase]` și un cod de status `int8` per rând (`STATUSES = (UNKNOWN, INSUFFICIENT_HISTORY, AMBIGUOUS, RECOGNIZED)`).
- Pașii reproduc exact bucla veche:
  - eligibilitatea și validitatea scorurilor;
  - pragurile;
  - clasele de fond;
  - ținta opțională;
  - cel mai bun candidat (`argmax`, cu aceeași ordine la egalitate);
  - fondul mai puternic (UNKNOWN), fondul apropiat (AMBIGUOUS);
  - multi-etichetă;
  - al doilea candidat și marja.
- `decide_status` e acum un strat subțire peste `decide_codes`, cu aceeași interfață și aceleași rezultate.
- `research.prediction` folosește direct măștile și codurile, fără `np.isin` per fereastră și fără liste de șiruri.

### 2.2 Acumularea metricilor (`phonolab/validation.py`)

- **`_summary_totals`** (nou) calculează toți acumulatorii din `_summary` deodată, pe tablouri stivuite.
- Ordinea adunărilor în virgulă mobilă e cea din bucla veche: sumele se fac cu `np.cumsum` pe axa înregistrărilor, care e secvențial. `np.sum` ar folosi însumare pe perechi și ar schimba ultimii biți.
- Tipurile rezultatelor (int Python, float Python, `None`, mulțimi de vorbitori) sunt identice. Partea de metrici per etichetă e neschimbată.

### 2.3 Invarianță (`phonolab/invariance.py`)

- **`_loso_codes`** (nou) lucrează pe coduri întregi în loc de șiruri. Centroizii tuturor vorbitorilor și claselor sunt calculați ca un singur tablou `(vorbitori, clase, lățime)`, din aceleași rânduri, în aceeași ordine. Distanțele tuturor rândurilor reținute se calculează dintr-o trecere.
- Permutările amestecă codurile înregistrărilor (`rng.permutation(record_codes)`). Fluxul aleator e același, deci și permutarea e aceeași ca la permutarea obiectelor din 2.5.0.
- `_loso_accuracy` rămâne, ca strat peste `_loso_codes`.

### 2.4 Construirea cadrelor STFT (`phonolab/fourier.py`)

- **`gather_frames`** (nou) construiește toate cadrele unui lot printr-un singur gather dintr-o vedere cu pas (`as_strided`) a eșantioanelor, urmat de o singură înmulțire cu fereastra. Marginile se tratează printr-o copie cu zerouri a porțiunii necesare.
- Rezultatul e identic octet cu octet cu constructorul vechi, inclusiv semnul zerourilor sub coeficienți negativi ai ferestrei (flat-top).
- Când cadrele sunt rare și depășesc marginea (copia ar fi mult mai mare decât cadrele), funcția întoarce `None` și motorul folosește constructorul vechi.
- Se folosește doar pe CPU (`xp is np`). Pe GPU, constructorul vechi e neschimbat.
- O primă variantă folosea `np.take(..., out=...)` pe vederea cu pas și era **de 2,5× mai lentă** decât 2.5.0 la Float64 cu salt mare (N=2048, salt 16: 0,068 → 0,170 s). Măsurătoarea micro (`np.take` 48–195 ms față de indexare avansată 0,08–0,51 ms pe aceeași vedere) a arătat cauza. Varianta livrată folosește indexarea avansată și e mai rapidă în toate cazurile (tabelul 3.2).
- Tot aici s-a corectat un defect latent al primei variante: limitele erau luate din primul și ultimul start, deci poziții nesortate ar fi dat indici greșiți. Acum se folosesc min/max, iar testul include poziții nesortate.

### 2.5 Încercare respinsă: cele 4 gather-uri din `_cubic_sample` (antrenarea comună)

Fuzionarea celor 4 `take_along_dim` într-unul singur (indici concatenați):

- e **de 1,7–2,1× mai lentă** pe CPU (înainte + înapoi);
- dă gradienți care **nu sunt identici bit cu bit**: diferență maximă 4·10⁻¹⁵, din ordinea diferită a adunărilor în `scatter_add`.

Nu a fost livrată. Măsurătoarea e în `docs/rezultate-2.1/etapa-6/gather_torch.log`.

### 2.6 Alte corecturi

pyflakes curat pe `phonolab` și `tests`. Au fost eliminate:

- importurile nefolosite `json` și `field` din `end_to_end.py`;
- importul nefolosit `resample_audio` din `experiments.py`;
- importul nefolosit `numpy` din `tests/test_simplify.py`;
- o variabilă de buclă care umbrea funcția `parameter` în `tests/test_end_to_end.py`.

## 3. Verificare și măsurători

### 3.1 Egalitate

| Comparație | Rezultat |
|---|---|
| `decide_status` fuzionat vs bucla 2.5.0 (păstrată în test): lățimi 1–8, clase de fond, 4 marje, ținte, multi-etichetă, NaN, ±inf, valori în afara [0, 1], egalități exacte de scor și de marjă | identic |
| `_summary_totals` vs bucla 2.5.0: 120 de cazuri aleatoare, scale 10⁻⁷–3·10⁵, NaN, abțineri | identic, inclusiv tipurile |
| `gather_frames` vs constructorul 2.5.0: int16/float32/float64, 1 și 3 canale, vederi cu pas, 4 ferestre, margini, poziții nesortate | identic octet cu octet |
| Raport de invarianță 2.5.0 vs 2.6.0: 200 de cazuri limită (vorbitori legați de clase, egalități de distanță) | identic |
| STFT 4 s, 10 configurații × 2 moduri de pipeline | sume SHA-1 identice |
| Cercetare clasică completă (12 experimente), comună (8), densă `--analysis-hop 1` (6) | jurnale **identice** |

### 3.2 Timp: kerneluri (`kernel_bench.py`, mediana a 7 rulări, `OMP_NUM_THREADS=2`)

| Kernel | 2.5.0 | 2.6.0 | Accelerare | Identic |
|---|---:|---:|---:|---|
| `decide_status`, 200 000 × 12 | 3,565 s | 0,185 s | **19,3×** | da |
| `_summary`, 3000 înregistrări × 12 clase | 0,061 s | 0,008 s | **7,7×** | da |
| `invariance_report`, 3000 rânduri, 19 permutări | 0,223 s | 0,155 s | **1,44×** | da |
| STFT 4 s, Hann, float64, N=512, salt 1 | 0,383 s | 0,193 s | **1,98×** | da |
| STFT 4 s, Hann, float64, N=2048, salt 16 | 0,102 s | 0,061 s | **1,66×** | da |
| STFT 4 s, Hann, int16, N=512, salt 1 | 0,377 s | 0,217 s | **1,74×** | da |
| STFT 4 s, Hann, int16, N=2048, salt 16 | 0,098 s | 0,057 s | **1,73×** | da |

STFT pe toată grila (`stft_bench.py`, 10 configurații × `--overlap auto|off`): toate cazurile sunt mai rapide, de **1,5–2,2×**, cu sume de control identice (`stft-2.5.0.log`, `stft-2.6.0.log`).

### 3.3 Timp: cercetare cap-coadă (corpusul sintetic de test, secunde)

| Cercetare | 2.5.0 | 2.6.0 | Accelerare | Jurnale |
|---|---:|---:|---:|---|
| Clasică, 12 experimente (3 rulări) | 6,72–6,90 | 4,06–4,09 | **1,65×** | identice |
| Comună (`--training-mode joint`), 8 experimente (3 rulări) | 6,85–6,93 | 6,24–6,61 | **1,09×** | identice |
| Densă (`--analysis-hop 1`), 6 experimente | 524–584 | 174 | **3,0–3,3×** | identice |

- Cercetarea comună câștigă puțin: e dominată de antrenarea legii spectrale în PyTorch, care nu a fost modificată.
- Cercetarea densă câștigă cel mai mult: decizia per fereastră (o fereastră per eșantion) era bucla Python dominantă.
- Cercetarea densă 2.6.0 a rulat o dată (o rulare 2.5.0 durează ~9 minute). Cele două valori 2.5.0 sunt două rulări separate.

## 4. Teste noi

**`tests/test_fusion.py`** (14 teste). Fiecare păstrează implementarea nefuzionată din 2.5.0 ca referință și compară:

- kernelul de decizie, pe 6 configurații de lățime și fond, cu fuzz pe valori limită;
- forme invalide și intrare goală;
- acumularea metricilor, cu valori și tipuri exacte;
- constructorul de cadre, octet cu octet, pentru 4 ferestre.

Suita completă: **214 teste trecute, 3 omise** (CUDA, fără GPU).

## 5. Limitări

- **Doar CPU.** Pe GPU, constructorul de cadre, decizia și restul căilor CuPy/PyTorch sunt cele din 2.5.0. Fuziunea pe GPU înseamnă kerneluri CUDA proprii: etapa 7.
- **Recurența incrementală cu nucleu (Hann, Blackman etc.)** rămâne mai lentă decât FFT-ul direct în NumPy. Fuziunea recurență + rotație + nucleu într-o singură trecere cere cod compilat (etapa 7); `auto` le lasă în continuare pe FFT directă.
- **Antrenarea comună** (legea spectrală, PyTorch) nu a fost fuzionată. Singura fuziune încercată (gather-urile cubice) a fost mai lentă și nu păstra gradienții bit cu bit.
- **Câștigurile depind de forma datelor.** Decizia câștigă proporțional cu numărul de ferestre; pe corpusuri mici, timpul total poate fi dominat de alte etape.
- Fuziunea e manuală, la nivel NumPy: fiecare kernel tot face mai multe treceri prin memorie, doar fără bucle Python și fără tablouri intermediare inutile.

## 6. Comenzi (PowerShell)

```powershell
Expand-Archive .\phonolab-v2.6.0-etapa6.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pytest -q
python -m pytest -q tests\test_fusion.py

# Cercetare clasică (decizie și metrici fuzionate)
python -m phonolab discover --dataset .\corpus --results .\runs\clasica --device cpu --windows 64,128 `
  --properties amplitude,phase --flows fast --depth 1 --experiments 12

# Cercetare densă: o fereastră de decizie la fiecare eșantion (cel mai mare câștig)
python -m phonolab discover --dataset .\corpus --results .\runs\densa --device cpu --analysis-hop 1 `
  --windows 128 --properties amplitude,phase --flows fast --depth 1 --experiments 6

# Comparație kerneluri 2.5.0 vs 2.6.0 (ambele arhive dezarhivate alături)
python -I .\docs\rezultate-2.1\etapa-6\kernel_bench.py ..\v250\phonolab-v2 .

# Verificare pe mașina țintă
python -m phonolab doctor --output .\runs\doctor.json
```

Scripturile `run.sh` și `stft_bench.py` din `docs/rezultate-2.1/etapa-6/` au fost rulate pe Linux și folosesc căi locale. Ele documentează exact rulările din tabelele de mai sus.
