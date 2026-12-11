# Remediere Phonolab 2.1

Acest document descrie ce s-a schimbat față de livrarea 2.0, de ce, ce s-a măsurat și ce nu a putut fi măsurat. Toate rezultatele numerice de aici provin din semnale **sintetice**, rulate pe **CPU** (4 nuclee). Nu există în livrare nicio măsurătoare pe vorbire naturală, pe Common Voice sau pe GPU.

## 1. Cauzele simptomelor raportate

Experimentul raportat (803 WAV, 16 formule, 320 de iterații, zero invarianți, precizie TRAIN 13,04%, VALIDATION 28,57%, Common Voice 5,56%, suprapuneri A+I 0%, pierdere 0,84749 → 2,49476 → 0,86604, 512 din 7.024 observații) nu a putut fi reluat: corpusul și jurnalul nu au fost furnizate. Cauzele de mai jos sunt defecte găsite în cod. Pentru fiecare se precizează dacă efectul a fost reprodus pe corpusul sintetic dificil (§3) sau rămâne o ipoteză pentru datele utilizatorului.

| # | Defect în 2.0 | Simptom explicat | Dovadă |
|---|---|---|---|
| 1 | `_select_rows` alegea **o singură dată** un subset fix de `max_rows` observații; restul nu intrau niciodată în gradient. | „512 din 7.024 observații”. | Reprodus: 512 din 4.400 rânduri TRAIN pe benchmark. |
| 2 | Bucla returna **ultima iterație**, fără stare optimă și fără comparație cu starea inițială. | Pierderea finală 0,86604 > inițială 0,84749: modelul livrat era mai slab decât punctul de plecare. | Reprodus: F1 0,856 → max 2,033 → ultimul pas returnat. |
| 3 | Adam cu o singură rată fixă (0,035) pentru toate blocurile, fără tăierea normei, fără planificare, fără revenire la NaN. | Spike-ul 0,847 → 2,495. | Reprodus: raport max/prim pas până la 3,07 (F1). |
| 4 | Interpolarea liniară a deformărilor are derivata față de poziție **discontinuă** la fiecare nod. | Semnul gradientului deformării se schimbă brusc → oscilații. | Demonstrat analitic și prin test ($C^1$ verificat numeric pentru nucleul nou). |
| 5 | PCM16/24/32 și float erau citite în **unități native** diferite (PCM24 de 256 de ori mai mare decât PCM16 pentru același semnal). Contextul legii, referința $\rho$ și trăsăturile de energie depind de adâncimea de biți. | Ipoteză pentru Common Voice 5,56%: dacă TRAIN și Common Voice au adâncimi diferite, toate trăsăturile absolute sunt deplasate. | Defect demonstrat prin test; efectul asupra datelor utilizatorului este neverificat. |
| 6 | O etichetă `a+i` era o clasă nouă, opacă, nu două etichete. | Suprapuneri A+I 0%: clasa compusă nu se potrivea niciodată cu `a` și `i`. | Demonstrat prin test (`test_integrity.py`). |
| 7 | Decizia afină pe trăsături scalare nu poate alege o clasă din **mijlocul** intervalului. | Predicții constante; precizie scăzută. | Reprodus: F4 prezicea 2 din 6 clase în 2.0 (20 de pași, seed 0). A fost adăugată decizia cu termeni pătratici (intervale); pe benchmark, la formule late ea **crește supraînvățarea**, deci implicit rămâne afină în optimizarea comună (§3.3). |
| 8 | Loturile de recuperare din `verify` comparau `rint(reconstrucție)` cu PCM întreg — corect doar în unități native. | Introdus de corecția #5 și corectat aici: `pcm_from_full_scale` exact. | Test. |
| 9 | Exportul fixed-point plia nucleele DFT pentru PCM întreg fără convenția de intrare a modelului. | Pentru modele full-scale, logituri de 2^(biți−1) ori prea mari. | Test C compilat vs Python (`test_export.py`). |

„Zero invarianți” este consecința așteptată: criteriile stricte (zero confuzii direcționale, controale, permutări) nu pot fi îndeplinite de formule cu precizie 13–28%. Nu au fost relaxate.

## 2. Ce s-a schimbat

