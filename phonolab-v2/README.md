# Phonolab 2

Laborator Python pentru descoperirea și testarea relațiilor matematice din spectre Fourier complexe. Inventarul se citește din `phoneme` în `transcript.txt`, după normalizare Unicode NFC. Același cod dimensionează clasificatorul și validarea pentru etichete IPA, consoane, vocale sau combinații. Testele au verificat vocabularul și ieșirile pentru 40, 100 și 200 de clase.

Antrenarea comună propagă eroarea prin RFFT, deformări și compensări spectrale, AST și scoruri. Inferența folosește formule, coeficienți și măști cauzale. Rezultatele livrate provin din semnale sintetice. Scopul unei evaluări pe vorbire naturală este să stabilească dacă formulele generalizează la foneme reale. [Audit](docs/AUDIT.md) · [Limitări](docs/LIMITARI.md)

## Corpus

```text
foneme/
  transcript.txt
  transcript.csv
  dataset.json
  wav/
    1.wav
    2.wav
```

`transcript.txt` este UTF-8. Coloanele `file`, `speaker` și `phoneme` sunt necesare.

```text
file|speaker|phoneme|emotion|condition|split
1.wav|speaker001|t͡ʃ||normal|train
2.wav|speaker002|ŋ||soapta|val
```

Fișierele `transcript.csv` și `dataset.json` pot documenta sursele Common Voice, vorbitorii, limitele și proveniența. În lipsa dovezilor, originea audio este `unknown`. Aliasurile de etichete se declară explicit prin `--label-aliases`. Rata nativă este implicită. La conversia din 48 kHz în 16 kHz, banda de peste 8 kHz nu mai poate fi recuperată din rezultatul conversiei. [Corpus și proveniență](docs/CORPUS.md)

## Comenzi PowerShell

Rulează din directorul proiectului. Exemplele de cercetare presupun un director `foneme` pregătit. Pentru argumente JSON folosește PowerShell 7.3 sau mai nou.

### Instalare și verificare

```powershell
python -m venv .venv
$py = if ($IsLinux) { './.venv/bin/python' } else { '.\.venv\Scripts\python.exe' }
& $py -m pip install -r requirements.txt
& $py -m pip install -e .
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cpu
& $py -m pytest -q
& $py -m phonolab benchmark --inventory-only
& $py -m phonolab benchmark --device cpu --pipeline --output runs/benchmark-cpu.json
& $py -m phonolab verify --device cpu --output runs/reconstructie.json
```

PyTorch este necesar pentru `joint`, `joint-symbolic` și ablațiile E–F. Inferența Python și modurile clasice folosesc dependențele de bază. Pe un sistem NVIDIA configurează CuPy și o distribuție PyTorch compatibile cu driverul și placa. Exemplul CUDA 12.6 folosește distribuțiile actuale compatibile cu platforma.

```powershell
& $py -m pip install cupy-cuda12x
& $py -m pip install --upgrade torch --index-url https://download.pytorch.org/whl/cu126
& $py -m phonolab benchmark --device cuda:0 --precision float64
& $py -m phonolab verify --device cuda:0 --output runs/verify-cuda.json
```

Pentru un GPU cu memorie redusă folosește `--memory-mb 192 --batch-size 2` și verifică întâi compatibilitatea CUDA. Pentru A100 poți folosi `--device cuda:0 --memory-mb 8192 --batch-size 16 --autotune`, cu RAM suficient. Pe Maxwell (Quadro M1000M) folosește PyTorch `cu126` și `cupy-cuda12x`, apoi rulează `phonolab doctor --output runs/doctor.json`, care verifică build-urile, paritatea cu CPU Float64 și debitul pe placă ([Etapa 3](docs/ETAPA-3.md)). Comenzile CPU funcționează și pe un sistem care nu are un stack CUDA compatibil.

### TRAIN și DISCOVER

