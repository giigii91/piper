# Etapa C — infrastructura matematică de măsurare spectrală și temporală

Versiunea rămâne 2.6.2 (compatibilă cu RESUME). `STRATEGY_STAGE = "invariants-C"`, `MEASUREMENT_REVISION = "C1"` (acum `"C3"`, după [remedieri](REMEDIERE-C.md)). Etapa C nu optimizează niciun clasificator. Nu folosește LPC, MFCC, formanți, liste de foneme sau rețele neuronale. Etapa 7 (CUDA) rămâne suspendată.

## 1. Ce s-a implementat

| modul | rol |
|---|---|
| `phonolab/measurement.py` | STFT complex multirezoluție sincronizat, frecvență instantanee, timp reasignat, amplitudine și fază corectate, rata de chirp, indicatori de fiabilitate, reconstrucție, analiză cauzală în flux |
| `phonolab/tracking.py` | urmărirea componentelor, descriptorii traiectoriilor, evenimentele și ordinea lor, relațiile dintre traiectorii, tranzienții, regiunile distribuite, marcarea punctelor nerezolvate, raportul de latență |
| `phonolab/measure_audit.py` | 15 cazuri cu adevăr analitic și 108 verificări numerice cu limite fixe |
| `phonolab/measure_run.py` | măsurarea unui dataset în `measurements.sqlite` (RESUME, regenerare deterministă, fără matrici pe disc) |
| `phonolab/cli.py` | comenzile `measure` și `measure-audit` |
| `bench/measure_benchmark.py` | timp per secundă de audio, memorie, dimensiunea stocării, reutilizarea cache-ului, latență |
| `tests/test_stage_c.py` | 25 de teste |

### 1.1 STFT-ul complex original, multirezoluție

- Rezoluțiile implicite sunt 4, 8, 16, 32 și 64 ms (64…1024 de eșantioane la 16 kHz). Toate au pasul comun de 1 ms (16 eșantioane), deci aceleași momente de cadru: rezoluțiile sunt sincronizate.
- Fereastra este o cosinus generalizată netedă (implicit Blackman-Harris). Derivata ei și fereastra ponderată cu timpul se calculează exact.
- Coeficienții complecși `X` se păstrează neschimbați, împreună cu `X_dw` și `X_tw`. ISTFT-ul îi reconstruiește cu eroarea 1e-15.
- FFT-urile trec prin `SpectralEngine`-ul existent: același backend (CPU/CuPy/Torch), același cache, aceeași precizie. Nicio cale FFT nouă.
- Fiecare rezoluție declară cât trecut și cât viitor folosește.
  - Modul `centered` (cercetare) folosește fereastra centrată.
  - Modul `causal` (flux) folosește numai eșantioane trecute. `StreamAnalyzer` produce exact aceleași vârfuri ca analiza offline cauzală.

### 1.2 Măsurarea punctuală (fiecare coeficient)

- **Frecvența instantanee reasignată:** `f = f_k − Im(X_dw / X) / 2π`.
- **Frecvența de control din fază:** diferența de fază față de cadrul aflat cu un eșantion în urmă (cauzal). Diferența dintre cele două estimări este un test de consistență.
- **Timpul reasignat:** `t = t_c + Re(X_tw / X)`.
- **Rata de chirp:** direcția punctelor reasignate ale binurilor k−1, k, k+1 (SVD). Rata este acceptată numai dacă modelul cu chirp, `W(ν, c) = Σ w[n] exp(−i2πντ + iπcτ²)`, prezice rapoartele X[k±1]/X[k] mai bine decât modelul staționar. Altfel rata rămâne NaN; o modulație de amplitudine nu este raportată ca chirp.
- **Amplitudinea și faza la centrul ferestrei:** `A = 2|X|/|W(ν, c)|`, `φ = arg(X · e^{iπk} / W(ν, c))`. Corecția cu `W(ν, c)` elimină distorsiunea de amplitudine a unui chirp într-o fereastră lungă.
- **Indicatorii de fiabilitate** (măști de biți, 0 = măsurătoare curată):

