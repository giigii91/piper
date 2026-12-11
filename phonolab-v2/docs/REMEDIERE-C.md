# Remedierile etapei C (înainte de etapa D)

Versiunea rămâne 2.6.2 (RESUME compatibil). `MEASUREMENT_REVISION = "C3"`: cheia configurației de măsurare se schimbă, deci rezultatele vechi din `measurements.sqlite` nu se amestecă cu cele noi (se remăsoară la prima rulare, vezi §2). Nu se folosesc LPC, MFCC, formanți, foneme hardcodate, rețele neuronale sau clasificatori comuni. Etapa D **nu** a fost începută: așteaptă confirmarea ta. Etapa 7 (CUDA) rămâne suspendată.

Rezumat:

| punct cerut | stare | unde |
|---|---|---|
| 1. context audio original | implementat, rulat pe corpusul real (TRAIN+VAL) | `phonolab/context.py`, §7 |
| 2. descriptori dincolo de traiectorii, stări ABSENT/PRESENT/UNMEASURABLE | implementat | `phonolab/surfaces.py`, §5 |
| 3. relații între rezoluții, aliniere după timpul fizic | implementat | `phonolab/surfaces.py`, §6 |
| 4. rezoluții/ferestre adaptive, separarea parametrilor | implementat | `phonolab/measurement.py`, §4 |
| 5. cauzalitate | remediat + teste offline/streaming/prefix | `measure_run.py`, `tracking.py`, `causal.py`, §1 |
| 6. RESUME cu metadate | implementat | `phonolab/measure_run.py`, §2 |
| 7. streaming cu memorie limitată | implementat | `phonolab/causal.py`, §3 |

## 1. Cauzalitatea (punctul 5)

### 1.1 Propagarea

- `describe(analysis)` alege singur descrierea cauzală când `config.alignment == "causal"` (`causal=None` implicit). O cerere contradictorie (descriere cauzală a unei analize centrate sau invers) este o eroare, nu o alegere tăcută.
- `measure_dataset` folosește `describe(analysis)` (deci cauzal pentru o configurație cauzală) și raportează `causal: true/false`.
- `regenerate()` (pantele și curburile regenerate din SQLite) primește `causal = config.alignment == "causal"`. Ajustarea cauzală pe fereastra `[i − 2h, i]` este aceeași funcție (`causal_fit_point`) în analiza offline, în flux și la regenerare. Testul `test_causal_descriptors_regenerate_exactly` cere egalitate exactă (`array_equal`).

### 1.2 Un defect găsit în timpul auditului

`Resolution.time_shift` adăuga de două ori decalajul centrului ferestrei. În modul centrat decalajul este 0, deci defectul nu se vedea. În modul cauzal **toate** vârfurile erau marcate `NONSTATIONARY`, deci analiza cauzală nu producea nicio traiectorie curată. Vechiul test de echivalență offline/streaming trecea **vacuu** (zero puncte comparate).

Remedierea:
- `time_shift` returnează `Re(X_tw / X)`;
- testul de nestaționaritate compară cu `centre_offset = (size//2 − offset)/sr`;
- revizia a crescut la C2, apoi la C3 (§4).

Toate testele cauzale au acum verificări de non-vacuitate: număr minim de puncte comparate și traiectorii cu puncte curate la fiecare rezoluție.

### 1.3 Ce valoare depinde de ce viitor

Fiecare valoare cauzală poartă `available_s`, momentul celui mai nou eșantion de care depinde. O valoare nu mai este revizuită după acest moment.

| mărime (cauzal) | viitor față de centrul ferestrei |
|---|---|
| STFT, frecvență, fază, vârf, indicatori proprii, urmărire | `size − 1 − size//2` (cadrul propriu) |
| punct curat (`UNRESOLVED` cere rezoluțiile mai lungi la **același centru**) | `L − 1 − L//2 + hop_L//2` (L = cea mai lungă fereastră) |
| pantă/curbură (ajustare cauzală pe punctele curate trecute) | ca punctul curat |
| abaterea de fază peste o întrerupere | punctul curat + `h·hop` |
| onset | punctul curat + o fereastră |
| offset, rezumatul traiectoriei de regiune, relațiile finale | la sfârșitul traiectoriei (+ un pas) |
| relațiile curente (momente Welford) | ca punctul curat |
| tranzient | `lag·hop + 2·size + max(20, lag)·hop` |

`latency_report` declară aceste valori (`future_samples`, `future_after_frame_samples`, `latency_kind` = `fixed` / `at_track_end`). Testul `test_declared_latency_covers_measured_availability` verifică pe date că niciun `available_s` măsurat nu depășește latența declarată.

### 1.4 Echivalență și prefix