### 2.1 Motorul de optimizare comună (`phonolab/end_to_end.py`)

- **Toate observațiile, pe epoci.** Loturi de `batch_size` rânduri (implicit 512), stratificate pe clase, din unități de două ferestre consecutive ale aceleiași înregistrări (termenul temporal rămâne calculabil în fiecare lot). Termenii aditivi (clasificare, fals pozitive/negative, marja rivalului) sunt estimați nedeplasat de fiecare lot; termenii de grup (centroizi, varianțe, separarea perechilor, cel mai slab grup, perechile temporale) sunt calculați exact pe lot, dar sunt doar estimări (consistente, nu nedeplasate) ale valorii pe tot TRAIN. Obiectivul complet exact se obține cu `batch_size` ≥ numărul de rânduri TRAIN. *(Corectat în etapa 1: textul inițial afirma nedeplasarea pentru toți termenii.)* Auditul raportează `observations_seen`, `epochs_run`, `batches_per_epoch`.
- **Grupuri de parametri** (decizie, AST, deformări, câștig/fază, matrici) cu rate proprii (`group_lr`), tăierea normei gradientului per grup (`clip_norm`), planificare constantă sau warm-up + cosinus, acumularea gradientului pe micro-loturi, revenire la cea mai bună stare la valori nefinite.
- **Cea mai bună stare, inclusiv cea inițială.** Obiectivul complet se evaluează periodic pe monitor (implicit subset determinist de 2.048 rânduri TRAIN; opțional `speaker_holdout`). Se returnează starea cu cel mai mic obiectiv monitorizat; `selected_state` spune dacă este cea inițială. Plafonarea declanșează **restart** din cea mai bună stare cu rată redusă și perturbație mică (evadare din minime locale), apoi **oprire timpurie**.
- **Echilibrarea termenilor**: niciun termen auxiliar nu poate porni mai mare decât clasificarea (multiplicator în [0,1; 1]); termenii deja mici nu sunt amplificați (amplificarea lor recompensa logituri plate).
- **Termeni de reprezentare** pe ieșirile formulei înainte de decizie: separarea tuturor perechilor de clase (raport distanță centroizi / dispersie intra-clasă, invariant la scară) și invarianța față de vorbitor (fracția variației intra-clasă explicată de centroizii vorbitorilor).
- **Checkpoint complet și reluare exactă**: parametri, momente Adam/AdamW/SGD, cursor de lot și epocă, generatoare, cea mai bună stare, urme. Reluarea pe alte date sau altă configurație este refuzată (amprentă a datelor + configurație). Test: reluarea după întrerupere dă aceleași coeficienți ca rularea neîntreruptă (diferență < 1e-10).
- **Comparația optimizatorilor** (`optimizer="compare"`): Adam, AdamW, SGD Nesterov (și L-BFGS la cerere), fiecare cu același buget, din aceeași stare, pe aceleași loturi; se păstrează cel mai bun pe monitor.
- **Formule și coeficienți simultan**: `fit_joint_many` optimizează mai multe formule și `population` seturi de coeficienți per formulă pe aceleași loturi (transfer și FFT plătite o dată).
- **Verificări de gradient**: diferențe finite centrale per bloc, plus o direcție aleatoare prin **toți** coeficienții simultan, plus gradientul până la PCM.
- **Interpolare cubică Keys** ($C^1$) pentru legi noi; legile salvate fără câmp sunt evaluate liniar, ca la antrenare.
- **Hardware**: date rezidente pe dispozitiv când încap, altfel două buffere pinned alternante pe un stream CUDA separat; spill pe disc (memmap) în locul vechiului `MemoryError`; micro-lot ales prin măsurarea debitului; OOM înjumătățește micro-lotul fără a schimba lotul statistic; Float32 acceptat numai după compararea logiturilor cu Float64 pe un lot sondă; `torch.compile` automat doar pe CUDA CC ≥ 7.0; distribuirea fiecărui lot pe mai multe GPU.
- **Diagnostic de reprezentare**: raportul Fisher, fracția vorbitorului, cea mai slabă pereche și acuratețea centroid leave-one-speaker-out, înainte (stare inițială) și după (stare selectată), pe spectrul transformat și pe trăsături.

