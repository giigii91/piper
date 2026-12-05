# Remediere 2.6.1: auditul independent al versiunii 2.6.0

**Toate măsurătorile sunt pe CPU; pe GPU nu a rulat nimic. Corpusul auditului (803 WAV, 16 formule) nu este disponibil aici.** Cauzele au fost reproduse pe corpusuri sintetice cu 2, 3, 5 și 6 clase. Cifrele de mai jos provin de pe acestea, nu de pe datele auditului.

## 1. Constatările auditului și cauzele găsite

| Constatare | Cauză | Tip |
|---|---|---|
| Toate formulele eșuează la verificarea gradientului pentru `classifier_bias` și `all_coefficients_random_direction`, cu o diferență constantă de ~0,02 | **Scoruri egale la min/max**: verificarea rula în punctul inițial, unde decizia este zero (`classifier_weight = 0`, `classifier_bias = 0`), deci **toate logiturile sunt exact egale**. Termenul `separation` folosește clasa pozitivă cea mai slabă (min) și rivalul cel mai puternic (max). Cu valori egale, punctul este un colț al funcției. | Punct nediferențiabil; diferențele finite centrale nu sunt acolo o derivată |
| (aceeași) | **Subgradient dependent de ordinea etichetelor**: `torch.max` și `torch.min` trimit tot gradientul primei clase egale, adică primului fonem în ordine alfabetică. Primul pas de antrenare depindea de numele fonemelor. | **Defect algoritmic real** (încalcă independența de limbă și de ordinea fonemelor) |
| (aceeași, după actualizare) | **Verificarea modifica antrenarea**: după direcția aleatoare, coeficienții erau readuși prin `+a, −2a, +a`. Reziduurile de rotunjire (până la 4,4·10⁻¹⁶, la ~50% din coeficienți) schimbau punctul de plecare. Pe un caz fără egalități, 277 din 399 de coeficienți finali difereau între rularea cu verificare și cea fără. | **Defect real** |
| — (găsit la reverificare, pe 6 clase) | **Diferențe finite cu pas prea mare**: interpolarea cubică este C¹, dar nu C², iar două logituri pot fi aproape egale la o distanță sub pasul 10⁻⁶. Diferența centrală la pasul 10⁻⁶ greșea cu 3,7·10⁻⁵ relativ, iar la pasul 16× mai mic coincidea cu gradientul analitic (2,6·10⁻⁶). | Limitare a verificării, nu eroare de gradient |
| Fisher crește (0,37989 → 0,46466), cea mai slabă pereche scade (0,03211 → 0,02035) | Termenul de separare este **media** penalizărilor pe perechi, `softplus(log 4 − log r)`. Sub marjă, aceasta este practic `log 4 − media(log r)`, adică logaritmul mediei geometrice a raporturilor. O pereche poate pierde separare dacă celelalte câștigă mai mult. În plus, separarea spectrului (log\|X'\|) nu este un termen al funcției de eroare, ci doar un diagnostic. | Proprietate a obiectivului, nu eroare de calcul |
| Formule cu fals pozitive acceptate | Cu `strict=False`, o formulă cu un fals pozitiv și sensibilitate 100% primea statusul `experimental_invariant` (acceptată): specificitatea 0,96 ≥ 0,75 trecea poarta. În modul strict (implicit) era deja blocată. | **Defect real al porții de acceptare** |

**Nu există o eroare matematică în gradientul analitic.**

- **În colțul inițial:** valoarea calculată este un subgradient valid. Pentru 5 clase echilibrate, `classifier_bias` are în fiecare componentă derivatele laterale −0,3 (stânga) și +0,9 (dreapta), iar valorile analitice din 2.6.0 (+0,075 … −0,15) se află între ele.
- **În toate punctele diferențiabile verificate:** după perturbare și după antrenare, la 5 și 6 clase, gradientul coincide cu diferențele finite. Eroarea relativă este ≤ 2·10⁻⁵ (de regulă 10⁻¹¹–10⁻⁹).
- **De ce diferența era aceeași la toate formulele:** în punctul inițial toate logiturile sunt zero, deci rândul `classifier_bias` nu depinde de formulă. Pe corpusul cu 6 clase toate formulele dau analitic +0,0861, diferențe finite +0,1221 și derivate laterale +0,0621 / +0,1821.

## 2. Remedieri

### 2.1 Subgradient independent de ordinea claselor (`end_to_end.tied_extreme`)

- **Valoarea** este exact `max`/`min`.
- **La egalitate,** gradientul se împarte în mod egal între toate clasele egale: un subgradient valid, simetric la orice permutare a fonemelor.
- **La extrem unic,** valoarea și gradientul sunt identice bit cu bit cu `torch.max`/`torch.min`.
- **Funcția obiectiv este aceeași.** Se schimbă doar subgradientul ales în colțuri.
- **Verificat:**
  - la 5 clase echilibrate și decizie zero, gradientul lui `separation` față de bias este același pentru toate clasele (2.6.0: +0,075, +0,175, 0, −0,1, −0,15, în ordinea etichetelor);
  - pe 2 clase (fără egalități), rezultatul antrenării este identic bit cu bit cu 2.6.0 (399/399 de coeficienți).

### 2.2 Verificarea gradientului (`_compare_directional`, `_verify_gradients`)

- **Pași de diferențe finite:** diferența centrală se încearcă la pașii h, h/16 și h/256.
  - **Gradient:** trece dacă coincide cu valoarea analitică la unul dintre pași (toleranță relativă 2·10⁻⁵). O eroare reală rămâne la toți pașii și pică.
  - **Colț:** dacă saltul dintre derivatele laterale nu scade odată cu pasul, punctul este un colț real. Valoarea analitică trebuie atunci să fie un subgradient, adică să se afle între derivatele laterale (`kind="subgradient"`, `differentiable=false`, cu `left_derivative` și `right_derivative` raportate).
- **Trei verificări:**
  1. în punctul de start;
  2. dacă punctul de start are colțuri, **strict, într-un punct diferențiabil apropiat**: toți coeficienții deplasați cu 10⁻³ (deplasare relativă, aleatoare cu seed fix), apoi restaurați exact;
  3. **după antrenare**, pe coeficienții selectați (`gradient_checks_after_training`).
- **Verdict:** `gradient_verification` cuprinde:
  - `passed`;
  - `strict_at_differentiable_points`;
  - `perturbed_points_differentiable`;
  - lista colțurilor și a eșecurilor.
- **Restaurare exactă:** coeficienții se restaurează prin copiere, nu prin adunări. Verificarea nu mai schimbă antrenarea (verificat: aceiași coeficienți cu și fără verificare).

### 2.3 Fals pozitive: niciodată acceptate (`validation.false_positive_count`)

- **Verificare nouă:** `zero_false_positives` intră în toate verificările de performanță (validare, test independent, subraportul natural), în **ambele** moduri, strict și nestrict.
- **Ce se numără:** fals pozitivele per înregistrare, per fereastră eligibilă și în fiecare comparație direcțională (față de alt fonem și față de liniște, zgomot sau alt fond).
- **Efect:** o formulă cu un singur fals pozitiv nu mai poate primi `experimental_invariant` sau `independently_validated`, oricare ar fi sensibilitatea, și nici un test independent curat nu o salvează. Cazul cu sensibilitate 100% și un fals pozitiv primea în 2.6.0 `experimental_invariant`; acum primește `promising_candidate`, care nu este acceptare.
- **Fără regresie:** pe cercetarea clasică de referință, statusurile și jurnalele sunt identice cu 2.6.0, exceptând noua verificare.

### 2.4 Separarea tuturor perechilor

- **Raport nou `representation.pair_changes`**, pentru trăsăturile formulei și pentru spectrul log\|X'\|, între starea inițială și cea selectată:
  - toate raporturile pe perechi (`pair_distance_ratios`);
  - numărul de perechi care au pierdut separare;
  - pierderea relativă maximă și perechea cea mai afectată;
  - indicatorul `mean_improved_while_worst_pair_fell`.

  Astfel, o creștere a mediei nu mai poate ascunde o pereche degradată.
- **Opțiune nouă `pair_temperature`** (`--joint '{"pair_temperature":0.5}'`): agregarea `T·log(mean(exp(penalizare/T)))` în locul mediei. Valoarea se situează între medie și perechea cea mai slabă, iar câștigul la o pereche nu mai poate compensa pierderea alteia. Implicit `None`, adică media din 2.6.0; motivul e în secțiunea 3.2.

## 3. Măsurători

### 3.1 Verificarea gradientului

| Corpus | 2.6.0 | 2.6.1 |
|---|---|---|
| 5 clase echilibrate, 1 formulă | `classifier_weight` (eroare 0,021), `classifier_bias` (0,048) și direcția aleatoare (0,011) eșuează | toate trec: 3 colțuri recunoscute ca subgradienți valizi; strict în punctul perturbat (11/11) și după antrenare (11/11) |
| 6 clase, 6 formule antrenate împreună, 3 seed-uri (18 antrenări) | `classifier_bias` și direcția aleatoare eșuează la toate formulele | **18/18 trec**: colțuri doar în blocurile deciziei, la start; 27–31 de verificări stricte per formulă |

Notă: înainte de rafinarea pasului, 5 din 6 formule picau la blocul `frequency`, cu o eroare de 3,7·10⁻⁵ relativ la pasul 10⁻⁶. La pasul h/16 eroarea scade la 2,6·10⁻⁶. Detaliile sunt în secțiunea 1.

### 3.2 Funcția de eroare pentru separarea tuturor fonemelor

Benchmark comun: 6 clase, 18 vorbitori, 6 formule × 3 seed-uri, 80 de pași. „Compromis” = Fisher crește, iar cea mai slabă pereche scade (fenomenul din audit).

| Variantă | TEST acuratețe | TEST cea mai slabă pereche | TEST cea mai slabă clasă | Compromis în spectru | Compromis în trăsături |
|---|---:|---:|---:|---:|---:|
| 2.6.0 | 0,663 | 0,641 | 0,296 | 39% | 11% |
| 2.6.1 (subgradient simetric) | 0,643 | 0,636 | 0,283 | 44% | 17% |
| 2.6.1 + `pair_temperature` 1,0 | 0,588 | 0,621 | 0,281 | 50% | 11% |
| 2.6.1 + `pair_temperature` 0,5 | 0,616 | 0,641 | 0,294 | 33% | 17% |
| 2.6.1 + `representation_worst_pair` 0,1 | 0,596 | 0,629 | 0,290 | 33% | 6% |

Diferențe pereche cu pereche (aceeași formulă, același seed), media ± eroarea standard:

| Comparație | TEST acuratețe | Cea mai slabă pereche | Cea mai slabă clasă |
|---|---:|---:|---:|
| 2.6.1 față de 2.6.0 | −0,021 ± 0,015 | −0,005 ± 0,015 | −0,014 ± 0,033 |
| `pair_temperature` 0,5 față de 2.6.1 | −0,027 ± 0,023 | +0,005 ± 0,019 | +0,011 ± 0,033 |
| `pair_temperature` 1,0 față de 2.6.1 | −0,055 ± 0,022 | −0,015 ± 0,019 | −0,001 ± 0,027 |
| `representation_worst_pair` 0,1 față de 2.6.1 | −0,047 ± 0,018 | −0,007 ± 0,012 | +0,007 ± 0,022 |

Concluzii:

- **Compromisul semnalat de audit se reproduce:** în 39–44% din antrenări, în spectrul log\|X'\|.
- **Nicio variantă de agregare** nu îmbunătățește semnificativ cea mai slabă pereche sau cea mai slabă clasă pe TEST, iar toate scad acuratețea. Implicitul rămâne media. `pair_temperature` 0,5 este cea mai apropiată de neutru și trebuie măsurată pe vorbire naturală.
- **Subgradientul simetric** schimbă doar primul pas. Efectul pe acuratețe (−0,021 ± 0,015; 12/18 mai slab) nu e semnificativ statistic, dar e raportat. Corecția e necesară pentru independența de ordinea fonemelor, nu pentru acuratețe.

### 3.3 Fără regresii

- **Cercetarea clasică:** jurnal identic cu 2.6.0, exceptând câmpul nou `zero_false_positives`; statusuri identice.
- **Antrenarea comună fără egalități** (2 clase, fără verificare): identică bit cu bit cu 2.6.0.
- **Cu egalități** (3 sau mai multe clase), rezultatele comune se schimbă de la primul pas, cum era de așteptat. Pe corpusul de cercetare cu 3 clase, cu verificarea activă, o formulă a trecut din `promising_candidate` în `rejected`. Validarea ei a scăzut de la F1 1,0 la 0,82, din cauza pornirii diferite. Niciuna dintre cele două variante nu era acceptată (2.6.0 avea deja confuzii în modul strict).
- **Timp:** cercetarea comună cu verificarea activă trece de la 12,8 s la 14,1 s (+10%, din verificarea suplimentară după antrenare și în punctul perturbat).
- **Suita:** 224 de teste trecute, 3 omise (CUDA, fără GPU).

## 4. Teste noi (`tests/test_gradient_audit.py`, 10 teste)

- `tied_extreme`: valoare exactă, gradient împărțit egal la egalitate, identic bit cu bit cu `torch.max`/`min` la extrem unic, simetric la permutarea claselor (și dovada defectului vechi);
- gradientul lui `separation` la decizia zero este egal pentru clase echilibrate;
- `_compare_directional`:
  - gradient corect;
  - gradient greșit (nu este scuzat ca un colț);
  - colț real, cu subgradient valid sau invalid;
  - curbură mare;
  - funcție C¹ cu punct de frângere sub pas (trece după rafinare, cu valoarea corectă, iar o valoare greșită pică);
- restaurarea bit cu bit a coeficienților după verificare (cu și fără perturbare);
- antrenare cu 5 clase: colțuri la start doar în blocurile deciziei, verificare strictă în punctul diferențiabil și după antrenare;
- verificarea nu schimbă coeficienții antrenați;
- fals pozitiv cu sensibilitate 100%, respins în ambele moduri, chiar și cu test independent curat;
- raportul pe perechi detectează perechea degradată ascunsă de o medie mai bună;
- `pair_temperature` se află între medie și perechea cea mai slabă; implicit neschimbat.

## 5. Limitări

- **La un colț, verificarea este o condiție necesară** (valoarea între derivatele laterale pe direcția verificată), nu o demonstrație că vectorul întreg aparține subdiferențialului. Termenul `separation` este convex în logituri, deci condiția verificată este cea corectă pentru el.
- **Separarea spectrului (log\|X'\|) rămâne un diagnostic, nu un termen al funcției de eroare.** Legea spectrală e antrenată pentru formulă și decizie; impunerea unei separări în spectru ar schimba arhitectura și nu s-a făcut.
- **Problema celei mai slabe perechi rămâne deschisă.** Pe corpusul sintetic, nicio agregare testată nu o rezolvă fără pierdere de acuratețe. Pe corpusul auditului trebuie măsurate `pair_temperature` 0,5 și `representation_worst_pair` cu `pair_changes`.
- **Datele auditului nu au fost disponibile:** valoarea exactă 0,02 nu a fost reprodusă pe ele. Pe 5 clase, eroarea lui `classifier_weight` era 0,021, iar a lui `classifier_bias` 0,048. Pe 6 clase, `classifier_bias` avea 0,036. Mecanismul (aceeași valoare la toate formulele, fiindcă logiturile inițiale sunt zero) este același.

## 6. Comenzi (PowerShell)

```powershell
Expand-Archive .\phonolab-v2.6.1-remediere.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pytest -q
python -m pytest -q tests\test_gradient_audit.py

# Cercetare comună cu verificarea gradientului (implicit activă); verdictul e în diagnosticele fiecărei formule:
# gradient_verification.passed, .nondifferentiable, gradient_checks_after_training
python -m phonolab discover --dataset .\corpus --results .\runs\audit --device cpu --training-mode joint `
  --joint '{"steps":80}'

# Separarea tuturor perechilor: varianta de măsurat pe vorbire naturală (comparați representation.pair_changes)
python -m phonolab discover --dataset .\corpus --results .\runs\audit-t05 --device cpu --training-mode joint `
  --joint '{"steps":80,"pair_temperature":0.5}'

# Verificarea pe 6 clase din acest raport (seed 0)
python -I .\docs\rezultate-2.1\remediere-2.6.1\bench_checks.py 0
```