- **Offline vs streaming:** analiza cauzală offline, fluxul cu istoric complet și fluxul cu memorie limitată, cu blocuri de dimensiuni aleatoare, dau descrieri identice: vârfuri, puncte, indicatori, pante, curburi, onset/offset, evenimente, relații, tranzienți, regiuni. Diferența maximă este 0.0 pe 112.244 de valori; limita din audit este 1e-9.
- **Prefix:** două semnale cu același trecut și viitor diferit (de la 0,35 s) dau rezultate cauzale identice pentru tot ce are `available_s` înainte de diferență: diferența este 0.0 pe peste 200 de puncte. Testul verifică și că rezultatele de după diferență diferă, deci nu este vacuu.
- **Regresie `NONSTATIONARY`:** un ton staționar în modul cauzal are peste 95% vârfuri curate, iar timpul reasignat la binul tonului este la centrul ferestrei (eroare < 5% din fereastră).

## 2. RESUME cu metadate (punctul 6)

`measurements.sqlite` are acum coloanele `metadata` (JSON) și `metadata_hash`. Bazele vechi primesc coloanele prin `ALTER TABLE`. Câmpuri verificate:

`labels, split, speaker, speaker_unit, raw_speaker, group, source, source_client_id, source_aliases, condition, emotion, origin, origin_evidence, background, interval, provenance`.

| situație | comportament |
|---|---|
| PCM schimbat pentru același ID | refuz (`MeasureResumeError`), ca înainte |
| același PCM, metadate schimbate (etichetă, partiție, vorbitor, sursă, interval, condiții, proveniență) | spectrul **nu** se recalculează; metadatele și coloanele `label`/`split` se actualizează; raportul spune câte și ce câmpuri (`metadata_updated_fields`) |
| ID nou cu audio identic cu o înregistrare deja măsurată | payload-ul se reutilizează (`reused_identical_audio`), metadatele sunt ale noului ID |
| înregistrare dispărută din dataset | rândul se șterge (`removed_records_no_longer_in_dataset`) |
| separarea partițiilor | `partition_integrity` verifică rândurile stocate: același audio, aceeași unitate de vorbitor sau același grup sursă în mai multe partiții. Încărcătorul datasetului refuză deja audio identic declarat în partiții diferite; testul confirmă că refuzul are loc înainte de orice măsurare |

Partiția folosită este întotdeauna cea curentă (`stored_metadata`), niciodată o copie din cache.

## 3. Streaming cu memorie limitată (punctul 7)

`StreamAnalyzer(..., history="full" | "bounded")`:

- **`bounded`:** după fiecare bloc se păstrează numai ce mai poate schimba un rezultat:
  - cadrele ultimelor ferestre (și ale traiectoriilor cu onset/offset în așteptare);
  - ultimele puncte curate ale fiecărei traiectorii active (cât cere ajustarea cauzală);
  - momentele perechilor active;
  - audio-ul ultimei ferestre.

  Rezultatele complete se predau prin `drain()` și se reasamblează cu `assemble()`.
- **`full`:** păstrează tot, pentru auditul offline.
- **Bloc pierdut:** `push(chunk, start_sample=...)` cu un salt înainte termină segmentul curent (fără interpolare peste gol) și pornește unul nou la timpul absolut corect. Primele ferestre ale noului segment sunt `TRUNCATED`. Audio din trecut (suprapunere) produce `ValueError`.
- **`restart()` explicit:** se comportă ca un flux nou.

Teste:

| test | rezultat |
|---|---|
| flux de 20 s în blocuri de 100 ms | memoria reținută în ultimele 40 de blocuri ≤ 1,5 × cea din blocurile 10–40 (nu crește cu lungimea); `history_records = 0` |
| bloc pierdut | segmentul de dinainte = analiza offline a audio-ului primit; segmentul de după = analiza offline a audio-ului de după gol, deplasată la timpul absolut |
| discontinuitate în formă de undă (treaptă) | flux = offline (diferență < 1e-9) |
| `restart` | aceleași traiectorii ca un flux nou |

## 4. Parametri de cercetare vs praguri de fiabilitate (punctul 4)

`MeasureConfig.parameter_roles()` împarte toate câmpurile (testul verifică acoperirea completă):

| rol | câmpuri | regulă |
|---|---|---|
| praguri de fiabilitate | `snr_db`, `absolute_floor_dbfs`, `if_tolerance_bins`, `nonstationary_fraction`, `interference_tolerance`, `min_chirp_spread` | pot fi numai **înăsprite** față de valorile auditate; o relaxare este refuzată la construcție (`ValueError: ... relaxes a reliability flag`) |
| setări numerice | `precision` | schimbă rotunjirea, nu ce se măsoară |
| parametri de cercetare | `resolutions_s`, `hop_s`, `window`, `alignment`, `floor_quantile`, `gate_bins`, `max_gap_frames`, `max_occlusion_s`, `merge_lobes`, `fit_half_width`, `fit_windows`, `region_*`, `min_region_lobes`, `transient_flux_db` | liberi în domeniul lor |

