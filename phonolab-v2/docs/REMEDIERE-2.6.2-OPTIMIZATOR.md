# Remediere 2.6.2, partea a treia — auditul și remedierea optimizatorului adaptiv

Versiunea cumulativă 2.6.2 conține remedierile din [REMEDIERE-2.6.2](REMEDIERE-2.6.2.md) (CuPy, D2H, precizie, UTF-8, tablouri read-only, erori software) și remedierile de mai jos. Revizia algoritmului este `2.6.2-adaptive-optimizer` (`phonolab.ALGORITHM_REVISION`).

## 0. Ce a rulat și unde

- **Pe CPU, Float64, în mediul de dezvoltare (fără GPU):** toate testele, reproducerea defectului, auditul funcției obiectiv, comparația 2.6.1/2.6.2 și auditul pragurilor. Datele sunt sintetice și generice (`bench/optimizer_benchmark.py`): fiecare clasă are vârfuri spectrale la binuri aleatoare, fiecare vorbitor scalează frecvențele și amplitudinea, fiecare cadru are fază aleatoare și zgomot. Nimic nu este specific unei limbi sau unui fonem.
- **Pe Quadro M1000M:** numai rezultatele raportate de dumneavoastră pe 2.6.1 (§1). Nicio rulare 2.6.2 pe placă nu a fost făcută aici. CUDA Float64 nu a putut fi testat: nu există GPU în acest mediu.
- Corpusul real (5.022 WAV, 27 foneme, 161 vorbitori) nu a fost disponibil. Rezultatele pe el rămân de măsurat cu comenzile din §13.

## 1. Datele raportate (2.6.1, M1000M)

- TRAIN 3.170 fișiere / 97 vorbitori, VALIDATION 937 / 32, TEST 915 / 32, 27 de foneme, 16 kHz mono.
- Configurația: `steps=80`, `learning_rate=0.035`, `batch_size=512`, `micro_batch=128`, Float64, `gradient_check=true`.
- Primele opt formule: TRAIN F1 0 %, VALIDATION F1 0 %, `selected_state=initial`, `best_step=0`, `steps_run=60`, 0,61–0,85 epoci, `early_stopping_patience_exhausted`, ponderi și bias-uri zero.
- Repetarea cu 300 de pași, LR 0,0035, patience 100, fără restarturi, `eval_every` 20, pe `complex.fast.rectangular.480.all.l0.h1.c0`: respinsă, TRAIN 5,82 %, VALIDATION 0 %, pierdere 0,9112 → 0,9058, 4,23 epoci.

## 2. Verificarea în versiunea curentă: ce exista și ce s-a remediat

Starea „înainte” este codul livrat anterior ca 2.6.2 cumulativ (commit `05d11b9`).

| # | Problema | Exista în 2.6.2 anterior? | Remediere | Verificare |
|---|---|---|---|---|
| 1 | Decizie afină pentru spectrul complex brut (optimul este regula zero) | da: calea comună folosea `JointConfig.decision="linear"`; `--decision auto` al cercetării nu ajungea la ea | `auto` → pătratică pentru ieșiri complexe; decizia cercetării ajunge la calea comună | `test_complex_outputs_get_a_quadratic_decision_by_default`, `test_random_phase_classes_need_the_quadratic_decision`; §3.1, §11 |
| 2 | Oprire timpurie și restarturi înainte de o epocă, cu revenire la starea inițială | da (60 din 80 de pași, < 1 epocă) | poarta de epoci: nicio oprire și niciun restart înainte de `min_epochs` | `test_no_restart_and_no_stop_before_the_epoch_gate` |
| 3 | Factorul de reducere a LR aplicat de două ori după restart | da (decay^(2r); la rollback NaN 1/4) | aplicat o singură dată | `test_restart_decay_is_applied_once`, `test_nonfinite_rollback_halves_the_rate_once` |
| 4 | LR, iterații, patience fixate manual | da | buget, LR, patience, evaluări, restarturi automate și înregistrate | `test_adaptive_budget_learning_rate_and_coverage_are_recorded` |
| 5 | Clasificator zero raportat ca rezultat al optimizării | da (fără diagnostic) | `convergence.status`, `decision_is_zero`; decizie convexă de rezervă | `test_a_constant_decision_is_never_reported_as_converged` |
| 6 | Respingeri care sunt de fapt eșecuri de optimizare | da | status `optimization_inconclusive`, reevaluabil | `test_optimization_status_keeps_failures_apart_from_rejections` |
| 7 | Consola: 80 de iterații, auditul: 60 | corectat deja în partea a doua (`steps_run`) | acum se afișează configurat / buget / executat per formulă | §10 |
| 8 | `formulas.csv` și `audit.json` neactualizate în RESUME | da (scrise doar la final) | adăugare incrementală după fiecare lot, `audit.json` atomic | `test_reports_are_appended_during_the_run`; rularea din §10 |
| 9 | Diagnostic de decizie (argmax, scoruri, UNKNOWN/AMBIGUOUS) | nu exista | `decision_diagnostics`, doar diagnostic | `test_decision_diagnostics_separate_argmax_from_the_strict_rule`; §5 |
| 10 | Acoperirea datelor pe clasă, vorbitor, înregistrare | parțial (`observations_seen`) | `coverage` complet | testul de la #4 |

## 3. Cauzele exacte

### 3.1 Cauza principală: familia deciziei, nu numărul de iterații

