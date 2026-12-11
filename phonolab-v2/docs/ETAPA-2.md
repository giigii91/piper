# Etapa 2 — Optimizarea cercetării și autocorectarea matematică (2.2.0)

## 1. Ce era greșit sau lipsea

| Problemă găsită | Efect |
|---|---|
| Motorul de cercetare (`research.py`) apela `fit_joint` câte o formulă; `fit_joint_many` nu era folosit nicăieri în afara testelor | pentru fiecare formulă se recitea audio-ul TRAIN și se reextrăgeau toate intrările STFT |
| În `fit_joint_many`, membrul formulei *i* primea seed-ul *i* | o formulă antrenată în grup dădea alt rezultat decât singură (matricile de rang redus au inițializare aleatoare) |
| Verificarea gradientului prin diferențe finite rula doar pentru primul membru | celelalte formule din grup nu erau verificate |
| O formulă invalidă (domeniu numeric, ieșiri constante) oprea tot grupul | gruparea nu era utilizabilă în căutarea exhaustivă |
| Documentația afirma că transferul și FFT-ul se plătesc o dată pe lot | în cod, fiecare membru citea din nou rândurile și recalcula RFFT-ul |
| Reluarea dintr-un checkpoint era refuzată dacă se schimba `micro_batch` sau `checkpoint_every` | după etapa 1 acestea nu mai schimbă valorile optimizate |
| Nu exista nicio măsură a celei mai slabe perechi de clase în benchmark sau în jurnal | optimizarea și selecția vedeau doar media |
| Relația descoperită era evaluată numai prin clasificator | o separare datorată clasificatorului (sau vorbitorului) nu se distingea de o relație a formulei |

## 2. Ce s-a implementat

### 2.1 `fit_joint_many` integrat în motorul principal
- `Experiment._joint_models` antrenează împreună toate formulele dintr-un bloc de căutare care folosesc **același set de terminale**: audio-ul se citește o dată, intrările se extrag o dată, iar în fiecare pas toate formulele primesc același lot. Opțiunea `group_size` din `--joint` limitează mărimea grupului (`0` = tot blocul, `1` = câte o formulă, ca înainte).
- Fiecare formulă din grup este inițializată exact ca singură (seed după indexul din populație, nu după poziția în grup), își are propriul optimizator, propria stare cea mai bună și propria verificare a gradientului. Cu Float64, rezultatul fiecărei formule este identic cu `fit_joint` separat (testat: urma pierderii la 10⁻¹⁰ relativ, aceeași stare selectată, aceleași coeficienți).
- `errors="collect"`: o formulă care iese din domeniu, are ieșiri constante sau eșuează în timpul antrenării este returnată ca excepție și marcată `rejected` în jurnal; celelalte continuă.
- Partajarea intrărilor: într-un pas (și într-o evaluare a monitorului) fiecare micro-lot este citit și transformat RFFT o singură dată pentru toți membrii și pentru ambele treceri ale acumulării exacte, în limita `input_cache_mb` (automat: un lot statistic sau un pas de monitor, plafonat la 15% din VRAM liberă / 20% din RAM; în cercetare cel mult un sfert din bugetul de memorie). Tensorii reutilizați sunt aceleași valori, deci rezultatele sunt identice bit cu bit cu și fără cache (testat).
- Reluarea dintr-un checkpoint ignoră acum cheile care nu schimbă valorile: `resume`, `stop_after`, `input_cache_mb`, `micro_batch`, `checkpoint_every`.

### 2.2 Mai multe formule, matrici și vorbitori simultan
- Formule: grupul de mai sus; populațiile de coeficienți (`population`) rămân disponibile.
- Matrici: fiecare membru are matricile spectrală și temporală proprii (rang `rank`), optimizate simultan cu deformările, câștigul, faza, AST-ul și decizia.
- Vorbitori: loturile sunt eșantionate pe înregistrări, stratificat pe clase. Pe benchmarkul sintetic, fiecare lot de 512 rânduri conține 10–11 din cei 11 vorbitori TRAIN pentru fiecare clasă, deci termenii de stabilitate pe vorbitor și de invarianță a reprezentării sunt calculați simultan pe aproape toți vorbitorii, exact (etapa 1).

