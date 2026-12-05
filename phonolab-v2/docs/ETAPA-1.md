# Etapa 1 — Acumularea exactă a gradientului pe micro-loturi (2.1.1)

## 1. Defectul

În 2.1.0, `_update` calcula **separat** toți termenii funcției de eroare pentru fiecare micro-lot și apoi îi media cu ponderea masei micro-lotului. Pentru termenii aditivi (clasificare, fals pozitive/negative, marja `separation`, regularizări) această medie este exactă. Pentru termenii care depind de **mai multe observații simultan**, media nu este funcția de eroare a lotului:

| Termen | De ce nu este aditiv |
|---|---|
| `representation_separation` | distanțe între centroizii claselor raportate la dispersia din interiorul clasei; un micro-lot cu o singură clasă nu are nicio pereche de clase ⇒ termen 0 |
| `representation_speaker` | variația centroizilor vorbitorilor din interiorul fiecărei clase |
| `speaker_stability`, `condition_stability`, `paired_stability` | varianțe imbricate ale logit-urilor pe grupuri |
| `worst_group` | `logsumexp` peste mediile grupurilor |
| `temporal` | perechi de cadre din aceeași înregistrare |

`engine.chunks()` sortează rândurile după înregistrare, deci micro-lotul tipic conține o singură clasă: separarea dintre clase dispărea complet (0 în locul valorii lotului complet), iar gradientul legii spectrale era greșit. Același calcul pe bucăți era folosit și de `evaluate()`, adică **la selecția celei mai bune stări** și la **multiplicatorii de echilibrare** a termenilor: monitorul și echilibrarea erau și ele afectate, chiar și atunci când lotul de antrenare încăpea într-un singur micro-lot.

Valoarea concretă din audit (0,117783 pentru lotul complet și 0,000000 pentru micro-loturi) provine din datele utilizatorului, care nu sunt disponibile în acest mediu, deci nu a fost repetată numeric. Același fenomen a fost reprodus pe corpusul sintetic (secțiunea 3) și într-un test automat în care micro-loturile de 3 rânduri dau separare 0,0.

## 2. Corecția: VJP în două treceri la granița trăsăturilor

Funcția de eroare se scrie $L = \ell(Z(\theta_T), \theta_D)$, unde $Z = [z_1;\dots;z_B]$ sunt trăsăturile tuturor rândurilor lotului (lege spectrală + AST, parametri $\theta_T$), iar $\ell$ include decizia ($\theta_D$) și toți termenii, aditivi sau nu. Fiecare rând $z_i$ depinde numai de observația sa, deci

$$\frac{\partial L}{\partial \theta_T} = \sum_{m}\Big(\frac{\partial Z_m}{\partial \theta_T}\Big)^{\!\top} \frac{\partial \ell}{\partial Z_m}.$$

Implementarea (`_Engine.batch_objective`, [cod](../phonolab/end_to_end.py)):

1. **Trecerea 1** — trăsăturile fiecărui micro-lot fără graf (`no_grad`), concatenate într-un $Z$ de dimensiune rânduri × lățime.
2. $\ell(Z, \theta_D)$ se calculează **o singură dată pe întregul lot**; `backward` dă gradientul exact pentru decizie și $G = \partial \ell / \partial Z$.
3. **Trecerea 2** — fiecare micro-lot se recalculează cu graf și se propagă `features.backward(G_m)`; gradientele legii și ale AST se acumulează exact.

Rezultatul este egal cu gradientul lotului complet prin regula lanțului, indiferent de împărțire; diferențele rămase sunt doar de rotunjire (ordinea sumelor). Costul: o trecere înainte suplimentară per micro-lot și memorie pentru $Z$ (rânduri × lățimea trăsăturilor, mică față de spectre). Când lotul încape într-un micro-lot, se face o singură trecere, ca înainte.

Tot prin `batch_objective` trec acum `evaluate()` (monitorul celei mai bune stări și echilibrarea termenilor), EMA de standardizare (calculată acum din $Z$ al lotului complet, cu parametrii de dinaintea pasului, fără trecere suplimentară; înainte folosea doar primul micro-lot, după pas; EMA este dezactivată implicit, `ema=0`) și tratarea OOM (gradientele se golesc, micro-lotul se înjumătățește, lotul statistic rămâne același, iar recalcularea dă același rezultat exact). Diagnosticul rulării raportează `accumulation.method` (`exact_two_pass_feature_vjp` / `single_pass_whole_batch`), numărul de micro-loturi în două treceri și schimbările de micro-lot după OOM.

## 3. Înainte și după

### 3.1 Un pas, același lot de 512 rânduri, același punct de pornire

F2 `mean(abslog(x))`, corpus sintetic (6 clase, 18 vorbitori), `fit_joint` cu `steps=1`:

| micro-lot | 2.1.0 pierdere | 2.1.0 `representation_separation` | 2.1.0 `representation_speaker` | 2.1.1 pierdere | 2.1.1 `representation_separation` | 2.1.1 `representation_speaker` |
|---:|---:|---:|---:|---:|---:|---:|
| 512 | 0,975899 | 4,686718 | 0,357544 | 0,946857 | 4,686718 | 0,357544 |
| 128 | 0,974145 | 3,792842 | 0,368540 | 0,946857 | 4,686718 | 0,357544 |
| 64 | 0,945240 | 2,685587 | 0,419002 | 0,946857 | 4,686718 | 0,357544 |

Norma gradientului pe grupuri de parametri (F2):

| grup | 2.1.0 (512 / 128 / 64) | 2.1.1 (512 / 128 / 64) |
|---|---|---|
| deformare frecvență | 0,580 / 0,0815 / 0,155 | 0,428 / 0,428 / 0,428 |
| amplitudine | 0,837 / 0,0593 / 0,0699 | 0,617 / 0,617 / 0,617 |
| matrice spectrală | 0,00397 / 0,00120 / 0,00119 | 0,00292 / 0,00292 / 0,00292 |
| matrice temporală | 0,00233 / 0,00093 / 0,00081 | 0,00172 / 0,00172 / 0,00172 |
| ponderi clasificator | 0,1291 / 0,1289 / 0,1286 | 0,1291 / 0,1291 / 0,1291 |

În 2.1.0 gradientul legii spectrale varia cu până la 93% în funcție de micro-lot. În 2.1.1 diferența relativă maximă între micro-loturi este 6,4 × 10⁻¹⁴ (rotunjire). Diferența dintre 2.1.0 și 2.1.1 și la micro-lotul 512 provine din multiplicatorii de echilibrare, calculați în 2.1.0 pe bucăți de 512 rânduri ale monitorului de ~2000 de rânduri. F6 `abslog(row2(x))` dă de asemenea termeni și gradiente identice la 512/128/64. [Date brute](rezultate-2.1/etapa-1/)

### 3.2 Teste automate noi ([tests/test_end_to_end.py](../tests/test_end_to_end.py))

| Test | Ce verifică |
|---|---|
| `test_micro_batch_accumulation_is_exact_for_every_term_and_gradient` | micro-loturi 13, 7, 3, 1 față de lotul întreg, pe o stare perturbată; toți termenii neaditivi sunt activi (> 10⁻⁸); termeni la 10⁻¹² relativ, gradiente la 10⁻¹⁰ × max\|g\| |
| `test_previous_per_micro_batch_averaging_is_detected_as_wrong` | media veche pe micro-loturi dă `representation_separation` = 0,0, sub valoarea exactă |
| `test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective` | derivata direcțională din gradientul pe micro-loturi = diferențe finite ale funcției lotului complet (pas 10⁻⁶, toleranță 10⁻⁶) |
| `test_training_trajectory_does_not_depend_on_the_micro_batch_size` | 4 pași Adam cu micro-lot 5 față de lot întreg: urma pierderii la 10⁻⁹, parametrii la 10⁻⁷ (Adam amplifică gradientele de nivelul rotunjirii) |
| `test_monitor_evaluation_is_exact_for_any_chunk_size` | evaluarea monitorului nu depinde de mărimea bucăților |

Suita completă: 144 de teste trecute, 3 omise (CUDA, fără GPU), 15 subteste.

### 3.3 Benchmark comun, 3 seed-uri, 80 de pași, aceleași setări ca în 2.1.0

Lotul statistic implicit este 512 = micro-lotul, deci la antrenare se face o singură trecere în ambele versiuni; diferențele provin din **monitorul exact** (selecția celei mai bune stări) și din **echilibrarea exactă** a termenilor.

| Formulă | 2.1.0 VAL | 2.1.0 TEST | 2.1.1 VAL | 2.1.1 TEST | TEST pe seed-uri 2.1.1 |
|---|---:|---:|---:|---:|---|
| F1 abslog(x) | 0,896 | 0,891 | 0,868 | 0,905 | 0,806 / 0,997 / 0,912 |
| F2 mean(abslog(x)) | 0,644 | 0,715 | 0,629 | 0,665 | 0,629 / 0,860 / 0,506 |
| F3 mean(mean(abslog(x))) | 0,491 | 0,485 | 0,484 | 0,523 | 0,482 / 0,650 / 0,438 |
| F4 abs(autocorr1(row2(x))) | 0,337 | 0,395 | 0,332 | 0,415 | 0,346 / 0,519 / 0,381 |
| F5 norm(row2(p0*x)) | 0,402 | 0,460 | 0,491 | 0,556 | 0,543 / 0,648 / 0,478 |
| F6 abslog(row2(x)) | 0,895 | 0,921 | 0,875 | 0,914 | 0,867 / 0,994 / 0,881 |
| **Medie** | **0,611** | **0,645** | **0,613** | **0,663** | |