```powershell
& $py -m phonolab train --dataset foneme --results runs/train --device cpu --windows 128,480 --flows fast --properties complex --histories 2 --full-spectra-only --operators abs,mul,take:0 --parameters 1 --depth 2 --analysis-ms 15 --experiments 64
& $py -m phonolab discover --dataset foneme --results runs/discover --device cpu --windows 128,480 --workers 2 --autotune --experiments 64
```

`train` alege implicit optimizarea comună. `discover` alege implicit gradientul pentru parametrii AST și clasificator. `--training-mode joint-symbolic --mode adaptive` combină optimizarea comună și propunerile structurale. `--target 'ŋ'` ajustează un detector pentru o singură etichetă și testează fiecare clasă rivală și fiecare control disponibil. Poți repeta `--dataset`.

Pentru analiza la fiecare eșantion folosește `--analysis-hop 1`. Intervalul fluxului spectral lent se configurează cu `--slow-ms`, iar intervalul de decizie cu `--decision-ms`. `--hop` controlează grila spectrală rapidă. `--windows`, `--histories` și `--lags` stabilesc suportul necesar fiecărei formule. Pozițiile fără istoric apar în audit și sunt excluse din optimizare.

### Optimizarea comună 2.1: epoci, checkpoint și reluare exactă

```powershell
$joint = '{"batch_size":512,"micro_batch":"auto","precision":"auto","checkpoint_dir":"runs/train/joint-ckpt"}'
& $py -m phonolab train --dataset foneme --results runs/train --device cpu --windows 128,480 --flows fast --properties complex --histories 2 --full-spectra-only --operators abs,mul,take:0 --parameters 1 --depth 2 --analysis-ms 15 --experiments 16 --joint $joint
& $py -m phonolab resume --results runs/train --device cpu --experiments 16
```

Din 2.6.2 `steps` este implicit `"auto"` (buget adaptiv în epoci); un număr fixează actualizările. Fiecare actualizare folosește `batch_size` observații TRAIN, iar epocile le parcurg pe toate (`observations_seen` în audit). `checkpoint_dir` salvează câte un checkpoint complet per formulă, iar `resume` continuă exact de la ultimul checkpoint (aceleași date și aceeași configurație; altfel este refuzat). Opțiuni utile: `"optimizer":"compare"` (Adam, AdamW, SGD pe același buget), `"population":4` (patru seturi de coeficienți per formulă), `"monitor":"speaker_holdout"`, `"decision":"auto"`, `"sampling":"fixed"` (comportamentul vechi, raportat ca eșantion). Pentru jurnale vechi, comportamentul anterior se păstrează automat; `--input-scale native`, `--decision linear` și `--label-separator none` îl reproduc explicit într-o cercetare nouă.

Etichetele simultane se scriu cu `+` în coloana `phoneme` (de exemplu `a+i`): rândul primește două etichete, nu o clasă nouă `a+i`.

### RESUME și extinderea inventarului

```powershell
& $py -m phonolab resume --results runs/train --device cpu --experiments 64
& $py -m phonolab resume --from-results runs/train --dataset foneme-extinse --results runs/train-extins --device cpu --experiments 128
```

A doua comandă preia structurile indexabile și le antrenează și evaluează de la zero pe noul vocabular. Jurnalul sursă rămâne auditabil, iar dovezile vechi de validare nu sunt preluate. Pentru o gramatică mai largă pe același corpus poți folosi `discover --inherit-results runs/discover` către un director nou. Această opțiune verifică identitatea datelor și configurația de evaluare înaintea reutilizării scorurilor.

### Erori software și reevaluare

O formulă este `rejected` sau `insufficient_evidence` numai dintr-un motiv matematic, care depinde de formulă sau de date: domeniu numeric, trăsături constante sau nefinite, dovezi insuficiente. Orice excepție internă primește statusul `software_error`, nu este o respingere. Jurnalul păstrează etapa, formula și traceback-ul complet (`archive/software_errors.jsonl`, secțiunea „Erori software” din `audit.md`). Când același defect apare la `--software-error-limit` formule (implicit 3), cercetarea se oprește cu cod 2, ca să nu respingă eronat mii de formule.