### 2.3 Cea mai slabă pereche de clase
- Optimizare comună: doi termeni noi, ambii netezi și exacți pe lot:
  - `decision_worst_pair`: log-mean-exp (temperatura 0,25) peste perechile de clase al pierderii de ordonare `softplus(l_b − l_a)`, mediată pe rândurile fiecărei clase și pe ambele direcții;
  - `representation_worst_pair`: același maxim neted peste perechi al penalizării de separare a centroizilor din reprezentare.
- Decizia clasică (`fit_model`, folosită implicit de DISCOVER): termenul `worst_pair`, cu derivată analitică (verificată prin diferențe finite).
- Măsurare: benchmarkul raportează acum acuratețea celei mai slabe perechi, media pe perechi și cea mai slabă clasă (recall). Jurnalul de cercetare înregistrează `weakest_pair` (perechea cu cea mai mică rată echilibrată pe ferestre în VALIDATION), iar raportul de invarianță conține perechea cea mai apropiată în reprezentare.
- **Ponderea implicită a termenilor noi este 0**, fiindcă măsurătorile (secțiunea 3.3) nu au arătat un câștig. *Proveniență (INT-03, L11):* decizia a fost luată după citirea coloanelor VAL și TEST ale benchmarkului sintetic istoric; scorurile TEST de acolo nu constituie dovadă independentă pentru valoarea implicită (vezi nota de la finalul secțiunii 3.3 și `phonolab.selection.DEFAULT_PROVENANCE`). Se activează explicit, de exemplu `--objective '{"worst_pair":0.3}'` sau `"objective":{"decision_worst_pair":0.1}` în `--joint`.

### 2.4 Verificarea relațiilor invariante înaintea clasificatorului
`phonolab/invariance.py` examinează ieșirile formulei pe TRAIN fără niciun clasificator (doar centroizi de clasă):
- raportul Fisher, cea mai slabă pereche (distanța centroizilor raportată la dispersie);
- fracțiunea din varianța din interiorul clasei explicată de vorbitor și, separat, de condiția de înregistrare;
- acuratețea nearest-centroid cu un vorbitor exclus, comparată cu șansa (clasa cea mai frecventă);
- test de permutare a etichetelor între înregistrări întregi (19 permutări; p minim 0,05).

`verified` cere acuratețe peste șansă și p ≤ 0,05. Raportul se înregistrează pentru fiecare candidat (`invariance` în jurnal): pe calea clasică, înainte de antrenarea deciziei; pe calea comună, pe reprezentarea învățată, înainte de validare. Cu `--invariance-gate`, formulele neverificate sunt respinse fără să mai fie antrenat clasificatorul. Poarta este **opțională**: pe un corpus cu 4 vorbitori TRAIN și 12 înregistrări, chiar și formula cu macro-F1 de validare 1,0 a avut p = 0,15, fiindcă testul pe înregistrări nu poate fi semnificativ cu atât de puține înregistrări.

### 2.5 Convergență
- Media exponențială a parametrilor (Polyak): `average` (de exemplu 0,9). La fiecare evaluare, monitorul notează și starea mediată, iar cea mai bună dintre stările curentă și mediată devine candidată pentru starea selectată; antrenarea continuă din iterația curentă. Media este salvată în checkpoint (reluare exactă, testat). Rezultatele măsurate sunt în secțiunea 3.4.
- Gradient exact (etapa 1), aceleași loturi pentru toate formulele, verificare de gradient pentru fiecare formulă.

### 2.6 Explorarea sistematică a domeniilor finite
Gruparea are loc numai în interiorul blocului curent al cursorului. Ordinea canonică, cursorul, reluarea și echivalențele demonstrate rămân neschimbate. Testul nou verifică faptul că toate cele 13 formule ale domeniului sunt încercate, în ordine (`finite_index` 0…12), și că statusurile, pierderile și scorurile sunt identice între rularea grupată și cea câte o formulă.

### 2.7 Reutilizarea FFT și a subexpresiilor
- Calea clasică: deja exista (uniunea terminalelor unui bloc se extrage o dată per înregistrare, iar `evaluate_many` reutilizează subexpresiile comune între formule).
- Calea comună: extragere o dată per grup, RFFT o dată per micro-lot pentru toți membrii și ambele treceri. Subexpresiile repetate din aceeași formulă erau deja memorate în `_torch_evaluate`. Între formule diferite nu există subexpresii comune după lege, fiindcă fiecare formulă are propria lege spectrală, deci reutilizarea lor nu ar fi echivalentă matematic.