### 2.2 Date, decizie, căutare, export

- Amplitudine **full-scale** implicită (diviziune exactă la 2^(biți−1)); `--input-scale native` pentru comportamentul vechi; jurnalele vechi se reiau automat în semantica veche (inclusiv motorul comun: subset fix, interpolare liniară, decizie afină).
- **Multi-label** explicit: `a+i` → etichetele `a` și `i`; `--label-separator none` revine la clasa opacă.
- Decizie `linear`, `quadratic` sau `auto` (pătratică doar pentru ieșiri cu ≤ 32 de coordonate) în ajustarea convexă, în modelul de recunoaștere și în exportul C/C++.
- **Echivalențe demonstrate** (`phonolab/simplify.py`): rescrieri bit-identice IEEE-754 (involuții, idempotențe, elemente neutre, identități de tip real). În enumerarea exhaustivă, o formulă reductibilă este înregistrată ca `proven_equivalent`, cu indexul formulei mai mici (care este întotdeauna enumerată înainte), și nu mai este reantrenată. Identitățile algebrice care diferă prin rotunjire și amprentele numerice sunt doar raportate.
- `benchmark --joint` în CLI; generatorul de corpus dificil (`phonolab/benchcorpus.py`) și scriptul de comparare cu pachetul vechi (`bench/joint_benchmark.py`).
  - *După L11 (EN-05):* fiecare dintre TRAIN, VAL și TEST primește cel puțin un vorbitor, fără vorbitori comuni. Regula istorică (TRAIN = max(1, round(n·f₀)), VAL = max(1, round(n·f₁)), TEST = restul) se păstrează când lasă TEST nevid, deci corpusurile valide de dinainte (inclusiv cel de 18 vorbitori, 11/4/3) rămân identice octet cu octet. Când ar lăsa TEST gol (3 vorbitori cu fracțiile implicite), fiecare partiție primește un vorbitor, iar restul de n − 3 se împart după cel mai mare rest al fracțiilor normalizate. `split_fractions` trebuie să conțină exact trei valori finite și pozitive; altfel corpusul este refuzat înainte de generare. Sunt necesari minimum 3 vorbitori, ca înainte.

## 3. Măsurători

Corpus: 6 clase cu anvelope spectrale aleatoare (fără cunoștințe fonetice), 18 vorbitori cu deformare de frecvență 0,82–1,22, ton 90–240 Hz, înclinare și câștig aleatoare; condiții curat, zgomot, șoaptă, ecou și suprapuneri cu două etichete. TRAIN/VAL/TEST disjuncte pe vorbitori (11/4/3). Fereastra 256 la 8 kHz, istoric 3, hop 64. TRAIN: 4.400 de rânduri. Ambele motoare primesc exact aceleași date, același buget de 80 de actualizări de câte 512 rânduri și aceeași evaluare; TEST nu participă la nicio selecție.

### 3.1 Înainte și după, 3 seed-uri

| Formulă | 2.0 VAL | 2.0 TEST | 2.1 VAL | 2.1 TEST | Δ (2.1−2.0), medie ± abatere între seed-uri | spike max/prim pas 2.0 | 2.1 | sec 2.0 | sec 2.1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 abslog(x) | 0,884 | 0,929 | 0,896 | 0,891 | −0,013 ± 0,054 | 3,07 | 3,47 | 14,0 | 25,3 |
| F2 mean(abslog(x)) | 0,563 | 0,624 | 0,644 | 0,715 | +0,086 ± 0,037 | 1,00 | 1,03 | 10,0 | 19,8 |
| F3 mean(mean(abslog(x))) | 0,514 | 0,534 | 0,491 | 0,485 | −0,036 ± 0,018 | 1,00 | 1,03 | 9,7 | 20,9 |
| F4 abs(autocorr1(row2(x))) | 0,372 | 0,388 | 0,337 | 0,395 | −0,014 ± 0,083 | 1,00 | 1,00 | 9,0 | 19,6 |
| F5 norm(row2(p0·x)) | 0,405 | 0,440 | 0,402 | 0,460 | +0,009 ± 0,016 | 1,00 | 1,00 | 9,6 | 19,9 |
| F6 abslog(row2(x)) | 0,878 | 0,890 | 0,895 | 0,921 | +0,024 ± 0,012 | 1,19 | 1,03 | 9,2 | 20,6 |