```powershell
& $py -m phonolab resume --results runs/train --device cpu --retry-software-errors --experiments 0
& $py -m phonolab resume --from-results runs/vechi --dataset foneme --results runs/reevaluare --device cpu --replay-filter "error:too many values to unpack" --experiments 0
```

Prima comandă reevaluează, după remediere, formulele cu eroare software din același jurnal. A doua reevaluează într-un jurnal nou doar formulele unui jurnal vechi selectate de filtru: `software_errors`, `error:TEXT` sau `all`. Formulele selectate nu consumă din `--experiments`. [Remediere 2.6.2](docs/REMEDIERE-2.6.2.md)

### Strategia invarianților: etapa D — ce au în comun fonemele unei unități și ce se schimbă între ele

Etapa D separă sursele de variație pe evenimentele spectrale individuale (componente, grupuri de vârfuri, benzi, tranzienți, regiuni; 1485 de proprietăți pe segment în modurile internal / isolated / context). Este numai pe TRAIN și nu este un clasificator.

Elementele metodei:
- profiluri robuste incrementale: mediană, cuantile, MAD, moduri, ocurență pe trei stări, acoperire pe fonem;
- frecvențe recurente;
- descompunere de tip II pe date dezechilibrate în unitate, fonem, durată, poziție, vecini și interacțiune, cu identificabilitate și componente de varianță vorbitor / înregistrare;
- bootstrap pe unități;
- testul intra-unitate C3 cu BH;
- căutarea automată a relațiilor de anulare (rapoarte, diferențe, distanțe, putere cu λ, niveluri, rate relative, timpi / durată, benzi, multirezoluție), cu descoperire și unități reținute, gardă de colaps și verificare pe ranguri.

Pe corpus (unitate = înregistrare, `UNVERIFIED`) nicio relație nu reduce efectul înregistrării separat de incertitudine pe unitățile reținute.

Revizia D3 (cerințele 21–34; numai TRAIN, `UNVERIFIED`):
- testul relațiilor este un bootstrap pereche, cu IUT peste intrări, brut, ranguri, φ = U/(U+P) și testul fonemului, plus BH. Reducerile artificiale prin umflarea reziduului sunt etichetate separat;
- **din cele 36 de relații promițătoare din D1 nu supraviețuiește niciuna**;
- rerularea, fără limitele de 4 componente și 3 benzi, cu traiectorii complete:
  - 80 799 de relații generate, 6 390 evaluate, 40 reevaluate pe unitățile reținute, 0 confirmate;
  - 4 relații au reducere de tip `TRUE_UNIT_REMOVAL`, dar nu trec IUT + BH;
- trei căi:
  - nativă: 102 proprietăți, dintre care 80 rămân `LABEL` pe unitățile reținute;
  - anulare: 0 relații confirmate;
  - complementară: 12 pași acoperă 277 din 325 de perechi;
- contraste: 284 din 288 de perechi de foneme separate. Nu au fost separate {g, m, n} și {l, ɨ};
- armonice:
  - sita calibrată găsește fracții armonice de 13–21 % (z 3–8), fără f0 impus;
  - raportul 2/1 apare la 0 cenți;
- faza: unghiul `rph` este sensibil la înregistrare, iar `phc` este stabil.

Remedierea C5 și revizia D5 (**neaprobată**; numai TRAIN, `UNVERIFIED`; detalii în [REMEDIERE-C5-D5](docs/REMEDIERE-C5-D5.md)):
- `UNRESOLVED` se pune numai cu dovadă fizică pe rezoluție;
- studiul fragmentării, al pragului absolut și al limitelor estimatorului (1–240 ms);
- evenimente indexate ale traiectoriilor;
- fără limite de rang, triplete sau lanțuri;
- validarea fizică a grupurilor;
- relații între rezoluții neadiacente;
- covarianța erorilor între intrări;
- SE lipsă tratat ca necunoscut, nu ca zero;
- fiabilitatea statistică separată de cea acustică;
- amprentă tranzitivă și registru cu cursor persistent (`--continue-search`).