**L12 (AC-04).** Domeniul fiecărui câmp numeric se verifică la construcție, *înaintea* regulii „numai înăsprire”. Înainte de L12, o comparație cu NaN era falsă, așa că `if_tolerance_bins=NaN` sau `nonstationary_fraction=NaN` treceau de regulă și opreau marcarea punctelor respective. Acum toate valorile trebuie să fie finite (`measurement.FIELD_DOMAINS`):

- `hop_s`, `gate_bins` și fiecare rezoluție: > 0;
- `if_tolerance_bins`, `nonstationary_fraction`, `min_chirp_spread`, `max_occlusion_s`, `merge_lobes`, `fit_windows`, `min_region_lobes`: ≥ 0;
- `floor_quantile`, `interference_alpha`: în (0, 1); `region_floor_quantile`: în [0, 1];
- `max_gap_frames`: întreg ≥ 0; `fit_half_width`: întreg ≥ 1;
- `snr_db`, `region_snr_db`, `transient_flux_db`: orice valoare finită (`snr_db` rămâne supus și regulii de înăsprire).

Un bool sau un text nu este acceptat ca număr. Refuzul acoperă API-ul, `from_dict` și `--config` JSON, pentru care `json.loads` acceptă `NaN`/`Infinity`. Are loc înainte de orice măsurare și înainte de crearea `measurements.sqlite`.

Efect asupra RESUME: un director de rezultate sau un tabel de context salvat cu o configurație neadmisă (de exemplu NaN) nu mai poate fi continuat sau reîncărcat cu acea configurație. Se măsoară din nou într-un director nou.

**L13 (AC-18, AC-14).**

- **Stările multirezoluție (AC-18).** Un punct are câte o stare (4 biți) pentru fiecare rezoluție mai lungă. În memorie, starea împachetată este un întreg Python nemărginit. Înainte de L13, coloana `cross` era convertită în `int64`, ceea ce ducea la două defecte:
  - de la 16 rezoluții mai lungi cu o stare ≥ 8 pe ultima poziție (17 rezoluții în total), cuvântul depășea 2^63;
  - de la 17 rezoluții mai lungi, orice stare nenulă pe ultima poziție depășea 2^64.

  Pe traseul offline apărea `OverflowError`. Pe traseele cauzal și streaming, coloana trecea prin `float64`, astfel că starea 9 (UNAVAILABLE) pe poziția cea mai înaltă se citea 8, iar stările de jos erau rotunjite. Pe semnalul sintetic de test, 253 din 277 de vectori de stări ieșeau greșiți, fără nicio eroare. Acum stocarea este exactă pentru orice număr de rezoluții (`crossres.to_words` / `from_words`):
  - până la 15 rezoluții mai lungi (16 în total), un cuvânt `int64` pe punct, ca înainte (60 de biți);
  - peste această limită, un rând de cuvinte de 60 de biți pe punct (`(puncte, ceil(n/15))`).

  Fiecare cuvânt stocat este în [0, 2^60), deci nicio conversie nu îl poate depăși, înfășura sau rotunji. Aceeași reprezentare se folosește în `Track.arrays()`, pe ieșirile cauzale (istoric complet și fluxul mărginit, pe bucăți) și în stocarea SQLite a `measure`: `compact` → `pack` → `unpack` → `regenerate`. Coloanele scrise înainte de L13 cu cel mult 15 rezoluții mai lungi (un cuvânt pe punct) se citesc la fel. O coloană veche cu un cuvânt pe punct pentru mai mult de 15 rezoluții mai lungi putea fi deja înfășurată sau rotunjită: `measure_run.regenerate` / `load_measurement` o refuză explicit (`MeasureResumeError`) și nu o reinterpretează. Se măsoară într-un director nou. Sunt refuzate:
  - o stare în afara [0, 15] la împachetare, pentru că ar suprascrie vecina;
  - o coloană în `float`;
  - un cuvânt cu stări dincolo de numărul declarat de poziții.
- **Admisibilitatea internă (AC-14).** `context.admissibility` numără, pentru fiecare segment, ancorele interne (`measurement.interior_anchors`), adică cadrele pe care modul `internal` le măsoară efectiv. Fiecare segment folosește fereastra și hop-ul ratei proprii.
  - **Grila.** Grila hop pornește la primul eșantion al intervalului. Poziția segmentului în sursă nu contează; contează lungimea lui în eșantioane.
  - **Înainte de L13.** Testul era `lungime ≥ N + 1`, cu ferestrele ratei primului segment aplicate tuturor. Pentru N=64 și hop=8, prima ancoră este 40 și cere 72 de eșantioane, deci 65–71 de eșantioane erau numărate greșit ca admisibile. Într-un lot 16/48 kHz, rezultatul depindea de ordinea segmentelor.
  - **Raportul.** Are câte un rând pe (rezoluție, rată, split), cu `window_samples`, `hop_samples`, `sample_rate`, `resolution` și `internal_frames` (totalul ancorelor). Nu depinde de ordinea segmentelor.