Media generală VAL/TEST: **2.0: 0,6185 · 2.1: 0,6277** (2.1 cu warm start convex: 0,6053). Concluzia onestă: **la același buget, acuratețea este la paritate cu motorul vechi** (diferența medie +0,009 este sub variația între seed-uri). F2 câștigă clar (+0,086 ± 0,037), F3 pierde (−0,036 ± 0,018). Spike-urile din timpul antrenării nu au dispărut la F1, dar starea returnată este cea mai bună monitorizată, nu ultima. Timpul pe formulă este de ~2× mai mare, din cauza monitorizării, a diagnosticului de reprezentare și a verificărilor de gradient. [Date complete](rezultate-2.1/joint-benchmark/summary.json)

### 3.2 Reprezentarea spectrală se mișcă în direcția corectă

Medie pe 3 seed-uri, stare inițială (lege identitate) → stare selectată. Măsurat pe subsetul de monitorizare TRAIN (nu pe date ținute deoparte).

| Formulă | Fisher log-spectru transformat | Fisher trăsături | fracția vorbitorului în variația intra-clasă | acuratețe centroid leave-one-speaker-out |
|---|---:|---:|---:|---:|
| F1 | 0,305 → 0,396 | 0,263 → 0,410 | 0,452 → 0,343 | 0,727 → 0,740 |
| F2 | 0,305 → 1,134 | 0,089 → 5,167 | 0,830 → 0,609 | 0,205 → 0,697 |
| F3 | 0,305 → 1,337 | 0,089 → 5,841 | 0,833 → 0,621 | 0,205 → 0,484 |
| F4 | 0,305 → 0,658 | 0,004 → 1,224 | 0,892 → 0,528 | 0,168 → 0,417 |
| F5 | 0,305 → 0,709 | 0,004 → 4,151 | 0,944 → 0,514 | 0,170 → 0,485 |
| F6 | 0,305 → 0,502 | 0,261 → 0,663 | 0,451 → 0,296 | 0,726 → 0,823 |

În toate cele 18 rulări, legea învățată crește separarea claselor **în spectrul transformat însuși** (nu doar în scorul clasificatorului) și reduce partea variației explicată de vorbitor.

### 3.3 Ablații (un seed, F3+F5, 80 de pași, medie VAL/TEST)

Pornind de la configurația echivalentă motorului vechi, dar pe epoci (0,490): tăierea normei +0,033; warm start convex +0,020 (contrazis de rezultatul pe 3 seed-uri, deci dezactivat implicit); echilibrare +0,009; cosinus −0,032; standardizare EMA −0,053; lustruire convexă finală −0,021; decizie pătratică −0,026. Separat, unitățile de lot de 2 rânduri în locul înregistrărilor întregi au ridicat F5 de la 0,36/0,27 la 0,40/0,49 (VAL/TEST): loturile cu înregistrări întregi conțineau ~73 de înregistrări corelate în loc de ~256. Valorile implicite urmează aceste măsurători; opțiunile rămân disponibile. Un singur seed are zgomot mare (TEST are 3 vorbitori).

### 3.4 Integritate spectrală

PCM8/16/32 → full-scale → înapoi: identic pe tot domeniul, inclusiv extremele. WAV PCM16, PCM32 și float32: FFT/IFFT Float64 cu eroare < 1e-14, STFT/ISTFT cu **hop 1** și fereastră Hann < 1e-12, recuperarea întregilor PCM exactă după rotunjire; Float32 este măsurat separat (< 1e-5) și nu este declarat exact. Gradientul prin RFFT din PCM este verificat prin diferențe finite. [Teste](../tests/test_integrity.py)

## 4. Teste