Formulele raportate sunt spectrul complex brut (`complex.….h1.c0`). Faza unui coeficient Fourier depinde de poziția semnalului față de fereastră și nu este legată de clasă. Pentru o decizie afină `w·Re X + v·Im X + b`, media pe clasă a termenului liniar este practic zero pentru orice clasă, iar informația de clasă este în energie, `|X|² = Re² + Im²`, care nu este o funcție afină. Cu o funcție de eroare echilibrată pe clase, optimul afin este atunci decizia constantă: exact clasificatorul zero raportat.

Măsurat (`bench/convex_reference.py 27 97 480`, optimul convex, 27 de clase, 97 de vorbitori; vorbitori noi = heldout):

| formula | decizie | F1 TRAIN | F1 vorbitori noi |
|---|---|---|---|
| `abs(X)` | afină | 0,928 | 0,852 |
| `abs(X)` | pătratică | 0,952 | 0,857 |
| `X` complex | afină | 0,098 | 0,051 (șansa 0,037) |
| `X` complex | pătratică | 0,926 | 0,830 |

A doua dumneavoastră rulare (TRAIN 5,82 %, VALIDATION 0 %, pierdere 0,911 → 0,906 după 4,2 epoci) are exact semnătura rândului „complex, afină”: mai multe iterații nu pot depăși optimul familiei.

În cod: `JointConfig.decision` era `"linear"`, iar cercetarea construia `JointConfig` fără să-i transmită `--decision auto`. Și sub `auto`, `resolve_decision` alegea afin pentru orice ieșire mai lată de 32 de coordonate, inclusiv spectrul complex (482 de coordonate reale).

### 3.2 Oprirea timpurie oarbă la epoci și restarturile la starea inițială

`steps_run=60` era mecanic: `eval_every = steps // 16 = 5`, `patience = 4` evaluări, deci 20 de pași fără îmbunătățire. Urmau restart la pasul 20, restart la 40 și oprire la 60, adică 0,61–0,85 epoci. Fiecare restart restaura cea mai bună stare, adică starea inițială cu decizia zero. Reprodus exact pe 27 de clase și 97 de vorbitori: `steps_run 60`, 0,73 epoci, `best_step 0`, decizie zero.

### 3.3 LR redus de două ori

`_optimizer` punea `lr_scale` în `base_lr`, iar `_update` înmulțea din nou cu `lr_scale`. După r restarturi rata era `decay^(2r)` în loc de `decay^r`; la rollback NaN se înjumătățeau și `lr_scale`, și `base_lr` (1/4).

### 3.4 LR 0,035 prea mare pentru multe clase

Optimizatorul 2.6.1, buget fix 160 de pași, fără oprire timpurie, 27 de clase, 97 de vorbitori (`lr-sweep-2.6.1-k27-s97.txt`):

| formula / decizie | LR 0,1 | LR 0,035 | LR 0,01 | LR 0,0035 |
|---|---|---|---|---|
| `abs`, afină (F1 vorbitori noi) | 0,748 | 0,832 | 0,852 | 0,868 |
| complex, pătratică | 0,003 (fără progres) | 0,642 | 0,776 | 0,814 |

Obiectivul monitorizat pe TRAIN ordonează ratele la fel ca F1 pe vorbitori noi. De aceea poate selecta LR fără VALIDATION sau TEST.

### 3.5 Monitorizarea

- 80 față de 60: consola afișa bugetul configurat. Corectat în partea a doua prin `steps_run`; acum se afișează separat configurat, buget rezolvat și executat.
- `formulas.csv`/`audit.json` se scriau doar la sfârșitul rulării.

## 4. Auditul matematic al funcției obiectiv

Funcția obiectiv comună (`DEFAULT_JOINT_OBJECTIVE`): clasificare 1,0, separare 0,08, stabilitate vorbitor 0,12, condiție 0,08, perechi 0,2, regularizare 0,002, fals pozitiv / fals negativ 0,06, grup cel mai slab 0,12, temporal 0,02, regularizarea transformării 0,005, colaps 0,03, complexitate și cost 0,001, separarea reprezentării 0,1, vorbitor în reprezentare 0,05. Măsurătorile: `bench/objective_audit.py`, `objective-audit-*.json`.

- **De ce câștiga clasificatorul zero.**
  - În cazul raportat, decizia afină nu poate extrage informație din spectrul complex (§3.1). Clasificarea rămâne la `log 2`, iar termenii pe scara logiturilor (stabilitate vorbitor, temporal, grup, marje) sunt exact minimi (0) la logituri constante.
  - Orice stare antrenată are deci un obiectiv puțin mai mare: o „abținere” corectă matematic pentru acea familie.
  - Când familia poate folosi formula, stările antrenate câștigă clar. `abs`: 0,92 la start, 0,59 după 40 de pași, 0,36 la final. Complex pătratic: 0,92 → 0,31.
- **Colaps, scoruri uniforme, abținere.** Funcția are un bazin de abținere numai când decizia nu are acces la informație. Pe datele informative, auditul nu a găsit colaps: decizia zero nu a fost selectată în niciun caz din §11, iar termenul `feature_collapse` rămâne mic.
- **Dominanța termenilor.**
  - La start: clasificarea are 0,693 din totalul ≈ 0,92.
  - După antrenare (`abs`): clasificare 0,289, stabilitate vorbitor 0,097 (brut 0,81), separare 0,073 (brut 0,92), temporal 0,012.
  - Echilibrarea inițială (`balance="initial"`) reduce doar termenii care pornesc peste clasificare (de exemplu `representation_separation` × 0,195). Niciun termen auxiliar nu domină.