## 3. Măsurători

### 3.1 Echivalență
- Grup față de formule separate (test, 3 formule, micro-loturi de 10 din 24): urma pierderii, pierderea finală și coeficienții sunt egali la 10⁻¹⁰ / 10⁻⁸ relativ; pasul selectat este același.
- Cu și fără cache: identic bit cu bit.
- Cercetare joint, 13 formule, corpus sintetic 24 de vorbitori: 2.1.1 (câte o formulă), 2.2.0 grupat și 2.2.0 cu `group_size=1` produc aceleași statusuri, aceleași pierderi și aceleași scoruri (identice bit cu bit).

### 3.2 Viteză (CPU, 4 nuclee)

| Măsurătoare | Înainte | După |
|---|---:|---:|
| Motor comun, 6 formule × 40 de pași, 2 fire: separat → `--together` | 43,4 s | 41,4 s (−4,5%) |
| Cercetare joint, 13 formule (4 antrenate), 80 de pași: 2.1.1 → 2.2.0 grupat | 17,9 / 19,3 s | 19,3 / 16,6 s (în limita zgomotului) |

Profilul unui pas (512 rânduri, F1) explică câștigul mic: citirea și RFFT-ul costă 1,3 ms, trecerea înainte prin legea spectrală 44 ms, iar pasul complet 108 ms. În cercetare, antrenarea reprezintă ~90% din timp și extragerea intrărilor ~0,5% (corpus sintetic scurt). Partajarea elimină munca duplicată, dar pe CPU partea dominantă este legea fiecărei formule, care nu se poate partaja. O variantă vectorizată a interpolării cubice (un singur gather pe partea reală/imaginară) a fost măsurată de 3 ori mai lentă și nu a fost adoptată. Pe GPU nu a fost măsurat nimic.

### 3.3 Cea mai slabă pereche

Optimizare comună, benchmark sintetic, 6 formule, 3 seed-uri, 80 de pași, medii pe formule și seed-uri:

| Ponderi (`decision_worst_pair`, `representation_worst_pair`) | VAL acuratețe | TEST acuratețe | TEST cea mai slabă pereche | TEST cea mai slabă clasă |
|---|---:|---:|---:|---:|
| 0, 0 (implicit) | 0,613 | 0,663 | 0,640 | 0,295 |
| 0,1, 0,1 | 0,575 | 0,609 | 0,640 | 0,312 |
| 0,1, 0 | 0,596 | 0,660 | 0,634 | 0,317 |
| 0, 0,1 | 0,557 | 0,605 | 0,619 | 0,247 |
| 0,03, 0,03 | 0,595 | 0,632 | 0,620 | 0,262 |

Decizie clasică pe ieșirile fixe ale celor 6 formule, 3 seed-uri:

| `worst_pair` | TEST acuratețe | TEST cea mai slabă pereche | TEST cea mai slabă clasă |
|---|---:|---:|---:|
| 0 (implicit) | 0,4177 | 0,5838 | 0,2109 |
| 0,1 | 0,4174 | 0,5845 | 0,2106 |
| 0,3 | 0,4173 | 0,5867 | 0,2135 |

Concluzie: pe acest corpus, termenii pentru perechea cea mai slabă nu îmbunătățesc perechea cea mai slabă, iar termenul de reprezentare scade acuratețea. De aceea sunt dezactivați implicit și rămân disponibili pentru date reale, unde efectul trebuie măsurat.

**Proveniență (INT-03, adăugat în L11; tabelele de mai sus rămân neschimbate).** Ambele valori implicite (`end_to_end.WORST_PAIR_DEFAULT` pentru optimizarea comună și `optimize.WORST_PAIR_WEIGHT` pentru decizia clasică) au fost păstrate la 0 printr-o decizie umană luată după citirea acestor tabele, care conțin scorurile TEST ale benchmarkului sintetic (`jointbench`, 6 clase, 18 vorbitori, 6 formule, seed-urile 0–2). Rezultatele rămân atribuite condițiilor în care au fost obținute; TEST a participat la alegere, deci nu este dovadă independentă pentru valori. Ce spune VAL singur, recalculat din aceleași fișiere arhivate (`rezultate-2.1/etapa-2/worst-pair/`):