Pe corpus:
- 157 505 proprietăți, 0 anulări confirmate;
- 4 relații native confirmate exploratoriu, care sunt un singur fenomen și dispar la un buget de 12 000 de relații;
- suita: 615 teste trecute;
- auditul: 115 / 115.

```powershell
python -m phonolab context --dataset D:\date\dataset_foneme --cache runs\context-c5 --output runs\context-train-c5.npz --split train --workers 2
python -m phonolab stage-d --dataset D:\date\dataset_foneme --event-cache runs\evenimente-d5 --events runs\evenimente-train-d5.npz --context-table runs\context-train-c5.npz --output runs\etapa-d5 --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d5-checkpoint
python -m phonolab stage-d --events runs\evenimente-train-d5.npz --context-table runs\context-train-c5.npz --output runs\etapa-d5-continuare --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d5-checkpoint --continue-search 6000
```

Revizia D4 (finalizarea cerințelor parțiale; numai TRAIN, `UNVERIFIED`; starea pe cerință în [STADIU-CERINTE-34](docs/STADIU-CERINTE-34.md)):
- traiectorii complete cu GLS pe covarianța ferestrelor suprapuse (`n_eff ≥ p`) și relații dinamice;
- ordini tri-stare cu limite de margine și lanțuri mixte;
- corespondență fizică între rezoluții, cu scor și grupuri;
- întârzierea de grup și auditul fazei pe 17 transformări;
- inventarul incertitudinii și studiul de perturbare (0 SE subestimate);
- limita fizică a rezoluției (T·Δf < c·b), demonstrată și verificată;
- exclusivitatea pe fonem (AUC, OVL, rival);
- armonice complete;
- checkpoint cu revizii de cod pe fază și registrul relațiilor cu cursor.

Pe corpus:
- 78 498 de trăsături, 101 familii eligibile;
- 0 relații de anulare confirmate;
- 2 relații native noi confirmate pe unitățile reținute compromise;
- pantele sunt fizic nemăsurabile pentru 70–95 % din componente la 16–64 ms;
- ordinile de apariție sunt aproape toate nedecidabile.

```powershell
python -m phonolab stage-d-audit --output runs\audit-etapa-d4.json --seeds 5 --calibration-sims 200
python -m phonolab stage-d --dataset D:\date\dataset_foneme --event-cache runs\evenimente-d4 --events runs\evenimente-train-d4.npz --context-table runs\context-c6.npz --output runs\etapa-d4 --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d4-checkpoint
```

```powershell
python -m phonolab stage-d-audit --output runs\audit-etapa-d3.json --seeds 5 --calibration-sims 200
python -m phonolab stage-d --dataset D:\date\dataset_foneme --event-cache runs\evenimente-d1 --events runs\evenimente-train-d1.npz --context-table runs\context-c6.npz --output runs\etapa-d --workers 4
python -m phonolab stage-d --events runs\evenimente-train-d2.npz --context-table runs\context-c6.npz --output runs\etapa-d3 --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d3-checkpoint --coverage-min-rate 0.5 --coverage-min-rows 5 --coverage-min-units 3 --harmonic-rounds 20
```

[Etapa D](docs/ETAPA-D.md)

### Strategia invarianților: etapa C — instrumentele de măsurare spectrală și temporală

Pentru fiecare înregistrare se păstrează STFT-ul complex original la mai multe rezoluții sincronizate (4–64 ms, pas comun de 1 ms). Din el se măsoară, cu eroarea numerică raportată, frecvența instantanee, timpul reasignat, amplitudinea, faza, panta, curbura, punctele de inflexiune, apariția și dispariția, saltul de fază, relațiile dintre componente, tranzienții și regiunile de energie distribuită. Componentele sunt urmărite fără listă fixă de frecvențe sau număr fix de vârfuri. Unde măsurarea nu e posibilă, punctul este marcat, nu inventat.

```powershell
python -m phonolab measure-audit --output runs\audit-masurare
python -m phonolab measure --dataset .\foneme --results runs\masurare --device cpu
```