- **Scalarea cu 7 / 27 / 40+ clase.**
  - Clasificarea este one-vs-rest cu masă echilibrată pe clase (jumătate pozitiv, jumătate negativ), deci `log 2` la start, independent de K.
  - Termenul de separare folosește cel mai apropiat rival și crește cu K (maxim peste K−1 rivali). La K = 40 antrenarea rămâne utilă (§11, testele cu 7 și 40 de clase).
- **Normalizări.** Ponderile observațiilor sunt egale pe vorbitor și 1/ferestre pe înregistrare (`_weighted_samples`). Trăsăturile sunt standardizate pe coordonată, regularizarea este o medie pe coeficienți. Niciuna nu depinde de numărul fonemelor, al vorbitorilor, al ferestrelor sau de lățimea vectorului.
- **Conflicte de gradient.**
  - Pe gradientul legii spectrale există termeni cu cosinus negativ față de clasificare. La `abs`: vorbitor în reprezentare −0,79, temporal −0,19, separare −0,16. La complex pătratic: colaps −0,72, grup −0,62, fals pozitiv −0,55.
  - Suma lor nu a împiedicat scăderea clasificării în niciun caz măsurat.
  - Ponderile nu au fost schimbate: ar fi schimbat principiile matematice fără dovezi că ajută. Rămâne o limitare (§12).
- **Dezechilibrul claselor.** Masele sunt echilibrate pe clasă; cazul dezechilibrat (raport 4:1) este măsurat în §11.
- **Monitor față de actualizare.** Ambele folosesc aceeași funcție compusă. Monitorul o evaluează pe un subset determinist TRAIN de 2.048 de rânduri; actualizarea o estimează pe loturi. Sunt compatibile.
- **„Un gradient poate fi corect pentru o funcție nepotrivită.”** Exact cazul §3.1: verificarea gradientului trecea, dar optimul funcției în familia afină era decizia zero. Corecția schimbă familia deciziei (pătratică diagonală, convexă în coeficienții deciziei), nu funcția și nici toleranțele.

## 5. Clasificatorul și pragurile

Diagnosticul nou `validation.decision_diagnostics` (în `candidate["decision_diagnostics"]` pentru TRAIN și VALIDATION, niciodată TEST) separă:

- informația din scoruri: argmax fără praguri și fără abținere, per înregistrare și per fereastră. **Numai diagnostic** (`used_for_acceptance: false`), niciodată folosit la acceptare;
- regula strictă: rata RECOGNIZED / UNKNOWN / AMBIGUOUS per înregistrare și per fereastră;
- distribuția scorurilor pe clasă (proprie / celelalte clase) și diferența top-1/top-2.

Scorurile sunt sigmoide one-vs-rest independente, **nenormalizate între clase**. Un prag comun de 0,5 se comportă deci diferit la 7 sau 40 de clase. Cercetarea calibrează pe o subpartiție disjunctă câte un prag pe clasă (minimax) și o marjă de ambiguitate (`calibrate_decision`, neschimbat).

Auditul la 7, 27 și 40 de clase (`bench/decision_audit.py`, `decizie-praguri.jsonl`):

| K | șansă | convergență | Fisher (repr.) | argmax înreg. | prag 0,5: recunoscut / UNKNOWN / AMBIGUOUS (înreg.) | strict corect, prag 0,5 | calibrat: recunoscut / UNKNOWN / AMBIGUOUS (înreg.) | strict corect, calibrat | prag median calibrat | marjă | scor median propriu / celelalte |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 7 | 0,143 | converged | 0,33 | 0,973 | 0,96 / 0,04 / 0,00 | 0,929 | 0,99 / 0,01 / 0,00 | 0,964 | 0,335 | 0,005 | 0,982 / 0,037 |
| 27 | 0,037 | budget_exhausted_still_improving | 1,3 | 0,940 | 0,85 / 0,12 / 0,03 | 0,826 | 0,93 / 0,06 / 0,00 | 0,896 | 0,351 | 0,000 | 0,926 / 0,064 |
| 40 | 0,025 | budget_exhausted_still_improving | 0,67 | 0,866 | 0,85 / 0,08 / 0,07 | 0,767 | 0,95 / 0,05 / 0,01 | 0,816 | 0,496 | 0,000 | 0,767 / 0,070 |

Configurație: 24 de vorbitori TRAIN, 6 de calibrare (disjuncți), 8 noi; 2.6.2 automat. „Strict corect” = înregistrare RECOGNIZED cu exact fonemul corect. Argmax este doar diagnostic.

- **Pragurile nu explică F1 0 din rularea dumneavoastră.** Acolo decizia era zero (§3.1), deci orice scor era sigmoid(0) = 0,5 pentru toate clasele. Niciun prag nu poate extrage informație dintr-o astfel de decizie.
- **Cu o decizie antrenată, regula strictă pierde o parte din ce arată argmax, iar pierderea crește cu K.** K = 7: 0,973 → 0,929. K = 27: 0,940 → 0,826. K = 40: 0,866 → 0,767, la pragul fix 0,5. Diferența vine mai ales din UNKNOWN (scorul propriu sub prag) și, la 40 de clase, din AMBIGUOUS (7 %).
- **Calibrarea pe clasă (cea folosită de cercetare) recuperează o mare parte:** 0,964 / 0,896 / 0,816, cu praguri mediane 0,34–0,50 și marjă practic 0.
- Scorul median al clasei proprii scade cu K (0,98 → 0,77), iar cel al celorlalte clase rămâne mic (0,04–0,07). Scorurile one-vs-rest independente devin mai puțin sigure la multe clase. Calibrarea pe o subpartiție disjunctă este deci necesară, nu opțională.