- **Ferestre noi:** Nuttall și flat-top (cosinus generalizate, derivate exacte). Diferența față de `scipy.signal.get_window` este ≤ 8e-16.
- **Rezoluții:** de la 8 eșantioane (0,5 ms) până la 240 ms (3.840 de eșantioane). Peste 240 ms, configurația este refuzată. Seturi predefinite:
  - `short` = 1–8 ms;
  - `default` = 4–64 ms;
  - `extended` = 2–240 ms.
- **Admisibilitate:** `admissibility()` numără, pe rezoluție și partiție, segmentele în care fereastra încape în interval (proprietate internă) și pe cele care cer contextul. Nimic nu se extrapolează din segment.
- **Explorare:** `explore_parameters()` / `phonolab context-explore` compară configurații numai pe TRAIN și refuză TEST.

### Optimizare exactă

Transformata ferestrei `W(ν)` (folosită pentru amplitudine, fază și testul de chirp) se calcula prin sumă directă. Pentru `c = 0` are formă închisă:

`W(ν) = a₀G(ν) + Σₖ aₖ/2 [G(ν − k·sr/N) + G(ν + k·sr/N)]`, cu `G` nucleul Dirichlet centrat.

- Semnul `(−1)ᵏ` al ferestrei se anulează cu faza `e^{±iπk}` a axei centrate.
- Diferența față de suma directă este ≤ 2,8e-15 (relativ), verificată pe toate cele 6 ferestre și pe 4 dimensiuni, inclusiv în audit.
- Este de ~60× mai rapidă. Termenii cu chirp nenul rămân pe suma directă.

## 5. Descriptori de suprafață, regiuni, gradienți, curburi (punctul 2)

`phonolab/surfaces.py` măsoară, pe fiecare rezoluție și pe cadrele selectate după **timpul fizic** (centrul ferestrei):

| familie | descriptori |
|---|---|
| distribuție spectrală | energie (normalizată Parseval: un semnal staționar are aceeași energie la orice rezoluție), centroid, dispersie, asimetrie, aplatizare (kurtosis), entropie, planeitate, panta spectrală (dB/octavă) |
| relații de energie | energia relativă în 7 benzi de octavă (0–8 kHz), generice, nu legate de vreun fonem |
| gradienți și curburi | gradientul spectral mediu, curbura spectrală, panta temporală a energiei și a centroidului, curbura temporală a energiei, derivata mixtă a suprafeței dB(t, f), fracția de puncte-șa ale Hessianei (det H < 0) |
| dinamică și deplasare | flux spectral, **deplasarea energiei** (distanța Wasserstein-1 între spectre consecutive, Hz/ms), deriva centroidului |
| regiuni distribuite | regiuni pe cadru (aceeași definiție ca `region_frame`), fracția de energie în regiuni, lățimea de bandă, rata de apariție/dispariție |
| structuri individuale | vârfuri curate pe cadru, fracția de energie a vârfurilor curate (Parseval: A²/2) |
| traiectorii | număr, traiectorii lungi (≥ 5 puncte curate în interval), \|pantă\| mediană, raportul de frecvență și diferența de nivel ale celor mai puternice două traiectorii, fracția de energie a traiectoriilor (individual vs distribuit) |
| tranzienți | număr în interval |

**Stări explicite:**

- `PRESENT` — măsurat.
- `ABSENT` — măsurabil, iar structura lipsește. Exemple: zgomot alb fără traiectorii; bandă de octavă fără energie peste prag.
- `UNMEASURABLE` — nu există destule cadre admisibile. Exemple: interval mai scurt decât fereastra în modul intern; prea puține cadre pentru o curbură; energie sub pragul absolut.

`UNMEASURABLE` nu este niciodată citit ca absență. Testul `test_unmeasurable_is_not_absent` acoperă toate trei stările.

## 6. Relații între rezoluții (punctul 3)

Pentru rezoluții consecutive (`mode:x<ms>-<ms>:...`):