Remedierile etapei C adaugă:

- analiza în contextul înregistrării originale: fiecare segment este localizat și verificat în sursa sa; modurile intern / context / izolat;
- descriptori de suprafață, de regiuni și de relații între rezoluții, cu stările ABSENT / PRESENT / UNMEASURABLE;
- ferestre Nuttall și flat-top, rezoluții până la 240 ms;
- praguri de fiabilitate care pot fi numai înăsprite;
- RESUME cu metadate;
- streaming cu memorie limitată.

```powershell
$env:OMP_NUM_THREADS = "1"
python -m phonolab context --dataset .\dataset_foneme --cache runs\context-cache --output runs\context.npz --workers 4
python -m phonolab context-report --table runs\context.npz --output runs\context-raport.json
```

Remedierea integrală a etapei C (C2):
- modul intern analizează numai eșantioanele segmentului, iar valorile nu se schimbă cu exteriorul;
- cache-ul este indexat după hash-ul PCM, configurație, revizie, mod și interval; metadatele se schimbă fără recalcul;
- energia respectă Parseval unilateral; derivatele nu traversează goluri; relațiile între rezoluții se calculează la aceleași momente;
- stările sunt PRESENT / ABSENT / UNMEASURABLE / EXCLUDED, fără praguri artificiale;
- dependența de vecini se testează cu efecte fixe de înregistrare, permutări restrânse, interval bootstrap și BH global.

Remedierea C3 a etapei C:
- dependența de vecini: efecte fixe de înregistrare, covariabile durată și poziție, Wald robust la cluster și wild cluster bootstrap restrâns; calibrat sub autocorelație AR(1) până la ρ = 0,95; efectul este corectat cu covarianța robustă, iar intervalul vine din bootstrap pe unități independente; `inference_status = UNVERIFIED` când unitatea nu este o identitate verificată;
- `long_tracks` cere ≥ 5 puncte curate **consecutive**; continuitatea are descriptori separați (puncte, secvența maximă, durate, întreruperi, acoperire);
- persistența între rezoluții separă persistența confirmată, absența confirmată și comparațiile nemăsurabile, cu acoperire și număr exclus; rapoartele pe vârfuri și energie se calculează numai pe cadrele eligibile.

```powershell
python -m phonolab surface-audit --output runs\audit-suprafete
python -m phonolab context-report --table runs\context-c5.npz --output runs\context-raport-c5.json --min-group 10
python -m phonolab context-report --table runs\context-c6.npz --output runs\context-raport-c6.json --min-group 10 --bootstrap 999 --effect-bootstrap 400 --cluster-by auto
```

[Etapa C](docs/ETAPA-C.md) · [Remedierile etapei C](docs/REMEDIERE-C.md) · [Remedierea integrală a etapei C (C2)](docs/REMEDIERE-C2.md) · [Remedierea C3](docs/REMEDIERE-C3.md) · [Remedierea etapei B](docs/REMEDIERE-B.md)

### Strategia invarianților: etapa B — vorbitori reali, negative, auditul datasetului

Cercetarea se reorientează spre predicate independente pentru fiecare fonem ([arhitectura](docs/ARHITECTURA-INVARIANTI.md)). Etapa B pregătește datele:

```powershell
python -m phonolab speakers --dataset .\foneme --common-voice D:\cv\ro\validated.tsv --clips D:\cv\ro\clips --report runs\speakers
python -m phonolab negatives --format esc50 --source D:\date\ESC-50-master --output .\negative\esc50 --accept-license "CC BY-NC 3.0"
python -m phonolab dataset-audit --dataset .\foneme --dataset .\negative\esc50 --output runs\audit-dataset
```

- `speakers` leagă segmentele de conturile `client_id` din tabelele Common Voice (dovezi textuale și, opțional, potrivire audio). Nu inventează identități.
- `negatives` importă ESC-50, FSD50K, MUSAN sau înregistrări proprii, cu licența verificată, vorbirea exclusă și roluri separate pentru descoperire, validare și final.
- `dataset-audit` raportează unitatea de analiză (persoane sau înregistrări-sursă), scurgerile, acoperirea, calitatea, negativele, limitele statistice pe unități independente și independența unui corpus final nou.