Acceptarea folosește în continuare doar regula strictă. Nicio formulă nu este acceptată prin eliminarea pragurilor sau prin alegerea forțată a unui fonem.

## 6. Modificările, pe fișiere și funcții

- `phonolab/end_to_end.py`
  - `JointConfig`:
    - `steps`, `learning_rate`, `eval_every`, `patience`, `restarts` acceptă `"auto"`, valoarea implicită;
    - câmpuri noi: `lr_reference`, `lr_candidates`, `lr_probe_steps`, `min_epochs` (2), `max_epochs` (10), `min_steps` (40), `max_steps` (2000), `plateau_tolerance` (0,005), `decision_fallback` (`auto`), `schedule_revision` (2);
    - `decision` implicit `auto`;
    - `LEGACY_CHECKPOINT_DEFAULTS` pentru checkpoint-urile vechi.
  - `_plan`: bugetul, evaluările, patience, restarturile și poarta, calculate din numărul de loturi pe epocă.
  - `_probe_learning_rate`: sonda deterministă a LR, cu extinderea grilei când câștigă un capăt.
  - `_coverage`: acoperirea pe clasă, vorbitor și înregistrare.
  - `_train`: poarta de epoci, regula de platou, LR per membru, numărul de utilizări per rând, planul și acoperirea în rezultat.
  - `_optimizer`: `base_lr` fără `lr_scale`.
  - `_update`: rollback-ul NaN înjumătățește o singură dată.
  - `_restart`: pasul și starea restaurată se înregistrează.
  - `_payload` / reluare: LR, sonda, utilizările, ultimul restart.
  - `_decision_is_constant`, `_convex_decision` (refactorizare din `polish`), `_convergence`, `_thin` (urmă de cel mult 240 de rânduri în jurnal).
  - `_finish_evaluation`: decizia convexă de rezervă și chei noi în diagnostice (`adaptive`, `convergence`, `coverage`, `decision_fallback`, `steps_configured`).
- `phonolab/optimize.py`, `resolve_decision(decision, width, complex_output)`: pătratică pentru ieșiri complexe; `fit_model` transmite tipul.
- `phonolab/research.py`:
  - `_joint_models`: transmite decizia cercetării; cheia checkpoint-ului include configurația comună și revizia.
  - `_convex_iterations`: căile convexe cu `steps="auto"`.
  - `_finish`: `decision_diagnostics` și `_optimization_status`.
  - `INCONCLUSIVE_CONVERGENCE`; filtrul de reevaluare `inconclusive`.
  - `discover(..., retry_inconclusive)`: rapoarte incrementale după fiecare lot.
  - `_formula_progress` și `_emit_progress`: afișarea per formulă și statusurile separate.
- `phonolab/state.py`:
  - `Journal.initialize` refuză altă revizie a algoritmului;
  - `release_inconclusive`; `release_software_errors(status, counter)`;
  - `append_reports`; `summary` (`optimization_inconclusive`, `algorithm_revision`);
  - arhiva `optimization_inconclusive.jsonl`; secțiunea nouă din `audit.md`.
- `phonolab/validation.py`: `decision_diagnostics`.
- `phonolab/cli.py`: `--retry-inconclusive`, `--replay-filter inconclusive`, `resume --from-results ... --joint`.
- `phonolab/__init__.py`: `ALGORITHM_REVISION`.
- `bench/optimizer_benchmark.py`, `bench/objective_audit.py`, `bench/convex_reference.py`, `bench/decision_audit.py`: noi.
- `tests/test_optimizer_audit.py`: 15 teste noi.

## 7. Optimizarea adaptivă automată

Toate deciziile se înregistrează în `optimizer.adaptive` (per formulă) și sunt reproductibile: aceleași date și aceeași sămânță dau aceeași rată și aceeași stare (testat).

- **Bugetul.** B = loturi stratificate pe epocă ale rândurilor TRAIN.
  - Minim: `max(min_steps, 2·B)` actualizări.
  - Maxim: `min(max_steps, max(10·B, 4·min_steps))`.
  - Un set mic primește cel puțin 160 de actualizări, unul mare cel mult 2.000.
- **Evaluări:** `eval_every ≈ B/4` (cel puțin 16 pe rulare, cel mult 200 de pași).
- **Patience:** aproximativ o epocă de evaluări.
- **Restarturi:** 1 cu bugetul adaptiv, 2 cu buget fix.
- **Poarta.** Nicio oprire și niciun restart înainte de bugetul minim (cu buget fix: înainte de `min_epochs·B`, limitat la buget). Astfel nu se mai pot restaura starea inițială și decizia zero după o fracțiune de epocă.
- **Platoul.** După poartă, rularea se oprește (sau face un restart) când cea mai bună valoare monitorizată a scăzut cu mai puțin de 0,5 % într-o epocă. Asta evită miile de iterații inutile.
- **Rata de învățare.**
  - Candidații `0,035 × {3; 1; 0,3; 0,1}`, fiecare cu același număr scurt de actualizări (un sfert de epocă, între 4 și 16, pe loturi de un sfert), din același punct de start.
  - Se păstrează candidatul cu cel mai mic obiectiv pe monitorul TRAIN (nu VALIDATION, nu TEST).
  - Dacă câștigă un capăt al grilei, grila se extinde cu același raport (cel mult de două ori).
  - Costul sondei este raportat (`probe_updates_total`).