| indicator | sens |
|---|---|
| `BELOW_FLOOR` (1) | SNR sub prag (15 dB peste cuantila zgomotului) sau sub pragul absolut −100 dBFS |
| `OUTSIDE_LOBE` (2) | frecvența reasignată iese din lobul principal al binului |
| `IF_INCONSISTENT` (4) | frecvența reasignată și cea din fază diferă cu peste 0,05 binuri |
| `NONSTATIONARY` (8) | timpul reasignat se depărtează cu peste 1/8 de fereastră (eveniment, nu componentă staționară) |
| `INTERFERENCE` (16) | punctele k−1, k, k+1 nu sunt coliniare (două componente în lob) sau imaginea în oglindă de la −f / sr−f cade în lob (2f < jumătatea lobului) |
| `UNRESOLVED` (32) | verificarea între rezoluții: o rezoluție mai lungă vede ≥2 componente (sau un punct de contopire) acolo unde aceasta vede un singur vârf |
| `TRUNCATED` (64) | fereastra depășește marginea înregistrării |

### 1.3 Urmărirea (fără listă fixă de frecvențe sau număr fix de vârfuri)

- Vârfurile sunt maximele locale ale fiecărui cadru care trec pragul. Numărul lor nu este fixat.
- Asocierea între cadre folosește algoritmul maghiar pe submatricea admisibilă. Costul combină frecvența prezisă (cu panta curentă) și amplitudinea.
- O pistă nouă pornește numai dintr-un vârf curat. Un gol scurt (≤4 cadre) se acoperă prin ocluzie, fără puncte inventate.
- **Încrucișări:** două piste care se apropie sub `merge_lobes · lob · bin + 0,5|pantă|·T` intră în zona de contopire. Acolo punctele sunt marcate și nu sunt atribuite nimănui. După ieșire, fiecare pistă își păstrează identitatea prin extrapolarea pantei. Testul `crossing` verifică 0 schimbări de identitate la toate rezoluțiile.

### 1.4 Descriptorii (corespondența cu cerințele)

| cerință | câmp | metodă |
|---|---|---|
| apariție / dispariție | `onset_s`, `offset_s`, `*_resolved` | traversarea jumătății platoului de amplitudine a coeficientului |
| traiectorii de frecvență și amplitudine | `arrays.frequency`, `arrays.amplitude` | punctele curate ale pistei |
| fază | `arrays.phase`, `phase_deviation`, `phase_jumps` | faza la centru; abaterea față de faza integrată din frecvență; salturile, cu golurile limitate la dt ≤ 1/(8 · toleranță · bin) |
| creștere / decădere, pante | `slope_hz_per_s`, `slope_db_per_s` (+ `slope_se`) | regresie pătratică locală pe cel puțin o fereastră |
| curburi | `curvature` (+ `curvature_se`) | aceeași regresie |
| inflexiuni | `frequency_inflections` | schimbarea semnului curburii, cu curbura semnificativă pe ambele flancuri |
| durate | `duration_s`, `time_uncertainty_s` | dispariție − apariție |
| distanțe de frecvență, rapoarte de amplitudine | `relations[*].frequency_distance_hz`, `frequency_ratio`, `amplitude_ratio`, `amplitude_difference_db` | pe cadrele comune: medie, min, max, abatere, tendință |
| ordine | `events` | evenimente ordonate în timp, cu incertitudinea lor |
| tranzienți | `transients` | fluxul spectral față de cadrul cu o fereastră în urmă, energie nouă; timpul din timpul reasignat; panta energiei după o fereastră completă |
| structuri distribuite | `regions` | regiuni conexe peste prag, mai late de 3 lobi; marginile la jumătatea puterii, centroid, planitate, apariție/dispariție |

Fiecare descriptor are eroarea măsurată în audit (secțiunea 3). Unde fit-ul nu are destule puncte, valoarea este NaN, nu extrapolată.

### 1.5 Puncte imposibil de măsurat

O pistă primește puncte numai din coeficienți fără indicatori. Testul `no_invented_points_when_unresolvable` verifică acest lucru. La fel verificările pentru −120 dBFS, zgomot pur, dispariție în zero și armonicele nerezolvate la 4/8/16 ms. Unde măsurarea este imposibilă, rezultatul este marcat sau NaN.