[Etapa B](docs/ETAPA-B.md)

### Optimizare adaptivă și optimizare neconcludentă (2.6.2)

Optimizarea comună nu mai cere `steps`, `learning_rate` sau `patience`:

- bugetul se calculează în epoci, cu minim 2 epoci înainte de orice oprire sau restart;
- rata de învățare se alege printr-o sondă scurtă pe monitorul TRAIN;
- oprirea are loc pe platou.

Valorile explicite rămân acceptate. Fiecare decizie se înregistrează în `optimizer.adaptive`, iar verdictul în `optimizer.convergence`. O decizie constantă (ponderi zero) nu este niciodată raportată ca optimizare convergentă.

O formulă respinsă cu optimizarea neconvergentă primește statusul `optimization_inconclusive`, nu `rejected`:

```powershell
& $py -m phonolab resume --results runs/train --device cpu --retry-inconclusive --experiments 0
& $py -m phonolab resume --from-results runs/vechi-2.6.1 --dataset foneme --results runs/reevaluare --device cpu --replay-filter inconclusive --joint '{}' --experiments 0
```

A doua comandă reevaluează un jurnal 2.6.1: erorile software, optimizările neconcludente și respingerile cu starea inițială selectată. Optimizarea este automată (`--joint '{}'` înlocuiește vechile `steps`/`learning_rate`/`patience`). Un jurnal scris de altă revizie a algoritmului nu se reia direct. [Remediere 2.6.2 — optimizator](docs/REMEDIERE-2.6.2-OPTIMIZATOR.md)

### Calibrare, TEST și controale

```powershell
& $py -m phonolab calibrate --results runs/train --device cpu --permutations 999
& $py -m phonolab nested --results runs/train --device cpu --group speaker --experiments 32
& $py -m phonolab nested --results runs/train --device cpu --group source --experiments 32
& $py -m phonolab test --results runs/train --device cpu
& $py -m phonolab report --results runs/train
```

Pragurile se ajustează pe o subpartiție VALIDATION separată după proveniență. Comanda `calibrate` rulează controlul cu etichete permutate pe subpartiția de evaluare. `--all-formulas` compară maximul familiei de modele. `nested` reia selecția structurală în pliurile eligibile. `test` fixează formula și manifestul TEST. Pentru un corpus independent separat, folosește `test --external --dataset foneme-externe --results runs/train --device cpu`.

Rapoartele includ fiecare direcție a confuziei, controalele fără vorbire, cea mai slabă condiție, marjele, abținerile, acoperirea și comparațiile cu predicții triviale, durată și padding. Rapoartele de proveniență separă natural, TTS, sintetic și necunoscut.

### Ablații și distilare

```powershell
& $py -m phonolab ablate --source-results runs/train --results runs/ablatii --device cpu --experiments 32
& $py -m phonolab distill --results runs/train --device cpu --max-candidates 1000 --max-terms 4
```

A–E folosesc același prefix structural. F explorează adaptiv în aceeași gramatică. Toate variantele folosesc aceleași partiții. Distilarea ajustează un student simbolic din scorurile TRAIN și raportează fidelitatea separat pe VALIDATION. [Matematica optimizării](docs/OPTIMIZARE.md)

### EXPORT și recunoaștere cauzală

```powershell
& $py -m phonolab export --results runs/train --format json --output runs/train/productie.json
& $py -m phonolab export --results runs/train --format json --output runs/train/diagnostic.json --experimental
& $py -m phonolab stream --model runs/train/diagnostic.json --wav foneme/wav/1.wav --chunk 512
```