- **Familia deciziei:** pătratică pentru ieșiri complexe sau înguste, afină pentru ieșiri reale late (`decision="auto"`).
- **Decizia de rezervă.** Dacă antrenarea lasă decizia la punctul de start (constant), se calculează optimul convex al deciziei pe reprezentarea selectată. Acesta se păstrează numai dacă scade obiectivul monitorizat.
- **Convergența (`optimizer.convergence.status`):**
  - `converged`;
  - `budget_exhausted_still_improving`;
  - `decision_from_convex_fallback`;
  - `no_progress`;
  - `no_progress_constant_decision`;
  - `failed`;
  - `interrupted`.

  O decizie constantă nu este niciodată `converged`.
- **Micro-lotul și precizia:** neschimbate. Acumularea pe micro-loturi rămâne exactă; `micro_batch` lipsă înseamnă o singură trecere pe tot lotul (cea mai rapidă când încape în memorie); `"auto"` măsoară debitul.

**Reluarea checkpoint-urilor vechi.** Un checkpoint scris înainte de 2.6.2 se reia numai cu planificarea lui: `schedule_revision=1`, `decision_fallback="off"`, `min_epochs=0` și valorile explicite vechi. Altfel este refuzat. În cercetare, cheia checkpoint-ului include acum configurația comună, deci o configurație nouă pornește un checkpoint nou.

## 8. Acoperirea datelor

`optimizer.coverage` raportează, pentru fiecare formulă:

- rândurile TRAIN, rândurile unice văzute, fracția ponderată, utilizările minime, medii și maxime pe rând;
- pe fiecare clasă: rânduri, văzute, utilizări minime și medii;
- vorbitorii și înregistrările cu rânduri văzute (minim și medie a fracției).

Fiecare epocă este o permutare a tuturor rândurilor TRAIN, stratificată pe clasă, în unități de două ferestre consecutive. Nicio clasă, niciun vorbitor și nicio înregistrare nu este exclusă. Fonemele rare rămân în fiecare epocă. Fiecare înregistrare are aceeași masă totală, oricâte ferestre ar avea.

Cu bugetul minim de două epoci, fiecare rând este folosit de cel puțin două ori (testat: `min_uses_per_row ≥ 1`, fracția 1,0). Datele nu se elimină și nu se subeșantionează pentru a obține rezultate mai bune.

## 9. Viteza

Măsurat pe CPU (4 nuclee; în comparație, 2 fire pe rulare) în §11. Ce s-a schimbat:

- **Cost util în loc de cost pierdut.** 2.6.1 consuma 60 de actualizări pentru a returna decizia zero. 2.6.2 folosește bugetul până la convergență sau platou. Pe datele mari durează mai mult pe formulă, dar produce o decizie utilă.
- **Restarturile.** Restarturile repetate nu mai consumă epoci (rata nu mai scade la pătrat), iar restarturile timpurii au dispărut.
- **Sonda LR** are cost fix: 4–6 candidați × un sfert de epocă pe loturi de un sfert, adică aproximativ 0,25–0,4 epoci echivalente.
- **Reutilizare.** FFT/STFT și intrările rămân partajate de toate formulele cu aceleași terminale (`fit_joint_many`, din 2.2.0). Monitorul evaluează un subset fix de 2.048 de rânduri.
- **Jurnalul.** Urma de optimizare se reduce la cel mult 240 de rânduri per formulă, iar rapoartele se actualizează incremental, fără rescrierea fișierelor mari.

**Nerealizat în această etapă:**

- alocarea progresivă cu prioritizare (formulele promițătoare primesc buget mai mare înaintea celorlalte). Există doar varianta „neconcludent → reevaluare cu `--retry-inconclusive`”;
- antrenarea mai multor formule incompatibile în același lot;
- măsurarea pe M1000M.

Cu 655.133 de combinații și minute per formulă pe M1000M, evaluarea exhaustivă completă rămâne nerealistă pe această placă. Acoperirea și RESUME sunt păstrate: cursorul, jurnalul și reevaluarea nu s-au schimbat.

## 10. Monitorizarea în timp real

Fiecare linie de progres (stderr, JSON) conține acum `formulas`: câte o intrare per formulă din lot, cu:

- formula și statusul;
- iterațiile: configurate (`steps_configured`), buget rezolvat (`steps_budget`), executate (`steps_run`), actualizările sondei (`probe_updates`);
- epocile și % rânduri unice văzute;
- pierderea inițială, curentă și cea mai bună; componentele curente ale funcției obiectiv;
- LR ales, pasul curent, norma gradientului;
- Macro-F1 TRAIN și VALIDATION; acuratețea argmax (diagnostic);
- % UNKNOWN și % AMBIGUOUS pe ferestre VALIDATION;
- statusul convergenței, motivul opririi, starea selectată, restarturile, timpul de antrenare.

Linia are și `statuses_separated` (erori software / optimizare neconcludentă / dovezi insuficiente / respingeri matematice), `formulas_per_second` și `combinations_per_second`.

Rapoartele se actualizează în timpul rulării, inclusiv la RESUME:

- `formulas.csv` primește rândurile fiecărui lot comis, prin adăugare, fără rescriere;
- `audit.json` se înlocuiește atomic, cel mult o dată la 15 s;
- rescrierea completă rămâne la sfârșitul rulării.

Verificat pe o cercetare comună reală din CLI pe corpusul `synth` (rularea cu `resume`): `formulas.csv` a crescut de la 4 la 10 rânduri în timpul reluării.

**Statusuri:**

- `software_error`: defect intern, reevaluabil cu `--retry-software-errors`;
- `optimization_inconclusive`: optimizatorul nu a convers (încă se îmbunătățea la final, nu a progresat sau decizia vine doar din rezerva convexă) și formula ar fi fost respinsă. Nu este nici respingere, nici acceptare; se reevaluează cu `--retry-inconclusive` sau `--replay-filter inconclusive`;
- `insufficient_evidence`;
- `rejected`: respingere matematică. Când nici gradientul, nici decizia convexă nu extrag informație de clasă, motivul `no_learnable_signal_for_decision_family` este înregistrat.

**Jurnalele vechi.**

- Un jurnal scris de altă revizie a algoritmului nu se mai reia, ca rezultatele vechi (decizii zero) să nu se amestece cu cele noi.
- Reevaluarea lor se face într-un director nou: `resume --from-results VECHI --replay-filter inconclusive --joint '{}'`. Filtrul selectează erorile software, optimizările neconcludente și, pentru jurnalele anterioare, toate respingerile cu starea inițială selectată. `--joint '{}'` înlocuiește vechile `steps=80`, `learning_rate=0.035`, `patience=4` cu valorile automate.

## 11. Teste și rezultate comparative

### 11.1 Teste

- Suita completă: 268 de teste trecute, 3 omise (CUDA indisponibil, compilator C de export indisponibil), 15 subteste trecute; CPU, 84 s.
- `tests/test_optimizer_audit.py` (15 teste):
  - LR o singură dată (restart și rollback NaN);
  - decizia pătratică implicită pentru ieșiri complexe și efectul ei pe date cu fază aleatoare;
  - poarta de epoci;
  - bugetul, LR și acoperirea înregistrate și deterministe;
  - decizia constantă niciodată „convergentă” și rezerva convexă;
  - checkpoint-urile vechi;
  - 7 și 40 de clase cu decizie utilă (F1 > 0,7 pe vorbitori noi);
  - date neinformative fără rezultat inventat (F1 < 0,3 la șansa 0,14);
  - statusurile separate, filtrul `inconclusive`, diagnosticul de decizie;
  - refuzul altei revizii a jurnalului;
  - rapoartele incrementale.
- Verificarea gradientului rămâne activă implicit; toleranțele nu s-au schimbat.

### 11.2 Comparația 2.6.1 / 2.6.2 (aceleași date, partiții și semințe)

2.6.1 rulează cu configurația raportată de dumneavoastră (`steps 80`, `learning_rate 0.035`, `micro_batch 128`, decizia implicită a căii comune). 2.6.2 rulează complet automat (`micro_batch 128`). `gradient_check` a fost oprit în comparație doar pentru timp; el nu schimbă traiectoria. F1 este macro-F1 argmax pe vorbitori noi, ca măsură a reprezentării și a deciziei: nu este acceptarea strictă. Timpii sunt pe CPU, 2 fire, două rulări în paralel.

| caz | formula | șansă | F1 vorbitori noi 2,6,1 | F1 vorbitori noi 2,6,2 | pași / epoci 2,6,1 | pași / epoci 2,6,2 | LR 2,6,2 | convergență 2,6,2 | decizie zero 2,6,1 / 2,6,2 | s 2,6,1 / 2,6,2 |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 clase, echilibrat | abs | 0,143 | 0,948 | **0,942** | 80 / 16,00 | 61 / 12,20 | 0,035 | converged | nu / nu | 9 / 9 |
| 7 clase, echilibrat | complex | 0,143 | 0,206 | **0,913** | 80 / 16,00 | 99 / 19,80 | 0,0105 | converged | nu / nu | 9 / 16 |
| 27 clase, echilibrat | abs | 0,037 | 0,877 | **0,881** | 80 / 4,00 | 200 / 10,00 | 0,0105 | budget_exhausted_still_improving | nu / nu | 13 / 22 |
| 27 clase, echilibrat | complex | 0,037 | 0,003 | **0,790** | 60 / 3,00 | 200 / 10,00 | 0,001167 | budget_exhausted_still_improving | da / nu | 13 / 23 |
| 27 clase, altă sămânță a datelor | abs | 0,037 | 0,908 | **0,923** | 80 / 4,00 | 200 / 10,00 | 0,0105 | converged | nu / nu | 12 / 21 |
| 27 clase, dezechilibrat 4:1 | abs | 0,037 | 0,844 | **0,845** | 80 / 3,64 | 220 / 10,00 | 0,0105 | budget_exhausted_still_improving | nu / nu | 13 / 23 |
| 27 clase, înregistrări scurte și lungi | abs | 0,037 | 0,876 | **0,872** | 80 / 1,82 | 429 / 9,75 | 0,0105 | converged | nu / nu | 18 / 48 |
| 40 clase, echilibrat | abs | 0,025 | 0,836 | **0,806** | 80 / 2,67 | 300 / 10,00 | 0,0105 | budget_exhausted_still_improving | nu / nu | 17 / 31 |
| 27 clase, neinformativ | abs | 0,037 | 0,003 | **0,034** | 60 / 3,00 | 60 / 3,00 | 0,0003889 | converged | da / nu | 10 / 10 |
| 27 clase, 97 vorbitori, 480 binuri, zgomot 1,0 | complex | 0,037 | 0,003 | **0,831** | 60 / 0,73 | 820 / 10,00 | 0,001167 | budget_exhausted_still_improving | da / nu | 73 / 219 |
| 27 clase, 97 vorbitori, 480 binuri, zgomot 1,0 | abs | 0,037 | 0,818 | **0,872** | 80 / 0,98 | 820 / 10,00 | 0,0035 | budget_exhausted_still_improving | nu / nu | 55 / 185 |