`python -m pytest -q`: **139 trecute, 3 omise** (CUDA indisponibil), 15 subteste. Teste noi: epoci și acoperirea tuturor rândurilor, loturi care păstrează perechile temporale, stare returnată niciodată mai slabă decât cea inițială, reluare exactă din checkpoint și refuz pe altă configurație, comparația optimizatorilor, populație și formule multiple, interpolare cubică exactă pe grilă și $C^1$, Float32 verificat față de Float64, diagnosticul de reprezentare (separare și scurgere de vorbitor), spill memmap echivalent numeric cu memoria, rescrieri exacte bit-identice, rescrieri algebrice neaplicate implicit, echivalențe care rămân în gramatică cu index mai mic, scalarea PCM, reconstrucții WAV, `verify` în full-scale, multi-label fără clasă compusă, extinderea vocabularului, fixed-point cu intrare full-scale.

## 5. Ce nu a fost făcut sau verificat

- **GPU**: niciun traseu CUDA nu a rulat (mediul nu are GPU). Paritatea CPU/GPU, debitul, VRAM, multi-GPU, Quadro M1000M și A100 sunt nemăsurate. Kernel fusion și kerneluri CUDA personalizate nu au fost scrise, deoarece beneficiul nu putea fi măsurat.
- **Vorbire naturală**: nicio măsurătoare. Benchmarkul sintetic nu poate confirma că valorile 13% / 28% / 5,56% se îmbunătățesc.
- **Acuratețe**: motorul nou nu depășește semnificativ motorul vechi la același buget pe acest benchmark. Îmbunătățirile demonstrate sunt de corectitudine și robustețe.
- **Export**: legea spectrală comună nu are export C/C++ sau fixed-point; fixed-point cere decizie afină.
- **Regresie simbolică**: echivalența simbolică generală rămâne nedecisă; sunt eliminate doar echivalențele demonstrate de regulile exacte.
- **Monitorizarea** implicită folosește TRAIN; supraînvățarea este controlată de VALIDATION/TEST din fluxul de cercetare, nu de motor.

## 6. Comenzi PowerShell

```powershell
# Instalare
python -m venv .venv
$py = if ($IsLinux) { './.venv/bin/python' } else { '.\.venv\Scripts\python.exe' }
& $py -m pip install -r requirements.txt
& $py -m pip install -e .
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cpu
& $py -m pytest -q

# TRAIN (optimizare comună, toate observațiile, checkpoint per formulă)
$joint = '{"steps":320,"batch_size":512,"micro_batch":"auto","precision":"auto","checkpoint_dir":"runs/train/joint-ckpt"}'
& $py -m phonolab train --dataset foneme --results runs/train --device cpu --windows 128,480 --flows fast --properties complex --histories 2 --full-spectra-only --operators abs,mul,take:0 --parameters 1 --depth 2 --analysis-ms 15 --experiments 16 --joint $joint

# DISCOVER (căutare exhaustivă; echivalențele demonstrate sunt înregistrate, nu reantrenate)
& $py -m phonolab discover --dataset foneme --results runs/discover --device cpu --windows 128,480 --workers 2 --autotune --experiments 64

# RESUME (cursor de căutare + checkpoint-ul optimizatorului comun)
& $py -m phonolab resume --results runs/train --device cpu --experiments 16

# TEST (o singură dată, formulă înghețată)
& $py -m phonolab calibrate --results runs/train --device cpu --permutations 999
& $py -m phonolab test --results runs/train --device cpu

# BENCHMARK
& $py -m phonolab benchmark --device cpu --pipeline --output runs/benchmark-cpu.json
& $py -m phonolab verify --device cpu --output runs/reconstructie.json
& $py -m phonolab benchmark --joint --device cpu --joint-steps 80 --output runs/joint-bench.json

# EXPORT
& $py -m phonolab export --results runs/train --format json --output runs/train/productie.json
& $py -m phonolab export --results runs/train --format python --output runs/train/recognizer.py --experimental
& $py -m phonolab export --results runs/train --format fixed --fixed-bits 16 --fixed-logit-error 0.001 --output runs/train/recognizer_fixed.c --experimental
```

Pe GPU: `--device cuda:0` (și `--gpu-count N`), după instalarea PyTorch/CuPy CUDA din [README](../README.md). Exportul `fixed` cere un model afin: adaugă `--decision linear` la TRAIN/DISCOVER dacă intenționezi exportul fixed-point. Modelele `joint` se exportă doar JSON/binar/Python.