Exportul implicit cere o dovadă independentă strictă aplicabilă coeficienților și vocabularului curent. Exportul diagnostic necesită `--experimental` și marchează statutul în artefact. Formatele sunt JSON, binar, Python și subseturile documentate C/C++ și fixed-point. Fluxul poate produce `UNKNOWN`, `AMBIGUOUS` sau `INSUFFICIENT_HISTORY`. [Rulare și export nativ](docs/RULARE.md)

## BENCHMARK al optimizatorului comun

```powershell
& $py -m phonolab benchmark --joint --device cpu --joint-steps 80 --output runs/joint-bench.json
& $py -m phonolab benchmark --joint --device cuda:0 --gpu-count 2 --joint-steps 80 --joint-options '{"precision":"auto","micro_batch":"auto"}' --output runs/joint-bench-gpu.json
& $py bench/joint_benchmark.py --package-root <director-cu-phonolab-vechi> --legacy --steps 80 --output runs/joint-bench-vechi.json
```

Corpusul sintetic dificil (clase cu anvelope aleatoare, vorbitori cu deformare de frecvență, ton, înclinare spectrală și câștig, condiții zgomot, șoaptă, ecou și suprapuneri cu două etichete) are TRAIN, VALIDATION și TEST disjuncte pe vorbitori. Aceeași generare și aceeași evaluare se aplică și pachetului vechi. Rezultatele sunt sintetice. [Remediere 2.1](docs/REMEDIERE-2.1.md)

## Reproducerea auditului

Corpusul măsurat se găsește și în `examples/ipa-sintetic`.

```powershell
& $py -m phonolab synth --output runs/corpus-control --speakers 24 --sample-rate 8000 --labels 'ʃ,t͡ʃ,ɾ̃' --repeats 2
& $py -m phonolab train --dataset runs/corpus-control --results runs/joint-control --device cpu --windows 128 --flows fast --properties complex --histories 2 --full-spectra-only --depth 1 --parameters 1 --operators mul,abs --constant-grid 0:0:1 --experiments 8 --analysis-ms 15 --joint '{"steps":12,"rank":1}'
& $py -m phonolab ablate --source-results runs/joint-control --results runs/ablatii-control --device cpu --experiments 12 --batch-size 4
& $py -m phonolab nested --results runs/joint-control --device cpu --experiments 5 --max-folds 2
& $py -m phonolab calibrate --results runs/joint-control --device cpu --permutations 29
& $py -m phonolab test --results runs/joint-control --device cpu
```

[Arhitectura invarianților](docs/ARHITECTURA-INVARIANTI.md) · [Etapa B: vorbitori reali și negative](docs/ETAPA-B.md) · [Remedierea etapei B](docs/REMEDIERE-B.md) · [Etapa C: măsurare multirezoluție](docs/ETAPA-C.md) · [Remedierile etapei C](docs/REMEDIERE-C.md) · [Remedierea integrală C2](docs/REMEDIERE-C2.md) · [Remedierea C3](docs/REMEDIERE-C3.md) · [Etapa D: unitate vs fonem](docs/ETAPA-D.md) · [Remedierea C5 / D5](docs/REMEDIERE-C5-D5.md) · [Remediere 2.1](docs/REMEDIERE-2.1.md) · [Etapa 1: acumulare exactă](docs/ETAPA-1.md) · [Etapa 2: cercetare comună și invarianță](docs/ETAPA-2.md) · [Etapa 3: Quadro M1000M](docs/ETAPA-3.md) · [Etapa 4: pipeline GPU](docs/ETAPA-4.md) · [Etapa 5: Fourier incremental](docs/ETAPA-5.md) · [Etapa 6: fuziune de kerneluri](docs/ETAPA-6.md) · [Remediere 2.6.1](docs/REMEDIERE-2.6.1.md) · [Remediere 2.6.2: M1000M real, D2H, precizie, UTF-8](docs/REMEDIERE-2.6.2.md) · [Arhitectură](docs/ARHITECTURA.md) · [Matematică](docs/MATEMATICA.md) · [Optimizare](docs/OPTIMIZARE.md) · [Audit](docs/AUDIT.md) · [Limitări](docs/LIMITARI.md)