Ce arată comparația (măsurat, CPU Float64; fișierul complet: `rezultate-2.1/remediere-2.6.2/optimizator/comparatie-vechi-nou.jsonl`, tabelul detaliat: `comparatie-vechi-nou.md`):

- **Decizia zero a dispărut acolo unde datele au informație.** 2.6.1 a produs decizia zero (starea inițială selectată, `best_step 0`) în trei cazuri: cele două spectre complexe cu 27 de clase și cazul neinformativ. Pe spectrul complex, 2.6.2 ajunge la 0,790 și 0,831. Ultimul este la nivelul optimului convex pătratic pentru aceleași date (0,830, §3.1).
- **Spectrul complex cu 7 clase:** 0,206 → 0,913. 2.6.1 nu avea decizie zero aici, dar decizia afină extrăgea foarte puțin.
- **`abs` pe datele ușoare: practic egal.** Diferențele sunt de −0,006 până la +0,015 (7 clase −0,006; 27 clase +0,004; altă sămânță +0,015; dezechilibrat +0,001; scurte/lungi −0,004). Pe aceste date LR 0,035 cu 80 de pași era deja aproape bun. Nu pretind o îmbunătățire acolo.
- **`abs`, 97 de vorbitori, 480 de binuri:** 0,818 → 0,872. 2.6.1 se oprea sub o epocă (0,98).
- **Regresie la 40 de clase: 0,836 → 0,806 pe vorbitori noi**, deși TRAIN a crescut (0,930 → 0,961). Antrenarea mai lungă (10 epoci) a crescut potrivirea pe vorbitorii TRAIN mai mult decât generalizarea. Bugetul, LR și oprirea se aleg numai din monitorul TRAIN (VALIDATION și TEST nu sunt folosite la optimizare), deci nu există aici o oprire după vorbitori noi. Rămâne o limitare (§12).
- **Date neinformative: niciun rezultat inventat.** F1 0,034 la șansa 0,037. Statusul `converged` descrie optimizatorul (platou atins), nu existența semnalului. Acceptarea strictă respinge formula (testul cu date neinformative).
- **Convergența.** Șapte din unsprezece rulări 2.6.2 se termină cu `budget_exhausted_still_improving`: monitorul TRAIN încă scădea la 10 epoci. În cercetare, o astfel de formulă respinsă devine `optimization_inconclusive` și poate fi reevaluată, nu este declarată respinsă matematic.
- **LR ales automat:** 0,035 (7 clase, `abs`), 0,0105 (majoritatea), 0,0035 (`abs`, 97 de vorbitori), 0,00117 (complex, grila extinsă), 0,00039 (neinformativ).
- **Timpul** pe formulă este de 1–3,4 ori mai mare (de exemplu 73 → 219 s pe complexul mare): 2.6.2 antrenează până la convergență sau 10 epoci, în loc de 60–80 de actualizări. Pe complex, timpul 2.6.1 producea însă decizia zero. Cost suplimentar al sondei LR: 16–96 de actualizări pe loturi de un sfert.

## 12. Limitări rămase

- Nimic din această remediere nu a rulat pe Quadro M1000M sau pe alt GPU. Comportamentul CUDA Float64, timpii și VRAM pe placă rămân de măsurat (§13).
- Corpusul real nu a fost disponibil. Rezultatele sunt pe date sintetice generice; transferul pe vorbire naturală nu este demonstrat aici.
- Conflictele de gradient dintre termenii auxiliari și clasificare (§4) sunt raportate, nu eliminate. Ponderile funcției obiectiv sunt neschimbate.
- Sonda LR folosește un orizont scurt. Pe datele măsurate a ales rata pe care o confirmă și rulările lungi, dar nu este o garanție generală.
- Bugetul maxim (10 epoci, 2.000 de actualizări) poate opri o formulă care încă se îmbunătățește. Ea primește atunci `budget_exhausted_still_improving` și, dacă ar fi respinsă, `optimization_inconclusive`, reevaluabil. Pragul platoului (0,5 % pe epocă) este o alegere operațională.
- Viteza: alocarea progresivă cu prioritizare nu este implementată (§9). Pe datele mari bugetul adaptiv costă mai mult pe formulă decât cele 60 de actualizări din 2.6.1, care nu produceau însă nicio decizie.
- Decizia pătratică pentru ieșiri complexe dublează coeficienții deciziei. Exportul fixed-point acceptă doar decizii afine: modelele comune (deja limitate la JSON, binar și Python) nu sunt afectate, dar un model clasic complex cu `--decision auto` nu mai este exportabil fixed-point fără `--decision linear`.
- Optimizarea nu folosește vorbitori noi: bugetul, LR și oprirea se aleg din monitorul TRAIN. La 40 de clase, antrenarea mai lungă a dat F1 pe vorbitori noi 0,806 față de 0,836 în 2.6.1 (TRAIN 0,961 față de 0,930), §11.2. Acceptarea pe VALIDATION rămâne strictă, dar nu oprește antrenarea.
- Scorurile one-vs-rest nu sunt normalizate între clase. Calibrarea pe clasă compensează, dar ratele UNKNOWN/AMBIGUOUS depind de numărul claselor (§5).