### 1.6 Stocarea, RESUME și regenerarea

- `measure` scrie `measurements.sqlite`. Tabelul `meta` conține cheia configurației și revizia; tabelul `records` conține hash-ul PCM, partiția, eticheta, durata și un payload NPZ coloanar per rezoluție (cadru int32, indicatori uint8, valori float32/float64). **Matricile STFT nu ajung pe disc** (`matrices_on_disk: false`).
- Payload-ul are 0,25–0,32 MB per secundă de audio, de 200–256 de ori mai puțin decât matricile din memorie.
- Câmpurile derivate (pante, curburi, relații etc.) nu se stochează. `load_measurement(..., derived=True)` le regenerează determinist din puncte. Testul compară regenerarea cu o analiză nouă: identitate exactă.
- O rulare întreruptă se reia cu aceeași comandă: înregistrările deja măsurate sunt sărite după hash. O configurație sau o revizie diferită este refuzată (`MeasureResumeError`), nu amestecată.

## 2. Testele (cerință → test)

| cerință | test (`tests/test_stage_c.py`) | caz în audit |
|---|---|---|
| frecvențe constante | `test_constant_frequencies` | `constant_frequencies` |
| chirp-uri liniare | `test_linear_chirps` | `linear_chirps` |
| curbură neliniară | `test_nonlinear_trajectories` | `nonlinear_curvature` |
| funcții de amplitudine | `test_amplitude_functions` | `amplitude_functions` |
| apariție / dispariție | `test_appearance_and_disappearance` | `appear_disappear` |
| încrucișări fără schimbarea identității | `test_crossing_keeps_identity` | `crossing` |
| tranzienți / zgomot | `test_transients_and_noise` | `transients_and_noise` |
| amplitudine aproape de zero | `test_near_zero_amplitude` | `near_zero_amplitude` |
| schimbări de fază | `test_phase_change` | `phase_change` |
| aceeași structură la mai multe rezoluții | `test_same_structure_at_every_resolution`, `test_harmonic_complex` | `multiresolution`, `harmonic_complex` |
| reconstrucție | `test_reconstruction`, `test_original_complex_stft_is_kept` | `reconstruction` |
| echivalență offline / flux cauzal | `test_streaming_equals_offline` | `streaming_equivalence` |
| fără puncte artificiale | `test_no_invented_points_when_unresolvable`, `test_edge_frames_are_flagged` | `edge_frames` |
| regenerare deterministă, RESUME | `test_deterministic_regeneration`, `test_measure_dataset_resume_and_regeneration`, `test_measure_cli` | — |

Suita completă: **336 de teste trec, 3 sărite** (CUDA / dependențe opționale), 15 subteste. pyflakes este curat pe `phonolab` și `tests`.

## 3. Auditul numeric (CPU, Float64)

Raportul complet: [`rezultate-2.1/etapa-C/measure-audit.md`](rezultate-2.1/etapa-C/measure-audit.md) (și `.json`). **108 / 108 verificări trec.** Limitele sunt fixate în cod și în teste; nu au fost relaxate.

| descriptor | 4 ms | 16 ms | 64 ms |
|---|---|---|---|
| frecvență constantă, eroare max | 0,60 Hz | 0,0076 Hz | 0,00047 Hz |
| amplitudine constantă, eroare relativă max | 1,3e-4 | 2,2e-5 | 5,0e-6 |
| fază constantă, eroare max | 1,4e-4 rad | 6,6e-6 rad | 2,9e-6 rad |
| chirp liniar: frecvență / pantă | 0,16 Hz / 23 Hz/s | 0,021 Hz / 0,56 Hz/s | 0,0024 Hz / 0,025 Hz/s |
| curbură (adevăr 5000 Hz/s²) | nemăsurabilă la scara ferestrei | 198 Hz/s² | 1,4 Hz/s² |
| decădere exponențială: pantă (adevăr −43,4 dB/s) | — | 0,0088 dB/s | 7e-5 dB/s |
| apariție / dispariție, eroare max | 0,13 ms | 0,17 ms | 0,48 ms |
| timpul unui clic | 0,05 µs | 0,10 µs | 0,23 µs |
| salt de fază (π/2) | 4e-14 rad | 0,0043 rad | 0,0062 rad |
| armonice 24 × 140 Hz | nerezolvate (marcate, 0 puncte false) | nerezolvate (marcate) | toate 24 urmărite, 0,013 Hz |
| flux cauzal vs offline | 4,6e-13 | 4,6e-13 | 4,6e-13 |