| relație | ce arată |
|---|---|
| `energy_change_db` | stabilitatea energiei la schimbarea ferestrei (0 pentru staționar; la două tonuri: ≤ 4e-6 dB) |
| `centroid_change_hz`, `slope_change_db_per_octave` | cât depinde forma spectrală de rezoluție (scurgere, rezolvare) |
| `energy_slope_change_db_per_s`, `energy_curvature_change_db_per_s2` | diferențe de pantă/curbură temporală între ferestre |
| `track_count_change` | structuri care apar/dispar odată cu rezoluția |
| `peak_persistence` | fracția vârfurilor curate ale ferestrei scurte care au un vârf curat al ferestrei lungi în lobul ei, **la același centru** (± jumătate de pas) — aceeași structură la ambele rezoluții |
| `flux_ratio_log` | tranzient rapid (flux mare doar la ferestre scurte) vs evoluție lentă |

**Alinierea cauzală:** centrul ferestrei este `anchor − offset + size//2` (`frame_centres`).

- Testul cu un clic arată că maximul energiei este la același centru la 4, 16 și 64 ms (dispersie 0, limită un pas).
- Capetele ferestrelor diferă cu peste 20 ms, deci alinierea după indexul cadrului sau după capătul ferestrei ar fi greșită.

## 7. Contextul înregistrării originale (punctul 1)

`phonolab/context.py`:

1. **Localizare verificată.** Fiecare rând din `segments_info.csv` este căutat în înregistrarea sa din `_work/corpus`:
   - eșantioanele segmentului trebuie să fie egale cu cele ale sursei la poziția declarată, cu o toleranță de 2 LSB;
   - altfel se caută în ±50 ms (similaritate ≥ 0,9999 și aceeași toleranță);
   - altfel segmentul se exclude, cu motivul.
2. **Etichete.** Eticheta datasetului este referința. Notația diferită din `segments_info` (de ex. `r̪` vs `r`) se raportează pe tipuri (`diacritic_only` / `different_symbol`), fără eliminare.
3. **Partiții.**
   - O înregistrare sursă sau o unitate de vorbitor în mai multe partiții produce `ContextLeakError` înainte de orice măsurare.
   - `measure_context` refuză TEST fără `allow_test=True`.
   - Funcțiile de descoperire (`compare_modes`, `context_dependence`, `explore_parameters`) refuză TEST.
4. **Trei moduri** (`internal`, `context`, `isolated`) pe aceleași descriptori. Sursa se analizează o singură dată; cache-ul are un fișier per sursă (RESUME).
5. **Vecinii nu sunt intrări.**
   - Identitatea fonemului anterior/următor doar **grupează** valorile în `context_dependence`.
   - O formulă primește un `FeatureView` (numai descriptori).
   - `check_inputs` refuză orice nume care conține `speaker`, `source`, `split`, `prev`, `next`, `label` etc.
6. **Aceeași formulă în contexte diferite.** `context_dependence` măsoară, pentru fiecare descriptor sau formulă, fiecare etichetă-țintă și fiecare parte (anterior/următor), fracția de varianță explicată de identitatea vecinului (η²). Semnificația se stabilește prin permutări ale etichetelor vecinilor în interiorul țintei, cu corecție Benjamini-Hochberg.

### 7.1 Rezultate pe corpusul real (`dataset_foneme`)

**Încărcare** (`load_context`):

- 5.022 de rânduri, 161 de înregistrări sursă (300 de fișiere în `_work/corpus`).
- **5.022/5.022 de segmente verificate exact** (egale eșantion cu eșantion cu sursa la `start_sec`), 0 excluse.
- Notație diferită a etichetei: 1.920 numai diacritic (`r̪`/`r`, `t̪`/`t` …), 201 simbol diferit (`ɜ`/`ə`). Toate păstrate și raportate.
- Partiții (ale încărcătorului): TRAIN 3.170 de segmente / 97 de surse, VAL 937 / 32, TEST 915 / 32.
- Nicio sursă nu apare în două partiții. Unitatea de vorbitor este `unverified` (`speakerN` = o înregistrare).

**Admisibilitatea internă** (fereastra încape în segment), toate partițiile:

| fereastră | 2–16 ms | 32 ms | 64 ms | 128 ms | 240 ms |
|---|---|---|---|---|---|
| segmente | 5.022 | 4.679 | 2.582 | 378 | 68 |

Cifrele coincid cu cele din mesajul tău.

Restul de segmente se pot măsura la acea rezoluție numai în context.

**Măsurare.** TRAIN+VAL: 129 de surse, 4.107 segmente × 666 de descriptori (3 moduri × (5 rezoluții × 38 de descriptori + 4 perechi × 8 relații)). Durata: 23 min pe 4 procese. TEST nu a fost măsurat.

**Acoperirea pe TRAIN** (3.170 de segmente). P = PRESENT, A = ABSENT, U = UNMEASURABLE.