## 13. Comenzi PowerShell

```powershell
Expand-Archive .\phonolab-v2.6.2-cumulativ.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pip install torch --index-url https://download.pytorch.org/whl/cu126
python -m pip install cupy-cuda12x
python -m pip install sounddevice
[Console]::OutputEncoding = [Text.UTF8Encoding]::new()
python -m pytest -q
python -m pytest -q tests\test_optimizer_audit.py
python -m phonolab doctor --output runs\doctor-2.6.2.json

# TRAIN: cercetare comună, optimizare complet automată (buget, LR, patience), gradient verificat
python -m phonolab train --dataset .\foneme --results runs\train-262 --device cuda `
  --windows 480 --flows fast --properties complex --histories 1 --full-spectra-only `
  --operators abs,mul,take:0 --depth 2 --experiments 64 --batch-size 8 `
  --joint '{"gradient_check":true,"precision":"float64","hardware_profile":"off","checkpoint_dir":"runs/train-262/joint-ckpt"}'
# progresul per formulă (stderr JSON): steps_run, epochs, learning_rate, convergence, validation_macro_f1 ...
$a = Get-Content runs\train-262\audit.json -Raw -Encoding UTF8 | ConvertFrom-Json
$a.statuses
$a.optimization_inconclusive
Import-Csv runs\train-262\formulas.csv | Select-Object -First 20 status,score,expression

# Detaliile optimizării unei formule (din jurnal)
python -c "import json,sqlite3; rows=[json.loads(x[0]) for x in sqlite3.connect('runs/train-262/research.sqlite3').execute('select record from trials order by sequence desc')]; r=next(x for x in rows if x.get('optimizer')); o=r['optimizer']; print(json.dumps({k:o.get(k) for k in ('steps_configured','steps','steps_run','epochs_run','selected_state','stop_reason')},indent=1)); print(json.dumps({k:o['adaptive'][k] for k in ('learning_rate','batches_per_epoch','min_steps','max_steps','eval_every','patience','gate_steps')},indent=1)); print(json.dumps(o['convergence'],indent=1)); print(json.dumps(r.get('decision_diagnostics',{}).get('validation',{}).get('statuses_per_window'),indent=1))"

# RESUME: continuă același jurnal (formulas.csv și audit.json se actualizează după fiecare lot)
python -m phonolab resume --results runs\train-262 --device cuda --experiments 64
# reevaluează formulele cu optimizare neconcludentă sau eroare software din același jurnal
python -m phonolab resume --results runs\train-262 --device cuda --retry-inconclusive --retry-software-errors --experiments 0

# Jurnalul 2.6.1 (decizii zero): reevaluare în director nou, cu optimizarea automată
python -m phonolab resume --from-results runs\VECHI-2.6.1 --dataset .\foneme --results runs\reevaluare-262 `
  --device cuda --replay-filter inconclusive --joint '{"gradient_check":true}' --experiments 0

# TEST (o singură dată, pe formula fixată; TEST nu intervine în optimizare sau calibrare)
python -m phonolab calibrate --results runs\train-262 --device cuda --permutations 999
python -m phonolab test --results runs\train-262 --device cpu
python -m phonolab report --results runs\train-262

# EXPORT (producție cere dovada independentă strictă; altfel exportul diagnostic explicit)
python -m phonolab export --results runs\train-262 --format json --output runs\train-262\productie.json
python -m phonolab export --results runs\train-262 --format json --output runs\train-262\diagnostic.json --experimental

# Recunoaștere în flux: WAV și microfon (decizie cauzală per fereastră)
python -m phonolab stream --model runs\train-262\diagnostic.json --wav .\foneme\wav\1.wav --chunk 512
python -m phonolab stream --model runs\train-262\diagnostic.json --microphone --sample-rate 16000 --channels 1 --chunk 512
```

Pe M1000M, `--joint` poate primi `"micro_batch":"auto"` (măsoară debitul) sau `"micro_batch":128` când memoria nu ajunge pentru tot lotul. Acumularea este exactă în ambele cazuri. Pentru reproducerea benchmark-urilor (CPU):

```powershell
python bench\optimizer_benchmark.py 27 97 complex '{"size":480,"noise":1.0,"micro_batch":128,"gradient_check":false}'
python bench\optimizer_benchmark.py 27 97 complex '{"size":480,"noise":1.0,"micro_batch":128,"gradient_check":false,"steps":80,"learning_rate":0.035,"decision":"linear","patience":4,"restarts":2,"min_epochs":0,"schedule_revision":1,"decision_fallback":"off"}'
python bench\convex_reference.py 27 97 480
python bench\decision_audit.py 27 24 '{"micro_batch":128}'
```

Al doilea benchmark reproduce în 2.6.2 planificarea 2.6.1 (fără dublarea reducerii LR, care nu mai există).

**STOP:** etapa 7 (kerneluri CUDA personalizate) nu începe fără aprobarea dumneavoastră explicită.