Media VAL/TEST: 0,628 (2.1.0) → 0,638 (2.1.1). Diferențele sunt în limita variației între seed-uri (de exemplu F2 TEST variază între 0,506 și 0,860 în 2.1.1), deci rezultatul corect este **paritate de acuratețe**. Câștigul etapei este de **corectitudine matematică**: funcția optimizată, monitorul și echilibrarea sunt acum cele declarate, iar rezultatul nu mai depinde de împărțirea pe micro-loturi (de care depinde, pe GPU cu memorie mică, alegerea automată sau OOM).

### 3.4 Timp per actualizare (CPU, 4 fire, lot 512)

Măsurătoare izolată a calculului gradientului pentru un lot de 512 rânduri, același motor și aceeași stare, mediana a 6 repetări ([stepcost.py](rezultate-2.1/etapa-1/stepcost.py)):

| Formulă | micro-lot | 2.1.0 media pe micro-loturi (greșită) | 2.1.1 exact, două treceri | cost suplimentar |
|---|---:|---:|---:|---:|
| F1 abslog(x) | 512 | 54,1 ms | 53,5 ms | ≈ 0 (o singură trecere) |
| F1 abslog(x) | 128 | 82,8 ms | 104,1 ms | +26% |
| F1 abslog(x) | 64 | 142,6 ms | 165,2 ms | +16% |
| F2 mean(abslog(x)) | 512 | 41,7 ms | 42,7 ms | ≈ 0 (o singură trecere) |
| F2 mean(abslog(x)) | 128 | 68,5 ms | 86,6 ms | +26% |
| F2 mean(abslog(x)) | 64 | 123,5 ms | 147,8 ms | +20% |

Cu setările implicite (lot 512, micro-lot 512) nu există cost suplimentar. Costul apare numai când lotul se împarte (GPU cu memorie mică, `micro_batch` explicit sau OOM) și este prețul unei trecere înainte în plus, sub costul dublării lotului. Măsurarea pe rulări complete `fit_joint` (diferența dintre 23 și 3 pași, [timing.py](rezultate-2.1/etapa-1/timing.py)) a fost dominată de zgomot (de exemplu F1 2.1.1: 136 ms la micro-lot 128 și 124 ms la 64), de aceea nu este folosită pentru concluzii; valorile brute sunt păstrate în `timing-*.json`.

## 4. Limitări

- Termenii de grup sunt exacți **pentru lotul statistic** (implicit 512 rânduri), nu pentru tot TRAIN-ul: pe loturi ei sunt estimări consistente, dar nu nedeplasate, ale valorii pe TRAIN. Funcția exactă pe tot TRAIN-ul se obține cu `batch_size` ≥ numărul de rânduri TRAIN (memoria rămâne limitată de micro-lot; doar $Z$ crește).
- Trecerea a doua recalculează trăsăturile: cost suplimentar aproximativ egal cu o trecere înainte per micro-lot, numai când micro-lotul este mai mic decât lotul.
- $Z$ (rânduri × lățimea trăsăturilor) se ține în memorie pe dispozitiv; pentru lățimi foarte mari ale trăsăturilor (formule care returnează spectre întregi) aceasta poate deveni limita de memorie înaintea micro-lotului.
- Pe GPU nu a fost rulat nimic (fără GPU în acest mediu); echivalența a fost verificată numeric doar pe CPU, în Float64.
- Valoarea 0,117783 / 0,000000 din auditul utilizatorului nu a fost repetată: datele acelea nu sunt disponibile aici.

## 5. Comenzi PowerShell

```powershell
cd .\phonolab-v2
python -m venv .venv
$py = if ($IsLinux) { './.venv/bin/python' } else { '.\.venv\Scripts\python.exe' }
& $py -m pip install -r requirements.txt
& $py -m pip install -e .
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cpu
New-Item -ItemType Directory -Force runs | Out-Null
# Testele etapei 1
& $py -m pytest -q tests/test_end_to_end.py -k "micro_batch or finite_differences or trajectory or monitor_evaluation or averaging"
# Toată suita
& $py -m pytest -q
# Reproducerea pasului unic (termeni și norme de gradient pentru micro-lot 512/128/64)
& $py docs/rezultate-2.1/etapa-1/repro.py . "F2 mean(abslog(x)),F6 abslog(row2(x))" runs/etapa1-un-pas.json
# Costul calculului de gradient: media veche pe micro-loturi vs exact în două treceri
& $py docs/rezultate-2.1/etapa-1/stepcost.py runs/etapa1-stepcost.json 4
# Benchmark comun (un seed; repetă cu --seed 1 și --seed 2)
& $py bench/joint_benchmark.py --seed 0 --steps 80 --threads 1 --output runs/bench/etapa1-seed0.json
```