| descriptor | rezoluție | izolat | intern | context |
|---|---|---|---|---|
| traiectorii lungi (≥ 5 puncte curate în segment) | 4 ms | P 2,0% | P 1,4% | P 1,4% |
| | 8 ms | P 6,9% | P 8,2% | P 8,8% |
| | 16 ms | P 18,2% | P 30,1% | P 36,0% |
| | 32 ms | P 64,3% | P 61,1%, U 5,1% | **P 84,3%** |
| | 64 ms | P 49,2% | P 38,1%, U 47,1% | **P 96,1%** |
| tranzienți în segment | 4 ms | **P 77,3%** | P 46,3% | P 46,3% |
| | 8 ms | **P 72,3%** | P 34,1% | P 34,1% |
| energie / formă spectrală | 64 ms | P 99,9% | P 52,9%, U 47,1% | P 100% |
| persistența vârfurilor 32→64 ms | — | 99,9% | 52,9% | 99,97% |

Ce arată:

1. **Izolarea produce artefacte, nu doar lipsuri.**
   - Segmentul izolat începe și se termină cu zerouri. Detectorul de tranzienți vede la margini un „onset” din liniște în 77% din segmente la 4 ms, față de 46% în înregistrarea reală. Aproape jumătate din tranzienții izolați sunt creați de tăietură.
   - La 64 ms, izolatul găsește traiectorii lungi în 49% din segmente, față de 96% în context: fereastra citește mai mult zero decât semnal.
2. **Rezultatul tău „0/27 traiectorii la 4/8 ms” se confirmă la scară** (1–9%) **și nu este un defect.**
   - La 4 ms lobul principal Blackman-Harris are ±1.000 Hz, deci armonicele vocii nu se pot separa.
   - Componentele nerezolvate sunt marcate și nu devin traiectorii.
   - Traiectoriile apar la 16–64 ms, iar acolo segmentele scurte au nevoie de context.
3. **Modul intern este singurul fără vecini, dar acoperă mai puțin:** 47% din segmentele TRAIN sunt UNMEASURABLE la 64 ms. Asta este o absență a măsurătorii, nu a structurii.

**Acordul dintre moduri** (TRAIN, segmente cu ambele valori PRESENT):

| descriptor | izolat vs context: \|Δ\| median / IQR, corelația rangurilor | intern vs context |
|---|---|---|
| energie 16 ms | 0,8% / 0,9998 | 3,8% / 0,995 |
| centroid 16 ms | 0,8% / 0,998 | 3,8% / 0,978 |
| centroid 64 ms | 2,1% / 0,990 | 10,4% / 0,903 |
| panta spectrală 16 ms | **16,3% / 0,873** | 4,4% / 0,992 |

Panta spectrală a segmentului izolat este cea mai afectată de tăietură (scurgerea marginilor ridică frecvențele înalte).

### 7.2 Dependența de vecini: aceeași formulă în contexte diferite (numai TRAIN)

Metoda:

- 16 familii de descriptori (energie, centroid, dispersie, pantă, două benzi, panta temporală, flux, deplasarea energiei, regiuni, energia vârfurilor, traiectorii lungi, raportul traiectoriilor, schimbarea energiei, persistența, raportul fluxurilor), pe toate rezoluțiile și perechile de rezoluții;
- teste per țintă și per parte, cu grupuri de vecini de cel puțin 10 valori;
- 7.517 teste: test F, Benjamini-Hochberg pe toate, confirmare prin 199 de permutări;
- 24 s.

Rezultate pe aceleași teste în ambele moduri:

| comparație | teste comune | dependente de vecin | η² median | η² mai mic în primul mod |
|---|---|---|---|---|
| intern vs context | 2.375 | **19,2% vs 23,4%** | 0,052 vs 0,054 | 58,7% din teste |
| izolat vs context | 2.543 | 22,7% vs 23,1% | 0,053 vs 0,055 | 56,3% |
| intern vs izolat | 2.359 | 19,3% vs 23,1% | 0,052 vs 0,053 | 56,0% |

Pe parte și pe țintă:

- **Vecinul anterior** influențează mult mai des decât cel următor: intern 25,9% vs 12,3%; context 31,5% vs 13,8%.
- Intern la 64 ms, dependența scade la 13,3%. Segmentele lungi au interior departe de tranziții.
- Țintele cele mai dependente intern: `r` 48%, `s` 45%, `i` 39%, `t` 37%.
- Țintele cele mai puțin dependente: `m` 3,5%, `tʃ` 2,8%, `v` 0,9%, `d` 0%, `b` 0%.

Concluzii pentru etapa D:

- **Proprietățile interne sunt mai puțin dependente de context, dar nu independente.** Aproape o cincime din testele interne arată o influență a vecinului (coarticulație reală în interiorul segmentului).
- Orice formulă candidată trebuie trecută prin `context_dependence` (ca `formulas=`) înainte de a fi numită proprietate a fonemului.