| Decizie | Ponderi | VAL acuratețe | VAL cea mai slabă pereche |
|---|---|---:|---:|
| comună | 0, 0 | 0,613 | — |
| comună | 0,1, 0 / 0,03, 0,03 / 0,1, 0,1 / 0, 0,1 | 0,596 / 0,595 / 0,575 / 0,557 | — |
| clasică | 0 | 0,4071 | 0,5742 |
| clasică | 0,1 | 0,4078 | 0,5765 |
| clasică | 0,3 | 0,4085 | 0,5805 |

Pentru optimizarea comună, regula „maxim pe VAL” alege tot 0. Pentru decizia clasică, maximul exact pe VAL ar fi 0,3, dar diferențele sunt de cel mult 0,0014 în acuratețe, fără estimare a incertitudinii; valoarea 0 se sprijină pe „niciun efect măsurabil”, nu pe o selecție doar pe VAL. Valoarea implicită nu se schimbă. `phonolab.selection.select_worst_pair_weight` alege ponderea citind doar TRAIN (antrenare) și VAL (scor); setul final nu îi este transmis. `phonolab.selection.FROZEN_FINAL_SET` rezervă un set sintetic separat (seed-urile 1000–1002, disjuncte de 0–2) pentru o comparație independentă viitoare, care nu a fost rulată.

### 3.4 Media parametrilor

Același benchmark (6 formule, 3 seed-uri, 80 de pași, `--together`). Monitorul evaluează la fiecare control și starea curentă, și media Polyak, și o păstrează pe cea mai bună pe VAL:

| `average` | VAL acuratețe | VAL cea mai slabă pereche | TEST acuratețe | TEST cea mai slabă pereche | TEST cea mai slabă clasă | Stări selectate = medie | Timp total (3 seed-uri, câte 3 rulări în paralel) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 (implicit) | 0,613 | 0,625 | 0,663 | 0,640 | 0,295 | — | 328 s |
| 0,9 | 0,617 | 0,638 | 0,664 | 0,636 | 0,280 | 10 / 18 | 417 s |
| 0,97 | 0,615 | 0,631 | 0,663 | 0,640 | 0,295 | 1 / 18 | 428 s |

Cu `average` = 0 (rularea `base`, seed 0), rezultatele sunt identice bit cu bit cu cele de dinainte de introducerea mediei. Media 0,9 crește puțin VAL (cea pe care se selectează), dar nu și TEST, iar evaluarea dublă costă ~27–30% timp. Rămâne dezactivată implicit și se activează cu `--joint '{"average":0.9}'`.

## 4. Teste noi

| Test | Verifică |
|---|---|
| `test_group_fit_equals_separate_fits_and_shares_inputs` | grup = formule separate; verificare de gradient pentru fiecare formulă; cache folosit |
| `test_group_fit_without_cache_is_identical` | identitate bit cu bit cu și fără partajarea intrărilor |
| `test_group_fit_isolates_a_formula_outside_its_domain` | `errors="raise"` vs `"collect"`; formulele valide nu sunt afectate |
| `test_joint_research_fits_formulas_of_one_terminal_set_together` | cercetare: domeniu complet, în ordine, rezultate identice grupat vs câte una |
| `test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair` | maxim neted; gradientul se concentrează pe perechea confundată |
| `test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair` | derivata analitică a termenului clasic = diferențe finite |
| `test_micro_batch_accumulation_is_exact_for_every_term_and_gradient` | extins cu cei doi termeni noi |
| `tests/test_invariance.py` (5 teste) | relație invariantă verificată; vorbitorul nu e confundat cu o invariantă; etichete fără legătură resping; rânduri multi-etichetă/nefinite excluse; ieșiri constante |
| `test_invariance_is_verified_before_the_classifier_and_can_gate_formulas` | cercetare: raport înaintea clasificatorului; poarta respinge fără a antrena decizia |
| `test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume` | media evaluată de monitor; reluare exactă |
| `test_command_line_mappings_survive_powershell_quote_stripping` | `--joint`/`--objective` fără ghilimele (PowerShell 5.1), `@fisier.json`, erori clare |

Suita completă: 158 de teste trecute, 3 omise (CUDA, fără GPU).

## 5. Limitări