Alte rezultate:

- Încrucișările: 0 schimbări de identitate la toate rezoluțiile.
- Zgomot pur: 0 piste curate de ≥10 puncte.
- −120 dBFS: 0 puncte curate. Nici după dispariția în zero nu apar puncte.
- Aceeași componentă staționară la 5 rezoluții: dispersia frecvenței 1,9e-4 Hz; dispersia pantei aceluiași chirp 0,19 Hz/s.
- Reconstrucția: 1,0e-15.
- Cadrele de margine: toate marcate `TRUNCATED`.

## 4. Benchmark (CPU, mediul de dezvoltare; [`measure-benchmark.json`](rezultate-2.1/etapa-C/measure-benchmark.json))

Semnal de încărcare de tip vorbire (armonice cu vibrato, rafală de zgomot, clic). Nu este un model de fonem.

| mărime | 1 s, Float64 | 4 s, Float64 | 1 s, Float32 |
|---|---|---|---|
| analiza (5 rezoluții), s per s audio | 0,088 | 0,195 | 0,046 |
| descriptori + urmărire + relații, s per s audio | 3,81 | 3,64 | 4,21 |
| memoria Python de vârf | 190 MB | 504 MB | 158 MB |
| matrici în memorie per s audio | 63,9 MB | 63,8 MB | 31,9 MB |
| payload stocat per s audio | 0,32 MB | 0,25 MB | 0,31 MB |
| raport matrici / payload | 201 | 256 | 104 |
| hit-uri de cache la repetare | 5 | 5 | 5 |
| reanaliză cu cache, s per s audio | 0,040 | 0,060 | 0,021 |

- Memoria: răspunsul `W(ν, c)` se calculează acum pe blocuri de rânduri. Fără blocuri, matricea temporară (vârfuri × fereastră) urca la 590 MB pe secundă de audio la 64 ms; vârful total era 665 MB pentru 1 s și 2,5 GB pentru 4 s. Rezultatele numerice sunt aceleași (testele și auditul trec).
- Latența minimă: modul centrat are nevoie de jumătate de fereastră de viitor (1,9…31,9 ms). Pantele centrate, apariția/dispariția și tranzienții au nevoie de încă o fereastră (până la 96–98 ms la 64 ms). Modul cauzal are 0 eșantioane de viitor pentru coeficienți, vârfuri, urmărire și pante cauzale. [`latency.json`](rezultate-2.1/etapa-C/latency.json) are tabelul pe fiecare mărime și rezoluție.

## 5. Ce NU a fost testat aici

- **GPU Quadro M1000M (SM 5.0):** `--device cuda` folosește numai FFT-ul existent (aceleași căi verificate de `doctor` în 2.6.x). Urmărirea și descriptorii rulează pe CPU. Nicio cifră GPU nu este raportată, pentru că aici nu există GPU.
- **Windows / PowerShell:** comenzile sunt scrise pentru PowerShell, dar au rulat numai pe Linux.
- **Corpusul real:** `measure` a rulat numai pe dataseturi sintetice din teste. Pe înregistrări reale cifrele de timp și de stocare vor diferi.

## 6. Limitări