**Limită a testului:** contextele vecine nu sunt distribuite aleator între înregistrări. Un efect de vecin poate fi parțial un efect de înregistrare sau de durată. Testul nu controlează înregistrarea, pentru că pe o înregistrare există prea puține repetiții ale aceleiași ținte. Asta se poate rafina în D, cu efectele încrucișate.

Datele complete: `docs/rezultate-2.1/etapa-C-remedieri/context-train.json`.

### 7.3 Explorarea parametrilor de cercetare (numai TRAIN)

Explorarea s-a făcut pe 8 surse TRAIN (264 de segmente), cu 5 configurații. Pragurile de fiabilitate au rămas cele auditate. Fracția de segmente cu cel puțin o traiectorie lungă (≥ 5 puncte curate):

| configurație | mod | 4 ms | 8 ms | 16 ms | 32 ms | 64 ms | 128 ms | 240 ms |
|---|---|---|---|---|---|---|---|---|
| Blackman-Harris (implicit) | intern | 1,1% | 9,1% | 25,0% | 66,3% | 29,9% (U 54%) | | |
| | context | 1,1% | 9,8% | 28,0% | 87,9% | 93,2% | | |
| Nuttall | context | 2,3% | 9,8% | 29,5% | 86,4% | 96,2% | | |
| flat-top | context | 0,8% | 8,3% | 21,2% | 76,5% | 92,0% | | |
| Hann | context | 5,3% | 4,2% | 52,7% | 85,2% | 89,8% | | |
| extins 2–240 ms | intern | 0,4% | 4,2% | 9,5% | 35,2% | 24,2% (U 54%) | 3,8% (U 95%) | 1,1% (U 99%) |
| | context | 0,4% | 4,5% | 10,6% | 54,2% | 82,2% | 95,1% | 98,9% |

Ce se vede (descriptiv, nu o alegere):

- **Lățimea lobului decide la ferestre scurte.**
  - Hann (lob ±2 binuri) găsește de aproape două ori mai multe traiectorii la 16 ms decât Blackman-Harris (±4 binuri). Are însă lobi laterali la −31 dB, față de −92 dB, deci mai multe vârfuri apropiate de vârfuri puternice.
  - Flat-top (lob ±5 binuri) găsește cele mai puține.
  - Nu se poate spune care este „mai bună” fără criteriul etapei D (separabilitatea fonemelor la varianță de vorbitor mică). Explorarea doar le pune la dispoziție.
- **Adăugarea ferestrelor de 128/240 ms face rezoluțiile scurte mai stricte, nu mai permisive.**
  - Marcajul `UNRESOLVED` folosește dovezile ferestrelor mai lungi la același centru. Cu 240 ms în set, mai multe puncte de 16–32 ms sunt recunoscute ca amestecuri.
  - Traiectoriile lungi la 32 ms (context) scad de la 88% la 54%. Aceasta este o înăsprire a fiabilității, nu o pierdere de informație.
- **La 128–240 ms modul intern este practic UNMEASURABLE** (95–99%). Contextul măsoară, dar fereastra conține deja 2–5 foneme: este o proprietate a secvenței, nu a fonemului. Descriptorii acestor rezoluții sunt etichetați cu modul și rezoluția, ca D să poată separa cele două.

Date: `docs/rezultate-2.1/etapa-C-remedieri/explore-train.json`.

## 8. Teste, audit, benchmark

**Teste noi** (38 de cazuri):

- `tests/test_stage_c_fixes.py` (14) — cauzalitate, prefix, latență declarată vs măsurată, streaming limitat, bloc pierdut, restart, RESUME cu metadate, reutilizare, ștergere, integritatea partițiilor;
- `tests/test_stage_c_context.py` (24) — parametri și praguri, ferestre noi, 240 ms, forma închisă, Parseval, stări, gradienți pe chirp, aliniere cauzală, tranzienți, încărcarea și verificarea contextului, scurgeri între partiții, moduri, cache, dependența de vecini, intrări interzise, explorare, CLI, fișier JSON cu BOM (PowerShell 5.1).

Testele etapei C existente (26) trec. Testul de latență a fost adaptat la definițiile cauzale. Tabelul de așteptări al Fourier-ului incremental (etapa 5) include Nuttall: nucleul spectral exact are 7 coeficienți și se derivă automat. **Suita completă: 376 de teste trec, 3 sărite (CUDA/opționale), pyflakes curat.**

**Auditul matematic** (`measure-audit`): **121/121 de verificări trec** (erau 108). Verificările noi:

| verificare | valoare | limită |
|---|---|---|
| forma închisă a ferestrei vs suma directă | 2,5e-15 | 1e-12 |
| energia Parseval, două tonuri, 4 rezoluții | 3,9e-6 dB | 1e-3 dB |
| chirp 2000 Hz/s: panta centroidului | 1,3e-7 Hz/s | 1 Hz/s |
| chirp 2 Hz/ms: deplasarea energiei (W1) | 1,2e-7 Hz/ms | 0,01 Hz/ms |
| clic cauzal: dispersia centrului între rezoluții | 0 s | ≤ un pas |
| stări UNMEASURABLE / ABSENT / PRESENT pe interval scurt, liniște, zgomot | corecte | — |
| streaming non-vacuu și prefix | 0,0 | 1e-9 / 1e-12 |

Fișiere: `docs/rezultate-2.1/etapa-C/measure-audit.{json,md}`.

**Benchmark CPU** (`bench/measure_benchmark.py`, înainte → după):

| audio | analiză (s CPU / s audio) | descriere | memorie de vârf | stocare / s audio |
|---|---|---|---|---|
| 1 s | 0,088 → 0,060 | 3,81 → 3,11 | 180 → 181 MB | 318 → 323 KB |
| 4 s | 0,195 → 0,100 | 3,64 → 2,96 | 481 → 482 MB | 250 → 286 KB |

Accelerarea vine din forma închisă a transformatei ferestrei.

Numărul de traiectorii centrate s-a schimbat puțin. Exemplu, 4 s: la 512 eșantioane 381 → 402, la 1024 eșantioane 772 → 688. Cauza este o corectură: urmărirea offline sărea peste cadrele fără niciun vârf, deci o întrerupere nu era numărată și o traiectorie putea „sări” peste o porțiune de liniște ca și cum ar fi continuă. Acum cadrele goale se numără ca întreruperi, exact ca în flux.

## 9. Ce nu s-a făcut / limitări

- Unitatea de vorbitor a corpusului real este înregistrarea sursă (`speakerN` = o înregistrare, `unverified`). Nu există vorbitori confirmați, deci efectele de vorbitor din etapa D ar fi, pe acest corpus, efecte de înregistrare (vorbitor + canal + sesiune confundate). Asta trebuie decis înainte de D.
- Măsurarea în context costă ~20 s CPU pe o înregistrare sursă de ~3 s (dominată de urmărire). Cu 4 procese, TRAIN+VAL (129 de surse) a durat 23 min. Pentru `--workers > 1`, setează `OMP_NUM_THREADS=1` (altfel firele BLAS/FFT se suprapun).
- Nu am rezultate GPU (nu există GPU aici); nimic din această remediere nu atinge calea CUDA.
- Etapa D nu a fost începută.

## 10. Comenzi PowerShell (Windows)

Din directorul `phonolab-v2`, cu mediul Python activ:

```powershell
# 1. teste (toată suita; numai remedierile: ultimele trei fișiere)
python -m pytest -q
python -m pytest -q tests\test_stage_c.py tests\test_stage_c_fixes.py tests\test_stage_c_context.py

# 2. auditul matematic al măsurătorilor (121 de verificări) și benchmark-ul CPU
python -m phonolab measure-audit --output runs\audit-masurare
python bench\measure_benchmark.py --output runs\benchmark-masurare

# 3. măsurarea în context pe corpusul real (TRAIN + VAL; TEST nu se măsoară)
$env:OMP_NUM_THREADS = "1"
python -m phonolab context --dataset .\dataset_foneme --cache runs\context-cache --output runs\context.npz --workers 4

# 4. izolat vs intern vs context și dependența de vecini (numai TRAIN)
python -m phonolab context-report --table runs\context.npz --output runs\context-raport.json --min-group 10 --permutations 199

# 5. explorarea parametrilor de cercetare (numai TRAIN, 8 surse); JSON-ul trece printr-un fișier
#    (PowerShell 5.1 elimină ghilimelele interne ale argumentelor date programelor native)
Set-Content -Encoding utf8 explorare.json '{"blackman-harris": {}, "nuttall": {"window": "nuttall"}, "flat-top": {"window": "flat-top"}, "hann": {"window": "hann"}, "extins": {"resolutions_s": [0.002, 0.004, 0.008, 0.016, 0.032, 0.064, 0.128, 0.24]}}'
python -m phonolab context-explore --dataset .\dataset_foneme --cache runs\explorare-cache --output runs\explorare.json --workers 4 --configs '@explorare.json'

# 6. măsurarea cauzală (flux) a unui dataset, cu RESUME pe metadate
Set-Content -Encoding utf8 masurare-cauzala.json '{"alignment": "causal"}'
python -m phonolab measure --dataset .\dataset_foneme --results runs\masurare-cauzala --config '@masurare-cauzala.json' --workers 4
```

Rularea 3 se reia de unde a rămas (un fișier de cache per sursă). Pasul 4 refuză `--split test`. Pasul 5 refuză orice configurație care relaxează un prag de fiabilitate, de exemplu `{"snr_db": 5}`.