- Câștigul de viteză din grupare este mic pe CPU (−4,5% în motorul comun, nemăsurabil în cercetare pe corpusul sintetic), fiindcă legea spectrală a fiecărei formule domină. Pe date reale lungi, extragerea poate cântări mai mult; nu a fost măsurat.
- Precizia Float32 se acceptă pentru tot grupul doar dacă trece pentru toate formulele (cea mai strictă formulă decide). Echivalența grup = separat este garantată numai în Float64.
- Termenii pentru perechea cea mai slabă sunt dezactivați implicit: pe datele sintetice nu au adus câștig.
- Poarta de invarianță cere suficiente înregistrări și vorbitori TRAIN; cu puține înregistrări, testul de permutare nu poate atinge p ≤ 0,05 și ar respinge și formule bune. Fracțiunea de vorbitor este deplasată în sus cu aproximativ 1/(rânduri per celulă vorbitor×clasă).
- Jurnalele create înainte de 2.2.0 se reiau fără termenii noi (pondere 0 setată explicit) și fără poartă.
- Media parametrilor este dezactivată implicit (fără câștig pe TEST, +27–30% timp).
- Nimic nu a rulat pe GPU. În `_RowStore` am observat că bufferul pinned alternant este rescris din CPU fără să se aștepte terminarea copiei asincrone anterioare din același slot; corecția aparține punctului 4 (pipeline GPU) și nu a fost făcută aici.

## 6. Comenzi PowerShell

Windows PowerShell 5.1 (și PowerShell 7 înainte de 7.3) elimină ghilimelele duble din argumentele transmise programelor externe, deci `'{"steps":80}'` ajungea în Python ca `{steps:80}` și era respins. Din 2.2.0, `--joint`, `--objective`, `--options` și celelalte argumente JSON acceptă și forma fără ghilimele (`{steps:80,average:0.9}`), precum și `@fisier.json`. Pentru valori text care conțin `:` `,` `{` `}` (de exemplu căi Windows cu literă de unitate) folosiți `@fisier.json`. Comenzile din `REMEDIERE-2.1.md` funcționează acum și în PowerShell 5.1.

```powershell
cd .\phonolab-v2
python -m venv .venv
$py = if ($IsLinux) { './.venv/bin/python' } else { '.\.venv\Scripts\python.exe' }
& $py -m pip install -r requirements.txt
& $py -m pip install -e .
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cpu
New-Item -ItemType Directory -Force runs | Out-Null
# Testele etapei 2
& $py -m pytest -q tests/test_end_to_end.py -k "group or worst_pair or averaging or accumulation_is_exact"
& $py -m pytest -q tests/test_invariance.py tests/test_optimize.py
& $py -m pytest -q tests/test_pipeline.py -k "joint_research or invariance"
# Toată suita
& $py -m pytest -q
# Motorul comun: formule separate vs împreună (aceleași rezultate, timp total)
& $py bench/joint_benchmark.py --seed 0 --steps 40 --threads 2 --output runs/etapa2-separat.json
& $py bench/joint_benchmark.py --seed 0 --steps 40 --threads 2 --together --output runs/etapa2-impreuna.json
# Cea mai slabă pereche (pondere activată explicit) și media parametrilor
& $py bench/joint_benchmark.py --seed 0 --steps 80 --threads 1 --together --objective '{"decision_worst_pair":0.1}' --output runs/etapa2-worst-pair.json
& $py bench/joint_benchmark.py --seed 0 --steps 80 --threads 1 --together --options '{"average":0.9}' --output runs/etapa2-average.json
# Decizia clasică cu termenul worst_pair
& $py docs/rezultate-2.1/etapa-2/classic_worst_pair.py runs/etapa2-clasic.json
# Cercetare joint grupată, cu raport de invarianță și poartă
& $py -m phonolab synth --output runs/synth16 --speakers 16 --repeats 2 --sample-rate 16000
& $py -m phonolab discover --dataset runs/synth16 --results runs/etapa2-joint --device cpu --training-mode joint --windows 128 --flows fast --properties complex --histories 2 --full-spectra-only --operators abs,abslog,mean --depth 1 --experiments 13 --batch-size 13 --joint '{"steps":80}'
& $py -m phonolab discover --dataset runs/synth16 --results runs/etapa2-poarta --device cpu --windows 32 --properties amplitude --flows fast --analysis-ms 5 --bin-stride 8 --depth 0 --experiments 7 --invariance-gate
```