- **Rezoluția fizică:** componentele mai apropiate decât jumătatea lobului principal (4 binuri Blackman-Harris: 1000 Hz la 4 ms, 62,5 Hz la 64 ms) nu se separă la acea rezoluție. Armonicele de 140 Hz se separă numai la 32 și 64 ms. La rezoluțiile scurte punctele sunt marcate, nu atribuite.
- **Vibrato puternic:** o armonică de ordin mare cu vibrato rapid nu are, adesea, nicio rezoluție în care distanța dintre armonice depășește lobul plus baleiajul pe durata ferestrei. Atunci nu se produc puncte curate (benchmark-ul arată puține piste la 4–16 ms). Este o limită a principiului de incertitudine, nu un defect corectabil prin praguri.
- **Marginile înregistrării:** verificarea între rezoluții (`UNRESOLVED`) are nevoie ca ferestrele lungi să fie în interiorul înregistrării. În primele și ultimele 64 ms ea nu are dovezi. În cazul armonicelor, la 4 ms au rămas 2 puncte curate în afara armonicelor, la 3–4 ms de margini (amestecuri nerezolvate). Auditul le raportează separat (`edge_points_off_harmonics_unverifiable`). Aceste margini trebuie excluse de orice predicat care cere verificarea între rezoluții.
- **Modulație rapidă:** o fereastră lungă mediază FM/AM rapidă; eroarea crește cu lungimea ferestrei și este raportată pe fiecare rezoluție.
- **Curbura:** este semnificativă numai la scara ferestrei; la 4 ms eroarea ei depășește 5000 Hz/s².
- **Pragul absolut:** sub −85 dBFS (−100 dBFS plus 15 dB SNR) nu se produc puncte.
- **Viteza:** descriptorii costă ~3,7 s CPU per secundă de audio (Python, un singur fir). `--workers` se referă la firele FFT ale motorului; urmărirea și descriptorii nu sunt încă paralelizați pe înregistrări.
- **Memoria:** ~125 MB per secundă de audio în timpul analizei (matricile complexe ale 5 rezoluții cu pas de 1 ms și transformatele însoțitoare). O înregistrare de 30 s cere ~4 GB.
- **Stocarea:** 0,25–0,32 MB per secundă de audio.

## 7. Comenzi PowerShell

```powershell
cd phonolab-v2
$py = "python"

# testele etapei C și suita completă
& $py -m pytest -q tests\test_stage_c.py
& $py -m pytest -q

# auditul numeric (toate cazurile, sau numai unele)
& $py -m phonolab measure-audit --output runs\audit-masurare
& $py -m phonolab measure-audit --output runs\audit-masurare-incrucisari --case crossing --case harmonic_complex

# benchmark CPU (audit + timp + memorie + stocare + latență)
& $py bench\measure_benchmark.py --output runs\benchmark-masurare

# măsurarea datasetului (CPU), cu reluare după întrerupere: aceeași comandă
& $py -m phonolab measure --dataset .\foneme --results runs\masurare --device cpu
& $py -m phonolab measure --dataset .\foneme --results runs\masurare --device cpu

# numai TRAIN, primele 50 de înregistrări, 4 fire FFT
& $py -m phonolab measure --dataset .\foneme --results runs\masurare-train --device cpu --split train --limit 50 --workers 4

# FFT pe GPU (M1000M, netestat aici; revine la CPU cu motivul raportat în measure-report.json)
& $py -m phonolab measure --dataset .\foneme --results runs\masurare-gpu --device cuda

# altă configurație, dintr-un fișier JSON (evită problemele de ghilimele din PowerShell);
# alt director: o configurație diferită nu se amestecă într-o rulare existentă
Set-Content -Encoding utf8 masurare-cauzal.json '{"alignment": "causal", "precision": "float32"}'
& $py -m phonolab measure --dataset .\foneme --results runs\masurare-cauzal --device cpu --config '@masurare-cauzal.json'
```

Rezultatul `measure` se găsește în `runs\masurare\measurements.sqlite` și `measure-report.json`. Prima înregistrare stocată se citește (cu descriptorii regenerați) astfel:

```powershell
& $py -c "import sqlite3; from phonolab.measure_run import load_measurement; i = sqlite3.connect(r'runs\masurare\measurements.sqlite').execute('SELECT id FROM records ORDER BY id LIMIT 1').fetchone()[0]; m = load_measurement(r'runs\masurare', i); print(i, [len(r['tracks']) for r in m['resolutions']])"
```

---

**STOP după etapa C.** Etapa D (formularea predicatelor pe aceste măsurători) începe numai după aprobarea ta. Etapa 7 CUDA rămâne suspendată.
