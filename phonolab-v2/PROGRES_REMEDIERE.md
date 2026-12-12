# Registrul remedierii Phonolab V2 (după auditul PAS 9)

## Lotul curent

**L25 · AC-28 (HIGH), AC-31 (HIGH), DSR-18 (HIGH) · PREGĂTIT, neautorizat.** L24 este încheiat (secțiunea „Loturi încheiate / L24”). Implementarea și testele L25 așteaptă o autorizare separată. Etapele C și D rămân **neaprobate**, iar EV-04 rămâne deschis. Etapa E nu începe, iar etapa 7 CUDA rămâne suspendată.

* **N-6** este identificator suplimentar permanent, cu starea DESCHIS (decizia utilizatorului din 2026-12-12). Nu face parte din L25.
  * Pentru N-6 se propune o remediere separată, **L25b**, imediat după L25. Ea depinde de AC-28 și DSR-18, care schimbă SE-urile pe care se sprijină proba de închidere („Constatări suplimentare urmărite / N-6”).
  * Propunerea așteaptă decizia utilizatorului.
* **Repere.**
  * Se lucrează în `giigii91/piper`, pe ramura `ccr-f01b93b3-6fni21`, în directorul `phonolab-v2/`.
  * Baza este codul de după L24 (commitul `386b1af`).
  * Auditul citează liniile de la `e10e192`. Liniile de mai jos sunt cele de după L24.
* **AC-28, reverificat static: CONFIRMATĂ static.**
  * `trajectory.py:1201` (`pair_series`): `separation = median(|f_b − f_a|)` dă un singur ρ (`pair_noise_correlation`, `:1202–1203`) pentru toate cadrele perechii. `worst` (`:1204–1205`) îl aplică fiecărui punct al lui `lr`, `df`, `dL`.
  * `events.py:855–860` (`group_series`): ρ al fiecărei perechi de membri vine din diferența medianelor frecvențelor (`median[n] − median[m]`), deci tot o singură separare pe interval. `rho_f` / `rho_L` intră în `group_relations` (inclusiv în inflația AC-29 din L24, care este corectă pentru matricea primită, dar nu și pentru o matrice subestimată).
  * O pereche apropiată numai în câteva cadre curate primește corelația separării mediane, iar SE-urile distanțelor, rapoartelor și înclinării pot fi prea mici.
* **AC-31, reverificat static: CONFIRMATĂ static.**
  * `trajectory.py:1054–1057` (`phase_properties`, `phv`): reziduul `_phase_residuals` (`events.py:295–301`, avansul fazei minus 2π × trapezul frecvenței) este normalizat numai cu σφᵢ² + σφⱼ². Incertitudinea frecvenței, care intră în avans cu π²Δt²(σfᵢ² + σfⱼ²), lipsește.
  * `phase_steps` (`trajectory.py:1015–1031`, pentru salturi) adaugă termenul frecvenței (`:1028–1029`), dar omite covarianța fazelor la ferestre suprapuse (−2 Cov(φᵢ, φⱼ)) și covarianța frecvențelor.
* **DSR-18, reverificat static: CONFIRMATĂ static.**
  * `grammar.py:904–945` (`input_correlation`) aplică limita `_coefficient_correlation` (`:883`), care este corelația a doi coeficienți STFT sub zgomot alb la același moment, oricărei perechi de intrări pe componente ale aceluiași mod: medianelor, derivatelor, caracteristicilor compuse.
  * Separarea este cea a frecvențelor reprezentative, rotunjită la 0,01 cicluri (`:940`).
  * Un câștig comun sau o înclinare comună (erori corelate +1 ale nivelurilor logaritmice, oricât de departe ar fi binurile) nu este acoperit. Pentru `b − a` cu sensibilități de același semn, termenul încrucișat este subestimat.
* **De confirmat prin rulare la începutul lotului:** pe codul de după L24, cu date sintetice. Constatările de mai sus sunt numai statice.
* **Cerințe afectate** (rândurile din registru): AC-28: R3, R11, R26, PAS 3.2, PAS 4.5, PAS 6.6, PAS 6.8; AC-31: R2, R3, R9, R11, R26, PAS 6.8; DSR-18: R11, R26, PAS 6.5, PAS 6.6, PAS 6.8, PAS 9.1, PAS 9.11.
* **Ce cere AUDIT_REMEDIERI.md §3 (3.6 în plan):** limitele se derivă din separările locale ale frecvențelor, ținând seama de tipul mărimii. Corelația calculată pentru zgomot alb se folosește numai în limitele acelui model. Incertitudinea frecvenței și dependențele intră în reziduul de fază.
* **Criteriile de acceptare** (AUDIT_TESTE_PAS_10.md), pe stimuli sintetici:
  * **AC-28:** pereche și triplet cu separare variabilă; SE comparat cu Jacobianul și cu corelația calculată la fiecare cadru. La fiecare cadru, SE urmează Jacobianul și distanța locală; mutarea distanțelor între cadre nu permută implicit covarianța mediană în fiecare poziție;
  * **AC-31:** se variază separat zgomotul de fază, frecvența și corelația între ferestre și se verifică scala `phv` și pragul salturilor. Când incertitudinea frecvenței crește la același zgomot de fază, SE-ul reziduului include termenul acumulat; pentru erori comune se folosește covarianța prescrisă;
  * **DSR-18:** câștig comun, înclinare spectrală comună și zgomot alb independent pe aceleași două componente. Cazul comun include covarianța fizică impusă. Limita sub zgomot alb este verificată numai în ipoteza proprie, alături de modelul cu erori comune puternice.
* **Control general:** sub zgomot alb independent, la separare constantă, SE-urile și corelațiile sunt cele existente. Pragurile (α, factorul 2·SD al salturilor) nu se ajustează după rezultatele testelor.
* **Regresie de rulat:**
  * testele etapelor C și D (perechi, grupuri, fază, gramatică), comparate cu baza L24 și cu diagnosticul C/D din registru;
  * L01–L24, L08b și `tests/test_probleme_deschise.py`, pe ambele versiuni Python, pe o revizie fixă;
  * proba D4 a lui N-6 (`perturbation_sensitivity`), raportată separat, pentru că L25 schimbă SE-urile pe care se sprijină.

  Schimbarea lui `trajectory.py` / `events.py` / `grammar.py` cere revizii noi; efectul asupra cache-urilor, `EventSet` și checkpointurilor D trebuie verificat.
* **Experiment sau mediu:** NU NECESITĂ pentru niciunul (stimuli sintetici deterministici; covarianța impusă este cunoscută). Calibrarea acoperirii rămâne EV-03. Nu se rulează nimic pe VALIDATION sau TEST reale.
* **După autorizare:** reproducerea pe codul vechi, implementarea, verificarea statică, testele sintetice, testele L01–L24 și L08b, regresia, actualizarea registrului, commitul și push-ul.

## Loturi încheiate

### L01 · DSR-23 (CRITICAL) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `6dba05e`. Registrul a fost actualizat în commitul următor.
* **Defectul.** Splitul discovery / held-out al etapei D folosea numai hash-ul numelui unității (`cancellation.split_units`). Două copii redenumite ale aceluiași semnal puteau cădea în părți opuse.
* **Modificări (fișier: funcție):**
  * `phonolab/cancellation.py`:
    * noi: `identity_components`, `identity_split`, `split_design`, `check_split`, `SplitIdentityError`, `IDENTITY_KINDS`, `SPLIT_RULE`;
    * `split_units` devine wrapper fără identități, cu același rezultat ca înainte.
  * Regula de unire:
    * unitățile care au în comun aceeași înregistrare sursă (`recording` / `source_record_id`), același `source_pcm_sha256` sau același `segment_pcm_sha256` formează o componentă conexă (union-find, independent de ordinea rândurilor);
    * componenta merge în held-out dacă `sha256(salt:cea mai mică unitate) < 1/3`. O unitate izolată păstrează exact regula veche;
    * valorile goale nu unesc nimic. Hash-urile care nu au 64 de caractere hex (`provenance.valid_fingerprint`) nu unesc nimic;
    * ambele sunt numărate (`missing_values`, `invalid_values`, `rows_without_pcm_identity`), iar rândurile rămân în analiză.
  * `phonolab/decompose.py` `Design`: câmpuri opționale `source_pcm` și `segment_pcm` (implicit `""`), păstrate de `subset`. Constructorii poziționali existenți sunt neschimbați.
  * `phonolab/stage_d.py`:
    * `design_for` transmite `source_pcm_sha256` și `segment_pcm_sha256` ale fiecărui rând;
    * `analyze` face splitul cu `split_design` și raportează `report["protocol"]["physical_identity"]` (componente, componentele unite cu tipul de identitate, `separated_by_name_rule`, `pairs_separated_by_name_rule`, `overlap_after_split`, valorile lipsă sau invalide) și `held_out_unit_ids`;
    * `cancellation`: fallback-ul folosește `split_design`, iar un split primit este verificat cu `check_split`, cu `StageDError` înainte de orice calcul.
  * `phonolab/stage_d_audit.py`: cele patru apeluri folosesc `split_design`. Designurile sintetice de acolo nu au identități PCM, deci partiția lor este neschimbată.
  * `tests/test_remediere_l01.py`: 8 teste sintetice, nou.
* **Cerințe.**
  * R31 și R15 primesc garanția că o componentă de identitate fizică nu traversează splitul intern D.
  * R12, R21 și R24 rămân dependente de alte defecte.
  * Nicio cerință nu devine INTEGRALĂ: R15 și R31 au încă DSR-25, DSR-29, DSR-32, DSR-33, ST-16 și ST-17 deschise.
* **Verificare statică.**
  * `py_compile` și `pyflakes` sunt curate pe cele 4 module și pe test.
  * Scanarea AST nu găsește parametri nefolosiți noi; rămâne doar `cancellation.judge(p_in)`, care exista dinainte.
  * `grep`: nu mai există niciun apel `split_units` în etapa D. Rămân numai definiția și `__all__`.
* **Comenzile de test** (din `phonolab-v2/`, cu interpretorul venv al sesiunii, Python 3.13, pytest 9.2.0):
  * `python -m pytest tests/test_remediere_l01.py -q -p no:cacheprovider`
  * pe codul vechi: același fișier, rulat dintr-un worktree la `e2c4798`.
  * regresia D: `python -m pytest tests/test_stage_d.py tests/test_stage_d3.py tests/test_stage_d5.py -q -p no:cacheprovider -rfE`, pe codul nou și pe worktree-ul `e2c4798`.
* **Rezultate efective.**
  * **Înainte de corecție** (`e2c4798`): 6 eșuate, 2 trecute.
    * Cazul defect este reprodus: `copiile sunt în părți opuse: 5 rânduri ale lor în held-out` (sursa A și copia B; modul `confirmed_speaker`; intervalul duplicat din alt fișier).
    * Splitul extern care separă copiile nu este refuzat (`DID NOT RAISE StageDError`).
    * Două controale pozitive eșuează numai pentru că lipsește noul câmp de raport (`held_out_unit_ids`), nu din cauza defectului.
    * Trec: premisa (regula veche separă cele două nume) și determinismul la reordonarea rândurilor.
  * **După corecție** (`6dba05e`): **8 trecute, 0 eșuate**, în 1,5 s.
  * **Regresia D existentă:** identic pe codul nou și pe `e2c4798`: **57 trecute, 12 eșuate**, cu aceleași 12 ID-uri de test, în 670 s fiecare. Comanda a folosit `--deselect tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events`.
    * Cele 12 eșecuri sunt anterioare lui L01 și au aceleași mesaje pe ambele versiuni: 1 în `test_stage_d.py`, 1 în `test_stage_d3.py`, 10 în `test_stage_d5.py`. Fiecare are cauza confirmată, revizia care l-a introdus și lotul în secțiunea [Regresia D după L01](#regresia-d-după-l01-cele-12-teste-eșuate-modulele-care-nu-se-încarcă-testul-oprit) de mai jos.
    * `test_orchestrator_end_to_end_on_synthetic_events` (o analiză completă, cu audituri sintetice) **nu s-a terminat** după peste 41 min de CPU nici pe `e2c4798`, nici pe codul nou. A fost oprit pe ambele, deci rezultatul lui este necunoscut. Lentoarea exista dinainte, nu vine din L01. Traseul real `analyze` → split este acoperit de `tests/test_remediere_l01.py`.
  * `tests/test_stage_d2.py` și `tests/test_stage_d4.py` nu se pot colecta nici pe `e2c4798` (ImportError `extend_chains`, `triplet_relations`). Este defectul vechi TS-02, planificat în L53.
* **Controale verificate:**
  * înregistrările independente ajung în ambele părți, iar partiția lor este identică cu regula pe nume;
  * reordonarea rândurilor dă un `report["protocol"]` identic;
  * două hash-uri goale și un hash invalid nu unesc înregistrări: trei unități, cu 15 rânduri raportate fără identitate PCM, iar niciun rând nu este pierdut.
* **Trasabilitate DSR-23 ↔ DSR-32.** Ambele ating `stage_d.cancellation` (`stage_d.py:1644–1675`).
  * L01 acoperă numai refuzul unui split dat din exterior care pune pe ambele părți unități din aceeași componentă de identitate fizică. Asta include aceeași unitate în ambele mulțimi, fiindcă o unitate este propria ei componentă. Testul: `test_external_split_that_separates_a_physical_copy_is_refused`.
  * **DSR-32 rămâne DESCHIS (L05).** Închis ulterior în L05 (secțiunea „L05”). Nu sunt acoperite de L01:
    * API-urile publice `cancellation.search`, `cancellation.confirm` și `discover` (`cancellation.py:326–375` în audit), care primesc în continuare mulțimi neverificate;
    * proveniența splitului pentru scorurile precalculate;
    * criteriile proprii DSR-32 (o unitate comună, mulțimi identice, split autentic disjunct, refuz înainte de ajustare), care nu au fost testate.
* **În afara lotului:**
  * duplicatele exacte din aceeași parte încă pseudoreplică: DSR-29 (L03) și DSR-11 (L37);
  * datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST.
* **Consecințe.**
  * Pe un corpus cu copii redenumite, partiția D se schimbă față de rulările anterioare.
  * Fazele din checkpoint se invalidează automat, fiindcă amprenta de cod include `stage_d` și `cancellation`.
  * Raportul are câmpurile noi `protocol.physical_identity` și `protocol.held_out_unit_ids`.
* **Experiment sau hardware:** NU NECESITĂ, fiindcă stimulul sintetic este suficient.

### Regresia D după L01: cele 12 teste eșuate, modulele care nu se încarcă, testul oprit

Analiză făcută pe 2026-12-09, numai pe date sintetice, fără nicio modificare de cod sau de test. Sursa este jurnalul pytest al regresiei L01, păstrat integral (278 de linii, același set de eșecuri pe `e2c4798` și pe `6dba05e`).

Rulări suplimentare, toate țintite:

* **Bisectarea pe revizii.** Doar aceste 12 teste au fost rulate în worktree-uri separate, pe fiecare revizie de la ultima D5-3 (`6cdbc53`) până la PAS 9 (`e10e192`). Comanda, din `phonolab-v2/` al fiecărui worktree: `python -m pytest <cele 12 ID-uri> -q -p no:cacheprovider -rfE --tb=line`.

  | Revizia | Trecute / eșuate | Eșecuri noi față de revizia precedentă |
  |---|---|---|
  | `6cdbc53` (D5-3) | **12 / 0** | — |
  | `91e87f2` (PAS 1) | 10 / 2 | #1, #3 |
  | `038fb0b` (PAS 2) | 10 / 2 | — |
  | `9c26fde` (PAS 3) | 10 / 2 | — |
  | `17e6b16` (PAS 4) | 6 / 6 | #4, #7, #8, #12 |
  | `34496d6` (PAS 5) | 4 / 8 | #5, #6 |
  | `278af60` (PAS 6) | 2 / 10 | #2, #10 |
  | `109fe1b` (PAS 7) | 1 / 11 | #11 |
  | `d07fc6a` (PAS 8) | 0 / 12 | #9 |
  | `e10e192` (PAS 9) | 0 / 12 | — |

  Toate cele 12 oracole treceau la D5-3. Niciun eșec nu vine din PAS 9 sau din L01.
* **Sonde pe semnalele sintetice ale testelor.** Sunt scripturi temporare, necomise. Ele citesc stările vârfurilor (`analyze(...).resolutions[0].peaks()`), componentele măsurate și ieșirile funcțiilor implicate pentru #1, #3, #4, #7, #8 și #11. Pentru #1 și #3 au fost rulate pe `6cdbc53` și pe `91e87f2`, cu `PYTHONPATH=.`, ca să se importe pachetul reviziei respective.

#### Tabelul celor 12 teste eșuate

| # | Test | Ce verifică | Rezultat așteptat | Rezultat primit | Cauza | Introdus la | Lotul care îl remediază |
|---|---|---|---|---|---|---|---|
| 1 | `tests/test_stage_d.py::test_stage_d_audit_command_passes` | Comanda `stage-d-audit` rulează toate verificările sintetice D, inclusiv invarianța la deplasarea în timp a fazei relative a unei perechi armonice cu vibrato (180 Hz + 360 Hz, ±3 % la 4 Hz, fereastra 32 ms) | Codul de ieșire 0 și faza relativă `crank1~2:rph_s/rph_c` măsurată la 3 deplasări și 2 valori ψ | `KeyError: 'isolated:res32:crank1~2:rph_s'` la `stage_d_audit.py:284`. Perechea `crank1~2` are numai `ovl` | **CONFIRMATĂ** (constatarea nouă N-1). Testul INTERFERENCE de coliniaritate din PAS 1 (`measurement.py:860–862`, `_interference_d2`) marchează vârfurile unei singure componente modulate în frecvență: la 180 Hz, 311 din 368 sunt `interference` cu cauza `noncollinear`, iar 0 sunt curate. Componenta de 180 Hz dispare și rămân două fragmente de 360 Hz (3 și 6 puncte curate). Fără perechea armonică nu se emite `rph` (`events.py:708–713`). La `6cdbc53`, același semnal dă componentele de 182,2 Hz și 364,5 Hz, cu câte 318 puncte. Separat, auditul se oprește cu o excepție în loc să consemneze verificarea ca nereușită sau nemăsurabilă (N-3) | `91e87f2` (PAS 1) | Neatribuit; nu este descris de niciunul dintre cele 156 de ID-uri. **Propunere: L28**, care atinge aceeași funcție `_interference_d2` (AC-42; AUDIT_CERINTE_34 1.1/1.2), plus EV-01 pentru calibrarea alarmelor. N-3 se poate trata în L54, cu robustețea auditului `stage_d_audit` (ST-13). Decizia aparține utilizatorului |
| 2 | `tests/test_stage_d3.py::test_dependent_inputs_use_the_worst_case_propagation` | Propagarea SE pentru `diff` cu intrări dependente: (a) aceeași componentă dă cazul cel mai rău; (b) componente cu frecvență nemăsurată dau ρ = 1; (c) două componente la 400 Hz distanță, cu frecvențele măsurate, dau ρ neglijabil și SE ≈ `hypot(s, s)` | (a) și (b) trec; (c) `input_rho_max < 1e-3` și SE = `hypot(s, s)` | (a) și (b) trec; (c) `input_rho_max = 1.0` | **CONFIRMATĂ** din cod. Testul trimite un `dict` simplu, fără atributul `window`. `columns_window` întoarce `None`, iar `input_correlation` întoarce intenționat cazul cel mai rău ρ = 1 (`grammar.py:742–743, 911–914`). Este același mecanism ca TS-01, partea a doua, dar TS-01 citează explicit numai proba D5 | `278af60` (PAS 6) | **L53** (TS-01), după **L25** (DSR-18). Valoarea așteptată ρ < 1e-3 este cea a modelului de zgomot alb, pe care DSR-18 o declară validă numai în modelul ei |
| 3 | `tests/test_stage_d5.py::test_indexed_events_reach_the_segment_features_with_units` | Evenimentele de formă indexate (al doilea maxim de frecvență, `fmax2_t`) ale unui ton de 800 Hz cu vibrato ±60 Hz la 5 Hz ajung în caracteristicile segmentului, cu unități | Există `isolated:res16:crank1:fmax2_t`, în secunde | Nicio caracteristică `fmax*`. `crank1` are numai `ton`, `toff` și `pieces_count` | **CONFIRMATĂ** (N-1, aceeași cauză ca la #1). 95,8 % din vârfuri sunt marcate, iar componenta are 4 puncte curate. La `6cdbc53` erau 5,7 % marcate și 384 de puncte curate. Pe un singur ton de 800 Hz (16 ms), cu zgomot 1e-4, rata INTERFERENCE crește cu adâncimea modulației: 0,040 la 0 Hz, 0,536 la 6 Hz, 0,903 la 20 Hz și 0,955 la 60 Hz. Cu zgomot 1e-2, la 60 Hz, scade la 0,032. Testul consideră deci curbura proprie a frecvenței ca interferență fizică, iar această abatere de model lipsește din varianța testului | `91e87f2` (PAS 1) | Ca la #1: neatribuit, **propunere L28** + EV-01 |
| 4 | `tests/test_stage_d5.py::test_every_level_ordered_pair_and_every_triplet_is_generated` | Pe un complex de 6 componente: perechea de nivel `lrank5~6` și tripletele neconsecutive `crank1~2~4`, `crank2~4~6` | Cheile `…:lrank5~6:lr`, `…:crank1~2~4:sr` și `…:crank2~4~6:sr` | `lrank5~6:lr` există. `crank1~2~4:sr` lipsește, dar grupul `crank1~2~4` există și are `sr1` (42 de grupuri examinate, `gkmax = 6`, 0 trunchiate) | **CONFIRMATĂ** din cod și sondă. Contractul D8 a redenumit raportul tripletului în nume indexate `sr<m>`, pe cadrele comune tuturor membrilor (`events.py:161–164`). Generarea există; s-a schimbat numele | `17e6b16` (PAS 4) | **L53**. Familia TS-02, dar acest test nu este citat explicit în audit |
| 5 | `tests/test_stage_d5.py::test_chains_extend_beyond_any_rank_distance` | Lanțurile de evenimente se extind dincolo de orice distanță de rang (1 < 2 < 90 < 150) | Un lanț `crank1<2<90<150` | `ImportError: cannot import name 'extend_chains' from 'phonolab.grammar'` | **CONFIRMATĂ**: TS-02 explicit (`test_stage_d5.py:107–114`). Enumerarea lanțurilor se face acum pe evenimente și tokenuri (`grammar.py:366–478`, `ChainSpace`) | `34496d6` (PAS 5) | **L53** (TS-02) |
| 6 | `tests/test_stage_d5.py::test_chain_states_are_distinct_and_incomplete_chains_are_counted` | Stările lanțului (+1, −1, 0, 2) sunt distincte, iar lanțurile incomplete, mixte și simultane sunt numărate | Valorile `[1, -1, 0, 2]`, apoi `CHAIN_INCOMPLETE`, `CHAIN_MIXED` și `CHAIN_SIMULTANEOUS` = 1 | `StopIteration`: `generate` nu produce nicio relație `chain` din coloanele de ordine ale perechilor `o_on_max` / `o_max` | **CONFIRMATĂ** din cod. Lanțurile se construiesc acum din timpii evenimentelor componentelor (`chain_events`, `grammar.py:366–398`: `ton`, `tmax` sau evenimente indexate cu onset), nu din coloanele de ordine ale perechilor | `34496d6` (PAS 5) | **L53**. Familia TS-02, neciteată explicit |
| 7 | `tests/test_stage_d5.py::test_group_correspondence_is_validated_physically` | Validarea fizică a unui grup many-one, numai pe tabele: VALID, ENERGY_EXCESS, ENERGY_DEFICIT, SUCCESSIVE, RESOLVABLE și cazurile one-many | B cu 12 dB sub suma de putere a doi membri egali (−20 dB, 30 Hz distanță) → `ENERGY_DEFICIT` | `VALID`. Primele două aserțiuni trec | **CONFIRMATĂ** din cod. Calea pe tabele folosește acum marginile *coerente*: limita inferioară este `max(0, 2·max − sumă)` a amplitudinilor ponderate cu răspunsul ferestrei (`events.py:1306–1326`, linia 1319). Pentru doi membri egali ea este 0, fiindcă două componente coerente se pot anula, deci deficitul nu este demonstrabil. Oracolul vechi folosea suma de putere, care nu este o limită pentru componente coerente | `17e6b16` (PAS 4) | **L53**. Familia TS-01 / TS-02, neciteată explicit |
| 8 | `tests/test_stage_d5.py::test_only_valid_groups_give_group_relations` | Numai grupurile VALID dau relații de grup; doi membri succesivi nu formează un grup | `groups["many_one"] == {0: [0, 1]}`, `groups["state"][("many_one", 0)] == "SUCCESSIVE"`, `group_successive == 1`, niciun `group_valid` | `groups["many_one"] == {}`. Starea există sub cheia `("many_one", 0, (0, 1))` și este `SUCCESSIVE`; `group_successive == 1`, fără `group_valid` | **CONFIRMATĂ** din cod și sondă. `groups["many_one"]` conține acum numai grupurile VALID *certe*, iar `state` este indexat pe subset (`events.py:1359–1500`, `_match`). Comportamentul fizic cerut de test este respectat; s-a schimbat interfața | `17e6b16` (PAS 4) | **L53**. Familia TS-01 / TS-02, neciteată explicit |
| 9 | `tests/test_stage_d5.py::test_aggregated_table_is_reused_only_with_verified_provenance` | O tabelă C agregată se refolosește numai cu proveniență verificată (cheie de măsurare, interval, revizii) | `verify_provenance(...)["status"] == "VERIFIED"` pentru tabela autentică | `MISSING_KEYS` | **CONFIRMATĂ**: TS-01 explicit. Metadatele de probă nu au `label`, care este cerut în `ROW_KEYS` (`context.py:623, 675–677`). Chiar cu `label`, lipsesc producătorul și verificarea cache-ului. În plus, `segment_pcm_sha256 = "h{k}"` nu este un hash valid (după L01 este numărat ca invalid) | `d07fc6a` (PAS 8) | **L53** (TS-01) |
| 10 | `tests/test_stage_d5.py::test_inputs_on_shared_samples_carry_their_correlation` | Corelația erorilor a două intrări de pe aceleași eșantioane: liniile coincidente corelează, iar dincolo de lobul principal ρ este aproape zero | `rho[0] > 0.9` și `rho[2] < 1e-3` (500 Hz la 16 ms) | `rho = [1, 1, 1, 1]` | **CONFIRMATĂ**: TS-01 explicit. Probă cu `dict`, fără `window`, deci cazul cel mai rău ρ = 1 (`grammar.py:742–743, 911–914`). Același mecanism ca la #2 | `278af60` (PAS 6) | **L53** (TS-01), după **L25** (DSR-18) |
| 11 | `tests/test_stage_d5.py::test_periodicity_state_is_compared_across_resolutions` | Co-evoluția stării de periodicitate între rezoluții: părți comparate, acord, ponderile „armonic numai la o rezoluție” | `compared_parts == 3`, `agreement == 2/3` | `compared_parts == 3`, `agreement == 1.0` | **CONFIRMATĂ** din cod. Stările sunt acum șiruri cu trei valori (`"HARMONIC"`, …, `"UNKNOWN"`; `harmonics.py:947–981`). Testul trimite booleeni: `True == "HARMONIC"` este fals, deci toate părțile par nearmonice și acordul iese 1. Funcția acceptă tacit un tip de stare invalid și dă un rezultat fals în loc să refuze (N-2) | `109fe1b` (PAS 7) | **L53** pentru probă. Pentru N-2 (validarea stărilor), **propunere L31**, care tratează o singură stare fizică per rând (ST-10, aceeași familie de stări armonice). Decizia aparține utilizatorului |
| 12 | `tests/test_stage_d5.py::test_ledger_cursor_persists_and_continues_without_abandoning_families` | Cursorul registrului de grupuri persistă, iar o reluare cu buget mai mic continuă fără să abandoneze familii | Trece | `ImportError: cannot import name 'triplet_relations' from 'phonolab.events'`, la importul `from test_stage_d4 import _ledger_columns` | **CONFIRMATĂ**: TS-02 explicit. Testul depinde de modulul `test_stage_d4.py`, care nu se mai încarcă (vezi mai jos). Comportamentul propriu nu a fost evaluat | `17e6b16` (PAS 4) | **L53** (TS-02) |

**Bilanț.**

* Cauză confirmată pentru toate 12.
* **9 probe vechi** față de un contract schimbat intenționat: #2, #4, #5, #6, #7, #8, #9, #10, #12. S-au schimbat interfețe, nume sau modelul fizic al limitei. Pentru ele, remedierea înseamnă adaptarea probei.
* **1 probă veche** care dezvăluie și o validare lipsă: #11, constatarea N-2.
* **2 defecte reale de măsurare** în etapa C: #1 și #3, constatarea N-1.
* #1 arată în plus un audit care se oprește cu excepție în loc să consemneze eșecul: N-3.
* Niciun test nu a fost modificat și nicio toleranță nu a fost schimbată.

#### Modulele care nu se pot încărca

Sunt ținute separat de cele 12: pytest nu le colectează deloc, deci testele lor nu au rezultat.

| Modul | Teste blocate | Eroarea | Simbolul lipsă (verificat prin import) | Introdus la | Cauza | Lot |
|---|---|---|---|---|---|---|
| `tests/test_stage_d2.py` | 22 | `ImportError: cannot import name 'extend_chains' from 'phonolab.grammar'` (linia 18) | numai `extend_chains`; celelalte nume importate există, inclusiv `split_units`, păstrat ca wrapper de L01 | `34496d6` (PAS 5) | **CONFIRMATĂ**: TS-02 | **L53** |
| `tests/test_stage_d4.py` | 41 | `ImportError: cannot import name 'triplet_relations' from 'phonolab.events'` (liniile 13–14). Testul #12 cade din același motiv | numai `triplet_relations`; la rulare, liniile 634–642 importă și `extend_chains` | `17e6b16` (PAS 4) | **CONFIRMATĂ**: TS-02 | **L53** |

Rezultatul celor 63 de teste este **necunoscut**. Nu sunt numărate nici ca trecute, nici ca eșuate.

#### Testul oprit după 41 de minute

* **Testul:** `tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events`, ținut separat de cele 12.
* **Ce verifică:** `analyze` complet pe 48 de unități sintetice (bootstrap 40, test bootstrap 99, `top=6`, `min_units=12`), cu auditurile sintetice active implicit. Verifică:
  * starea `DONE` și nivelul `RECORDING_CONFOUNDED`;
  * clasa `rank1:f`;
  * cel puțin o reducere confirmată în held-out;
  * fazele, protocolul și registrul;
  * fișierele raportului;
  * modul `confirmed_speaker` → `NO_CONFIRMED_IDENTITY`.
* **Rezultat:** necunoscut la L01. A fost oprit după peste 41 min de CPU pe `e2c4798` și pe `6dba05e`. Nu a fost rulat în bisectare. **Diagnosticat la 2026-12-12:** testul se termină cu `ValueError` D9 (fereastra de măsurare neînregistrată în `EventSet`-ul sintetic), o probă veche (TS-01, L53); vezi „Al 13-lea eșec D” în secțiunea de diagnostic.
* **Eșantion de stive** (`faulthandler.dump_traceback_later`, o dată pe minut, 5 min, apoi oprit; pe `6dba05e`):
  * minutele 1–2: `phase_audit.phase_sensitivity` (`stage_d.py:2545`), care trece prin `events.segment_features` → `group_relations` → `trajectory.gls_fits`;
  * minutul 3: `uncertainty.perturbation_sensitivity` (`stage_d.py:2563`);
  * minutele 5–6: `resolution_study.empirical_coverage` (`stage_d.py:2569`), care trece prin `measurement.window_response`.

  Testul avansa, fără blocaj observat. După acestea urmează descompunerile `point` și `deep`, anularea cu bootstrap și profilele.
* **Cauza duratei:** **încă necunoscută**. Nu se știe dacă testul ar termina, nici care fază consumă restul timpului. Pentru o atribuire ar fi nevoie de o rulare completă cu cronometrarea fazelor. Înrudit, dar neconfirmat: `test_stage_d3.py::test_phase_properties_moved_by_polarity_are_recording_sensitive` a trecut, dar în 590 s.
* **Lot:** neatribuit până la diagnostic. Nu vine din L01, fiindcă oprirea s-a produs identic pe `e2c4798`.

#### Constatări noi, în afara celor 156 de ID-uri

Nu primesc ID canonic și nu schimbă numărătoarea registrului. Textul de mai jos este consemnarea inițială. **Decizia utilizatorului (2026-12-09): urmărire aprobată, cu N-1 în L28, N-2 în L31 și N-3 în L54.** Starea curentă și criteriile de acceptare sunt în secțiunea „Constatări suplimentare urmărite”.

* **N-1 · etapa C · probabil HIGH.**
  * O singură componentă modulată în frecvență este declarată INTERFERENCE, cu cauza fizică `noncollinear`, când SNR-ul este mare. Abaterea deterministă a punctelor reasignate, produsă de curbura frecvenței instantanee, nu intră în varianța testului χ² (`measurement.py:903–972`, `_interference_d2`; varianța la liniile 963–964).
  * Efect: fragmentare artificială și componente pierdute. Este exact opusul cerinței AUDIT_CERINTE_34 1.2 / L10. Pierderea afectează R1, R2, R7 și R9, cu evenimentele de formă și faza relativă.
  * Dovadă: #1, #3 și seria adâncime × zgomot de mai sus.
  * Propunere: alăturare la L28 (AC-42, aceeași funcție), cu oracolul „un ton cu FM cunoscut rămâne o componentă, cu puncte curate în proporția de la `6cdbc53`, la orice SNR”, plus EV-01.
* **N-2 · etapa D · MEDIUM.** `harmonics.periodicity_coevolution` acceptă stări care nu aparțin mulțimii definite și produce un acord fals, în loc să refuze. Propunere: L31.
* **N-3 · etapa D · LOW.**
  * `stage_d_audit.d2_checks` citește `features[...]` direct (`stage_d_audit.py:284`). O caracteristică nemăsurată oprește tot auditul cu `KeyError`, în loc să consemneze verificarea ca eșuată sau nemăsurabilă.
  * Nu face ca un audit fals să treacă: comanda iese cu eroare. Dar ascunde rezultatul celorlalte verificări.
  * Propunere: L54, cu ST-13.

#### Criterii de păstrat la adaptarea testelor vechi (obligatoriu în L53 / L54)

Adaptarea schimbă numai interfața sau numele. Oracolul matematic și cel de proveniență rămân la fel de stricte sau devin mai stricte. Nicio toleranță nu se lărgește, niciun prag nu se mută, iar niciun test nu este eliminat, marcat `skip` sau `xfail` pentru a obține verde.

* **#1, #3.** Nu se adaptează testul: semnalul, fereastra și oracolul rămân (faza relativă egală cu ψ în 0,02 rad la toate cele 3 deplasări, `stage_d_audit.py:285–286`; `fmax2_t` prezent, în s sau Hz). Se remediază măsurarea (N-1). Până atunci, eșecul rămâne consemnat ca rezultat negativ.
* **#2, #10.**
  * Probele primesc un obiect `Columns` cu fereastra declarată. Valoarea ρ < 1e-3 se cere numai în modelul de zgomot alb pentru care formula este demonstrată (DSR-18).
  * Se adaugă contracazurile negative din TS-01 și DSR-18: fereastra necunoscută → ρ = 1; câștig comun sau înclinare spectrală comună → nu se pretinde independență.
  * SE = `hypot(s, s)` rămâne cu `rtol = 1e-3`.
* **#4.** Numele devine `sr1`. Se verifică și valoarea raportului față de frecvențele cunoscute ale complexului și faptul că ea se calculează pe cadrele comune tuturor membrilor, nu doar existența cheii.
* **#5, #6, #12, modulele D2 și D4** (conform TS-02):
  * probe pe intrările reale ale lanțurilor (evenimente și tokenuri) și ale grupurilor;
  * un triplet pe suport comun;
  * extinderi pe mai multe bugete, fără abandonarea familiilor;
  * un lanț cu eveniment intermediar incompatibil;
  * stările +1, −1, 0 și 2 și contoarele `CHAIN_INCOMPLETE`, `CHAIN_MIXED` și `CHAIN_SIMULTANEOUS` păstrate ca valori exacte.
* **#7.** Cazul cu membri egali rămâne verificat ca VALID, deoarece deficitul nu este demonstrabil sub ipoteza coerentă. ENERGY_DEFICIT se cere pe membri inegali, la un nivel sub marginea coerentă `2·max − sumă − 3σ`, cu marginea calculată independent în test.
* **#8.** Se păstrează toate cele patru condiții (grupul nu devine relație, starea SUCCESSIVE, `group_successive == 1`, niciun `group_valid`) pe noua cheie `("many_one", 0, (0, 1))`.
* **#9.**
  * Metadate complete, cu `label` și hash-uri SHA-256 valide (64 de caractere hex), proveniență autentică de producător și cache verificat, conform TS-01.
  * Cazurile negative rămân separate: fiecare cheie absentă → `MISSING_KEYS`; interval sau revizie diferite → nepotrivire; lipsa provenienței → `PROVENANCE_MISSING`.
  * `VERIFIED` se cere numai când toate legăturile sunt dovedite.
* **#11.** Stările se dau cu valorile definite. Acordul 2/3 și ponderea 1/3 rămân exacte (`< 1e-12`). Se adaugă cazul negativ: o stare din afara mulțimii trebuie refuzată (N-2).
* **Testul end-to-end.** Nu se reduc bootstrap-ul, unitățile sau auditurile pentru a-l face să termine fără diagnostic. Se cronometrează întâi fazele.

### L02 · INT-05 (HIGH), DSR-33 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC · INT-05 VERIFICAT PE PYTHON 3.10 REAL

* **Commitul codului:** `3070d47`. Registrul a fost actualizat în commitul următor.
* **Constatările, reconfirmate prin rulare** pe codul de dinainte (`3762520`):
  * INT-05: pe Python 3.10.20 real, `AttributeError: module 'hashlib' has no attribute 'file_digest'` la `dataset.py:584`, la primul WAV;
  * DSR-33: sonda a înregistrat citirea sursei mixte în `collect_events` și `dataset_identity`, iar `stage-d --dataset` a deschis WAV-ul TEST `wav/9.wav`.
* **Modificări (fișier: funcție):**
  * `phonolab/dataset.py`:
    * INT-05: `file_sha256(path, block_size=HASH_BLOCK_BYTES)` (linia 439), SHA-256 incremental pe blocuri de 1 MiB (`readinto` într-un tampon fix), fără `hashlib.file_digest`. Este folosit de `_read_audio_rows` pentru hash-ul fiecărui WAV;
    * DSR-33: `_read_root` este împărțit în `_read_manifest` (manifestul, orfanii și declarația de scală, fără acces audio) și `_read_audio_rows` (decodarea, în ordinea și cu problemele de dinainte). Pentru `splits=None`, compunerea dă exact comportamentul vechi;
    * `load_dataset(..., splits=None)`: cu `splits` dat, se citesc întâi manifestele tuturor rădăcinilor, apoi `_check_declared_partitions` refuză orice rând fără partiție declarată și orice componentă de vorbitor / contribuitor / sursă (union-find `_Groups`, aceleași legături ca `_assign_splits`, fără hash-uri) care unește două partiții. Abia apoi se decodează **numai** rândurile partițiilor cerute; celelalte devin `WithheldRecord` (numai metadate);
    * `Dataset` primește câmpurile `partitions_read` și `withheld`, cu valori implicite; amprenta datasetului filtrat le include.
  * `phonolab/augment.py` `plan_augmentations`: zgomotul ambiental folosește `file_sha256` (linia 284).
  * `phonolab/context.py` `load_context(..., splits=None)`:
    * cu `splits`, o sursă ale cărei rânduri sunt în mai multe partiții (după manifest) este refuzată cu `ContextLeakError` înainte de orice citire;
    * o sursă fără rânduri din partițiile cerute nu este deschisă;
    * raportul primește `partitions_read` și `not_read_by_partition`.
  * `phonolab/stage_d.py`:
    * `_selected_sources` (nou, linia 335): verifică partiția **fiecărui** segment, în orice ordine, și refuză sursa mixtă cu `StageDError` înainte de orice `read_audio` sau scriere;
    * `dataset_identity`: `_refuse(splits)` (numai TRAIN) și `_selected_sources`;
    * `collect_events`: `_selected_sources` imediat după verificarea modurilor, înaintea `EventCache` și `GroupLedger`;
    * N-4 (vezi „Constatări suplimentare urmărite”): `stats = dict(stats)` (linia 452).
  * `phonolab/cli.py` `stage-d`: `load_context(args.dataset, splits=("train",))`. Comenzile `context` și `context-explore` sunt neschimbate și citesc toate partițiile.
  * `tests/test_remediere_l02.py`: 17 teste sintetice, nou. Sonda `Probe` înlocuiește `builtins.open`, `io.open` și `read_audio` (în `dataset`, `context`, `stage_d`) și oprește orice acces la o cale interzisă.
* **Cerințe.**
  * R15, R16, R17 și R31 nu mai depind de Python ≥ 3.11 pentru încărcare (INT-05).
  * R15, R31 și PAS 9.9: etapa D verifică partiția înainte de orice citire, atât în API, cât și în CLI (DSR-33).
  * Nicio cerință nu devine INTEGRALĂ: R15 și R31 au încă DSR-25, DSR-29, DSR-32, ST-16 și ST-17 deschise.
* **Verificare statică.**
  * `py_compile` curat pe cele 5 module și pe test, cu Python 3.13 și cu Python 3.10.20.
  * `pyflakes` curat pe aceleași fișiere.
  * Scanarea AST nu găsește parametri nefolosiți noi; rămâne doar `context.py:976 robust(beta)`, care exista dinainte.
  * `grep`: niciun apel `hashlib.file_digest` în `phonolab/`. Selecția surselor după `items[0].split` rămâne numai în `_selected_sources`, după verificarea tuturor segmentelor.
  * Toate cele 60 de module ale pachetului (fără `__main__`) se importă pe Python 3.10.20.
* **Medii.**
  * Python 3.13, venv-ul sesiunii: pytest 9.2.0, numpy 2.5.5, scipy 1.18.1.
  * **Python 3.10.20 real**, instalat cu `uv python install 3.10` (CPython 3.10.20, linux x86_64), într-un venv separat: numpy 2.2.6, scipy 1.15.3, pytest 9.2.0. Pe acest interpretor `hashlib.file_digest` nu există, deci INT-05 este verificat direct, nu prin simulare.
* **Comenzile de test** (din `phonolab-v2/`):
  * `python -m pytest tests/test_remediere_l02.py -q -p no:cacheprovider` cu fiecare interpretor; pe 3.10 cu `PYTHONPATH=.`;
  * pe codul vechi: același fișier, copiat temporar într-un worktree la `3762520`;
  * L01: `python -m pytest tests/test_remediere_l01.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: `python -m pytest tests/test_remediere_l01.py tests/test_dataset.py tests/test_integrity.py tests/test_pipeline.py tests/test_stage_b.py tests/test_stage_b_fixes.py tests/test_stage_c.py tests/test_stage_c2.py tests/test_stage_c_context.py tests/test_stage_c_fixes.py -q -p no:cacheprovider -rfE` (187 de teste), pe codul nou și pe worktree-ul `3762520`. Sunt toate fișierele care apelează `load_dataset`, `load_context` sau `plan_augmentations`. Testele D nu apelează `collect_events` sau `dataset_identity`.
* **Rezultate efective.**
  * **Înainte de corecție** (`3762520`):
    * Python 3.13: **16 eșuate, 1 trecut**. Trece numai controlul `test_general_loader_still_reads_every_partition`, cum era de așteptat.
    * Python 3.10.20 real: **17 eșuate**. Și controlul general cade, cu `AttributeError: ... 'file_digest'` (INT-05).
    * Cazurile defect reproduse:
      * `collect_events`, ordinea train_first: sursa mixtă este citită (sonda), iar ordinea test_first nu este refuzată și cade apoi cu `TypeError` (N-4);
      * `dataset_identity`, train_first: sursa mixtă este citită; test_first: `DID NOT RAISE StageDError`; `splits=("test",)` citește sursa TEST;
      * CLI: sonda înregistrează deschiderea WAV-ului TEST `wav/9.wav`;
      * sursa numai TRAIN nu putea fi colectată (`TypeError`, N-4);
      * încărcătorul nu avea parametrul `splits` (`TypeError`).
  * **După corecție:**
    * Python 3.13: **17 trecute, 0 eșuate**, în 1,0 s.
    * **Python 3.10.20 real: 17 trecute, 0 eșuate**, în 1,4 s.
  * **Cele 8 teste L01:** **8/8 trecute** pe Python 3.13 (1,5 s) și **8/8 trecute** pe Python 3.10.20 real (1,3 s).
  * **Regresia** (187 de teste): **identic pe codul nou și pe `3762520`: 163 trecute, 24 eșuate**, cu același set de 24 de ID-uri (comparat mecanic), în 395 s și 400 s.
    * `test_remediere_l01`, `test_dataset`, `test_integrity`, `test_pipeline`, `test_stage_b` și `test_stage_b_fixes` trec integral.
    * Toate cele 24 de eșecuri sunt în testele etapei C: `test_stage_c.py` 12, `test_stage_c2.py` 6, `test_stage_c_context.py` 3, `test_stage_c_fixes.py` 3. Sunt anterioare L02, fiindcă apar identic pe `3762520`.
    * Nu au fost analizate în L02 (etapa C este neaprobată), deci **cauza lor este necunoscută**. Asemănarea numelui unor teste cu N-1 nu este o dovadă: nu se atribuie nicio cauză (vezi „Cele 24 de eșecuri ale testelor etapei C · diagnostic deschis”, după L03). Nu au fost consemnate în registru înainte, fiindcă regresia L01 a acoperit numai testele D.
    * Lista completă:
      * `test_stage_c.py::test_no_invented_points_when_unresolvable`
      * `test_stage_c.py::test_linear_chirps`
      * `test_stage_c.py::test_nonlinear_trajectories`
      * `test_stage_c.py::test_amplitude_functions`
      * `test_stage_c.py::test_appearance_and_disappearance`
      * `test_stage_c.py::test_crossing_keeps_identity`
      * `test_stage_c.py::test_near_zero_amplitude`
      * `test_stage_c.py::test_phase_change`
      * `test_stage_c.py::test_harmonic_complex`
      * `test_stage_c.py::test_distributed_regions`
      * `test_stage_c.py::test_flags_and_peaks`
      * `test_stage_c.py::test_measure_cli`
      * `test_stage_c2.py::test_region_floor_is_compared_in_raw_power_units`
      * `test_stage_c2.py::test_spectral_gradient_uses_only_bins_above_the_floor`
      * `test_stage_c2.py::test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps`
      * `test_stage_c2.py::test_low_amplitude_and_unresolved_components_never_become_absent`
      * `test_stage_c2.py::test_mixture_check_needs_every_longer_resolution`
      * `test_stage_c2.py::test_numeric_audit_of_every_descriptor_family_passes`
      * `test_stage_c_context.py::test_parameter_roles_cover_every_field_and_reliability_only_tightens`
      * `test_stage_c_context.py::test_unmeasurable_is_not_absent`
      * `test_stage_c_context.py::test_gradients_and_displacement_follow_a_chirp`
      * `test_stage_c_fixes.py::test_stationary_tone_is_not_nonstationary_in_causal_mode`
      * `test_stage_c_fixes.py::test_prefix_on_every_quantity`
      * `test_stage_c_fixes.py::test_declared_latency_covers_measured_availability`
* **Consecințe de comportament (intenționate):**
  * `stage-d --dataset` cere acum ca fiecare rând din manifest să aibă partiția declarată. Altfel refuză cu `DatasetError`, fiindcă partiția ar trebui derivată din audio-ul tuturor partițiilor.
  * Amprenta (`fingerprint`) unui `Dataset` filtrat diferă de cea a datasetului complet; amprenta datasetului complet este neschimbată.
  * Raportul `load_context` are două chei noi: `partitions_read` și `not_read_by_partition`.
* **Limite rămase:**
  * Verificarea fizică între partiții, pe hash-ul fișierului și al PCM-ului, rămâne la încărcătorul general B (`splits=None`), fiindcă cere audio-ul tuturor partițiilor. Etapa D nu mai detectează singură un fișier TRAIN care este copia bit cu bit a unui fișier TEST. Detecția trebuie făcută de evaluarea B a aceluiași dataset; legătura este cu DSR-29 / L03.
  * DSR-32 rămâne deschis (L05).
  * Pe 3.10 a fost rulat numai ce privește L01 și L02, plus importul tuturor modulelor; suita completă nu a fost rulată pe 3.10.

### L03 · DSR-29 (HIGH), AR-09 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commiturile codului:** `d232e0b` (implementarea) și `b38bfa6` (corecția unei regresii găsite de suita D, descrisă mai jos). Registrul a fost actualizat în ultimul commit.
* **Constatările, reconfirmate prin rulare pe codul vechi** (`3ab41dc`, Python 3.10.20, `PYTHONPATH=.`; scriptul de demonstrație este temporar și necomis). Corpusul sintetic are 2 surse TRAIN × 4 segmente distincte, deci **8 observații**.
  * **DSR-29, linie identică repetată** în `segments_info.csv` (1.wav):
    * `load_context` dă 9 segmente, cu `1.wav` de două ori;
    * `collect_events` dă 9 rânduri de evenimente pentru 8 identificatori, ambele rânduri `1.wav` cu aceeași cheie de evenimente;
    * designul analizei D are **9 rânduri**. Observația este numărată de două ori.
    * Efectul pe o proprietate măsurată (`isolated:res16:energy_db`, unitatea rec0): 5 rânduri pentru 4 identificatori. Mediana se schimbă de la −23,099531 dB, cu fiecare identificator o dată, la −23,099292 dB cu rândul repetat. Diferența este mică aici numai pentru că segmentele sintetice sunt tonuri aproape egale; mecanismul (ponderea dublă) nu depinde de semnal.
  * **DSR-29, același id cu alt interval declarat** (1.wav, deplasat cu 20 ms, în fereastra de căutare de 50 ms): alinierea găsește ambele declarații în aceeași poziție (`exact` și `searched`). Rezultatul este același: 9 segmente, 9 rânduri de evenimente, 9 rânduri în design. Declarația contradictorie nu primește niciun diagnostic.
  * **DSR-29, îmbinarea C/D** (`stage_d.py`, linia veche `index = {item.get("segment_id"): i ...}`, executată verbatim): pentru un tabel C cu `1.wav` pe rândurile 0 și 2, indexul este `{"1.wav": 2, "2.wav": 1}`. Rândul 0 nu este folosit niciodată și nu apare niciun avertisment.
  * **AR-09** (fragmentele vechi din `analyze_c2.py` și `analyze_c3.py`, executate verbatim pe două tabele cu aceleași 3 observații, `1.wav` la 0 și 960 și `2.wav`, în altă ordine):
    * C2: `1.wav@0` nou este asociat cu `1.wav@960` vechi, iar `1.wav@960` nou tot cu `1.wav@960` vechi. Rândul vechi `1.wav@0` nu este comparat cu nimic;
    * C3 (cheie `(file, split)`): aceleași asocieri greșite;
    * C3 pe două tabele disjuncte: **0 perechi și `meta_identical = True`** (adevăr vid).
* **Regulile implementate (DSR-29), pe un singur concept de identitate:**
  * **Observația** este intervalul fizic: sursa și eșantioanele [start, stop) după localizare (`Segment.observation_id`, `context.observation_key`). Identificatorul nu intră în `metadata()`, deci digesturile și cheile de cache existente nu se schimbă.
  * **Ingestie, înainte de orice citire audio:**
    * rândurile cu același `file` și toate coloanele egale sunt un singur rând (`corpus.duplicates`, tipul `identical_row`, cu numerele rândurilor);
    * rândurile cu același `file` care diferă în orice coloană sunt o **coliziune**: segmentul este exclus (`segment_id_collision`), iar raportul păstrează rândurile și coloanele care diferă. Nu se alege una dintre declarații.
  * **După localizare:**
    * același interval, cu aceeași etichetă și aceleași metadate (`OBSERVATION_FIELDS`), sub alt nume este aceeași observație. Se păstrează id-ul cel mai mic, iar celălalt intră în `corpus.duplicates` (`same_observation`, cu `duplicate_of`);
    * același interval și aceeași etichetă, dar cu alte metadate, este un conflict: ambele sunt excluse (`observation_collision`);
    * același interval cu **etichete diferite** reprezintă adnotări distincte legitime. Ambele rânduri rămân, fiecare cu eticheta lui, grupate prin `observation_id` (`report["identity"]["multiple_annotations"]`). Nu se contopesc.
  * **Gărzi API**, pentru corpusuri și tabele construite în memorie, toate înainte de orice citire sau scriere: `check_observation_identity` refuză un id repetat sau același interval cu aceeași etichetă sub mai multe nume, în:
    * `stage_d._selected_sources`, deci `collect_events` și `dataset_identity`;
    * `stage_d.analyze`, pe rândurile tabelului de evenimente;
    * `context.measure_context`.
  * **Îmbinarea C/D:** `stage_d.align_context_rows` folosește cheia `segment_id` numai dacă este injectivă. Un id repetat dă `AMBIGUOUS_SEGMENT_ID` (agregatele nu se folosesc), iar un id lipsă dă `NOT_ALIGNED`, ca înainte.
* **Regulile implementate (AR-09):** `phonolab/table_match.py` (nou), cu `match_rows` și `metadata_identical`.
  * Două rânduri sunt candidate dacă au același id (`segment_id`, altfel `file`) și sunt egale în fiecare câmp de identitate prezent pe ambele părți: partiție, sursă, interval, rată, PCM. Un câmp absent pe o parte nu confirmă și nu infirmă; este numărat în `unverified_fields`.
  * O pereche se formează numai dintr-un grup conex 1–1. Orice alt grup este **AMBIGUOUS** și raportat (id, rândurile noi, rândurile vechi), fără nicio pereche. Un interval nou sub un nume vechi este **CONFLICT**.
  * Verdictele sunt `MATCHED`, `PARTIAL`, `AMBIGUOUS` și `NO_OVERLAP` (zero comparații). `metadata_identical` întoarce `None` fără perechi, niciodată `True` prin adevăr vid.
  * Scripturile de comparație folosesc comparatorul:
    * `docs/rezultate-2.1/etapa-C2/analyze_c2.py`, `analyze_c2b.py` și `etapa-C3/analyze_c3.py` scriu `row_match` în ieșire;
    * `etapa-D3/d1_compare.py` folosește `align_context_rows` și se oprește dacă alinierea nu este injectivă. Acest script nu era citat de AR-09, dar avea același tipar.
  * **Rezultatele JSON deja publicate ale acestor scripturi nu au fost regenerate**: ele provin din corpusul real, care nu se folosește aici. Ele rămân rezultatele istorice ale codului vechi.
* **Modificări (fișier: funcție):**
  * `phonolab/context.py`: `Segment.observation_id`; `ContextCorpus.duplicates`; `observation_key`, `OBSERVATION_FIELDS`, `observation_identity`, `check_observation_identity` (noi); `load_context` (cele două faze DSR-29, raportul `identity`); `measure_context` (gardă).
  * `phonolab/stage_d.py`: `_selected_sources` (gardă), `align_context_rows` (nou), `analyze` (gardă pe rândurile de evenimente; alinierea C/D prin `align_context_rows`).
  * `phonolab/table_match.py` (nou).
  * Cele 4 scripturi `docs/rezultate-2.1/...` de mai sus.
  * `tests/test_remediere_l03.py`: 17 teste sintetice, nou. Folosesc sonda și generatorul de corpus din `test_remediere_l02.py`.
* **Cerințe.**
  * R13, R15, R16, R21, R27 și R31 primesc garanția că o observație intră o singură dată în populația D și în îmbinarea C/D (DSR-29).
  * R16, R20 și R27: comparațiile de revizie nu mai asociază rânduri după o cheie neinjectivă (AR-09).
  * Nicio cerință nu devine INTEGRALĂ: R13, R16 și R27 au încă DSR-26 (L04) deschis, iar R15 și R31 au DSR-25, DSR-32, ST-16 și ST-17.
* **Verificare statică.**
  * `py_compile` curat pe toate fișierele modificate, cu Python 3.13 și 3.10.20. `pyflakes` curat pe `context.py`, `stage_d.py`, `table_match.py` și pe test.
  * Pe scripturile `docs`, pyflakes raportează 3 importuri nefolosite, **identice pe `3ab41dc`** (`EXCLUDED` în `analyze_c2.py`, `math` în `analyze_c3.py`, `is_evidence` în `d1_compare.py`). Nu au fost atinse.
  * Scanarea AST nu găsește parametri nefolosiți noi; rămâne doar `context.py:1142 robust(beta)`, care exista dinainte.
  * `grep`: nicio îmbinare `{... file / segment_id: i}` neverificată în `phonolab/` sau în scripturile `docs`.
  * Rămân indecși pe `file` în `phonolab/speakers.py:560` și `phonolab/corpus_links.py:371`, pe tabelele de vorbitori ale etapei B. Nu fac parte din DSR-29 sau AR-09; manifestul B refuză deja un `file` repetat (`dataset.py`, `_read_manifest`). Raportul de vorbitori ține de ST-20 (L05+); nu au fost modificați.
* **Mediul de test și o capcană găsită.**
  * Venv-ul Python 3.13 al sesiunii are pachetul instalat editabil. Importul unui **modul nou** dintr-un worktree vechi cade pe arborele curent, deci la prima rulare „înainte” pe 3.13 cinci teste AR-09 au trecut folosind `table_match.py` cel nou. Rularea aceea nu este validă ca rezultat „înainte”.
  * Rezultatele „înainte” de mai jos sunt pe Python 3.10.20 cu `PYTHONPATH=.`, unde `phonolab.table_match` lipsește corect (`ModuleNotFoundError`).
  * La L01 și L02 nu s-au adăugat module noi, deci rezultatele lor „înainte” nu sunt afectate.
* **Comenzile de test** (din `phonolab-v2/`):
  * `python -m pytest tests/test_remediere_l03.py -q -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.`);
  * pe codul vechi: același fișier copiat temporar într-un worktree la `3ab41dc`, cu Python 3.10.20 și `PYTHONPATH=.`;
  * L01 + L02 + L03: `python -m pytest tests/test_remediere_l01.py tests/test_remediere_l02.py tests/test_remediere_l03.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: cele 187 de teste din L02, plus `test_remediere_l02.py`, plus suita D (`test_stage_d.py`, `test_stage_d3.py`, `test_stage_d5.py`, cu `--deselect tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events`), pe codul nou și pe worktree-ul `3ab41dc`, cu Python 3.13. Suita D a fost inclusă fiindcă L03 modifică `analyze`.
* **Rezultate efective.**
  * **Înainte de corecție** (`3ab41dc`, Python 3.10.20): **17 eșuate, 0 trecute.**
    * Linie repetată: `9 segmente încărcate pentru 8 observații`.
    * Id cu alt interval: `1.wav folosit de 2 ori, deși declarațiile lui se contrazic`.
    * Alt nume pentru același interval și aceeași etichetă: `9 segmente pentru 8 observații`.
    * Cele două controale (intervale distincte; adnotări distincte) cad numai la atributul nou `observation_id`. Aserțiunile lor de comportament de dinainte (9 segmente păstrate, etichetele proprii) trec și pe codul vechi: comportamentul legitim era deja păstrat.
    * Gărzile API: sonda înregistrează citirea sursei în `collect_events` / `dataset_identity` (ambele variante) și în `measure_context`. `analyze` nu refuză un tabel cu rând repetat (`DID NOT RAISE`).
    * Alinierea C/D și comparatorul: `align_context_rows` și `phonolab.table_match` nu există; scripturile `docs` conțin încă `old_index`.
    * Al 17-lea test (rânduri fără interval cunoscut) verifică regresia L03 de mai jos; pe codul vechi cade doar fiindcă `check_observation_identity` nu există.
  * **După corecție:**
    * Python 3.13: **17/17 trecute**.
    * Python 3.10.20: **17/17 trecute**.
    * Observațiile care ajung efectiv în analiza D (rândurile de evenimente și ale designului, verificate în test):
      * cu linia repetată: 8 (înainte 9);
      * cu id-ul în coliziune: 7, iar `1.wav` este exclus cu `segment_id_collision`, rândurile [2, 14] și coloanele `end_sec` și `start_sec`;
      * cu alt nume pentru același interval: 8 (înainte 9);
      * control cu interval suprapus parțial: 9;
      * control cu adnotare distinctă: 9, cu 8 intervale și un grup de adnotări multiple.
  * **Testele L01 + L02 + L03:** **42/42 trecute** pe Python 3.13 (4,6 s) și **42/42** pe Python 3.10.20 (7,3 s). Cele 25 de teste L01 + L02 trec pe ambele.
  * **Regula L02 (D citește numai TRAIN):** fiecare test DSR-29 bazat pe fișiere are o partiție TEST cu WAV-uri invalide; sonda confirmă că nu a fost deschisă.
  * **Regresia:** prima rulare pe codul `d232e0b`, cu Python 3.13: 273 de teste (cele 187 din L02, `test_remediere_l02.py` și suita D), plus testul end-to-end exclus.
    * Rezultatul: cod nou **236 trecute, 37 eșuate**; bază `3ab41dc` **237 trecute, 36 eșuate**, în 1117 s și 1132 s.
    * **Diferența este o regresie introdusă de L03:** `test_stage_d.py::test_orchestrator_refuses_validation_and_test` cădea pe codul nou cu `KeyError: 'stop'`, în loc de `StageDError`. Garda nouă din `analyze` cerea `start` și `stop`, iar tabelele de evenimente construite în memorie de acest test au numai `start`.
      * Corecția (`b38bfa6`): un rând fără sursă, `start` sau `stop` nu primește un interval derivat din durată. Se verifică numai id-ul și se numără în `rows_without_interval`. Testul nou `test_rows_without_a_known_interval_are_checked_on_their_id_only` acoperă cazul.
      * Rerulare după corecție a fișierelor atinse (`test_stage_d.py`, `test_stage_d3.py`, `test_stage_d5.py`, `test_stage_c_context.py`; 94 de teste): **79 trecute, 15 eșuate, exact setul de pe `3ab41dc`** (comparat mecanic), în 167 s. Celelalte fișiere ale regresiei aveau deja același rezultat pe codul nou și pe bază.
    * **Cele 36 de eșecuri comune sunt anterioare L03.** Ele sunt cele 24 ale testelor etapei C (diagnostic deschis, mai jos) și cele 12 ale suitei D analizate după L01 (tabelul „Regresia D după L01”).
    * Testul end-to-end D a rămas exclus (oprit după peste 41 de minute la L01, cauza duratei necunoscută).
* **Consecințe de comportament (intenționate):**
  * Un corpus cu rânduri repetate identic se încarcă acum cu mai puține segmente. Unul cu declarații contradictorii pierde segmentul respectiv (exclus, cu motiv).
  * Raportul `load_context` are cheia nouă `identity`, iar `ContextCorpus` câmpul nou `duplicates`.
  * Un `ContextCorpus` sau un `EventSet` construit în memorie cu observații repetate este refuzat.
  * Un tabel C cu id-uri repetate nu se mai îmbină cu D: agregatele sunt raportate `AMBIGUOUS_SEGMENT_ID`.
* **Limite rămase:**
  * Copiile **între partiții** (un fișier TRAIN identic bit cu bit cu unul TEST) nu sunt detectate de etapa D, care nu citește TEST (L02). Verificarea rămâne la evaluarea B a aceluiași dataset. DSR-29 privește observațiile din aceeași populație.
  * Două segmente cu același conținut PCM, dar din **surse diferite** (sursa duplicată sub alt nume), sunt intervale distincte după regula de mai sus. Unirea lor pentru split este făcută de L01 (componente de identitate PCM), dar ele rămân două rânduri în analiză. Nu este tratat aici, fiindcă nu este citat de DSR-29. Nu i-am atribuit un lot; rămâne de verificat dacă este acoperit de un ID existent.
  * Populația exclusă la aliniere, inclusiv noile excluderi L03, nu intră încă în digestul și în numitorii D: este L04 (DSR-26). Rezolvat în L04 (secțiunea L04).

### Cele 24 de eșecuri ale testelor etapei C · diagnosticate (2026-12-12)

* Erau 24 de teste din `test_stage_c.py`, `test_stage_c2.py`, `test_stage_c_context.py` și `test_stage_c_fixes.py`, singurele module C rulate la L02–L05. Cu toate modulele C (inclusiv `test_stage_c3.py`, `test_stage_c5.py`, `test_stage_c5b.py`) sunt 45 de cazuri eșuate.
* Diagnosticul complet al celor 45 (bisectare pe revizii, sonde sintetice, grupuri de cauză, ID și lot) este în secțiunea „Diagnosticul eșecurilor C (45), D (13) și al celor 2 erori de colectare”, înaintea constatărilor suplimentare. Rezumat: 31 apar la PAS 1 (`91e87f2`), 14 la PAS 2 (`038fb0b`); niciunul nu vine dintr-un lot L.
* Testele nu au fost modificate, marcate `skip` sau `xfail`.

### L04 · DSR-26 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `bce33a2`. Registrul a fost actualizat în commitul următor.
* **Constatarea, reconfirmată prin rulare pe codul vechi** (`bc39ecf`, identic ca sursă cu `b38bfa6`; Python 3.10.20, `PYTHONPATH=.`; scriptul de demonstrație este temporar și necomis).
  * **Verificarea arborelui de import.** Scriptul tipărește `__file__` pentru `phonolab`, `phonolab.stage_d` și `phonolab.context`. La rularea „înainte” toate trei sunt în worktree-ul vechi, iar la rularea „după” în arborele curent.
  * **Corpusul sintetic.** 6 surse TRAIN × 6 segmente a/e/s/m, plus 10 segmente eligibile ale fonemului „o”. 9 dintre ele au un WAV care nu apare în sursa declarată, deci sunt excluse la aliniere (`not_found_in_source`); 1 este tăiat exact din sursă. Un vorbitor TEST are WAV-uri invalide.
  * **Cazul „10 eligibile, 9 excluse la aliniere, 1 măsurat”:**
    * etapa C: `corpus.excluded` = 9 × (`o`, `not_found_in_source`); 1 segment „o” măsurabil din 37;
    * etapa D: 1 rând de evenimente „o”, iar `stats` nu are nicio cheie legată de excluderi;
    * raportul D: `segments_per_label[o] = 1`. Pe familia `isolated:res16:band:band`, eticheta „o” are `n = 6`, `present = 6`, `excluded = 0`, `present_rate = 1.0`, iar pe trăsătura `isolated:res16:Lmed` `present/n = 1/1`. **Acoperirea apare 1/1**;
    * raportul exportat (toate fișierele): **0 apariții** pentru `not_found_in_source` și pentru numele segmentelor excluse.
  * **Amprentele.** Trei corpusuri au aceleași 37 de segmente măsurabile: A are 9 excluderi, B are 4 excluderi, iar C are excluderile lui A în ordine inversă.
    * Pe codul vechi `dataset_digest`, `dataset_identity`, `eventset_digest` și cheia checkpoint sunt **identice** pentru A, B și C.
    * Rapoartele `coverage` și `coverage_rates` ale lui A și B sunt identice.
    * O reluare a lui B cu checkpoint-ul lui A ar refolosi deci fazele lui A, fără să se observe schimbarea populației.
  * **Toate cele 10 excluse:** eticheta „o” **nu apare deloc** în raport, nici în `segments_per_label`, nici în `coverage_rates`.
  * **Nicio citire TEST:** sonda nu a înregistrat niciun acces la WAV-urile TEST.
  * **O capcană a demonstrației, corectată înainte de rezultatele de mai sus.** În prima variantă a generatorului, rândurile excluse erau intercalate printre cele măsurabile. Proveniența unui segment măsurabil conține numărul rândului lui în `segments_info.csv`, deci eliminarea unor rânduri excluse schimba metadatele segmentelor măsurabile. Atunci digesturile difereau din alt motiv decât lista excluderilor. Rândurile excluse stau acum după cele măsurabile, astfel încât segmentele măsurabile sunt identice bit cu bit.
* **Regula implementată.**
  * **Populația D a unei etichete sau unități** este formată din rândurile ei măsurate și din segmentele ei TRAIN excluse înainte de măsurare, la aliniere sau printr-o regulă a încărcătorului. Formula este `eligibile = măsurate + excluse`. Fiecare segment exclus este în starea EXCLUDED, cu motivul lui.
  * **Registrul populației** (`stage_d.population_registry`) este construit numai din metadatele încărcătorului C, înainte de orice citire PCM. Conține:
    * segmentele TRAIN excluse, cu id, sursă, etichetă, partiție, unitate și motiv;
    * duplicatele DSR-29 ale observațiilor acestei populații, care sunt **înregistrate, nu observații**;
    * în `outside`, cu numărare separată: excluderile din alte partiții (pe partiție și motiv), excluderile surselor neselectate de `max_sources`, duplicatele altor observații, segmentele altor partiții și rândurile pe care încărcătorul TRAIN nu le-a citit.
  * **În tabelul de evenimente:** `collect_events` scrie registrul în `stats["population"]`. Registrul intră în `dataset_digest` și deci în controlul CLI de reutilizare a tabelului `--events`. Fără partea `outside`, intră și în `eventset_digest`, deci în cheia checkpoint.
    * Intrările sunt în ordine canonică: aceeași listă în altă ordine dă aceleași amprente.
    * `outside` nu intră în cheia checkpoint, fiindcă analiza nu depinde de ea. Raportul o citește direct din tabel.
  * **Proveniența:**
    * `population` este o cheie obligatorie a tabelului de evenimente. Un tabel colectat înainte de L04 dă `MISSING_KEYS (population)` și nu este presupus complet; CLI-ul îl recolectează din cache, fără remăsurare;
    * un registru care declară exclus un rând măsurat, sau o excludere din altă partiție decât cele analizate, dă `POPULATION_INCONSISTENT`.
  * **Raportul `analyze`** are cheia nouă `report["population"]`, calculată și când nu se poate construi un design (de exemplu când toată populația este exclusă):
    * pe etichetă și pe unitate (unitatea modului curent, `stage_d.unit_of`, aceeași funcție pe care o folosește acum `design_for`): `eligible`, `measured`, `excluded`, `excluded_by_reason` și `measurement_coverage` (`k/n` și rata; rata este `None` dacă nu există nimic eligibil);
    * lista segmentelor excluse (stare EXCLUDED, motiv), duplicatele și `outside`;
    * `coverage` (`coverage.population_coverage`, fază cu checkpoint): pe familie × etichetă, familie × unitate și trăsătură eligibilă × etichetă, pe întreaga populație TRAIN:
      * înainte de aliniere: `present_rate_eligible = present / (eligibile × trăsături)`, cu fiecare intrare a unui segment exclus EXCLUDED (`excluded_alignment`);
      * după aliniere: `present_rate_measured = present / (măsurate × trăsături)`, **`None` când nicio unitate a grupului nu a fost măsurată** (nedeterminat, niciodată 0 sau 1).
    * Fără registru (tabel vechi sau construit în memorie), starea este `REGISTRY_MISSING`: numărătorii măsurați sunt raportați, iar cei eligibili sunt `None`, niciodată presupuși egali cu cei măsurați.
  * **Acoperirea după aliniere** (`coverage_rates`, pe rândurile măsurate ale unităților discovery) rămâne neschimbată și raportată distinct. Are câmpul nou `scope`, care spune ce populație descrie.
  * **Export** (`write_report`):
    * `summary.json` → `population` (starea, totalurile, `outside`);
    * `population.json` (complet);
    * `population_label.csv` și `population_unit.csv` (numărătorii pe fonem și pe unitate);
    * `population_excluded.csv` (fiecare segment exclus, cu starea EXCLUDED și motivul);
    * `population_family_label.csv`, `population_family_unit.csv` și `population_feature_label.csv`. În CSV, un câmp gol înseamnă nedeterminat.
* **Modificări (fișier: funcție):**
  * `phonolab/stage_d.py`:
    * noi: `population_registry`, `_population_identity`, `_canonical`, `unit_of`, `population_summary`, `EXCLUDED_FIELDS`, `DUPLICATE_FIELDS`, `POPULATION_RULE` și `UNIT_UNKNOWN`;
    * modificate: `_dataset_digest` (registrul în digest), `dataset_identity`, `collect_events`, `EVENT_STATS_KEYS`, `eventset_provenance`, `eventset_digest`, `design_for` (unitatea prin `unit_of`, cu același rezultat), `analyze` (populația și faza `population_coverage`), `PHASE_MODULES` și `write_report`;
    * docstring-ul modulului.
  * `phonolab/coverage.py`: `population_coverage` și `_population_rates` (noi); docstring-ul modulului.
  * `tests/test_remediere_l04.py`: 7 teste sintetice, nou. Folosesc sonda din `test_remediere_l02.py` și un generator propriu de corpus.
  * Etapa C (`context.py`) **nu a fost modificată**.
* **Cerințe.**
  * R13, R16 și R27 primesc populația completă a analizei D: numitorii conțin excluderile, iar amprenta și cheia de reluare reflectă lista lor.
  * PAS 7.9, 9.3 și 9.9: acoperirea înainte și după aliniere sunt raportate separat.
  * Nicio cerință nu devine INTEGRALĂ: R13, R16 și R27 au încă ID-uri deschise în alte loturi. Exemple din tabelul de mai jos: DSR-28 (L12), DSR-11 și DSR-16 (L37), DSR-24 (L31) și DSR-04 (L44). Etapele C și D rămân neaprobate.
* **Verificare statică.**
  * `py_compile` curat cu Python 3.13 și 3.10.20, iar `pyflakes` curat pe `stage_d.py`, `coverage.py` și pe test.
  * Scanarea AST nu găsește parametri nefolosiți în `stage_d.py` și `coverage.py`.
* **Comenzile de test** (din `phonolab-v2/`; originea modulelor este tipărită de un plugin pytest temporar):
  * `python -m pytest tests/test_remediere_l04.py -q -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.`);
  * pe codul vechi: același fișier copiat temporar într-un worktree la `bc39ecf`, cu Python 3.10.20 și `PYTHONPATH=.`;
  * L01–L04: `python -m pytest tests/test_remediere_l01.py tests/test_remediere_l02.py tests/test_remediere_l03.py tests/test_remediere_l04.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: `tests/test_stage_d.py`, `test_stage_d2.py`, `test_stage_d3.py`, `test_stage_d4.py`, `test_stage_d5.py` și `test_stage_c_context.py`, cu `--deselect tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events --continue-on-collection-errors`. Rulată pe codul nou și pe worktree-ul `bc39ecf`, cu **același interpret** (Python 3.10.20, `PYTHONPATH=.`) și originea modulelor verificată pe fiecare.
* **Rezultate efective.**
  * **Înainte de corecție** (`bc39ecf`, Python 3.10.20; toate modulele importate din worktree-ul vechi, verificat): **7 eșuate, 0 trecute.**
    * 9 din 10 excluse și 10 din 10 excluse: aserțiunile despre etapa C trec (9, respectiv 10 excluderi „o”; 1, respectiv 0 rânduri „o” măsurate; nicio citire TEST). Testele cad la exportul populației (`population_label.csv` lipsește).
    * Amprenta: **același digest cu o excludere în minus** (`1030749c…` = `1030749c…`).
    * Tabel fără registru, duplicate, alt motiv de excludere și RESUME: `KeyError: 'population'`, fiindcă nici tabelul, nici raportul nu au populația.
  * **După corecție:** **7/7 trecute** pe Python 3.13 și pe Python 3.10.20.
    * **9 din 10 excluse, în raportul exportat:**
      * `population_label.csv`, „o”: `eligible = 10`, `measured = 1`, `excluded = 9`, `measurement_coverage = 1/10`, rata 0,1, `excluded_by_reason = {"not_found_in_source": 9}`;
      * a/e/s/m: 0 excluse;
      * `population_unit.csv`: `rec0`…`rec3` au 8 eligibile, 6 măsurate și 2 excluse; `rec4` are 7 / 6 / 1; `rec5` are 7 / 7 / 0;
      * `population_excluded.csv`: `o0.wav`…`o8.wav`, toate cu `EXCLUDED`, `not_found_in_source`, eticheta `o`, partiția `train` și unitatea fiecăruia;
      * pe familie, „o” are 10 / 1 / 9 segmente, cu `excluded_alignment = 9 × trăsături`. Pe `band`: `present_rate_eligible = 0,1` (înainte de aliniere) și `present_rate_measured = 1,0` (după);
      * `coverage_rates` (după aliniere) rămâne raportat distinct, cu `segments_per_label[o] = 1`.
    * **Toate 10 excluse:**
      * „o” are 10 eligibile, 0 măsurate, 10 excluse, `measurement_coverage = 0/10` și rata 0,0;
      * pe fiecare familie și trăsătură, `present_rate_measured = None` (CSV: câmp gol) și `present_rate_eligible = 0,0`;
      * „o” lipsește corect din acoperirea după aliniere.
    * **Amprenta:**
      * altă ordine a excluderilor dă același digest;
      * o excludere în minus, alt motiv sau un duplicat înregistrat dau un digest diferit;
      * o excludere din TEST nu intră în populație (5 excluse, nu 6), dar apare în `outside.excluded_other_partitions = {"test": {"not_found_in_source": 1}}`.
    * **Tabelul fără registru:**
      * `eventset_provenance` dă `MISSING_KEYS`, cu `stats_keys_missing = ["population"]`;
      * populația are starea `REGISTRY_MISSING`, cu `eligible`, `excluded` și `measurement_coverage` egale cu `None`;
      * `eventset_digest` diferă;
      * un rând măsurat declarat și exclus dă `POPULATION_INCONSISTENT`.
    * **Duplicatele:** un rând identic repetat dă 1 duplicat în registru (`identical_row`), 37 de rânduri măsurate, 46 eligibile și `totals.duplicates = 1`. Duplicatul nu devine observație.
    * **Motivul altei reguli** (`source_missing`) este păstrat ca atare.
    * **Checkpoint / RESUME** (CLI `stage-d` real, același `--events`, `--event-cache` și `--checkpoint`, corpusul înlocuit pe aceeași cale):
      * A (9 excluderi): 9 excluse în raport.
      * Excluderile lui A în altă ordine:
        * nicio recolectare (`dataset_check = VERIFIED`, același digest);
        * aceeași cheie checkpoint, faze reluate;
        * `summary.json` și **toate** celelalte fișiere ale raportului identice cu A. Ca volatile sunt ignorate numai duratele (`phases`, `total_seconds`), calea checkpoint-ului și `dataset_check`.
      * B (aceleași segmente măsurabile, 4 excluderi):
        * mesajul „dataset differs … collected again”; tabelul se recolectează din cache, cu `computed = 0` și `reused = 37`, deci nimic remăsurat;
        * digestul și cheia checkpoint diferă de A;
        * „o”: 5 / 1 / 4;
        * toate fișierele care nu țin de populație sunt identice cu A: partea măsurată este neschimbată.
      * B a doua oară: nicio recolectare, faze reluate.
      * B de la zero (alt cache, alt tabel, alt checkpoint): nicio fază reluată. **Raportul lui B după reluare și al lui B reluat a doua oară sunt identice cu rularea de la zero** (`summary.json` stabil și toate fișierele).
    * **Regula L02:** în fiecare test cu fișiere sonda confirmă că WAV-urile TEST nu au fost deschise, inclusiv prin CLI.
  * **Testele L01 + L02 + L03 + L04:** **49/49 trecute** pe Python 3.13 (35 s) și **49/49** pe Python 3.10.20 (51 s). Cele **42** de teste L01–L03 trec pe ambele. Modulele sunt importate din arborele curent, verificat.
  * **Regresia:** cod nou (`bce33a2`) și bază (`bc39ecf`), ambele pe Python 3.10.20 cu `PYTHONPATH=.`, cu originea modulelor verificată (fiecare din propriul arbore): **79 trecute, 15 eșuate, 2 erori de colectare** pe ambele, în 911 s și 903 s. **Setul de eșecuri este identic** (comparat mecanic). Este și același cu cel de după corecția L03 (79 / 15).
    * Cele 15 eșecuri sunt anterioare L04:
      * 3 din `test_stage_c_context.py` fac parte din cele 24 ale etapei C (diagnostic deschis, mai jos);
      * 12 sunt cele ale suitei D analizate după L01 (1 în `test_stage_d.py`, 1 în `test_stage_d3.py`, 10 în `test_stage_d5.py`).
    * Cele 2 erori de colectare sunt `test_stage_d2.py` și `test_stage_d4.py` (ImportError, TS-02, L53), identice pe bază.
    * O primă rulare a regresiei a fost oprită și nu este folosită: nu excludea testul end-to-end D și a început înainte de ultima modificare a docstring-urilor din `stage_d.py`, pe care `code_fingerprint` le citește în timpul testelor de checkpoint. Rezultatul de mai sus este al rulării complete pe codul final.
    * Testul end-to-end D a rămas exclus, ca la L01–L03.
* **Consecințe de comportament (intenționate):**
  * Tabelele de evenimente colectate înainte de L04 sunt raportate `MISSING_KEYS (population)`. CLI-ul le recolectează din cache-ul de evenimente, fără remăsurare.
  * Digestul datasetului se schimbă pentru orice corpus cu excluderi sau duplicate, deci și cheile checkpoint. Fazele analizei se recalculează o dată.
  * Raportul D are cheia nouă `population` și 7 fișiere noi `population*`. `coverage_rates` are câmpul `scope`.
* **Limite rămase:**
  * Încărcătorul C nu păstrează pentru segmentele excluse `speaker_unit_kind` și `source_client_id`. În modul `confirmed_speaker`, unitatea unui segment exclus este deci `UNIT_UNKNOWN` (numărat, nu pierdut). Completarea câmpurilor ar modifica etapa C, care este neaprobată; nu a fost făcută. Nu i-am atribuit un lot.
  * Cu `max_sources`, populația este restrânsă la sursele selectate. O sursă ale cărei segmente sunt toate excluse nu este niciodată selectată, iar excluderile ei sunt numărate în `outside.excluded_unselected_sources`.
  * Acoperirea pe familie înainte de aliniere este pe întreaga populație TRAIN, descriptivă: nicio selecție nu o citește. Acoperirea după aliniere din `coverage_rates` rămâne pe unitățile discovery.
  * Datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST reale.
* **Experiment sau hardware:** NU NECESITĂ.

### L05 · DSR-32 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `807df64`. Registrul a fost actualizat în commitul următor.
* **Traseul verificat** (codul de la `4b88eb8`, identic ca sursă pentru `cancellation.py` cu L01):
  * `cancellation.search` primea `discovery` și `held_out`. Le transmitea lui `discover` (numai `discovery`, unde se ajustează `lambda` / `medians` cu `fit_coefficients` și se calculează scorurile) și lui `confirm` (numai `held_out`) **fără nicio verificare a disjuncției**. Pentru două mulțimi identice, ambele măști selectau aceleași rânduri.
  * `search(..., scored=...)` și `confirm(selected)` foloseau scoruri și coeficienți calculați anterior, fără să știe pe ce unități au fost ajustați.
  * `stage_d.cancellation` avea garda L01 (componentă fizică pe ambele părți) numai pentru un split dat din exterior. Registrul persistent de relații (`RelationLedger`) refolosea scorurile oricărei rulări anterioare cu același cod, fără legătură cu împărțirea.
  * `discover` primește o singură mulțime: nu are ce verifica la disjuncție. De la L05 atașează proveniența împărțirii fiecărui scor.
  * `stage_d._rare_path` și `contrasts.verify_cover` primesc măști, nu mulțimi. Singurul apelant, `stage_d.analyze`, le construiește dintr-un singur `split_design` (`stage_d.py:2721–2723`, `in_held = ~in_disc`), deci disjuncte prin construcție. **Constatarea nu se confirmă pentru ele pe traseul actual;** limita rămasă este notată mai jos.
* **Constatarea, reconfirmată prin rulare pe codul vechi** (worktree la `4b88eb8`, Python 3.10.20, `PYTHONPATH=.`; originea `phonolab`, `phonolab.cancellation` și `phonolab.stage_d` tipărită: worktree-ul vechi). Corpus sintetic `stage_d_audit.speaker_corpus` (45 de unități × 8 etichete × 3), cu SHA-256 PCM de sursă și de segment pe fiecare rând. Contoarele de apeluri înregistrează `fit_coefficients`, `decompose` și `paired_unit_bootstrap`.
  * **O unitate comună** (`s0` și în held-out): acceptat. 28 de unități discovery / 18 held-out, 9 ajustări de coeficienți, 58 de descompuneri și 4 bootstrapuri held-out, cu 4 relații `REDUCES_UNIT_EFFECT_HELD_OUT`.
  * **Mulțimi identice** (toate cele 45 de unități de ambele părți): acceptat, 45 / 45. Aceleași 4 relații sunt „confirmate” pe unitățile pe care au fost ajustate.
  * **Două copii redenumite ale aceleiași înregistrări** (`copie-redenumita-a` în discovery, `copie-redenumita-b` în held-out; nume, înregistrare declarată și id-uri de segment diferite; aceleași valori și aceleași SHA-256 PCM): `search` acceptă (9 ajustări, 4 bootstrapuri), iar `confirm` cu scorurile ajustate pe discovery acceptă (4 bootstrapuri).
  * **Scoruri ale altei împărțiri:** a doua împărțire validă (regula L01, alt salt) mută în held-out 9 unități care au contribuit la scorurile primei (`s0`, `s19`, `s24`, `s26`, `s31`, `s35`, `s38`, `s39`, `s6`).
    * `confirm` cu scorurile primei împărțiri pe held-out-ul celei de-a doua: acceptat (14 unități held-out, 4 bootstrapuri).
    * `search(scored=...)`: acceptat, cu `lambda` identice cu cele ale primei împărțiri.
    * `stage_d.cancellation` cu registrul primei rulări: `resumed_from_ledger = 9` din 9, adică toate scorurile primei împărțiri au fost refolosite pe a doua.
  * **Scoruri vechi, de origine necunoscută:** acceptate de `confirm`.
  * **Control (split disjunct):** acceptat, 28 / 17, 4 relații `REDUCES_UNIT_EFFECT_HELD_OUT`. Este **identic** pe codul vechi și pe cel nou (aceleași numere de unități, de apeluri și de stări).
* **Regula implementată** (`phonolab/cancellation.py`).
  * **Garda de disjuncție** `check_disjoint(design, discovery, held_out, where=...)` (`DISJOINT_RULE`). Este o verificare pură de mulțimi și identități, rulată **înaintea oricărei ajustări sau estimări**. Refuză cu `SplitIdentityError`:
    * orice nume de unitate prezent în ambele mulțimi: o unitate comună (`1 unit(s) in both sets`) sau mulțimi identice (`identical unit sets`). Se aplică și unităților fără rânduri în design;
    * orice componentă de identitate fizică L01 (aceeași înregistrare-sursă, același SHA-256 PCM de sursă sau de segment) cu unități de ambele părți, prin `check_split`.
    * Raportează unitățile fiecărei părți prezente în design, numărul de componente și identitățile disponibile (`identities_checked`).
  * **Proveniența împărțirii** `split_provenance(design, discovery)`: regula `discovery-units-sha256/v1`, SHA-256 al unităților discovery prezente în design (orice unitate ale cărei rânduri pot intra în ajustare sau în scoruri) și numărul lor. `discover` o atașează fiecărui scor (`split_provenance`).
  * **Ce are nevoie de proveniență** (`score_needs_provenance`): orice element care poartă o valoare calculată pe rândurile discovery (`SCORE_DATA_KEYS`: coeficienți și SE, scoruri, numărători, stabilitate, amprentă). O definiție de relație fără nimic ajustat (`name`, `op`, `inputs`, `family`, un `path` declarat) nu are nevoie.
  * **`provenance_problem`** clasifică un element: `UNKNOWN_ORIGIN` (fără proveniență), `SPLIT_NOT_GIVEN` (fără mulțimea discovery cu care să fie comparat) sau `OTHER_SPLIT` (altă mulțime discovery).
  * **`search`**:
    * aplică garda (`where="search"`) înainte de `discover`;
    * un `scored` dat este refolosit numai pentru elementele cu proveniența acestei mulțimi discovery. Celelalte (origine necunoscută, altă împărțire, definiții fără scor) sunt **recalculate** pe mulțimea discovery curentă, din definiția lor (`relation_definition`), niciodată confirmate așa cum erau;
    * raportul are `split_guard` și `score_provenance` (`reused`, `recomputed`, `recomputed_by_reason`);
    * transmite `discovery` lui `confirm`.
  * **`confirm`** are parametrul nou `discovery`. Înainte de orice evaluare:
    * cu `discovery`, aplică garda;
    * **refuză** (`ScoreProvenanceError`) orice relație selectată cu scoruri sau coeficienți fără proveniență, ajustați pe altă împărțire sau fără `discovery` dat;
    * acceptă definițiile fără nimic ajustat, ca înainte (`test_stage_d3`).
  * **`stage_d.cancellation`**:
    * garda se aplică oricărui split, intern sau dat din exterior, peste garda L01;
    * elementele registrului persistent cu altă proveniență sau de origine necunoscută **nu mai sunt considerate evaluate**: nu sunt refolosite și nu ghidează frontiera lanțurilor. Cerute din nou, sunt recalculate pe mulțimea discovery curentă și rescrise în registru;
    * `summary.split_guard` și `summary.score_provenance` (`ledger_recomputed` pe motiv, `ledger_stale_not_reached`);
    * `confirm` primește `discovery`.
* **Modificări (fișier: funcție):**
  * `phonolab/cancellation.py`:
    * noi: `check_disjoint`, `split_provenance`, `score_needs_provenance`, `provenance_problem`, `relation_definition`, `ScoreProvenanceError`, `DISJOINT_RULE`, `SCORE_PROVENANCE_RULE`, `SCORE_DATA_KEYS`, `SCORE_KEYS`;
    * modificate: `discover` (proveniența fiecărui scor), `search`, `confirm` (parametrul `discovery`, garda și proveniența înaintea calculului; `summary.split_provenance`, `split_guard`);
    * docstring-urile modulului și ale `check_split`; `__all__`.
  * `phonolab/stage_d.py`: `cancellation` (garda pe orice split, registrul filtrat după proveniență, `confirm(discovery=)`, două câmpuri noi în `summary`) și importurile.
  * `tests/test_remediere_l05.py`: 10 teste sintetice, nou.
  * Neschimbate: `stage_d_audit.py` (apelează `search`, care verifică singur), `contrasts.py`, `_rare_path`, etapa C.
* **Cerințe.** R15, R21, R24 și R31: confirmarea held-out folosește numai unități și scoruri trasabile la o împărțire disjunctă. Nicio cerință nu devine INTEGRALĂ: R15 și R31 au încă DSR-25, ST-16, ST-17 și ST-20 deschise, iar R21 și R24 au alte ID-uri D deschise (de exemplu DSR-25 și ST-23). Etapele C și D rămân neaprobate.
* **Verificare statică.**
  * `py_compile` curat cu Python 3.13 și 3.10.20, iar `pyflakes` curat pe `cancellation.py`, `stage_d.py` și pe test.
  * Scanarea AST nu găsește parametri nefolosiți în funcțiile noi sau modificate.
  * Apelanții lui `search`, `discover` și `confirm` au fost căutați în `phonolab/`, `tests/` și `docs/`: `stage_d.py`, `stage_d_audit.py`, `tests/test_stage_d.py`, `test_stage_d2.py`, `test_stage_d3.py` și `docs/rezultate-2.1/etapa-D3/d1_compare.py`.
* **Comenzile de test** (din `phonolab-v2/`; originea modulelor este tipărită de un plugin pytest temporar, care include acum `phonolab.cancellation`):
  * `python -m pytest tests/test_remediere_l05.py -q -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.`);
  * pe codul vechi: același fișier copiat temporar într-un worktree la `4b88eb8`, cu Python 3.10.20 și `PYTHONPATH=.`;
  * L01–L05: `python -m pytest tests/test_remediere_l01.py … tests/test_remediere_l05.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: aceleași suite și opțiuni ca la L04, pe codul nou și pe worktree-ul `4b88eb8`, cu **același interpret** (Python 3.10.20, `PYTHONPATH=.`).
* **Rezultate efective.**
  * **Înainte de corecție** (`4b88eb8`, Python 3.10.20; modulele importate din worktree-ul vechi, verificat): **9 eșuate, 1 trecut.**
    * Trece numai controlul disjunct, cum trebuie: numitorii sunt corecți și pe codul vechi.
    * O unitate comună, mulțimi identice, copii redenumite: sonda oprește calculul la `discover`, adică ajustarea a început.
    * `stage_d.cancellation`: unitatea comună și mulțimile identice erau deja refuzate de garda L01. Cazul fără rânduri (o unitate comună absentă din design) **nu** este refuzat: apelul trece de gardă și ajunge la fazele de efecte și de descoperire, înlocuite în test de sonde. Testul cade cu `KeyError` la `stage_d.py:1951`, după ce sonda de descoperire a fost apelată.
    * Celelalte 5 cad pe absența API-ului nou (`split_guard`, `score_provenance`, `ScoreProvenanceError`, `split_provenance`). Comportamentul vechi pentru aceste cazuri este cel din demonstrația de mai sus.
  * **După corecție:** **10/10 trecute** pe Python 3.13 și pe Python 3.10.20.
    * **Refuz înainte de calcul.** Sonda înlocuiește `fit_coefficients`, `discover`, `evaluate`, `evaluate_fitted`, `decompose` și `paired_unit_bootstrap`. Cu ea:
      * o unitate comună, mulțimile identice și copiile redenumite în părți opuse sunt refuzate de `search` și de `confirm(discovery=)` cu **zero apeluri** de ajustare sau estimare;
      * scorurile corecte ale copiilor, date lui `confirm` fără `discovery`, sunt refuzate (`SPLIT_NOT_GIVEN`), tot fără niciun apel;
      * `stage_d.cancellation` refuză toate cele trei cazuri (inclusiv unitatea comună fără rânduri) înaintea fazelor de efecte și de descoperire.
    * **Controlul.** Splitul disjunct continuă: 28 de unități discovery și 17 held-out în rezumat. Fiecare scor are `units = 28`, fiecare relație confirmată are 17 unități în bootstrapul pereche, iar `log(f2/f1)` rămâne `REDUCES_UNIT_EFFECT_HELD_OUT`. Cu copiile pe aceeași parte, garda raportează 45 de componente pentru 46 de nume de unitate și cele trei identități verificate.
    * **Refolosirea pe aceeași împărțire:** `search(scored=...)` refolosește toate scorurile (`reused` = toate, `recomputed = 0`), **fără niciun apel** al lui `discover`. Stările și efectele held-out (`delta`) sunt **identice** cu ale unei căutări de la zero. `confirm(discovery=)` acceptă aceleași scoruri.
    * **A doua împărțire, care mută unități contributoare în held-out:**
      * `confirm` refuză (`OTHER_SPLIT` cu `discovery`, `SPLIT_NOT_GIVEN` fără);
      * `search(scored=...)` recalculează toate scorurile (`recomputed_by_reason = {OTHER_SPLIT: toate}`). Proveniența, stările și `lambda` sunt identice cu un `discover` de la zero pe a doua împărțire și diferite de cele ale primei;
      * `stage_d.cancellation` cu registrul primei împărțiri: aceeași împărțire refolosește tot registrul, iar a doua dă `resumed_from_ledger = 0` și `ledger_recomputed = {OTHER_SPLIT: 9}`. Scorurile și verdictele held-out sunt identice cu o rulare fără registru.
    * **Scoruri vechi, de origine necunoscută** (fără `split_provenance`, inclusiv o relație care poartă numai `lambda`): `confirm` le refuză (`UNKNOWN_ORIGIN`) chiar cu `discovery` corect. `search` le recalculează pe toate și obține exact scorurile originale. O definiție fără nimic ajustat (cazul din `test_stage_d3`) rămâne acceptată.
  * **Demonstrația pe codul nou** (același script, Python 3.10.20, modulele din arborele curent): cele 8 cazuri defecte sunt refuzate sau recalculate, cu zero apeluri înaintea refuzului. Controlul este identic cu codul vechi.
  * **Testele L01 + L02 + L03 + L04 + L05:** **59/59 trecute** pe Python 3.13 (110 s) și **59/59** pe Python 3.10.20 (212 s). Cele **49** de teste L01–L04 trec pe ambele. Modulele sunt importate din arborele curent, verificat. Duratele sunt măsurate în timp ce regresia rula în paralel.
  * **Regresia:** cod nou și bază (`4b88eb8`), ambele pe Python 3.10.20 cu `PYTHONPATH=.`, cu originea modulelor verificată (fiecare din propriul arbore, inclusiv `phonolab.cancellation`): **79 trecute, 15 eșuate, 2 erori de colectare** pe ambele, în 1072 s și 1063 s. **Setul de eșecuri este identic** (comparat mecanic), iar **mesajele de eroare sunt identice** (diferă numai calea arborelui). Este același set ca la L04.
    * Cele 15 eșecuri sunt anterioare L05: 3 din `test_stage_c_context.py` (din cele 24 ale etapei C, diagnostic deschis) și cele 12 ale suitei D analizate după L01. Printre ele, `test_stage_d_audit_command_passes`, care trece prin `cancellation.search`, cade pe ambele la același `KeyError` din `stage_d_audit.py:284` (N-3, L54), înainte de partea de anulare.
    * Cele 2 erori de colectare sunt `test_stage_d2.py` și `test_stage_d4.py` (ImportError, TS-02, L53), identice pe bază.
    * Testul end-to-end D a rămas exclus, ca la L01–L04. Niciun fișier `phonolab/*.py` nu a fost modificat în timpul rulării.
* **Consecințe de comportament (intenționate):**
  * `confirm` cu relații ajustate cere acum `discovery` și proveniența lui. Un apel direct cu scoruri fără proveniență este refuzat cu `ScoreProvenanceError`.
  * `docs/rezultate-2.1/etapa-D3/d1_compare.py` (script istoric al etapei D3, necomis în rulări noi) trimite lui `confirm` coeficienții și scorurile D1, fără proveniență. Rulat pe codul L05, ar fi refuzat (`UNKNOWN_ORIGIN`). Scriptul **nu** a fost modificat, fiindcă documentează cum au fost produse rezultatele D3 arhivate. Acele rezultate nu sunt revalidate în L05: scorurile D1 au fost calculate cu regula veche (`split_units`, după nume), deci proveniența lor nu poate fi verificată.
  * Registrele de relații existente: elementele fără proveniență sunt recalculate. În practică, amprenta de cod a fazei `cancellation` include `cancellation.py`, deci un registru dinainte de L05 are alt cod și nu este citit deloc.
  * Raportul D are câmpurile noi `split_guard` și `score_provenance` în `cancellation.summary`, iar `confirm` are `split_guard` și `summary.split_provenance`.
* **Limite rămase:**
  * Proveniența este la nivelul mulțimii discovery, nu al fiecărei relații. O a doua împărțire care schimbă numai unități fără rânduri pentru o anumită relație invalidează și scorul acelei relații: refuz sau recalculare conservatoare, niciodată refolosire greșită.
  * Proveniența nu include datele (coloanele) pe care au fost calculate scorurile, numai împărțirea. Identitatea datelor este asigurată în D de cheia checkpoint și de amprenta de cod (L04), nu de DSR-32.
  * Registrul căii rare (`_rare_path`, ledger `rare`) nu are proveniență pe element. Consistența lui se sprijină pe cheia checkpoint: datele, modul de unitate și parametrii determină împărțirea. `_rare_path` și `verify_cover` nu verifică ele însele disjuncția măștilor primite. Pe traseul actual sunt disjuncte prin construcție (`in_held = ~in_disc`). Un apel direct cu măști suprapuse nu ar fi refuzat. Nu este citat de DSR-32 și nu i-am atribuit un lot.
  * Testele de registru din `test_stage_d4.py` nu pot fi colectate (TS-02, L53), deci nu au rulat. Comportamentul registrului este acoperit de testul L05 și de `test_stage_d3.py`.
  * Datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST reale.
* **Experiment sau hardware:** NU NECESITĂ.

### L06 · ST-20 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `6741983`. Registrul a fost actualizat în commitul următor.
* **Constatarea, reconfirmată prin rulare pe codul vechi.**
  * Rularea s-a făcut pe un worktree la `be32b12`, cu Python 3.10.20 și `PYTHONPATH=<arbore>:<arbore>/tests`. Originea `phonolab.dataset` și `phonolab.speakers` a fost tipărită: worktree-ul vechi.
  * Corpusul este sintetic: trei clipuri Common Voice (`client_a` cu două clipuri, `client_b` cu unul), legate textual prin coloana `speaker`, și trei WAV-uri de zgomot.
  * Pentru fiecare caz se compară partiția dată de încărcător (`load_dataset`) cu raportul exportat (`speakers-report.json` și `.md`):

| Caz | TXT / CSV | Încărcătorul | Raportul vechi | Raportul nou |
|---|---|---|---|---|
| numai CSV | — / `train`, `test`, `train` | `a1` train, `a2` test, `b1` train | **scurgere 0**: partiția din CSV este ignorată | scurgere 1 (`client_a`: `test`, `train`); partiții train 2 / val 0 / test 1, sursă `csv` 3 |
| numai TXT | `train`, `test`, `train` / — | identic cu cazul de mai sus | scurgere 1 (`client_a`: `test`, `train`) | **identic** cu raportul vechi: scurgere 1, aceleași exemple, în aceeași ordine |
| forme echivalente | `a1` `Validation` / `val`; `a2` `val` / —; `b1` — / `TRAIN` | `a1` val, `a2` val, `b1` train | **scurgere 1 falsă**: `client_a` în `val` și `validation` | scurgere 0; val 2, train 1; surse `txt` 1, `csv` 1, `txt+csv` 1; nicio problemă |
| conflict | `a1` `train` / `test`; `a2` `train` / —; `b1` — / `train` | **refuză** datasetul: `Conflicting split in TXT and CSV for 0/a1.wav` | scurgere 0, **niciun semnal**: conflictul nu apare în raport | starea `CONFLICT` pentru `a1.wav` (TXT `train`, CSV `test`), `loader_refuses = true`, 1 persoană cu partiție nedeterminată (`client_a`), linia „Încărcătorul refuză acest dataset” în `.md` |

  * Codul vechi nu exportă totaluri pe persoană și partiție. `speakers-persons.csv` nu exista.
  * Pe codul nou, totalurile exportate sunt:
    * numai CSV și numai TXT: `client_a` 2 segmente (train 1, test 1), `client_b` 1 (train 1);
    * forme echivalente: `client_a` val 2, `client_b` train 1;
    * conflict: `client_a` 2 segmente, train 1 și conflict 1, iar `a1.wav` nu este numărat în nicio partiție.
* **Regula implementată** (o singură implementare, în `phonolab/dataset.py`; `SPLIT_DECLARATION_RULE`):
  * valorile TXT și CSV ale unei înregistrări sunt normalizate separat prin `normalize_split`: `train` / `val` / `test`, `validation` și `valid` devin `val`, iar majusculele și forma Unicode sunt ignorate;
  * o singură valoare dată: aceea;
  * ambele date și egale după normalizare: aceea;
  * ambele date și diferite: **`CONFLICT`**, iar încărcătorul refuză datasetul;
  * o valoare necunoscută: **`INVALID`**, iar încărcătorul refuză datasetul;
  * nicio valoare: `UNDECLARED`.
  * `resolve_split(txt, csv)` aplică regula pe o înregistrare. `split_declarations(root)` o aplică tuturor înregistrărilor, cu citirea încărcătorului: `_read_table`, valori NFC, antete fără majuscule, chei `_file_name` și CSV unit pe numele fișierului.
  * **Încărcătorul** (`_read_manifest`) folosește `resolve_split` în locul comparației proprii de până acum.
  * **Raportul de vorbitori** (`speakers.link_speakers` / `_report`) citește partițiile numai prin `split_declarations`, deci prin aceeași funcție. Nu mai indexează coloana brută `split` din TXT și nu mai compară după `casefold`.
  * O înregistrare pe care încărcătorul ar refuza-o (conflict, valoare invalidă, tabele de nerecitit) nu primește nicio partiție în raport. Este listată în `split_declarations.problems`, cu valorile TXT și CSV și mesajul încărcătorului, și numărată la persoanele cu partiție nedeterminată.
* **Ce s-a verificat din „De verificat la începutul lotului”.**
  * Căutarea partiției în raport folosește acum cheia încărcătorului (`_file_name` pe NFC), nu numele brut.
  * Proba cu nume CSV de forma `wav/a1.wav`, față de `a1.wav` în TXT: încărcătorul nu le asociază, fiindcă numele sunt relative la `wav/`. Nici raportul nu le asociază: trei înregistrări `UNDECLARED` în ambele trasee, fără scurgere falsă. Încărcătorul atribuie apoi partiția automat, ca înainte.
  * Indexul `details` după numele CSV brut (`speakers.py:336`), folosit numai pentru metadatele de potrivire a clipurilor, și cel de la `speakers.py:551`, folosit pentru etichete, **nu** țin de partiție. Rămân în afara ST-20, ca la L03.
* **Modificări (fișier: funcție):**
  * `phonolab/dataset.py`:
    * noi: `resolve_split`, `split_declarations`, `SPLIT_DECLARATION_RULE`, `SPLIT_STATES` (`dataset.py:333–386`);
    * modificată: `_read_manifest`, cu regula comună (`dataset.py:693–705`). `metadata["split"]` rămâne valoarea TXT, altfel cea din CSV, deci digestul datasetului nu se schimbă.
  * `phonolab/speakers.py`:
    * noi: `_declared`, `_split_report`, `PERSON_SPLIT_COLUMNS`, `PERSON_FIELDS`;
    * modificate: `link_speakers` (citirea declarațiilor, exportul `speakers-persons.csv`), `_report` (partițiile canonice, `by_split` pe persoană, `persons_detail`, `split_declarations`, `persons_with_undetermined_split`), `_markdown` (două linii noi), docstring-ul modulului și importurile.
  * `tests/test_remediere_l06.py`: 8 teste sintetice, nou.
* **Consecințe de comportament (intenționate):**
  * O valoare `split` necunoscută este refuzată acum la citirea manifestului, **înaintea oricărei citiri audio**, cu același mesaj ca înainte (`Unknown split 'x'. Expected train, val or test.`). Înainte, eroarea apărea mai târziu, la citirea rândurilor audio.
  * Raportul de vorbitori are cheile noi `split_declarations` și `persons_detail`, plus câmpurile `persons_with_undetermined_split`, `undetermined_examples` și `rule` în `declared_split_leakage`. Fișierul nou `speakers-persons.csv` are, pe client, segmentele, clipurile, aliasurile din coloana `speaker`, segmentele pe `train` / `val` / `test` / nedeclarat / conflict / invalid / ilizibil, partițiile și indicatorul `several_splits`.
  * Exemplele de scurgere păstrează ordinea alfabetică a ieșirii vechi (`["test", "train"]`). `persons_detail.splits` folosește ordinea `train`, `val`, `test`.
  * `persons_in_several_splits` se poate schimba pe corpusurile care declară partiția numai în CSV (crește) sau care folosesc forme echivalente (scade). Etapa B nu a fost rerulată pe date reale.
  * Codul CLI nu este modificat. Rezumatul tipărit de `phonolab speakers` include `declared_split_leakage`, deci și câmpurile noi de mai sus. `split_declarations` și totalurile pe persoană apar numai în raportul exportat.
* **Cerințe.** R31: raportul de vorbitori folosește partiția canonică a încărcătorului și semnalează explicit conflictele. Nicio cerință nu devine INTEGRALĂ: R31 are încă ST-16, ST-17 și DSR-25 deschise. Etapele C și D rămân neaprobate.
* **Verificare statică.**
  * `py_compile` curat cu Python 3.13 și 3.10.20, iar `pyflakes` curat pe `dataset.py`, `speakers.py` și pe test.
  * Scanarea AST nu găsește parametri nefolosiți în funcțiile noi sau modificate.
  * Apelanții lui `normalize_split` și ai regulii de conflict au fost căutați în `phonolab/` și `tests/`. Regula există acum într-un singur loc (`resolve_split`), iar `speakers.py` nu mai are o comparație proprie.
* **Comenzile de test** (din `phonolab-v2/`; originea modulelor este tipărită de un plugin pytest temporar):
  * `python -m pytest tests/test_remediere_l06.py -q -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.:tests`);
  * pe codul vechi: același fișier copiat temporar într-un worktree la `be32b12`, cu Python 3.10.20;
  * L01–L06: `python -m pytest tests/test_remediere_l01.py … tests/test_remediere_l06.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: `tests/test_dataset.py`, `test_integrity.py`, `test_pipeline.py`, `test_stage_b.py`, `test_stage_b_fixes.py`, `test_stage_c.py`, `test_stage_c2.py`, `test_stage_c_context.py` și `test_stage_c_fixes.py` (toate suitele care importă `dataset` sau `speakers`). Rularea s-a făcut cu `--continue-on-collection-errors`, pe codul nou și pe worktree-ul `be32b12`, cu **același interpret** (Python 3.10.20, `PYTHONPATH=.`).
* **Rezultate efective.**
  * **Înainte de corecție** (`be32b12`, Python 3.10.20; modulele importate din worktree-ul vechi, verificat): **7 eșuate, 1 trecut.**
    * Trece testul „numai TXT”, cum trebuie: comportamentul valid existent.
    * „Numai CSV” cade pe scurgerea 0 în loc de 1.
    * „Forme echivalente” cade pe scurgerea falsă (1 în loc de 0).
    * „Conflict” cade pe lipsa oricărui semnal (`KeyError: 'split_declarations'`; scurgere 0, nimic despre conflict).
    * Cele 3 teste de totaluri cad pe lipsa `speakers-persons.csv`.
    * Testul regulii comune cade pe lipsa `resolve_split`.
  * **După corecție:** **8/8 trecute** pe Python 3.13.18 și pe Python 3.10.20. Testele verifică:
    * partiția fiecărui fișier în raport, egală cu cea a încărcătorului;
    * scurgerea, partițiile și sursele pe fiecare caz;
    * conflictul: refuzul încărcătorului cu mesajul lui, starea `CONFLICT` cu valorile TXT și CSV, persoana nedeterminată și linia din `.md`;
    * totalurile pe vorbitor exportate (`speakers-persons.csv` și `persons_detail`), egale cu numărătorile încărcătorului pe client și partiție, cu suma egală cu numărul de segmente legate (cazurile numai CSV, numai TXT și forme echivalente);
    * regula comună: `resolve_split` pe toate combinațiile; `split_declarations` identic cu încărcătorul; o valoare necunoscută (`dev`) refuzată de încărcător și raportată `INVALID`.
  * **Demonstrația** (tabelul de mai sus) a fost rulată cu același script pe ambii arbori, cu Python 3.10.20 și originea modulelor tipărită.
  * **Testele L01–L06:** **67/67 trecute** pe Python 3.13.18 (86 s) și **67/67** pe Python 3.10.20 (96 s). Cele **59** de teste L01–L05 trec pe ambele, iar modulele sunt importate din arborele curent (verificat). Cele două rulări s-au făcut în paralel.
  * **Regresia:** cod nou și bază (`be32b12`), ambele pe Python 3.10.20 cu `PYTHONPATH=.`, fiecare din propriul arbore: **154 trecute, 25 eșuate, 0 erori de colectare** pe ambele, în 463 s și 460 s. **Setul de eșecuri este identic** (comparat mecanic), iar **mesajele de eroare sunt identice** (diferă numai calea arborelui și directorul temporar). Niciun fișier `phonolab/*.py` nu a fost modificat în timpul rulării.
    * 24 de eșecuri sunt cele ale etapei C (`test_stage_c.py` 12, `test_stage_c2.py` 6, `test_stage_c_context.py` 3, `test_stage_c_fixes.py` 3), anterioare L06. Diagnosticul lor rămâne deschis.
    * Al 25-lea, `test_pipeline.py::test_joint_research_fits_formulas_of_one_terminal_set_together`, ține de mediu, nu de cod: venv-ul Python 3.10.20 nu are dependența opțională PyTorch (`joint spectral training requires the optional PyTorch dependency`). Pe Python 3.13 (PyTorch 2.15.0+cpu) testul trece, atât pe codul nou cât și pe `be32b12`, cu originea modulelor verificată. La L02, `test_pipeline` trecea integral. Registrul L02 nu consemnează interpretorul regresiei, iar cauza diferenței nu este atribuită altfel decât prin această verificare: fără PyTorch cade pe ambii arbori, cu PyTorch trece pe ambii.
    * `test_dataset`, `test_integrity`, `test_stage_b` și `test_stage_b_fixes` trec integral, la fel și restul din `test_pipeline`.
* **Limite rămase:**
  * Raportul descrie partițiile **declarate**. Partiția atribuită automat de încărcător înregistrărilor nedeclarate (`_assign_splits`) nu apare în raportul de vorbitori. Acele înregistrări sunt numărate `UNDECLARED`.
  * Dacă tabelele nu pot fi citite de încărcător (de exemplu un `file` repetat), raportul marchează toate înregistrările `UNREADABLE`, cu mesajul încărcătorului, și nu numără nicio partiție.
  * Identitatea persoanei în raport rămâne `client_id` din tabelele Common Voice. Uniunea aliasurilor din încărcător ține de ST-16 și DSR-30 (L07).
  * Datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST reale.
* **Experiment sau hardware:** NU NECESITĂ.

### L07 · ST-16 (HIGH), DSR-30 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `ef7a039`. Registrul a fost actualizat în commitul următor.
* **Traseul identității, urmărit în cod** (la `39bf88e`):
  * **Manifestul:**
    * `_read_manifest` citește aliasul local (`speaker`, din TXT) și contul (`source_client_id` sau `client_id`, din CSV);
    * `_read_audio_rows` construiește `Record` cu `raw_speaker`, `source_client_id` și `speaker_unit`: `client_id` dacă rândul are cont, altfel declarația corpusului.
  * **Încărcătorul:** `_assign_splits` unește aliasurile și conturile într-o componentă.
    * Componenta servește la împărțire, în `groups` și în `record.group`.
    * Tot ea scria peste fiecare rând `speaker = clients[0]` și `speaker_unit = client_id`. Aceasta este sursa ambelor defecte.
  * **`record.speaker`** este folosit ca grup de vorbitor (nu ca persoană dovedită) de:
    * protecția împotriva scurgerilor: `research.py:1141`, `protocol.py`, `experiments.py` și verificarea partițiilor din context;
    * amprenta datasetului (`dataset.py`, lista `manifest` din `load_dataset`).
  * **Auditul datasetului:** `_person` întorcea `record.speaker` pentru unitățile `client_id` / `declared_person`. Rezultatul intra în numărul de persoane, în persoanele exportate în `dataset-fingerprints.json`, în scurgerile între partiții și în comparația cu corpusurile folosite anterior.
  * **Contextul:**
    * segmentul primea `unit = record.speaker`, `speaker_unit_kind = record.speaker_unit` și `source_client_id`;
    * segmentele excluse la aliniere păstrau numai `speaker_unit`.
  * **Etapa D:**
    * metadatele segmentelor devin `eventset.meta`, apoi trec prin `design_for` → `unit_of`;
    * în modul `confirmed_speaker`, unitatea era `source_client_id` sau, dacă tipul era în `CONFIRMED_KINDS` (`confirmed`, `person`, `contributor`, `client`), `speaker_unit`;
    * `client_id` și `declared_person` nu sunt în `CONFIRMED_KINDS`;
    * un rând fără unitate ieșea din design (`keep = unit != ""`) și era numărat `UNIT_UNKNOWN` în populație (L04), fără motiv.
* **Constatarea, reconfirmată prin rulare pe codul vechi.**
  * Mediul: worktree la `39bf88e`, Python 3.10.20, `PYTHONPATH=<arbore>:<arbore>/tests`. Originea `phonolab.dataset`, `dataset_audit`, `context` și `stage_d` a fost tipărită: worktree-ul vechi.
  * Corpusul este sintetic:
    * înregistrări-sursă cu câte 4 segmente (`a`, `e`, `s`, `m`) tăiate exact din ele;
    * fiecare segment este un rând TXT cu aliasul sursei și un rând CSV cu contul ei, gol pentru rândurile care au numai aliasul;
    * patru surse de umplutură au conturile `acct-C` … `acct-F`.
  * Rezultatele, pe cod vechi și pe cod nou:

| Caz | Cod vechi | Cod nou |
|---|---|---|
| **Alias ambiguu** (`spk` cu `acct-A` și `acct-B`; X numai cu `spk`) | Încărcătorul: `speaker = acct-A` pentru A, B și X, toate `client_id`. Auditul: **5 persoane**; B și X exportate ca `acct-A`. D: B rămâne `acct-B` (contul propriu din `unit_of`); X exclus, fără motiv. | A `ACCOUNT acct-A`, B `ACCOUNT acct-B`; X `AMBIGUOUS_ALIAS`, fără identitate, `speaker_unit = unverified`, cu conturile aliasului în legătură. Auditul: 6 persoane = 6 conturi, X fără persoană, aliasul ambiguu listat. D: A și B pe conturile lor; X exclus cu `ambiguous_alias` (4), aliasul ambiguu raportat. Problema nouă `ambiguous_alias_without_account` în încărcător. |
| **Alias univoc** (`spk` numai cu `acct-A`; X numai cu `spk`) | Auditul: X = `acct-A`. D: **X exclus** (tipul `client_id` lipsește din `CONFIRMED_KINDS`): 20 de rânduri cu identitate, A cu o singură înregistrare (`SPEAKER_SINGLE_RECORDING`); `analyze`: `UNIT_UNKNOWN` 4, `acct-A` 4. | X `ACCOUNT_BY_ALIAS acct-A`, cu `linking_records` = cele 4 rânduri A și baza legăturii. D: 24 de rânduri; X sub unitatea `acct-A`; A are două înregistrări (`SPEAKER_ACROSS_RECORDINGS`, `{1: 4, 2: 1}`). `analyze`: `acct-A` 8 (a, e, s, m câte 2), fără `UNIT_UNKNOWN`; `evidence.alias_links` păstrează originea legăturii. |
| **Identitate necunoscută** (U, alias `anon`, fără cont) | Auditul: U fără persoană. D: U exclus, numărat `UNIT_UNKNOWN` 4, **fără motiv**. | U `UNKNOWN`, cu legătura `no_account_no_link` și unitatea declarată. Auditul: 24 de fișiere, 4 fără identitate. D: U exclus cu `no_account_no_link` (4); `rows_with_identity` 20 + `excluded_rows` 4 = 24; populația: `UNIT_UNKNOWN` 4. |
| **Reordonare** (toate tabelele în ordine inversă, toate cele trei cazuri) | Identic (amprentă, grupuri, audit, unități D) | Identic, inclusiv identitățile, legăturile, auditul și dovezile D |

  * **Controlul grupării pentru împărțire:** amprenta datasetului și dimensiunile grupurilor de împărțire sunt **identice** pe codul vechi și pe cel nou în toate cele trei cazuri (`0cf29686…`, `f7d0b334…`, `58ef15fb…`).
* **Regula implementată** (`phonolab/dataset.py`, `SPEAKER_IDENTITY_RULE`). Identitatea se stabilește pe fiecare înregistrare, din propriile ei declarații comparate cu toate înregistrările încărcate:
  * cont propriu → `ACCOUNT`, acel cont. Dacă aliasul este folosit și cu alte conturi, ele apar în `alias_also_used_by_accounts`;
  * numai aliasul, declarat în tabele cu un singur cont (pe rânduri care declară ambele, sau aliasul este chiar id-ul contului) → `ACCOUNT_BY_ALIAS`, acel cont. Legătura păstrează aliasul, contul, baza și înregistrările care o documentează;
  * numai aliasul, declarat cu mai multe conturi → `AMBIGUOUS_ALIAS`, nicio identitate;
  * aliasul nu este declarat cu niciun cont → `DECLARED_PERSON` (aliasul, dacă toate înregistrările lui declară `speaker_unit = person`) sau `UNKNOWN`, nicio identitate.
  * Un cont identifică un cont de contribuitor, **nu o persoană verificată**. O persoană declarată este o declarație a corpusului, neverificată pe audio.
  * **Gruparea conservatoare** (`Record.speaker`, uniunea aliasurilor și conturilor, și `Record.group`) rămâne neschimbată și servește numai împărțirii și protecției împotriva scurgerilor. Nu este niciodată folosită ca identitate.
  * `speaker_unit` urmează identitatea rândului: `client_id` pentru un cont, `unverified` pentru un alias ambiguu, altfel declarația cea mai slabă a aliasului, ca înainte.
* **Unde se folosește identitatea pe rând:**
  * `dataset_audit`:
    * `_person` (persoane, persoanele exportate, scurgeri, comparația cu corpusurile anterioare);
    * `_identity` adaugă, pe partiție, conturi / persoane declarate / înregistrări fără identitate / grupuri de legături, plus stările, aliasurile ambigue, legăturile univoce cu originea lor și nota despre ce identifică dovada;
    * `_leakage` adaugă `speaker_link_groups_in_several_splits`;
    * raportul `.md` are liniile corespunzătoare.
  * `context`:
    * segmentul poartă `speaker_identity`, `speaker_identity_state` și `speaker_identity_link` (în `METADATA_FIELDS`, deci și în digestul D);
    * segmentele excluse poartă identitatea și tipul;
    * `identity_confidence` numește aliasul univoc și pe cel ambiguu;
    * raportul are `speaker_identity_states`.
  * `stage_d`:
    * `unit_of` folosește identitatea încărcătorului în modul `confirmed_speaker` (cont propriu sau al aliasului univoc), niciodată grupul;
    * rândurile fără identitate de stare (construite manual, în afara încărcătorului) păstrează regula veche;
    * `design_for` raportează `rows_by_identity_state`, `excluded_rows`, `excluded_by_reason` (`ambiguous_alias`, `declared_person_not_confirmed`, `no_account_no_link`), `evidence_identifies` (`account` / `person`), `alias_links` (cu înregistrările care documentează legătura) și `ambiguous_aliases`;
    * `EXCLUDED_FIELDS` păstrează identitatea segmentelor excluse.
* **Ce nu s-a schimbat (intenționat):**
  * regula `confirmed_speaker` pentru persoanele declarate. `declared_person` nu era în `CONFIRMED_KINDS` și rămâne exclus, acum cu motivul `declared_person_not_confirmed`. Admiterea lui ar fi o relaxare a criteriului, neautorizată;
  * amprenta datasetului (identitatea este derivată din metadatele deja incluse în ea);
  * grupurile și partițiile;
  * mesajele de refuz pentru scurgeri.
* **Modificări (fișier: funcție):**
  * `phonolab/dataset.py`:
    * noi: `SPEAKER_IDENTITY_STATES`, `ACCOUNT_STATES`, `SPEAKER_IDENTITY_RULE`, `_speaker_identities`, câmpurile `Record.speaker_identity`, `speaker_identity_state` și `speaker_identity_link`;
    * modificată: `_assign_splits` (identitatea pe rând, `speaker_unit` pe rând, problema `ambiguous_alias_without_account`).
  * `phonolab/dataset_audit.py`:
    * noi: `_account`, `_link`;
    * modificate: `_person`, `_identity`, `_leakage`, `_markdown`, importurile.
  * `phonolab/context.py`: `Segment` (3 câmpuri), `METADATA_FIELDS`, `_identity_confidence`, `load_context` (segmentele excluse, segmentele, raportul).
  * `phonolab/stage_d.py`:
    * noi: `IDENTITY_EXCLUSION`, `identity_exclusion`, `_identity_evidence`;
    * modificate: `unit_of`, `design_for`, `EXCLUDED_FIELDS`, docstring-ul modulului, importurile.
  * `tests/test_remediere_l07.py`: 10 teste sintetice, nou.
* **Consecințe de comportament (intenționate):**
  * **digestul D** se schimbă pentru orice corpus încărcat prin context, fiindcă metadatele segmentelor au câmpuri noi. Tabelele de evenimente existente nu mai sunt refolosite, ci recalculate. Cheile cache ale etapei C nu conțin metadate;
  * **auditul datasetului** numără persoanele după identitatea pe rând. Pe un corpus cu alias ambiguu, numărul de persoane crește (conturile nu mai sunt contopite), iar rândurile ambigue apar fără persoană. Comparația cu corpusurile folosite anterior devine UNVERIFIED pentru ele (`speech_records_without_person_now`), nu INDEPENDENT;
  * **`speaker_unit`** al rândurilor cu alias ambiguu devine `unverified` (înainte `client_id`). `Dataset.speaker_units` și `analysis_level` din cercetare se schimbă pentru astfel de corpusuri;
  * **D `confirmed_speaker`** primește rândurile aliasurilor univoce: mai multe rânduri și mai multe înregistrări pe unitate, deci alt nivel de dovadă posibil.
* **Cerințe.** R12, R15, R27 și R31: identitatea vorbitorului pe rând, cu legături univoce documentate și stări ambigue explicite. Gruparea conservatoare pentru împărțire rămâne distinctă. Nicio cerință nu devine INTEGRALĂ: R15 și R31 au încă ST-17 și DSR-25 deschise, iar R12 și R27 au alte ID-uri deschise. Etapele C și D rămân neaprobate.
* **Verificare statică.**
  * `py_compile` curat cu Python 3.13 și 3.10.20, iar `pyflakes` curat pe cele patru module și pe test.
  * Scanarea AST nu găsește parametri nefolosiți în funcțiile noi sau modificate. Singura excepție, `speech` din `_leakage`, era nefolosit și înainte de L07.
  * Folosirile lui `record.speaker`, `speaker_unit` și `_person` au fost căutate în `phonolab/`. Cele de grupare (cercetare, protocol, experimente, augmentare, context) au rămas pe `record.speaker`, intenționat.
* **Comenzile de test** (din `phonolab-v2/`; originea modulelor este tipărită de un plugin pytest temporar, care include acum `dataset_audit` și `context`):
  * `python -m pytest tests/test_remediere_l07.py -q -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.:tests`);
  * pe codul vechi: același fișier copiat temporar într-un worktree la `39bf88e`, cu Python 3.10.20;
  * L01–L07: `python -m pytest tests/test_remediere_l01.py … tests/test_remediere_l07.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: `test_dataset`, `test_integrity`, `test_pipeline`, `test_stage_b`, `test_stage_b_fixes`, `test_stage_c`, `test_stage_c2`, `test_stage_c3`, `test_stage_c_context`, `test_stage_c_fixes`, `test_stage_d`, `test_stage_d2`, `test_stage_d3`, `test_stage_d4` și `test_stage_d5` (toate suitele care importă `dataset`, `dataset_audit`, `context` sau `stage_d`).
    * Opțiuni: `--deselect tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events --continue-on-collection-errors`.
    * Rulată pe codul nou și pe worktree-ul `39bf88e`, cu **același interpret** (Python 3.10.20, `PYTHONPATH=.`).
* **Rezultate efective.**
  * **Înainte de corecție** (`39bf88e`, Python 3.10.20; modulele importate din worktree-ul vechi, verificat): **7 eșuate, 3 trecute.** Fiecare eșec este pe o aserțiune de comportament:
    * alias ambiguu: persoana exportată pentru B este `acct-A`, nu `acct-B`;
    * alias univoc: rândurile X sunt excluse din `confirmed_speaker` (traseul `design_for` și traseul `analyze`, 20 de rânduri în loc de 24);
    * identitate necunoscută: fără motivul excluderii (`excluded_by_reason` absent), atât în `design_for`, cât și în `analyze`;
    * gruparea pentru împărțire: identitatea statistică lipsește (`None`), deci nu este distinctă de grup;
    * cont sau persoană: persoana declarată nu are stare.
    * Trec cele 3 teste de reordonare. Pe codul vechi reordonarea nu schimba nici atribuirile, nici numărătorile (verificat și în demonstrație): ele sunt controlul.
  * **După corecție:** **10/10 trecute** pe Python 3.13.18 și pe Python 3.10.20, cu modulele importate din arborele curent (verificat). Testele verifică, pe fiecare caz:
    * alias ambiguu: A și B pe conturile proprii în încărcător, audit și D; rândul numai cu aliasul are starea `AMBIGUOUS_ALIAS`, nu are persoană, este exclus din D cu `ambiguous_alias` și nu adaugă rânduri la `acct-A` sau `acct-B`; aliasul ambiguu este raportat cu conturile lui;
    * alias univoc: rândurile numai cu aliasul ajung în designul `confirmed_speaker` și în `analyze` sub `acct-A` (24 de rânduri, `acct-A` măsurat 8), cu originea legăturii (alias, cont, bază, înregistrările care o documentează);
    * identitate necunoscută: rândurile rămân numărate (auditul, `excluded_rows`, populația D) cu motivul `no_account_no_link`;
    * reordonarea tuturor tabelelor păstrează atribuirile, legăturile și numărătorile în toate cele trei cazuri;
    * gruparea pentru împărțire rămâne comună (A, B și X în același grup și aceeași partiție) și distinctă de identitatea statistică; partițiile care ar separa grupul sunt refuzate („leak”);
    * raportul spune ce identifică dovada: `evidence_identifies` (`account` / `person`), persoana declarată exclusă cu `declared_person_not_confirmed`.
  * **Testele L01–L07:** **77/77 trecute** pe Python 3.13.18 (294 s) și **77/77** pe Python 3.10.20 (426 s): cele **67** de teste L01–L06 plus cele 10 L07. Modulele (`phonolab`, `dataset`, `dataset_audit`, `context`, `stage_d`, `speakers`, `cli`) sunt importate din arborele curent (verificat). Rulările s-au făcut în paralel cu regresia.
  * **Regresia:** cod nou și bază (`39bf88e`), ambele pe Python 3.10.20 cu `PYTHONPATH=.`, fiecare din propriul arbore (originea modulelor verificată): **229 trecute, 42 eșuate, 2 erori de colectare** pe ambele, în 1329 s și 1312 s (rulate în paralel). **Setul de eșecuri este identic** (comparat mecanic), iar **mesajele de eroare sunt identice** (diferă numai calea arborelui și directorul temporar). Niciun fișier `phonolab/*.py` nu a fost modificat în timpul rulării.
    * 24 de eșecuri sunt cele ale etapei C deja consemnate (`test_stage_c.py` 12, `test_stage_c2.py` 6, `test_stage_c_context.py` 3, `test_stage_c_fixes.py` 3). Diagnosticul lor rămâne deschis.
    * 5 eșecuri sunt în `test_stage_c3.py`, suită rulată acum pentru prima dată într-o regresie a remedierii (L07 o include fiindcă importă `context`). Ele apar identic pe `39bf88e`, deci sunt anterioare L07. Cauza lor nu a fost analizată și nu este atribuită.
    * 12 eșecuri D (`test_stage_d.py` 1, `test_stage_d3.py` 1, `test_stage_d5.py` 10): toate sunt printre cele 12 analizate la L01, identice pe bază.
    * Cele 2 erori de colectare sunt `test_stage_d2.py` și `test_stage_d4.py` (ImportError, TS-02, L53), identice pe bază.
    * 1 eșec `test_pipeline.py::test_joint_research_fits_formulas_of_one_terminal_set_together`: lipsa dependenței opționale PyTorch în venv-ul 3.10.20, ca la L06; identic pe bază.
    * `test_dataset`, `test_integrity`, `test_stage_b` și `test_stage_b_fixes` trec integral.
* **Limite rămase:**
  * Spațiul de nume al aliasurilor este global: același alias în două corpusuri încărcate împreună este comparat ca un singur alias. Este alegerea conservatoare: un rând care are numai aliasul primește un cont numai dacă niciun corpus nu declară aliasul cu alt cont.
  * Pentru persoanele declarate fără cont, două corpusuri cu același alias și `speaker_unit = person` dau aceeași identitate declarată, ca înainte. Distincția pe corpus nu a fost introdusă, fiindcă `declared_person` nu intră oricum în `confirmed_speaker`.
  * Legătura univocă este directă (alias ↔ cont pe aceleași rânduri). Un lanț prin alt alias nu creează o legătură. Un alias folosit numai cu `acct-A` este univoc chiar dacă `acct-A` mai are un alt alias, ambiguu.
  * Contul nu este verificat pe audio. Dovada rămâne la nivel de cont.
  * `speaker_ids_not_persons` din audit numără etichetele grupurilor de legături ale rândurilor fără persoană. Pentru un alias ambiguu, eticheta este cea a grupului (`acct-A`), deci se citește împreună cu `records_without_identity`.
  * Datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST reale.
* **Experiment sau hardware:** NU NECESITĂ.

### L08 · ST-06 (MEDIUM), ST-17 (HIGH), ST-26 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC · CLARIFICAT DUPĂ ÎNCHIDERE (N-5, remediată în L08b)

* **Commiturile codului:** `9319552`, `ce894f2`. Al doilea corectează numai textul `CONTENT_METHOD_LIMIT`, care încă descria o variantă anterioară a controlului (interogarea inversată în timp). Registrul a fost actualizat în commitul următor.
* **Mediul reproducerii.** Worktree la `b1e0e35` (codul de după L07), Python 3.10.20, `PYTHONPATH=<arbore>:<arbore>/tests`. Originea `phonolab`, `dataset_audit` și `audio_fingerprint` a fost tipărită: worktree-ul vechi pentru codul vechi, arborele curent pentru cel nou.
  * Toate datele sunt sintetice: voci sintetice (fundamental, armonice, zgomot cu sămânță), tonuri pure, tăcere, coduri de amprentă construite direct.
  * Fiecare caz a fost rulat pe ambele arbori cu același script. Pentru fiecare audit s-au citit și fișierele exportate (`dataset-audit.json`, `dataset-audit.md`). JSON-ul exportat este identic cu raportul întors, iar liniile `.md` sunt citate mai jos.
* **Constatarea, reconfirmată prin rulare pe codul vechi, separat pentru fiecare ID.** Tabelele dau, pe fiecare caz, ce arăta codul vechi și ce dă codul nou.

**ST-06.** Corpusul are 4 înregistrări: `a` (train, 0,5 s) și `b` (test, 0,5 s, atenuată la 0,7) sunt tăiate din aceeași înregistrare, deci `a` [0,3, 0,5] s este `b` [0,0, 0,2] s; `c` (val) este independentă; înregistrarea cu amprenta goală (`val`, 0,01 s, mai scurtă decât o fereastră de 256 de eșantioane la 8 kHz) are, pe rând, numele `z.wav` (ultima), `_e.wav` (prima) și `b2.wav` (la mijloc). Încărcătorul ordonează înregistrările după nume, deci numele fixează poziția. Tabelele au fost scrise în ordine naturală și inversă.

| Caz | Cod vechi | Cod nou |
|---|---|---|
| `verifiable` pentru lungimile `[100,0]` și `[0,100,0]` | `IndexError: index 100 out-of-bounds in add.reduceat` | `[True, False]`, `[False, True, False]` |
| `[0,0]`, `[]`, `[100,10]` | corect (`[F,F]`, `[]`, `[T,F]`) | identic |
| Amprenta goală **ultima** (ambele ordini ale tabelelor) | **auditul se oprește**: `IndexError: index 702 out-of-bounds in add.reduceat` | perechea `a`/`b` găsită: `a` [0,3, 0,5] s ↔ `b` [0,0, 0,2] s, BER 0; `0/z.wav` numită, motiv `empty_fingerprint`; eligibile 4, comparate 3, neverificate 1 |
| Amprenta goală **prima** sau **la mijloc** | termină și găsește perechea, dar numai `records_too_short_to_compare = 1`: înregistrarea nu este numită, iar perechea nu are poziții | identic cu cazul „ultima”, cu numele înregistrării goale; toate cele 6 combinații dau aceeași pereche, aceleași poziții și aceleași numărători |

Linia exportată (`.md`, cod nou): „Același conținut audio în partiții diferite (conversii, decupaje suprapuse): 1 perechi; comparate 3 din 4 înregistrări, neverificate 1.”, urmată de poziții și de „Neverificabilă: `0/z.wav` (empty_fingerprint).”

**ST-17.** Comparația cu un corpus folosit anterior (`dataset-fingerprints.json` sintetic). Coloanele de numărători dau, pentru nivelul relevant, (eligibile, comparate, neverificate).

| Caz | Cod vechi | Cod nou |
|---|---|---|
| **Control**: 3 înregistrări TEST, istoric complet, fără suprapunere | `INDEPENDENT` | `INDEPENDENT`; (3, 3, 0) la fiecare nivel: PCM, conținut, înregistrări-sursă, persoane |
| **Set TEST gol** | `INDEPENDENT`, `records_compared = 0`, `test_independent_of_previous = True` | `UNVERIFIED`, motivul „no records in the comparison scope”; fiecare nivel (0, 0, 0) cu `no_records_in_scope` |
| **Istoric fără hashuri PCM** | `INDEPENDENT` (nivelul PCM declarat complet) | PCM `UNVERIFIED` (3, 0, 3), motivul „earlier fingerprint file without PCM hashes”; conținutul rămâne verificat (3, 3, 0) |
| **Parametri de amprentare incompatibili** (`hop` 16 → 32 în istoric) | `INDEPENDENT` (codurile comparate oricum) | conținut `UNVERIFIED` (3, 0, 3), motivul „incompatible fingerprint parameters”, cu parametrii vechi și curenți în raport |
| **Numai coduri necomparabile** (o înregistrare TEST cu ton staționar 500/1000/1500 Hz: 234 de cadre puternice, toate cu codul 0) | `INDEPENDENT` (înregistrarea numărată „verificabilă”, deși nu are niciun cod indexabil) | conținut `UNVERIFIED` (4, 3, 1); înregistrarea numită cu `only_incomparable_codes` |
| **Suprapunere după primele 50 de alinieri**: 60 de înregistrări-momeală care copiază fiecare al 4-lea cod al interogării; ținta conține cadrele 60–99 ale interogării la cadrele 100–139 | `INDEPENDENT`: în clasamentul vechi (vot exact), ținta este a **61-a din 183** de candidați, deci nu este verificată | buget implicit 50: `UNVERIFIED` (1, 0, 1), căutare incompletă (423 de candidați, 50 verificați), raportată ca atare; buget 5000: `NOT_INDEPENDENT`, BER 0, înregistrarea [0,12, 0,232] s ↔ istoricul [0,2, 0,312] s |
| **Coduri la un bit distanță** (nicio potrivire exactă) | `INDEPENDENT` (0 candidați) | `NOT_INDEPENDENT`, BER 0,0312 |

Linia exportată pentru bugetul depășit: „Căutare incompletă (bugetul de 50 alinieri depășit) pentru …”. Tabelul din `.md` are acum coloanele `eligibile | comparate | neverificate | motiv` pe fiecare metodă.

**ST-26.** Fragmentul este inserat la 0,5 s în A (train, 2 s de voce sintetică, fundamental 120 Hz) și la 1,2 s în B (test, 2 s, fundamental 190 Hz, altă sămânță); C (val) nu are fragmentul. Același caz este rulat în auditul unui corpus și în comparația cu un corpus anterior (A ca istoric, B ca TEST).

| Caz | Cod vechi | Cod nou |
|---|---|---|
| **Fragment de voce comun, 0,3 s** | 0 perechi; conținut `INDEPENDENT` (BER pe întreaga aliniere, diluat) | 1 pereche: A [0,488, 0,814] s ↔ B [1,188, 1,514] s, BER 0,013; comparația cu istoricul: `NOT_INDEPENDENT` |
| **Control: fără fragment comun** | 0 perechi | 0 perechi, `INDEPENDENT` (1, 1, 0) |
| **Control: fragment de 0,04 s** (sub `min_overlap_seconds = 0,08`) | 0 perechi | 0 perechi |
| **Control: tăcere 0,3 s** | 0 perechi | 0 perechi (cadre slabe, necomparabile) |
| **Control: ton staționar 500 Hz cu armonice, 0,3 s** (coduri 0) | 0 perechi | 0 perechi (coduri necomparabile) |
| **Control: ton pur 440 Hz, 0,3 s** (coduri periodice, perioada 25 de cadre) | 0 perechi, `INDEPENDENT` | 0 perechi; perechea A/B este **neconcludentă**, iar B este `UNVERIFIED` (eligibile 3, comparate 1, neverificate 2 în audit; 1, 0, 1 față de istoric) |

* **Toleranța pozițiilor:** `(FRAME + HOP) / RATE = 272 / 8000 = 34 ms`. Codul `n` compară cadrele `n` și `n+1`, deci acoperă eșantioanele `[n·HOP, (n+1)·HOP + FRAME)`. Un cod care încalecă marginea fragmentului este parțial comun, deci marginea regiunii este cunoscută cu cel mult o fereastră plus un pas. Erorile măsurate: −12 ms la început și +14 ms la sfârșit, în ambele înregistrări.
* **Regula implementată** (`phonolab/audio_fingerprint.py`, docstring-ul „Matching (L08: ST-06, ST-17, ST-26)”):
  * **Coduri comparabile:** numai cadrele puternice cu cod diferit de 0 și de 0xFFFFFFFF (`INCOMPARABLE_CODES`). Numărătorile pe înregistrare sunt diferențe de sume prefixate (`_per_record`), corecte pentru înregistrări goale în orice poziție.
  * **Motive de neverificabilitate**, pe înregistrare: `empty_fingerprint`, `no_strong_frames`, `only_incomparable_codes`, `too_few_comparable_frames`.
  * **Candidați:** codurile comparabile, exacte și la distanță Hamming 1 (cei 32 de vecini), votează o aliniere `(înregistrare, decalaj)`.
  * **Buget:** cel mult `max_candidates` (implicit 50) alinieri verificate pe interogare, în ordinea voturilor. Peste buget, căutarea este `complete = False`, iar înregistrarea este `UNVERIFIED`, niciodată independentă. Bugetul este expus în CLI (`dataset-audit --max-alignments`).
  * **Verificare locală:** ferestre de `min_frames` (0,08 s = 24 de cadre) cadre consecutive, toate comparabile în ambele înregistrări, acceptate la BER ≤ `max_ber` (0,2). Ferestrele acceptate consecutive formează o regiune. Marginile sunt tăiate cât timp cadrul de margine depășește singur `max_ber`. Regiunea este raportată cu cadrele și secundele din ambele înregistrări.
  * **Control pe pereche:** fereastra cea mai bună a regiunii este comparată cu toate ferestrele celeilalte înregistrări aflate la cel puțin `CONTROL_STEP = FRAME/HOP + 1 = 17` cadre de aliniere (fără eșantioane comune). Regiunea este dovadă numai dacă fereastra ei este strict mai bună decât fiecare fereastră nulă. Altfel este **neconcludentă**, împreună cu regiunile care împart cadre ale interogării cu ea sau care aliniază aceleași cadre la decalaje aflate la cel puțin 17 cadre distanță. O înregistrare neconcludentă este `UNVERIFIED` pentru acea comparație. Dacă cealaltă înregistrare este prea scurtă pentru vreo fereastră nulă, regiunea este păstrată cu `control_windows = 0`.
  * **Stări pe nivel** (`dataset_audit._level`): `NOT_INDEPENDENT` dacă s-a găsit o suprapunere; altfel `UNVERIFIED` dacă nu există înregistrări eligibile, dacă au rămas înregistrări necomparate sau dacă istoricul nu este comparabil integral; altfel `INDEPENDENT`. Fiecare nivel raportează `eligible`, `compared`, `unverified` și `unverified_reasons`.
  * **Nivelul PCM** cere un inventar complet (`pcm_hashes` sau `pcm_hash` pe fiecare înregistrare veche). **Nivelul de conținut** este `UNVERIFIED`, cu motiv, fără amprente, fără parametri, cu parametri diferiți de `FINGERPRINT_PARAMETERS` sau cu numărători inconsistente.
  * **Pragurile nu s-au schimbat:** `max_ber = 0,2`, `min_overlap_seconds = 0,08`. Controlul nu introduce niciun prag nou.
* **Modificări (fișier: funcție):**
  * `phonolab/audio_fingerprint.py`:
    * noi: `INCOMPARABLE_CODES`, `_BITS`, `CONTROL_STEP`, `comparable`, `FingerprintSet._per_record`, `comparable_counts`, `unverifiable_reasons`, `FingerprintIndex.search`, `_overlaps`, `_window_errors`, `_control`, `_regions`, `_span`;
    * modificate: `FingerprintSet.verifiable`, `FingerprintIndex.__init__` (numai coduri comparabile), `matches` (învelitoare peste `search`), docstring-ul modulului;
    * eliminată: `_verify` (BER pe întreaga aliniere).
  * `phonolab/dataset_audit.py`:
    * noi: `_level`, `CONTENT_METHOD_LIMIT`, `_pcm_inventory`, `_content_comparable`;
    * modificate: `audit_dataset` (`max_alignments`), `_content_leakage`, `_previous_use`, `_markdown`, `_previous_markdown`;
    * eliminată: `_state`.
  * `phonolab/cli.py`: `dataset-audit --max-alignments`.
  * `docs/REMEDIERE-B.md`: potrivirea după L08 și cazurile noi `UNVERIFIED`.
  * `tests/test_remediere_l08.py`: 26 de teste sintetice, nou.
* **Consecințe de comportament (intenționate):**
  * un audit care se oprea (`IndexError`) termină acum;
  * cazurile care erau `INDEPENDENT` fără comparație (set gol, istoric fără hashuri, parametri incompatibili, coduri necomparabile, buget depășit) devin `UNVERIFIED`, cu motiv și numărători;
  * suprapunerile locale (fragmente interne, coduri la un bit distanță) sunt găsite și raportate cu poziții. Auditul unui corpus real poate deci raporta mai multe perechi sau mai multe înregistrări `UNVERIFIED` decât înainte (vezi limitele);
  * `FingerprintSet.verifiable` numără numai codurile comparabile, deci o înregistrare cu coduri 0 nu mai este „verificabilă”;
  * formatul `dataset-fingerprints.json` nu s-a schimbat; parametrii lui sunt acum verificați la comparare.
* **Cerințe.** R15 și R31: comparația cu un corpus anterior și scurgerile de conținut nu mai declară independența fără comparație completă, iar suprapunerile locale sunt localizate. Nicio cerință nu devine INTEGRALĂ: R15 și R31 au încă DSR-25 deschis, iar limitele de mai jos rămân. Etapele C și D rămân neaprobate.
* **Verificare statică.**
  * `py_compile` curat cu Python 3.13 și 3.10.20, iar `pyflakes` curat pe cele trei module și pe test.
  * `_state` și `_verify` nu mai au apelanți (căutare în `phonolab/` și `tests/`). `FingerprintIndex.matches` păstrează semnătura și este folosit numai prin `search`.
  * Constrângerile generale sunt respectate: nicio caracteristică LPC, MFCC sau formant, nicio rețea neuronală, nicio proprietate de fonem codificată manual. Codul este NumPy pe CPU și nu atinge calea CUDA.
* **Comenzile de test** (din `phonolab-v2/`; originea modulelor este tipărită de un plugin pytest temporar, care include acum `audio_fingerprint`):
  * `python -m pytest tests/test_remediere_l08.py -q -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.:tests`);
  * pe codul vechi: același fișier copiat temporar într-un worktree la `b1e0e35`, cu Python 3.10.20;
  * L01–L08: `python -m pytest tests/test_remediere_l01.py … tests/test_remediere_l08.py -q -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: aceleași 15 suite ca la L07 (`test_dataset`, `test_integrity`, `test_pipeline`, `test_stage_b`, `test_stage_b_fixes`, `test_stage_c`, `test_stage_c2`, `test_stage_c3`, `test_stage_c_context`, `test_stage_c_fixes`, `test_stage_d`, `test_stage_d2`, `test_stage_d3`, `test_stage_d4`, `test_stage_d5`). Ele includ toate suitele care importă `dataset_audit` sau `audio_fingerprint` (`test_stage_b`, `test_stage_b_fixes`).
    * Opțiuni: `--deselect tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events --continue-on-collection-errors`.
    * Rulată pe codul nou și pe worktree-ul `b1e0e35`, cu **același interpret** (Python 3.10.20, `PYTHONPATH=.`).
* **Rezultate efective.**
* **Înainte de corecție** (`b1e0e35`, Python 3.10.20; modulele `phonolab`, `dataset`, `dataset_audit` și `audio_fingerprint` importate din worktree-ul vechi, verificat): **18 eșuate, 8 trecute.**
    * ST-06: `IndexError: index 100 out-of-bounds in add.reduceat` pentru `[100,0]` și `[0,100,0]` (2); `IndexError: index 702 …` în auditul cu amprenta goală ultima și în testul de reordonare (2); testul care numește fiecare înregistrare neverificabilă cu motivul ei eșuează pe toate cele 5 lungimi cu `AttributeError` (`comparable_counts` nu există): este un test al interfeței noi, iar comportamentul vechi echivalent (numai `records_too_short_to_compare`, fără nume) este în demonstrația de mai sus.
    * ST-17: `KeyError: 'eligible'` în testul numărătorilor pe metodă; `INDEPENDENT` în loc de `UNVERIFIED` pentru set gol, istoric fără hashuri, parametri incompatibili, coduri necomparabile și bugetul depășit (5); `INDEPENDENT` în loc de `NOT_INDEPENDENT` pentru codurile la un bit (1).
    * ST-26: `0 == 1` perechi pentru fragmentul intern (1); tonul pur de 0,3 s dă `INDEPENDENT` în loc de `UNVERIFIED` (1).
    * Trec cele 8 controale și cazuri deja corecte: `verifiable` pentru `[0,0]`, `[]` și `[100,10]`; corpusul complet identificat (`INDEPENDENT`); semnalele fără fragment comun; fragmentul de 0,04 s, tăcerea și tonul staționar cu coduri 0.
  * **După corecție:** **26/26 trecute** pe Python 3.13.18 și pe Python 3.10.20, cu modulele importate din arborele curent (verificat). După corectura textului `CONTENT_METHOD_LIMIT` (`ce894f2`), L08 împreună cu `test_stage_b` și `test_stage_b_fixes` au fost rulate din nou: **69/69** pe ambele interpretoare.
* **Testele L01–L08:** **103/103 trecute** pe Python 3.13.18 (321 s) și **103/103** pe Python 3.10.20 (471 s): cele **77** de teste L01–L07 plus cele 26 L08. Modulele (`phonolab`, `dataset`, `dataset_audit`, `audio_fingerprint`, `context`, `stage_d`, `speakers`, `cli`) sunt importate din arborele curent (verificat). Rulările s-au făcut în paralel cu regresia, pe codul din `9319552`.
* **Regresia:** cod nou (`9319552`) și bază (`b1e0e35`), ambele pe Python 3.10.20 cu `PYTHONPATH=.`, fiecare din propriul arbore (originea modulelor verificată): **229 trecute, 42 eșuate, 2 erori de colectare** pe ambele, în 1379 s și 1389 s (rulate în paralel). **Setul de eșecuri este identic** (comparat mecanic), iar **mesajele de eroare sunt identice** după eliminarea căii arborelui și a directorului temporar. Niciun fișier `phonolab/*.py` nu a fost modificat în timpul rulării; corectura de text `ce894f2` a fost făcută după.
    * Aceleași numere și aceleași teste ca la L07: 24 de eșecuri ale etapei C deja consemnate (diagnostic deschis), 5 în `test_stage_c3.py` (anterioare, cauză neanalizată, neatribuită), 12 eșecuri D analizate la L01, cele 2 erori de colectare TS-02 (`test_stage_d2.py`, `test_stage_d4.py`) și eșecul `test_pipeline.py` din lipsa PyTorch în venv-ul 3.10.20.
    * `test_stage_b` și `test_stage_b_fixes`, singurele suite din regresie care folosesc `dataset_audit` și `audio_fingerprint`, trec integral pe ambele.
* **Ce demonstrează fiecare caz, pe scurt.**
  * **ST-06.** Pe codul vechi, o amprentă goală pe ultima poziție oprea întregul audit, iar pe celelalte poziții înregistrarea nu era numită. După corecție, auditul termină în toate cele 6 ordonări, găsește suprapunerea cunoscută cu aceleași poziții și numește înregistrarea neverificabilă cu motivul ei. **Limită:** nu rămâne niciuna specifică acestui caz; înregistrarea goală rămâne neverificabilă.
  * **ST-17.** Pe codul vechi, fiecare dintre cele șase cazuri ducea la `INDEPENDENT` fără comparație completă (set gol, fără hashuri, parametri incompatibili, coduri 0, suprapunerea a 61-a, coduri la un bit). După corecție, fiecare dă `UNVERIFIED` cu motiv și numărători sau dovada directă (`NOT_INDEPENDENT`). Suprapunerea de după primele 50 de alinieri dă căutare incompletă la bugetul implicit și este găsită la buget mărit.
  * **ST-26.** Pe codul vechi, un fragment comun de 0,3 s într-o aliniere de 2 s nu era găsit (BER diluat). După corecție, este localizat în ambele înregistrări, la 12–14 ms de pozițiile reale (toleranța 34 ms). Controalele fără fragment, cu fragment de 0,04 s, tăcere și ton staționar nu dau potrivire, iar tonul pur de 0,3 s dă rezultat neconcludent, nu potrivire.
* **Limite rămase (rezultate negative incluse):**
  * **Distanța Hamming ≥ 2.** O suprapunere în care fiecare cadru comparat diferă în cel puțin doi biți nu dă niciun candidat și nu este detectată. Limita este scrisă în raport (`method_limit`).
  * **Bugetul de alinieri.** Peste `max_alignments`, căutarea este incompletă. Pe corpusuri reale, cu mult conținut asemănător, auditul poate da `UNVERIFIED` din cauza bugetului; mărirea lui este explicită (`--max-alignments`), nu automată.
  * **Fragmente sub `min_overlap_seconds`.** Fragmentele de voce de 0,07 s și 0,05 s sunt detectate (regiuni de 0,098 s și 0,084 s, BER 0,0625 și 0,1346), fiindcă regiunea acoperă întinderea cadrelor (o fereastră plus pașii). Reutilizarea este reală, dar mai scurtă decât pragul nominal de 0,08 s.
  * **Ton pur scurt.** Un ton pur de 440 Hz de 0,1 s comun celor două înregistrări este declarat potrivire (A [0,496, 0,602] s ↔ B [1,196, 1,302] s, BER 0,011): cealaltă înregistrare nu are ferestre nule care să-l egaleze. Reutilizarea este reală, dar conținutul este puțin informativ; la 0,3 s același ton este neconcludent.
  * **Regiuni fără control.** Dacă cealaltă înregistrare este prea scurtă pentru vreo fereastră nulă, regiunea este păstrată cu `control_windows = 0`, deci fără control al alarmelor întâmplătoare.
  * **Multiplicitatea nu este controlată.** Controlul este pe fiecare pereche. Pe mulți candidați, potrivirile întâmplătoare la BER ≤ 0,2 pe ferestre de 0,08 s de audio (24 de coduri; formularea anterioară, „48 ms”, numea numai avansul celor 24 de pași) nu sunt limitate. Test de stres sintetic (200 de voci produse de același generator, cu fundamentale la 2,3 Hz sau 2,5 Hz distanță și semințe diferite, deci **fără conținut comun**, Python 3.10.20):
    * auditul corpusului (13 333 de perechi între partiții): **663** (pas 2,3 Hz) și **618** (pas 2,5 Hz) perechi declarate pe codul nou, față de **4** pe codul vechi; 20 de perechi neconcludente; **172** și **159** de căutări incomplete la bugetul implicit;
    * căutare directă cu buget nelimitat, pe toate cele 19 900 de perechi: **1297** perechi pentru populația cu fundamentale în trepte și **2694** pentru o populație cu fundamentale și începuturi aleatoare; BER 0,12–0,21, majoritatea la decalaje de peste 50 de cadre;
    * acestea sunt **alarme false** ale metodei pe semnale sintetice foarte asemănătoare. Pragul nu a fost schimbat pentru a le ascunde: un prag ales după aceste rezultate ar fi ajustat pe rezultat. Pe corpusuri reale, perechile raportate trebuie citite ca **candidați de suprapunere**, cu pozițiile lor, nu ca dovadă finală. Rata alarmelor false pe vorbire reală nu a fost măsurată.
  * **Cost.** Pe corpusul de stres, auditul durează 3,4–3,7 s pe codul nou, față de 0,5–0,6 s pe cel vechi (aproximativ 6×).
  * **`INDEPENDENT`** înseamnă: nicio regiune găsită, căutare completă, toate înregistrările comparabile. Nu înseamnă absența dovedită a oricărei reutilizări.
  * Datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST reale.
* **Experiment sau hardware:** NU NECESITĂ.

#### L08 · clarificare după închidere: testul de stres, verdictul și cei 0,08 s (2026-12-10, înaintea L09)

Clarificarea s-a făcut pe codul de după L08 (`b5a2e8d`, Python 3.10.20). Sursele sunt exportul auditului (`dataset-audit.json`, `dataset-audit.md`) refăcut pe corpusul de stres și traseul codului. Pragurile **nu** au fost modificate: `max_ber = 0,2`, `min_overlap_seconds = 0,08`, bugetul implicit de alinieri.

* **Ce statut primește o pereche semnalată fals, în auditul unui singur corpus.** Corpusul are 200 de voci sintetice fără conținut comun (fundamentale la 2,3 Hz distanță, semințe diferite), repartizate pe partiții prin rotație.
  * Perechea apare în `leakage.content_overlaps_across_splits.examples` (`_content_leakage`, `dataset_audit.py:461`, apelat la linia 269). Prima pereche exportată: `0/r015.wav` [train] [0,492, 0,58] s ↔ `0/r016.wav` [val] [0,096, 0,184] s, 0,088 s, BER 0,1864, `same_pcm: false`.
  * Toate perechile exportate au `same_pcm: false`, iar `pcm_duplicates_in_several_splits = 0`. Nu există nicio copie PCM exactă.
  * Contoarele exportate: `pairs` 663, `eligible` 200, `compared` 28, `unverified` 172, `incomplete_searches` 172, `inconclusive_pairs` 20, `complete: false`.
  * **Scurgerea din interiorul corpusului nu are câmp de stare și nici verdict final.** Raportul nu are `state` pentru această secțiune, iar `previous_use` este `{"checked": false}`. CLI-ul tipărește numai contoarele.
  * Fișierul `.md` (`dataset_audit.py:676–680`) scrie însă: „Același conținut audio în partiții diferite (conversii, decupaje suprapuse): 663 perechi; comparate 28 din 200 înregistrări, neverificate 172.” Un candidat aproximativ neconfirmat este deci **etichetat drept conținut identic**, deși nu este dovadă.
* **Ce verdict final primește corpusul, la verificarea utilizării anterioare.** Vocile 0–99 formează corpusul anterior, vocile 100–199 sunt setul TEST; din nou, fără conținut comun.
  * Nivelurile: `pcm` INDEPENDENT (100 eligibile, 100 comparate, 0 găsite); `source_recordings` și `persons` INDEPENDENT; `content` **NOT_INDEPENDENT** (100 eligibile, 99 comparate, 21 de înregistrări cu suprapunere, 20 de căutări incomplete).
  * Starea totală este **NOT_INDEPENDENT**, iar `test_independent_of_previous` este `false`. Fișierul `.md` scrie „Conținut comun: `0/t100.wav` [0,138, 0,254] s ↔ `0/u094.wav` [0,096, 0,212] s (0,116 s, BER 0,1659)”, iar rândul total este NOT_INDEPENDENT.
  * Traseul codului: `_previous_use` (`dataset_audit.py:541`) construiește `levels["content"] = _level(len(overlapping), …)` (linia 589). `_level` (linia 433) întoarce NOT_INDEPENDENT pentru orice valoare nenulă (linia 442: „an overlap found is NOT_INDEPENDENT whatever else is missing”). Starea totală este NOT_INDEPENDENT dacă un singur nivel este NOT_INDEPENDENT (liniile 630 și 633).
  * **Concluzie: o singură potrivire aproximativă neconfirmată produce singură NOT_INDEPENDENT.** Este înregistrată ca problemă deschisă **N-5** (secțiunea „Constatări suplimentare urmărite”), cu un caz de regresie.
* **Cazul minim** (`tests/test_probleme_deschise.py`, aceleași generatoare ca în stres): o voce TEST (`t100`) și o voce anterioară (`u094`), fără conținut comun.
  * Codul de după L08: `content` NOT_INDEPENDENT (`t100` [0,144, 0,254] s ↔ `u094` [0,104, 0,214] s, 0,11 s, BER 0,1611), `pcm` INDEPENDENT, total NOT_INDEPENDENT.
  * Codul dinainte de L08 (`b1e0e35`): total INDEPENDENT.
* **Trei dovezi care trebuie ținute separat.** Cazul de regresie și criteriul N-5 le cer separat:
  * **copia PCM exactă:** nivelul `pcm` (hash PCM identic). Este dovadă, nu candidat;
  * **candidatul de suprapunere acustică:** regiunea aproximativă (BER ≤ 0,2 pe ferestre de 0,08 s) cu poziții în ambele înregistrări. Este o ipoteză de verificat, nu o dovadă;
  * **căutarea incompletă:** bugetul de alinieri depășit (`incomplete_searches`). Înseamnă „neverificat”, nu „independent” și nici „dependent”.
* **Controlul cu copie PCM exactă** (în același test): `u094` este copiat exact ca `t100`.
  * Codul de după L08: `pcm` NOT_INDEPENDENT (exemplu `0/t100.wav`), total NOT_INDEPENDENT. Controlul trece.
  * **Limită suplimentară, rezultat negativ:** nivelul `content` este însă **UNVERIFIED** (înregistrare neconcludentă). Vocea sintetică staționară dă ferestre nule cu 0 erori în altă poziție a celeilalte înregistrări, deci controlul pe pereche nu poate separa regiunea adevărată. Pe codul dinainte de L08, `content` era NOT_INDEPENDENT (0,8 s, BER 0,0). Copiile exacte ale unui conținut staționar sunt dovedite numai de nivelul PCM.
* **Ce reprezintă cei 0,08 s.** Este **întinderea audio a unei ferestre de analiză**, nu durata fragmentului comun.
  * `frames_for(0,08) = ceil((0,08 × 8000 − 256) / 16) = 24` de coduri (`audio_fingerprint.py:99–101`). Codul `n` acoperă eșantioanele `[n·16, (n+1)·16 + 256)`, deci 24 de coduri consecutive acoperă 24·16 + 256 = 640 de eșantioane = 0,08 s.
  * O regiune raportată are `overlap_seconds = (cadre · HOP + FRAME) / RATE`, deci minimul raportat este 0,08 s. O fereastră este acceptată la BER ≤ 0,2. Un fragment comun mai scurt poate fi detectat: 0,05 s este raportat ca 0,084 s, iar 0,07 s ca 0,098 s (limita din secțiunea L08).
  * `min_overlap_seconds` este numai un parametru transformat în `min_frames`; nu există o verificare separată a duratei fragmentului comun.
  * **Corectură de formulare:** în limita „Multiplicitatea nu este controlată”, textul anterior spunea „ferestre de 48 ms”. 48 ms este numai avansul celor 24 de pași de 16 eșantioane; fereastra acoperă 0,08 s de audio. Textul a fost corectat mai sus.
* **Starea verificării L08:** testele L08 rămân TRECUTE (26/26), iar implementarea rămâne cea închisă (`9319552`, `ce894f2`). N-5 este o problemă de interpretare a stării, deschisă și neimplementată; nu redeschide ST-06, ST-17 sau ST-26 ca ID-uri.

* **După L08b (2026-12-11):** N-5 a fost remediată în L08b (`678a367`, secțiunea „Loturi încheiate / L08b”). Detecția L08 (pragurile, regiunile, pozițiile, BER) este neschimbată. Numai aserțiunile de stare din 3 teste L08 au fost adaptate (NOT_INDEPENDENT → UNVERIFIED pentru candidații neconfirmați); L08 26/26 trecute pe ambele versiuni Python. ST-06, ST-17 și ST-26 rămân închise.

### L09 · ST-18 (HIGH), ST-24 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `6ec8858`. Registrul a fost actualizat în commitul următor.
* **Mediul reproducerii.** Worktree la `b5a2e8d` (codul de după L08), Python 3.10.20, `PYTHONPATH=<arbore>:<arbore>/tests`. Originea `phonolab` și `phonolab.negatives` a fost tipărită: worktree-ul vechi pentru codul vechi, arborele curent pentru cel nou.
  * Toate datele sunt sintetice: zgomot `int16` la 16 kHz cu sămânță, într-un director de probă în formatul „folder” (`noise/…`), și un director FSD50K construit local (CSV-uri `dev.csv`, `eval.csv`, `dev_clips_info_FSD50K.json` cu URL-urile de licență, WAV-uri de zgomot).
  * Fiecare caz a fost rulat pe ambii arbori cu același script. „Aceeași colecție” înseamnă: rândurile TXT și CSV descriu aceleași fișiere, fiecare fișier există pe disc, iar sha256 al fiecărui fișier este cel al sursei lui. „Ca un import curat” înseamnă aceleași rânduri TXT și CSV, aceleași fișiere și aceleași hashuri ca un import făcut o singură dată, fără întrerupere.
* **Constatarea, reconfirmată prin rulare pe codul vechi.**

**ST-18, coliziunea de nume.** Sursele `noise/a b.wav` și `noise/a_b.wav` (respectiv `noise/A.wav` și `noise/a.wav`) au conținut diferit; `noise/c.wav` este martorul.

| Caz | Cod vechi | Cod nou |
|---|---|---|
| `a b.wav` + `a_b.wav` | ambele rânduri CSV → `folder/noise/noise_a_b.wav`; 2 fișiere pe disc pentru 3 rânduri; conținutul lui `a b` pierdut (suprascris); aceeași colecție: **nu** | `noise_a_b-2f8ec663c9c3.wav` și `noise_a_b-9e5a5e8c50b0.wav`; 3 fișiere; fiecare conținut egal cu sursa lui; aceeași colecție: da |
| `A.wav` + `a.wav` | ambele → `folder/noise/noise_a.wav`; conținutul lui `A` pierdut | `noise_a-5f334020ed2a.wav` și `noise_a-b0dbd0c7db87.wav`; ambele conținuturi păstrate |
| control fără coliziune (`c`, `d`, `e`) | `folder/noise/noise_c.wav` … | identic (numele fără coliziune nu se schimbă) |
| corpus vechi cu coliziunea deja publicată (manifest v2, un singur fișier pentru două rânduri), reluat cu `--update` | nereparat: chiar importul curat de referință cu aceleași două surse are coliziunea (aceeași colecție: nu) | rândul fără conținut propriu este scos (`name_shared_by_several_sources`) și ambele surse sunt scrise din nou cu nume distincte; aceeași colecție |

**ST-18, întreruperea și WAV-ul lipsă.** O întrerupere (`BaseException`) a fost injectată pe rând la fiecare apel `os.replace` (fiecare salvare), la a doua copiere audio (`shutil.copy2`) și la ștergerea directorului de pregătire (`shutil.rmtree`). Varianta „cu WAV lipsă” șterge apoi un WAV publicat înainte de reluare. Fiecare punct a fost reluat de două ori, pentru surse distincte și pentru surse cu coliziune.

| Caz | Cod vechi | Cod nou |
|---|---|---|
| puncte de întrerupere | 2 apeluri `os.replace` (TXT, CSV) + copierile audio | 12 apeluri `os.replace` (5 scrieri în pregătire, 3 mutări WAV, 4 mutări de metadate) + `copy2` + `rmtree` |
| întrerupere la TXT (primul `replace`) | reluarea dă un import curat | idem |
| întrerupere între TXT și CSV | TXT 3 rânduri, CSV 0, fără manifest; reluarea este **refuzată** („--update needs negatives-import.json”) | reluarea aruncă generația neîncheiată (fără `COMMIT.json`) sau o termină (cu `COMMIT.json`); ca un import curat |
| oricare punct, cu un WAV șters înainte de reluare (distinct și cu coliziune) | aceleași 2 refuzuri; celelalte reiau corect | toate punctele: ca un import curat, după prima și după a doua reluare |
| import întrerupt de codul vechi (TXT fără CSV, fără manifest, un WAV orfan) | refuzat | importat din nou (`incomplete_publication_without_manifest`); orfanul mutat în `.negatives-orphans/<generație>/` |
| corpus complet, un WAV șters | nerescris; numai raportat (`existing_files_missing_on_disk`); 2 fișiere pentru 3 rânduri | rescris din sursă (`rows_dropped: missing_audio`, `rewritten_from_source: 1`); ca un import curat |
| corpus complet, un WAV modificat | **nedetectat** (conținutul greșit rămâne) | detectat prin sha256 (`audio_hash_mismatch`) și rescris; ca un import curat |
| WAV lipsă a cărui sursă a dispărut | — | refuzat explicit (`NegativeImportError: … cannot be written again`), nu omis în tăcere |

**ST-24, licențele FSD50K.** Unsprezece clipuri sintetice: 1 `by-nc/3.0`, 2 `by-nc/4.0`, 3 `by-nc-nd/3.0`, 4 `by-nc-sa/3.0`, 5 `by-nc-nd/4.0/legalcode`, 6 `by-nc-sa/4.0`, 7 fără câmp de licență, 8 câmp gol, 9 `example.org`, 10 `by-nc-xx/3.0` (familie inexistentă), 11 `by-nc/2.5`.

| Regula `--accept-license` | Cod vechi | Cod nou |
|---|---|---|
| `CC-BY-NC` | importă 1, 2, 3, 4, 5, 6, 10, 11, toate etichetate „CC-BY-NC” (ND, SA și familia inexistentă incluse); 7 și 8 → `license_not_accepted:unknown`; 9 → `license_not_accepted:http://example.org/licence/x` | importă **1 (CC-BY-NC-3.0), 2 (CC-BY-NC-4.0), 11 (CC-BY-NC-2.5)**; 3, 4, 5, 6 → `license_not_accepted:CC-BY-NC-ND-3.0`, `…-SA-3.0`, `…-ND-4.0`, `…-SA-4.0`; 7, 8 → `missing_license` (2); 9, 10 → `unknown_license` (2, cu URL-ul) |
| `CC-BY-NC-3.0` | `NegativeImportError` (regula nerecunoscută) | numai 1 |
| `CC BY-NC 4.0` | `NegativeImportError` | numai 2 |
| `CC-BY-NC-ND` | `NegativeImportError` | 3 și 5 (CC-BY-NC-ND-3.0, CC-BY-NC-ND-4.0) |
| `CC-BY-NC-SA-4.0` | `NegativeImportError` | numai 6 |
| `CC0,CC-BY` | niciun import; toate cele 8 clipuri NC etichetate „CC-BY-NC” | niciun import; fiecare clip exclus cu identificatorul lui exact |

* **Regula implementată.**
  * **Nume (ST-18).** Numele de bază rămâne `<format>/<categorie>/<nume normalizat>[_<eșantion>].wav`. Când două surse distincte, din importul curent sau din corpusul păstrat, au același nume de bază, fiecare primește sufixul `-<primele 12 caractere hex din sha256(calea relativă NFC)>`. Numele deja publicate și necontestate nu se schimbă. Dacă un nume ar fi folosit de două ori, importul se oprește (`_names`).
  * **Inspecția corpusului existent (ST-18).** La `--update`, fiecare rând CSV este păstrat numai dacă are un fișier propriu (nu împărțit cu altă sursă), nu este duplicat, fișierul există și, dacă manifestul are hashuri, sha256 coincide (`_inspect`). Rândurile scoase sunt scrise din nou din sursă; dacă sursa nu mai poate da acel fișier, importul este refuzat. TXT este derivat din CSV, deci un rând TXT fără CSV (sau invers) nu mai poate rămâne.
  * **Publicarea pe generație (ST-18).** WAV-urile noi și cele patru fișiere de metadate (`transcript.csv`, `transcript.txt`, `negatives-import.json`, `negatives-report.json`) sunt scrise întâi în `.negatives-staging/`. Apoi `COMMIT.json` (generația, lista audio, fișierele de pus în carantină) este scris atomic, iar publicarea mută fișierele cu `os.replace` (`_publish`, idempotentă). La pornire, `_recover` aruncă o pregătire fără `COMMIT.json` și termină una cu `COMMIT.json`. Fișierele de pe disc care nu mai aparțin colecției sunt mutate în `.negatives-orphans/<generație>/`, nu șterse.
  * **Manifestul v3 și verificarea.** `negatives-import.json` reține `files: {nume: sha256}`. După publicare, `verify_negatives` verifică: nicio publicare în curs, nume și surse unice, TXT derivat din CSV, manifestul egal cu rândurile, fiecare WAV prezent și listat; cu `hashes=True`, și sha256. O inconsistență după publicare oprește importul (`RuntimeError`).
  * **Licența (ST-24).** URL-ul Creative Commons este analizat complet (`_CC_URL`): tipul (`licenses` / `publicdomain`), elementul exact al familiei (`CC_FAMILIES`: BY, BY-SA, BY-ND, BY-NC, BY-NC-SA, BY-NC-ND, Sampling+, NC-Sampling+, Sampling, CC0), versiunea și jurisdicția. Identificatorul este `<familie>-<versiune>[-<JURISDICȚIE>]`, de exemplu `CC-BY-NC-3.0`. O regulă acceptă fie exact acel identificator, fie exact familia (orice versiune); familia este aleasă după cel mai lung prefix, deci `CC-BY-NC` nu acoperă `CC-BY-NC-ND`. O regulă care nu numește nicio licență cunoscută este refuzată. Licența lipsă (`missing_license`) și URL-ul necunoscut (`unknown_license`, cu URL-ul în exemple) sunt raportate separat.
* **Modificări.**
  * `phonolab/negatives.py`:
    * noi: `CC_FAMILIES`, `_CC_URL`, `LICENSE_RULE`, `_license_id`, `_license_token`, `_accepted_license`, `_atomic_text`, `_sha256`, `STAGING`, `COMMIT`, `ORPHANS`, `METADATA_FILES`, `MANIFEST_VERSION`, `NAMING_RULE`, `_checkpoint`, `_key`, `_base`, `_txt_row`, `_recover`, `_publish`, `_read_rows`, `_inspect`, `_names`, `verify_negatives`;
    * modificate: `_fsd50k` (licența exactă, motive separate), `import_negatives` (recuperare, inspecție, pregătire, COMMIT, publicare, verificare; aceeași semnătură), `_check_update` (o partiție diferită se verifică numai pentru fișierele cu rând TXT; un rând TXT lipsă este refăcut), docstring-ul modulului;
    * eliminate: `_LICENSE_URLS`, `_license_name`.
  * `phonolab/cli.py`: textul `--accept-license`; comanda `negatives` tipărește și `recovery`, `rewritten_from_source`, `verification`.
  * `tests/test_stage_b.py`: testul FSD50K așteaptă acum identificatorul exact (`license_not_accepted:CC-BY-NC-3.0`, `CC-BY-3.0`). Criteriul (clipul NC refuzat de regula `CC0,CC-BY`, clipul CC-BY acceptat, rolurile pe grup de uploader) nu s-a schimbat; s-a schimbat numai eticheta, care este acum exactă.
  * `tests/test_remediere_l09.py`: 18 teste sintetice, nou. `tests/test_probleme_deschise.py`: cazul de regresie N-5 (strict xfail) și controlul PCM, nou.
  * `docs/ETAPA-B.md` (celula de licență FSD50K) și `docs/REMEDIERE-B.md` („După L09”).
* **Consecințe de comportament (intenționate):**
  * numele fără coliziune nu se schimbă; numele cu coliziune primesc sufixul de hash;
  * `negatives-import.json` trece la versiunea 3 (cu `files`). Un manifest v2 este acceptat la `--update`; hashurile lipsă sunt raportate (`hashes_without_reference`) și completate la publicare;
  * o regulă `CC-BY-NC` nu mai importă ND sau SA; coloana `license` conține identificatorul exact (cu versiunea), nu familia;
  * o regulă cu versiune sau scrisă cu spații (`CC BY-NC 4.0`) este acum recunoscută;
  * un WAV lipsă sau modificat este rescris; o sursă care nu-l mai poate da produce refuz explicit.
* **Cerințe.** R14: nume injective, manifest verificat în ambele direcții (TXT ↔ CSV ↔ WAV, cu sha256), publicare pe generație recuperabilă, licență cu familie și versiune exacte. Nicio cerință nu devine INTEGRALĂ (R14 are și alte ID-uri deschise în loturile ulterioare). Etapele C și D rămân neaprobate.
* **Verificare statică.**
  * `py_compile` curat pe Python 3.13.18 și 3.10.20; `pyflakes` curat pe `negatives.py`, `cli.py` și pe cele două fișiere de test.
  * `_LICENSE_URLS` și `_license_name` nu mai au apelanți (căutare în `phonolab/` și `tests/`).
  * Constrângerile generale sunt respectate: nicio caracteristică acustică nouă, niciun prag nou, nicio rețea neuronală. Codul atinge numai importul negativelor (CPU, fișiere), nu calea CUDA.
* **Comenzile de test** (din `phonolab-v2/`; originea modulelor este tipărită de un plugin pytest temporar, care include acum `negatives`):
  * `python -m pytest tests/test_remediere_l09.py tests/test_probleme_deschise.py -q -rxX -p no:cacheprovider` (Python 3.13; Python 3.10.20 cu `PYTHONPATH=.:tests`);
  * pe codul vechi: aceleași fișiere copiate temporar într-un worktree la `b5a2e8d`, cu Python 3.10.20;
  * L01–L09: `python -m pytest tests/test_remediere_l01.py … tests/test_remediere_l09.py tests/test_probleme_deschise.py -q -rxX -p no:cacheprovider`, cu ambele interpretoare;
  * regresia: `test_dataset`, `test_integrity`, `test_stage_b`, `test_stage_b_fixes`, `test_research_audit` (suitele care folosesc `negatives`, încărcătorul datasetului și CLI-ul etapei B), pe codul nou și pe worktree-ul `b5a2e8d`, cu **același interpret** (Python 3.10.20, `PYTHONPATH=.`), fiecare din propriul arbore.
* **Rezultate efective.**
  * **Înainte de corecție** (`b5a2e8d`, Python 3.10.20; `phonolab` și `phonolab.negatives` importate din worktree-ul vechi, verificat): **16 eșuate, 2 trecute** din cele 18 L09.
    * ST-18 (10 eșuate): coliziunea, în ambele variante (`3 == 3 and 2 == 3`: 3 rânduri, 2 fișiere); coliziunea veche nereparată la `--update`; cele 4 teste de întrerupere (cu coliziune: importul curat de referință este deja greșit; fără coliziune: codul vechi nu apelează `rmtree`, deci acel punct nu există, `DID NOT RAISE`; în demonstrație, reluarea după `replace#2` este refuzată); importul întrerupt de codul vechi (`--update needs … negatives-import.json`); WAV-ul lipsă nerescris; WAV-ul modificat nedetectat.
    * ST-24 (6 eșuate): regula `CC-BY-NC` importă ND și SA; cele 4 reguli exacte dau `NegativeImportError`; `_license_id` nu există.
    * Trec cele 2 controale: numele fără coliziune nu se schimbă; sursa dispărută este refuzată (și codul vechi refuză, cu alt motiv).
    * `tests/test_probleme_deschise.py` pe același cod: controlul PCM trece, cazul N-5 este `xfailed` (comportamentul descris de N-5 există și înainte de L09).
  * **După corecție:** **18/18 L09 trecute** pe Python 3.13.18 și pe Python 3.10.20; `test_probleme_deschise`: 1 trecut, 1 `xfailed` (N-5, strict), pe ambele. Modulele sunt importate din arborele curent (verificat).
* **Testele L01–L09:** **122 trecute, 1 xfailed** pe Python 3.13.18 (99 s) și pe Python 3.10.20 (115 s): cele **103** teste L01–L08, cele 18 L09, controlul PCM și cazul N-5 (`xfailed`, strict). Modulele (`phonolab`, `dataset`, `speakers`, `stage_d`, `cli`, `dataset_audit`, `context`, `audio_fingerprint`, `negatives`) sunt importate din arborele curent (verificat).
* **Regresia:** cod nou și bază (`b5a2e8d`), ambele pe Python 3.10.20: **72 trecute, 1 sărit** pe ambele; niciun eșec.
  * Pe bază rulează fișierul `test_stage_b.py` vechi. Fișierul nou rulat pe codul vechi eșuează exact pe testul FSD50K adaptat (`license_not_accepted:CC-BY-NC` în loc de `…CC-BY-NC-3.0`), 19 trecute: diferența este eticheta exactă a licenței, nu criteriul.
* **Ce demonstrează fiecare caz, pe scurt.**
  * **ST-18.** Pe codul vechi, două surse cu același nume normalizat dădeau un singur fișier, iar conținutul uneia se pierdea fără nicio eroare. O întrerupere între TXT și CSV lăsa un corpus care nu mai putea fi reluat, iar un WAV lipsă sau schimbat rămânea așa. După corecție, ambele identități și ambele conținuturi sunt păstrate, iar orice punct de întrerupere, urmat sau nu de pierderea unui WAV, se recuperează la aceeași colecție ca un import curat; o a doua reluare nu mai schimbă nimic.
  * **ST-24.** Pe codul vechi, aprobarea pentru NC acoperea ND și SA, iar versiunea nu era citită. După corecție, NC, NC-ND și NC-SA sunt distincte, versiunea este păstrată și poate fi cerută, iar licența lipsă și cea necunoscută sunt raportate separat.
* **Limite rămase (rezultate negative incluse):**
  * **Cost.** Fiecare `--update` citește și calculează sha256 pentru toate WAV-urile existente. Pe corpusuri mari, reluarea este proporțională cu volumul audio, nu cu numărul de fișiere noi.
  * **Încărcătorul datasetului nu vede o publicare în curs.** `load_dataset` nu verifică `.negatives-staging/`. Între o întrerupere și reluarea importului, corpusul poate fi încărcat în starea veche; `verify_negatives` raportează `publication_pending`, dar nu este apelat de încărcător.
  * **Coliziunea apărută incremental.** Dacă `a b.wav` a fost importat singur (nume fără sufix) și `a_b.wav` apare la un `--update`, numele vechi rămâne, iar cel nou primește sufix. Ambele identități sunt păstrate, dar numele diferă de cele ale unui import curat cu ambele surse.
  * **Familia fără versiune.** Regula `CC-BY-NC` acceptă orice versiune a exact acestei familii (2.5, 3.0, 4.0); versiunea rămâne în identificator, iar o regulă cu versiune o restrânge. Comportamentul este păstrat pentru compatibilitate.
  * **Numai FSD50K are licențe pe clip analizate din URL.** MUSAN folosește textul din fișierul `LICENSE` al fiecărui director, iar formatul „folder” coloana `license` sau textul dat la import (`--license`); acestea sunt păstrate ca text, fără identificator CC normalizat.
  * Datele reale nu au fost importate sau reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST reale.
* **Experiment sau hardware:** NU NECESITĂ.

### L08b · N-5 (în afara celor 156) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11, separat și înaintea L10, pornind de la `cad5c2c`. L08b nu primește ID canonic. Cele 56 de loturi principale și cele 156 de ID-uri rămân neschimbate; rândul L08b din plan nu intră în numărătoare.
* **Commitul codului:** `678a367`. Registrul a fost actualizat în commitul următor.
* **Ce s-a corectat.** S-a corectat concluzia trasă dintr-o potrivire, nu detecția.
  * Pragurile de detecție sunt neschimbate: `max_ber` 0,2, `min_overlap_seconds` 0,08 s, bugetul implicit de 50 de alinieri.
  * `phonolab/audio_fingerprint.py` nu este modificat.
  * Rezultatul nu depinde deci de o ajustare pe cele 200 de voci deja analizate.

#### Regula implementată

Regula se numește `EVIDENCE_RULE` și este exportată în JSON și în Markdown.

* **Copie PCM exactă (`exact_pcm_copy`)** = hash PCM identic al înregistrărilor întregi.
  * Este **dovadă**: dă NOT_INDEPENDENT, inclusiv când analiza acustică a copiei este neconcludentă.
* **Candidat de suprapunere acustică (`unconfirmed_acoustic_candidate`)** = o regiune aproximativă: BER ≤ `max_ber` pe ferestre de `min_overlap_seconds`.
  * Este păstrat cu pozițiile în ambele înregistrări și cu BER.
  * Face nivelul `content` UNVERIFIED, cu motivul `unconfirmed_acoustic_candidates`. Nu dă NOT_INDEPENDENT.
  * Nu este numit „același conținut audio”.
* **Nivelul `content`:**
  * `proved` (fostul `found`) numără numai înregistrările a căror regiune este confirmată de un hash PCM identic.
  * O înregistrare este **comparată** numai dacă căutarea ei a fost completă și concludentă. Înainte, o înregistrare cu o potrivire era numărată comparată chiar cu căutarea incompletă sau neconcludentă.
* **Motive noi de UNVERIFIED:**
  * `incomplete_search`. Fiecare exemplu poartă `stop_reason: "alignment_budget_reached"`, `verified` din `candidates`; totalurile sunt `alignments_verified` și `alignment_candidates`.
  * `inconclusive_search`.
  * `unconfirmed_acoustic_candidates`.
* **Verdictul total (`_overall`):**
  * NOT_INDEPENDENT dacă o metodă are dovadă;
  * altfel UNVERIFIED dacă o metodă rămâne neverificată;
  * altfel INDEPENDENT.
* **Concluzia în cuvinte (`conclusion`)** are câmpurile `statement`, `proved_by`, `unverified_because`, `verified_methods` și `population`.
* **Verdict nou în corpus: `leakage.audio_across_splits`.**
  * Are nivelurile `pcm` și `content`, concluzia, metodele, populația pe partiții și `records_moved_by_loader`.
  * Compară **partițiile declarate** (TXT / CSV), nu pe cele atribuite. Încărcătorul nestrict mută copiile PCM într-o singură partiție („Assigned the entire group to …”). Pe partițiile atribuite, copia dintre TRAIN și TEST ar fi dispărut din comparație.
  * Contoarele vechi din `leakage` (persoane, surse, `pcm_duplicates_in_several_splits`) rămân pe partițiile atribuite. Ele poartă acum eticheta `counts_basis`, iar în `.md` apare „după repartizarea încărcătorului (partiții atribuite, nu cele declarate; …)”.
* **`previous_use`:**
  * fiecare potrivire are `same_pcm` și `evidence`;
  * fiecare comparație are `conclusion`, cu populația `scope`, `records_in_scope`, `speech_records_in_scope`, `previous_records`;
  * nivelul total are `conclusion` (text) și `evidence_rule`.
* **Markdown:**
  * dispar „Același conținut audio în partiții diferite” și „Conținut comun:”;
  * apar „Copie PCM exactă (dovadă)” și „Candidat acustic neconfirmat (de investigat, nu este dovadă de conținut comun)”;
  * secțiune nouă „## Audio între partițiile corpusului”, cu tabelul metodelor.
* **CLI:**
  * `dataset-audit` afișează `audio_across_splits` și `previous_use.conclusion`;
  * textele de ajutor ale opțiunilor `--min-overlap-seconds` și `--max-ber` spun că 0,08 s este întinderea ferestrei și că un candidat nu este dovadă.

#### Cazul minim N-5: verdictul vechi și cel nou

Același WAV pentru fiecare versiune (o voce TEST `t100` și o voce folosită anterior `u094`, fără niciun eșantion comun), Python 3.10.20.

| Nivel | `b1e0e35` (înainte de L08) | `cad5c2c` (după L08, înainte de L08b) | `678a367` (L08b) |
|---|---|---|---|
| **Pereche** t100 ↔ u094 | negăsită | [0,144; 0,254] s ↔ [0,104; 0,214] s, 0,11 s, BER 0,1611, tratată ca suprapunere („Conținut comun:”) | aceeași regiune, aceleași poziții și BER; `evidence: unconfirmed_acoustic_candidate`, `same_pcm` fals; „Candidat acustic neconfirmat (de investigat, …)” |
| **Metoda PCM** (utilizare anterioară) | INDEPENDENT | INDEPENDENT | INDEPENDENT |
| **Metoda conținut audio** (utilizare anterioară) | INDEPENDENT | **NOT_INDEPENDENT** | **UNVERIFIED** (`unconfirmed_acoustic_candidates`) |
| **Metodele înregistrare-sursă și persoane** | INDEPENDENT | INDEPENDENT | INDEPENDENT |
| **Corpus față de utilizarea anterioară** (`previous_use.state`) | INDEPENDENT (`test_independent_of_previous` adevărat) | **NOT_INDEPENDENT** | **UNVERIFIED** („independența rămâne neverificată — conținut audio: candidați acustici neconfirmați (nu sunt dovadă).”) |
| **În corpus** (u094 TRAIN, t100 TEST) | fără verdict; 0 perechi, „Același conținut audio … 0 perechi” | fără verdict; perechea listată sub „Același conținut audio în partiții diferite” | `audio_across_splits` **UNVERIFIED** (PCM INDEPENDENT, conținut UNVERIFIED); perechea apare ca un candidat |

#### Cele patru situații cerute

Toate sunt verificate în raportul întors și în fișierele exportate `dataset-audit.json` și `dataset-audit.md`, prin `tests/test_remediere_l08b.py`. Coloana „înainte” este proba JSON pe `cad5c2c`, cu aceleași date.

| Situație | Unde | Înainte (`cad5c2c`) | După (L08b) |
|---|---|---|---|
| **1. Copie PCM exactă** (voce și semnal staționar) | în corpus | fără verdict; 0 perechi de conținut, „comparate 2 din 2”, `pcm_duplicates_in_several_splits` 0 (copia mutată de încărcător) | **NOT_INDEPENDENT**: PCM `proved` 2, exemplul `[t, u]` / `[test, train]`, `records_moved_by_loader` 1; conținut UNVERIFIED (`inconclusive_search`, perechea neconcludentă păstrată) |
| | utilizare anterioară | NOT_INDEPENDENT (PCM); conținut UNVERIFIED (`records_not_compared`) | **NOT_INDEPENDENT** (PCM, 1 înregistrare); conținut UNVERIFIED (`records_not_compared`, `inconclusive_search`), `inconclusive_records` `[0/t100.wav]` |
| **2. Numai un candidat acustic** | în corpus | fără verdict; perechea scrisă „același conținut audio” | **UNVERIFIED**; PCM INDEPENDENT; conținut `proved` 0; candidatul t100 [test] ↔ u094 [train] cu poziții și BER; concluzia „independența rămâne neverificată” |
| | utilizare anterioară | **NOT_INDEPENDENT** | **UNVERIFIED** (cazul N-5 de mai sus) |
| **3. Căutare incompletă, fără dovadă** | în corpus (6 voci apropiate, `max_alignments` 2) | fără verdict; `complete` fals, 2 căutări incomplete | **UNVERIFIED**; conținut eligibile / comparate / neverificate 6 / 4 / 2; alinieri verificate 8 din 10 candidate; `stop_reason` `alignment_budget_reached`; motive `records_not_compared`, `incomplete_search` |
| | utilizare anterioară (`max_alignments` 1) | UNVERIFIED (`records_not_compared`) | **UNVERIFIED**; 3 / 1 / 2; alinieri 2 din 4; același `stop_reason`; motive `records_not_compared`, `incomplete_search` |
| **4. Control fără suprapunere, complet** | în corpus (aceleași 6 voci, buget implicit) | fără verdict; 0 perechi, căutare completă | **INDEPENDENT** conform protocolului; `verified_methods` `[pcm, content]`; populația: 6 înregistrări, `per_split` {train 2, val 2, test 2}; textul numește metodele și limita metodei de conținut |
| | utilizare anterioară | INDEPENDENT | **INDEPENDENT**; metodele PCM, conținut, înregistrare-sursă, persoane; populația `{scope, records_in_scope, speech_records_in_scope, previous_records}` |

* **ST-26 păstrat.** Fragmentul comun de 0,3 s inserat în două înregistrări de 2 s este localizat în continuare în ambele: aproximativ 0,5–0,8 s și 1,2–1,5 s, cu poziții și BER.
  * Ca hash-uri PCM diferite, este acum un candidat neconfirmat: ambele verdicte sunt UNVERIFIED.
  * Testul: `test_st26_shared_fragment_is_still_localised_as_a_candidate`, plus testul L08 adaptat.

#### Testul de stres, reauditat cu codul nou

Sunt reauditate aceleași corpusuri L08 (200 de voci sintetice fără conținut comun), Python 3.10.20.

* **Detecția este neschimbată.**
  * În corpus: 663 → 663 de perechi, aceleași exemple. Comparate 28, căutări incomplete 172, neconcludente 20, identic.
  * La utilizarea anterioară: 21 → 21 de înregistrări cu regiuni, aceleași potriviri; 20 de căutări incomplete.
* **Concluzia s-a schimbat.**
  * În corpus: fără verdict → **UNVERIFIED** (PCM INDEPENDENT 200/200; conținut UNVERIFIED). Toate cele 663 de perechi sunt candidați; 0 copii PCM.
  * La utilizarea anterioară: NOT_INDEPENDENT → **UNVERIFIED**.
  * „Comparate” la conținut: **99 → 80**, prin noua contabilitate: o înregistrare cu potrivire, dar cu căutarea incompletă sau neconcludentă, nu mai este numărată comparată.

#### Modificări (fișier: funcție)

* `phonolab/dataset_audit.py`:
  * `_level`: argumentele `candidates`, `incomplete`, `inconclusive`, cheia `proved` și cele trei motive noi.
  * Funcții și constante noi: `EXACT_PCM`, `ACOUSTIC_CANDIDATE`, `EVIDENCE_RULE`, `REASON_TEXT`, `LEVEL_NAMES`, `METHODS`, `_overall`, `_conclusion`, `_declared_split`, `SPLIT_BASIS`, `_audio_across_splits`.
  * `_content_leakage`:
    * partiții declarate;
    * `evidence` pe pereche;
    * căutări incomplete ca dicționare `{record, candidates, verified, stop_reason}`;
    * cheile `exact_pcm_pairs`, `unconfirmed_candidate_pairs`, `records_confirmed_by_pcm`, `records_with_unconfirmed_candidates`, `inconclusive_records` (număr), `alignments_verified`, `alignment_candidates`, `evidence_rule`, `split_basis`.
  * `_previous_use`: dovada pe potrivire, contabilitatea „comparat” și `conclusion`.
  * `_leakage`: `counts_basis`.
  * Markdown: `_levels_table`, `_hit_line`, `_search_lines`, `_splits_markdown`, `_previous_markdown`.
* `phonolab/cli.py`: ieșirea `dataset-audit` și textele de ajutor de mai sus.
* `docs/REMEDIERE-B.md`, `docs/ETAPA-B.md`: regula dovezilor și consecințele.
* `tests/test_remediere_l08b.py`: 10 teste sintetice, nou.
* `tests/test_probleme_deschise.py`: s-a eliminat marcajul `xfail(strict=True)` de pe cazul N-5. **Aserțiunile sunt aceleași.**

#### Teste vechi adaptate

Sunt schimbate numai aserțiunile de stare. Localizarea, pozițiile, BER-ul, suprapunerea și mulțimile găsite sunt verificate la fel.

* **`tests/test_remediere_l08.py`:**
  * Bugetul atins cu suprapunere: `content` UNVERIFIED, motiv `unconfirmed_acoustic_candidates`, potrivirea este un candidat. Înainte era NOT_INDEPENDENT.
  * Coduri la un bit: UNVERIFIED, `records_with_unconfirmed_candidates` 1.
  * Fragmentul intern ST-26:
    * perechea este candidat, cu `same_pcm` fals;
    * în corpus și față de corpusul folosit: UNVERIFIED;
    * `.md` conține linia „Candidat acustic neconfirmat …” și nu conține „Conținut comun:” sau „Același conținut audio”.
* **`tests/test_stage_b_fixes.py`:**
  * Conversie și decupaje suprapuse: `content` UNVERIFIED cu motiv. Mulțimea găsită, suprapunerea și BER sunt aceleași. `previous_use` UNVERIFIED, `test_independent_of_previous` fals.
  * Conversie MP3 a unui audio folosit: UNVERIFIED, `records_with_unconfirmed_candidates` 1, aceeași înregistrare anterioară.

#### Verificare

* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20;
  * `pyflakes` nu raportează nimic pentru fișierele modificate;
  * modulele sunt importate din arborele curent (verificat cu pluginul de origine).
* **Înainte de corecție.** Pe `cad5c2c`, Python 3.10.20, cu testele noi copiate în worktree: **16 eșuate, 45 trecute** din L08b, N-5, cele 3 teste L08 adaptate și cele 2 `stage_b_fixes` adaptate (în fișierele lor).
  * Toate cele 10 teste L08b eșuează:
    * 9 la exportul `.md`, pentru că secțiunea „Audio între partițiile corpusului” nu există;
    * ST-26: `KeyError: 'evidence'`.
    * Diferența de verdict pe date este arătată separat, de proba JSON din tabelul situațiilor.
  * N-5: `assert 'NOT_INDEPENDENT' != 'NOT_INDEPENDENT'`.
  * Cele 3 teste L08 și cele 2 `stage_b_fixes` adaptate dau NOT_INDEPENDENT în loc de UNVERIFIED, sau `KeyError: 'evidence'`.
* **După corecție:**
  * **Testele L01–L09, L08b și N-5: 133 trecute, 0 xfail**, pe Python 3.13.18 (100 s) și pe Python 3.10.20 (121 s). Componența: 103 L01–L08, 10 L08b, 18 L09, 2 în `test_probleme_deschise`.
  * N-5 trece normal, cu aceleași aserțiuni.
* **Regresie:** cod nou și bază `cad5c2c`, ambele pe Python 3.10.20, pe suitele `test_dataset`, `test_integrity`, `test_stage_b`, `test_stage_b_fixes`, `test_research_audit`.
  * Pe ambele: **72 trecute, 1 sărit**, aceeași mulțime de eșecuri (vidă).
  * Pe bază rulează fișierele vechi; fișierele adaptate au fost rulate separat, mai sus.

#### Consecințe

* O conversie (de exemplu MP3) sau un decupaj suprapus al unui audio folosit nu mai dă NOT_INDEPENDENT, ci **UNVERIFIED**, cu candidatul, pozițiile și BER, până la o confirmare definită separat.
* Un corpus cu candidați nu este certificat independent. `test_independent_of_previous` rămâne fals.
* Numărătorile se schimbă în trei locuri:
  * „comparate” la conținut (99 → 80 în testul de stres);
  * `inconclusive_records` din `content_overlaps_across_splits` este acum un număr;
  * exemplele de căutare incompletă sunt dicționare.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Nu există un criteriu de confirmare acustică.** O conversie reală a aceluiași audio și o potrivire întâmplătoare dau aceeași stare, UNVERIFIED. Un criteriu de confirmare trebuie definit și calibrat separat, fără VALIDATION sau TEST și fără ajustarea pragurilor actuale după testul de stres.
* **Un fragment exact comun este numai un candidat.** Exemplul este fragmentul ST-26, copiat eșantion cu eșantion în două înregistrări cu hash-uri diferite. Dovada PCM este la nivelul înregistrării întregi; un hash PCM pe regiune nu există.
* **Copia exactă a unui semnal staționar rămâne neconcludentă la nivelul conținut.** Verdictul total este corect (NOT_INDEPENDENT, prin PCM), dar nivelul `content` rămâne UNVERIFIED.
* **Verdictul din corpus acoperă numai audio (PCM și conținut).** Persoanele și sursele între partiții sunt raportate separat, pe partițiile atribuite (`counts_basis`), și nu intră în `audio_across_splits`.
* **Un corpus cu o singură partiție declarată este INDEPENDENT trivial**, fără perechi de comparat. Populația o spune explicit: „o singură partiție declarată: nu există perechi de înregistrări între partiții”.
* Nu s-a rulat nimic pe date reale (TRAIN, VALIDATION sau TEST).

* **Experiment sau hardware:** NU NECESITĂ.

### L10 · ST-19 (MEDIUM), ST-22 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Pornește de la registrul `9c87a86` și de la codul `678a367`.
* **Commitul codului:** `f0c0a86`. Registrul a fost actualizat în commitul următor.
* **Constatările, confirmate prin rulare** pe `678a367`, Python 3.10.20, cu date sintetice (aceleași corpusuri ca testele L10):
  * **ST-19.** Unitatea `samples` era declarată, dar scara temporală se pierdea: `_time_unit` dădea `scale = None`, iar timpii nu erau calculați.
    * Corpusul de test: două înregistrări, una la 16 kHz și una la 44,1 kHz. În fiecare, același fragment de 0,1 s apare la 1 s și la 2 s, iar `segments_info` declară a doua apariție (32 000–33 600 și 88 200–92 610 de eșantioane).
    * Rezultatul exportat: `1.wav` este „verificat” la **1,000 s**, adică prima apariție, deși poziția declarată este 2 s. `2.wav` iese la 2,000 s numai întâmplător, prin reeșantionare.
    * `corpus-links.csv` nu avea niciun interval.
    * Pentru rândul care numește o înregistrare inexistentă (`rec_lipsa`) nu apărea niciun motiv.
    * În modul automat, cu coloanele `start_sample` / `end_sample`, rezultatul era `sample_units_without_rate`.
    * La egalitate (început 0, sfârșit 20, segment de 20 ms), raportul spunea `unit: s`, `verified_by_audio`, deși 20 s este imposibil. Unitatea era aleasă după ordinea candidaților.
    * Cu rânduri contradictorii, raportul spunea `ms`, verificat pe 3 din 3 rânduri. Se verifica numai începutul, iar al treilea rând dădea 2 s pentru un segment de 0,125 s.
  * **ST-22.** `re.sub(r"\[\s*\d*\s*\]", " ", …)` se aplica pe tot textul, inclusiv în interiorul ghilimelelor.
    * Fișierul de test are `[1]` ca indice structural și eticheta `"a[1]"`, iar `a` și `a[1]` apar pe intervale diferite.
    * Pe codul vechi:
      * `a[1]` devine `a`, `[]` devine gol, iar `e [ 2 ]` devine `e`;
      * numele de tier `words[1]` și `phones[2]` devin `words ` și `phones `;
      * același rezultat în formatul lung și în cel scurt.
    * Până la export:
      * cu audio, `2.wav`, etichetat `a[1]`, primește `textgrid_label = a` și nota `label_differs_from_textgrid`;
      * fără audio, catalogul TextGrid contopește `a` și `a[1]` (aceeași cheie, `("a", 100 ms)`), deci niciun segment nu este legat (`recording_by_evidence` gol).

#### Remedierea

* **ST-19** (`phonolab/corpus_links.py`, `phonolab/speakers.py`):
  * **Rata fiecărei surse.** `samples` nu mai are o scară globală (`per_source_rate`). Fiecare rând este citit la rata propriei înregistrări-sursă.
    * Rata este citită din fișier: antetul WAV sau raportul decodorului, prin `_ClipCache.native_rate` (nou).
    * Funcția este `_rate_of` (nouă). Ratele folosite apar în `time_unit.source_rates`.
  * **Rată nedeterminabilă.** Rândul rămâne fără timp; nicio rată nu este presupusă.
    * Motivul este păstrat în `time_unit.rate_unknown`: `recording_not_found`, `recording_unreadable: …` sau `invalid_rate`.
    * Rândul primește `time_unknown_reason`: `sample_rate_unknown:<motiv>` sau `sample_rate_unknown:no_recording_named`.
    * Numărătoarea este în `time_unit.segments_without_time`.
  * **Modul automat (`_time_unit`).** Candidații sunt `s`, `ms` și `samples` (cu rata sursei).
    * O unitate explică un rând eșantionat numai dacă audio este găsit la începutul declarat și durata declarată se potrivește cu segmentul. Ambele condiții folosesc aceeași toleranță ca înainte, `tolerance_seconds` (0,05 s); nu s-a adăugat niciun prag nou. Verificarea duratei este nouă: înainte se verifica numai începutul.
    * La egalitate, rezultatul este `ambiguous`, cu `tied_units`.
    * Dacă unitatea majoritară lasă rânduri explicate numai de alta, rezultatul este `conflicting`, cu `rows_not_explained_by_majority`.
    * Ambele stări rămân fără timpi și apar pe rând ca `time_unit_ambiguous` / `time_unit_conflicting`.
    * Voturile sunt raportate (`votes`).
    * Fallback-ul după numele coloanelor dă acum `samples` cu rata sursei (`how: column_name`).
  * **Export.** `corpus-links.csv` are coloanele noi:
    * `declared_start_seconds` și `declared_end_seconds`;
    * `time_basis`: `s`, `ms` sau `samples@<rată>`;
    * `time_unknown_reason`;
    * `position_basis`: `declared_time`, `whole_recording_search`, `audio_search_all_recordings` sau `textgrid_interval`.
* **ST-22** (`phonolab/corpus_links.py`: `_TOKEN`, `parse_textgrid`):
  * Un șir între ghilimele este consumat întreg înaintea oricărei alte alternative. Un indice `[n]` este recunoscut și sărit numai în afara șirurilor. `re.sub` pe tot textul a fost eliminat.
  * Eliminarea spațiilor de la capetele etichetei (`strip()`) este păstrată, ca înainte.
* `docs/REMEDIERE-B.md`: paragraful „După L10”.
* `tests/test_remediere_l10.py`: 13 teste sintetice, nou.

#### Rezultatul pe codul corectat

Python 3.10.20, aceleași corpusuri, rulate pe ambele versiuni ale codului.

| Caz | `678a367` (vechi) | `f0c0a86` (corectat) |
|---|---|---|
| `1.wav`: 1 600 de eșantioane la 16 kHz (32 000–33 600) | `offset_seconds` 1,000 (prima apariție); fără interval | interval **2,000–2,100 s**, `time_basis` `samples@16000`, `position_basis` `declared_time`, `offset_seconds` 2,000, verificat |
| `2.wav`: 4 410 eșantioane la 44,1 kHz (88 200–92 610) | 2,000 (întâmplător); fără interval | interval **2,000–2,100 s**, `samples@44100`, `declared_time`, 2,000, verificat |
| `3.wav` → `rec_lipsa` (rata nu poate fi determinată) | nimic | fără interval; `time_unknown_reason` `sample_rate_unknown:recording_not_found`; `rate_unknown` `{rec_lipsa: recording_not_found}` |
| auto, `start_sample` / `end_sample` | `sample_units_without_rate` | `samples`, `verified_by_audio`, voturi `{samples: 2}`, `source_rates` `{rec16: 16000, rec44: 44100}`; aceleași intervale |
| auto, egalitate (început 0, sfârșit 20, segment de 20 ms) | `s`, `verified_by_audio` | `ambiguous`, `tied_units` `[ms, samples]`, fără timp; poziția din căutarea în toată înregistrarea, marcată ca atare |
| auto, rânduri contradictorii (2 numai ms, 1 numai eșantioane) | `ms`, verificat 3/3 | `conflicting`, majoritatea `ms`, `rows_not_explained_by_majority` `[3.wav]`, fără timpi |
| TextGrid, format lung și scurt | `a`, `a`, gol, `e`; tier-uri `words ` / `phones ` | `a`, `a[1]`, `[]`, `e [ 2 ]`; tier-uri `words[1]` / `phones[2]` |
| export, cu audio | `2.wav` `textgrid_label` `a`, `label_differs_from_textgrid` 1 | `2.wav` `textgrid_label` **`a[1]`**, 0 diferențe |
| export, numai TextGrid | 0 segmente legate (`a` și `a[1]` contopite) | 2 segmente legate prin `textgrid_interval`, la 0,1 s și 0,3 s, cu `a` și `a[1]` |

* **Secundele și milisecundele își păstrează rezultatele.**
  * Controalele: `s` și `ms`, declarate și în modul automat, pe aceleași două rate.
  * Comparația este mecanică, coloană cu coloană: toate coloanele exportate de codul vechi (`recording`, `segment_evidence`, `offset_seconds`, `recording_verified_by_audio`, `textgrid_label`, `notes`) sunt **identice** pe codul vechi și pe cel nou.
  * `time_unit` are aceeași unitate, același `how` și aceeași scară; s-au adăugat numai chei noi.
  * Intervalele exportate sunt 2,0–2,1 s, iar pentru `3.wav` 0,5–0,6 s (fără rată necesară).
  * Testul existent cu milisecunde verificate prin audio (`test_stage_b_fixes`) trece neschimbat.
* **Cazurile ambigue și contradictorii** au aceleași offseturi pe ambele versiuni (căutare în toată înregistrarea). Diferă numai declarația unității: înainte era o unitate „verificată”, acum este o stare fără timpi.

#### Verificare

* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20;
  * `pyflakes` nu raportează nimic pentru fișierele modificate;
  * modulele sunt importate din arborele curent (verificat).
* **Înainte de corecție:** pe `678a367`, Python 3.10.20, **13 eșuate din 13** teste L10.
  * Testele ST-19 și ST-22 eșuează pe defect.
  * Cele 4 controale `s` / `ms` eșuează numai pe coloanele noi de export (`declared_start_seconds` lipsește). Unitatea, scara și `how` pe care le verifică sunt aceleași, iar valorile comparabile sunt identice (mai sus).
* **După corecție:**
  * **13/13 L10** pe Python 3.13.18 și pe 3.10.20.
  * **Testele L01–L10, L08b și N-5: 146 trecute, 0 xfail, pe 3.13.18 (105 s) și 3.10.20 (124 s).**
* **Regresie:** cod nou și bază `678a367`, ambele pe Python 3.10.20, pe suitele `test_dataset`, `test_integrity`, `test_stage_b`, `test_stage_b_fixes`, `test_research_audit`.
  * Pe ambele: **72 trecute, 1 sărit**, aceeași mulțime de eșecuri (vidă).
  * `test_stage_b` și `test_stage_b_fixes` (43, inclusiv parsarea TextGrid lung / scurt / UTF-16 și milisecundele verificate prin audio) trec neschimbate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Rata este rata fișierului-sursă, așa cum este citit.**
  * Dacă un pipeline a scris eșantioanele la altă rată decât cea a fișierului păstrat (de exemplu a tăiat la 44,1 kHz și a salvat apoi la 16 kHz), timpii vor fi greșiți.
  * În modul automat, verificarea audio a duratei semnalează aceasta (rândul nu este explicat).
  * Cu `--time-unit samples` declarat explicit, nu există o verificare suplimentară.
* **Toleranța verificării duratei este aceeași `tolerance_seconds` (0,05 s) ca pentru poziție.**
  * Pentru segmente mai scurte de aproximativ 0,05 s, două unități pot explica același rând (exemplul de 20 ms).
  * Rezultatul este atunci `ambiguous`, nu o alegere; corpusurile cu foneme scurte și începuturi mici pot rămâne fără timpi în modul automat.
  * Remedierea este declararea unității (`--time-unit`).
* **Verificarea duratei în modul automat poate schimba un rezultat vechi.** Pe un corpus real ale cărui coloane „sfârșit” nu sunt sfârșituri (de exemplu durate), unitatea nu mai este „verificată prin audio”: se ajunge la fallback-ul după nume sau la o stare fără timpi. Nu s-a rulat nimic pe date reale.
* **Eliminarea spațiilor de la capetele etichetei TextGrid este păstrată.** O etichetă `" a"` devine `a`. Conținutul dintre paranteze pătrate și cifrele interne sunt păstrate.
* **Un indice malformat în afara ghilimelelor** (de exemplu `[x]`) nu este recunoscut ca indice; comportamentul este același ca înainte.

* **Experiment sau hardware:** NU NECESITĂ.

### L11 · EN-05 (MEDIUM), INT-03 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Pornește de la registrul `2492f51` și de la codul `f0c0a86`.
* **Commitul codului:** `30a3611`. Registrul a fost actualizat în commitul următor.
* **Constatările, confirmate prin rulare** pe `f0c0a86`, Python 3.10.20, cu date sintetice:
  * **EN-05.** Vorbitori pe partiție (TRAIN / VAL / TEST) dați de `generate`:

    | Configurație | `f0c0a86` |
    |---|---|
    | 3 vorbitori, fracțiile implicite (0,6; 0,2; 0,2) | 2 / 1 / **0** |
    | 3 vorbitori, (0,2; 0,6; 0,2) | 1 / 2 / **0** |
    | 3 vorbitori, (1; 1; 1) | 3 / 0 / **0** |
    | 10 vorbitori, (0,9; 0,05; 0,05) | 9 / 1 / **0** |
    | 3 vorbitori, (0,5; 0,5; 0), acceptat | 2 / 1 / **0** |
    | 6 vorbitori, (0,7; 0,4; −0,1), acceptat | 4 / 2 / **0** |
    | 6 vorbitori, (0,6; 0,2), două valori, acceptat | 4 / 1 / 1 |
    | 4, 5 și 18 vorbitori, implicit | 2/1/1, 3/1/1, 11/4/3 |
    | 2 vorbitori | refuzat (`ValueError`) |

    Niciun vorbitor nu apare în două partiții, în niciun caz. Cele trei corpusuri din `tests/test_integrity.py` (3 vorbitori) nu aveau TEST: ɑ/ʃ/ŋ cu suprapuneri, 15 înregistrări, TRAIN 10 / VAL 5; x/y, TRAIN 4 / VAL 2; x/y/日, TRAIN 6 / VAL 3. Încărcătorul raporta `insufficient_independent_groups` pentru toate trei.
  * **INT-03.**
    * **Unde a influențat TEST alegerea.**
      * `end_to_end.py:504`: `WORST_PAIR_DEFAULT = 0.0`, cu comentariul „measured: 0.1 lowered TEST accuracy”. Valoarea intră în `DEFAULT_JOINT_OBJECTIVE` (`decision_worst_pair`, `representation_worst_pair`).
      * `optimize.py:394`: `WORST_PAIR_WEIGHT = 0.0`, decizia clasică (`DEFAULT_OBJECTIVE["worst_pair"]`). Comentariul trimite la aceeași secțiune.
      * `docs/rezultate-2.1/etapa-2/classic_worst_pair.py` notează scorurile VAL și TEST pentru fiecare pondere și afișează numai TEST.
      * `docs/ETAPA-2.md` §3.3 are un tabel cu VAL și TEST pentru optimizarea comună și un tabel numai cu TEST pentru decizia clasică. Concluzia a dezactivat ambii termeni implicit (§2.3), fără marcarea provenienței.
      * Totul a fost introdus în versiunea 2.2.0 (commitul `8cd021d`).
      * `config.py:155` (pondere 0 pentru jurnalele dinainte de 2.2.0) este compatibilitate, nu selecție.
    * **Pe codul vechi nu exista un flux de alegere a ponderii fără setul final.** Bucla istorică (`classic_worst_pair.py`) a fost rulată pe un corpus artificial (3 clase, 6 vorbitori), cu partiția TEST făcută inaccesibilă. Ea se oprește la prima pondere (0), după citirile `train`, `val`, `test`. `phonolab.selection` nu exista.

#### Remedierea

* **EN-05** (`phonolab/benchcorpus.py`):
  * `split_fractions` trebuie să conțină exact trei valori reale, finite și strict pozitive, pentru TRAIN, VAL și TEST. Altfel `CorpusSpec` ridică `ValueError` la construire, înainte de orice generare sau scriere. Minimul de 3 vorbitori este păstrat.
  * Funcția nouă `split_counts(n, fracții)`:
    * dacă regula istorică lasă TEST nevid, o păstrează neschimbată: TRAIN = max(1, round(n·f₀)), VAL = max(1, round(n·f₁)), TEST = restul;
    * altfel, fiecare partiție primește un vorbitor, iar restul de n − 3 se împart după cel mai mare rest al fracțiilor normalizate, cu aritmetică rațională exactă (`Fraction`) și egalitățile rezolvate în ordinea partițiilor. Nu se folosește niciun epsilon și nu se cere ca suma fracțiilor să fie 1.
  * `generate` folosește `split_counts`. Permutarea vorbitorilor și restul secvenței aleatoare sunt neschimbate, deci PCM-ul, etichetele, vorbitorii și condițiile nu depind de împărțire.
  * `docs/REMEDIERE-2.1.md`: paragraful „După L11 (EN-05)”.
* **INT-03:**
  * `phonolab/selection.py` (nou):
    * `DEFAULT_PROVENANCE`: pentru fiecare dintre cele două valori implicite, cu valoarea, parametrii, benchmarkul și dovezile arhivate. Alegerea a fost o decizie umană după citirea tabelelor VAL și TEST; `historical_test_used = True`, `independent_evidence = False`. Conține și ce ar alege o regulă numai pe VAL, recalculat din aceleași fișiere.
    * `select_on_development`: maximul exact al metricii de dezvoltare; la egalitate exactă, candidatul cel mai mic. Metrica lipsă sau nefinită este refuzată.
    * `select_worst_pair_weight`: ponderea deciziei clasice, antrenată pe `development["train"]` (`fit_model`) și scorată pe `development["val"]`. Nu citește nicio altă cheie; rezultatul conține `splits_read = ["train", "val"]`.
    * `FROZEN_FINAL_SET`: setul sintetic rezervat pentru o comparație independentă viitoare. Are același generator și aceleași setări ca benchmarkul, seed-urile 1000–1002 (disjuncte de seed-urile 0–2 ale selecției istorice) și `used = False`. Nu a fost evaluat nimic pe el.
    * `corpus_digest`: amprenta SHA-256 a corpusului generat.
  * Proveniența este marcată în cod la `end_to_end.WORST_PAIR_DEFAULT`, la `optimize.WORST_PAIR_WEIGHT`, în docstring-ul `jointbench` și în docstring-ul `classic_worst_pair.py`.
  * Proveniența este marcată în documentația benchmarkului, `docs/ETAPA-2.md`: în §2.3 și într-o notă la finalul §3.3, cu tabelul VAL recalculat din arhivă.
  * **Rezultatele istorice rămân neschimbate și atribuite condițiilor în care au fost obținute:** tabelele din §3.3, fișierele JSON din `worst-pair/` și scriptul (numai docstring-ul a fost completat).
  * **Valorile implicite nu se schimbă numeric.**
* `tests/test_remediere_l11.py`: 21 de teste sintetice (10 funcții, dintre care trei parametrizate), nou.

#### Rezultatul pe codul corectat

* **EN-05.** Python 3.10.20, aceleași configurații ca mai sus:

  | Configurație | `f0c0a86` | `30a3611` |
  |---|---|---|
  | 3 vorbitori, implicit | 2 / 1 / 0 | **1 / 1 / 1** |
  | 3 vorbitori, (0,2; 0,6; 0,2) | 1 / 2 / 0 | **1 / 1 / 1** |
  | 10 vorbitori, (0,9; 0,05; 0,05) | 9 / 1 / 0 | **7 / 2 / 1** (resturi 0,3 / 0,35 / 0,35; egalitatea la VAL) |
  | (0,5; 0,5; 0), (0,7; 0,4; −0,1), (0,6; 0,2), (0,6; NaN; 0,2), (0,6; ∞; 0,2) | acceptate | refuzate înainte de generare |
  | 2 vorbitori | refuzat | refuzat (același mesaj) |
  | 4, 5 și 18 vorbitori, implicit | 2/1/1, 3/1/1, 11/4/3 | **identic** |

  Niciun vorbitor nu apare în două partiții. Verificarea s-a făcut pe rândurile generate și după scriere și încărcare (`write_dataset` + `load_dataset`).
* **Efectele intenționate ale noii partiționări, separate de regresii.** Am comparat mecanic corpusurile scrise de `write_dataset` pe codul vechi și pe cel nou, fișier cu fișier:

  | Corpus | WAV identice | `transcript.csv` | coloanele `transcript.txt` fără `split` | rânduri cu `split` schimbat |
  |---|---|---|---|---|
  | `test_integrity` ɑ/ʃ/ŋ (3 vorbitori) | da (15) | identic | identice | 10 din 15 |
  | `test_integrity` x/y | da (6) | identic | identice | 4 din 6 |
  | `test_integrity` x/y/日 | da (9) | identic | identice | 6 din 9 |
  | 4 vorbitori | da (96) | identic | identice | 0 |
  | 5 vorbitori | da (120) | identic | identice | 0 |
  | 18 vorbitori, benchmarkul cu 5 condiții | da (900) | identic | identice | 0 (fișiere identice octet cu octet) |

  * **Efect intenționat:** numai coloana `split` a corpusurilor de 3 vorbitori. Fiecare are acum un vorbitor pe partiție (ɑ/ʃ/ŋ: 5 / 5 / 5 înregistrări; x/y: 2 / 2 / 2; x/y/日: 3 / 3 / 3). `insufficient_independent_groups` dispare la încărcare. Ordinea vorbitorilor este aceeași permutare: primul rang rămâne în TRAIN, al doilea trece în VAL, al treilea în TEST.
  * **Regresii:** niciuna găsită. PCM-ul, etichetele, suprapunerile, vorbitorii și condițiile sunt identice; corpusurile valide înainte sunt identice octet cu octet.
  * **Testele din `test_integrity`** (`test_overlapping_phonemes_are_two_labels_not_a_combined_class`, `test_new_class_extends_the_vocabulary_without_code_changes`) nu depind de partiție. Ele verifică etichetele și suprapunerile și trec neschimbate. Verificările lor sunt repetate în L11, pe aceleași specificații, împreună cu cele de independență: un vorbitor pe partiție, niciunul în două partiții, fără `insufficient_independent_groups`. `test_integrity.py` nu a fost modificat.
  * Comanda `synth` din CLI folosește alt generator (`dataset.make_synthetic_dataset`, partiție după indice modulo 5), valid cu 3 vorbitori; nu a fost atins.
* **INT-03.** Python 3.10.20, corpus artificial (`jointbench.build`: 4 clase, 6 vorbitori, o luare; 576 / 144 / 144 de rânduri), formula F3, ponderile 0; 0,1; 0,3; 1; 10 iterații:
  * Cu setul final inaccesibil (acces la `test` → `PermissionError`), selecția se termină. Citirile sunt `train` și `val`. Acuratețile VAL sunt 0,4219 / 0,4531 / 0,4453 / 0,4531. Ponderea aleasă este 0,1 (egalitate exactă cu 1, rezolvată spre candidatul mai mic). Fără cheia `test`, rezultatul este identic.
  * Dacă se înlocuiește numai setul final (TEST din corpusul cu seed 7, alt conținut), ponderea aleasă rămâne 0,1 și toate scorurile de dezvoltare sunt identice.
  * Corpusul artificial a fost ales cu scoruri VAL diferite între ponderi. Pe 3 clase cu F1, toate erau 1,0 și verificarea ar fi fost trivială.
  * Consistența provenienței este verificată în test:
    * valorile din `DEFAULT_PROVENANCE` sunt egale cu constantele din cod și cu `DEFAULT_JOINT_OBJECTIVE` / `DEFAULT_OBJECTIVE`;
    * fișierele de dovezi există;
    * acuratețile VAL istorice coincid cu cele recalculate din `wp_summary.json` și `classic_wp.json` (abatere ≤ 5·10⁻⁵);
    * seed-urile setului înghețat sunt disjuncte de cele ale selecției.
* **Răspuns separat: dovada nu cere schimbarea valorii implicite.**
  * Testele dovedesc o proprietate a *procedurii*: alegerea nu citește setul final și nu depinde de el. Ele nu spun nimic despre valoarea optimă pe benchmarkul istoric. Corpusul artificial are alt număr de clase, altă formulă și alt buget.
  * Pentru `WORST_PAIR_DEFAULT` (optimizarea comună), VAL-ul istoric, recalculat din aceleași rulări, clasează tot 0, 0 pe primul loc: 0,613, față de 0,596 / 0,595 / 0,575 / 0,557. O regulă numai pe VAL dă aceeași valoare.
  * Pentru `WORST_PAIR_WEIGHT` (decizia clasică), maximul exact pe VAL ar fi 0,3 (0,4085, față de 0,4078 și 0,4071). Diferențele sunt de cel mult 0,0014, fără nicio estimare de incertitudine, iar valoarea 0 se sprijină pe „niciun efect măsurabil”. Schimbarea ei pe baza acestei diferențe ar fi o optimizare fără suport. Valoarea rămâne 0, cu proveniența marcată.
  * O comparație independentă se poate face numai pe `FROZEN_FINAL_SET` și **nu a fost rulată**.

#### Verificare

* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20 pentru fișierele modificate și noi, inclusiv `classic_worst_pair.py`;
  * `pyflakes` nu raportează nimic pentru `selection.py`, `benchcorpus.py` și testele L11;
  * modulele sunt importate din arborele curent (verificat: `phonolab/__init__.py`, `phonolab/selection.py` și `phonolab/benchcorpus.py` din `phonolab-v2/`).
* **Înainte de corecție:** pe `f0c0a86`, testele L11 nu pot fi colectate, din cauza `ImportError`: `phonolab.selection` lipsește. Verificate separat pe generatorul vechi, cele trei configurații cu 3 vorbitori ale testului EN-05 dau TEST 0 (2/1/0, 1/2/0, 3/0/0).
* **După corecție:**
  * **21/21 L11** pe Python 3.13.18 și pe 3.10.20.
  * **167 trecute, 0 xfail, pe 3.13.18 (114 s) și 3.10.20 (132 s)**
* **Regresie:** cod nou și bază `f0c0a86`.
  * **Python 3.10.20:** suitele `test_dataset`, `test_integrity`, `test_stage_b`, `test_stage_b_fixes`, `test_research_audit`, `test_optimize` (decizia clasică, `worst_pair`) și `test_pipeline` (generatorul benchmarkului).
    * Pe ambele: **89 trecute, 1 sărit, 1 eșuat**, aceeași mulțime de eșecuri.
    * Eșecul este `test_pipeline::test_joint_research_fits_formulas_of_one_terminal_set_together`. Mediul 3.10 nu are PyTorch, iar cercetarea comună se oprește cu „joint spectral training requires the optional PyTorch dependency”. Eșecul ține de mediu, nu de L11, și apare identic pe bază.
  * **Python 3.13.18 (cu PyTorch):** `test_end_to_end` și `test_gradient_audit`: **33 trecute, 1 sărit** pe ambele; `test_pipeline` și `test_optimize`: **18 trecute** pe ambele, inclusiv testul de cercetare comună care pe 3.10 eșuează din lipsa PyTorch. Aceleași rezultate pe cod nou și bază.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Fracțiile sunt folosite diferit în cele două ramuri.**
  * Ramura istorică (TEST nevid) ignoră a treia fracție, ca înainte, ca să păstreze corpusurile identice.
  * Ramura de rezervă folosește toate trei fracțiile, normalizate.
  * Așadar două configurații cu aceleași proporții pot da împărțiri diferite dacă una cade pe o ramură și cealaltă pe cealaltă. De exemplu, cu 5 vorbitori, (2; 1; 1) cade pe ramura de rezervă și dă 2 / 2 / 1, iar (0,5; 0,25; 0,25) rămâne pe ramura istorică și dă 2 / 1 / 2. Comportamentul este documentat în docstring și în REMEDIERE-2.1.
* **Fracții foarte dezechilibrate cu puțini vorbitori:** fiecare partiție primește totuși un vorbitor. Pentru 3 vorbitori, cererea „trei partiții nevide” este singura satisfiabilă.
* **Corpusurile de 3 vorbitori din `test_integrity` au acum TRAIN cu un singur vorbitor** (înainte 2). Testele acelea nu antrenează nimic, deci nu sunt afectate. Un utilizator extern care antrena pe astfel de corpusuri ar vedea mai puține date TRAIN; nu există niciun astfel de utilizator în depozit.
* **INT-03:**
  * Nu a fost rulată nicio comparație independentă pe setul înghețat, iar valorile implicite nu sunt validate independent. Ele sunt doar marcate.
  * `select_worst_pair_weight` acoperă decizia clasică. Pentru optimizarea comună (`fit_joint`, PyTorch) fluxul de selecție poate folosi `select_on_development` cu o funcție de evaluare pe VAL, dar o funcție dedicată nu a fost adăugată.
  * Ieșirea `jointbench.run` nu conține câmpul de proveniență; acesta este în cod și în documentație.

* **Experiment sau hardware:** NU NECESITĂ.

### L12 · AC-04 (HIGH), DSR-28 (HIGH), DSR-31 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `ad8cc9d` și codul `30a3611`.
* **Commitul codului:** `9ea08cd`. Registrul este actualizat în commitul următor.
* **Constatările, confirmate prin rulare** pe `30a3611` (Python 3.10.20, date sintetice). Fiecare problemă a fost reprodusă separat, prin interfețele prin care poate apărea.
  * **AC-04.** Semnal sintetic de 0,5 s la 16 kHz, fereastră de 32 ms, hop de 4 ms. Componente:
    * un ton de 1000 Hz, stabil și deci fiabil;
    * o pereche de 3000 + 3020 Hz în același lob, ale cărei două estimări IF nu concordă;
    * un debut de 5000 Hz la 0,25 s.

    Puncte, pe configurație:

    | Configurație | vârfuri | păstrate de filtru | 1000 Hz păstrate | IF incompatibile (> 0,05 bin) | … marcate `if_inconsistent` | … păstrate | marcate `nonstationary` |
    |---|---|---|---|---|---|---|---|
    | normală | 542 | 181 | 117 | 213 | 213 | 0 | 209 |
    | `if_tolerance_bins = NaN` | 542 | 181 | 117 | 213 | **0** | 0 | 209 |
    | `nonstationary_fraction = NaN` | 542 | **184** | 117 | 213 | 213 | 0 | **0** |

    * **`if_tolerance_bins = NaN`:** marcajul IF dispare complet (0 din 213). Pe acest semnal punctele incompatibile rămân totuși excluse din filtru prin alți indicatori (`outside_lobe`, `nonstationary`), deci numărul celor păstrate nu se schimbă. Marcajul pierdut este însă real. Orice consumator al indicatorului `IF_INCONSISTENT` nu mai vede dezacordul.
    * **`nonstationary_fraction = NaN`:** marcajul de nestaționaritate dispare, iar 3 puncte în plus trec filtrul.
    * **Alte valori acceptate fără refuz:**
      * `snr_db = NaN` și `snr_db = +∞`: 0 vârfuri;
      * `min_chirp_spread = NaN`: valorile numărate sunt aceleași;
      * `if_tolerance_bins` = −∞ sau −1, tratate ca „înăsprire”;
      * `hop_s = NaN` și `resolutions_s = (NaN,)`: măsurarea cade ulterior cu „cannot convert float NaN to integer”;
      * `gate_bins = NaN`, `max_gap_frames = −1`, `region_floor_quantile = 2`, `transient_flux_db = ∞`.

      Numai `interference_alpha = NaN` era refuzat.
    * **Calea JSON:** `{"if_tolerance_bins": NaN, "snr_db": Infinity}` a fost acceptat de `from_dict`.
    * **CLI:** `measure --config '{"if_tolerance_bins": NaN, …}'` a măsurat o înregistrare și a scris `measurements.sqlite` cu `"if_tolerance_bins": NaN` în metadatele de reluare.
  * **DSR-28.** Corpus sintetic: 46 de segmente TRAIN, 6 vorbitori, etichetele a/e/s/m/o la frecvențe distincte. Am rulat `stage-d` cu profiluri și am verificat clusterele fiecărui rând față de evenimentele propriului segment, din cache.
    * Cu `--mode isolated` o singură dată: 46 de rânduri, 46 de intrări de clustere, 0 rânduri cu clusterele altui segment, 46/46 cu cluster la frecvența propriei etichete.
    * Cu `--mode isolated --mode isolated`: tot **46 de rânduri** (numărul total nu detectează deplasarea), dar 92 de intrări, iar **45/46 de rânduri poartă clusterele altui segment**. De exemplu:
      * rândul 1 (eticheta e) are clusterele rândului 0 (a);
      * rândul 2 (s) le are pe ale rândului 1 (e).

      Numai 10/46 de rânduri au cluster la frecvența propriei etichete. `stats["modes"] = ['isolated', 'isolated']`.
    * `recurrent.json` diferă între cele două rulări (de exemplu `rec0.wav`: [500, 700, 800] față de [375, 700]), la fel și `eventset_digest`.
    * API-ul `collect_events(modes=('isolated', 'isolated'))` dă același rezultat: 45/46 greșite.
  * **DSR-31.** Rulat prin `analyze`, parserul CLI și API-ul public `cancellation`.
    * **−1.**
      * `bootstrap_budget = −1` a dat 125 din 126 de proprietăți cu bootstrap (`ranked[:-1]`).
      * `relation_budget = −1` cu checkpoint: 0 relații evaluate, dar 13 fișiere scrise. Registrul relațiilor a rămas cu `last = {"cursor": 0, "mode": "AT_CURSOR", "request": [-1, 0, ""], "target": 0}`.
      * `chain_budget = −1` și `held_out_features = −1` au fost acceptate.
      * Parserul a acceptat −1 la `--bootstrap-budget`, `--relation-budget`, `--chain-budget` și `--held-out-features`. A acceptat și `--exploration nan` și `1.5`.
      * `exploration = NaN` cădea abia după faza de bootstrap. Valorile 1,5 și −0,1 au fost acceptate în tăcere.
    * **0 și 1 prin `analyze`.** Funcționau deja, deoarece `analyze` trimite un bloc de planificare de 6000:
      * toate bugetele 0 au dat 0 proprietăți cu bootstrap, 0 relații și operații `AT_CURSOR`;
      * continuarea cu `relation_budget = 5` a evaluat 5 relații (`NEW_BUDGET`);
      * bugetul 1 a consumat 1.
    * **Blocajul presupus: CONFIRMAT, cu pași limitați.** Am apelat API-ul public `cancellation(budget = 0)` fără `schedule_block`, pe intrările reale ale unui apel `analyze` și cu `ledger = None`. Am urmărit cu `sys.settrace` bucla `while remaining:` din `relation_schedule`, oprită după 50 de iterații.
      * Ținta (buget + avans) a fost 0, blocul 0, cursorul (relații ordonate) 0 la fiecare pas, frontiera (relații rămase) 33 la fiecare pas.
      * Starea (rămase, ordonate, bloc, conținutul frontierei) a fost **identică la toți cei 50 de pași**, deci fără progres. Fără limitarea pașilor, apelul nu se termină.

#### Remedierea

* **AC-04** (`phonolab/measurement.py`):
  * `FIELD_DOMAINS` dă domeniul fiecărui câmp numeric. `MeasureConfig.__post_init__` îl verifică **înaintea** regulii „numai înăsprire”, deci o comparație cu NaN nu mai poate trece de ea.
  * Toate valorile trebuie să fie finite. Domeniile:
    * `hop_s`, `gate_bins` și fiecare rezoluție: > 0;
    * `if_tolerance_bins`, `nonstationary_fraction`, `min_chirp_spread`, `max_occlusion_s`, `merge_lobes`, `fit_windows`, `min_region_lobes`: ≥ 0;
    * `floor_quantile`, `interference_alpha`: în (0, 1);
    * `region_floor_quantile`: în [0, 1];
    * `max_gap_frames`: întreg ≥ 0; `fit_half_width`: întreg ≥ 1;
    * `snr_db`, `region_snr_db`, `transient_flux_db`: finite.

    Un bool sau un text nu este acceptat ca număr. Valorile NumPy finite sunt acceptate.
  * Refuzul are loc la construcție, deci acoperă API-ul, `from_dict`, `--config` JSON din `measure`, `context`, `context-explore` și `stage-d`, plus reluarea. Are loc înainte de orice măsurare și scriere.
  * Pragurile și valorile implicite nu se schimbă. Regula „numai înăsprire” rămâne neschimbată.
* **DSR-28: refuz explicit, nu deduplicare.**
  * `context.check_modes` refuză un mod repetat, o listă goală, un mod necunoscut și un text în locul listei. Păstrează ordinea cerută.
  * Este apelat de `collect_events` (`StageDError`) și de `measure_context` (`ContextError`), înainte de deschiderea oricărui cache.
  * În CLI (`stage-d`, `context`), verificarea se face imediat după parsare, înainte de citirea corpusului (cod de ieșire 2).
  * `check_eventset_structure` cere exact o intrare de clustere pe rând și cheie, plus moduri înregistrate fără repetiții. Se aplică la `EventSet.load` și în `analyze`, astfel că un `events.npz` scris de codul vechi cu un mod repetat este refuzat și trebuie recolectat.
  * De ce refuz: deduplicarea ar fi dat un rezultat identic cererii fără repetiții. Refuzul face însă vizibilă o cerere greșită și nu schimbă în tăcere identitatea cererii (`modes` intră în proveniența tabelului de evenimente).
  * Documentat în `docs/ETAPA-D.md`.
* **DSR-31.**
  * `check_count` cere un întreg ≥ minim (nu bool, nu NaN, nu float). `check_fraction` cere un real finit din [0, 1].
  * Verificările se fac:
    * la începutul `analyze`, pentru toate bugetele, `relation_advance` și `exploration`, înainte de deschiderea checkpointului;
    * în `cancellation`, pentru bugete, avansuri, `exploration`, `family_floor` și un `schedule_block` explicit ≥ 1;
    * în `RelationLedger.plan`, înainte ca `begin` să scrie starea „pending”;
    * în `relation_schedule`, pentru bloc ≥ 1 și fracții, plus o verificare defensivă că fiecare bloc consumă cel puțin o relație;
    * în `collect_events`, pentru `group_budget`.
  * **Blocul implicit:** bugetul, când acesta este ≥ 1, ca înainte. Pentru bugetul 0 se folosește `ANALYSIS_DEFAULTS["relation_budget"]` (6000), același bloc pe care îl dă `analyze`. Sursa blocului este raportată în `summary.schedule_block_source`.
  * **CLI:** bugetele, `--continue-search`, `--held-out-features` și `--group-budget` au tipul `_non_negative`. `--exploration` are tipul nou `_fraction`.
  * Documentat în `docs/ETAPA-D.md`.
* `tests/test_remediere_l12.py`: 20 de teste sintetice, nou.

#### Rezultatul pe codul corectat

Python 3.10.20, aceleași scripturi.

* **AC-04.**
  * Toate configurațiile neadmise de mai sus sunt refuzate la construire, cu mesajul câmpului. Exemplu: `invalid measurement configuration: if_tolerance_bins=nan must be finite`; pentru JSON sunt listate ambele câmpuri.
  * Configurația normală dă aceleași cifre ca înainte (542 / 181 / 117 / 213 / 213 / 0 / 209).
  * Limita `if_tolerance_bins = 0` este acceptată: toate cele 213 puncte incompatibile sunt marcate, iar 0 puncte trec filtrul (cea mai strictă toleranță marchează orice diferență).
  * CLI `measure` cu NaN, +∞ sau `max_gap_frames = −1` se oprește cu codul 2, fără `measurements.sqlite`.
* **DSR-28.**
  * CLI-ul cu modul repetat se oprește cu codul 2 („mode(s) requested more than once: isolated”), fără `events.npz`, cache sau checkpoint.
  * API-ul ridică `StageDError` înainte de deschiderea cache-ului.
  * Cu un singur mod: 46 de rânduri, 46 de intrări, 0 rânduri cu clusterele altui segment, 46/46 cu cluster la frecvența etichetei.
  * Cu două moduri distincte (`internal`, `isolated`) într-o cerere: aceleași valori pentru fiecare mod, inclusiv după salvarea și reîncărcarea tabelului.
* **DSR-31.**
  * **−1** este refuzat:
    * pentru fiecare dintre cele 9 bugete din `analyze`, cu 0 fișiere în checkpoint (directorul nici nu este creat) și fără apel la `cancellation`, `Checkpoint` sau `RelationLedger`;
    * în `RelationLedger.plan`, cu starea registrului neschimbată;
    * în `cancellation` și în `collect_events(group_budget = −1)`, fără cache;
    * de parser, pentru toate cele 10 opțiuni de buget.
  * **NaN, ±∞, 1,5 și −0,1** pentru `exploration` sunt refuzate de parser și de API, înainte de orice scriere.
  * **0** este acceptat:
    * toate bugetele 0 dau 0 bootstrap și 0 relații (`AT_CURSOR`);
    * continuarea cu 5 relații pe același checkpoint dă exact 5 relații (`NEW_BUDGET`);
    * prin CLI, bugetul 0 și apoi 3 pe același checkpoint dau (`AT_CURSOR`, țintă 0, 0 evaluate), apoi (`NEW_BUDGET`, țintă 3, 3 evaluate).
  * **Zero pe familie:** cu relații 0 și lanțuri 3, singura familie evaluată este `event succession` (3). Cu relații 0 și familii leneșe 4, se evaluează 4 relații, toate din familii leneșe. Nicio familie din gramatica eager nu este evaluată în niciunul dintre cazuri.
  * **1:** consumă exact 1 (bootstrap 1 din 126, 1 relație).
  * **`cancellation(budget = 0)` fără bloc se termină.** Urmărirea limitată dă 2 pași cu stări diferite (frontieră 33, apoi 0), blocul 6000 (sursa `default_relation_budget (budget 0)`), ținta 0, cursorul 0 și 0 relații evaluate.
  * Cu `relation_schedule`, fiecare bloc de 1, 3, 20 sau 100 de relații, cu explorare 0 sau 1, ordonează fiecare relație exact o dată, iar fiecare pas schimbă starea.

#### Verificare

* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20 pentru fișierele modificate și pentru testele L12;
  * `pyflakes` nu raportează nimic pentru `measurement.py`, `context.py`, `stage_d.py`, `cli.py` și pentru testele L12;
  * modulele se importă din arborele curent: `phonolab/*.py` din `phonolab-v2/`, verificat cu pluginul de origine la fiecare rulare.
* **Înainte de corecție** (testele L12 pe `30a3611`, Python 3.10.20):
  * Copia rulată importă opțional numele noi (`FIELD_DOMAINS`, `check_modes`). Lipsa lor face testul respectiv să eșueze, nu toată colecția.
  * Rezultat: **13 eșuate, 7 trecute; trec numai controalele care nu depind de corecție (limitele valide, configurația normală, două moduri distincte, CLI cu un singur mod, bugetul 0 cu continuare și bugetul 1 prin `analyze`, CLI 0 → 3); `cancellation(budget=0)` și `relation_schedule(block=0)` eșuează prin oprirea urmăririi după 200 de pași cu aceeași stare (33, respectiv 20 de relații rămase, bloc 0), nu prin blocare**.
* **După corecție:**
  * **20/20 L12** pe Python 3.13.18 și pe 3.10.20.
  * **187/187 pe Python 3.13.18 (164 s) și pe 3.10.20 (207 s): cele 167 anterioare plus 20 L12**
* **Regresie:** cod nou față de baza `30a3611`, cu aceleași fișiere de test.
  * Python 3.13.18, aceleași fișiere de test, modulele importate din arborele rulat (verificat):
    * **Configurație și CLI, etapa C** (`test_stage_c`, `test_stage_c2`, `test_stage_c3`, `test_stage_c5`, `test_stage_c5b`, `test_stage_c_context`, `test_stage_c_fixes`; include `test_measure_cli` și testele RESUME ale măsurătorilor): pe ambele, **45 eșuate, 124 trecute, 1 sărit**. Mulțimea eșecurilor este identică, iar liniile de eroare normalizate (94) sunt identice. Diagnosticul acestor eșecuri rămâne deschis; L12 nu le schimbă. Printre ele, `test_parameter_roles_cover_every_field_and_reliability_only_tightens` cade pe ambele arbori la `MeasureConfig(**relaxed)` cu `TypeError: unexpected keyword argument 'interference_tolerance'`, înainte de orice verificare a pragurilor; regula de înăsprire este acoperită de testele L12.
    * **Etapa D, CLI și registrul RESUME** (`test_stage_d`, `test_stage_d2`, `test_stage_d3`, `test_stage_d4`, `test_stage_d5`, rulate cu `--continue-on-collection-errors`): pe ambele, **13 eșuate, 57 trecute, 2 erori de colectare**. Mulțimea eșecurilor este identică, iar liniile de eroare diferă numai prin calea arborelui. `test_stage_d2` și `test_stage_d4` nu se pot colecta pe niciunul dintre arbori (`ImportError`: `extend_chains`, `triplet_relations`). Diagnosticul eșecurilor rămâne deschis.
    * **`test_stage_b`, `test_research_audit`, `test_integrity`, `test_dataset`:** **66/66** pe ambele.

#### Limite rămase

Rezultatele negative sunt incluse.

* **AC-04.**
  * Pe semnalul demonstrativ, `if_tolerance_bins = NaN` nu schimba numărul punctelor păstrate, deoarece alți indicatori le excludeau oricum. Efectul cuantificat al defectului este pierderea marcajului IF (213 → 0) și 3 puncte în plus la `nonstationary_fraction = NaN`, nu o eroare de clasificare măsurată.
  * Domeniile sunt cele care rezultă din folosirea fiecărui câmp. Nu am adăugat praguri noi și nu am schimbat valorile implicite.
  * Pragurile cu direcția +1 (`snr_db`, `min_chirp_spread`, `interference_alpha`) au ca limită inferioară valoarea auditată, prin regula „numai înăsprire”.
  * `MeasureConfig` nu are încă o limită superioară pentru `if_tolerance_bins` sau `nonstationary_fraction`. Valorile finite foarte mari sunt refuzate de regula de înăsprire, nu de domeniu.
  * **RESUME:** un director de rezultate sau un tabel de context salvat cu o configurație neadmisă (de exemplu NaN) nu mai poate fi continuat sau reîncărcat. Se măsoară din nou. Documentat în `docs/REMEDIERE-C.md`.
* **DSR-28.**
  * Un tabel `--events` scris de codul vechi cu un mod repetat trebuie recolectat. Nu este reparat automat.
  * Duplicarea coloanelor de descriptori din `measure_context` (etapa C) este prevenită de același refuz.
* **DSR-31.**
  * Parametrii de inferență care nu sunt bugete (`--bootstrap`, `--top`, `--min-units`, `--harmonic-rounds`) nu au fost revizuiți aici. Au deja tipul `_positive`, cu excepția `--bootstrap` (int), care nu este un buget al căutării.
  * Explorarea poate fi tot 0 sau 1 (limite incluse).
* **Experiment sau hardware:** NU NECESITĂ.

### L13 · DSR-22 (HIGH; manifestarea AC-33), AC-18 (HIGH), AC-14 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `3a0dfdc` și codul `9ea08cd`.
* **Commitul codului:** `00aaa2e`. Registrul este actualizat în commitul următor.
* **Constatările, confirmate prin rulare** pe `9ea08cd` (Python 3.10.20, numai date sintetice). Fiecare problemă a fost reprodusă separat, prin consumatorii în care apare.
  * **DSR-22 / AC-33 — rezoluții fracționare.** Perechea de control: `resolutions_s = (0,008, 0,0085)`.
    * La 16 kHz: ferestre de 128 și 136 de eșantioane, hop de 16, etichete `res8` și `res8.5`.
    * La 44,1 kHz: ferestre de 352 și 374 de eșantioane, hop de 44, etichete `res7.98186` și `res8.48073`.

    Tabelul de evenimente (`collect_events`) avea coloanele ambelor rezoluții la ambele rate. Pierderea apărea la citire: parserele consumatorilor acceptau numai `res\d+`.
    * **Corpusul.** 6 vorbitori × 8 segmente de 0,06 s, cu trei armonice. F0 este 1000 Hz (a), 1200 Hz (e), 1100 Hz (s) și 1300 Hz (m), înmulțit cu (1 + 0,01 · vorbitor). Valorile F0 de 220–330 Hz nu sunt rezolvate de ferestre de 8 ms, deci nu dau perechi armonice la nicio etichetă. La fiecare rată, tabelul are pentru fiecare rezoluție 3 coloane `f` și 3 coloane `lr` de pereche.
    * **Rezultatul pe `9ea08cd`**, în fiecare consumator:

      | Consumator (proprietatea urmărită) | 16 kHz `res8` | 16 kHz `res8.5` | 44,1 kHz `res7.98186` | 44,1 kHz `res8.48073` |
      |---|---|---|---|---|
      | analiza armonică a perechilor (`harmonics[mod:rez]`, `segments_with_3_components`) | 48 | **lipsă** | **lipsă** | **lipsă** |
      | coevoluția perechilor (`co_evolution`, n = aproape întreg / departe de întreg) | 96 / 48 | **lipsă** | **lipsă** | **lipsă** |
      | coevoluția periodicității între rezoluții | **nicio pereche** | | **nicio pereche** | |
      | acoperirea după durată (`coverage_by_duration`, componente; `window_ms`) | 144; 8 | **lipsă** | **lipsă** (raport gol) | **lipsă** |
      | perturbațiile (mască de stabilitate) | da | **nu** | **nu** | **nu** |

    * **Perturbațiile** (`perturbation_sensitivity`, 12 realizări pe semnal, semnale vibrato / steady / glide). Fără mască, rezoluția nu intra în evaluarea stabilității, deși numărul ei de componente varia între realizări. De exemplu, la 16 kHz, `res8.5`, semnalul steady avea între 3 și 8 componente pe realizare. Seturile instabile raportate: la 16 kHz numai `steady/isolated:res8`, la 44,1 kHz niciunul — instabilitatea rezoluțiilor necitite nu putea fi raportată.
    * **Auditul fazei:** un nume `isolated:res8.5:…` nu era recunoscut; `int("8.5")` ar fi eșuat oricum.
  * **AC-18 — stări multirezoluție.**
    * Fiecare stare ocupă 4 biți. Un cuvânt `int64` cuprinde exact 15 poziții complete.
    * Cu 16 poziții, o stare ≥ 8 pe poziția cea mai înaltă depășește 2^63. Cu 17 sau mai multe poziții, orice stare nenulă pe poziția cea mai înaltă depășește.
    * **Funcțiile pure.** `pack` / `unpack` în sine erau exacte, fiind întregi Python. Conversia la `np.int64`:
      * dădea `OverflowError` la 16 poziții cu starea 9 sus și la 17–18 poziții;
      * prin `np.asarray([0, w])` cu w ≥ 2^63, coloana devenea `float64`, iar conversia la `int64` dădea −2^63. Starea de sus era decodată greșit.
    * **Descrieri reale**, pe un semnal sintetic cu 16, 17 și 18 rezoluții:

      | Rezoluții | Aliniere | Rezultat pe `9ea08cd` |
      |---|---|---|
      | 16 | centrată și cauzală | exact (inclusiv starea 9 de 34 de ori sus, cauzal) |
      | 17 | centrată | exact (stările de sus ≤ 7 pe acest semnal) |
      | 17 | cauzală | **corupere în tăcere:** stările de sus calculate {1: 211, 9: 34, 7: 24, 2: 6, 3: 1, 4: 1}; după stocare 9 → 8; **253 din 277 de vectori de stări diferă**, iar stările de jos sunt rotunjite prin `float64`. Singurul semn: două avertismente „invalid value encountered in cast” |
      | 18 | centrată, cauzală, flux | `OverflowError` |

    * Fluxul limitat (`StreamAnalyzer`) la 17 rezoluții a scris coloane de tipuri diferite: `int64` în 25 de bucăți, `float64` într-una și `uint64` în alta.
    * `measure_dataset` cu 18 rezoluții cauzale: `OverflowError`.
  * **AC-14 — admisibilitate pe grila temporală.**
    * **Fereastra internă validă** a fost stabilită independent, prin enumerarea ancorelor în eșantioane. Analiza internă (`analyze_interior`) folosește grila `j · hop` pe axa proprie a intervalului; fereastra centrată și eșantionul de decalaj trebuie să fie în interval.
    * **Abatere de la cerere, explicată.** Grila este cea a intervalului, nu a sursei. Poziția segmentului în sursă nu poate schimba deci admisibilitatea internă, iar două segmente de aceeași durată au aceleași ancore. Aceasta este invarianța cerută în C2 (analiza internă nu depinde de context). Perechea „aceeași durată, decalaj diferit” nu poate discrimina.
    * **Ce am testat în locul ei:**
      * invarianța la poziție: aceleași lungimi la decalajele 1600 și 1603 dau aceleași ancore;
      * perechea discriminantă după lungime, imediat sub și imediat peste prima ancoră: N = 64, hop = 8 (16 kHz, `hop_s = 0,0005`); 71 de eșantioane nu au nicio ancoră, 72 au ancora 40.
    * **Rezultatul pe `9ea08cd`:**
      * 5 segmente de 65, 71, 71, 72 și 72 de eșantioane au fost raportate toate admisibile (regula `lungime ≥ N + 1`). Enumerarea și `analyze_interior` dau 2 (numai cele de 72).
      * Lot mixt 16 kHz (72 de eșantioane) + 48 kHz (N = 192, hop = 24, 200 de eșantioane, fără ancoră): ordinea 16 / 48 a raportat 2 admisibile, ordinea 48 / 16 a raportat 1 — segmentul greșit. Adevărul este 1 la 16 kHz și 0 la 48 kHz. Toate segmentele erau evaluate cu ferestrele ratei primului segment.
* **Implementare.**
  * **`phonolab/reslabels.py` (nou), sursa unică a etichetei de rezoluție:**
    * `resolution_label(size, rate)`: aceeași formă `:g` ca înainte, deci etichetele întregi (`res8`, `res16`…) și numele coloanelor existente nu se schimbă;
    * `RES_VALUE` / `RES_TOKEN` și `COMPONENT_NAME`: parserul comun pentru `mod:resX:crankK[~L…]:prop`, cu întregi și zecimale;
    * `resolution_ms(token)`: valoarea numerică a etichetei (întreg pentru eticheta întreagă), folosită pentru ordonare;
    * `resolution_windows(config, rates)`: fereastra exactă `eșantioane / rată`, eșantioanele, rata și hop-ul fiecărei etichete. Două durate exacte diferite care ar primi aceeași etichetă rotunjită sunt refuzate (`ValueError`), nu contopite.
  * **Etichetarea:** `events.segment_events` și `surfaces._label` folosesc `resolution_label`. `segment_events` refuză două rezoluții ale aceleiași analize cu aceeași etichetă.
  * **Consumatorii DSR-22 / AC-33:**
    * **perechile armonice:** filtrul perechilor din `stage_d` și `harmonics.harmonic_analysis` / `component_matrix` folosesc `COMPONENT_NAME` (mod și rezoluție cu `re.escape`); rezoluțiile sunt ordonate numeric;
    * **acoperirea după durată:** `resolution_study.coverage_by_duration` citește orice etichetă și primește din `stage_d` registrul ferestrelor exacte (din configurația înregistrată a tabelului de evenimente și din ratele segmentelor). Raportul are acum `window_s` exact și lista `windows` (eșantioane, rată, hop); `window_ms` rămâne întreg pentru etichetele întregi;
    * **perturbațiile:** `uncertainty._CRANK` folosește `RES_TOKEN`;
    * **auditul fazei:** `phase_audit` (consumator suplimentar, găsit la căutarea parserelor) citește etichetele zecimale, iar fereastra cea mai lungă este calculată din aceeași etichetă.
  * **AC-18:**
    * `crossres.pack` refuză o stare în afara [0, 15], care ar suprascrie poziția vecină;
    * `crossres.to_words(packed, positions)`: până la 15 rezoluții mai lungi (16 în total), un cuvânt `int64` pe punct, exact ca înainte; peste, un rând de `words_needed` cuvinte de 60 de biți. Orice cuvânt stocat este în [0, 2^60), deci nicio conversie nu poate depăși, întoarce sau rotunji. Refuză un cuvânt negativ și o stare dincolo de pozițiile declarate;
    * `crossres.from_words`: citește atât coloanele vechi de un cuvânt, cât și rândurile noi. Refuză o coloană `float`, valorile negative și cuvintele peste 60 de biți;
    * folosite în `Track.arrays` (offline, cu `Track.cross_positions`), în ieșirile cauzale (`_emit_points`, rezumatul istoricului, `_track_dict`) și, prin acestea, în fluxul limitat și în `measure_run`;
    * `measure_run.regenerate` refuză (`MeasureResumeError`) o coloană veche de un cuvânt pentru mai mult de 15 rezoluții mai lungi: putea conține stări întoarse sau rotunjite. Se măsoară din nou într-un director nou. Documentat în `docs/REMEDIERE-C.md`.
  * **AC-14:** `context.admissibility` grupează segmentele după (rată, split). Pentru fiecare poziție de rezoluție folosește fereastra și hop-ul ratei proprii și numără ancorele cu aceeași funcție ca analiza internă (`measurement.interior_anchors`). Un rând pe (rezoluție, rată, split), cu `resolution`, `resolution_s`, `window_samples`, `hop_samples`, `sample_rate` și `internal_frames`. Rândurile sunt ordonate, deci raportul nu depinde de ordinea segmentelor. Documentat în `docs/REMEDIERE-C.md`.
  * Documentația DSR-22 este în `docs/ETAPA-D.md`.
  * Pragurile și valorile implicite nu se schimbă.
* `tests/test_remediere_l13.py`: 11 funcții de test, 24 de cazuri cu parametrizări, nou.
  * **DSR-22:**
    * etichete, parser și ferestre exacte; o coliziune de etichete găsită prin căutare exhaustivă este refuzată;
    * pentru fiecare dintre cei trei consumatori, la 16 kHz și la 44,1 kHz, cu rezultatul așteptat calculat independent de cod (vezi mai jos);
    * auditul fazei pe etichete zecimale.
  * **AC-18:**
    * 15, 16 și 17 poziții × starea de sus SINGLE (1), OWN_LINE (8) sau UNAVAILABLE (9), cu stări distincte la început și la sfârșit. Fiecare stare este verificată după împachetare, despachetare, stocare (`to_words`) și salvare / reîncărcare NPZ; sunt verificate și refuzurile;
    * descrieri reale cu 16, 17 și 18 rezoluții, centrat și cauzal, `describe_causal` și fluxul limitat comparat cu descrierea completă;
    * UNAVAILABLE pe poziția cea mai înaltă, după stocare;
    * `measure_dataset` cu 18 rezoluții cauzale: salvare, `load_measurement`, compactare, împachetare, despachetare și regenerare. Plus compatibilitatea cu 16 rezoluții (coloană 1-D, ca înainte) și refuzul coloanei vechi de un cuvânt peste 15 poziții.
  * **AC-14:**
    * grila de ancore decide admisibilitatea (65 / 71 / 71 / 72 / 72 de eșantioane, decalajele 1600 și 1603). Ancorele așteptate `[]`, `[]`, `[]`, `[40]`, `[40]` sunt enumerate independent și comparate cu cadrele pe care le pornește efectiv `analyze_interior`;
    * două rate (16 kHz: 72 și 71; 48 kHz cu N = 192, hop = 24: 200 și 241). Ancorele așteptate: `[[40], []]` și `[[], [120, 144]]`. Raportul este același în toate ordinile, iar `internal_frames` este comparat cu ferestrele admise efectiv pentru fiecare sursă.

#### Rezultatul pe codul corectat

Python 3.10.20, aceleași scripturi.

* **DSR-22 / AC-33**, același corpus și aceeași rulare `stage_d.analyze`:

  | Consumator (proprietatea urmărită) | 16 kHz `res8` | 16 kHz `res8.5` | 44,1 kHz `res7.98186` | 44,1 kHz `res8.48073` |
  |---|---|---|---|---|
  | analiza armonică a perechilor (`segments_with_3_components`; `harmonic_segments`) | 48; 24 | 48; 6 | 48; 20 | 48; 10 |
  | coevoluția perechilor (n = aproape întreg / departe de întreg) | 96 / 48 | 96 / 48 | 96 / 48 | 96 / 48 |
  | coevoluția periodicității între rezoluții | `res8~res8.5` | | `res7.98186~res8.48073` | |
  | acoperirea după durată (componente; `window_ms`; `window_s`) | 144; 8; 0,008 | 144; 8,5; 0,0085 | 144; 7,98186; 352/44100 | 144; 8,48073; 374/44100 |
  | perturbațiile (mască de stabilitate) | da | da | da | da |

  * **Valorile pentru `res8` la 16 kHz sunt neschimbate** (48; 96 / 48; 144; 8). Compatibilitatea cu etichetele întregi este păstrată: `window_ms` rămâne întreg.
  * **Proprietatea urmărită până în raportul final**, cu asocierea la fereastra corectă (în teste, calculată independent de cod):
    * **perechi:** coloanele `lr` ale fiecărei rezoluții, filtrate cu masca D, trebuie să fie exact perechile primite de analiza armonică pentru acea rezoluție; `co_evolution` trebuie să fie egal cu `harmonics.co_evolution` aplicat numai acelor perechi; `segments_with_3_components` este numărat direct din coloanele `f`;
    * **acoperire:** componentele fiecărei rezoluții sunt numărate din coloanele `ton` / `toff`. Limita pantei trebuie să fie `minimum_span(1, eșantioane / rată, …)` pentru fereastra proprie. `window_s` și lista `windows` (352 sau 374 de eșantioane, 44100 Hz, hop 44) sunt verificate în `summary.json` scris de `write_report`;
    * **perturbații:** setul de rânduri păstrate și seturile instabile sunt recalculate independent din coloanele `f` ale fiecărei rezoluții.
  * **Perturbațiile — rezultat negativ, raportat:** odată citite, rezoluțiile noi apar ca instabile. Seturi instabile la 16 kHz: `glide/res8.5`, `steady/res8`, `steady/res8.5`. La 44,1 kHz: `glide/res8.48073`, `steady/res7.98186`, `steady/res8.48073`, `vibrato/res7.98186`. Codul vechi le ascundea. Pragurile nu au fost schimbate.
  * **Auditul fazei** citește etichetele zecimale.
* **AC-18.** Pe aceleași semnale: 0 vectori de stări diferiți după stocare pentru 16, 17 și 18 rezoluții, centrat și cauzal. Starea 9 apare sus de 34 de ori în rularea cauzală și se păstrează. `describe_causal` nu diferă nicăieri, iar fluxul limitat este identic cu `describe_causal`.

  | Rezoluții | Aliniere | Puncte | Diferite după stocare | Forma coloanei |
  |---|---|---|---|---|
  | 16 | centrată | 275 | 0 | (246,) |
  | 16 | cauzală | 277 | 0 | (246,) |
  | 17 | centrată | 275 | 0 | (246, 2) |
  | 17 | cauzală | 277 | 0 | (246, 2) |
  | 18 | centrată | 275 | 0 | (246, 2) |
  | 18 | cauzală | 277 | 0 | (246, 2) |

* **AC-14.** 2 segmente admisibile din 5, la fel ca enumerarea. Lotul 16 / 48 kHz dă în ambele ordini 1 admisibil cu 1 cadru intern la 16 kHz și 0 la 48 kHz.
* **Statică:**
  * `py_compile` trece pe Python 3.13 și pe 3.10.20 pentru fișierele modificate și pentru testele L13;
  * `pyflakes` nu raportează nimic pentru fișierele modificate și pentru testele L13;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine la fiecare rulare.
* **Înainte de corecție** (testele L13 pe `9ea08cd`, Python 3.10.20):
  * Copia rulată are importuri opționale pentru numele noi (`COMPONENT_NAME`, `to_words`, `from_words`). Lipsa lor face să eșueze testul respectiv, nu toată colecția, iar aserțiunile sunt ordonate astfel încât eșecul să fie comportamental.
  * Rezultat: **23 eșuate, 1 trecut (cu 16 rezoluții, deci 15 poziții, codul vechi era exact); toate eșecurile sunt comportamentale: parser comun absent, perechi `[]` pentru `res8.5` și la 44,1 kHz, chei de acoperire lipsă, mască `None` în perturbații, etichete zecimale necitite în auditul fazei, stare > 15 nerefuzată, `OverflowError` (16 poziții cu starea 8 sau 9 sus, 17 poziții, 18 rezoluții, `measure_dataset`), vectori cauzali diferiți la 17 rezoluții (UNAVAILABLE sus citit (0, …, 0, 8) de 34 de ori), admisibilitate 5 în loc de 2 și dependentă de ordine**.
* **După corecție:**
  * **24/24 L13** pe Python 3.13 și pe 3.10.20.
  * **211/211 pe Python 3.13.18 și pe 3.10.20 (cele 187 anterioare — L01–L12, L08b și N-5 — plus 24 L13), cu modulele importate din `phonolab-v2/`**
* **Regresie:** cod nou față de baza `9ea08cd`, cu aceleași fișiere de test.
  * suitele C (`test_stage_c*`, 7 fișiere): 45 eșuate, 124 trecute, 1 omis, atât pe codul nou, cât și pe `9ea08cd`, cu aceleași eșecuri și aceleași mesaje ca după L12 (diagnosticul etapei C rămâne deschis); suitele D (`test_stage_d*`, rulate cu `--continue-on-collection-errors`): 13 eșuate, 57 trecute și 2 erori de colectare (`test_stage_d2`, `test_stage_d4`: `ImportError` `triplet_relations`, pe ambii arbori), identice pe ambii arbori și cu L12; regresia B / cercetare / integritate / set de date: 66/66 pe ambii arbori. Niciun test nu trece sau nu eșuează diferit față de bază

#### Limite rămase

Rezultatele negative sunt incluse.

* **DSR-22.**
  * `coverage_by_duration` primește în continuare `hop_s` din configurație (de exemplu 0,001 s). Pentru limita pantei GLS nu folosește hop-ul real în eșantioane: 44 de eșantioane la 44,1 kHz înseamnă 0,9977 ms. Fereastra este exactă, hop-ul nu. Neschimbat, în afara lotului.
  * Etichetele rămân rotunjite la șase cifre semnificative. Durata exactă vine din registrul ferestrelor. O coliziune este refuzată, nu rezolvată.
  * Fără registrul ferestrelor (un tabel de evenimente fără configurație sau rată în metadate), durata este citită din etichetă, ca înainte.
* **AC-18.**
  * Pe codul vechi, cazul cu 16 poziții și starea 1 sus eșua numai la reprezentare: coloana avea `ndim` 1 în loc de 2, fără pierderea vreunei stări, deoarece 1 · 2^60 încape în `int64`.
  * Cu 15 poziții, codul vechi stoca exact toate stările 0–15. Cele trei cazuri cu 15 poziții eșuau pe codul vechi numai prin refuzul lipsă al unei stări > 15 (`DID NOT RAISE`): o asemenea stare ar fi suprascris poziția vecină. Pe descrierile reale nu am întâlnit stări > 9.
  * O coloană `cross` veche de un cuvânt pentru mai mult de 15 rezoluții mai lungi este refuzată la regenerare, nu reparată. Măsurătorile cu cel mult 16 rezoluții se citesc ca înainte.
  * **Versionare (criteriul general al lotului): rezolvată prin formă, nu printr-o revizie nouă.**
    * Nu am schimbat `MEASUREMENT_REVISION` și nu am adăugat o constantă de revizie. Până la 15 rezoluții mai lungi, reprezentarea stocată este identică bit cu bit cu cea de dinainte, deci se citește compatibil. O revizie nouă ar fi refuzat și aceste rezultate valide.
    * Peste 15 poziții, formatul nou se recunoaște după formă (un rând de cuvinte pe punct). Coloana veche de un cuvânt este refuzată explicit, nu reinterpretată.
    * Fazele checkpointurilor etapei D care depind de modulele modificate sunt invalidate automat: amprenta codului (`code_fingerprint`) acoperă sursele modulelor fiecărei faze, tranzitiv.
    * Dacă se dorește totuși o revizie explicită a formatului în metadate, aceasta este o decizie separată.
* **AC-14.**
  * Criteriul „același segment, decalat față de grilă” nu poate fi construit în arhitectura actuală (grila intervalului, invarianța C2). Am testat invarianța și perechea după lungime, cu motivul consemnat mai sus.
  * Modul `context` (cu context) nu este afectat: acolo segmentul este măsurat din sursă și nu are nevoie de o fereastră internă.
* **Experiment sau hardware:** NU NECESITĂ.

### L14 · EN-02 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `af16fb3` și codul `00aaa2e`.
* **Commitul codului:** `427656d`. Registrul este actualizat în commitul următor.
* **Constatarea, confirmată prin rulare** pe `00aaa2e` (Python 3.10.20, numai date sintetice).
  * **Selectorii.** 1000,4999 Hz și 1000,5001 Hz, ambii acceptați de configurație (`--frequencies 1000.4999,1000.5001`), cu fereastră de 16000 de eșantioane la 16 kHz (pas spectral 1 Hz). Binurile alese (`argmin |frecvențe − hz|`) sunt 1000 și 1001, deci terminale fizic distincte. Numele lor, `f"hz{hz:g}"` (`features.py:101`), este același: `amplitude.fast.rectangular.16000.hz1000.5.l0.h1.c0`.
  * **Traseul, de la configurație la intrările formulei:**
    1. `ResearchConfig.frequencies` păstrează ambele valori;
    2. `ResearchConfig.domain_inputs` construiește câte un `FeatureSpec` pe selector și îl stochează în `sources[source.name] = source` (`config.py:188`). **Aici al doilea îl suprascrie pe primul:** dicționarul păstrează o singură intrare, ultimul selector;
    3. `terminals = [leaf(name) for name in sources]` (`config.py:200`): un singur terminal `hz1000.5`; gramatica are 6 terminale în loc de 12;
    4. cercetarea rezolvă fiecare frunză prin `sources[name]` (`research.py:613`) și extrage intrările cu `extractor.inputs(…, sources, …)` (`research.py:222`), indexate după nume.
  * **Rezultat pe `00aaa2e`**, stimul sintetic la care suprascrierea este observabilă: 1000 Hz cu amplitudinea 0,5 și 1001 Hz cu amplitudinea 0,2, N = 16000 la 16 kHz (fiecare sinus cade exact pe binul lui, fără scurgere). Evaluați separat, selectorii dau 4000 (A, 1000,4999 Hz) și 1600 (B, 1000,5001 Hz).
    * ordinea (A, B): domeniul are numai terminalul `hz1000.5`, cu `hz = 1000.5001`. Formula `sub(hzA, hzB)` devine `sub(x, x)` cu o singură intrare și dă 0 în loc de 2400. Frunza „lui A” dă 1600, nu valoarea proprie, 4000;
    * ordinea (B, A): supraviețuiește A (4000), deci asocierea depinde de ordinea selectorilor;
    * cu N = 1600 (pas 10 Hz) ambii selectori cad în binul 100: tot un singur terminal.
  * **Artefacte vechi reale** (jurnale scrise de `00aaa2e`: 30 de experimente, fereastră de 32 de eșantioane la 8 kHz, `--scalars-only`, corpus sintetic): `single` (1000,4999), `plain` (1000 și 1500) și `collide` (1000,4999 și 1000,5001). În `collide` domeniul are 1386 de terminale, ca `single`: selectorul pierdut nu apare nicăieri. Pe `00aaa2e`, `collide` se reia și se rejoacă fără niciun avertisment, cu numele `hz1000.5`.
* **Implementare.**
  * **`phonolab/features.py`:**
    * `hz_token(hz)`: forma `:g` dacă ea reproduce exact valoarea (`float(f"{hz:g}") == hz`), altfel `repr(float(hz))`, cea mai scurtă reprezentare zecimală care reproduce exact valoarea `float`. Codarea este deci injectivă pe valori `float` distincte;
    * `TERMINAL_IDENTITY = 2` (versiunea identității terminalelor); `FeatureSpec.name` folosește versiunea curentă, `FeatureSpec.legacy_name` versiunea 1 (`hz{hz:g}`), `FeatureSpec.terminal_name(identity)` pe amândouă;
    * **numele neambigue nu se schimbă:** 1000, 1500, 1000,5 sau 440 Hz au aceeași formă `:g` ca înainte; binurile (`b{n}`), vectorii (`all`) și restul coordonatelor sunt neschimbate.
  * **`phonolab/config.py`:**
    * `_domain_sources()` produce sursele în ordinea veche; `terminal_candidates(identity)` grupează selectorii distincți pe nume;
    * `domain_inputs(identity)` refuză (`AmbiguousTerminalError`, un `ValueError`) doi selectori distincți cu același nume; mesajul dă numele și toate valorile în Hz. O repetare identică a aceluiași selector rămâne o singură sursă, ca înainte.
  * **`phonolab/research.py`, jurnalul și reluarea:**
    * domeniul unui jurnal nou înregistrează `terminal_identity: 2`; un jurnal fără cheie are identitatea 1 (scris înainte de L14);
    * `discover` și reluarea folosesc identitatea jurnalului: un jurnal vechi cu nume neambigue se reia cu numele lui de atunci, iar rândurile, numele și scorurile sunt păstrate;
    * un jurnal vechi al cărui domeniu are o coliziune este **refuzat la reluare**: codul de ieșire 2, mesajul numește terminalul și ambele frecvențe, jurnalul nu este modificat. Nu se poate ști ce selector a fost evaluat sub numele comun;
    * **rejucarea** (`--from-results`) și **moștenirea** (`--inherit-results`) într-un jurnal nou traduc numele vechi în numele injective, prin configurația jurnalului vechi. Un nume vechi ambiguu nu este tradus: structurile lui nu sunt importate, iar ambiguitatea este raportată (`replay_archive.terminal_identity_ambiguities` cu `names` și `structures_not_stored`; la moștenire `terminal_identity_ambiguities` și `inherited_ambiguous_trials`);
    * `Journal.summary()` raportează `terminal_identity` (versiunea și ambiguitățile).
  * **Modelele salvate** (`RecognizerModel`, JSON) stochează specificația completă a fiecărui terminal, cu `hz` exact. Numele este doar o etichetă, deci un model vechi dă același rezultat. Un model dintr-un jurnal cu coliziune conține selectorul supraviețuitor: este coerent cu el însuși, dar celălalt selector al utilizatorului lipsește.
  * `experiments.py` (căutarea îmbricată) nu se schimbă: pornește mereu o căutare nouă, cu identitatea 2.
  * Documentat în `docs/ARHITECTURA.md`. Pragurile și valorile implicite nu se schimbă.
* `tests/test_remediere_l14.py`: 8 funcții de test, 10 cazuri cu parametrizări, nou. Stimuli sintetici; rezultatul așteptat este calculat independent de cod (amplitudinea pe bin `a · N / 2` pentru o fereastră dreptunghiulară, binul `argmin` enumerat separat).
  * numele sunt injective (inclusiv valori `float` vecine și scalari NumPy), iar numele neambigue sunt textual cele vechi;
  * domeniul păstrează ambii selectori, în ambele ordini;
  * aceeași formulă folosește ambii selectori, fiecare frunză dă valoarea obținută la evaluarea separată, iar inversarea ordinii păstrează asocierea (ambele ordini);
  * același bin FFT: valori egale, două identități distincte, diferența 0;
  * configurația salvată se reîncarcă cu aceleași terminale;
  * un jurnal nou (CLI `discover`) înregistrează identitatea 2 și ambii selectori, cu semnături distincte, iar reluarea funcționează;
  * un jurnal vechi neambiguu își păstrează rezultatele la reluare, la rejucare și în model;
  * un jurnal vechi cu coliziune este refuzat la reluare și raportat la rejucare.

#### Rezultatul pe codul corectat

Python 3.10.20, același stimul.

* **Cele trei verificări cerute:**

  | Verificare | `00aaa2e` | după L14 |
  |---|---|---|
  | ambii selectori în aceeași formulă | un singur terminal (`hz1000.5`), gramatică de 6; `sub` cu 1 intrare | `hz1000.4999` și `hz1000.5001`, gramatică de 12; `sub` cu 2 intrări |
  | fiecare dă valoarea de la evaluarea separată (4000, respectiv 1600) | frunza lui A dă 1600; `sub(A, B)` = 0 | 4000 și 1600; `sub(A, B)` = 2400 |
  | inversarea ordinii păstrează asocierea | supraviețuiește ultimul selector (B sau A) | aceleași valori pe aceleași nume în ambele ordini; `sub(A, B)` = 2400 în ambele ordini |

* **Cazul legitim al aceluiași bin FFT**, explicat separat. Cu N = 1600 la 16 kHz (pas 10 Hz), 1000,4999 și 1000,5001 Hz aleg amândouă binul 100. După L14 sunt două terminale distincte, cu valori **egale**, iar `sub` dă 0. Aceasta nu este o suprascriere: identitatea fiecărui selector este păstrată (fiecare frunză are specificația ei, cu `hz` propriu), iar valorile coincid pentru că rezoluția spectrală nu le separă. Egalitatea valorilor nu se poate folosi pentru a decide că cei doi selectori sunt unul singur, și nici invers.
* **Artefacte salvate, reîncărcate cu codul nou:**

  | Jurnal vechi | Reluare | Rejucare într-un jurnal nou |
  |---|---|---|
  | `single` (1000,4999) | ieșire 0, identitatea 1, numele `hz1000.5` păstrat; 38 de încercări | identitatea 2; încercarea redenumită `hz1000.4999`, scorul 0,1333 păstrat; 38 de structuri stocate |
  | `plain` (1000, 1500) | ieșire 0; numele neschimbate | nume neschimbate (`hz1000`, `hz1500`), scoruri păstrate (0,1333 și 0,1111); 38 de structuri |
  | `collide` (1000,4999 și 1000,5001) | **ieșire 2**: „Selectori spectrali distincți cu același nume de terminal (identitate 1): …hz1000.5…: 1000.4999, 1000.5001”; jurnalul neschimbat | identitatea 2; 31 de structuri stocate, 1 nestocată; ambiguitatea raportată cu ambele specificații |

  * Moștenirea (`--inherit-results`) din aceleași jurnale: din `single` 32 de încercări moștenite, cu redenumirea `hz1000.5` → `hz1000.4999` înregistrată în `terminal_translation`; din `collide` 31 moștenite, 1 ambiguă, neimportată și raportată.
  * Scorurile încercărilor rejucate sunt egale cu cele din jurnalul vechi pentru fiecare încercare cu scor. Două formule constante (`abs(0.0)`, `abs(1.0)`) trec la rejucare din `proven_equivalent` în `rejected`, fără scor, **și pe `00aaa2e`**: diferența nu ține de L14.
  * Modelele salvate din jurnalele vechi dau aceleași scoruri pe `00aaa2e` și pe codul nou (rezultatele comparate identic, octet cu octet).
* **Statică:**
  * `py_compile` trece pe Python 3.13 și pe 3.10.20 pentru fișierele modificate și pentru testele L14;
  * `pyflakes` nu raportează nimic pentru fișierele modificate și pentru testele L14;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine la fiecare rulare.
* **Înainte de corecție** (testele L14 pe `00aaa2e`, Python 3.10.20): 9 eșuate, 1 trecut (reîncărcarea configurației, neafectată de coliziune); 7 eșecuri sunt comportamentale: nume identice `hz1000.5` pentru 1000,4999 și 1000,5001 Hz; domeniu cu un singur selector în ambele ordini (supraviețuitorul este ultimul); formula primește o singură intrare în loc de două în ambele ordini; un singur nume în cazul aceluiași bin FFT; jurnalul cu coliziune este reluat (ieșire 0 în loc de 2). Celelalte 2 sunt de interfață: testele jurnalului nou și ale jurnalului vechi neambiguu se opresc la cheia `terminal_identity`, absentă pe bază, înainte de verificările de comportament
* **După corecție:**
  * **10/10 L14** pe Python 3.13 și pe 3.10.20.
  * **221/221 pe Python 3.13.18 și pe 3.10.20 (cele 211 anterioare — L01–L13, L08b și N-5 — plus 10 L14), cu modulele importate din `phonolab-v2/`**
* **Regresie:** cod nou față de baza `00aaa2e`, cu aceleași fișiere de test. Python 3.13.18: configurație, extracția proprietăților, formule și motorul de cercetare (`test_features`, `test_research_audit`, `test_integrity`, `test_dataset`, `test_stage_b`, `test_stage_b_fixes`, `test_export`, `test_optimize`, `test_optimizer_audit`, `test_distill`, `test_end_to_end`): **162 trecute, 2 omise** și pe codul nou, și pe bază. Pe 3.10.20, codul nou: 107 trecute, 4 omise (fără `torch`, `test_end_to_end` și `test_optimizer_audit` sunt omise la nivel de modul). Suitele etapelor C și D importă `phonolab.cli`, deci și `config` și `research`, și au fost rulate pe ambii arbori (3.13.18): **C 45 eșuate / 124 trecute / 1 omis**; **D 13 eșuate / 57 trecute + 2 erori de colectare (`test_stage_d4.py`)**. Testele eșuate și mesajele sunt aceleași pe codul nou și pe bază, identice și cu L13. Eșecurile C/D sunt preexistente, au diagnosticul deschis și nu sunt atribuite lui L14; etapele C și D rămân neaprobate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Un jurnal vechi cu coliziune nu poate fi reparat.** Informația s-a pierdut la scriere: încercările stocate sub numele comun nu spun ce selector a fost evaluat. Reluarea este refuzată, iar rejucarea și moștenirea omit acele structuri și le raportează. Se pornește un jurnal nou.
* **Modelele dintr-un jurnal cu coliziune** conțin selectorul supraviețuitor (ultimul din configurație). Sunt coerente cu ele însele, dar nu pot conține selectorul pierdut. Modelul în sine nu poartă un marcaj de ambiguitate; ambiguitatea se vede în jurnal.
* **Un jurnal vechi neambiguu reluat rămâne pe identitatea 1:** numele lui nu se schimbă, iar orice selector nou adăugat la reluare trebuie să fie neambiguu în forma veche (altfel reluarea este refuzată). Rejucarea într-un jurnal nou trece la identitatea 2.
* **Rejucarea, rezultat negativ preexistent:** 2 din 38 de încercări (formulele constante `abs(0.0)` și `abs(1.0)`) își schimbă starea la rejucare, identic pe `00aaa2e` și după L14. În afara lotului.
* **Domeniul:** codarea este injectivă pe valori `float` (64 de biți). Două frecvențe cerute care devin același `float` după citirea din linia de comandă sunt același selector.
* **Experiment sau hardware:** NU NECESITĂ.

### L15 · DSR-06 (HIGH), AC-37 (HIGH), DSR-09 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `eca333f` și codul `427656d`.
* **Commitul codului:** `1d7c502`. Registrul este actualizat în commitul următor.
* **Constatările, confirmate prin rulare** pe `427656d` (Python 3.13.18, numai date sintetice: tonuri și zgomot generate, 6 surse TRAIN, 46 de segmente; pentru AC-37 corpusul sintetic `make_synthetic_dataset`). Fiecare defect a fost reprodus separat.
  * **DSR-06.** Setul de evenimente este măsurat cu rezoluția nominală 16 ms, fereastra `blackman-harris` și hopul 1 ms. Trei tabele C autentice pentru aceleași surse, aceleași segmente și aceeași rezoluție nominală, dintre care unul diferă numai prin fereastră (`hann`), altul numai prin hop (2 ms), iar al treilea are setările identice. Toate trei ies **VERIFIED** la `verify_provenance` și intră toate în rezultatul combinat al lui `stage_d.analyze`, cu 45 de descriptori agregați fiecare. Verificarea compara numai hashurile PCM, intervalul și rata (`PROVENANCE_ROW_FIELDS`), iar cheia fiecărui rând era recalculată cu configurația proprie a tabelului.
  * **AC-37.** Producătorul A (codul curent) măsoară 3 înregistrări. Baza reține `config_key`, `config`, `version` 2.6.2 și `measurement_revision` C8. Producătorul B are aceeași versiune și aceeași revizie, dar altă implementare: `describe` adaugă 1000 la `unresolved_points`, iar `trajectory_fits` dublează panta.
    * RESUME cu B: acceptat, 2 măsurate, 3 sărite, 5 stocate. `unresolved_points` pe înregistrări este [0, 0, 0, 1000, 1000], deci baza amestecă două implementări fără niciun avertisment;
    * citirea unei înregistrări A cu B: derivatele sunt regenerate de B (pantele diferă de cele ale lui A), fără avertisment;
    * control: redeschisă cu A, baza dă aceleași pante și aceleași valori brute ca înainte.
  * **DSR-09.** Cache-ul de evenimente și cel de măsurători C conțin întâi numai revizia curentă A (VERIFIED). Prima scriere a reviziei de probă B în aceeași bază iese **COMPATIBLE_ASSUMED** (`producer_v2`: B cu `entries_at_record` 46, adică intrările lui A). Aceeași măsurătoare B scrisă într-o bază goală iese VERIFIED. Starea rămâne înregistrată.
    * cu evenimentele și tabelul C asumate: fără opțiune, EventSet-ul este refuzat; cu `--accept-assumed-cache` (`require_or_assumed`), EventSet-ul este admis, dar descriptorii C sunt excluși (`PROVENANCE_COMPATIBLE_ASSUMED`). Aceeași opțiune dădea decizii diferite pentru cele două surse.
* **Implementare.**
  * **DSR-06, `phonolab/stage_d.py`:**
    * `context_compatibility(eventset, table)` compară **toate câmpurile** `MeasureConfig` ale tabelului C cu cele ale setului de evenimente (fereastra, hopul, rezoluțiile, alinierea, precizia, pragurile, setările de ajustare), ambele normalizate prin `MeasureConfig`. Rezultatul este `COMPATIBLE`, `CONFIG_INCOMPATIBLE` (cu fiecare câmp diferit și cele două valori) sau `CONFIG_UNKNOWN` (o parte nu își stochează configurația: compatibilitatea nu este demonstrată);
    * `analyze` face verificarea înainte de inventarul incertitudinilor. Un tabel neacceptat sau incompatibil nu contribuie cu niciun nume nicăieri: nici în descompunere, nici în inventar, nici în analizele care folosesc descriptorii agregați. Raportul are `aggregated_compatibility`, iar `aggregated` dă starea, motivul (`reason`) și diferențele. Faza `aggregated` a checkpointului depinde și de compatibilitate.
  * **AC-37, `phonolab/measure_run.py`:**
    * `raw_producer()` și `derived_producer()`: amprentele (`provenance.producer_fingerprint`) codului care produce măsurătorile brute (`measurement` și `tracking` în întregime, plus `compact`, `pack`, `summary_of`) și ale codului care regenerează derivatele la citire (`tracking` în întregime, `unpack`, `regenerate`). O bază nouă le înregistrează în `meta`, alături de versiune și revizie;
    * `_check_meta`: RESUME cu alt producător (CHANGED, INVALID_STORED) sau pe o bază fără înregistrare (NOT_RECORDED, scrisă înainte de L15) este refuzat (`MeasureProducerError`, un `MeasureResumeError`) **înainte de orice scriere**. Deschiderea unei baze existente nu scrie nimic în ea;
    * `load_measurement` raportează (`provenance`) starea ambilor producători. Valorile brute se citesc oricum, cu statutul lor. Derivatele regenerate de alt cod decât cel înregistrat sunt refuzate, cu excepția unei acceptări explicite (`accept_other_derivation=True`), etichetate `DERIVED_BY_OTHER_PRODUCER`;
    * raportul `measure-report.json` conține producătorii și starea lor.
  * **DSR-09, `phonolab/provenance.py`, `events.py`, `context.py`:**
    * fiecare intrare a cache-ului de evenimente (`events`) și a celui de măsurători C (`measures`) își stochează revizia (`tag_revisions`; coloana se adaugă la deschiderea unei baze vechi, cu NULL pentru intrările existente);
    * `check_producer(…, entries, unattributed)` primește intrările **reviziei înregistrate** (`revision_counts`), nu ale întregului cache. O bază cu numai revizia A înregistrează revizia B exact ca o bază goală;
    * intrările vechi, fără revizie stocată (*neatribuite*), contează numai dacă originea cache-ului nu este verificată. `cache_origin`, decisă o singură dată și stocată, este VERIFIED dacă cache-ul era gol la prima înregistrare a unui producător (o înregistrare `producer_v2` VERIFIED cu 0 intrări, numărate înainte de L15 pe tot cache-ul). De atunci, fiecare scriitor (PAS 8 și ulterior) și-a înregistrat și verificat producătorul reviziei înainte de a scrie. Altfel (intrări mai vechi decât orice înregistrare, înregistrări PAS 8 fără numărătoare), originea este COMPATIBLE_ASSUMED;
    * înregistrările de dinainte de L15 **nu sunt reinterpretate**. Își păstrează statutul, iar `counting` spune cum au fost numărate („every entry of the cache, all revisions (before L15)”);
    * EventSet-ul și tabelul C copiază înregistrarea reviziei efective (`producer_record`: revizia, statutul, originea, intrările la înregistrare, modul de numărare). Sunt numai câmpuri stabile, pentru ca digestul unui tabel neschimbat să rămână același la RESUME.
  * **DSR-09, aceeași regulă de acceptare (`stage_d.context_acceptance`):**
    * tabelul C urmează regula setului de evenimente: VERIFIED este admis, COMPATIBLE_ASSUMED numai cu `--accept-assumed-cache`. Orice altă stare (o incompatibilitate demonstrată: alt producător, altă revizie, altă cheie, alt segment) este respinsă oricare ar fi opțiunea;
    * un tabel acceptat ca COMPATIBLE_ASSUMED își păstrează eticheta în raport (`aggregated.provenance_status`, `aggregated.acceptance`, `aggregated_provenance.status`) și în `summary.json`;
    * modul `report` (teste unitare: seturi de evenimente construite în memorie, neverificate) aplică tabelului C regula `require`.
  * Documentat în `docs/ARHITECTURA.md`. Pragurile și valorile implicite nu se schimbă.
* `tests/test_remediere_l15.py`: 11 funcții de test, 12 cazuri cu parametrizări, nou. Stimuli sintetici. Revizia „B” este o valoare de probă a constantei de revizie. Producătorul „B” este simulat: funcții înlocuite (aceeași versiune nominală) și amprenta pe care ar avea-o codul lui.
  * **DSR-06:** numai fereastra, apoi numai hopul (tabel autentic, VERIFIED, cu valori observabil diferite de tabelul identic): excluse din rezultatul combinat, cu motivul și diferența în raport și în `summary.json`; niciun nume `aggregated:` în analiză;
  * **DSR-06, control pozitiv:** setări identice, deci descriptorii C intră în descompunere (descoperire și held-out), în analiza combinată și în fișierele raportului;
  * **DSR-09:** prima măsurătoare B într-o bază cu numai A are același statut și aceeași înregistrare ca într-o bază goală (evenimente și C). A rămâne VERIFIED. Raportul după reluare (a doua colectare, totul reutilizat) este identic cu cel de la zero;
  * **DSR-09, intrări vechi fără proveniență completă:**
    * un cache D10–L14 cu origine verificată: B este VERIFIED, iar intrările vechi sunt numărate separat;
    * un cache fără nicio înregistrare: B este COMPATIBLE_ASSUMED, explicit;
    * o înregistrare veche COMPATIBLE_ASSUMED este păstrată, cu modul de numărare;
  * **DSR-09, matricea deciziilor:** EventSet × tabel C (VERIFIED / COMPATIBLE_ASSUMED) × opțiune (dezactivată / activată), opt cazuri. Aceeași regulă pentru ambele surse, eticheta păstrată în raportul scris;
  * **DSR-09, CLI `stage-d`:** tabel C asumat, fără opțiune exclus și cu opțiune inclus și etichetat. Reluarea (același cache, același checkpoint, faze reluate) dă același raport (fișiere și `summary.json`, fără duratele și căile) ca o rulare de la zero;
  * **DSR-09, incompatibilitate demonstrată:** cu opțiunea activată, un tabel cu altă fereastră, un tabel al altui producător și un set de evenimente al altui producător sunt respinse;
  * **AC-37:**
    * RESUME cu producătorul B, aceeași versiune: refuzat, meta și înregistrările neschimbate. Control: redeschisă cu A, se reia și dă aceleași valori;
    * citirea unei măsurători vechi care cere regenerarea derivatelor: refuzată cu B; valorile brute se citesc cu statutul raportat; acceptarea explicită etichetează rezultatul (derivate observabil diferite). Control A: VERIFIED, aceleași valori;
    * bază fără înregistrarea producătorilor: reluare refuzată (NOT_RECORDED), citire a derivatelor numai la cerere explicită, nimic scris;
    * baza reluată (3 + 2) este identică cu baza măsurată de la zero (5): meta, payload-uri, citiri.

#### Rezultatul pe codul corectat

Python 3.13.18, aceiași stimuli.

| Verificare | `427656d` | după L15 |
|---|---|---|
| DSR-06: tabel C cu altă fereastră (`hann`) | VERIFIED, 45 de descriptori în rezultatul combinat | exclus: `CONFIG_INCOMPATIBLE`, `window`: `blackman-harris` / `hann` |
| DSR-06: tabel C cu alt hop (2 ms) | VERIFIED, 45 de descriptori | exclus: `CONFIG_INCOMPATIBLE`, `hop_s`: 0.001 / 0.002 |
| DSR-06: setări identice | 45 de descriptori | 45 de descriptori, `COMPATIBLE`, în descompunere, analiză și raport |
| DSR-09: prima scriere B într-o bază cu numai A | COMPATIBLE_ASSUMED (46 de intrări A numărate) | VERIFIED, 0 intrări B la înregistrare, ca într-o bază goală |
| DSR-09: C asumat cu `--accept-assumed-cache` | exclus, deși EventSet-ul asumat este admis | inclus, etichetat COMPATIBLE_ASSUMED în raport |
| AC-37: RESUME cu producătorul B | acceptat; bază cu 3 înregistrări A și 2 B | refuzat înainte de orice scriere |
| AC-37: citirea unei înregistrări A cu B | derivate B, fără avertisment | refuzată; numai la cerere explicită, etichetată `DERIVED_BY_OTHER_PRODUCER` |
| AC-37: control, redeschiderea cu A | aceleași valori | aceleași valori, VERIFIED |

* **Statică:**
  * `py_compile` trece pe Python 3.13 și pe 3.10.20 pentru fișierele modificate și pentru testele L15;
  * `pyflakes` nu raportează nimic pentru fișierele modificate și pentru testele L15 (`events.py`, `context.py` și `stage_d.py` erau deja curate);
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine la fiecare rulare.
* **Înainte de corecție** (testele L15 pe `427656d`, Python 3.10.20): **12/12 eșuate**.
  * **9 eșecuri de comportament:**
    * tabelele cu altă fereastră sau alt hop intră în rezultatul combinat (2);
    * prima scriere B într-o bază cu numai A este COMPATIBLE_ASSUMED în loc de VERIFIED;
    * în matricea deciziilor, C asumat este exclus cu opțiunea activată;
    * prin CLI, C asumat este exclus cu `--accept-assumed-cache`;
    * un tabel cu altă fereastră intră și cu opțiunea activată;
    * RESUME cu alt producător nu este refuzat; citirea cu derivatele altui producător nu este refuzată; o bază fără înregistrarea producătorilor nu este refuzată (3).
  * **3 eșecuri de interfață:**
    * controlul pozitiv DSR-06 (descriptorii intră și pe bază, dar lipsește eticheta `compatibility`);
    * intrările vechi DSR-09 (lipsește `producer_record`);
    * baza AC-37 reluată față de cea de la zero (lipsesc amprentele producătorilor din `meta`).
* **După corecție:**
  * **12/12 L15** pe Python 3.13 și pe 3.10.20.
  * **233/233 pe Python 3.13.18 și pe 3.10.20 (cele 221 anterioare — L01–L14, L08b și N-5 — plus 12 L15), cu modulele importate din `phonolab-v2/`**
* **Regresie:** cod nou față de baza `427656d`, cu aceleași fișiere de test. Cache, proveniență și RESUME: suitele etapelor C și D (`tests/test_stage_c*.py`, `tests/test_stage_d*.py`, care folosesc `measure_run`, `MeasureCache`, `EventCache`, `check_producer`, `verify_provenance`, `eventset_provenance` și CLI `stage-d`), rulate pe ambii arbori (3.13.18): **C 45 eșuate / 124 trecute / 1 omis**; **D 13 eșuate / 57 trecute + 2 erori de colectare (`test_stage_d4.py`)**. Testele eșuate și mesajele lor sunt aceleași pe codul nou și pe bază, identice și cu L14. Eșecurile C/D sunt preexistente, au diagnosticul deschis și nu sunt atribuite lui L15. Testele RESUME / proveniență din L02, L04, L12 și L13 (cache-ul de evenimente, reluarea checkpointului, `measure_dataset`, `load_measurement`) sunt incluse în cele 233. Etapele C și D rămân neaprobate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Compatibilitatea C/D este egalitatea configurației complete.** Două configurații care diferă numai nominal, cu aceeași geometrie efectivă în eșantioane (de exemplu un hop în secunde care se rotunjește la același număr de eșantioane), sunt declarate incompatibile. Eroarea este de partea excluderii, niciodată a combinării.
* **Originea intrărilor vechi este o regulă documentată, nu o dovadă per intrare.** `cache_origin` VERIFIED presupune că, după prima înregistrare pe un cache gol, toți scriitorii și-au înregistrat producătorul, ceea ce fac toate versiunile de la PAS 8 încoace. Un scriitor mai vechi decât PAS 8, rulat pe un cache nou, nu ar fi detectat.
* **O înregistrare COMPATIBLE_ASSUMED scrisă înainte de L15 din cauza intrărilor altei revizii (defectul DSR-09) rămâne COMPATIBLE_ASSUMED.** Codul nu o reinterpretează. Pentru VERIFIED se folosește un cache nou.
* **AC-37, bazele vechi:** o bază scrisă înainte de L15 nu se mai poate relua și nu-și regenerează derivatele fără acceptare explicită. Se remăsoară într-un director nou.
* **Amprentele producătorilor sunt ale surselor**, ca în D10: orice schimbare în modulele acoperite (inclusiv comentarii) schimbă producătorul. Producătorul derivatelor acoperă tot `tracking`, deci și codul care nu calculează derivate. Eroarea este de partea refuzului.
* **Producătorul B din teste este simulat** (funcții înlocuite și amprenta pe care ar avea-o codul lor), nu un al doilea arbore de cod.
* **Proprietățile derivate ale evenimentelor (`segment_features`) nu au încă producător propriu** (DSR-20, L16). Cerința „producătorii derivatelor” din AUDIT_REMEDIERI.md §2.3 este acoperită aici pentru baza C (`measure_run`), nu și pentru EventSet.
* **Experiment sau hardware:** NU NECESITĂ.

### L16 · AC-35 (HIGH), AC-36 (HIGH), DSR-20 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `ec5ab21` și codul `1d7c502`.
* **Commitul codului:** `b7b725f`. Registrul este actualizat în commitul următor.
* **Constatările, confirmate prin rulare** pe `1d7c502` (Python 3.13.18, numai date sintetice: tonuri generate). Fiecare defect a fost reprodus separat.
  * **AC-35.** Corpus `make_synthetic_dataset` cu două înregistrări înlocuite de perechi de tonuri neseparabile la ferestrele scurte: P = 1000 Hz (0,3) + 1045 Hz (0,24) și Q = 1000 Hz (0,3) + 1046 Hz (0,27), 0,6 s, PCM pe 16 biți. Configurația are rezoluțiile 4, 16, 64, 128 și 240 ms și fereastra `blackman-harris`. Măsurarea s-a făcut prin `measure_dataset`, citirea prin `load_measurement`. Descrierea dinainte de salvare a fost calculată din același PCM.
    * **Același total, alte diagnostice.** P și Q au fiecare **21 de puncte marcate** (`cross_flags != 0`), dar diagnosticele diferă:
      * P: 0 UNRESOLVED și 21 ambigue; pe rezoluția de 64 de eșantioane 7 ALTERNATIVES, pe cea de 256 1 AMBIGUOUS și 13 ALTERNATIVES;
      * Q: 2 UNRESOLVED și 19 ambigue; pe 64 2 MIXTURE și 6 ALTERNATIVES, pe 256 13 ALTERNATIVES.
    * **Ce se pierdea.** `load_measurement` nu avea `ambiguous_points`, `cross_resolution` și `causal`. Rămânea numai `unresolved_points`, deci P și Q păstrau numărători diferite de puncte nerezolvate (0 și 2), dar pierdeau numărul de puncte ambigue și distribuția pe rezoluții. Pe fluxul cauzal (`alignment="causal"`), eticheta `causal: True` a descrierii se pierdea la fel. Payload-ul nu avea versiune de schemă.
    * **Ce se păstra.** Coloanele pe punct `cross` (stările pentru fiecare rezoluție mai lungă) și `cross_flags` erau identice cu cele dinainte de salvare, deci asocierea stare → punct → rezoluție era stocată. Recalculat din ele cu funcțiile lui `tracking.cross_resolution_evidence`, diagnosticul pe rezoluție este **exact** cel dinainte de salvare, pe toate înregistrările, centrat și cauzal.
  * **AC-36.** Corpus `make_synthetic_dataset`; A = `0/1.wav` și B = `0/2.wav` au fost măsurate (rezoluția 8 ms). Apoi PCM-ul lui B a fost schimbat sub același identificator, iar reluarea a fost cerută cu `limit=1`, deci numai pentru A.
    * **B copie a lui A**, aceeași partiție: reluarea a fost acceptată. Rândul B păstrează hashul și măsurătoarea vechi, cu metadatele identice. Reluarea care include B este refuzată („changed”), deci baza diferă de o măsurare de la zero (`pcm_hash`, `seconds`, `payload`, `summary` ale lui B).
    * **Alt PCM și altă partiție** (B trece la vorbitorul 1, partiția `val`): reluarea numai cu A a fost acceptată și a actualizat **8 câmpuri de metadate ale lui B**: `split`, `speaker`, `raw_speaker`, `group`, `source`, `source_aliases`, `source_client_id`, `provenance`. Le-a scris peste măsurătoarea și hashul PCM vechi. `partition_integrity` a raportat o bază curată. Reluarea cu B a fost refuzată.
    * **Martori:** cu PCM neschimbat, cu sau fără schimbarea partiției, reluările sunt acceptate, iar baza este identică cu cea de la zero.
  * **DSR-20.** Corpusul D sintetic (`population_root`, 6 surse TRAIN, 46 de segmente), `stage-d` prin CLI cu rezoluția 16 ms, modul `isolated`. Proba folosește mecanismul normal al amprentei. Într-o copie a arborelui `1d7c502` s-a schimbat **numai** implementarea unei proprietăți derivate: `apc` în `trajectory.phase_properties`, înmulțit cu 0,5. Funcția este atinsă numai din `segment_features`, nu din `EVENT_PRODUCERS`. Fiecare arbore a fost rulat în propriul subproces.
    * amprenta producătorului evenimentelor brute, calculată de fiecare arbore din sursa lui, este **aceeași** (`033d3a6d…`);
    * NPZ-ul salvat de codul original și redeschis sub codul nou: **VERIFIED**. `stage-d` cu codul nou l-a **reutilizat** (fără recolectare), iar `summary.json` raportează VERIFIED. Valorile `apc` vechi (suma pe 92 de valori: −4,7549) erau astfel certificate sub noul producător, deși o colectare de la zero cu codul nou dă −2,3775;
    * pe `1d7c502` orice NPZ este „vechi” (fără amprenta derivatelor), iar statutul exportat era VERIFIED.
* **Implementare.**
  * **AC-35, `phonolab/measure_run.py`:**
    * `PAYLOAD_SCHEMA = 2`. `compact` scrie `payload_schema` și diagnosticul descrierii, `DIAGNOSTIC_KEYS`: `unresolved_points`, `ambiguous_points`, `cross_resolution` (stările pe fiecare rezoluție) și `causal` (eticheta descrierii; o descriere centrată nu o are, deci False);
    * `point_diagnostics` recalculează diagnosticul din coloanele stocate (`crossres.combined` pe stările din `cross`, totalurile din `cross_flags`), cu aceleași funcții ca descrierea;
    * `stored_diagnostics`, apelată de `load_measurement` înainte de regenerare, cu și fără derivate, are trei cazuri:
      * schema 2: valorile stocate, verificate față de coloane și față de alinierea configurației (`diagnostics.status` STORED, altfel STORED_INCONSISTENT, cu valorile păstrate);
      * payload scris înainte de L16: diagnosticul se recalculează din coloane, iar `causal` vine din alinierea configurației stocate. Statutul este RECOMPUTED_FROM_POINT_COLUMNS, cu sursa fiecărei valori, dacă totalurile recalculate sunt egale cu cele stocate (`unresolved_points` din payload, ambele totaluri din `summary`). Altfel statutul este NOT_RECOVERABLE și cele trei valori sunt `None`, nu implicite;
      * o schemă necunoscută este refuzată.
    * `stored_diagnostics` intră în `DERIVED_PRODUCERS`, iar `compact` este deja în `RAW_PRODUCERS`. Ambele amprente se schimbă deci față de L15.
  * **AC-36, `phonolab/measure_run.py`, `phonolab/cli.py`:**
    * `measure_dataset` verifică PCM-ul **fiecărui rând stocat care este încă în set**, selectat sau nu, înainte de orice scriere;
    * fără opțiune: RESUME refuzat (`MeasureResumeError`; mesajul spune câte rânduri sunt în afara selecției). Nimic nu este scris;
    * `invalidate_changed=True` (CLI `measure --invalidate-changed`), înainte de orice actualizare de metadate sau reutilizare:
      * rândul este copiat în `invalidated_records` (id, hashul PCM vechi, configurația, splitul, eticheta, metadatele și hashul lor vechi, motivul `PCM_CHANGED`) și șters din `records`. Hashul noului audio nu intră în rând; apare numai în raport;
      * o înregistrare selectată este măsurată din nou din audio-ul curent, una neselectată rămâne absentă până o selectează o rulare;
      * raportul are `invalidated_changed_audio`, `invalidated_examples` și `invalidated_not_measured_again`.
    * rândurile cu PCM neschimbat își primesc metadatele curente, ca înainte.
  * **DSR-20, `phonolab/events.py`, `phonolab/stage_d.py`:**
    * `FEATURE_PRODUCERS = (("events", "segment_features"), ("events", "GroupLedger"))`. `features_producer()` calculează amprenta prin `provenance.producer_fingerprint`: definițiile din `events` și `trajectory` atinse din aceste rădăcini (verificat: 110 definiții, între care `pair_relations`, `group_relations`, `entry_dynamics`, `phase_properties`, față de 27 din `EVENT_PRODUCERS`), plus modulele de măsurare în întregime;
    * `collect_events` înregistrează `stats["features_producer"]`;
    * `eventset_provenance` compară exact și raportează separat `raw_producer` și `features_producer`:
      * o schimbare numai a derivării dă FEATURES_PRODUCER_CHANGED;
      * un NPZ scris înainte de L16 dă FEATURES_PRODUCER_NOT_RECORDED;
      * o amprentă malformată dă FEATURES_PRODUCER_INVALID_STORED.
      * Niciuna nu este VERIFIED, deci `stage-d` recolectează setul din cache-ul de evenimente (brutele, VERIFIED, se reutilizează), iar `analyze(provenance="require")` îl refuză.
    * `GroupLedger` (valorile de grup persistente) este cheiat după `FEATURES_REVISION|features_producer()`: grupurile examinate de alt cod al aceleiași revizii nu se reutilizează.
  * Documentat în `docs/ARHITECTURA.md`. Pragurile și valorile implicite nu se schimbă.
* `tests/test_remediere_l16.py`: 10 funcții de test, 15 cazuri cu parametrizări, nou. Stimuli sintetici.
  * **AC-35:**
    * totaluri marcate egale (21 = 21) cu diagnostice diferite: după salvare și `load_measurement` (cu și fără derivate), `cross_resolution`, `ambiguous_points`, `unresolved_points`, `causal` și asocierea fiecărei stări cu punctul ei sunt cele dinainte de salvare, iar cele două înregistrări își păstrează diagnosticul complet pe rezoluții, nu numai numărul de puncte nerezolvate;
    * fluxul cauzal: `causal` True și stările motorului cauzal păstrate;
    * payload de dinainte de L16, centrat și cauzal: RECOMPUTED_FROM_POINT_COLUMNS, egal cu descrierea, citirea nu scrie nimic; totaluri stocate contradictorii dau NOT_RECOVERABLE, cu `None`; o schemă necunoscută este refuzată.
  * **AC-36:**
    * B copie a lui A, respectiv B cu alt PCM și alt split: reluarea numai cu A este refuzată, iar baza rămâne octet cu octet aceeași, inclusiv rândul B;
    * aceleași două cazuri cu invalidare explicită: B este arhivat cu identitatea și metadatele vechi, fără hashul nou, și nu se mai citește și nu intră în partiții. Reluarea care include B îl măsoară, iar baza este identică (payload decodat, sumar, metadate, hash) cu o măsurare de la zero pe aceleași intrări;
    * martori cu PCM identic, fără și cu schimbarea splitului: reluare acceptată, metadatele curente, baza identică cu cea de la zero;
    * CLI `measure`: refuz fără opțiune, invalidare raportată cu `--invalidate-changed`.
  * **DSR-20:**
    * mecanismul normal al amprentei, descris mai sus, într-o copie a arborelui testat și în subproces:
      * amprenta brută este aceeași, iar cea a derivatelor este detectată ca schimbată;
      * NPZ-ul vechi sub codul nou dă FEATURES_PRODUCER_CHANGED, cu brutele VERIFIED;
      * `stage-d` îl recolectează din cache, cu 0 evenimente recalculate;
      * valorile `apc` după recolectare sunt cele ale unei colectări de la zero cu codul nou, diferite de cele vechi;
      * control: cu codul original, NPZ-ul se reutilizează; înapoi la original, NPZ-ul produs de codul nou nu este VERIFIED.
    * NPZ fără amprenta derivatelor:
      * FEATURES_PRODUCER_NOT_RECORDED în `eventset_provenance`, în raport și în `summary.json` scris;
      * refuzat cu `provenance="require"`;
      * recolectat prin `stage-d`, cu 46 de evenimente reutilizate și 0 recalculate; noul NPZ este VERIFIED, cu amprenta, și apoi se reutilizează;
    * reacția la o amprentă injectată (verifică reacția, nu detectarea): după salvare și redeschidere prin `stage-d`, recolectat sub alt producător și reutilizat sub cel original;
    * registrul grupurilor nu returnează valorile altui producător al derivatelor; sub același producător le returnează.

#### Rezultatul pe codul corectat

Python 3.13.18, aceiași stimuli.

| Verificare | `1d7c502` | după L16 |
|---|---|---|
| AC-35: P și Q, 21 = 21 puncte marcate, diagnostice diferite | după încărcare numai `unresolved_points` (0, respectiv 2); `ambiguous_points`, `cross_resolution`, `causal` lipsesc | toate prezente, egale cu descrierea, `diagnostics` STORED; diagnosticul complet al lui P și Q păstrat pe rezoluții |
| AC-35: flux cauzal | `causal` pierdut | `causal: True`, stările motorului cauzal păstrate |
| AC-35: payload de dinainte de L16 | (singurul format) | RECOMPUTED_FROM_POINT_COLUMNS, egal cu descrierea; NOT_RECOVERABLE dacă totalurile contrazic coloanele |
| AC-36: B cu alt PCM și alt split, reluare numai cu A | acceptată; 8 câmpuri noi scrise peste măsurătoarea veche | refuzată, nimic scris; cu `--invalidate-changed`, B arhivat cu metadatele vechi și eliminat |
| AC-36: reluarea care include B | refuzată, baza diferă de cea de la zero | după invalidare: B remăsurat, baza identică cu cea de la zero |
| AC-36: martori cu PCM identic | identici cu cea de la zero | identici cu cea de la zero |
| DSR-20: NPZ vechi sub alt producător al derivatelor | VERIFIED, reutilizat (suma `apc` −4,7549) | FEATURES_PRODUCER_CHANGED (brute VERIFIED), recolectat: −2,3775 = de la zero |
| DSR-20: NPZ fără amprenta derivatelor | VERIFIED | FEATURES_PRODUCER_NOT_RECORDED, exportat, recolectat |
| DSR-20: producătorul original | reutilizat | reutilizat, VERIFIED |

* **Statică:**
  * `py_compile` trece pe Python 3.13 și pe 3.10.20 pentru fișierele modificate și pentru testele L16;
  * `pyflakes` nu raportează nimic pentru `measure_run.py`, `events.py`, `stage_d.py`, `cli.py` și testele L16;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine; în proba DSR-20, fiecare subproces verifică arborele din care importă `events`.
* **Înainte de corecție** (testele L16 pe `1d7c502`, Python 3.10.20): **13 eșuate, 2 trecute** (martorii AC-36 cu PCM identic, corect).
  * **11 eșecuri de comportament:**
    * diagnosticul lipsește după încărcare (4: totaluri egale, flux cauzal, payload vechi centrat și cauzal);
    * reluarea numai cu A nu este refuzată (2) și CLI `measure` nu refuză;
    * NPZ-ul cu alt producător al derivatelor este VERIFIED, prin mecanismul normal și prin amprentă injectată (2);
    * NPZ-ul fără amprentă este VERIFIED;
    * registrul grupurilor returnează valorile altui producător.
  * **2 eșecuri de interfață:** invalidarea explicită AC-36 (parametrul `invalidate_changed` lipsește, 2 cazuri).
* **După corecție:**
  * **15/15 L16** pe Python 3.13 și pe 3.10.20.
  * **248/248 pe Python 3.13.18 și pe 3.10.20 (cele 233 anterioare — L01–L15, L08b și N-5 — plus 15 L16), cu modulele importate din `phonolab-v2/`**
* **Regresie:** cod nou față de baza `1d7c502`, cu aceleași fișiere de test. Salvare, încărcare, proveniență și RESUME: suitele etapelor C și D (`tests/test_stage_c*.py`, `tests/test_stage_d*.py`, care folosesc `measure_run`, `MeasureCache`, `EventCache`, `GroupLedger`, `check_producer`, `verify_provenance`, `eventset_provenance` și CLI `stage-d`), rulate pe ambii arbori (3.13.18), fiecare cu modulele importate din arborele propriu: **C 45 eșuate / 124 trecute / 1 omis**; **D 13 eșuate / 57 trecute + 2 erori de colectare (`test_stage_d4.py`)**. Testele eșuate și mesajele lor sunt aceleași pe codul nou și pe bază, identice și cu L15. Eșecurile C/D sunt preexistente, au diagnosticul deschis și nu sunt atribuite lui L16. Testele RESUME / proveniență din L02, L04, L12, L13 și L15 (`measure_dataset`, `load_measurement`, cache-ul de evenimente, reluarea checkpointului, producătorii) sunt incluse în cele 248. Etapele C și D rămân neaprobate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **AC-35, recuperarea unui payload vechi este o recalculare, nu o citire.** Ea este exactă numai pentru că stările fiecărui punct au fost stocate și se folosesc aceleași funcții. `causal` este dedus din configurație, pe care `describe` o urmează. Numărul de interpretări al unei stări ALTERNATIVES (detaliul `interpretations` din `crossres.classify`) nu există nici în descrierea dinainte de salvare, deci nu este nici stocat, nici recuperabil.
* **AC-36, invalidarea este explicită.** Implicit, un PCM schimbat oriunde în bază, inclusiv în afara selecției, blochează orice reluare. Este o restricție nouă pentru reluările limitate pe un corpus modificat. `invalidated_records` păstrează identitatea și metadatele vechi, nu măsurătoarea.
* **Bazele C scrise de L15 nu se mai reiau.** `compact` (producătorul brut) și `stored_diagnostics` (producătorul derivatelor) s-au schimbat, așa că AC-37 refuză reluarea. Citirea cere `derived=False` sau acceptarea explicită, iar diagnosticul primește statutul pentru payload vechi. Se remăsoară într-un director nou.
* **Seturile de evenimente și registrele de grupuri de dinainte de L16** sunt recolectate. Evenimentele brute din cache rămân reutilizabile, iar grupurile se examinează din nou.
* **Amprentele sunt ale surselor**, ca în D10 și L15: orice schimbare într-o definiție atinsă, inclusiv comentarii, schimbă producătorul. Eroarea este de partea recolectării, niciodată a certificării. Producătorul derivatelor include modulele de măsurare întregi, deci se schimbă și la orice schimbare a producătorului brut.
* **Digestul valorilor NPZ** (legarea `names`/`rows`/`cols`/`values`/`states` de rânduri) rămâne pentru L17 (DSR-25).
* **Experiment sau hardware:** NU NECESITĂ.

### L17 · DSR-25 (HIGH), EN-10 (HIGH), EN-34 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `61bed82` și codul `b7b725f`.
* **Commitul codului:** `56dc93d`. Registrul este actualizat în commitul următor.
* **Corectură de documentare la L16 (AC-35).** Formularea „P și Q nu se mai distingeau” din jurnal era imprecisă: după încărcare, P și Q păstrau numărători diferite de puncte nerezolvate (0 și 2). Defectul demonstrat este pierderea, la încărcare, a numărului de puncte ambigue, a distribuției pe rezoluții și a marcajului cauzal, adică a diagnosticului complet pe rezoluții. Rândul din jurnal, tabelul „înainte / după” al L16 și descrierea testului au fost corectate în consecință. Constatarea, implementarea și testele L16 nu se schimbă.
* **Constatările, confirmate prin rulare** pe `b7b725f` (Python 3.13.18, numai date sintetice). Fiecare defect a fost reprodus separat.
  * **DSR-25.** Corpusul D sintetic (`population_root`), rezoluția 16 ms, modul `isolated`. `EventSet` și `ContextTable` au fost colectate, salvate, apoi rescrise cu o singură modificare, cu aceleași nume de coloane, aceleași metadate și aceeași structură:
    * **`EventSet`:** o valoare (+1); două coloane de aceeași formă (același set de rânduri) permutate în `cols` (`isolated:res16:Lmed` ↔ `isolated:res16:Lmed_se`); rândurile a două segmente permutate în `rows`; o stare; două intrări `meta` permutate (asocierea rând ↔ segment). Toate cele 5 arhive s-au încărcat, `eventset_provenance` a dat **VERIFIED**, iar `analyze(provenance="require")` a rulat pe ele, cu raportul VERIFIED. Digestul setului (`eventset_digest`) diferea de cel original, dar nu era comparat cu nimic stocat;
    * **`ContextTable`:** o valoare; două coloane cu același suport permutate (valori și stări); două rânduri permutate; o stare. Toate cele 4 s-au încărcat, `verify_provenance` a dat **VERIFIED**, iar descriptorii C au intrat în analiză (VERIFIED);
    * cauza: `save` nu scria niciun digest al conținutului, iar `load` verifica numai clusterele (`check_eventset_structure`), nu dimensiunile, indicii sau valorile. Proveniența compara sursele și producătorii, nu valorile.
  * **EN-10.** Corpus `synth` (8 vorbitori, 8 kHz), aceeași configurație de căutare și aceeași versiune nominală a pachetului (2.6.2). Jurnalul sursă a fost scris cu altă `algorithm_revision` (`2.6.1-optimizer-before`), respectiv cu revizia ștearsă din metadate (jurnal dinaintea înregistrării reviziei):
    * `resume` pe sursă: refuzat (cod 2), conform criteriului RESUME;
    * `discover --inherit-results <sursa>`: **acceptat** (cod 0), cu **12 rezultate importate** în modul `inherited`, cu scorurile sursei. Jurnalul destinație purta revizia curentă (`2.6.2-adaptive-optimizer`) și nu păstra nicio urmă a reviziei sursei;
    * martor cu aceeași revizie: importul normal (18 rezultate).
  * **EN-34.** Același jurnal, un set independent extern sintetic (`synth`, 4 vorbitori, seed 7), un audit hook care înregistrează orice deschidere sau listare din directorul setului final:
    * blocarea `holdout_lock` era numai `{signature, dataset, external}`;
    * după fixare s-a schimbat în jurnal coeficientul `weights[0][0]` al clasificatorului (× 1,5), respectiv primul prag de decizie (+0,2). AST-ul și manifestul nu s-au schimbat. **Ambele modele au fost evaluate sub aceeași blocare**, fiecare cu **86 de accese** la fișierele setului final, iar `model_digest` din rezultat era diferit de cel al fixării.
* **Implementare.**
  * **DSR-25, `phonolab/provenance.py`, `phonolab/stage_d.py`, `phonolab/context.py`, `phonolab/cli.py`:**
    * `provenance.content_digest`: SHA-256 peste toate tablourile arhivei (nume, `dtype`, formă, octeți, în ordinea numelor; schema `npz-arrays-sha256-v1`). Tablourile `object` sunt refuzate. `EventSet.save` și `ContextTable.save` scriu `content_digest` și `content_scheme` în arhivă;
    * la încărcare, `check_content` recalculează digestul **înaintea** oricărei interpretări: nepotrivirea dă `EventSetIntegrityError` / `ContextIntegrityError` (CONTENT_DIGEST_MISMATCH); o schemă necunoscută sau un digest malformat sunt refuzate la fel;
    * verificarea structurală rulează la orice încărcare, cu sau fără digest: `check_eventset_arrays` (nume unice; `rows` / `cols` / `values` / `states` unidimensionale și de aceeași lungime; indici în interval; perechi (rând, coloană) unice; stări din mulțimea definită; subintervale pe rânduri existente) și `check_table_arrays` (forma matricelor față de nume și rânduri, stări, suport). Abaterea dă EVENTSET_STRUCTURE_INVALID / TABLE_STRUCTURE_INVALID;
    * arhiva încărcată poartă `integrity` (VERIFIED sau NOT_RECORDED). `eventset_provenance` și `verify_provenance` raportează `content`; o arhivă fără digest (scrisă înainte de L17) primește statutul **CONTENT_DIGEST_NOT_RECORDED**, deci nu este VERIFIED: `analyze(provenance="require")` o refuză, tabelul C nu este acceptat, iar `stage-d` recolectează setul de evenimente din cache-ul brut;
    * în `stage-d`, refuzul are loc la încărcare, deci înaintea analizei și înaintea oricărei atingeri a checkpointului;
    * `stage-d` (`phonolab/cli.py`) recitește setul de evenimente imediat după ce l-a colectat și salvat, deci analiza citește întotdeauna arhiva verificată, iar un set colectat acum și unul reutilizat exportă aceeași proveniență. Fără această recitire, prima rulare raporta `content: IN_MEMORY`, iar reluarea `VERIFIED`. Diferența a fost detectată de regresia L04 (reluarea după o schimbare numai a excluderilor trebuie să dea același rezultat ca o rulare de la zero), într-o primă rulare a regresiei, înainte de corectură;
    * `provenance.py` nu intră în închiderea niciunui producător, deci amprentele producătorilor nu se schimbă.
  * **EN-10, `phonolab/research.py`:**
    * `inherit_compatibility` compară versiunea și `algorithm_revision` ale jurnalului sursă cu ale codului care importă (COMPATIBLE, VERSION_DIFFERS, REVISION_UNKNOWN, REVISION_DIFFERS), adică același criteriu ca RESUME;
    * `discover` îl verifică **înainte** de a deschide jurnalul destinație, pentru un jurnal nou și pentru unul reluat. Refuzul numește ambele identități (o revizie lipsă apare ca „necunoscută (anterioară înregistrării)”) și indică reevaluarea explicită (`--from-results`);
    * un import acceptat înregistrează `inherited_identity`: sursa (jurnal, versiune, revizie), destinația (versiune, revizie) și numărul de rezultate importate.
  * **EN-34, `phonolab/research.py`:**
    * la fixare, `holdout_lock` conține și `model_digest` (digestul modelului complet: coeficienți, praguri, normalizare) și `decision_rule_digest` (calibrarea deciziei și vocabularul);
    * cu o blocare existentă, `independent_test` compară modelul candidatului cu cel fixat imediat după selecția candidatului și **înainte** de `load_dataset`. Un model schimbat este refuzat (FIXED_MODEL_CHANGED), fără nicio citire a setului final;
    * o blocare scrisă înainte de L17 (fără identitatea modelului) este completată din `independent.model_digest`, numai dacă rezultatul independent înregistrat are aceeași semnătură. Fără el, blocarea este refuzată (LOCK_WITHOUT_MODEL_IDENTITY). Completarea este marcată prin `model_identity_origin`;
    * tranzacția care scrie rezultatul verifică din nou blocarea stocată, inclusiv identitatea modelului.
  * Documentat în `docs/ARHITECTURA.md`. Pragurile și valorile implicite nu se schimbă.
* `tests/test_remediere_l17.py`: 10 funcții de test, 18 cazuri cu parametrizări, nou. Stimuli sintetici.
  * **DSR-25:**
    * 5 modificări ale `EventSet` (o valoare, două coloane de aceeași formă, rândurile a două segmente, o stare, asocierea `meta`) și 4 ale `ContextTable` (o valoare, două coloane, două rânduri, o stare), cu numele și metadatele originale: refuzate la încărcare cu CONTENT_DIGEST_MISMATCH. Controlul intact se încarcă VERIFIED, cu digestul neschimbat;
    * calea reală `stage-d`, după o rulare cu checkpoint: o valoare schimbată în NPZ-ul evenimentelor și o permutare de coloane în tabelul C opresc comanda (cod 2) fără ca analiza să fie apelată, fără director de ieșire și cu checkpointul octet cu octet neschimbat. Controlul intact se reutilizează, VERIFIED;
    * arhive fără digest: CONTENT_DIGEST_NOT_RECORDED în `eventset_provenance`, în raport și în `summary.json`; refuz cu `provenance="require"`; tabelul C neacceptat (cu digest: acceptat); o coloană în afara numelor este refuzată structural și fără digest; `stage-d` recolectează setul din cache (0 evenimente recalculate), iar noul NPZ este VERIFIED.
  * **EN-10:**
    * altă revizie și revizie necunoscută, aceeași versiune: `resume` și importul sunt refuzate (cod 2); jurnalul destinație nu este creat; mesajul conține ambele revizii; sursa rămâne neschimbată. Pe un jurnal destinație deja inițializat, importul prin API este refuzat fără nicio scriere (metadate și rezultate identice);
    * control cu aceeași revizie: importul acceptat, scorurile sunt ale sursei, `inherited_identity` COMPATIBLE cu ambele identități, iar jurnalul rezultat se poate relua.
  * **EN-34:**
    * coeficient schimbat, respectiv prag schimbat după fixare: refuz, **0 accese** la setul final, blocarea și rezultatul independent neschimbate;
    * control: modelul fixat, trecut prin `RecognizerModel.from_dict` / `to_dict` și JSON fără modificări, continuă evaluarea sub aceeași blocare, cu același raport;
    * blocare dinainte de L17: completată pentru același model; un model schimbat este refuzat fără acces; fără rezultat independent înregistrat, refuz fără acces.

#### Rezultatul pe codul corectat

Python 3.13.18, aceiași stimuli.

| Verificare | `b7b725f` | după L17 |
|---|---|---|
| DSR-25: `EventSet` cu o valoare, coloane, rânduri, o stare sau `meta` schimbate | încărcat, VERIFIED, analizat cu `provenance="require"` | refuzat la încărcare: CONTENT_DIGEST_MISMATCH |
| DSR-25: `ContextTable` cu o valoare, coloane, rânduri sau o stare schimbate | încărcat, VERIFIED, descriptorii C în analiză | refuzat la încărcare: CONTENT_DIGEST_MISMATCH |
| DSR-25: `stage-d` pe o arhivă modificată | rulat (cod 0) | cod 2 înaintea analizei; checkpoint neatins |
| DSR-25: arhivă intactă | VERIFIED | VERIFIED, reutilizată |
| DSR-25: arhivă fără digest | VERIFIED | CONTENT_DIGEST_NOT_RECORDED, exportat; recolectată |
| EN-10: import din altă revizie, aceeași versiune | acceptat, 12 rezultate, revizia sursei pierdută | refuzat (cod 2), destinația necreată |
| EN-10: import din jurnal cu revizie necunoscută | acceptat, 12 rezultate | refuzat (cod 2), destinația necreată |
| EN-10: aceeași revizie | importat | importat, `inherited_identity` COMPATIBLE |
| EN-34: coeficient schimbat după fixare | evaluat, 86 de accese la setul final | refuzat, 0 accese |
| EN-34: prag schimbat după fixare | evaluat, 86 de accese | refuzat, 0 accese |
| EN-34: model nemodificat sau restaurat | evaluat | evaluat, aceeași blocare (cu `model_digest`) |

* **Statică:**
  * `py_compile` trece pe Python 3.13 și pe 3.10.20 pentru fișierele modificate și pentru testele L17;
  * `pyflakes` nu raportează nimic pentru `provenance.py`, `stage_d.py`, `context.py`, `research.py`, `cli.py` și testele L17;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine.
* **Înainte de corecție** (testele L17 pe `b7b725f`, Python 3.10.20): **18 eșuate din 18.**
  * **15 eșecuri de comportament:**
    * `EventSet` modificat acceptat la încărcare (5) și `ContextTable` modificat acceptat (4);
    * `stage-d` rulează pe arhiva modificată (cod 0 în loc de 2);
    * arhiva fără digest este VERIFIED;
    * importul din altă revizie și din revizie necunoscută este acceptat (2);
    * modelul cu coeficient, respectiv prag schimbat este evaluat sub aceeași blocare (2).
  * **3 eșecuri de interfață:** controlul EN-10 (`inherited_identity` nu există), controlul EN-34 (blocarea nu are `model_digest`), blocarea dinainte de L17 (testul construiește blocarea veche din `model_digest`, care lipsește). Comportamentul controalelor (importul cu aceeași revizie, evaluarea modelului nemodificat) era corect pe bază.
* **După corecție:**
  * **18/18 L17** pe Python 3.13 și pe 3.10.20.
  * **266/266 pe Python 3.13.18 și pe 3.10.20 (cele 248 anterioare — L01–L16, L08b și N-5 — plus 18 L17), cu modulele importate din `phonolab-v2/`**
* **Regresie:** cod nou față de baza `b7b725f`, cu aceleași fișiere de test. NPZ, proveniență și RESUME: suitele etapelor C și D (`tests/test_stage_c*.py`, `tests/test_stage_d*.py`, care salvează și încarcă `EventSet` / `ContextTable`, verifică proveniența și rulează CLI `stage-d` cu checkpoint), rulate pe ambii arbori (3.13.18), fiecare cu modulele importate din arborele propriu: **C 45 eșuate / 124 trecute / 1 omis**; **D 13 eșuate / 57 trecute + 2 erori de colectare (`test_stage_d2.py`, `test_stage_d4.py`)**. Lista testelor eșuate este aceeași pe codul nou și pe bază, identică și cu L16. Eșecurile C/D sunt preexistente, au diagnosticul deschis și nu sunt atribuite lui L17. Import, extindere și evaluare independentă: suitele motorului (`test_pipeline`, `test_pipeline_overlap`, `test_research_audit`, `test_end_to_end`, `test_export`, `test_validation`): **101 trecute / 1 omis** pe ambii arbori. Testele RESUME / proveniență din L02, L04, L12, L13, L15 și L16 sunt incluse în cele 266; reluarea L04 după o schimbare numai a excluderilor (egală cu rularea de la zero) a detectat într-o primă rulare diferența de proveniență între setul colectat și cel reutilizat, corectată înainte de commit (secțiunea Implementare). Etapele C și D rămân neaprobate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Digestul stă în aceeași arhivă.** El detectează o arhivă modificată accidental sau parțial (o valoare, o permutare, o reordonare), nu o falsificare deliberată care rescrie și digestul. O semnătură sau un digest păstrat în afara arhivei ar fi necesare pentru acel caz și nu fac parte din L17.
* **Arhivele scrise înainte de L17** nu sunt reinterpretate: primesc CONTENT_DIGEST_NOT_RECORDED și nu mai trec drept VERIFIED. Seturile de evenimente se recolectează din cache-ul brut (fără recalculare). Tabelele C scrise înainte de L17 trebuie **remăsurate**: nu mai sunt acceptate în analiză.
* **Checkpointurile fazelor D** se invalidează la schimbarea codului `stage_d.py` (amprenta fazelor depinde de cod, ca în L15–L16), deci după L17 analiza D se reia de la zero.
* **EN-10, importul este acum mai strict.** Rezultatele altei revizii sau ale unei revizii necunoscute nu se mai importă; reevaluarea lor explicită (`--from-results`) rămâne calea pentru a le folosi. Un import cu altă versiune a pachetului (VERSION_DIFFERS) era deja refuzat, acum este refuzat înainte de crearea jurnalului destinație.
* **EN-34, blocările dinainte de L17** se completează numai din rezultatul independent înregistrat sub ele, cu aceeași semnătură. Fără acesta, modelul fixat nu poate fi demonstrat și evaluarea este refuzată; se fixează un model nou într-un jurnal nou. Blocarea, ca și digestul DSR-25, stă în același jurnal: o rescriere deliberată a ambelor nu este detectată.
* **Experiment sau hardware:** NU NECESITĂ.

### L18 · TS-07 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-11. Punct de plecare: registrul `f5a053d` și codul `56dc93d`.
* **Commitul codului:** `55cceb2`. Registrul este actualizat în commitul următor.
* **Constatarea, confirmată prin rulare** pe `56dc93d` (Python 3.13.18, numai date sintetice, modul `isolated`, un singur segment de 1 s la 16 kHz, PCM 16 biți).
  * **Stimuli.** O componentă sinusoidală de 1100 Hz (A = 0,25), singură în treimea ei de octavă, activă pe întregul segment, pe jumătate (0,25–0,75 s) și pe un sfert (0,375–0,625 s). Un ton de 450 Hz (A = 0,3), în altă bandă, prezent tot timpul, ține toate cadrele eligibile și în absența componentei urmărite. Rezoluția 32 ms (Blackman–Harris), 1000 de cadre, toate eligibile.
  * **Referința independentă**, calculată din semnalul sintetic fără codul de evenimente: STFT proprie (fereastra construită din coeficienți, completare cu zerouri la margini, normalizare Parseval proprie), puterea componentei A²/2 și energia benzii pe aceleași cadre, cu fracția din lobul ferestrei care ajunge efectiv în bandă (1,0 pentru 1100 Hz) și energia tonului de 450 Hz scursă în bandă (≈ 1,35·10⁻⁶, față de 0,03125). Pe suportul comun referința este **−0,000188 dB** pentru toate cele trei ocupări; pe cadrele acoperite integral de componentă dă aceeași valoare.
  * **Cadrele și ponderile folosite de codul vechi:**

| Caz | `Lb` vechi | numărător: cadre, ponderi | numitor: cadre, ponderi | referința definiției vechi | referința pe suport comun |
|---|---|---|---|---|---|
| 100 % | +0,013082 dB | 968 de puncte (0,017–0,984 s), mediana amplitudinilor | 1000 de cadre eligibile (0,000–0,999 s), 1/1000 | +0,013101 dB | −0,000188 dB |
| 50 % | +3,016926 dB | 471 de puncte (0,265–0,735 s), mediana | 1000 de cadre, 1/1000 | +3,016955 dB | −0,000188 dB |
| 25 % | +6,033909 dB | 221 de puncte (0,390–0,610 s), mediana | 1000 de cadre, 1/1000 | +6,033938 dB | −0,000188 dB |

  * Valoarea veche reproduce exact definiția veche (abatere ≤ 3·10⁻⁵ dB), deci defectul este în definiție, nu în calcul: numărătorul folosea numai cadrele cu punct valid, iar numitorul energia medie a benzii pe toate cadrele eligibile ale intervalului. Durata ocupării apărea ca dominanță (+3,02 dB la jumătate, +6,03 dB la un sfert). Chiar la 100 %, cadrele de la marginile înregistrării (ferestre completate cu zerouri, fără punct valid) intrau numai în numitor: +0,013 dB.
  * **Controlul cu două componente rezolvabile în aceeași bandă** (1070 Hz, A = 0,25, și 1190 Hz, A = 0,125; rezoluția 128 ms; puteri 0,03125 și 0,0078125, deci cote 80 % și 20 %): cod vechi −0,920 / −6,941 dB, față de referința pe suport −0,969 / −6,990 dB; cu componenta slabă pe jumătate: −0,468 / −6,489 dB, față de −0,605 / −6,990 dB (cadre: 659 și 385 de puncte, numitorul tot pe 1000 de cadre).
* **Definiția adoptată.** `Lb` măsoară cota de putere a componentei în banda ei, pe cadrele în care componenta este măsurată:
  * `Lb = 10·log10( Σ_S A_t²/2 / Σ_S E_band(t) )`, unde S este mulțimea cadrelor cu punct valid al componentei care sunt și eligibile (`alive`), A_t amplitudinea punctului, iar E_band(t) energia treimii de octavă a frecvenței mediane a componentei în cadrul t;
  * ambele sume au aceleași cadre și ponderi egale (medii aritmetice), deci raportul este o medie de puteri pe același suport;
  * valoarea **nu este plafonată la 0 dB**: o valoare peste 0 dB indică energie a componentei care nu ajunge în bandă (lobul ferestrei iese din bandă) sau o eroare de măsurare și rămâne vizibilă;
  * **nemăsurabil** (NaN, starea UNMEASURABLE, trăsătura D neemisă) când banda nu este separabilă la rezoluția dată, când suportul comun are mai puțin de `MIN_COMPONENT_POINTS` (3) cadre sau când energia benzii pe suport nu depășește pragul ei de artefact;
  * fără eroare standard: suportul și banda sunt selecții discrete, iar o eroare prin metoda delta nu este definită.
* **Implementare.**
  * **`phonolab/events.py`:**
    * `_band_masks(resolution)`: binurile fiecărei benzi separabile (lățime ≥ 2 lobi, limita superioară ≤ Nyquist), aceleași pentru `_bands` și pentru dominanță;
    * `band_frame_energies(resolution, frames)`: energia fiecărei benzi în fiecare cadru al intervalului (NaN pentru benzile neseparabile) și pragul ei de artefact pe cadru (cota pe bin a lui `floor_energy`, înmulțită cu numărul de binuri ale benzii, ca în `_bands`);
    * `band_dominance(points, amplitudes, band, bands, alive)`: suportul comun, starea nemăsurabilă și raportul definit mai sus. Întoarce și numărul de cadre ale suportului;
    * `_components` primește energiile pe cadre și `alive`, în locul mediei pe interval `band_abs_db`; `segment_events` le transmite;
    * `EVENTS_REVISION` = `D9-L18`. Cheile cache-ului de evenimente, revizia `EventSet` și `FEATURES_REVISION` se schimbă, deci nicio valoare veche nu este refolosită.
  * **`phonolab/uncertainty.py`:** nota `component:Lb` descrie noul estimand și motivul absenței erorii standard.
  * Documentat în `docs/ARHITECTURA.md`. Pragurile și valorile implicite nu se schimbă.
  * **Descriptorul `L−energy`** (`grammar.py`, `L{k}-energy`, „component vs global”) nu se schimbă: nivelul de vârf al componentei față de energia medie a intervalului pe toate cadrele eligibile. Are altă definiție și altă referință în dB (vârf față de RMS): pentru un sinus singur dă ≈ +3,01 dB plus efectul marginilor.
* **Urmărirea până în etapa D.** `Lb` din tabelul de componente devine proprietățile `isolated:res32:crank<k>:Lb` și `lrank<k>:Lb` din `segment_features`, cu starea PRESENT (1) și aceeași valoare; pe codul vechi aceleași proprietăți purtau ≈ +3 dB pentru componenta ocupând jumătate din interval.
* **Artefacte produse înainte de corecție**, verificate cu codul vechi real (worktree pe `56dc93d`): corpusul D sintetic (`population_root`), 32 ms, colectat în cache-ul SQLite și în NPZ-ul `EventSet` (46 de segmente, 12 valori `Lb`). Cu codul nou:
  * NPZ-ul vechi primește REVISION_CHANGED (`events_revision` D9 → D9-L18; `features_revision` se schimbă la fel);
  * `stage-d` raportează „provenance REVISION_CHANGED -> collected again”, recalculează toate cele 46 de evenimente (nicio intrare veche din cache nu are cheia nouă) și termină VERIFIED;
  * toate cele 12 valori `Lb` se schimbă (max |Δ| = 0,286 dB), iar setul recolectat este identic cu o colectare de la zero cu codul nou.
* `tests/test_remediere_l18.py`: 7 funcții de test, 10 cazuri cu parametrizări, nou. Numai stimuli sintetici; toleranța 0,01 dB fixată înainte de rulare.
  * componenta singură în bandă, pe întreg, jumătate și sfert: `Lb` egal cu referința independentă pe suport (≈ 0 dB);
  * fără plafonare: 1015 Hz, pe jumătate, cu lobul ieșind parțial din bandă (fracția ajunsă < 0,99): referința +0,419 dB, iar `Lb` o reproduce (> +0,05 dB);
  * două componente rezolvabile în aceeași bandă, ambele pe întreg și cea slabă pe jumătate: `Lb` egal cu referința; cotele 10^(Lb/10) recuperează 20 % și 80 %, cu suma 1 (±0,003); când cea slabă lipsește din jumătate din cadre, cota celei puternice pe suportul ei crește peste 80 %;
  * suport comun insuficient: componenta de 450 Hz (bandă neseparabilă) rămâne NaN și trăsătura `crank1:Lb` lipsește, deși `crank1:f` și `crank1:L` sunt prezente; `band_dominance` direct: 2 cadre comune, energie sub prag și bandă neseparabilă dau NaN;
  * proprietatea din etapa D egală cu valoarea din tabel, stare PRESENT;
  * `L−energy` egal cu referința lui proprie (±0,01 dB, ≈ 10·log10 2), în timp ce `Lb` ≈ 0 dB;
  * artefacte dinainte de L18: un cache și un `EventSet` produse cu revizia D9 și cu definiția veche nu sunt refolosite (REVISION_CHANGED, recolectare completă, VERIFIED, valori egale cu o colectare de la zero).

#### Rezultatul pe codul corectat

Python 3.13.18, aceiași stimuli.

| Caz | referința pe suport | `56dc93d` | după L18 |
|---|---|---|---|
| componentă singură, 100 % | −0,000188 dB | +0,013082 dB | −0,000042 dB |
| componentă singură, 50 % | −0,000188 dB | +3,016926 dB | −0,000044 dB |
| componentă singură, 25 % | −0,000188 dB | +6,033909 dB | −0,000046 dB |
| două componente, ambele întregi (80 % / 20 %) | −0,969 / −6,990 dB | −0,920 / −6,941 dB | −0,969 / −6,990 dB |
| două componente, cea slabă pe jumătate | −0,605 / −6,990 dB | −0,468 / −6,489 dB | −0,605 / −6,990 dB |
| rezoluția 16 ms (bandă neseparabilă) | — | NaN | NaN (nemăsurabil) |
| `EventSet` / cache scris înainte | — | — | REVISION_CHANGED, recolectat integral |

* **Statică:**
  * `py_compile` trece pe Python 3.13 și pe 3.10.20 pentru `events.py`, `uncertainty.py` și testele L18;
  * `pyflakes` (Python 3.13) nu raportează nimic pentru aceleași fișiere;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine.
* **Înainte de corecție** (testele L18 pe `56dc93d`, Python 3.10.20, importurile din arborele bazei): **10 eșuate din 10.**
  * **8 eșecuri de comportament:**
    * componenta singură: 50 % (+3,017 dB) și 25 % (+6,034 dB); la 100 %, abaterea +0,0133 dB depășește toleranța 0,01 dB (eșec marginal, dat de cadrele de margine incluse numai în numitor);
    * fără plafonare: +3,446 dB față de referința +0,419 dB;
    * două componente: abateri 0,049 dB (ambele întregi) și 0,137 dB (cea slabă pe jumătate);
    * proprietatea din etapa D poartă ≈ +3 dB;
    * testul `L−energy` eșuează numai la aserțiunea finală despre `Lb` (+0,0130 dB, marginal, din aceleași margini); partea `L−energy` trece pe bază, deci descriptorul nu s-a schimbat.
  * **2 eșecuri de interfață:** suportul insuficient (partea end-to-end trece pe bază: 450 Hz NaN, trăsătura absentă; apoi `band_dominance` nu există) și artefactele vechi (testul înlocuiește `band_dominance`, care nu există).
* **După corecție:**
  * **10/10 L18** pe Python 3.13 și pe 3.10.20.
  * **276/276 pe Python 3.13.18 și pe 3.10.20 (cele 266 anterioare — L01–L17, L08b și N-5 — plus 10 L18), cu modulele importate din `phonolab-v2/`**
* **Regresie:** cod nou față de baza `56dc93d`, cu aceleași fișiere de test. Benzi, evenimente, NPZ și proveniență: suitele etapelor C și D (`tests/test_stage_c*.py`, `tests/test_stage_d*.py`, care măsoară benzile și componentele, colectează și încarcă `EventSet`, verifică proveniența și rulează CLI `stage-d` cu checkpoint), rulate pe ambii arbori (3.13.18), fiecare cu modulele importate din arborele propriu: **C 45 eșuate / 124 trecute / 1 omis**; **D 13 eșuate / 57 trecute + 2 erori de colectare (`test_stage_d2.py`, `test_stage_d4.py`)**. Lista testelor eșuate este aceeași pe codul nou și pe bază, identică și cu L17. Eșecurile C/D sunt preexistente, au diagnosticul deschis și nu sunt atribuite lui L18; schimbarea definiției lui `Lb` și a reviziei evenimentelor nu a produs niciun eșec nou și nu a reparat niciunul. Suitele motorului (`test_pipeline`, `test_pipeline_overlap`, `test_research_audit`, `test_end_to_end`, `test_export`, `test_validation`): **101 trecute / 1 omis** pe ambii arbori. Testele de proveniență, RESUME și cache din L02, L04, L12, L13, L15, L16 și L17 sunt incluse în cele 276.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Banda este treimea de octavă a frecvenței mediane.** O componentă care se mișcă mult în frecvență poate ieși din bandă pe o parte din suport; energia ei de acolo nu intră în numărător ca energie a benzii, iar `Lb` poate depăși 0 dB. Valoarea nu este plafonată tocmai ca acest caz să rămână vizibil.
* **Media a înlocuit mediana** în numărător (necesar pentru ponderi compatibile cu numitorul), deci valoarea este mai puțin robustă la cadre aberante ale traiectoriei.
* **Fără eroare standard** pentru `Lb`: suportul și banda sunt selecții discrete.
* **Pragul de măsurabilitate al benzii** folosește cota uniformă pe binuri a pragului de artefact, ca `_bands`. Aceasta este exact ipoteza contestată de INT-06 (lotul L19) și se revizuiește acolo, pentru ambele utilizări.
* **`L−energy` rămâne descriptorul literal** cerut (vârf față de energia medie pe toate cadrele eligibile): pentru un sinus singur ≈ +3,01 dB plus efectul marginilor. Nu este un estimand de dominanță și nu trebuie comparat cu `Lb`.
* **Toate cache-urile de evenimente, `EventSet`-urile, registrele de grup și checkpointurile D** se recalculează după L18 (revizia D9-L18). Măsurătorile etapei C nu sunt afectate.
* **Experiment sau hardware:** NU NECESITĂ.

### L19 · AC-01 (HIGH), AC-03 (HIGH), INT-06 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-12. Punct de plecare: registrul `01aa9b4` și codul `55cceb2`.
* **Commiturile codului:** `d60deb4` (implementarea) și `3f0f39e` (corecția căii în flux, găsită la verificarea consumatorilor; vezi mai jos). Registrul este actualizat în commitul următor.
* **Reproducerile pe codul vechi** (`55cceb2`, worktree separat, Python 3.13.18, importurile verificate din arborele bazei, numai date sintetice). Fiecare problemă are propriul stimul.

#### AC-01 · borna erorii pentru ferestre cu ponderi negative

* **Stimul.** Fereastra flat-top a motorului, N = 512 (32 ms la 16 kHz). Construită independent din coeficienți, diferă de cea a motorului cu cel mult 4,4·10⁻¹⁶. Σw = 110,3764, Σ|w| = 128,7359, w[0] = −0,000421, minimul −0,0706. Pas Δ = 2⁻¹⁵, b = Δ/2.
  * La DC: e[n] = b·sign(w[n]).
  * La Nyquist: e[n] = b·sign(w[n]·(−1)ⁿ).
  * În ambele cazuri |e[n]| ≤ b, deci e este o eroare admisă de grilă.
* **Coeficientul DFT calculat independent**, ca Σ w[n]e[n]e^{−i2πkn/N}, fără codul de măsurare:
  * la DC și la Nyquist este exact b·Σ|w| = 0,0019644;
  * borna publicată de cod, (Δ/2)·Σw, este 0,0016842;
  * **borna nu acoperă coeficientul**, nici la DC, nici la Nyquist.
* **Diferența, exprimată separat în amplitudine și în putere:**

| Mărime | raport nouă / veche | creșterea bornei noi față de cea veche | deficitul celei vechi față de cea corectă |
|---|---|---|---|
| amplitudine | 1,166335 | +16,63 % | −14,26 % |
| putere | 1,360338 | +36,03 % | −26,49 % |

* **Martorul Hann** (ponderi nenegative, Σ|w| = Σw = 256): coeficientul atinge borna cu egalitate (raport 1,000000) la DC și la Nyquist; borna acoperă coeficientul.
* **End-to-end** (semnal mono pe grila Δ, cadrul 125): coeficientul DC flat-top este 0,0018129 (cod = calcul independent).
  * Valoarea se află între borna veche 0,0016842 și cea corectă 0,0019644.
  * Pe codul vechi coeficientul nu primea BELOW_FLOOR, iar singura cauză era `image`: o valoare explicabilă integral prin eroarea de format apărea deasupra pragului.
  * La Hann (0,0042187, peste borna 0,0039063) nimic nu este marcat.
* **Derivarea.** E_k = Σ w[n]e[n]e^{−i2πkn/N}, deci |E_k| ≤ Σ|w[n]|·|e[n]| ≤ b·Σ|w| pentru orice k (inegalitatea triunghiului). Egalitatea se atinge când e[n]·w[n]·e^{−i2πkn/N} are aceeași fază pentru toți n; la DC și Nyquist exponențiala este ±1, deci alegerile de mai sus o ating. Borna veche b·Σw este corectă numai dacă w ≥ 0.

#### AC-03 · grila observată și formatul original

* **Stimul.** Un PCM16 sintetic: 300·sin(2π·450t + 0,3) + 2·sin(2π·3000t), rotunjit la întreg, 0,5 s. Este decodat în două feluri:
  * container PCM16, prin /32768;
  * container float32, prin float32(x)/32768.
  * Valorile decodate sunt identice bit cu bit.
* **Pe codul vechi:**
  * `analyze` nu are niciun parametru de proveniență (`samples, sample_rate, config, engine, identity`);
  * 123 204 coeficienți primesc cauza `format`, toți numărați ca fizici și toți marcați BELOW_FLOOR; 1451 au `format` drept singură cauză;
  * în același timp, `format_interpretation` declară `original_format = NOT_CONFIRMED`: contradicția din audit;
  * cele două containere dau aceeași matrice de cauze și marcaje (digest 418df146a1074ee6).
* **Ce poate și ce nu poate justifica grila.** O grilă observată arată că valorile decodate sunt multipli ai lui Δ. Ea justifică prudență: o valoare sub borna grilei poate fi integral eroare de rotunjire, deci marcajul BELOW_FLOOR rămâne. Singură, grila nu dovedește cuantizarea semnalului la înregistrare. Același șir de valori poate veni dintr-un convertor pe 16 biți, dintr-unul pe 24 de biți cu biții de jos nuli, dintr-un câștig putere a lui 2 sau dintr-un semnal sintetic întreg.
* **Ce atestă metadatele din cazul pozitiv.** `QuantizationCertificate(step, samples_sha256, issuer, attests, processing_after_quantization)` declară (textul `QUANTIZATION_ATTESTATION`):
  * fiecare canal al eșantioanelor decodate este ieșirea directă a unui cuantizor uniform cu pasul `step` (scala completă 1, rotunjire la cel mai apropiat, eroare cel mult step/2 pe eșantion), aplicat semnalului înregistrat;
  * între acel cuantizor și valorile decodate nu există nicio operație: câștig, mixare, reeșantionare, filtrare, dither sau zgomot adăugat, re-codare.
* **Ce verifică `verify_quantization`** (stările CERTIFIED / NOT_PROVIDED / REJECTED, cu motiv):
  * SHA-256 al eșantioanelor (formă + octeți float64) este egal cu `samples_sha256`;
  * declarația este exact textul atestării;
  * lista de prelucrări ulterioare este goală;
  * pasul este o putere a lui 2 cu exponent negativ;
  * toate eșantioanele sunt pe grila pasului.
  * **Nu verifică adevărul declarației emitentului.** Certificatul este proveniență declarată, legată criptografic de eșantioane, nu o semnătură autentificată a unei terțe părți.
* **Consecința în cod:**
  * cauza fizică `format` apare numai sub un certificat acceptat;
  * altfel, aceiași coeficienți primesc cauza de interpretare `format_grid` (`CAUSE_GRID`, `INTERPRETATION_CAUSES`);
  * marcajul și motivul exportate (matricele `causes`/`flags`, `format_interpretation.original_format`, `rejection_summary.interpretation_only`) arată diferența.

| Caz (aceleași valori decodate) | verificare | `format` fizic | `format_grid` | BELOW_FLOOR | numai `format` / numai `format_grid` | `original_format` | digest cauze+marcaje |
|---|---|---|---|---|---|---|---|
| `55cceb2`, oricare container | — | 123 204 | — | 123 204 | 1451 / — | NOT_CONFIRMED | 418df146a1074ee6 |
| L19, PCM16 fără certificat | NOT_PROVIDED | 0 | 123 204 | 123 204 | 0 / 1451 | NOT_CONFIRMED | a89c8413ddedd5a0 |
| L19, float32 fără certificat | NOT_PROVIDED | 0 | 123 204 | 123 204 | 0 / 1451 | NOT_CONFIRMED | a89c8413ddedd5a0 |
| L19, PCM16 cu certificat | CERTIFIED | 123 204 | 0 | 123 204 | 1451 / 0 | CERTIFIED | 418df146a1074ee6 |

* Fără certificat, 121 167 din cei 123 204 coeficienți rămân fizici prin altă cauză (zgomot, imagine, necolinearitate). Ceilalți 2037 nu mai sunt numărați ca fizici. Cu certificat, clasificarea este identică cu cea veche (același digest), pentru că fereastra implicită are ponderi nenegative.
* **Certificatele respinse se comportă ca absente** (cauza `format_grid`, starea REJECTED cu motiv): digest diferit, pas care nu este putere a lui 2, pas mai grosier decât grila, prelucrare declarată după cuantizare, altă declarație.

#### INT-06 · energia erorii într-o bandă

* **Stimul.** Hann, 32 ms (N = 512, K = 257 de binuri), banda 12 = [1000, 1259,9) Hz cu m = 9 binuri (m/K = 0,035). Stereo pe grila Δ, analizat ca medie, deci b = Δ/2 exact:
  * g = Δ·[66, 33, −33, −66, −33, 33] repetat: un ton de 2666,7 Hz în altă bandă, exact pe grilă, care ține toate cele 1000 de cadre eligibile;
  * p = (Δ/2)·sgn₃(cos(2πn/14 + 0,1)), cu pragul 0,5: o eroare cu |p[n]| ≤ b, deci explicabilă integral prin eroarea admisă; fundamentala ei, 1142,86 Hz, cade în banda 12;
  * **perturbația concentrată:** canalul 2 = g + 2p, deci media = g + p;
  * **perturbația dispersată:** o permutare a lui p (sămânța 19), cu aceeași energie totală (media pătratică 0,71425·b² în ambele cazuri);
  * **controlul pozitiv:** Δ·round(8·cos(2πn/14 + 0,4)), cu energie de bandă clar măsurabilă.
* **Pe codul vechi:**
  * pragul benzii este cota uniformă F·m/K = 0,0700·b², unde F = `floor_energy` ≈ 2b²;
  * borna Parseval a erorii admise este 1,0000·b².

| Caz | energia proprie a benzii (×b²) | `55cceb2` | trăsătura D `band12_db` pe bază | L19 |
|---|---|---|---|---|
| fără perturbație | 0,0203 | UNMEASURABLE | (2, NaN) | UNMEASURABLE |
| p concentrat | 0,6865 | **PRESENT** | **(1, −41,02 dB)** | UNMEASURABLE |
| p dispersat | 0,0468 | UNMEASURABLE | (2, NaN) | UNMEASURABLE |
| control pozitiv | 123,28 | PRESENT, −18,54 dB | (1, −18,54 dB) | PRESENT, −18,5377 dB (identic) |

  * Cu aceeași energie totală, codul vechi declara PRESENT perturbația concentrată și UNMEASURABLE pe cea dispersată. Starea depindea de cum se distribuie o eroare admisă, nu de semnal.
  * Controlul are componenta de 1142,85 Hz cu `Lb` = 6,1323·10⁻⁵ dB, identic înainte și după.
* **Borna adoptată** (`surfaces.band_floor_energy`). Unitățile sunt cele ale lui `energy_spectrum`: |X_k|²·c_k/(N·Σw²), unde c_k = 1 la DC și Nyquist și 2 în rest, iar fiecare rând însumează media pătratică ferestruită. Pentru o eroare e cu |e[n]| ≤ b, banda B primește Σ_{k∈B} c_k|E_k|²/(NΣw²). Două borne sunt valabile:
  * **Parseval:** Σ_k c_k|E_k|² = NΣw²e² ≤ N·b²·Σw², deci banda primește cel mult b²: toată media pătratică a erorii poate cădea într-o bandă;
  * **pe bin** (AC-01): |E_k| ≤ bΣ|w|, deci banda primește cel mult (bΣ|w|)²·C_B/(NΣw²), cu C_B = Σ_{k∈B} c_k. Ramura aceasta este mai mică numai dacă C_B < NΣw²/(Σ|w|)²; pentru Hann asta înseamnă numai binul DC sau Nyquist singur, cu (2/3)b². Un singur bin interior dă (4/3)b².
  * **Rotunjirea transformatei** este mărginită de borna de precizie P a cadrului (o bornă a normei întregului vector de eroare): cel mult 2P² sau P²·C_B în bandă.
  * Cele două erori se adună în normă (inegalitatea triunghiului). Pragul benzii este:
    * `(min(b·√(NΣw²), bΣ|w|·√C_B) + min(√2·P, P·√C_B))² / (NΣw²)`;
    * banda este PRESENT numai dacă energia ei medie pe cadrele eligibile depășește media acestui prag pe aceleași cadre.
  * Fereastra și normalizarea sunt cele efective ale rezoluției (`resolution.window`, `spec.size`).
* **Nicio ipoteză stocastică.** Cota F·m/K ar presupune o eroare albă distribuită uniform pe binuri, deci un dither independent, care nu este demonstrat (`DITHER_STATUS` = NOT_PROVEN). Borna este deterministă și nu depinde de stimul.
* **Pragul `alive` și forma spectrală din etapa C** folosesc tot `floor_energy` (≈ 2b² ≥ b²) și nu se schimbă.

#### Implementare

* **`phonolab/measurement.py`:**
  * `Resolution.window_l1` = Σ|w|, `sample_error_bound` = b, `format_amplitude` = b·Σ|w| (AC-01);
  * `CAUSE_GRID` (256, `format_grid`) și `INTERPRETATION_CAUSES`; `CAUSE_FORMAT` (fizic) numai sub certificat, cu borna certificată (step/2 + rotunjirea float)·Σ|w|;
  * `QuantizationCertificate`, `QUANTIZATION_ATTESTATION`, `samples_digest`, `verify_quantization`, `NOT_PROVIDED_QUANTIZATION`; `analyze(…, quantization=None)`;
  * `format_interpretation` raportează `original_format` CERTIFIED sau NOT_CONFIRMED și cuantizarea originală;
  * `MEASUREMENT_REVISION` C8 → C9.
* **`phonolab/tracking.py`:** `rejection_summary` numără separat respingerile numai din interpretare (`interpretation_only`). Vârfurile respinse nu poartă cauze de format, pentru că un candidat trebuie să depășească `artifact_floor`; numărătoarea este pentru completitudine.
* **`phonolab/surfaces.py`:** `band_floor_energy` (derivarea de mai sus în docstring).
* **`phonolab/events.py`:**
  * `_bands` și `band_frame_energies` (coloana de prag folosită de `band_dominance`, deci de `Lb`) folosesc `band_floor_energy` în locul cotei uniforme;
  * `EVENTS_REVISION` D9-L18 → D9-L19.
* **`phonolab/causal.py`** (`3f0f39e`): `StreamFrames` (vederea `StreamAnalyzer.analysis_view`) poartă pe cadru `sample_error_bound` și `precision_floor`, ca `artifact_floor`, infinite pe rândurile goale.
  * Fără această corecție, `segment_events` pe vederea în flux, care mergea pe `55cceb2`, ridica AttributeError pe `d60deb4`.
  * Defectul a fost găsit prin rularea directă a consumatorului înainte de închiderea lotului.
* Documentat în `docs/ARHITECTURA.md`. Niciun prag configurabil nu s-a schimbat; bornele noi urmează numai din derivare.
* **Urmărirea până în D:**
  * starea benzii trece în `band_states` și apoi în proprietatea `isolated:res32:band12_db`: pe codul vechi (1, −41,02 dB) pentru perturbația concentrată, acum (2, NaN);
  * coloana de prag a `band_frame_energies` este condiția de măsurabilitate a lui `Lb`: pentru o componentă ipotetică pe toate cadrele perturbației concentrate, `Lb` devine nemăsurabil, deși energia benzii depășește cota uniformă veche;
  * în cazurile clar măsurabile, `Lb` și valoarea benzii sunt identice cu L18.
* **Cache-uri vechi.** Verificat cu codul vechi real: worktree pe `55cceb2` scrie evenimentele perturbației concentrate într-un `EventCache` (revizia D9-L18, banda 12 PRESENT).
  * Codul nou calculează altă cheie (revizia D9-L19 și MEASUREMENT_REVISION C9), deci intrarea veche nu este găsită.
  * `verify_producer` dă VERIFIED pentru noua revizie (intrările altor revizii nu contează).
  * Evenimentele recalculate au banda 12 UNMEASURABLE. Intrarea veche rămâne în fișier sub cheia ei, dar nu este refolosită.
  * Măsurătorile C (MEASUREMENT_REVISION C9) și amprentele producătorilor se recalculează, de asemenea.

#### Testele L19

* `tests/test_remediere_l19.py`: 21 de cazuri, nou. Numai stimuli sintetici. Toleranțele sunt fixate înainte de rulare: bornele exacte până la rotunjirea float64 (10⁻¹²), iar termenul de precizie sub 10⁻⁹ relativ.
* **AC-01:**
  * coeficientul flat-top în cazul cel mai defavorabil, acoperit la DC și la Nyquist;
  * martorul Hann neschimbat și atins;
  * coeficientul aflat între cele două borne (1,08 × borna veche) este marcat BELOW_FLOOR cu `format_grid` la flat-top; la Hann nu este marcat.
* **AC-03:**
  * grila decodată singură nu este cauză fizică;
  * certificatul face fizici exact aceiași coeficienți; cu un pas mai fin (2⁻¹⁶), coeficienții fizici și cei de interpretare sunt disjuncți, iar reuniunea lor este grila;
  * cinci certificate respinse se comportă ca absente;
  * clasificarea exportată.
* **INT-06:**
  * energia admisă în bandă nu este PRESENT, nici concentrată, nici dispersată;
  * controlul pozitiv este PRESENT, iar rezultatele L18 (valoarea benzii, `Lb`) sunt egale cu cele calculate sub regula veche;
  * borna recalculată independent: Parseval b² pentru banda 12 și (2/3)b² pentru binul DC;
  * efectul ajunge până la `band_dominance`;
  * evenimentele din cache scrise înainte de L19 nu sunt refolosite;
  * pe vederea în flux, borna și stările benzilor sunt egale cu cele offline.
* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20 pentru toate fișierele schimbate;
  * `pyflakes` (3.13) nu raportează nimic;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine.
* **Înainte de corecție** (testele L19 pe `55cceb2`, Python 3.10.20, importurile din arborele bazei): **15 eșuate, 6 trecute din 21.**
  * **6 eșecuri de comportament:**
    * AC-01 la DC și la Nyquist (raportul 1,166);
    * flat-top între borne (fără BELOW_FLOOR);
    * AC-03 fără certificat (cauza fizică `format` prezentă);
    * INT-06 concentrat (PRESENT);
    * INT-06 până la `band_dominance` (coloana de prag la cota veche, 1,63·10⁻¹¹ < b²).
  * **9 eșecuri de interfață:**
    * AC-03 cu certificat și cele cinci certificate respinse (parametrul `quantization` nu există);
    * clasificarea exportată (`CAUSE_GRID` lipsește);
    * borna derivată (`band_floor_energy` lipsește);
    * cache-ul (ținta `band_floor_energy` lipsește).
  * **6 controale trecute:**
    * Hann la DC, Hann la Nyquist, Hann între borne;
    * perturbația dispersată;
    * controlul pozitiv;
    * vederea în flux (pe bază ambele căi foloseau cota uniformă; testul eșuează numai pe `d60deb4`, cu AttributeError).
* **După corecție:**
  * **21/21 L19** pe Python 3.13 și pe 3.10.20.
  * 297/297 (276 anterioare + 21 L19) pe Python 3.13.18 și pe 3.10.20, pe `3f0f39e`, cu importurile verificate din arborele `phonolab-v2`. O primă rulare completă, pornită pe `d60deb4`, a dat pe 3.13 un eșec L04 (`test_resume_after_changing_only_the_exclusions_equals_a_run_from_scratch`, PRODUCER_CHANGED): `causal.py` face parte din închiderea modulelor de măsurare din amprenta producătorului de evenimente și a fost modificat (corecția `3f0f39e`) în timpul acelui test; garda de proveniență a refuzat corect setul. Testul trece izolat pe `3f0f39e`, iar suita a fost reluată integral pe arborele neschimbat
* **Regresie:** cod nou față de baza `55cceb2`, cu aceleași fișiere de test. Etapa C (`test_stage_c*.py`): 45 eșuate, 124 trecute, 1 omis pe ambele versiuni; etapa D (`test_stage_d*.py`): 13 eșuate, 57 trecute și 2 erori de colectare (`test_stage_d2.py`, `test_stage_d4.py`) pe ambele versiuni; regresia R (pipeline, suprapunere, audit, capăt la capăt, export, validare): 101 trecute, 1 omis pe ambele versiuni. Listele de eșecuri C și D sunt identice între codul nou și bază și identice cu cele de după L18; L19 nu adaugă și nu elimină niciun eșec. Eșecurile C și D rămân cele preexistente, cu diagnosticul deschis; etapele C și D rămân neaprobate

#### Limite rămase

Rezultatele negative sunt incluse.

* **Emitentul certificatului nu este verificabil.**
  * Legătura cu eșantioanele (SHA-256), textul declarației, pasul și grila sunt verificate; adevărul declarației nu este.
  * Nu există semnătură sau infrastructură de chei. Criteriul auditului („metadate autentificate”) este îndeplinit numai în sensul legăturii criptografice cu conținutul, nu al autentificării emitentului.
* **Corpusurile C și D nu au certificate**, deci toți coeficienții lor sub grilă primesc `format_grid`. Cauza fizică `format` nu mai apare acolo, iar marcajul BELOW_FLOOR rămâne. Rapoartele care numărau cauza fizică `format` se schimbă.
* **Certificatele nu sunt acceptate de `analyze_interior` și de calea în flux** (`StreamAnalyzer`). Acolo cuantizarea originală rămâne NOT_CONFIRMED.
* **Marcajul prudent BELOW_FLOOR rămâne pe borna grilei** chiar și cu certificat, când pasul certificat este mai fin decât grila observată. Cauza fizică folosește borna certificată, iar marcajul pe cea a grilei.
* **Borna pe bandă este deterministă și conservatoare:** pentru o bandă interioară este b², adică ≈ N/(4m) ori cota uniformă veche (≈ 14× pentru banda 12 la 32 ms). Benzile slabe, dar reale, sub b² devin UNMEASURABLE.
  * Nu există un model stocastic de dither. Modelul ar cere demonstrarea unui dither independent, care nu este demonstrabil din eșantioane (`DITHER_STATUS` NOT_PROVEN).
  * Ponderarea după lățimea benzii rămâne neimplementată, cum cere auditul pentru lipsa ipotezelor justificate.
* **Termenul de precizie** presupune că P mărginește norma întregului vector de eroare al transformatei, cum este definit `precision_floor`. Este o bornă a rotunjirii, nu o măsurare.
* **Pragurile flat-top cresc** cu 16,6 % în amplitudine și 36,0 % în putere. Coeficienții flat-top între cele două borne trec sub prag.
* **Reviziile C9 și D9-L19** invalidează toate cache-urile de măsurare și de evenimente, `EventSet`-urile, registrele de grup și checkpointurile D.
* **Experiment sau hardware:** NU NECESITĂ.

### L20 · AC-05 (HIGH), AC-13 (MEDIUM), AC-15 (HIGH) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-12. Punct de plecare: registrul `30dba57` și codul `3f0f39e`.
* **Commitul codului:** `0e9056d`. Registrul este actualizat în commitul următor.
* **Reproducerile pe codul vechi** (`3f0f39e`, worktree separat, Python 3.13.18, importurile verificate din arborele bazei, numai date sintetice). Fiecare problemă are propriul stimul.

#### AC-05 · energia nemăsurabilă devenea PRESENT

* **Stimul.** O înregistrare de 1 s la 16 kHz, pe grila PCM16:
  * ton 440 Hz de amplitudine 0,3 pe 0–0,3 s și ton 660 Hz pe 0,7–1 s;
  * tăcere digitală între ele;
  * pe 0,42–0,58 s, clicuri izolate de 1 LSB la fiecare 37 de eșantioane: energie nenulă, dar sub pragul cadrelor (`floor_energy`).
  * Intervalele măsurate în modul `internal`, la rezoluțiile 4, 8, 16, 32 și 64 ms:

| Interval | cadre (4 / 8 / 16 / 32 / 64 ms) | cadre eligibile | `3f0f39e`: `energy_db`, stare D | L20 |
|---|---|---|---|---|
| tăcere 0,31–0,41 s | 96 / 92 / 84 / 68 / 36 | 0 | **−3000,0 dB, PRESENT** la toate | NaN, UNMEASURABLE, DIGITAL_SILENCE |
| sub prag 0,43–0,57 s | 136 / 132 / 124 / 108 / 76 | 0 | **−3000,0 dB, PRESENT** la toate | NaN, UNMEASURABLE, BELOW_FLOOR |
| tăcere scurtă 0,40–0,41 s | 6 / 2 / 0 / 0 / 0 | 0 | −3000 PRESENT la 4 și 8 ms; NaN UNMEASURABLE la 16–64 ms | UNMEASURABLE peste tot: DIGITAL_SILENCE la 4 și 8 ms, NO_FRAMES la 16–64 ms |
| ton 0,05–0,25 s (control) | 196 / 192 / 184 / 168 / 136 | toate | −13,468 dB, PRESENT | identic |
| mixt 0,20–0,40 s (ton, apoi tăcere) | 196 / 192 / 184 / 168 / 136 | 99 / 99 / 99 / 98 / 97 | media cadrelor eligibile (de ex. 16 ms: −13,810 dB; media tuturor cadrelor ar fi −16,502 dB) | identic |

* **Pe codul vechi:**
  * valoarea de rezervă `10·log10(max(0, 1e-300))` = −3000 dB trecea testul `np.isfinite` din `segment_features`, deci intervalul fără nicio măsurătoare validă primea PRESENT;
  * intervalul fără niciun cadru primea NaN, UNMEASURABLE: două absențe ale măsurării aveau stări diferite;
  * pe intervalul de tăcere, gramatica genera **10 relații** cu intrări `energy_db` (de ex. `internal:res4~res8:energy_db`, ambele intrări −3000).
* **Pe ce cadre se calculează energia.** Pe intervalul mixt, energia raportată este media energiei cadrelor eligibile (energie > `floor_energy`), recalculată independent din analiza intervalului; `alive_fraction` arată fracția care a contribuit (de ex. 99/184 la 16 ms). Regula nu se schimbă în L20.
* **Remedierea.** `events.interval_energy(energy, alive)`: cu cel puțin un cadru eligibil, `10·log10(mean(energy[alive]))`, fără motiv; altfel NaN și un motiv din `ENERGY_REASONS`:
  * `NO_FRAMES`: intervalul nu are niciun cadru la rezoluția respectivă;
  * `DIGITAL_SILENCE`: toate cadrele au energie exact 0;
  * `BELOW_FLOOR`: există energie nenulă, dar niciun cadru nu depășește pragul.
* **Transportul stării.** Motivul (`energy_reason`) este salvat în evenimente. `stage_d.collect_events` îl adună în `EventSet.stats["energy_unmeasurable"]`; `energy_unmeasurable_summary` dă numărătorile pe trăsătură și motiv; raportul D (`report["energy_unmeasurable"]`, `summary.json`) și exportul `energy_unmeasurable.csv` (segment, etichetă, trăsătură, motiv) îl păstrează. Relațiile gramaticii cu intrări `energy_db` sunt UNMEASURABLE pe aceste rânduri (verificat pe `isolated:res16~res32:energy_db`).
* **Celelalte locuri cu `max(…, 1e-300)` din `events.py`**, clasificate:
  * SNR-ul vârfului, puterea benzii după testul de prag, amplitudinile vârfurilor acceptate, valoarea după `|S| > 2·sd` și suma coerentă primesc numai valori deja testate, deci nu pot transforma o absență a măsurării într-o valoare;
  * nivelul predicției pe fereastra lungă nu mai folosește `max`: un punct cu Σwa ≤ 0 este omis (AC-15, mai jos).

#### AC-13 · toleranța de localizare presupunea PCM16

* **Stimul.** O sursă de 0,3 s cu un fragment de 640 de eșantioane (40 ms) declarat la eșantionul 1600 și o a doua copie la 2300 (700 de eșantioane mai departe, în fereastra de căutare de 50 ms). Aceeași configurație de localizare (`tolerance_lsb = 2`, aceeași fereastră) pentru PCM8, PCM16, PCM24 și float32. Diferența δ: 1 LSB al formatului pentru PCM16 și PCM8; 100 LSB24 (= 0,39 LSB16) pentru PCM24 și float32. Toleranța veche fixă, 2/32768 = 6,1·10⁻⁵, acceptă orice δ ≤ 2 LSB16.

| Format | potrivire exactă la A | A diferă cu δ, copie identică la B | A +1 unitate, B −1 unitate (ambele plauzibile) | numai A, cu δ |
|---|---|---|---|---|
| PCM16, `3f0f39e` | A `exact` | **A `exact`** | **A `exact`** | **A `exact`** |
| PCM16, L20 | A `exact` | B `searched` (A listată în `within_tolerance_elsewhere`) | `location_ambiguous` [1600, 2300] | A `approximate` (1 unitate) |
| PCM24, `3f0f39e` | A `exact` | **A `exact`** | **A `exact`** | **A `exact`** |
| PCM24, L20 | A `exact` | B `searched` | `location_ambiguous` | negăsit (100 LSB24 > 2) |
| float32, `3f0f39e` | A `exact` | **A `exact`** | **A `exact`** | **A `exact`** |
| float32, L20 | A `exact` | B `searched` | `location_ambiguous` | negăsit |
| PCM8, `3f0f39e` | A `exact` | B `searched` | **negăsit** | **negăsit** |
| PCM8, L20 | A `exact` | B `searched` (A în `within_tolerance_elsewhere`) | `location_ambiguous` | A `approximate` (1 unitate) |

* **Pe codul vechi:** o diferență de 100 LSB24 primea `exact` la PCM24 și float32, o copie identică aflată la 700 de eșantioane pierdea în fața copiei declarate neidentice, iar două poziții la fel de plauzibile erau rezolvate tacit în favoarea declarației. La PCM8 toleranța era 1/128 dintr-un LSB, deci o diferență de 1 LSB8 nu era găsită.
* **Unitatea toleranței** (`context.format_unit`), justificată de informația disponibilă despre fiecare format:
  * **PCM întreg:** LSB = 2^−(b−1), cu b biții valizi din antetul WAV (dacă sunt declarați și ≤ biții containerului), altfel biții containerului. Valorile decodate sunt pe această grilă prin construcția decodării;
  * **float (IEEE):** `np.spacing` al tipului containerului (float32 sau float64) la fiecare eșantion: cea mai mică schimbare pe care fișierul o poate reprezenta acolo;
  * **sursă și segment în formate diferite:** la fiecare eșantion, unitatea mai grosieră dintre cele două (verificat: sursă PCM24, segment PCM16 → unitatea PCM16).
  * **Distincția din L19:** unitatea este o proprietate a datelor disponibile (antetul și valorile decodate), nu a cuantizării originale. Localizarea compară fișiere stocate, deci reprezentarea fișierelor stocate este precizia relevantă; despre cuantizarea la înregistrare nu se afirmă nimic (rămâne NOT_CONFIRMED fără certificat).
  * Pentru PCM16, toleranța în valoare absolută rămâne 2/32768, ca înainte.
* **Stările localizării** (`LOCATION_STATES`):
  * `exact`: segmentul este identic, eșantion cu eșantion, la poziția declarată;
  * `searched`: o singură poziție identică în fereastra de căutare (decide și când alte poziții sunt doar în toleranță; acestea sunt listate);
  * `approximate`: nicio poziție identică, iar poziția declarată este singura în toleranță;
  * `searched_approximate`: nicio poziție identică și o singură poziție în toleranță, alta decât cea declarată;
  * `declared`: localizarea nu a fost verificată (calea fără sursă), neschimbat.
  * Mai multe poziții identice, sau mai multe în toleranță fără niciuna identică, dau excluderea `location_ambiguous`, cu pozițiile candidate: semnalul nu decide între ele, iar declarația nu este dovadă.
  * Căutarea este exhaustivă: toate decalajele din fereastră.
* **Proveniența.** Rândul C poartă `verification`, potrivirea (`identical` / `within_tolerance`) și toleranța (unitatea și formatul sursei și al segmentului) în JSON-ul de proveniență. `verification` intră în `PROVENANCE_ROW_FIELDS`, deci un rând de tabel C cu altă stare decât setul de evenimente nu mai este VERIFIED.
* **`CONTEXT_REVISION` rămâne C4.** Localizarea alege intervalul, dar nu schimbă măsurarea lui; cheile de măsurare depind de PCM-ul intervalului și de configurație, iar amprenta producătorului de măsurători este aceeași pe codul vechi și pe cel nou (`fcf3df3630448aab`). Un segment a cărui poziție se schimbă are alt PCM, deci altă cheie.

#### AC-15 · predicția multirezoluție pierdea ponderile negative

* **Stimul.** Fereastra A flat-top a motorului, N = 1024 (64 ms la 16 kHz), centrată la 0,5 s: 577 de eșantioane negative, Σw = 220,7528, Σ|w| = 257,4726, suma ponderilor pe pozițiile negative −18,3599, w(0) = −0,000421. Componentă de 1000 Hz, amplitudine 0,2 și fază 0,3, modulată numai pe pozițiile negative ale flat-top. Punctele ferestrei scurte B sunt la fiecare eșantion, deci suma directă pe eșantioanele ferestrei reale, C = Σ w[n]·a[n]·e^{iψ[n]} / Σw, calculată independent de cod, este referința.

| Semnal (SNR 60 dB) | referință directă: amplitudine / fază | `3f0f39e`: predicție | eroare veche | L20: predicție |
|---|---|---|---|---|
| amplitudine modulată | Σwa/Σw = 0,186693; arg C = 0,3 | 0,2; 0,3 | **+7,13 % (+0,598 dB)** | 0,186693; coeficientul complex egal cu suma directă (≤ 3·10⁻¹⁷) |
| fază modulată | 0,2; arg C = 0,26055 | 0,2; 0,3 | **+0,0395 rad (28,5 σ)** | coeficient complex egal cu suma directă; faza nepredictibilă (cele două modele de fază nu concordă), ca la Hann și Blackman–Harris |
| ambele | 0,186693; 0,22474 | 0,2; 0,3 | **+0,4045 dB față de \|C\|; +0,0753 rad (54 σ)** | idem |
| Hann (control), aceleași modulații | Σwa/Σw, arg C | egale cu referința | 0 | identic cu vechiul |
| Blackman–Harris (control) | | egale până la 1,4·10⁻⁸ | | egale până la 10⁻¹⁶ |

* **Remedierea.** `_window_shape` întoarce fereastra cu semn. Predicția folosește toate punctele cu w ≠ 0: amplitudinea Σwa/Σw și coeficientul complex Σw·a·e^{iψ}/Σw (nou, `coefficient`). Un punct cu Σwa ≤ 0 nu are nivel și este omis.
* **Distincția față de AC-01.** În predicție, semnul ponderilor se păstrează, pentru că coeficientul FFT real le include cu semn. În bornele predicției se folosește modulul: SD-ul amplitudinii este Σ|w|·sd_a/Σw, iar SD-ul fazei folosește tot |w|. Raportul sd_L/borna veche este 1,16634 la flat-top (Σ|w|/Σw) și 1 la Hann.
* **Suportul ferestrei.** Intervalul [t_A − T/2, t_A + T/2) este decis pe indicii cadrelor B (semideschis, cu garda de 10⁻⁹ cadre deja existentă), iar u este limitat la [0, 1]. Pe codul vechi, un u rotunjit la −4,4·10⁻¹⁶ elimina eșantionul u = 0, iar suportul era închis la u = 1; cu suportul închis, diferența față de suma directă era de până la 2,5·10⁻⁸ la flat-top. Pentru Hann (w = 0 la capete) nu se schimbă nimic; pentru Blackman–Harris se schimbă numai capătul (w(0) = 6·10⁻⁵).
* **Urmărirea până la corespondența multirezoluție.** Pe stimulul cu amplitudine modulată, testul de corespondență a traiectoriilor dădea pe codul vechi χ²/df = 2804,98/3; acum < 10⁻⁶.

#### Implementare

* **`phonolab/events.py`:**
  * `ENERGY_REASONS`, `interval_energy`; `segment_events` salvează `energy_db` și `energy_reason`; intrarea fără cadre are `NO_FRAMES`;
  * `_window_shape` cu semn; `_long_window_prediction` cu ponderi cu semn, `coefficient`, SD-uri cu |w|, suport semideschis;
  * `EVENTS_REVISION` D9-L19 → D9-L20.
* **`phonolab/context.py`:** `format_unit`, `_offset_ratios` (căutare exhaustivă vectorizată), `_locate` cu unitatea formatului și stările de mai sus, `LOCATION_STATES`, `LOCATION_AMBIGUOUS`; `load_context` calculează unitatea sursei și a segmentului și scrie potrivirea și toleranța în proveniență; `verification` în `PROVENANCE_ROW_FIELDS`.
* **`phonolab/stage_d.py`:** colectarea motivelor în `collect_events`, `energy_unmeasurable_summary`, `report["energy_unmeasurable"]`, `energy_unmeasurable.csv` în `write_report`.
* Documentat în `docs/ARHITECTURA.md`. Niciun prag configurabil nu s-a schimbat (`tolerance_lsb` rămâne 2, acum în unitatea formatului).
* **Cache-uri.** Verificat cu codul vechi real: worktree pe `3f0f39e` scrie evenimentele intervalului de tăcere într-un `EventCache` (revizia D9-L19, −3000 dB la toate rezoluțiile) și măsurătorile C ale unui corpus sintetic (24 de intrări) într-un `MeasureCache`.
  * Codul nou calculează altă cheie de evenimente (revizia D9-L20), deci intrarea veche nu este găsită; `verify_producer` dă VERIFIED; evenimentele recalculate au NaN cu DIGITAL_SILENCE. Intrarea veche rămâne în fișier sub cheia ei, dar nu este refolosită.
  * Măsurătorile C sunt refolosite integral (24 refolosite, 0 recalculate), cu producătorul VERIFIED (C9|C7|C4): valorile lor nu se schimbă.
  * Amprenta producătorului de evenimente (643d… → 5af9…) și cea a trăsăturilor (7a3b… → 6bdb…) se schimbă, deci `EventSet`-urile și checkpointurile D se recalculează. Tabelele C deja scrise trebuie reverificate: proveniența lor compară acum și `verification`.

#### Testele L20

* `tests/test_remediere_l20.py`: 30 de cazuri, nou. Numai stimuli sintetici. Toleranțele sunt fixate înainte de rulare: sumele pe aceleași eșantioane egale până la rotunjirea float64 (10⁻¹² relativ), energiile tonului la 0,01 dB.
* **AC-05:**
  * cadre fără energie măsurabilă: tăcere și sub prag, UNMEASURABLE cu motivul propriu;
  * intervalul fără cadre și cel cu cadre tăcute au motive diferite;
  * controlul tonului măsurabil;
  * intervalul mixt: media cadrelor eligibile, recalculată independent;
  * calea D completă: `EventSet`, relația `isolated:res16~res32:energy_db`, `stats`, raportul, `summary.json` și `energy_unmeasurable.csv`;
  * evenimentele din cache scrise înainte de L20 nu sunt refolosite.
* **AC-13:**
  * unitatea urmează containerul (PCM8/16/24, float32);
  * copia identică este aleasă înaintea copiei apropiate de la poziția declarată (PCM16, PCM24, float32);
  * două poziții plauzibile sunt ambigue (PCM16, PCM24, float32);
  * controlul potrivirii exacte, în patru formate;
  * 100 LSB24 nu este exact (PCM24, float32); 1 LSB8 este aproximativ; formatele mixte folosesc unitatea mai grosieră;
  * starea localizării face parte din proveniența tabelului C.
* **AC-15:**
  * predicția flat-top este egală cu suma directă (amplitudine, fază, ambele);
  * controlul Hann neschimbat și egal cu suma directă;
  * stimulul este sensibil la ponderile negative (regula veche dă erorile 0,0713 și 0,0395 rad);
  * bornele predicției folosesc modulul ponderilor;
  * efectul ajunge la testul de corespondență a traiectoriilor.
* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20 pentru toate fișierele schimbate;
  * `pyflakes` (3.13) nu raportează nimic;
  * modulele se importă din arborele curent (`phonolab-v2/`), verificat cu pluginul de origine.
* **Înainte de corecție** (testele L20 pe `3f0f39e`, Python 3.10.20, importurile din arborele bazei): **22 eșuate, 8 trecute din 30.**
  * **18 eșecuri de comportament** (AC-05: 3, AC-13: 11, AC-15: 4):
    * AC-05 tăcere și sub prag (−3000 dB PRESENT); motivele (tăcerea cu cadre primea −3000 dB PRESENT, nu un motiv);
    * AC-13: copia apropiată aleasă în locul celei identice (3 formate: 1600 `exact` în loc de 2300 `searched`); ambiguitatea rezolvată tacit (3 formate); 100 LSB24 `exact` (2 formate); 1 LSB8 negăsit; formatele mixte `exact` în loc de `approximate`; proveniența tabelului (VERIFIED cu altă stare);
    * AC-15: amplitudinea și cazul combinat (0,2 în loc de 0,18669); raportul bornelor (1,0 în loc de 1,1663); corespondența traiectoriilor (χ² 2804,98 la 3 grade de libertate).
  * **4 eșecuri de interfață** (AC-05: 2, AC-13: 1, AC-15: 1): calea D a AC-05 (`energy_unmeasurable_summary` lipsește); cache-ul AC-05 (`interval_energy` lipsește); `format_unit` lipsește; AC-15 faza (cheia `coefficient` lipsește; eroarea de fază a codului vechi, 0,0395 rad, este arătată de reproducere și de testul de sensibilitate).
  * **8 controale trecute:** tonul măsurabil, intervalul mixt, Hann, sensibilitatea stimulului și potrivirea exactă în patru formate.
* **După corecție:**
  * **30/30 L20** pe Python 3.13.18 și pe 3.10.20.
  * **327/327** (297 anterioare + 30 L20) pe Python 3.13.18 (59 min) și pe 3.10.20 (89 min), pe `0e9056d`, într-un worktree separat care nu s-a schimbat pe toată durata rulării (verificat la final: același commit, fără modificări), cu importurile verificate din arborele lui. În timpul rulării nu s-a modificat niciun fișier al arborelui testat.
* **Regresie:** cod nou (`0e9056d`) față de baza `3f0f39e` (worktree pe `30dba57`), cu aceleași fișiere de test, pe Python 3.13.18. Etapa C (`test_stage_c*.py`): 45 eșuate, 124 trecute, 1 omis; etapa D (`test_stage_d*.py`): 13 eșuate, 57 trecute și 2 erori de colectare (`test_stage_d2.py`, `test_stage_d4.py`: nume importate care nu există, preexistente); regresia R (pipeline, suprapunere, audit, capăt la capăt, export, validare): 101 trecute, 1 omis. Listele de eșecuri C și D sunt identice între codul nou și bază și identice cu cele de după L19; L20 nu adaugă și nu elimină niciun eșec.
  * **Regresia pe cele trei zone, consemnată separat.** O rulare suplimentară a testelor C și D pe codul nou, cu un plugin care înregistrează ce teste execută efectiv funcțiile schimbate (învelitori pe atributele modulelor; fișierele sursă și amprentele neschimbate), a dat același rezultat (58 eșuate = 45 C + 13 D, 181 trecute, 1 omis, 2 erori, aceeași listă):
    * **aliniere** (`context._locate`): 9 teste (4 în `test_stage_c2.py`, 5 în `test_stage_c_context.py`), toate trecute pe codul nou și pe bază;
    * **energie** (`events.interval_energy`): 7 teste (`test_stage_d.py` 3, `test_stage_d3.py` 1, `test_stage_d5.py` 3); 3 trecute și 4 eșuate, aceleași 4 pe bază, cu aceleași motive (fereastra de măsurare neînregistrată, D9; trăsătura `isolated:res32:crank1~2:rph_s` lipsă; tripletul `crank1~2~4:sr` negenerat; evenimente indexate fără unități), deci eșecuri preexistente, fără legătură cu energia;
    * **corespondența multirezoluție** (`events._long_window_prediction`): un singur test o atinge (`test_orchestrator_end_to_end_on_synthetic_events`), eșuat și pe bază cu același motiv (D9, înaintea comparației); celelalte teste de corespondență sunt în `test_stage_d2.py` și `test_stage_d4.py`, care nu se colectează. **Rezultat negativ:** suita C/D existentă nu verifică practic corespondența multirezoluție; acoperirea ei pentru AC-15 vine numai din testele L20.
  * Eșecurile C și D rămân cele preexistente, cu diagnosticul deschis; etapele C și D rămân neaprobate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **Amplitudinea prezisă rămâne fără fază:** Σwa/Σw. Diferă de |C| când faza variază pe fereastră, pentru orice fereastră (de ex. Hann cu fază modulată: +0,205 dB față de |C|). Coeficientul complex este exact; comparația de amplitudine nu folosește încă |coefficient|.
* **Blackman–Harris:** predicția se schimbă numai la capătul ferestrei, cu cel mult 1,4·10⁻⁸ relativ.
* **Căutarea exhaustivă** costă aproximativ (2·search + L)·L operații pentru fiecare segment care nu este identic la poziția declarată.
* **O poziție declarată identică într-o sursă periodică** primește `exact` fără căutarea altor poziții identice.
* **O localizare ambiguă exclude segmentul**; un segment numai din zerouri, deplasat față de declarație, devine ambiguu.
* **Energia intervalului mixt** folosește numai cadrele eligibile; fracția lor este raportată, dar valoarea nu este o medie pe tot intervalul.
* **Emitentul și cuantizarea originală** rămân necunoscute: unitatea toleranței este cea a fișierului stocat.
* **Revizia D9-L20** invalidează cache-urile de evenimente, `EventSet`-urile și checkpointurile D; măsurătorile C rămân valabile.
* **Experiment sau hardware:** NU NECESITĂ.

### L21 · AC-02 (HIGH), AC-23 (MEDIUM), AC-34 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-12, după diagnosticul eșecurilor C/D (`db47a9e`). Punct de plecare: registrul și codul de la `43b33c0` (codul `0e9056d`, L20).
* **Commitul codului:** `d3b04e6`. Registrul este actualizat în commitul următor.
* **Reproducerile pe codul vechi** (`43b33c0`, worktree separat, Python 3.13.18, importurile verificate din arborele bazei, numai date sintetice). Fiecare problemă are propriul stimul și o referință independentă.

#### AC-02 · puterea și avansul de fază calculate în precizie simplă

* **Stimul.** Ton de 1000 Hz, fază 0,4, 4000 de eșantioane la 16 kHz, fereastra Hann N = 512 (32 ms), configurația `precision="float32"` și motorul float32. Câștigurile: 10⁻²⁶ și 10¹⁸ (eșantioanele sunt finite și nenule în float32), plus controalele 10⁻²⁰ și 0,3. **Referința independentă:** FFT-ul float64 (`np.fft.rfft`) al acelorași cadre, cu fereastra din definiția motorului, și avansul de fază din același FFT pe cadrele deplasate cu un eșantion.

| Câștig | \|X\| la binul tonului | `43b33c0`: puterea | referința float64 | `43b33c0`: validitate / `frequency_lag` / `frequency` | L21 |
|---|---|---|---|---|---|
| 10⁻²⁶ | 1,28·10⁻²⁴ | **0** în toate cadrele | 1,6384·10⁻⁴⁸ | **0 % valide; NaN 100 % / NaN 100 %** | 1,6384·10⁻⁴⁸ (eroare relativă 9,9·10⁻⁸), 100 % valide, `frequency_lag` 999,9998 Hz, `frequency` 1000,0 Hz |
| 10¹⁸ | 1,28·10²⁰ | **inf** în toate cadrele | 1,6384·10⁴⁰ | valide, dar `frequency_lag` **2000 Hz** (referința 1000 Hz) | 1,6384·10⁴⁰ (eroare relativă 5,2·10⁻⁸), `frequency_lag` 999,9999 Hz |
| 10⁻²⁰ (control) | 1,28·10⁻¹⁸ | 1,63839978·10⁻³⁶ | 1,6384·10⁻³⁶ | valide, 1000,0001 Hz | 1,63839984·10⁻³⁶ (diferență în a șaptea cifră, rotunjirea float32 a pătratului) |
| 0,3 (control) | 38,4 | 1474,56014 | 1474,56 | valide, 1000,0000 Hz | identic până la rotunjirea float32 |

* **Prima operație care pierde informație.**
  * Pentru putere: `measurement.py:785` (`Resolution.power`), pătratul `self.X.real ** 2` al unui coeficient complex64. La 10⁻²⁶, partea reală (≈1,2·10⁻²⁴) este reprezentabilă, dar pătratul ei (1,39·10⁻⁴⁸) este sub cel mai mic subnormal float32 (≈1,4·10⁻⁴⁵) și devine 0. La 10¹⁸ pătratul (1,39·10⁴⁰) depășește maximul float32 (≈3,4·10³⁸) și devine inf. Conversia `.astype(np.float64)` vine după pierdere.
  * Pentru avansul de fază: `measurement.py:802` (`frequency_lag`), produsul `self.X * np.conj(self.Xp)` în complex64. La 10⁻²⁶ produsul este 0 (unghiul nu mai este definit, iar punctul era oricum invalid prin putere); la 10¹⁸ produsul este inf + inf·i, iar `np.angle` dă π/4, adică 2000 Hz la 16 kHz.
  * `frequency` (`Xd/X`) și `time_shift` (`Xt/X`) deveneau NaN numai prin masca de validitate. Împărțirea complexă a NumPy nu formează pătrate; le-am promovat totuși, pentru același tip de calcul în toate produsele coeficienților.
* **Celelalte produse verificate:** `energy_spectrum` (`surfaces.py:171–175`) folosește `Resolution.power`, deci este corectat odată cu ea. Amplitudinea vârfului (`measurement.py`, `2·|X|/|W|`) folosește `np.abs` pe complex64, adică `hypot`, fără pătrate intermediare. Faza vârfului și potrivirea chirpului înmulțesc coeficientul cu factori complex128, deci produsul este promovat de NumPy. Reasignarea pe perechi (`measurement.py:1086–1089`) promova deja. Pe calea CUDA a măsurării numai FFT-ul rulează pe dispozitiv; coeficienții ajung pe host, unde se calculează produsele, deci corecția se aplică la fel.
* **Remedierea.** `Resolution._X64` este coeficientul promovat exact la complex128 (fără copie dacă este deja complex128). `power` = `Re² + Im²` pe el; `frequency`, `frequency_lag` și `time_shift` folosesc `Xd`, `Xp` și `Xt` promovați la fel. FFT-ul păstrează rotunjirea float32, care este acoperită de borna de precizie declarată (`precision_floor`). Cu un motor float64 valorile sunt identice bit cu bit cu cele de dinainte.
* **`MEASUREMENT_REVISION` C9 → C10.** Măsurătorile float32 se schimbă prin rotunjire (vezi controlul 10⁻²⁰), deci nimic măsurat sub C9 nu se refolosește.

#### AC-23 · motorul furnizat din exterior în flux

* **Stimul sensibil la precizie:** 8000 de eșantioane la 16 kHz, ton de 1000 Hz cu amplitudinea 0,3 plus ton de 3000 Hz cu amplitudinea 3·10⁻¹⁰ (cu 120 dB mai jos), configurația cauzală 16 și 32 ms, transmis în bucăți de 1000 de eșantioane.
* **Pe codul vechi:**
  * offline, `analyze` cu un motor float32 sub configurația float64 ridică `ValueError("Engine precision differs from the measurement precision")`;
  * în flux, `StreamAnalyzer(RATE, config_float64, SpectralEngine(precision="float32"))` este **acceptat**: coeficienții sunt complex64, iar borna de precizie raportată este cea float64. Eroarea reală `|X₃₂ − X₆₄|` este de **2,17·10⁷ ori** mai mare decât borna declarată (mediana pe cadre, maximul pe binuri);
  * tonul slab: 468 de vârfuri lângă 3000 Hz cu motorul float64, **0** cu motorul float32 acceptat;
  * motorul float64 furnizat din exterior dă exact rezultatul motorului implicit (coeficienți și vârfuri identice).
* **Remedierea.** `measurement.require_engine_precision(engine, config)` refuză un motor cu alt `dtype` decât `config.precision`, sau fără `dtype` declarat, cu același mesaj ca offline. Este apelată în `analyze`, `analyze_interior`, constructorul `Resolution` și `StreamAnalyzer.__init__`. În flux refuzul are loc la construcție, înainte de primul `push`: contoarele motorului refuzat rămân neschimbate (niciun cadru transformat). Garda din `Resolution` acoperă și un motor înlocuit după construcție.
* **După corecție:** ambele nepotriviri (float32 sub float64 și float64 sub float32) sunt refuzate în flux, offline, în modul interior și în `Resolution`. Motoarele compatibile furnizate din exterior (float64 și float32) dau coeficienți și vârfuri identice bit cu bit cu motorul implicit.

#### AC-34 · verdictul χ² cu erori standard foarte mici

* **Referința numerică stabilă:** statistica exactă în numere raționale (`fractions.Fraction`, fără rotunjire): centrul ponderat, suma pătratelor reziduurilor raportate la SE, apoi comparația cu cuantilele χ²(α = 10⁻³) în domeniul logaritmic.

| Valori, SE | `43b33c0` (intermediare) | referința | L21 |
|---|---|---|---|
| (1, 2), SE 10⁻²⁰⁰ | **CONSISTENT** (w = inf, centrul NaN, statistica NaN) | UNDERESTIMATED (ln stat = 920,3) | UNDERESTIMATED |
| (1, 1), SE 10⁻²⁰⁰ | **CONSISTENT** (NaN) | OVERESTIMATED (stat = 0 < χ²₁(10⁻³)) | OVERESTIMATED |
| (1, 1+3·10⁻²⁰⁰, 1−10⁻²⁰⁰), SE 10⁻²⁰⁰ | **CONSISTENT** (NaN) | OVERESTIMATED (în float64 valorile sunt egale) | OVERESTIMATED |
| (1, 2, 2, 1), SE 10⁻²⁰⁰ | **CONSISTENT** (NaN) | UNDERESTIMATED (ln stat = 921) | UNDERESTIMATED |
| (10³⁰⁸, −10³⁰⁸), SE 10³⁰⁰ | **CONSISTENT** (w = 0, centrul NaN) | UNDERESTIMATED (ln stat = 37,5) | UNDERESTIMATED |
| (1,7·10³⁰⁸, 1,7·10³⁰⁸), SE 10³⁰⁷ | **CONSISTENT** (NaN) | OVERESTIMATED | OVERESTIMATED |
| (0, 10⁻²⁰⁰), SE 10⁻²⁰⁰ (control) | CONSISTENT numai prin NaN (w = inf); `FloatingPointError` sub `np.errstate(all="raise")` | CONSISTENT (stat = 0,5) | CONSISTENT, fără operații invalide |
| (3, 4,5, 2)·10⁻²⁰⁰, SE 10⁻²⁰⁰ (control) | la fel, prin NaN | CONSISTENT | CONSISTENT |
| (1, 2), SE 1 și (1; 1,1; 0,9), SE 0,1 (controale) | CONSISTENT | CONSISTENT | CONSISTENT |

* **Pe codul vechi:** `w = 1/se²` (`uncertainty.py:207`) face underflow la se² = 0, deci w = inf; centrul `Σw·x/Σw` = inf/inf = NaN; statistica NaN; ambele comparații cu cuantilele sunt false, iar funcția întoarce CONSISTENT (`:214`). La capătul superior, w = 0 și centrul 0/0. `_verdict(2, 0,7, 10⁻²⁰⁰)` ridica `ZeroDivisionError` (`sd²/se²` pe float-uri Python, se² = 0). `_verdict(1, …)` dădea CONSISTENT cu `chi2.ppf(·, 0)` = NaN.
* **Remedierea.**
  * `_log_residuals` calculează `ln Σ((x_i − c)/s_i)²`: valorile scalate cu o putere a lui 2 (exact, |x| ≤ 1), ponderile `exp(−2(ln s_i − ln s_min))` ∈ (0, 1] cu suma cel puțin 1, centrul pe valorile scalate, termenii în logaritmi și suma prin `logsumexp`. Nicio mărime intermediară nu face overflow, nu devine inf/inf și nu se anulează prin underflow; underflow-ul admis este numai al unei ponderi sau al unui termen sub 2⁻¹⁰⁷⁴ dintr-o sumă cel puțin 1, a cărui limită exactă este 0.
  * `_chi_square_verdict` compară logaritmul statisticii cu logaritmii cuantilelor. O statistică NaN, sau zero grade de libertate, nu dă niciun verdict (`None`), niciodată CONSISTENT. Apelanții tratau deja `None` (stocat ca verdict lipsă, exclus din numărători).
  * `_verdict(n, sd, se)` folosește `ln(n−1) + 2(ln sd − ln se)`. Cazurile SE = 0 (o pretenție exactă) rămân neschimbate, deci semantica fixată de `test_stage_d4.py::test_verdict_of_a_predicted_standard_error` se păstrează.
  * SE-ul raportat lângă verdict (`se`, `ratio`) se calculează cu `_rms` (rădăcina mediei pătratelor, scalată cu maximul), care nu mai face underflow: pentru SE de 10⁻²⁰⁰, valoarea veche era 0 și raportul inf.
* **Controlul cerut:** refuzul tuturor SE mici nu trece testul. Valori compatibile cu SE de 10⁻²⁰⁰ dau CONSISTENT, iar verdictul nu se schimbă la o scară comună a valorilor și a SE (10⁻²⁰⁰, 10⁻³⁰⁰, 10²⁹⁰). Pentru valori realmente egale statistica este exact 0 și verdictul OVERESTIMATED, ca la orice SE (dispersia observată este mai mică decât cea prezisă).
* **NaN intermediar:** testul înlocuiește `_log_residuals` cu o funcție care întoarce NaN și verifică `None` (nu CONSISTENT) pentru `_verdict_each`, inclusiv pe ramura cu pretenție exactă; la fel `_verdict` cu sd sau se NaN și `_chi_square_verdict(NaN)`.

#### Implementare

* **`phonolab/measurement.py`:** `Resolution._X64`; `power`, `frequency`, `frequency_lag`, `time_shift` pe coeficienții promovați; `require_engine_precision` folosit de `analyze`, `analyze_interior` și `Resolution.__init__`; `MEASUREMENT_REVISION` C9 → C10.
* **`phonolab/causal.py`:** `StreamAnalyzer.__init__` apelează `require_engine_precision` înainte de orice altă stare.
* **`phonolab/uncertainty.py`:** `_rms`, `_chi_square_verdict`, `_log_residuals`; `_verdict` și `_verdict_each` rescrise pe ele; `_rms` pentru SE-ul raportat în inventar și în relațiile gramaticii.
* Documentat în `docs/ARHITECTURA.md`. Niciun prag nu s-a schimbat: α = 10⁻³ și cuantilele χ² sunt aceleași, iar comparația se face numai în alt domeniu.
* **Cache-uri și reluare.** Verificat cu codul vechi real: un worktree pe `43b33c0` scrie, cu configurația float32, evenimentele unui interval într-un `EventCache` și măsurătorile C ale unui corpus sintetic (24 de intrări) într-un `MeasureCache`; apoi codul nou (`d3b04e6`) le citește.
  * Cheia configurației se schimbă (`1e27ed41…` → `6103ba5f…`), la fel cheia evenimentelor (`8ea36cd0…` → `f775fcc3…`). Intrarea veche de evenimente nu este găsită sub cheia nouă; evenimentele se recalculează și diferă în a șaptea cifră semnificativă (de exemplu −13,4678269600 → −13,4678270669 dB), adică exact efectul rotunjirii float32 a pătratelor.
  * Măsurătorile C nu sunt refolosite: 24 recalculate, 0 refolosite (48 de intrări în fișier, cele vechi sub cheile lor).
  * `EventSet`-urile scrise sub C9 sunt refuzate de `stage_d.eventset_provenance` (`REVISION_CHANGED`, comparația `measurement_revision`), deci checkpointurile D se recalculează. `EVENTS_REVISION`, `CONTEXT_REVISION` și `SURFACES_REVISION` nu se schimbă.
  * Măsurătorile float64 ar fi identice bit cu bit, dar revizia este globală, deci și ele se recalculează o dată.

#### Testele L21

* `tests/test_remediere_l21.py`: 30 de cazuri, nou. Numai stimuli sintetici. Toleranțele sunt derivate din cod, nu alese după rulare: diferența față de FFT-ul float64 este limitată de borna declarată `√precision_floor` a fiecărui cadru; eroarea unghiului de suma celor două erori raportată la |X|; controlul 0,3 la 4 rotunjiri float32 relative.
* **AC-02:** puterea, avansul de fază, frecvența reasignată și deplasarea în timp la 10⁻²⁶ și 10¹⁸ față de FFT-ul float64; masca de validitate egală cu `power > POWER_TINY`; controlul 0,3 (aceleași măști, frecvențele în 10⁻³ Hz); float64 identic bit cu bit cu formula veche; revizia C10 schimbă cheile de măsurare și de evenimente.
* **AC-23:** cele două nepotriviri refuzate înainte de primul cadru (contoarele motorului neschimbate) în flux, offline, interior și în `Resolution`; motorul fără `dtype` refuzat; motoarele compatibile (float64, float32) identice cu motorul implicit; stimulul este sensibil la precizie (tonul slab are vârfuri numai în float64).
* **AC-34:** cele 11 cazuri față de referința exactă, rulate cu `np.errstate(all="raise")` (fără overflow sau operație invalidă intermediară); (1, 2) cu SE 10⁻²⁰⁰ nu este CONSISTENT; SE mici compatibile dau CONSISTENT; invarianța la scară (3 scări); NaN intermediar → `None`; contractul vechi (SE = 0, `test_stage_d4`, `test_stage_d5`) păstrat; `_rms` fără underflow.
* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20 pentru toate fișierele schimbate;
  * `pyflakes` (3.13) nu raportează nimic;
  * modulele se importă din arborele testat, verificat cu pluginul de origine.
* **Înainte de corecție** (testele L21 pe `43b33c0`, Python 3.13.18, importurile din arborele bazei): **22 eșuate, 8 trecute din 30.**
  * **19 eșecuri de comportament:** AC-02: 10⁻²⁶ și 10¹⁸ (puterea 0 / inf), revizia (C9); AC-23: cele două nepotriviri și motorul fără `dtype` (acceptate); AC-34: 9 cazuri față de referință, (1, 2) CONSISTENT, invarianța la scară (3 scări, `FloatingPointError` intermediar).
  * **3 eșecuri de interfață sau excepție:** controlul SE mici (`ZeroDivisionError` în `_verdict`), NaN intermediar și `_rms` (nume noi lipsă). Comportamentul vechi pe NaN este arătat de reproducere (CONSISTENT).
  * **8 controale trecute:** câștigul 0,3, float64 bit cu bit, motoarele compatibile (2), sensibilitatea stimulului, cele două controale χ² cu SE obișnuite și contractul vechi.
* **După corecție:** L21 **30/30** pe Python 3.13.18 și pe 3.10.20. **L01–L20, L08b și N-5: 357/357** (327 anterioare + 30 L21) pe ambele interpretoare: 3.13.18 în 1 h 22 min 46 s, 3.10.20 în 1 h 33 min 7 s. Rulările s-au făcut pe `d3b04e6`, într-un worktree separat, cu importurile verificate din arborele lui `phonolab-v2` (pluginul de origine). `git status` pe worktree este gol după toate rulările, deci arborele nu s-a schimbat pe durata lor.
* **Regresie:** aceleași suite C, D și R, același interpret (Python 3.13.18), codul nou `d3b04e6` față de baza `0e9056d` (regresia L20; codul este identic cu `43b33c0`, diferența dintre cele două fiind numai registrul). Rulările L21 au fost paralele pe aceeași mașină de 4 nuclee, deci duratele nu sunt comparabile cu cele ale bazei.
  * **C: 45 eșuate, 124 trecute, 1 omis**, ca baza. Lista celor 45 este identică, iar liniile `E` (mesajele de oprire) sunt identice, rând cu rând.
  * **D: 13 eșuate, 57 trecute, 2 erori de colectare** (`test_stage_d2.py`, `test_stage_d4.py`), ca baza. Lista este identică; liniile `E` diferă numai prin calea worktree-ului din mesajul `ImportError`. Al 13-lea eșec, `test_orchestrator_end_to_end_on_synthetic_events`, se oprește tot la garda D9 a ferestrei.
  * **R: 101 trecute, 1 omis**, ca baza.
  * Nicio schimbare de rezultat în C, D sau R; nici eșec nou, nici eșec dispărut.
  * **Ce teste ajung efectiv la calculele modificate.** Măsurat cu un plugin pytest care înfășoară, la configurare, cele patru produse ale `Resolution` (separat pentru coeficienți complex64 și complex128), garda `require_engine_precision` (acceptat / refuzat), constructorul `StreamAnalyzer` (motor implicit / furnizat) și funcțiile de verdict `_verdict` și `_verdict_each`; sursele nu se modifică, deci amprentele producătorului rămân aceleași. Pe L01–L21 trasarea a rulat pe 3.13.
    * **Produsele coeficienților în float32 (AC-02):** ating numai testele L21 (5 teste). Niciun test C, D, R sau L01–L20 nu măsoară cu coeficienți complex64; toate cele care ajung la produse folosesc float64, unde corecția este identică bit cu bit. Asta explică rezultatele C/D neschimbate: comportamentul float32 este verificat numai de L21.
    * **Produsele în float64:** C 113 teste (dintre cele 45 eșuate, 30 ajung la produse și la gardă, 1 numai la gardă, 14 nu ajung la niciun cod modificat); D 7 teste (4 eșuate: `test_orchestrator_end_to_end_on_synthetic_events`, `test_stage_d_audit_command_passes`, `test_every_level_ordered_pair_and_every_triplet_is_generated`, `test_indexed_events_reach_the_segment_features_with_units`; trecute: `test_signal_level_events_recover_speaker_scaled_components`, `test_phase_properties_moved_by_polarity_are_recording_sensitive`, `test_no_derivative_spans_an_unmeasured_interval`); L02–L21 91 de teste.
    * **Garda (AC-23):** acceptă motorul în C 121 de teste, D 7, L01–L21 97. Refuzul este atins numai de L21 (3 teste: cele două nepotriviri și motorul fără `dtype`). `StreamAnalyzer` cu motor furnizat din exterior este construit numai de L21 (5 teste); cu motorul implicit, de C 9 teste (1 eșuat, `test_stream_equals_offline_causal_with_flags_and_statuses`, eșuat și pe bază), L13 3, L19 1 și L21 3.
    * **Verdictul χ² (AC-34):** `_verdict_each` este atins de D 2 teste (`test_orchestrator_end_to_end_on_synthetic_events`, 5341 de apeluri înainte de oprirea D9, și `test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors`, trecut), L13 2 (`test_dsr22_perturbation_masks_every_resolution[16000]`, `[44100]`) și L21 18; `_verdict` de D 1 test (`test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors`) și L21 7. Testul D4 al verdictului (`test_verdict_of_a_predicted_standard_error`) nu se colectează (`triplet_relations`); aserțiunile lui sunt reluate în L21 și trec. Nicio suită C sau R nu ajunge la verdict.
    * **R:** nicio suită R nu ajunge la vreunul dintre calculele modificate (fișierul de trasare a rămas gol).
* **Testul D end-to-end (cronometrarea izolată din diagnostic).** Cronometrarea izolată (`pytest --durations=1`, numai acest test, Python 3.13.18, pe aceeași mașină, în paralel cu regresiile L21):
  * pe `43b33c0`: **5513 s** (1 h 31 min 52 s; apelul testului 5510,95 s). Oprirea: `ValueError: measurement window not recorded: the effective window is required (D9)` la `events.py:1170`, din `stage_d.py:3164`;
  * pe `e10e192` (PAS 9): **5501 s** (1 h 31 min 39 s; apelul 5498,25 s), aceeași excepție la `events.py:1076`, din `stage_d.py:2562`;
  * durata este practic aceeași pe ambele revizii, deci nu a fost introdusă de L01–L20. Ea se consumă integral înaintea gărzii D9, iar testul nu ajunge la verificările proprii (TS-01, L53). Pe `d3b04e6`, în regresia D, testul se oprește la aceeași gardă și apelează `_verdict_each` de 5341 de ori înainte de ea.
  * Încărcarea mașinii (medie între 5 și 20 pe durata rulărilor) face ca durata absolută să depindă de concurență; nu este o măsură de performanță.

#### Limite rămase

Rezultatele negative sunt incluse.

* **EV-04 rămâne deschis.** Comparațiile float32/float64 sunt pe CPU (FFT-ul NumPy/SciPy). Diferențele pe dispozitivele reale (cuFFT, Maxwell SM 5.0 și altele) nu au fost măsurate; etapa 7 CUDA rămâne suspendată.
* **Rotunjirea float32 a FFT-ului rămâne:** promovarea elimină numai pierderea din pătrate și produse; erorile coeficientului rămân în borna declarată.
* **Traseul simbolic de cercetare** (`ast.py`, `end_to_end.py`, care operează pe coeficienți complex64 pe dispozitiv: de exemplu `xp.abs(a) ** 2`, `conj(a) * b`) nu face parte din măsurarea C și nu a fost schimbat sau verificat aici; nu este citat de AC-02.
* **O statistică χ² exact 0** (valori egale) dă OVERESTIMATED la orice SE, ca înainte la SE obișnuite; nu se raportează separat „valori identice”.
* **Ponderile relative sub 2⁻¹⁰⁷⁴** devin 0: o realizare cu SE de peste 10³²³ de ori mai mare decât cea mai mică nu mai influențează centrul (influența ei exactă este sub rezoluția float64).
* **Revizia C10** invalidează toate măsurătorile C, evenimentele din cache și checkpointurile D, inclusiv cele float64, ale căror valori nu se schimbă.
* **Experiment sau hardware:** AC-02 și AC-23: EV-04, deschis (nu se rulează pe GPU). AC-34: NU NECESITĂ.

### L22 · AC-06 (HIGH), AC-20 (MEDIUM), AC-22 (MEDIUM), AC-27 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-12, exclusiv pentru L22. Punct de plecare: registrul și codul de la `c794c95` (codul este identic cu `d3b04e6`, L21).
* **Commiturile codului:** `a875fe1` (remedierea, testele L22, documentația) și `00addae` (testele de revizie L21 și L22 scrise pe proprietate, după prima rulare cumulativă; vezi mai jos). Registrul este actualizat în commitul următor.
* **Reproducerile pe codul vechi** (`c794c95`, worktree separat, Python 3.13.18, importurile verificate din arborele bazei, numai date sintetice). Fiecare problemă are propriul stimul și o referință calculată independent de codul testat.

#### Răspunsuri cerute înaintea implementării

Trimiterile sunt la registrul de la `c794c95`, cu liniile de atunci. Liniile se mută odată cu acest commit, dar secțiunile rămân aceleași.

* **AC-02, rezultatele numerice L21:** secțiunea „Loturi încheiate / L21”, subsecțiunea „AC-02 · puterea și avansul de fază calculate în precizie simplă”, tabelul de la liniile 2650–2655.
  * Câștigul 10⁻²⁶: puterea veche 0, referința float64 1,6384·10⁻⁴⁸, L21 cu eroarea relativă 9,9·10⁻⁸ și `frequency_lag` 999,9998 Hz.
  * Câștigul 10¹⁸: puterea veche inf și `frequency_lag` 2000 Hz; L21 cu eroarea relativă 5,2·10⁻⁸ și 999,9999 Hz.
  * Controalele 10⁻²⁰ și 0,3 sunt pe aceleași rânduri. Prima operație care pierde informație este descrisă imediat după tabel (`measurement.py:785` și `:802` la `43b33c0`).
* **AC-34, cele două cazuri cu erori standard de 10⁻²⁰⁰:** aceeași secțiune L21, subsecțiunea „AC-34 · verdictul χ² cu erori standard foarte mici”, tabelul de la liniile 2680–2690.
  * Linia 2682: (1, 2) cu SE 10⁻²⁰⁰. Pe codul vechi CONSISTENT, prin w = inf, centrul NaN și statistica NaN. Referința exactă (numere raționale) și L21 dau UNDERESTIMATED, cu ln stat = 920,3.
  * Linia 2683: (1, 1) cu SE 10⁻²⁰⁰. Pe codul vechi CONSISTENT (NaN). Referința și L21 dau OVERESTIMATED (stat = 0 < χ²₁(10⁻³)).
  * Testele sunt în `tests/test_remediere_l21.py`, iar rândul de jurnal L21 este `d3b04e6`.
* **Cazurile D blocate la colectare: 63 de funcții de test, adică 64 de cazuri.** Inventarul nominal este secțiunea de diagnostic „Cele două erori de colectare” (liniile 2955–2964).
  * `test_stage_d2.py`: 22 de funcții și 22 de cazuri, oprite de `ImportError` pe `extend_chains`.
  * `test_stage_d4.py`: 41 de funcții și 42 de cazuri, oprite de `ImportError` pe `triplet_relations`. Diferența vine dintr-un singur test parametrizat, `test_gls_slope_standard_errors_are_calibrated_on_the_real_chain`, cu `rate` ∈ {0, 300}.
  * Cifra „63 de teste” din tabelul L01 (linia 157) numără funcțiile, nu cazurile, deci nu contrazice inventarul. Testul D #12 importă și el `test_stage_d4` și cade din același motiv, dar este numărat printre cele 13 eșecuri, nu printre cazurile blocate.
  * Numărătoarea a fost refăcută prin AST pe `c794c95` și pe `a875fe1`: 22/22 și 41/42, același singur test parametrizat. Rulările de regresie L22 raportează tot 2 erori de colectare.

#### AC-06 · raportul pantelor format pe intervale diferite

* **Referința independentă.** Pentru frecvențe polinomiale cunoscute analitic, raportul simultan este f_b′(t)/f_a′(t), evaluat la centrul GLS al cadrelor comune (media timpilor punctelor folosite). Centrul este calculat direct din grila de cadre, nu din codul testat.

| Caz (hop 4 ms, fereastra 16 ms) | `c794c95`: `rsr` | referința | L22 |
|---|---|---|---|
| A: cadrele 0–74, 500 Hz/s; B: cadrele 150–224, −1000 Hz/s (disjuncte) | **−2,000** (`rsr_se` 0,00439), cu 0 cadre comune și `lr` NaN | nemăsurabil (suport gol) | NaN / NaN |
| A = 1000 + 2000t² (cadrele 0–149), B = 3000 + 600t (cadrele 75–149), intersecție parțială | **0,503356**: raportul pantelor întregi, panta lui A luată la centrul ei propriu (1192 Hz/s) | 600 / (4000 · 0,4480) = 0,334821 | 0,334821 |
| aceleași funcții, ambele pe cadrele 0–149 (martor cu intersecție completă) | 0,503356, `rsr_se` 0,007175 | 0,503356 | 0,503356, `rsr_se` 0,007175 |
| capăt la capăt, audio: glisandouri izolate de 800 Hz +100 Hz/s pe 0,02–0,50 s și 2000 Hz −150 Hz/s pe 0,70–1,18 s, 1,2 s la 16 kHz | caracteristica `isolated:res4:crank1~2:rsr` = **−1,48496** (PRESENT), `rsr_se` 0,01095, `ovl` 0 | nicio valoare | numai `ovl` = 0, fără `rsr` |

* **Prima operație greșită.** `events.py:754–758` (`pair_relations`) forma `fs_b / fs_a` din pantele rezumat ale componentelor întregi, înaintea intersecției `_common(pa, pb)`. Fiecare pantă era evaluată la centrul propriei componente, deci pe suporturi și la momente diferite.
* **Consumatorii, urmăriți până la capăt.**
  * `segment_features` → tabelul de caracteristici al `EventSet`, folosit de descompunerile și contrastele generice D. Aici ajungea și raportul pe suport gol.
  * `stage_d.py:3407–3420` construiește `pair_cols` numai pentru perechile cu `lr` (deci cu cadre comune) și trimite `rsr` la `harmonics.co_evolution` (proporția `rsr_one`). Raportul greșit al intersecției parțiale ajungea și acolo; cel pe suport gol nu ajungea, pentru că `lr` lipsea.
* **Remedierea.** `trajectory.common_slope_ratio`, apelată din `pair_dynamics` numai pe cadrele comune ale perechii (deci numai când perechea are cel puțin `MIN_COMPONENT_POINTS` cadre comune).
  * Porțiunile candidate sunt reuniunea segmentelor măsurabile (`measurable_segments`, ordinul 1) ale celor două componente pe cadrele comune.
  * Pe fiecare porțiune ambele pante se reestimează din aceleași indici, deci la același centru.
  * O porțiune contează numai dacă ambele pante sunt demonstrate (|d1| > 2 SE). Se păstrează porțiunea cu cea mai multă informație independentă (`n_eff`, apoi numărul de puncte).
  * Eroarea standard este `|r|·sqrt((ea/sa)² + (eb/sb)² + 2|ρ|·|ea·eb/(sa·sb)|)`. ρ este corelația erorilor celor două componente prin spectrul ferestrei (`pair_noise_correlation`); semnul ei nu este cunoscut, deci se ia cazul cel mai defavorabil, iar marginea rezultă din Cauchy–Schwarz.
  * Blocul vechi din `pair_relations` a fost eliminat. Fără cadre comune nu există `rsr`.
* **Neschimbat intenționat:** `events.py` (~1516) compară pante întregi în testul z al corespondenței între rezoluții. Acolo componenta este aceeași, măsurată la două rezoluții, deci nu este o relație de pereche și nu face obiectul AC-06.

#### AC-20 · accelerația amplitudinii pe ancore neregulate

* **Referința independentă.** Pentru A(t) = at² + bt + c, A″ = 2a pe orice grilă. Viteza secantă pe [t_{i−1}, t_i] este exact A′ la mijlocul intervalului.

| Grilă (s), A = 3t² − 2t + 50 | `c794c95`: accelerația | referința | L22 |
|---|---|---|---|
| (0, 1, 3) | **4,5** | 6 | 6 |
| (0, 1, 3, 4, 8) | **4,5; 9,0; 3,75** | 6 | 6 |
| (0, 1, 2, 3) (martor uniform) | 6 | 6 | 6 |
| capăt la capăt: `SpectralEngine.at`, binul DC al unui semnal pătratic, Hann 64, rata 1000, ancorele 2000/3000/5000/6000/10000 | **144; 288; 120** | 2a·Σw = 192 | 192 |
| aceleași, ancore uniforme | 192 | 192 | 192 |

* **Prima operație greșită.** `fourier.py:409–410`: `_derivative(velocity)` împărțea diferența a două pante secante la ultimul pas t_i − t_{i−1}, nu la distanța dintre mijloacele celor două intervale, (t_i − t_{i−2})/2.
* **Remedierea.** `SpectralTensor._second_derivative`: `a[i] = (v[i] − v[i−1]) / ((t[i] − t[i−2])/2)`, adică de două ori a doua diferență divizată. Pe o grilă uniformă este exact formula veche.
  * Documentația lui `property` spune acum unde este estimată fiecare mărime și în ce unități. Viteza de pe rândul i este secanta pe [t_{i−1}, t_i] (estimare la mijlocul intervalului), în unități de amplitudine pe secundă. Accelerația de pe rândul i este pe [t_{i−2}, t_i], în unități de amplitudine pe secundă la pătrat.
  * Unitatea a fost verificată: dublarea ratei (aceleași ancore în eșantioane, timpul fizic înjumătățit) înmulțește accelerația cu 4.
* **Consumatorul.** Numai API-ul public `SpectralTensor.property`. Testele `test_fourier.py` verifică doar forma rezultatului. `features.py` își calculează propriile derivate pe hop uniform și nu este afectat.

#### AC-22 · inflexiunea eșantionată exact la zero

* **Referința independentă.** O curbură +, 0, − între două flancuri semnificative are o singură schimbare de semn, situată pe suportul dintre ultimul punct pozitiv și primul punct negativ; prin simetrie, la mijlocul acestuia. +, 0, + nu are schimbare de semn.
* **Stimul.** Ton de 1000 Hz, 0,5 s la 16 kHz, rezoluția 16 ms. Curbura ajustărilor reale a fost impusă prin înlocuirea câmpului de curbură: pozitivă înainte de t₁ = 0,20 s, exact 0 între t₁ și t₂ = 0,24 s, negativă după.

| Curbura | `c794c95` offline | `c794c95` în flux | referința | L22 offline / în flux |
|---|---|---|---|---|
| +, 0, − | **nicio inflexiune** | **nicio inflexiune** | una, la mijlocul suportului | 0,2195 s / 0,21956 s |
| +, 0, + (control negativ) | niciuna | niciuna | niciuna | niciuna / niciuna |
| +, − fără zero (control pozitiv) | 0,2195 s | 0,21956 s | una | neschimbat |

* **Prima operație greșită.** `tracking.py:531` (`descriptors`) și `causal.py:566` (`_inflection`) căutau `signs[:-1] * signs[1:] < 0`. Un zero exact între semne opuse anulează ambele produse vecine.
* **Remedierea.** `tracking.first_sign_change(times, values)`, folosită de ambele module.
  * Zerourile exacte sunt sărite, iar trecerea se interpolează liniar între ultima valoare nenulă și prima de semn opus.
  * Un NaN întrerupe căutarea, ca înainte: nu există trecere peste o valoare nemăsurată.
  * Pe secvențe fără zerouri, rezultatul este identic cu regula veche (verificat pe 200 de secvențe aleatoare).
* **Consumatorii.** Descriptorii de traiectorie `frequency_inflections`. Aceștia sunt stocați în rezultatele măsurării C (`measure_run`, `describe`), apar în `describe` al fluxului și sunt citiți de `measure_audit` (verificarea inflexiunii sinusoidale).
* **De ce curbura este impusă.** Pe stimulul tonului, ajustările reale pe date exact liniare dau curbura ±9,3·10⁻¹⁰, nu exact 0, deci un zero exact pe o poziție aleasă nu se poate obține din semnal. Curbura a fost impusă; restul lanțului (ajustările, grila, descriptorii, fluxul) este cel real.
* **Zerourile exacte apar totuși în lanțurile reale.** Trasarea regresiei a găsit unul: o curbură de zgomot cuantificată în multipli de 2⁻⁴⁴, în `test_stage_c2.py` (detalii mai jos). Cazul nu este doar teoretic.

#### AC-27 · valoarea derivatei și momentul exportat

* **Referința independentă.** Polinomul cunoscut, evaluat în momentul exportat: f′ și f″ analitice la `fs_t + t₀`.
* **Stimul.** Grilă asimetrică dintr-o singură bucată: cadrele 0…39, plus 43 și 47 (goluri de 3 cadre), hop 4 ms, fereastra 16 ms, SNR 60 dB.

| Funcție | `c794c95`: `fs_t` | derivata exportată | referința la `fs_t` vechi | L22: `fs_t` (centrul GLS) | referința la `fs_t` nou |
|---|---|---|---|---|---|
| f = 1000 + 2000t² | 0,094 (mijlocul capetelor) | 331,43 | **376,0** | 0,082857 | 331,43 |
| f cubică | 0,094 | 617,88 | **795,24** | 0,082857 | 617,88 |
| L pătratică | 0,094 | 49,71 | **56,4** | 0,082857 | 49,71 |
| grilă uniformă și simetrică (control) | 0,082 | 328 | 328 | 0,082 | 328 |

* După `EventSet.save` / `load`, pe codul vechi panta serializată diferea cu −44,571 Hz/s de derivata la timpul serializat. Pe L22 diferența este 0, până la toleranța relativă de 10⁻⁹.
* **Prima operație greșită.** `trajectory.py:1007` (`_segment_summary`): `{slope}_t = 0,5·(t + t_end) − origin`, în timp ce `gls_fits` (`:260`) evaluează derivatele la `centre = mean(t)` al punctelor GLS.
* **Remedierea.** `gls_fits` și `derivatives` întorc `centre`, iar `_segment_summary` exportă `best["centre"] − origin`. Pentru segmentele indexate, documentația spune că derivatele sunt la centrul ajustării lor (care nu se exportă), iar `t` / `dur` localizează numai porțiunea.
* **Consumatorii.** `fs_t` și `Ls_t` (unitate: s, `trajectory.py:990`), din `component_dynamics`, ajung în tabelul `EventSet` prin `segment_features` și de acolo în inventarul generic de proprietăți D și în export. Niciun modul nu le citește prin nume (verificat prin căutare în `phonolab/`). Momentele pantelor de pereche și ale traiectoriilor de nivel nu se exportă (`out.pop(..._s_t)` la `:1136` și `:1238`), deci acolo nu exista nicio nepotrivire publicată.

#### Implementare

* **`phonolab/trajectory.py`:** `centre` în `gls_fits`, `derivatives` și segmentele măsurabile; `_segment_summary` exportă centrul; `common_slope_ratio`, apelată din `pair_dynamics`; `TRAJECTORY_REVISION` D9 → D9-L22.
* **`phonolab/events.py`:** `rsr` eliminat din `pair_relations` (vine numai din `pair_dynamics`, pe cadrele comune); `EVENTS_REVISION` D9-L20 → D9-L22.
* **`phonolab/fourier.py`:** `SpectralTensor._second_derivative`, folosită pentru `amplitude_acceleration`; documentația momentului și a unităților în `property`.
* **`phonolab/tracking.py`, `phonolab/causal.py`:** `first_sign_change`, folosită de `descriptors` și de `_inflection`.
* **`phonolab/measurement.py`:** `MEASUREMENT_REVISION` C10 → C11. Descriptorii C stocați pot pierde o inflexiune, iar valorile lor se schimbă numai în acel caz.
* **`FEATURES_REVISION`** urmează automat: `D9-L22+D9-L22+S12`.
* Documentat în `docs/ARHITECTURA.md`. Niciun prag nu s-a schimbat: criteriul |d1| > 2 SE este cel al segmentelor măsurabile existente, iar corelația ρ este cea calculată deja pentru pereche.
* **Cache-uri și reluare.** Verificat cu codul vechi real. Un worktree pe `c794c95` a scris patru seturi de date, apoi codul nou (`a875fe1`) le-a citit. Seturile scrise:
  * evenimentele unui interval într-un `EventCache`, cu configurația float32;
  * măsurătorile C ale unui corpus sintetic de 4 vorbitori într-un `MeasureCache` (24 de intrări);
  * cache-ul de evenimente al etapei D (`collect_events`, 24 de intrări);
  * un `EventSet` salvat, cu proveniența VERIFIED la producător.

  Rezultatele la citirea cu codul nou:
  * Cheia configurației se schimbă (`6103ba5f…` → `1e80c907…`), la fel cheia evenimentelor (`f775fcc3…` → `4d383936…`). Intrarea veche nu este găsită sub cheia nouă și se recalculează (2 intrări în fișier).
  * Măsurătorile C nu sunt refolosite: 24 recalculate și 0 refolosite (48 de intrări în fișier, cele vechi sub cheile lor).
  * Cache-ul de evenimente D nu este refolosit: 24 → 48 de intrări.
  * `EventSet`-ul vechi este refuzat de `stage_d.eventset_provenance` cu `REVISION_CHANGED`. Câmpurile schimbate: `measurement_revision` C10 → C11, `events_revision` D9-L20 → D9-L22 și `features_revision` `D9-L20+D9+S12` → `D9-L22+D9-L22+S12`. Prin urmare, checkpointurile D construite pe el nu se reiau. `EventSet`-ul recalculat are proveniența VERIFIED.
  * `CONTEXT_REVISION` și `SURFACES_REVISION` nu se schimbă. Proprietățile `SpectralTensor` (AC-20) nu sunt stocate în niciun cache.

#### Testele L22

* `tests/test_remediere_l22.py`: 24 de cazuri, nou. Numai stimuli sintetici. Numele noi se importă în interiorul testelor, deci fișierul se colectează și pe codul vechi.
  * Toleranțele sunt fixate de aritmetică, nu alese după rulare: valori analitice exacte la 10⁻⁹ relativ, pentru că ajustarea GLS a unui polinom de gradul ajustării este exactă până la rotunjire; diferențele divizate la 10⁻¹².
* **AC-06:**
  * suport gol (`rsr`, `rsr_se` și `lr` NaN, `ovl` 0);
  * intersecție parțială egală cu raportul analitic pe porțiunea comună și diferită de raportul pantelor întregi;
  * martorul cu intersecție completă, neschimbat;
  * termenul de covarianță (ρ 0 și 0,6) și panta nedemonstrată → NaN;
  * capăt la capăt, audio (fără `rsr` pentru glisandouri disjuncte).
* **AC-20:**
  * trei grile neregulate dau exact 2a, iar viteza este A′ la mijloace;
  * unitățile pe axa fizică a timpului;
  * martorul uniform este egal cu formula veche;
  * motorul real `SpectralEngine.at` pe ancore neregulate și uniforme.
* **AC-22:**
  * `first_sign_change` pe cazuri unitare și echivalența cu regula veche pe 200 de secvențe fără zerouri;
  * descriptorii offline și motorul în flux, fiecare pe +, 0, − / +, 0, + / +, −.
* **AC-27:**
  * f pătratică, f cubică și L pătratică pe grila asimetrică, cu timpul și valoarea față de polinom;
  * serializarea `EventSet`;
  * controlul pe grilă uniformă și simetrică.
* **Revizii:** C11 și D9-L22 schimbă `config.key` și cheile de evenimente.
* **Statică:**
  * `py_compile` trece pe Python 3.13.18 și pe 3.10.20 pentru toate fișierele schimbate;
  * `pyflakes` (3.13) nu raportează nimic;
  * modulele se importă din arborele testat (pluginul de origine).
* **Înainte de corecție** (testele L22 pe `c794c95`, Python 3.13.18, importurile din arborele bazei): **17 eșuate, 7 trecute din 24.**
  * **14 eșecuri de comportament:**
    * AC-06: suportul gol, intersecția parțială și audio;
    * AC-20: cele trei grile, unitățile și motorul;
    * AC-22: +, 0, − offline și în flux;
    * AC-27: cele trei funcții și serializarea.
  * **2 eșecuri de interfață și 1 de revizie:** `common_slope_ratio` (testul covarianței) și `first_sign_change` lipsesc; revizia este C10 (testul de revizie, în forma adaptată din `00addae`, se oprește la `MEASUREMENT_REVISION != "C10"`). Comportamentul vechi corespunzător este arătat de reproduceri: raportul pe suport gol și inflexiunea omisă. Numărătoarea 17 / 7 este refăcută pe `c794c95` cu fișierul final de teste.
  * **7 controale trecute:**
    * martorul AC-06 cu intersecție completă;
    * martorul AC-20 uniform;
    * +, 0, + și +, − offline și în flux (4);
    * controlul AC-27 uniform.
* **Unde se opresc testele și ce test exercită proprietatea.** Toate cele 24 de teste L22 ajung la aserțiunea proprietății atât pe codul vechi, cât și pe cel nou, cu două excepții: cele 2 eșecuri de interfață de pe codul vechi se opresc la importul numelui nou, înaintea proprietății. Pentru ele și pentru revizie, proprietatea este exercitată astfel:
  * pentru `rsr` pe suport gol: de `test_ac06_disjoint_components_have_no_slope_ratio` și de testul audio, care folosesc numai API-ul vechi și eșuează pe proprietate;
  * pentru inflexiunea +, 0, −: de `test_ac22_offline_descriptors[+0--1]` și `test_ac22_streaming_engine[+0--1]`;
  * pentru revizie: de testul de revizie însuși, care eșuează pe aserțiunea proprietății (`!= "C10"`), și de comparația cheilor din reproducerea cache-urilor.

  Pentru testele de regresie C și D care ating codul modificat, punctele de oprire sunt mai jos.
* **Adaptarea unui test L21 (rezultat negativ al primei rulări cumulative).** Prima rulare L01–L22, pe `a875fe1`, a dat **380 trecute, 1 eșuat** pe ambele interpretoare: `test_remediere_l21.py::test_ac02_measurement_revision_changes_every_cache_key` (`assert 'C11' == 'C10'`, linia 118).
  * Testul fixa valoarea reviziei, nu proprietatea pe care o verifica. Proprietatea este că după L21 nimic măsurat sub C9 nu se refolosește. Schimbarea legitimă la C11 îl rupea fără ca proprietatea să se schimbe. Testele de revizie L18–L20 erau deja scrise comparativ.
  * Adaptarea, în commitul `00addae`, păstrează criteriul: revizia curentă nu este C9; cheile de măsurare și de evenimente diferă de cele sub C9; etapa D verifică aceeași revizie.
  * Controale: testul adaptat eșuează pe `0e9056d` (C9) și trece pe `c794c95` (C10) și pe `00addae` (C11).
  * Testul de revizie L22 avea aceeași slăbiciune (fixa C11 / D9-L22). Acum cere valori diferite de C10, D9-L20 și D9, aceleași valori în `stage_d` și ambele chei schimbate. Eșuează pe `c794c95`.
* **După corecție:** L22 **24/24** pe Python 3.13.18 și pe 3.10.20. **L01–L22, L08b și N-5: **381/381**** (357 anterioare + 24 L22). Ambele interpretoare au rulat pe `00addae`, într-un worktree separat, cu importurile verificate din arborele lui `phonolab-v2` (pluginul de origine): 3.13.18 în 40 min 51 s, 3.10.20 în 53 min 50 s. `git status` pe worktree este gol după rulări.
* **Regresie:** aceleași suite C, D și R, același interpret (Python 3.13.18). Codul nou este `a875fe1`; `00addae` schimbă numai două fișiere `test_remediere_*`, care nu fac parte din C, D sau R. Baza este rularea L21 pe `d3b04e6`, al cărei cod este identic cu `c794c95`. Rulările L22 au fost paralele pe aceeași mașină de 4 nuclee, deci duratele nu sunt comparabile.
  * **C: 45 eșuate, 124 trecute, 1 omis**, ca baza. Lista celor 45 este identică. Liniile `E` sunt identice rând cu rând, după normalizarea adreselor de memorie din mesajele pytest (`<function all at 0x…>`).
  * **D: 13 eșuate, 57 trecute, 2 erori de colectare** (`test_stage_d2.py`, `test_stage_d4.py`), ca baza. Lista este identică, la fel liniile `E` după aceeași normalizare. `test_orchestrator_end_to_end_on_synthetic_events` se oprește tot la garda D9 a ferestrei (`events.py:1169`).
  * **R: 101 trecute, 1 omis**, ca baza.
  * Nicio schimbare de rezultat în C, D sau R: niciun eșec nou și niciun eșec dispărut.
* **Ce teste ajung efectiv la codul modificat și unde se opresc.** Măsurat cu un plugin pytest care înfășoară, la configurare, patru funcții. Sursele nu se modifică, deci amprentele producătorului rămân aceleași.
  * `common_slope_ratio` (raport emis / NaN);
  * `SpectralTensor._second_derivative` (grilă uniformă / neregulată);
  * `first_sign_change` (offline / în flux; cu sau fără zero exact între semne opuse; trecere găsită sau nu);
  * `_segment_summary` (centrul GLS egal sau diferit de mijlocul capetelor).
  * **AC-06 în D:** `rsr` este emis în 2 teste. `test_phase_properties_moved_by_polarity_are_recording_sensitive` trece. `test_orchestrator_end_to_end_on_synthetic_events` calculează `rsr` de 393 de ori, apoi se oprește la garda D9, înaintea verificărilor proprii (TS-01, L53). `rsr` este NaN (porțiune comună fără ambele pante demonstrate) în 4 teste, dintre care 2 eșuate pe bază: orchestratorul și `test_every_level_ordered_pair_and_every_triplet_is_generated`, care se oprește la `test_stage_d5.py:103` pe o caracteristică de triplet, apoi la importul `extend_chains` (TS-02, L53). Nicio suită C sau R nu ajunge la raport.
  * **AC-06, testul blocat la colectare.** `test_stage_d4.py::test_co_rising_components_and_ratio_of_frequency_slopes` verifică exact proprietatea: două glisandouri simultane, 400 și 1200 Hz/s, dau `rsr` ≈ 3. Nu se colectează (`ImportError` pe `triplet_relations`, TS-02). Rulat dintr-o copie a modulului care scoate doar acest nume din import (testul nu îl folosește), testul **trece pe `c794c95` și pe `a875fe1`**: martorul cu intersecție completă din suita veche este neschimbat. `test_co_evolution_uses_the_instantaneous_ratio` eșuează pe ambele revizii cu `KeyError: 'lr_s_stationary_share'`, înaintea folosirii lui `rsr`; proprietatea `rsr_one` nu este exercitată de el. Rulat prin aceeași copie, în două invocări pe fiecare revizie (41 de cazuri fără auditul de fază: 28 trecute, 13 eșuate; apoi auditul de fază singur: trecut), modulul blocat la colectare dă **același rezultat pe `c794c95` și pe `a875fe1`: 29 trecute, 13 eșuate din 42 de cazuri** (formulare corectată la L23: inițial „rulat întreg”; vezi „L23 / Clarificarea celor două rezultate D4”). Lista eșecurilor este aceeași pe ambele revizii, iar liniile `E` sunt identice după normalizarea adreselor și a căii worktree-ului. Testul auditului de fază a rulat separat, pentru că durează circa 50 de minute pe această mașină; trece pe ambele revizii. Deci codul L22 nu schimbă niciun rezultat ascuns de eroarea de colectare. Între cele 13 eșecuri, `test_frequency_glide_derivatives_and_located_extremes` se oprește la numărul de maxime (`fnmax`, linia 142), înaintea oricărei verificări de timp sau de derivată. Testul calibrării SE ale pantelor GLS pe lanțul real (`rate` 0 și 300) trece pe ambele revizii. Cele 13 eșecuri nu sunt analizate aici: aparțin TS-02 / L53, ca restul modulului.
  * **AC-20:** niciun test C, D, R sau L01–L21 nu ajunge la a doua derivată a `SpectralTensor`. Proprietatea este exercitată numai de L22 (5 teste pe grile neregulate, 2 uniforme). `test_fourier.py` (în afara suitelor C/D/R, rulat separat cu trasarea) cere `amplitude_acceleration` o dată, pe o grilă uniformă, unde valoarea este neschimbată, și verifică numai forma (15 trecute, 1 omis).
  * **AC-22:** căutarea trecerii prin zero este atinsă de C 18 teste offline și 11 în flux, D 2 teste offline și L01–L21 11 teste (5 offline, 6 în flux).
    * Un singur apel din C, D, R și L01–L21 conține un zero exact între semne opuse: `test_stage_c2.py::test_low_amplitude_and_unresolved_components_never_become_absent`, pe o curbură de zgomot cuantificată în multipli de 2⁻⁴⁴ ≈ 5,7·10⁻⁸. Acolo prima schimbare de semn precede zeroul, deci rezultatul (0,147667 s) este identic cu regula veche, verificat cu o sondă separată. Testul eșuează pe bază și pe codul nou la `test_stage_c2.py:321`, pe starea energiei, nu pe inflexiuni.
    * Toate celelalte apeluri nu au zerouri, unde funcția este identică cu regula veche.
    * Inflexiunile sinusoidei din `test_stage_c.py::test_nonlinear_trajectories` (3 găsite, eroare sub 1 ms) trec: este controlul pozitiv pe lanțul real.
    * Eșecurile C care ating funcția (`test_linear_chirps`, `test_measure_cli`, `test_near_zero_amplitude`, `test_phase_change`, `test_declared_latency_covers_measured_availability`, `test_prefix_on_every_quantity`) se opresc la aserțiuni despre alte mărimi: eroarea de frecvență a chirpului, codul de ieșire al auditului, punctele sub prag, eroarea de fază, latența, diferența de prefix. Sunt aceleași ca pe bază (grupurile din diagnosticul C).
    * Cazul +, 0, − este exercitat numai de L22.
  * **AC-27:** centrul GLS diferă de mijlocul capetelor în lanțurile reale: D 5 teste (26 482 de apeluri), L01–L21 42 de teste. Deci `fs_t` / `Ls_t` se schimbă ori de câte ori punctele alese nu sunt simetrice.
    * Singura aserțiune pe acest timp din regresie, `test_stage_d5.py::test_no_derivative_spans_an_unmeasured_interval` (`0 ≤ Ls_t ≤ 0,5`), trece.
    * Valoarea derivatei la timpul exportat este verificată numai de L22.
    * Testele D eșuate care ating funcția sunt orchestratorul (garda D9) și `test_every_level_ordered_pair_and_every_triplet_is_generated` (caracteristica de triplet); ambele se opresc înaintea oricărei verificări de timp.
  * **R:** nicio suită R nu ajunge la vreunul dintre calculele modificate (fișierul de trasare a rămas gol).

#### Limite rămase

Rezultatele negative sunt incluse.

* **AC-22:** testele impun curbura exact zero; pe lanțurile reale zerourile exacte apar prin cuantificarea curburii (un caz în regresie, cu rezultat neschimbat). Remedierea nu adaugă nicio toleranță în jurul lui zero: un astfel de prag ar fi un epsilon arbitrar. O curbură de zgomot care schimbă semnul repetat dă în continuare prima trecere, ca înainte; semnificația flancurilor este a regulii existente a descriptorilor, nu a acestui lot.
* **AC-06:** marginea de covarianță folosește |ρ|, cazul cel mai defavorabil. Când corelația reală are semn opus, SE-ul raportat este conservator. Raportul se formează numai pe o porțiune comună cu ambele pante demonstrate; altfel nu există, chiar dacă fiecare componentă are separat o pantă măsurată.
* **AC-06, testul audio:** primele variante de stimul (0,6 s, mod intern) nu emiteau `rsr` nici pe codul vechi. La 4 ms pantele erau nemăsurabile, iar la 8–64 ms nu exista nicio componentă. Observația cu zero componente nu a fost investigată aici; probabil ține de problemele C cunoscute și este în afara L22.
* **AC-20:** prima accelerație definită este pe rândul 2, ca înainte. Pe primele două rânduri valoarea rămâne NaN (nedefinită, nu interpolată).
* **AC-27:** momentul derivatelor segmentelor indexate (`seg{k}_d*`) nu se exportă, ci este documentat ca centrul ajustării lor. Exportul lui separat ar fi o caracteristică nouă și nu face parte din AC-27.
* **Reviziile C11 / D9-L22** invalidează toate măsurătorile C, evenimentele din cache, `EventSet`-urile și checkpointurile D, inclusiv cele ale căror valori nu se schimbă.
* **EV-04 rămâne deschis.** Nimic din L22 nu a rulat pe GPU.
* **Experiment sau hardware:** NU NECESITĂ, pentru toate patru.

### L23 · AC-25 (HIGH), AC-26 (HIGH), AC-32 (MEDIUM) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Autorizare:** utilizatorul, 2026-12-12, exclusiv pentru L23. Punct de plecare: registrul și codul de la `8e2951b`. Pentru `phonolab/`, codul este identic cu `00addae` (L22).
* **Commitul codului:** `91d42c7` (remedierea, testele L23, documentația). Registrul este actualizat în commitul următor.
* **Reproducerile pe codul vechi** s-au făcut pe `8e2951b`, într-un worktree separat, cu Python 3.13.18 și importurile verificate din arborele bazei. Toate folosesc numai date sintetice. Referințele sunt calculate independent de codul testat:
  * AC-25: ponderi GLS directe pe covarianța nealbită și reajustări explicite cu câte un punct șters;
  * AC-26 și AC-25: derivata analitică a polinomului, luată la ancora fitului;
  * AC-32: |d1| + 2·SE din aceleași câmpuri exportate.

#### Clarificarea celor două rezultate D4 raportate la L22 (28/13 din 41 și 29/13 din 42)

Clarificarea se sprijină pe jurnalele rulărilor L22 cu copia temporară a lui `tests/test_stage_d4.py`. Copia scoate din import numai `triplet_relations`, nume pe care testele nu îl folosesc.

* **Ce s-a rulat.** Copia colectează 42 de cazuri din 41 de funcții. Singurul test parametrizat este `test_gls_slope_standard_errors_are_calibrated_on_the_real_chain`, cu `rate` ∈ {0, 300} (cazurile 2 și 3 în ordinea colectării).
* **Prima rulare, într-o singură invocare, nu s-a terminat.** A fost oprită la limita de 30 de minute a sarcinii în fundal, după 24 de rezultate (`......F...F..F..F.....F.`, identic pe bază și pe L22). S-a oprit în timpul cazului 25, `test_phase_audit_covers_every_phase_property_and_transform`.
* **A doua rulare a fost împărțită în două invocări**, pe fiecare revizie:
  * **„restul”:** `-k "not test_phase_audit_covers_every_phase_property_and_transform"`, adică 42 colectate, 1 deselectat, **41 rulate: 28 trecute, 13 eșuate** (≈ 1 h pe fiecare revizie). Primele 24 de rezultate coincid caracter cu caracter cu cele ale primei rulări.
  * **„faza”:** numai cazul deselectat, **1 trecut** (50 min 20 s pe bază, 54 min 41 s pe L22).
* **Cele două cifre.** „28/13 din 41” (spus numai în mesajul de raportare, nescris în registru) este rezultatul invocării „restul”, fără cazul auditului de fază. „29/13 din 42” (în registru, secțiunea L22) este suma celor două invocări: același set de 41, plus **cazul suplimentar `test_phase_audit_covers_every_phase_property_and_transform`, trecut**. Nu există un caz rulat de două ori și nici unul pierdut. Formularea din registru „rulat întreg prin aceeași copie” este inexactă: cele 42 de cazuri au fost rulate în două invocări, nu într-una.
* **Rezultatul copiei temporare și starea modulului sunt lucruri distincte.**
  * **Copia temporară** (în afara proiectului, fișierul de teste modificat): 29 trecute, 13 eșuate din 42, identic pe `c794c95` și pe `a875fe1`. Pentru L23, rezultatul pe `91d42c7` este mai jos.
  * **Modulul din proiect** `tests/test_stage_d4.py` este neschimbat și rămâne **blocat la colectare** (`ImportError` pe `triplet_relations`, TS-02 / L53). Cele 42 de cazuri ale lui (41 de funcții) **nu au niciun rezultat** în suita proiectului: rulările D raportează o eroare de colectare, nu trecute sau eșuate. Rezultatul copiei nu se atribuie modulului și nu schimbă nicio numărătoare a suitei D.

#### AC-25 · testul Hausman cu varianțe incompatibile

* **Referința independentă.** Ponderile derivatei de ordin k a polinomului de grad m se calculează direct: `k!/h^k · [(X′V⁻¹X)⁻¹X′V⁻¹]_k`, cu V = D R_w D nealbită, fără factorizarea folosită de cod. Contrastul are ponderile g = w(m+2) − w(m), iar varianța lui sub fiecare covarianță admisibilă Σ_j = D R_j D este g′Σ_j g. Scala se recalculează din reziduuri, ca `r′V⁻¹r / max_j tr(A′V⁻¹A Σ_j)`. Jackknife-ul comun este calculat din reajustări GLS explicite, fiecare cu un punct șters (covarianța punctelor rămase) și evaluată la centrul punctelor rămase.
* **Identitatea, verificată algebric pe referință.** Pe grila asimetrică cu ferestre suprapuse (cadrele 0…39, apoi goluri de 6, 9, 13, 17, 22, 30 de cadre; hop 1 ms, fereastra 16 ms; 16 puncte GLS):
  * Var(h − l) = Var(h) − Var(l) are loc sub covarianța de lucru R_w, până la 10⁻⁶ relativ;
  * sub cealaltă covarianță admisibilă a frecvenței, R_w′, identitatea nu are loc: 157,07 față de 160,70 pentru (k, m) = (1, 1), o diferență de ≈ 2 % pe această grilă;
  * codul vechi lua în plus maximele pe modele separat pentru fiecare grad, inflația cu χ² propriu fiecărui grad și jackknife-uri separate.
* **Prima operație greșită.** `trajectory.py:341` (`_stable_derivative`): `spread = sqrt(|se(m+2)² − se(m)²|)`. Prin inflația cu χ² al gradului m, care conține și mișcarea testată, `se(m)` crește proporțional cu mișcarea. Raportul diferență / dispersie devine atunci independent de amplitudinea mișcării: testul nu poate respinge, oricât de mare este deplasarea gradului inferior.
* **Stimulul capăt la capăt.** O cubică exactă a nivelului, L = 60 + 10(t − 0,03) + c₃(t − 0,03)³, cu SNR 30 dB, hop 4 ms, fereastra 16 ms, este trecută prin `component_dynamics`. Referința este derivata analitică la timpul exportat `Ls_t`.

| Grilă (cadre), c₃ | `8e2951b`: `Ls` (± SE) | referința | L23 |
|---|---|---|---|
| 0, 4, 8, 12, 16, 20; c₃ = 10⁵ | **169,28** ± 71,01 | 40,0 | 40,0 ± 10,59 |
| idem, c₃ = 10⁶ | **1602,8** ± 710,1 | 310,0 | 310,0 ± 10,59 |
| idem, c₃ = 10⁷ | **15 938** ± 7100,6 | 3010 | 3010 ± 10,59 |
| 0, 2, 4, 8, 12, 16, 20, 24; c₃ = 10⁵ / 10⁶ / 10⁷ | **228,9 / 2199,5 / 21 905** | 60,7 / 517 / 5080 | egal cu referința |
| 0, 1, 2, 3, 4, 8, 12, 16, 20 (control); c₃ = 10⁵ / 10⁶ / 10⁷ | 10,133 / 11,333 / 23,333 | aceleași | aceleași |

  * Pe codul vechi, pe primele două grile se exporta panta polinomului de gradul 1, cu o SE care nu acoperă adevărul (de exemplu 15 938 ± 7101 față de 3010), iar raportul eroare / SE rămânea același la orice amplitudine.
  * Pe grila de control, codul vechi alegea cubica: raportul fix cădea acolo de partea respingerii.
* **Consumatorii, urmăriți până la capăt.** `_stable_derivative` → `_polynomial_degree` → `derivatives`. De aici, rezultatul ajunge pe trei căi:
  * `measurable_segments` (segmentele și împărțirea lor), apoi `_segment_summary` (`{q}s`, `{q}c`, `{q}3`, `_ub`, `stab`), `indexed_segment_features` (`{q}seg<k>_d1…d3`) și `component_dynamics`, deci tabelul `EventSet` prin `segment_features`;
  * `events.group_relations` (divergența derivatelor membrilor unui grup);
  * `common_slope_ratio` (`rsr` al perechii).
* **Remedierea.**
  * `trajectory.hausman_contrast(fits, m, k)` calculează contrastul din vectorii de ponderi pe aceleași date albite, `g′M_j g` pentru fiecare covarianță admisibilă (cea mai mare este păstrată), înmulțit cu χ² redus al **gradului m + 2**. Sub ipoteza testată, scala reziduurilor gradului m + 2 estimează zgomotul nemodelat pentru ambii estimatori.
  * `gls_fits` păstrează intern ponderile (`_w`) și replicile jackknife (`_reps`). Cheile cu `_` nu devin caracteristici: `derivatives` copiază numai câmpurile numite, iar `gls()` le filtrează.
  * Fără inflație și fără jackknife, sub covarianța de lucru, varianța este exact diferența vechilor varianțe (controlul trece).
* **Rezultat negativ al implementării: jackknife-ul comun nu este prag minim.** Prima variantă lua maximul dintre varianța de model și jackknife-ul contrastului, ca la erorile standard. Trasarea pe grila de control a arătat că varianta aceasta reintroduce defectul: pe cubica exactă exporta **15 074 ± 6526 dB/s față de 23,3 dB/s** (iar codul vechi dădea acolo valoarea corectă).
  * Cauza: gradul m este inadecvat ori de câte ori se ajunge la test, iar replicile lui urmează deplasarea polinomului. Pe cubica exactă, jackknife-ul contrastului crește exact cu pătratul amplitudinii (×100 pentru c₃ × 10), în timp ce varianța sub ipoteza testată nu se schimbă.
  * Jackknife-ul comun se calculează pe aceleași ștergeri și se raportează (`jackknife`), dar decizia folosește varianța sub ipoteza testată.
  * O eroare a testului fără prag minim respinge o derivată stabilă. Aceasta este direcția conservatoare: grad mai mare cu SE proprie sau nicio derivată. Testul nu mai acceptă o derivată deplasată cu o SE care nu acoperă adevărul.
* **Rata de respingere sub ipoteză (orientativ, nu calibrare).** Simularea are adevăr liniar și o împrăștiere albă de 4 ori SD-ul modelat, deci gradul 1 este inadecvat, dar derivata nu este deplasată. Au fost 600 de realizări cu semințe fixe. Pragul 2·SD este cel existent și nu a fost ajustat.

| Grilă | testate | `8e2951b` respinge | L23 respinge | t de referință, P(\|t\| > 2) |
|---|---|---|---|---|
| 12 puncte independente, asimetrice, nivel | 597 | 39 (6,5 %) | 52 (8,7 %) | t₈: 8,0 % |
| 32 de puncte suprapuse, asimetrice, frecvență | 600 | 23 (3,8 %) | 34 (5,7 %) | t₂₈: 5,5 % |

  * Rata nouă corespunde pragului 2·SD aplicat unei scale estimate cu df − p grade de libertate. Rata veche era mai mică, prin amestecul inflațiilor.
  * Calibrarea acoperirii rămâne experimentul **EV-03**, cu propria incertitudine. Rezultatele de aici nu o înlocuiesc.

#### AC-26 · o pantă măsurabilă dispare când gradul următor nu poate fi ajustat

* **Stimul.** Cinci ferestre independente, cadrele 0, 4, 8, 12, 16 (la exact o fereastră distanță: corelația zero, n_eff = 5), hop 4 ms, fereastra 16 ms. Parabola este L = 60 + 40t + 3000t², cu SD 0,1 dB.
  * Gradul 1 este respins (χ² redus 275 fără zgomot, 298 cu zgomot; limita 5,42), gradul 2 este acceptat (0, respectiv 1,81, sub limita 6,91), iar gradul 3 lipsește (5 < 6 puncte).
  * Referința: derivata analitică 40 + 6000·centru la ancora fitului (centrul 0,032 s, deci 232 dB/s).

| | `8e2951b` | referința | L23 |
|---|---|---|---|
| `derivatives`, fără zgomot | `d1` NaN, `d1_lim` = 1 (LIMIT_INFORMATION) | 232 | 232 (gradul 2, `d1_rule` = adecvat, `d1_open` = 1) |
| `derivatives`, zgomot SD 0,1 (sămânța 23) | NaN | 232 | 230,26 ± 2,66 (0,65 SE; gradul 2) |
| `component_dynamics`, SNR 30 dB (SD 0,2525 dB), cu zgomot | `Ls`, `Lseg1_d1` NaN, `Ls_lim` 1, `Lnseg` 0 | 232 | 227,61 ± 6,71 (0,65 SE), `Lstab` 1, `Lnseg` 1 |
| idem, fără zgomot | NaN | 40 + 6000·(t₀ + `Ls_t`) | egal, la 10⁻⁹ |

* **Prima operație greșită.** `trajectory.py:356` (`_polynomial_degree`): `if stable is None: return None, LIMIT_INFORMATION` oprea căutarea înaintea gradului m + 1.
* **Remedierea.**
  * O comparație nedecidabilă se numără și căutarea continuă cu gradul următor.
  * `LIMIT_INFORMATION` rămâne numai dacă niciun grad examinat nu este ales și cel puțin o comparație a fost nedecidabilă; altfel rezultatul este `LIMIT_MODEL`, ca înainte.
  * Motivul deciziei este păstrat în `derivatives`: `d{k}_rule` (1 adecvat χ², 2 stabil la contrast, NaN nemăsurat) și `d{k}_open` (gradele trecute nedecise). Sunt dovezi interne, nu caracteristici exportate.
* **Controale.**
  * Cinci puncte pe o cubică puternică: gradele 1 și 2 sunt respinse, cubica nu se poate ajusta, deci rezultatul rămâne NaN, cu LIMIT_INFORMATION și `d1_open` = 2.
  * Linia adecvată la gradul 1 este neschimbată.
  * Vibrato-ul fără polinom de grad mic, cu toate comparațiile decidabile, rămâne la LIMIT_MODEL, cu `d1_open` = 0.

#### AC-32 · limita de detectabilitate a fiecărui segment indexat

* **Stimul direct.** Un ton staționar (1000 Hz, −20 dB) are două bucăți: cadrele 0–79 cu SNR 50 dB și cadrele 200–239 cu SNR 14 dB. Ambele segmente au `stab` = 0.

| Segment | `d1_se` | `ub` = \|d1\| + 2·SE | `8e2951b`: exportat | L23 |
|---|---|---|---|---|
| `fseg1` | 0,2823 Hz/s | 0,5645 Hz/s | numai `stab` = 0 | `fseg1_ub` = 0,5645 Hz/s |
| `fseg2` | 49,61 Hz/s | 99,21 Hz/s | numai `stab` = 0 | `fseg2_ub` = 99,21 Hz/s |
| `Lseg1` | 0,04250 dB/s | 0,08500 dB/s | numai `stab` = 0 | `Lseg1_ub` = 0,08500 dB/s |
| `Lseg2` | 7,468 dB/s | 14,94 dB/s | numai `stab` = 0 | `Lseg2_ub` = 14,94 dB/s |

  * Pe codul vechi numai rezumatul păstra o limită (`fs_ub` = 0,5645, `Ls_ub` = 0,0850, ale segmentului cel mai informativ).
  * Pe codul vechi `SHAPE_INDEXED` nu accepta `ub`, iar `feature_units` dădea „?” pentru `Lseg2_ub`.
* **Capăt la capăt, prin audio și RESUME.** Semnalul: ton de 1000 Hz, 0,6 s la 16 kHz, amplitudine 0,3 până la 0,25 s, 0 până la 0,31 s, apoi 0,004, plus zgomot alb de 10⁻³. Acesta trece prin `measure_events`, apoi prin `segment_features`.
  * Rezultă o componentă cu două bucăți, ambele cu `stab` = 0: `Lseg1_ub` = 0,02336 dB/s și `Lseg2_ub` = 4,3036 dB/s, `fseg1_ub` = 0,1462 Hz/s și `fseg2_ub` = 9,370 Hz/s.
  * Rezumatul (`Ls_ub` = 4,3036) este al segmentului al doilea, cu `n_eff` mai mare. Limita segmentului precis se pierdea pe codul vechi.
  * După `EventCache.put` / `get` și recalcularea `segment_features`, stările și limitele sunt identice. După `EventSet.save` / `load`, fiecare coloană `*_ub` are aceeași valoare, iar unitatea ei este Hz/s sau dB/s.
* **Prima operație greșită.** `trajectory.py:896` (`indexed_segment_features`) exporta `stab` fără `ub`, iar `SHAPE_INDEXED` (`:642`) nu avea câmpul.
* **Remedierea.** `{q}seg<k>_ub = item["ub"]` (NaN cu `stab` NaN) și `ub` adăugat în `SHAPE_INDEXED`. Unitatea rezultă din `shape_unit`: unitatea pantei (Hz/s, dB/s, 1/s, dB/s pentru `Ltilt_`).
* **Consumatorii.**
  * `uncertainty.status_of` dă `IS_UNCERTAINTY` (sufixul `_ub`), iar familia este `component:Lseg<k>_ub`.
  * Gramatica sare `_ub` ca incertitudine, nu ca intrare de relație (`grammar.py:328`, `:363`).
  * Coloanele intră în `EventSet` și în export.
* **Legarea stării de o toleranță fizică:** **PARȚIALĂ.** Niciun consumator din D nu cere o toleranță fizică pentru `stab` (verificat prin căutare în `phonolab/`). `stab` intră în D ca proprietate discretă (unitatea „order”, statutul `DISCRETE`). Perechea (`stab`, `ub`, unitatea) este acum exportată pentru orice consumator care o cere. Nu a fost adăugat un ajutor nefolosit.

#### Implementare

* **`phonolab/trajectory.py`:**
  * `_jackknife` întoarce replicile, iar varianța este calculată de `_jackknife_variance`;
  * `gls_fits` păstrează `_w`, `_reps` și `_M`; `hausman_contrast` este nouă, iar `_stable_derivative` o folosește;
  * `_polynomial_degree` (AC-26) și `derivatives` adaugă `d{k}_rule` și `d{k}_open`;
  * `indexed_segment_features` exportă `ub`, iar `SHAPE_INDEXED` acceptă câmpul;
  * `TRAJECTORY_REVISION` D9-L22 → D9-L23.
* **`FEATURES_REVISION`** urmează automat: `D9-L22+D9-L23+S12`. `MEASUREMENT_REVISION` (C11) și `EVENTS_REVISION` (D9-L22) nu se schimbă.
* Documentat în `docs/ARHITECTURA.md`. Niciun prag nu s-a schimbat: α al adecvării 0,001, 2·SD al contrastului și |d1| > 2·SE al stabilității sunt cele existente.
* **Cache-uri și reluare.** Verificarea s-a făcut cu codul vechi real: un worktree pe `8e2951b` a scris, iar codul nou (`91d42c7`) a citit, dintr-o rădăcină nouă. Seturile scrise de codul vechi:
  * evenimentele unui interval într-un `EventCache` (float32);
  * măsurătorile C ale unui corpus sintetic de 4 vorbitori într-un `MeasureCache` (24 de intrări);
  * cache-ul de evenimente al etapei D (`collect_events`, 24 de intrări);
  * un rând în registrul grupurilor (`GroupLedger`);
  * un `EventSet` salvat, cu proveniența VERIFIED la producător.

  Rezultatele la citirea cu codul nou:
  * **`EventCache`:** aceeași cheie (`4d383936…`), producătorul VERIFIED (evenimentele stocate ating din `trajectory` numai `piece_ids`, neschimbată). Intrarea veche este găsită și refolosită (1 intrare și după).
  * **Măsurătorile C:** 24 refolosite, 0 recalculate. Cheia configurației `1e80c907…` este neschimbată.
  * **Cache-ul de evenimente D:** refolosit, 24 → 24 de intrări.
  * **`EventSet`-ul vechi:** refuzat de `stage_d.eventset_provenance` cu `REVISION_CHANGED` (`features_revision` `D9-L22+D9-L22+S12` → `D9-L22+D9-L23+S12`), deci checkpointurile D construite pe el nu se reiau. `EventSet`-ul recalculat are proveniența VERIFIED și 229 de coloane față de 225: cele 4 coloane `*seg<k>_ub` ale celor două componente-traiectorii.
  * **Registrul grupurilor:** rândul scris de codul vechi nu este vizibil sub revizia nouă, deci grupurile se reexaminează.
  * **Concluzie:** se refolosesc numai măsurătorile și evenimentele stocate, a căror valoare nu depinde de codul schimbat; tot ce derivă din traiectorii se recalculează.

#### Testele L23

* `tests/test_remediere_l23.py`: 29 de cazuri, nou. Numai stimuli sintetici. Numele noi (`hausman_contrast`, `RULE_ADEQUATE`) sunt accesate prin modul, în interiorul testelor, deci fișierul se colectează și pe codul vechi.
* **Toleranțele sunt fixate de aritmetică**, nu alese după rulare: 10⁻⁸ relativ pentru aceeași algebră calculată pe două căi; 10⁻⁶ pentru jackknife (ștergeri explicite față de identitatea variabilei fictive) și pentru polinoamele exacte ale lanțului; 10⁻⁹ pentru parabolă.
  * O primă formulare a testului identității cerea o abatere de peste 5 % sub R_w′. Pragul era ales arbitrar, iar abaterea reală este ≈ 2 %. Testul a fost rescris pe proprietate: identitatea are loc la 10⁻⁶ sub R_w și nu are loc la aceeași toleranță sub R_w′.
  * Singura limită statistică este „în 3 SE” pentru un caz cu zgomot și sămânță fixă; abaterea observată este de 0,65 SE, atât în `derivatives`, cât și în lanț.
* **AC-25 (20):**
  * contrastul = forma pătratică sub fiecare covarianță admisibilă, inflația și verdictul (6: k, m ∈ (1, 1), (2, 2), (1, 2) × frecvență / nivel);
  * identitatea numai sub R_w;
  * jackknife-ul comun = ștergerile explicite (2);
  * panta exportată a cubicei exacte = derivata analitică, pe 3 grile × 3 amplitudini (9, dintre care 3 pe grila de control);
  * jackknife-ul nu este prag minim;
  * controlul identității sub covarianța de lucru.
* **AC-26 (5):**
  * parabola pe cinci ferestre, fără și cu zgomot (2);
  * panta ajunge în caracteristicile componentei;
  * controlul negativ (niciun grad, LIMIT_INFORMATION);
  * controalele linie adecvată și vibrato (LIMIT_MODEL).
* **AC-32 (3):** limita și unitatea fiecărui segment; statutul de incertitudine și familia; capăt la capăt prin audio, `EventCache` și `EventSet`.
* **Revizie (1):** revizia diferă de D9 și D9-L22, `FEATURES_REVISION` o conține, iar producătorul evenimentelor stocate nu atinge funcțiile schimbate, pe care producătorul caracteristicilor le atinge.
* **Statică:** `py_compile` trece pe 3.13.18 și 3.10.20 pentru fișierele schimbate; `pyflakes` (3.13) nu raportează nimic; modulele se importă din arborele testat (pluginul de origine).
* **Înainte de corecție** (testele L23 pe `8e2951b`, Python 3.13.18, importurile din arborele bazei): **26 eșuate, 3 trecute din 29.**
  * **12 eșecuri de comportament:**
    * AC-25: panta exportată pe primele două grile, la cele trei amplitudini (6; de exemplu 15 938 față de 3010);
    * AC-26: parabola fără și cu zgomot, `d1_deg` NaN în loc de 2 (2), și panta în lanț, NaN (1);
    * AC-32: `fseg1_ub` lipsește (KeyError); familia `component:Lseg2_ub` nu este recunoscută; 0 limite după reluare (3).
  * **13 eșecuri de interfață:**
    * `hausman_contrast` lipsește (11);
    * `d1_rule` lipsește (2). Aceste două teste trec pe codul vechi toate aserțiunile anterioare (LIMIT_INFORMATION pentru controlul negativ, linia adecvată), deci comportamentul controalelor este neschimbat.
  * **1 eșec de revizie** (D9-L22).
  * **3 controale trecute:** grila de control a cubicei, la cele trei amplitudini.
* **Unde se opresc testele și ce test ajunge la proprietate.** Eșecurile de comportament se opresc la aserțiunea proprietății. Cele 11 eșecuri `hausman_contrast` se opresc la apelul numelui nou, înaintea proprietății. Comportamentul vechi al proprietății lor este însă exercitat de testele lanțului cubic (aceeași decizie, prin API-ul vechi) și de reproducerile de mai sus.
* **După corecție:** L23 **29/29** pe Python 3.13.18 și pe 3.10.20.
* **Suita cumulativă** L01–L23, L08b și N-5 (`tests/test_probleme_deschise.py`): **410/410** (381 anterioare + 29 L23) pe Python 3.13.18 (1 h 39 min) și pe 3.10.20 (1 h 53 min), pe `91d42c7`, în worktree-ul neschimbat pe toată durata, cu importurile verificate din arborele testat (pluginul de origine).
* **Regresia C/D/R pe revizii fixe** (`91d42c7` față de baza L22 `00addae`, același interpret 3.13.18; normalizate adresele și calea worktree-ului):
  * **C:** 45 eșuate, 124 trecute, 1 sărit. Lista eșecurilor și liniile `E` sunt identice cu baza.
  * **D:** 13 eșuate, 57 trecute, 2 erori de colectare (`test_stage_d2.py`, `test_stage_d4.py`). Lista eșecurilor și liniile `E` sunt identice cu baza.
  * **R:** 101 trecute, 1 sărit, identic cu baza.
* **Ce teste ajung la codul schimbat** (pluginul de trasare înlocuiește `_stable_derivative`, `_polynomial_degree` și `indexed_segment_features` și consemnează pentru fiecare apel decizia nouă alături de cea pe care ar fi luat-o regula veche `sqrt|se(m+2)² − se(m)²|` pe aceleași fituri):
  * **C și R:** niciun apel. Nicio decizie de grad și niciun segment indexat; rezultatele identice nu exercită L23.
  * **L01–L22:** 4 teste trec prin decizii schimbate și trec: `test_dsr22_perturbation_masks_every_resolution` (L13; 56 de decizii „stabil” vechi devenite „instabil”, 5 invers, 70 nedecidabile, 8 pante recuperate de AC-26), cele două teste TS-07 din L18 (câte 19 inversări), `test_int06_admissible_error_energy_in_the_band_is_not_present` (L19; 3) și două teste AC-06 din L22 (3). Niciunul nu verifică valoarea unei derivate alese astfel; ele verifică măștile, suportul comun, starea benzii și raportul pantelor, care nu se schimbă.
  * **D:** 7 teste ajung la codul schimbat. Pe ansamblu: 32 226 de decizii Hausman identice, **28 161 „stabil” vechi devenite „instabil”**, 225 invers, 6001 nedecidabile; 1591 de pante recuperate de AC-26 și 3096 rămase la LIMIT_INFORMATION; 43 868 de apeluri ale segmentelor indexate, dintre care 1941 cu două segmente `stab` = 0. Inversările vin aproape toate din `test_orchestrator_end_to_end_on_synthetic_events` (18 854) și `test_phase_properties_moved_by_polarity_are_recording_sensitive` (9261), plus `test_signal_level_events_recover_speaker_scaled_components` (46).
  * Dintre cele 7, trec 3 (`test_signal_level_events_recover_speaker_scaled_components`, `test_phase_properties_moved_by_polarity_are_recording_sensitive`, `test_no_derivative_spans_an_unmeasured_interval`). Eșuează 4, cu aceleași linii `E` ca pe bază: testul end-to-end se oprește la garda D9 a ferestrei (probă veche, TS-01 / L53); `test_stage_d_audit_command_passes` la `KeyError` pe `crank1~2:rph_s`; cele două teste D5 la nume absente (`crank1~2~4:sr` la res16) și la aserțiunea de prezență a evenimentului indexat. Toate patru sunt diagnosticate înainte de L23 (secțiunea „Diagnosticul eșecurilor C (45), D (13)…”), iar niciunul nu ajunge la o aserțiune despre gradul ales sau despre `seg<k>_ub`.
  * Proporția inversărilor în D (46,6 % din deciziile luate) arată cât de des testul vechi declara stabilă o derivată pe care contrastul corect o respinge pe semnalele sintetice cu modulații; nu este o rată sub ipoteză (aceea este în tabelul de mai sus).
* **Copia temporară a lui `test_stage_d4.py` pe `91d42c7`** (aceeași copie ca la L22; în afara proiectului; aceleași două invocări):
  * „restul”: 41 rulate, **28 trecute, 13 eșuate**, 1 deselectat (1 h 00 min 17 s); „faza”: 1 trecut (51 min 26 s). Totalul este tot 29 / 13 din 42, cu aceleași 13 nume eșuate ca pe `c794c95` și `00addae`.
  * **O linie `E` diferă, în același test eșuat: un rezultat negativ al L23.** `test_propagated_standard_errors_are_never_anti_conservative_under_noise` (`perturbation_sensitivity`, vibrato și ton staționar, 16 și 32 ms, 10 realizații, sămânța 1) dădea `{'compared': 4589, 'underestimated': 18, …}` pe bază și dă **`{'compared': 4741, 'underestimated': 92, …}`** pe L23. Testul eșua deja (18 ≠ 0) și eșuează acum cu 92. Rulat direct cu `details=True` pe ambele worktree-uri, rezultatul este reprodus exact (4589 / 18 și 4741 / 92).
  * **Ce s-a schimbat.** Cele 18 subestimări vechi rămân (toate vibrato: `alt#_lf`, `alt#_dL`, ratele inflexiunilor). Apar **74 noi, toate pe vibrato, toate pe nume comparate și pe bază**, unde erau supraestimate sau consistente: 68 sunt rezumatele pantelor (`fs`, `fc`, `f3`, `df_s`, `lr_s`, `lr_c`, `sr<k>_s`, `sr<k>_c`), 6 sunt segmente indexate ale lui `sr` (`seg1_d2`, `seg1_dur`). Cele 152 de nume comparate în plus sunt segmentele indexate apărute prin împărțire. Relațiile gramaticii, neevaluate de test pentru că aserțiunea pe caracteristici cade prima, trec de la 0 la 15 subestimate din 324 (pante și curburi de frecvență construite din aceleași rezumate).
  * **Cauza, urmărită pe realizații** (vibrato, res32, `crank1`). Pe bază, testul vechi nu putea respinge, iar panta de gradul 1 pe tot vibrato-ul (0,267 s) era declarată stabilă: `fs` între −74,9 și −72,0 Hz/s, cu SE ≈ 11, un singur segment. Pe L23, contrastul respinge acea pantă (LIMIT_MODEL), iar traiectoria se împarte în două segmente de 0,133 s: primul cu pantă −36…−50 Hz/s (SE ≈ 20), al doilea +69…+75 Hz/s (SE ≈ 18). Fiecare segment este reproductibil între realizații. **Rezumatul `fs` ia însă segmentul cu `n_eff` maxim (`most_informative`), iar cele două segmente au `n_eff` aproape egal:** alegerea se schimbă de la o realizare la alta (în 4 din 10 al doilea, în 6 din 10 primul; `fs_t` 0,199 s față de 0,064 s). Valoarea exportată sub același nume este deci, între realizații, panta unor intervale diferite, iar SE-ul ei, condiționat de segmentul ales, nu conține variabilitatea alegerii. La nivelul tuturor deciziilor de grad din cele 10 realizații: (k = 1, niciun grad) 1287 pe L23 față de 360 pe bază.
  * **Încadrare.** Nu este o eroare a contrastului AC-25: fiecare pantă de segment este corectă și acoperită de SE-ul ei, iar panta veche de rezumat (−74 Hz/s „stabilă” pe un vibrato) era exact derivata deplasată pe care AC-25 o elimină. Este instabilitatea selecției rezumatului dintre segmente aproape echivalente, o regulă existentă dinainte de L23 (`trajectory.most_informative`, maximul lui `n_eff`), pe care L23 o face vizibilă. Este consemnată ca **N-6** (secțiunea „Constatări suplimentare urmărite”), fără remediere în L23, care nu o autorizează. Pragul testului și criteriile nu au fost schimbate.

#### Limite rămase

Rezultatele negative sunt incluse.

* **AC-25:**
  * Pragul 2·SD aplicat unei scale estimate cu puține grade de libertate respinge sub ipoteză mai des decât 4,6 % (8,7 % la df = 8 în simulare, conform legii t). Pragul nu a fost schimbat, iar calibrarea este EV-03.
  * Jackknife-ul contrastului este calculat, dar nu intră în decizie. Dacă zgomotul real are o corelație în afara familiei admisibile, testul poate respinge prea des, ceea ce este direcția conservatoare.
  * Comparația m / m + 2 rămâne singura regulă de stabilitate; testul nu compară și m + 1.
* **AC-26:** dacă gradul m + 2 lipsește, lipsesc și toate gradele superioare (condițiile `n_eff ≥ p` și `len ≥ p + 2` sunt monotone în p). După prima comparație nedecidabilă decide deci numai adecvarea χ² a gradelor următoare, nu stabilitatea lor.
* **AC-32:** legarea stării `stab` de o toleranță fizică cerută rămâne la consumator. Niciun consumator D nu cere încă o toleranță, iar `stab` intră în D ca proprietate discretă, cu limita alături. Limita de detectabilitate nu se mai pierde, dar nicio regulă nu împiedică un consumator să compare două `stab` = 0 cu limite diferite ca stări egale.
* **N-6 (rezultat negativ al L23, neremediat):** pe vibrato, contrastul corect împarte traiectoria, iar rezumatul pantei alternează între două segmente aproape echivalente; în copia D4, subestimările trec de la 18 la 92 de caracteristici și de la 0 la 15 relații. Detaliile și criteriul propus sunt la „Constatări suplimentare urmărite / N-6”.
* **Revizia D9-L23** invalidează toate `EventSet`-urile, registrele de grupuri și checkpointurile D, inclusiv acolo unde gradul ales nu se schimbă.
* **EV-04 rămâne deschis.** Nimic din L23 nu a rulat pe GPU.
* **Experiment:** AC-25: EV-03 (acoperirea). AC-26 și AC-32: NU NECESITĂ.

## Diagnosticul eșecurilor C (45), D (13) și al celor 2 erori de colectare · 2026-12-12

Este un pas de diagnostic, cerut înainte de L21. Nu modifică niciun cod și niciun test. Nicio toleranță nu a fost schimbată. Etapele C și D rămân neaprobate. Secțiunea înlocuiește consemnarea „Cele 24 de eșecuri ale testelor etapei C · diagnostic deschis” (după L03) și completează „Regresia D după L01”.

### Cadrul și sursele

* **Revizia:** `43b33c0` (codul `0e9056d`, L20), Python 3.13.18. Modulele au fost importate din arborele testat, verificat prin `origin_plugin`.
* **Jurnalele existente:** regresia C/D a L20, cu listele de eșecuri identice pe codul nou și pe bază, și diagnosticul celor 12 teste D de la L01.
* **Bisectarea C** a rulat cele 40 de funcții de test (45 de cazuri cu parametri) cu testele fiecărei revizii. Fișierele de test C sunt neschimbate de la `27b3a19` (C5-B), verificat cu `git diff`, inclusiv `conftest.py`. Reviziile:
  * `27b3a19` (C5-B) și `6cdbc53` (D5-3): toate trec (60 trecute, 1 sărit);
  * `91e87f2` (PAS 1): 31 eșuate;
  * `038fb0b` (PAS 2): toate cele 45;
  * `9c26fde`, `17e6b16`, `34496d6`, `278af60`, `109fe1b`, `d07fc6a`, `e10e192` (PAS 3–9), `9ea08cd` (L12), `00aaa2e` (L13), `1d7c502` (L15), `b7b725f` (L16), `d60deb4` (L19, AC-01/AC-03/INT-06) și `3f0f39e` (L19, INT-06): aceleași 45, **cu aceleași linii și mesaje de oprire** ca la PAS 2;
  * `0e9056d` (L20): aceleași 45 și aceleași opriri (jurnalul regresiei L20).
* **Concluzia bisectării:** niciun eșec C nu vine dintr-un lot L01–L20. **31 apar la PAS 1, 14 la PAS 2.** Patru teste își mută punctul de oprire de la PAS 1 la PAS 2: `test_flags_and_peaks`, `test_no_invented_points_when_unresolvable`, `test_scattered_clean_points_are_not_a_long_track` și opririle echivalente ale aceleiași funcții. În tabele sunt date ambele opriri.
* **Sonde sintetice punctuale,** numai unde jurnalele nu explicau diferența. Sunt scripturi temporare, necomise, rulate pe codul curent și pe `6cdbc53`. Câteva au rulat și pe `91e87f2`, `038fb0b`, `9ea08cd`, `00aaa2e`, `d60deb4` și `3f0f39e`, unde au dat valori identice cu codul curent.
  * **Vârful principal pe component:** stările vârfului aflat la cel mult o jumătate de bin de frecvența adevărată, în fiecare cadru interior.
  * **Compoziția vârfurilor:** vârful componentei și ceilalți candidați.
  * **Prefixul cauzal:** câmp cu câmp.
  * **Amestecurile:** `flags` față de `cross_flags`.
  * **Auditul suprafețelor:** urmărirea excepției.

### Măsurătoarea comună: INTERFERENCE pe vârful principal (sonde)

Fracțiunea cadrelor în care vârful principal al unei singure componente este marcat INTERFERENCE (cauza `noncollinear`). Nivelul nominal al testului este α = 10⁻³ (pragul χ²₁ = 10,83). Codul vechi folosea toleranța fixă 0,002.

| Semnal (o singură componentă, fără zgomot) | Rezoluție | `6cdbc53` | cod curent | D² median (curent) |
|---|---|---|---|---|
| glisare 800→1600 Hz (1333 Hz/s) | 16 ms | 0 % | 99,8 % | 1,6·10⁴ |
| vibrato 1200 ± 80 Hz la 6 Hz | 16 ms | 0 % | 99,6 % | 7,8·10⁶ |
| AM 20 Hz, adâncime 0,8, 1000 Hz | 16 ms | 32,1 % | 100 % | 8,9·10⁸ |
| chirp liniar 3000 Hz/s | 16 ms / 4 ms | 0 % / 0 % | 98,6 % / 87,4 % | 1,3·10⁴ / 395 |
| ton staționar 1000,3 Hz | 16 ms | 0 % | 41,3 % | 9,2 |
| ton staționar 1000 Hz | 16 ms | 0 % | 0,8 % | 0,30 |
| ton staționar 1000 Hz, aliniere cauzală | 8 ms | 0 % | 4,0 % | 0,59 |

* **Pe semnalele cazurilor `measure_audit`** (implicit, 5 rezoluții), fracțiunea vârfurilor principale curate scade de la 0,9–1,0 la 0,0–0,3 pentru componentele modulate. Exemple:
  * traiectoria pătratică la 32 ms: 1,00 → 0,00;
  * traiectoria sinusoidală la 16 ms: 1,00 → 0,01;
  * anvelopa de 4 Hz la 32 ms: 1,00 → 0,00;
  * armonicele 5 și 12 ale complexului de 140 Hz la 32 ms: 1,00 → 0,20 și 1,00 → 0,08, deși spațierea depășește lobul principal;
  * chirpul ascendent la 64 ms: 1,00 → 0,21.
* **Vârfurile marcate sunt excluse de tracker.** Componenta rămâne fără puncte sau cu fragmente scurte, iar descriptorii pistelor devin nemăsurabili sau lipsesc.
* **Interpretare.** Testul tratează abaterea deterministă de la modelul liniar ca interferență fizică. Abaterea vine din:
  * modulație, chiar și pentru un chirp liniar, deși PAS 1 îl declară exact coliniar (afirmație valabilă pentru o fereastră gaussiană, nu pentru Blackman-Harris);
  * scurgerea deterministă, la un ton staționar fără zgomot.

  Varianța testului conține aproape numai zgomotul și limitele de format și precizie, care pe Float64 sunt foarte mici. Este mecanismul consemnat la N-1 (L01, testele D #1 și #3). Partea staționară corespunde observației din AC-42 că scurgerea deterministă nu are covarianța unui zgomot alb. **Remediere: L28** (N-1, AC-42), plus EV-01 pentru calibrarea alarmelor.

### Grupurile de eșecuri C

Coloanele: proprietatea verificată; unde se oprește (fișier:linie pe codul curent, iar între paranteze oprirea de la PAS 1 dacă diferă); rezultatul așteptat; rezultatul obținut; explicația diferenței; revizia care a introdus eșecul; ID-ul și lotul.

#### C-1 · INTERFERENCE pe componente unice (N-1 / AC-42) · 12 cazuri

| # | Test | Proprietatea | Oprire | Așteptat | Obținut | Explicația | Introdus | ID / lot |
|---|---|---|---|---|---|---|---|---|
| 1 | `test_stage_c.py::test_linear_chirps` | Frecvența, panta și amplitudinea a două chirpuri liniare (3000 și −2500 Hz/s) au erori mărginite pe punctele confirmate la toate cele 5 rezoluții | `test_stage_c.py:109` | (256, `down`): eroarea maximă de frecvență < 0,15 Hz | 211,25 Hz | Vârfurile principale sunt curate în 20–33 % din cadre la 16 ms (91–95 % la `6cdbc53`). Pe pista „down” rămân 175 de puncte confirmate. Unul singur (t = 0,4556 s, 2572,3 Hz) este la 211 Hz de linia „down” (2361,1 Hz) și la 806 Hz de linia „up”. Cum a ajuns confirmat un punct care nu stă pe nicio componentă: **diagnostic deschis** | `91e87f2` | N-1, **L28**; punctul confirmat fals: diagnostic deschis |
| 2 | `test_stage_c.py::test_nonlinear_trajectories` | Curbura și inflexiunile unei traiectorii pătratice și ale uneia sinusoidale | `test_stage_c.py:120` | curbura la 256 < 600 Hz/s² | `TypeError`: curbura este `None` | Niciun punct confirmat pe traiectoria pătratică la 16 ms. Vârfurile principale sunt curate 9 % (98 % înainte); statisticile primesc un vector gol | `91e87f2` | N-1, **L28** |
| 3 | `test_stage_c.py::test_amplitude_functions` | Amplitudinea și panta amplitudinii unei anvelope sinusoidale de 4 Hz și ale unei descreșteri exponențiale | `test_stage_c.py:143` | panta pentru `sin_modulated` < 6,5 dB/s | `TypeError`: panta este `None` | Componenta cu AM de 4 Hz este curată în 1–6 % din cadre între 8 și 16 ms și în 0 % la 32–64 ms (100 % înainte), deci nu are puncte confirmate | `91e87f2` | N-1, **L28** |
| 4–8 | `test_stage_c5.py::test_single_component_is_never_a_mixture`, parametrii `glide 1333 Hz/s`, `glide 6667 Hz/s`, `vibrato 1200 +- 80 Hz at 6 Hz`, `nonlinear glide`, `AM 20 Hz depth 0.8` | O singură componentă (glisare, vibrato, AM) își păstrează punctele de 16 ms, cu dovezi de la 64 și 240 ms, fără să fie declarată amestec | `test_stage_c5.py:121` | > 250 de puncte interioare, 0 UNRESOLVED / AMBIGUOUS | 0, 4, 1, 0 și 0 puncte | Vârfurile principale sunt INTERFERENCE în 99,8 % (glisare), 99,6 % (vibrato) și 100 % (AM) din cadre, deci trackerul nu mai formează piste. Testul nu ajunge la condiția de amestec. Parametrii `stationary`, `phase jump pi/2` și `successive 1000 -> 1060 Hz` trec | `91e87f2` | N-1, **L28** |
| 9 | `test_stage_c5b.py::test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution[blackman-harris-0.016]` | Un ton cunoscut (1000,3 Hz) este măsurat curat în ≥ 95 % din cadre la fiecare rezoluție utilizabilă | `test_stage_c5b.py:61` | ≥ 0,95 · 339 puncte curate | 179 | Ton staționar fără zgomot: vârful principal este INTERFERENCE în 41,3 % din cadre (D² median 9,2, aproape de prag). Este partea staționară a mecanismului, scurgerea deterministă tratată ca zgomot. Celelalte 11 combinații fereastră × rezoluție trec | `91e87f2` | N-1 / AC-42, **L28** |
| 10 | `test_stage_c.py::test_harmonic_complex` | Cele 24 de armonice de 140 Hz sunt urmărite unde spațierea depășește lobul principal; niciun punct confirmat în afara armonicelor | `test_stage_c.py:237` | la 512: 24 de armonice urmărite în ≥ 90 % din cadre | 2 | La 32 ms armonicele 5 și 12 sunt curate 20 % și 8 % (100 % înainte). Pistele se fragmentează sub pragul de acoperire de 90 % | `91e87f2` | N-1, **L28** |
| 11 | `test_stage_c_context.py::test_gradients_and_displacement_follow_a_chirp` | Gradienții de energie și centroid, deplasarea și panta pistei urmăresc un chirp de 2000 Hz/s cu câștig crescător | `test_stage_c_context.py:164` | `track_slope_abs_hz_per_s` PRESENT, ≈ 2000 | UNMEASURABLE (2) | Descriptorii din energie trec (centroid 2000,0 Hz/s, energie 17,37 dB/s, deriva 2,0 Hz/ms, deplasarea 2,0 Hz/ms). Numai panta pistei este nemăsurabilă: chirpul nu are puncte de pistă confirmate (descriptorul `tracks` este și el UNMEASURABLE) | `91e87f2` | N-1, **L28** |
| 12 | `test_stage_c2.py::test_numeric_audit_of_every_descriptor_family_passes` | Auditul numeric al tuturor familiilor de descriptori (`surface_audit.run`) trece | `surface_audit.py:214`, `family_temporal` | toate verificările trec | `ValueError: zero-size array to reduction operation maximum` | Semnalul FM 1500 ± 100 Hz la 5 Hz nu are niciun punct confirmat cu pantă la 16 ms (N-1). Auditul calculează `max` pe un vector gol și se oprește cu excepție, în loc să consemneze familia drept nemăsurată | `91e87f2` | N-1, **L28**. Auditul care se oprește: **AC-39 (L54)**, aceeași familie ca N-3 |

#### C-2 · Pragul absolut −100 dBFS înlocuit la PAS 1 · oracole vechi · 8 cazuri

PAS 1.3, cerut de utilizator, a înlocuit pragul universal de −100 dBFS cu limite pe cadru, după format și precizie. Pe Float64, aceste limite sunt cu sute de dB mai jos. Oracolele de mai jos presupun încă pragul vechi sau absența candidaților sub el.

| # | Test | Proprietatea | Oprire | Așteptat | Obținut | Explicația | Introdus | ID / lot |
|---|---|---|---|---|---|---|---|---|
| 13 | `test_stage_c.py::test_near_zero_amplitude` | Un ton aproape de zero nu produce puncte inventate; −80 și −60 dBFS sunt măsurate exact | `test_stage_c.py:197` | −120 dBFS: 0 puncte curate („sub pragul absolut de −100 dBFS”) | 496 | Tonul Float64 la −120 dBFS este acum peste limitele de format și precizie, deci se măsoară. Oracolul cere absența doar din cauza amplitudinii. Exact constatarea AC-38: oracolul vechi penalizează detecția reală | `91e87f2` | **AC-38 (L54)**, TS-03 (L53) |
| 14 | `test_stage_c2.py::test_low_amplitude_and_unresolved_components_never_become_absent` | O componentă de amplitudine mică nu devine ABSENT | `test_stage_c2.py:321` | −110 dB: `energy_db` UNMEASURABLE (2) | PRESENT (1) | Energia la −110 dB este peste limita de format Float64, deci este măsurată. Proprietatea de fond (niciun ABSENT) nu este contrazisă; oracolul cere nemăsurabilitate după pragul vechi. AC-38 descrie exact controlul suprafețelor la −110 dBFS | `91e87f2` | **AC-38 (L54)**, TS-03 (L53) |
| 15 | `test_stage_c_context.py::test_unmeasurable_is_not_absent` | O bandă de octavă goală este ABSENT sub prag și niciodată o valoare plafonată | `test_stage_c_context.py:146` | ton 440 Hz de 0,01: `band6_rel_db` ABSENT (0) | UNMEASURABLE (2) | Dedus din cod (`surfaces.py:370–375`): ABSENT cere energia ≤ `floor_e`, PRESENT cere energia > scurgerea benzii. Cu pragul pe cadru, energia benzii goale (scurgerea ferestrei tonului de 440 Hz) este peste `floor_e`, dar sub scurgere, deci UNMEASURABLE: absența nu este demonstrată. Nesondat separat | `91e87f2` | **TS-03 (L53)** |
| 16 | `test_stage_c3.py::test_flagged_candidates_are_excluded_frames_not_zeros` | Candidații marcați sunt cadre excluse, nu zerouri; fără marcaje, acoperirea vârfurilor este 1 | `test_stage_c3.py:403` | ton pur 1000 Hz, cadrele 20–39: `peak_frame_coverage` = 1,0 | 0,9 | În cadrele 26 și 27 apare un candidat la 6010 Hz, cu amplitudinea 1,2·10⁻¹⁵ (−298 dBFS), marcat `if_inconsistent`/`nonstationary` (cauza `model`). Referința în precizie extinsă pe eșantioanele Float64 confirmă coeficientul (5,63·10⁻¹⁴ față de 5,61·10⁻¹⁴): este conținut real al eșantioanelor (rotunjirea fazei la generarea tonului), nu eroare de calcul. Puterea lui, 3,15·10⁻²⁷, depășește `artifact_floor` (1,77·10⁻²⁷), iar pragul vechi îl elimina. 2 din 20 de cadre au candidați marcați: 0,9 | `91e87f2` | **TS-03 (L53)** |
| 17 | `test_stage_c3.py::test_track_count_change_needs_complete_evidence_on_both_sides` | Schimbarea numărului de piste cere dovezi complete la ambele rezoluții | `test_stage_c3.py:419` | cazul de bază (fără injecție): `track_count_change` PRESENT 0,0 | UNMEASURABLE | Ton pur 1000 Hz la 16 și 64 ms: chiar fără marcaje injectate, rezoluția lungă are vârfuri marcate în intervalul ales (126 INTERFERENCE din 6339 de vârfuri la 64 ms, plus candidați numerici sub −260 dBFS), deci dovada este incompletă | `91e87f2` | TS-03 (L53) pentru candidați; partea INTERFERENCE: N-1, L28 |
| 18 | `test_stage_c_fixes.py::test_stationary_tone_is_not_nonstationary_in_causal_mode` | Regresia dublei deplasări a timpului reasignat: în modul cauzal, > 95 % din vârfurile interioare ale unui ton staționar sunt curate | `test_stage_c_fixes.py:82` | la 128: > 0,95 | 0,749 | Numitorul include acum 87 de candidați sub −269 dBFS, marcați (conținut numeric admis de pragul pe cadru; 0 la `6cdbc53`), pe lângă cele 292 de vârfuri ale tonului. Dintre acestea, 8 sunt INTERFERENCE (2,7 %, peste α). Numai vârfurile tonului ar da 0,973. Timpul reasignat nu este afectat: aserțiunea de după (deplasarea la centru) nu este atinsă, dar sonda nu arată vârfuri NONSTATIONARY pe ton | `91e87f2` | TS-03 (L53); cele 8 alarme: N-1 / AC-42, L28 |
| 19 | `test_stage_c.py::test_distributed_regions` | O bandă de zgomot de 2 kHz nu este detectată ca regiune la 4 ms (mai îngustă decât 3 lobi) și este măsurată la celelalte rezoluții | `test_stage_c.py:246` | `result[64]["found"]` fals | adevărat: 15 regiuni, banda principală 875–6750 Hz, onset NaN | La 4 ms apar regiuni și fără fondul de 10⁻⁵ (31 de regiuni numai cu banda) și pe fondul singur (21). La `6cdbc53`: 0 în toate trei cazurile. Lățimea regiunilor (0–6000 Hz) depășește banda reală, semn că pragul pe cadru nu mai taie fustele de scurgere ale ferestrei. Mecanismul exact al criteriului de regiune: **diagnostic deschis** | `91e87f2` | Neatribuit; niciun ID nu descrie detecția regiunilor față de scurgere. **Diagnostic deschis** |
| 20 | `test_stage_c5b.py::test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed` | Hann 1 ms: un ton de 1000 Hz este sub banda măsurabilă (lob 2000 Hz) și nu este afirmat | `test_stage_c5b.py:46` | 0 frecvențe | 1360 de puncte, toate curate, la 1000,3 Hz (eroarea mediană 0,037 Hz) | Regula oglinzii (`2f < lob`) este neschimbată de la PAS 1. Tonul testului are 1000,3 Hz, deci 2f = 2000,6 Hz ≥ 2000 Hz: este cu 0,3 Hz în bandă. La 999,7 Hz este marcat `image`, pe ambele revizii. La `6cdbc53`, tonul de 1000,3 Hz era marcat INTERFERENCE de toleranța fixă 0,002. Premisa oracolului (1000 Hz sub bandă) ignoră cei 0,3 Hz, iar măsurarea actuală este exactă | `91e87f2` | Neatribuit; probă de aliniat la regula de bandă. **Propunere: L53**, decizia utilizatorului |

#### C-3 · Interfața eliminată la PAS 1 · 4 cazuri

| # | Test | Proprietatea | Oprire | Așteptat | Obținut | Explicația | Introdus | ID / lot |
|---|---|---|---|---|---|---|---|---|
| 21 | `test_stage_c2.py::test_region_floor_is_compared_in_raw_power_units` | Pragul regiunii se compară în unități de putere brută: zgomotul sub prag nu devine regiune | `test_stage_c2.py:171` | rulează | `AttributeError: 'Resolution' object has no attribute 'absolute_floor'` | PAS 1 a eliminat `absolute_floor`. Pragurile sunt pe cadru: `floor`, `artifact_floor`, `format_floor`, `precision_floor` | `91e87f2` | **TS-03 (L53)** |
| 22 | `test_stage_c2.py::test_spectral_gradient_uses_only_bins_above_the_floor` | Gradientul spectral folosește numai binurile peste prag | `test_stage_c2.py:199` | rulează | aceeași `AttributeError` | Ca la #21 | `91e87f2` | **TS-03 (L53)** |
| 23 | `test_stage_c2.py::test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps` | Derivatele suprafeței pe o suprafață pătratică exactă, cu goluri neregulate | `test_stage_c2.py:235` | rulează | `TypeError: temporal_derivatives() got an unexpected keyword argument 'absolute_floor'` | Argumentul se numește acum `artifact_floor` (scalar sau pe cadru) | `91e87f2` | **TS-03 (L53)** |
| 24 | `test_stage_c_context.py::test_parameter_roles_cover_every_field_and_reliability_only_tightens` | Rolurile parametrilor acoperă toate câmpurile; pragurile de fiabilitate pot fi doar înăsprite | `test_stage_c_context.py:40` | `ValueError` „relaxes” | `TypeError: ... unexpected keyword argument 'interference_tolerance'` | PAS 1 a înlocuit `interference_tolerance` cu `interference_alpha` și a eliminat `absolute_floor_dbfs`. Exact constatarea TS-03 | `91e87f2` | **TS-03 (L53)** |

#### C-4 · Contractul PAS 2 (C7): marcaje multirezoluție separate, MODULATION eliminat, revizia C7 · 11 cazuri

PAS 2 a separat calitatea locală (`flags`) de dovezile multirezoluție: UNRESOLVED și AMBIGUOUS au trecut în `cross_flags`, iar „confirmat” înseamnă `local_valid` și `cross_flags == 0`. A eliminat statusul MODULATION, a ridicat `SURFACES_REVISION` la C7 și a separat latența măsurătorii locale de latența confirmării. Probele de mai jos citesc încă vechiul contract.

| # | Test | Proprietatea | Oprire (PAS 1, dacă diferă) | Așteptat | Obținut | Explicația | Introdus | ID / lot |
|---|---|---|---|---|---|---|---|---|
| 25 | `test_stage_c5.py::test_status_packing_and_precedence` | Împachetarea statusurilor și precedența lor | `test_stage_c5.py:85` | rulează | `AttributeError: module 'phonolab.crossres' has no attribute 'MODULATION'` | MODULATION a fost eliminat la PAS 2.3 (simetria nu demonstrează modulația) | `038fb0b` | **TS-03 / TS-04 (L53)** |
| 26 | `test_stage_c3.py::test_descriptor_catalogue_lists_the_new_descriptors` | Catalogul conține descriptorii noi | `test_stage_c3.py:436` | `SURFACES_REVISION == "C6"` | `"C7"` | Revizia literală; exact constatarea TS-03 | `038fb0b` | **TS-03 (L53)** |
| 27 | `test_stage_c3.py::test_a_run_of_consecutive_clean_points_is_a_long_track` | O serie de 5 puncte consecutive este o pistă lungă; un punct UNRESOLVED la mijloc o rupe | `test_stage_c3.py:327` | cu UNRESOLVED injectat în `flags`: UNMEASURABLE | PRESENT | Proba injectează UNRESOLVED în `flags`, iar suprafețele citesc acum `cross_flags`, care lipsește din pista sintetică | `038fb0b` | **TS-03 (L53)** |
| 28 | `test_stage_c3.py::test_scattered_clean_points_are_not_a_long_track` | Puncte curate împrăștiate nu formează o pistă lungă | `test_stage_c3.py:306` (PAS 1: `:316`) | UNMEASURABLE; apoi, fără marcaje, ABSENT | PRESENT (curent); la PAS 1 UNMEASURABLE în loc de ABSENT | Curent: UNRESOLVED injectat în `flags`, ca la #27. La PAS 1: candidatul numeric de 6010 Hz din cadrul 26, aflat în golul pistei (#16), era tratat drept candidat marcat care putea ascunde o serie | `91e87f2`, apoi `038fb0b` | **TS-03 (L53)** |
| 29 | `test_stage_c.py::test_no_invented_points_when_unresolvable` | Fiecare punct curat al perechii 440 + 1234,5 Hz stă pe o componentă reală | `test_stage_c.py:98` (PAS 1: aceeași linie, la 256) | toate punctele curate la < 1 Hz | la 64: 2 puncte la 15,87 Hz | Curent: proba numără drept curate punctele cu `flags == 0`. La 64 cele 2 puncte sunt valide local, dar marcate în `cross_flags` (neconfirmate), deci nu sunt afirmate. La 256 însă există **un punct confirmat** la 1045,6 Hz (t = 0,055 s), la 189 Hz de orice componentă. Acesta este eșecul de la PAS 1 și este mascat acum de oprirea la 64. Originea lui: **diagnostic deschis** | `91e87f2`, apoi `038fb0b` | Partea de la 64: **TS-03 (L53)**. Punctul confirmat la 256: diagnostic deschis |
| 30 | `test_stage_c.py::test_flags_and_peaks` | O pereche care bate (1000 + 1060 Hz) nu are niciodată puncte curate la 4 și 8 ms; fereastra lungă o rezolvă (> 300 de puncte curate) | `test_stage_c.py:294` (PAS 1: `:297`) | la 64: niciun punct cu `flags == 0` în interior | există puncte cu `flags == 0` | Curent: marcajul de amestec este în `cross_flags`, proba citește `flags`. La PAS 1, înainte de această linie, fereastra lungă avea 254 de puncte curate în loc de > 300, prin INTERFERENCE (N-1) pe componentele rezolvate | `91e87f2`, apoi `038fb0b` | **TS-03 (L53)**; partea PAS 1: N-1, L28 |
| 31 | `test_stage_c5.py::test_harmonic_complex_off_harmonic_points_are_never_clean` | Niciun punct curat în afara armonicelor complexului de 140 Hz | `test_stage_c5.py:167` | la 64: niciun punct cu `flags == 0` în afara armonicelor | există | Ca la #30: proba citește `flags`, iar amestecul este în `cross_flags` | `038fb0b` | **TS-03 (L53)** |
| 32–33 | `test_stage_c5.py::test_simultaneous_components_are_detected_where_a_longer_window_resolves_them`, parametrii `150 Hz` și `equal beat 60 Hz` | Două componente simultane rezolvate de fereastra lungă sunt marcate la 16 ms: ≥ 90 % din puncte, ≥ 50 % UNRESOLVED | `test_stage_c5.py:142` | ≥ 90 % marcate | `150 Hz`: 0 din 26 marcate în `flags`; `equal beat`: 0 din 11 | `150 Hz`: toate cele 26 de puncte au AMBIGUOUS în `cross_flags` (alternative fizice, PAS 2.3), deci 100 % marcate în contractul nou, dar 0 % UNRESOLVED. Oracolul de 50 % UNRESOLVED precede PAS 2.3. Restul punctelor de 16 ms au fost eliminate local de INTERFERENCE (803 din 1899 de vârfuri puternice). `equal beat`: 11 puncte rămase fără niciun marcaj, nici local, nici în `cross_flags`, deși 64 ms rezolvă perechea. Motivul: **diagnostic deschis**. Parametrii `30 Hz` și `80 Hz` trec, dar cu 0 puncte, adică trec în vid, cum avertizează TS-04 | `038fb0b` | **TS-04 (L53)**; cele 11 puncte nemarcate: diagnostic deschis |
| 34 | `test_stage_c5.py::test_stream_equals_offline_causal_with_flags_and_statuses` | Streaming = offline cauzal, cu marcaje și statusuri; există UNRESOLVED | `test_stage_c5.py:271` | `np.any(flags & UNRESOLVED)` | fals | Comparația structurală și numerică trece (aserțiunea dinainte). În semnalul testului nu există niciun UNRESOLVED, nici în `flags`, nici în `cross_flags`. La 8 și 16 ms rămân 3 și 2 puncte, cu 3 AMBIGUOUS; restul sunt eliminate local de INTERFERENCE. La `6cdbc53`: 165 și 114 UNRESOLVED | `038fb0b` | TS-03 / TS-04 (L53); lipsa punctelor: grupul C-5 |
| 35 | `test_stage_c_fixes.py::test_declared_latency_covers_measured_availability` | `available_s` al fiecărui punct cauzal nu depășește centrul cadrului plus latența declarată | `test_stage_c_fixes.py:360` | `available_s` ≤ centru + max(`clean_point`, `slope_curvature_causal_fit`, `phase_deviation_after_gap`) | depășește | PAS 2.8 a separat măsurătoarea locală (`own`) de confirmarea multirezoluție (`multiresolution_confirmation`, mai târzie). `available_s` include acum confirmarea, dar proba ia maximul numai peste cantitățile locale. Testul C5 `test_latency_report_separates_local_measurement_from_confirmation`, care folosește contractul nou, trece | `038fb0b` | **TS-03 (L53)**. Disponibilitatea per cantitate: AC-17 (L29) |

#### C-5 · Dovada multirezoluție nu mai are puncte: amestecul este eliminat local · 5 cazuri

| # | Test | Proprietatea | Oprire | Așteptat | Obținut | Explicația | Introdus | ID / lot |
|---|---|---|---|---|---|---|---|---|
| 36 | `test_stage_c5.py::test_each_point_counts_one_frame_per_longer_resolution` | Fiecare punct primește exact un status per rezoluție mai lungă; amestecul 1000 + 1080 Hz produce UNRESOLVED | `test_stage_c5.py:199` | `evidence["unresolved"] > 0` | 0 | La 16 ms nu mai există niciun punct de pistă (0), deci nimic de marcat. Vârfurile amestecului sunt INTERFERENCE local (567 din 1485 de vârfuri puternice), iar restul nu formează piste. La `6cdbc53`: 312 UNRESOLVED | `91e87f2` | Vezi bilanțul grupului |
| 37 | `test_stage_c5.py::test_local_measurements_do_not_depend_on_other_resolutions` | Măsurătorile locale sunt identice cu și fără rezoluțiile lungi | `test_stage_c5.py:218` | `evidence["unresolved"] > 0` | 0 | 137 de puncte la 16 ms, 0 UNRESOLVED, 10 AMBIGUOUS. La `6cdbc53`: 156 UNRESOLVED | `038fb0b` | Vezi bilanțul grupului |
| 38 | `test_stage_c5.py::test_causal_engine_applies_the_offline_rule` | Motorul cauzal dă fiecărui punct statusul evaluării offline | `test_stage_c5.py:243` | `offline["unresolved"] > 0` | 0 | Ca la #34, același semnal | `038fb0b` | Vezi bilanțul grupului |
| 39 | `test_stage_c.py::test_crossing_keeps_identity` | Două chirpuri care se încrucișează își păstrează identitatea; încrucișarea produce UNRESOLVED | `test_stage_c.py:171` | `unresolved_points > 0` | 0 (`ambiguous_points` = 12) | Încrucișarea dă CROSSING / AMBIGUOUS după PAS 2.8. Vârfurile principale ale celor două chirpuri sunt curate în 10–15 % din cadre la 16 ms (85–90 % înainte), deci rămân 125 de puncte de pistă (716 înainte). Aserțiunile de identitate de dinainte trec | `038fb0b` | Vezi bilanțul grupului; oracolul UNRESOLVED: TS-03 (L53) |
| 40 | `test_stage_c5b.py::test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence` | La 4 ms singur, perechea 1000 + 1080 Hz pare curată (limita estimatorului); în multirezoluție punctele sunt marcate | `test_stage_c5b.py:79` | `len(alone) > 0` și toate curate | 0 puncte | La 4 ms toate cele 339 de vârfuri puternice sunt INTERFERENCE local (56 la `6cdbc53`), deci nu există piste. Testul local detectează acum perechea în lob, ceea ce contrazice premisa „limitei estimatorului” | `91e87f2` | Vezi bilanțul grupului |

**Bilanțul C-5.**

* **Cauza confirmată:** punctele de 16 ms (4 ms la #40) ale amestecului sunt eliminate de testul INTERFERENCE local înainte de evaluarea multirezoluție, deci UNRESOLVED nu are pe ce să fie pus.
* **Detecția locală.** O pereche în același lob este fizic necoliniară, deci ar putea fi o detecție corectă. Însă același test marchează și componentele unice (C-1), așa că marcajul local nu este specific. Nu se poate decide aici dacă eliminarea este corectă.
* **Ce rămâne pierdut.** Din punctele eliminate nu rămâne nicio măsurătoare locală cercetabilă în pistă. PAS 2.7 cere ca măsurătorile locale valide să rămână cercetabile; măsurătorile marcate nu sunt valide, deci cerința nu este încălcată formal.
* **Remediere:** calibrarea din **L28** (N-1, AC-42), apoi probele în **L53** (TS-04). Decizia de contract aparține utilizatorului.

#### C-6 · Prefixul cauzal: AC-17, expus la PAS 1 · 1 caz

| # | Test | Proprietatea | Oprire | Așteptat | Obținut | Explicația | Introdus | ID / lot |
|---|---|---|---|---|---|---|---|---|
| 41 | `test_stage_c_fixes.py::test_prefix_on_every_quantity` | Același trecut, alt viitor: tot ce este disponibil înainte de tăietură (0,35 s) este identic | `test_stage_c_fixes.py:125` | diferența maximă 0,0 | 0,00334 | Sonda câmp cu câmp: **singura** diferență este `phase_deviation` la 64 ms, pista 1, la `frame_time` = 0,336 s, cu `available_s` = 0,336 s. Punctul vine imediat după un gol (0,333 → 0,336 s). Deviația de fază după gol depinde de puncte viitoare, iar `available_s` nu o reflectă: exact AC-17. Golul apare din PAS 1, prin vârfuri INTERFERENCE (N-1), de aceea testul trecea la `6cdbc53` | `91e87f2` | **AC-17 (L29)**; golul: N-1, L28 |

#### C-7 · Diagnostic deschis · 4 cazuri

| # | Test | Proprietatea | Oprire | Așteptat | Obținut | Ce se știe | Introdus | Stare |
|---|---|---|---|---|---|---|---|---|
| 42 | `test_stage_c.py::test_phase_change` | Un salt de fază de π/2 este detectat în paranteza corectă, cu eroarea sub precizie plus efectul analitic al ponderii ferestrei de peste salt | `test_stage_c.py:214` | la 128: eroare < 10⁻⁹ + 0,6063 rad | 1,3469 rad | Paranteza este [0,250; 0,255] s. Punctul de după are 40,3 % din masa ferestrei peste salt, cel de dinainte 0 %. La 64 eroarea este 10⁻¹³, iar la 256 este 0,518 < 1,079. Eroarea depășește la 128 propria bornă analitică a auditului. Nu se știe dacă de vină este borna (incompletă) sau punctele alese de PAS 2, care nu mai elimină punctele de lângă salt | `038fb0b` | **Diagnostic deschis**; niciun ID nu îl descrie |
| 43 | `test_stage_c.py::test_measure_cli` | Comenzile `measure` și `measure-audit` rulează și raportul conține „trece” | `argparse.py:2673` (`SystemExit: 1`) | cod de ieșire 0 | 1 | `measure` trece. `measure-audit --case phase_change` nu trece verificarea „phase jump 128: magnitude error”: aceeași cauză ca #42 | `038fb0b` | **Diagnostic deschis** (cu #42) |
| 44 | `test_stage_c2.py::test_mixture_check_needs_every_longer_resolution` | O „pistă” de 4 ms a unui complex armonic (armonice în același lob) nu este raportată PRESENT fără verificarea tuturor rezoluțiilor lungi | `test_stage_c2.py:341` | 0,09 s, `internal`: `res4:tracks` UNMEASURABLE | PRESENT 1,0 | Acoperirea verificată la 4 ms este 0,30 la 0,09 s și 0,69 la 0,2 s, cu 0,2 s eșuând la fel. La 0,05 s acoperirea este 0 și testul trece. O pistă cu acoperire parțială este raportată PRESENT. Este compatibil cu AC-16 (confirmarea poate proveni din lipsa unei măsurători valide), dar mecanismul nu a fost urmărit | `038fb0b` | **Diagnostic deschis**; legătura probabilă cu AC-16 (L27) este neconfirmată |
| 45 | `test_stage_c.py::test_appearance_and_disappearance` | Apariția, dispariția și ordinea a trei tonuri cu porți au erori < 0,6 ms | `test_stage_c.py:160` | la 128, 700 Hz: eroarea offsetului finită, < 6·10⁻⁴ s | NaN (la fel 2900 Hz; 1500 Hz este corect) | La 8 ms vârfurile principale ale tonului de 700 Hz sunt curate în 86 % din cadre (95 % înainte). Onseturile sunt corecte. De ce offsetul devine NaN nu a fost urmărit | `91e87f2` | **Diagnostic deschis**; probabil legat de N-1, neconfirmat |

#### Bilanțul celor 45

| Grup | Cazuri | Natura | Lot |
|---|---|---|---|
| C-1 INTERFERENCE pe componente unice | 12 | Defect real de măsurare (N-1 / AC-42); #12 și auditul care se oprește (AC-39) | L28; AC-39 în L54 |
| C-2 pragul −100 dBFS înlocuit | 8 | 6 oracole vechi (TS-03, AC-38); #19 regiuni și #20 marginea benzii neatribuite | L53, L54; #19 diagnostic deschis; #20 propunere L53 |
| C-3 interfața PAS 1 | 4 | Probe vechi (TS-03) | L53 |
| C-4 contractul PAS 2 | 11 | Probe vechi (TS-03, TS-04), cu trei subpuncte deschise (#29, #32–33) | L53 |
| C-5 amestecul eliminat local | 5 | Consecință a testului local; corectitudinea depinde de calibrarea N-1 | L28, apoi L53 |
| C-6 prefix cauzal | 1 | Defect real (AC-17), expus de N-1 | L29 |
| C-7 diagnostic deschis | 4 | Cauză necunoscută | — |

* **Defecte reale de măsurare confirmate:** N-1 / AC-42 (C-1, plus contribuții în C-2, C-4, C-5, C-6) și AC-17 (C-6).
* **Puncte confirmate care nu stau pe nicio componentă** (posibile informații inventate), cu cauză deschisă:
  * #1: chirpul descendent, 211 Hz;
  * #29: la 256, 189 Hz.
* **Propunere:** urmărirea acestora, a regiunilor (#19) și a erorii de fază (#42–43) ca rezultate negative deschise; atribuirea unui lot aparține utilizatorului.
* Niciun test nu a fost modificat, marcat `skip` sau `xfail`.

### Cele 13 eșecuri D

Lista curentă (regresia L20) este identică pe codul nou și pe bază. Cele 12 de la L01 sunt aceleași, cu aceleași opriri, reconfirmate pe jurnalul curent:

* `KeyError 'isolated:res32:crank1~2:rph_s'`;
* `rho = 1`;
* lipsa `fmax*`;
* lipsa `crank1~2~4:sr`;
* `ImportError extend_chains`;
* `StopIteration`;
* `VALID` în loc de `ENERGY_DEFICIT`;
* grupurile `{}`;
* `MISSING_KEYS`;
* `rho = 1`;
* acordul 1,0 în loc de 2/3;
* `ImportError triplet_relations`.

Diagnosticul lor complet este în tabelul „Regresia D după L01”.

| # | Test | Grup de cauză | Introdus | ID / lot |
|---|---|---|---|---|
| 1 | `test_stage_d.py::test_stage_d_audit_command_passes` | Defect real C (N-1), plus auditul oprit cu excepție (N-3) | `91e87f2` | L28; N-3 în L54 |
| 3 | `test_stage_d5.py::test_indexed_events_reach_the_segment_features_with_units` | Defect real C (N-1) | `91e87f2` | L28 |
| 2, 10 | `test_stage_d3.py::test_dependent_inputs_use_the_worst_case_propagation`, `test_stage_d5.py::test_inputs_on_shared_samples_carry_their_correlation` | Probă veche: dicționar fără fereastră, ρ = 1 | `278af60` | TS-01, L53 (după L25) |
| 4, 7, 8 | `test_every_level_ordered_pair_and_every_triplet_is_generated`, `test_group_correspondence_is_validated_physically`, `test_only_valid_groups_give_group_relations` | Probă veche: contractul grupurilor (PAS 4) | `17e6b16` | L53 |
| 5, 6 | `test_chains_extend_beyond_any_rank_distance`, `test_chain_states_are_distinct_and_incomplete_chains_are_counted` | Probă veche: lanțurile din PAS 5 | `34496d6` | TS-02, L53 |
| 9 | `test_aggregated_table_is_reused_only_with_verified_provenance` | Probă veche: tabel fără `label` | `d07fc6a` | TS-01, L53 |
| 11 | `test_periodicity_state_is_compared_across_resolutions` | Probă veche, plus validarea lipsă (N-2) | `109fe1b` | L53; N-2 în L31 |
| 12 | `test_ledger_cursor_persists_and_continues_without_abandoning_families` | Importă `test_stage_d4` (`triplet_relations`) | `17e6b16` | TS-02, L53 |
| **13** | **`tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events`** | Vezi mai jos | `278af60` | Vezi mai jos |

**Al 13-lea eșec D: `tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events`.**

* **Proprietatea.** `analyze` complet pe 48 de unități sintetice, cu auditurile sintetice active implicit. Așteptat: starea `DONE`, nivelul `RECORDING_CONFOUNDED`, clasa `rank1:f`, o reducere confirmată în held-out, fazele, protocolul, registrul, fișierele raportului și modul `confirmed_speaker` → `NO_CONFIRMED_IDENTITY`.
* **Unde se oprește:** `stage_d.py:3164` (`analyze`, faza `resolution_study`) → `events.entry_window` (`events.py:1176`) → `_required_window` (`events.py:1170`): `ValueError: measurement window not recorded: the effective window is required (D9)`.
* **Așteptat / obținut.** Așteptat: analiza ajunge la `DONE`. Obținut: excepția, înaintea descompunerilor, a anulării și a profilelor.
* **Explicația.** `EventSet`-ul sintetic al testului (`tests/test_stage_d.py::_eventset`) nu înregistrează fereastra de măsurare în `stats`. Din PAS 6 (`278af60`, verificat cu `git log -S`), D9 refuză orice valoare implicită pentru fereastra efectivă, iar `coverage_by_duration` o cere. Este o probă veche față de contractul D9, aceeași familie ca TS-01 (#2, #10). Garda însăși este corectă: o fereastră presupusă ar falsifica corelațiile și predicțiile.
* **Durata.** Fazele de dinainte (auditurile sintetice `phase_sensitivity`, `perturbation_sensitivity` și studiul de rezoluție) se execută înaintea gărzii. Eșantionul de stive de la L01 le arăta în primele 6 minute. În regresia L20 testul s-a terminat, pe codul nou și pe bază, cu aceeași excepție D9 (jurnalele C/D ale L20); oprirea nu mai este o întrerupere manuală. Cronometrarea izolată (`--durations`) pe `43b33c0` și pe `e10e192` (PAS 9), terminată după acest diagnostic: 5513 s și 5501 s (circa 1 h 32 min pe ambele), aceeași oprire la garda D9; detaliile sunt în secțiunea L21 („Testul D end-to-end”).
* **ID / lot:** TS-01 / **L53** (fixture-ul testului, cu fereastra înregistrată). Nu este un defect de cod.

### Cele două erori de colectare

Numărate astăzi pe `43b33c0`, prin AST și colectare pytest:

| Modul | Funcții de test | Cazuri (cu parametri) | Eroarea de colectare | Simbolul lipsă (verificat prin import) | Introdus | ID / lot |
|---|---|---|---|---|---|---|
| `tests/test_stage_d2.py` | 22 | 22 | `ImportError: cannot import name 'extend_chains' from 'phonolab.grammar'` (linia 18) | numai `extend_chains`. Celelalte 18 nume importate la nivel de modul există | `34496d6` (PAS 5) | TS-02, **L53** |
| `tests/test_stage_d4.py` | 41 | 42 (`test_gls_slope_standard_errors_are_calibrated_on_the_real_chain`, `rate` ∈ {0, 300}) | `ImportError: cannot import name 'triplet_relations' from 'phonolab.events'` (liniile 13–14) | numai `triplet_relations` la nivel de modul. La rulare, linia 634 importă și `extend_chains` | `17e6b16` (PAS 4) | TS-02, **L53** |

* **Blocate astăzi:** 63 de funcții, adică 64 de cazuri, fără rezultat. Nu sunt numărate nici trecute, nici eșuate. În plus, testul D #12 importă `test_stage_d4` și cade din același motiv.
* **Înlocuitorii actuali ai simbolurilor lipsă** (de verificat la adaptare):
  * pentru `extend_chains`: `grammar.ChainSpace`, `grammar.chain_events`, `grammar.chain_relation`, `grammar.canonical_chain`, `grammar.lazy_families`;
  * pentru `triplet_relations`: `events.group_relations`, `events.group_series`, `events._order3` și relațiile `sr<m>`.
* **Funcțiile actuale pe care modulele le exercită și care trebuie verificate după repararea importurilor:**
  * `cancellation`: `discover`, `evaluate`, `fit_lambda`, `search`, `split_units` (wrapper de la L01);
  * `events`: `measure_events`, `segment_features`, `pair_relations`, `parse_feature`, `entry_dynamics`, `_match`, `_order3`, `COMPONENT_FIELDS`, `KAPPA_F`, `KAPPA_L`, `CF`, `CLUSTER_FIELDS`, `TRAJECTORY_FIELDS`;
  * `grammar`: `generate`, `evaluate`, `extreme_audit`, `fingerprint`, `stability`;
  * `stage_d`: `EventSet`, `analyze`, `decompose_features`, `presence_exclusivity`, `Checkpoint`, `StageDError`, `context_digest`, `eventset_digest`, `RelationLedger`, `cancellation`, `write_report`;
  * `trajectory`;
  * `phase_audit`: `phase_sensitivity`, `DIFFERENCE_PROPERTIES`, `PHASE_PROPERTIES`, `TRANSFORMS`, `recording_sensitive_properties`, `_change`, `_tolerance`;
  * `harmonics`: `harmonic_analysis`, `co_evolution`;
  * `uncertainty`: `inventory`, `status_of`, `_verdict`, `perturbation_sensitivity`;
  * `resolution_study`: `analytic_limits`, `minimum_span`, `empirical_coverage`, `coverage_by_duration`;
  * `contrasts.exclusivity`;
  * `stage_d_audit.synthetic_design`;
  * `test_stage_d._design`, `_eventset` și `test_stage_d3.synthetic_design`.
* **Funcții schimbate de loturile L de la blocare încoace,** care nu au mai fost exercitate de aceste module:
  * `events.segment_features` și relațiile de grup: L18 (`Lb`), L19, L20 (`interval_energy`, `_long_window_prediction`);
  * `stage_d.analyze` și checkpointurile: L01–L07, L12, L15, L16;
  * `uncertainty._verdict`: va fi schimbată de L21 (AC-34). `test_stage_d4.py::test_verdict_of_a_predicted_standard_error` fixează semantica ei: `_verdict(12, 0, 0) == "CONSISTENT"` și `_verdict(12, 0.1, 0) == "UNDERESTIMATED"`. L21 trebuie să o păstreze.

### Starea

* Diagnosticul acoperă toate cele 45 de eșecuri C, cele 13 eșecuri D și cele 2 erori de colectare.
* **Diagnostic deschis:**
  * C: #19 (regiunile), #42–43 (saltul de fază), #44 (verificarea amestecului), #45 (offseturile);
  * subpunctele: punctele confirmate false de la #1 și #29, cele 11 puncte nemarcate de la #33.
* **Aprobarea etapelor C și D rămâne în așteptare.** Niciun test nu a fost modificat, marcat `skip` sau `xfail`, și nicio toleranță nu a fost schimbată.

## Constatări suplimentare urmărite (N-1…N-6, în afara celor 156)

Urmărirea a fost aprobată de utilizator pe 2026-12-09: N-1 în L28, N-2 în L31, N-3 în L54. N-4 a apărut în L02 și a fost remediată acolo, pentru că bloca direct controlul pozitiv DSR-33. N-5 a fost înregistrată pe 2026-12-10, la cererea utilizatorului (clarificarea L08), ca problemă deschisă cu un caz de regresie; lotul ei nu era stabilit. Pe 2026-12-11 utilizatorul a autorizat lotul separat L08b, înaintea L10 și în afara celor 56; N-5 a fost remediată acolo (`678a367`). N-6 a fost consemnată pe 2026-12-12, în L23, ca rezultat negativ. La autorizarea L24, utilizatorul a decis să o păstreze ca identificator suplimentar permanent, cu starea DESCHIS. Lotul propus (L25b, separat) așteaptă decizia utilizatorului.

* Niciuna nu primește ID canonic. **Bilanțul auditului rămâne 156** (secțiunea „Verificarea registrului”), iar tabelul celor 156 nu le conține.
* Progresul lor se raportează numai aici, fiecare cu criteriul lui de acceptare. O constatare N-x trece la ÎNCHISĂ după aceeași regulă ca un ID: implementare verificată static și test trecut. Experimentul, dacă este necesar, rămâne marcat separat.
* Ordinea loturilor nu se schimbă: o constatare N-x se tratează odată cu lotul gazdă, după dependențele acestuia.

| N | Etapa | Sev. (estimată) | Defect | Lot gazdă | Introdus la | Constatare | Implementare | Test | Experiment / HW |
|---|---|---|---|---|---|---|---|---|---|
| N-1 | C | HIGH | O singură componentă modulată în frecvență este declarată INTERFERENCE (`noncollinear`) la SNR mare | L28 (cu AC-41, AC-42) | `91e87f2` (PAS 1) | CONFIRMATĂ (rulare sintetică; comportament reprodus) | NEÎNCEPUTĂ | NEAUTORIZAT. Oracolele existente #1 și #3 eșuează (rezultat negativ consemnat) | EV-01 (calibrarea alarmelor INTERFERENCE) |
| N-2 | D | MEDIUM | `harmonics.periodicity_coevolution` acceptă stări din afara mulțimii definite și dă un acord fals | L31 (cu DSR-24, ST-10) | `109fe1b` (PAS 7) | CONFIRMATĂ (cod și rulare: #11) | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| N-3 | D | LOW | `stage_d_audit.d2_checks` se oprește cu `KeyError` la o caracteristică nemăsurată, iar verificările rămase nu mai sunt raportate | L54 (cu AC-38, AC-39, ST-13) | `b9d4f36` (accesul direct, prezent și la `6cdbc53`); devine vizibil la `91e87f2`, prin N-1 | CONFIRMATĂ (rulare: #1) | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| N-4 | D | HIGH (oprea orice colectare D nevidă) | `stage_d.collect_events` cădea cu `TypeError` la orice colectare nevidă: `stats` era un `Counter`, iar `Counter.update` *adună* valorile (dicționare, liste) la cheile existente | L02 (găsită și remediată acolo) | `d07fc6a` (PAS 8); absentă la `6cdbc53` | CONFIRMATĂ (rulare: `TypeError: unsupported operand type(s) for +: 'dict' and 'int'`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`3070d47`, `stage_d.py:452`) | TRECUT (L02: controlul pozitiv TRAIN) | NU NECESITĂ |
| N-5 | B | HIGH (estimată: verdict de dependență fără dovadă) | Un candidat de suprapunere acustică aproximativ și neconfirmat decide singur NOT_INDEPENDENT la utilizarea anterioară; în corpus, aceleași candidaturi sunt scrise ca „același conținut audio” | L08b (separat, înaintea L10) | `9319552` (L08) | CONFIRMATĂ (rulare: 200 de voci sintetice fără conținut comun → 663 de perechi și NOT_INDEPENDENT cu `pcm` INDEPENDENT; cazul minim INDEPENDENT pe `b1e0e35`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`678a367`) | TRECUT: cazul minim fără xfail, cu aceleași aserțiuni; controlul PCM; 10 teste L08b (cele patru situații și ST-26), pe 3.13 și 3.10.20 | NU NECESITĂ |
| N-6 | D | HIGH (estimată: valoare exportată fără SE care să o acopere între realizații) | Rezumatul unei traiectorii (`trajectory.most_informative`, apelată de `_segment_summary`) nu desemnează același interval fizic între realizații: alegerea segmentului alternează între segmente aproape echivalente, iar numărul de segmente (`measurable_segments`) se poate schimba, astfel că `seg<k>` desemnează intervale diferite. SE-ul raportat, condiționat de alegere, nu conține variabilitatea ei până la relațiile consumatoare | niciun lot din plan; **propus L25b** (separat, după L25, înaintea L26), neaprobat | regula dinainte de L23; vizibilă la `91d42c7` (L23) | CONFIRMATĂ (rulare pe `8e2951b`, `7ad5ea8`, `386b1af`: D4 18 → 92 de caracteristici și 0 → 15 relații; cauza demonstrată pentru toate cele 74 + 15 cazuri noi, prin selecția segmentului (68 de rezumate, 15 relații) și prin numărul de segmente (6 indexate + 2 rezumate); cele 18 vechi nu țin de N-6) | NEÎNCEPUTĂ | NEAUTORIZAT; două probe de închidere definite (segment stabil / alegere alternantă) | EV-03 (separat) |

### N-1 · etapa C · INTERFERENCE pe o singură componentă cu FM · lot gazdă L28

**Comportamentul reprodus experimental.** Toate rulările sunt sintetice și deterministe (scripturi temporare, necomise; `analyze(...).resolutions[0].peaks()`), pe codul curent și pe `6cdbc53` cu `PYTHONPATH=.`:

* Un singur ton de 800 Hz, fereastra 16 ms, modulat sinusoidal la 5 Hz. Rata vârfurilor marcate INTERFERENCE crește cu adâncimea modulației:

  | Adâncimea FM | Zgomot 1e-4 | Zgomot 1e-3 | Zgomot 1e-2 |
  |---|---|---|---|
  | 0 Hz | 0,040 | — | 0,030–0,032 |
  | 6 Hz | 0,536 | — | 0,030–0,032 |
  | 20 Hz | 0,903 | — | 0,030–0,032 |
  | 60 Hz | 0,955 | 0,421 | 0,032 |

  Celulele „—” nu au fost măsurate. Rata scade când zgomotul crește, adică testul devine mai „sigur” de interferență exact când semnalul este mai curat.
* Tonul de 800 Hz cu vibrato ±60 Hz la 5 Hz (testul #3): acum 95,8 % din vârfuri sunt marcate și componenta are 4 puncte curate. La `6cdbc53`: 5,7 % marcate și 384 de puncte curate.
* Perechea armonică 180 Hz + 360 Hz cu vibrato ±3 % la 4 Hz, fereastra 32 ms (testul #1): la 180 Hz, 311 din 368 de vârfuri sunt `interference` cu cauza `noncollinear`, iar 0 sunt curate. Rămân două fragmente de 360 Hz (3 și 6 puncte curate). La `6cdbc53`: componentele de 182,2 Hz și 364,5 Hz, cu câte 318 puncte.
* Bisectarea arată că efectul apare la `91e87f2` (PAS 1), odată cu testul de coliniaritate.
* Consecință observată: componenta dispare sau se fragmentează, deci evenimentele de formă (`fmax*`) și faza relativă (`rph`) nu se mai emit.

**Ipoteza privind cauza matematică (nedemonstrată; se verifică în L28).**

* Testul χ² de coliniaritate din `measurement.py:903–972` (`_interference_d2`) compară punctele reasignate ale celor 3 binuri centrale cu o dreaptă (modelul unui chirp liniar).
* Varianța folosită (`measurement.py:963–964`) conține numai varianța zgomotului și termenul de scurgere eps²/energie.
* Pentru o frecvență instantanee curbată, abaterea punctelor de la dreaptă are o parte deterministă, de ordinul ½·c·(T/2)², unde c este a doua derivată a frecvenței instantanee. Exemplu: 60 Hz adâncime la 5 Hz, fereastra 16 ms: c ≈ 60·(2π·5)² ≈ 5,9·10⁴ Hz/s², deci ½·c·(0,008 s)² ≈ 1,9 Hz.
* Această abatere de model nu este în varianță. La zgomot mic, varianța scade, iar abaterea deterministă rămâne, deci statistica crește fără limită și testul „demonstrează” necoliniaritatea. Rata observată crește cu adâncimea și scade cu zgomotul, ceea ce este compatibil cu ipoteza.
* Rezultatul este apoi etichetat cauză fizică (`CAUSE_NONCOLLINEAR` ∈ `PHYSICAL_CAUSES`), deși poate fi o limită a modelului estimatorului.
* Ce rămâne de demonstrat: că eroarea de model explică cantitativ ratele de mai sus (de exemplu, statistica prezisă din c și T față de cea măsurată) și că nu există altă contribuție, cum ar fi corelația punctelor celor 3 binuri.

**Criteriul de acceptare N-1.**

* Un ton sintetic cu FM cunoscută (adâncime 0–60 Hz, ritm 4–6 Hz; ferestrele 16 și 32 ms) rămâne **o singură componentă**, cu fracția de puncte curate comparabilă cu cea de la `6cdbc53`, la **orice SNR** din seria de mai sus. Rata INTERFERENCE nu crește când zgomotul scade.
* Controlul negativ rămâne: două componente simultane apropiate dau INTERFERENCE la rata nominală (EV-01 rămâne deschis pentru calibrare).
* Testele #1 și #3 trec **fără nicio schimbare a semnalului, ferestrei sau oracolului** (faza relativă egală cu ψ în 0,02 rad la toate cele 3 deplasări; `fmax2_t` prezent, în s).
* Abaterea de model este fie inclusă explicit în varianță (din curbura estimată, cu incertitudinea ei), fie raportată ca limită a estimatorului, nu drept cauză fizică. Nu se acceptă un prag mutat sau un epsilon arbitrar.

* **Testele C legate de N-1** (diagnosticul din 2026-12-12, grupul C-1): `test_linear_chirps`, `test_nonlinear_trajectories`, `test_amplitude_functions`, `test_harmonic_complex`, cele 5 cazuri modulate ale `test_single_component_is_never_a_mixture`, tonul de 1000,3 Hz la 16 ms din `test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution`, `test_gradients_and_displacement_follow_a_chirp` și `test_numeric_audit_of_every_descriptor_family_passes`. Contribuții parțiale: #17, #18, #30, grupul C-5 și golul de la C-6. Sondele arată și partea staționară: un ton de 1000,3 Hz fără zgomot este marcat în 41,3 % din cadre (AC-42).

**Progres:** constatare confirmată prin rulare; implementare neîncepută; L28 neautorizat.

### N-2 · etapa D · stări de periodicitate invalide · lot gazdă L31

* **Constatare:** `harmonics.periodicity_coevolution` (`harmonics.py:947–981`) primește booleeni în loc de `"HARMONIC"` / … / `"UNKNOWN"`. `True == "HARMONIC"` este fals, deci toate părțile par nearmonice și acordul iese 1,0 în loc de 2/3 (testul #11). Funcția acceptă tacit tipul greșit.
* **Criteriul de acceptare N-2.**
  * O stare din afara mulțimii definite (booleeni, șiruri necunoscute, `None` fără sens declarat) este **refuzată** cu o eroare explicită, fără rezultat parțial.
  * Cu stări valide, `compared_parts == 3`, `agreement == 2/3` și ponderea „armonic numai la o rezoluție” = 1/3, exact (`< 1e-12`).
  * Testul #11 se adaptează numai în probă (stări valide), conform criteriilor de mai sus, iar cazul negativ se adaugă.
* **Progres:** constatare confirmată; implementare neîncepută; L31 neautorizat.

### N-3 · etapa D · auditul D oprit de o caracteristică lipsă · lot gazdă L54

* **Constatare:** `stage_d_audit.d2_checks` citește `features[...]` direct (`stage_d_audit.py:284`). O caracteristică nemăsurată oprește tot auditul cu `KeyError`. Nu face ca un audit fals să treacă (comanda iese cu eroare), dar ascunde rezultatul celorlalte verificări.
* **Criteriul de acceptare N-3.**
  * O caracteristică absentă face verificarea respectivă **eșuată sau UNMEASURABLE**, cu numele caracteristicii, fără excepție.
  * Celelalte verificări sunt evaluate și raportate.
  * Comanda `stage-d-audit` iese cu cod nenul cât timp o verificare este eșuată sau nemăsurabilă. O verificare nemăsurabilă nu se numără niciodată ca trecută.
* **Progres:** constatare confirmată; implementare neîncepută; L54 neautorizat.

### N-4 · etapa D · `collect_events` cădea la orice colectare nevidă · remediată în L02

* **Constatare:** după colectare, `stats` (un `Counter`) primea prin `stats.update({...})` proveniența (dicționare, liste). `Counter.update` adună la cheile existente, deci orice colectare nevidă se termina cu `TypeError`. Introdus la `d07fc6a` (PAS 8); la `6cdbc53` nu exista. Nu este în audit.
* **De ce a fost remediată în L02:** criteriul DSR-33 cere ca o sursă numai TRAIN să fie colectată normal. Fără remediere, acest control pozitiv nu putea fi evaluat.
* **Remedierea:** `stats = dict(stats)` înaintea adăugării provenienței (`stage_d.py:452`). Contoarele rămân aceleași valori; numai tipul devine `dict`.
* **Criteriul de acceptare N-4:** o colectare TRAIN nevidă se termină, iar `stats["dataset_digest"]` este egal cu `dataset_identity(...)["digest"]` pe același corpus.
* **Progres:** ÎNCHISĂ. Testul `test_train_only_source_is_collected_and_a_test_only_source_is_never_opened` trece pe 3.13 și pe 3.10 real; înainte de remediere cădea cu `TypeError`.

### N-5 · etapa B · un candidat acustic neconfirmat decide singur NOT_INDEPENDENT · ÎNCHISĂ în L08b

Constatarea a fost găsită la clarificarea L08, cerută de utilizator înaintea L09 (secțiunea „L08 · clarificare după închidere”). Dovezile complete sunt acolo.

* **Defectul.**
  * La verificarea utilizării anterioare, `_previous_use` (`dataset_audit.py:589`) dă nivelului `content` starea NOT_INDEPENDENT pentru orice regiune aproximativă găsită (BER ≤ 0,2 pe ferestre de 0,08 s). `_level` (linia 442) nu deosebește dovada de candidat. Starea totală devine NOT_INDEPENDENT dacă un singur nivel este NOT_INDEPENDENT (liniile 630, 633).
  * În auditul unui singur corpus, aceleași regiuni sunt numărate în `content_overlaps_across_splits` și scrise în `.md` drept „Același conținut audio în partiții diferite”, deși nu au stare.
  * Pe 200 de voci sintetice fără conținut comun, codul de după L08 dă 663 de perechi în corpus și NOT_INDEPENDENT la utilizarea anterioară, cu `pcm` INDEPENDENT. Codul dinainte de L08 (`b1e0e35`) dădea INDEPENDENT pe cazul minim.
* **Cazul de regresie:** `tests/test_probleme_deschise.py`.
  * `test_unconfirmed_acoustic_candidate_does_not_decide_not_independent`, marcat `xfail(strict=True)`: o voce TEST și o voce anterioară, fără niciun eșantion comun. Cere: `pcm` INDEPENDENT; candidatul păstrat în `content.examples`, cu poziții; `content` diferit de NOT_INDEPENDENT; starea totală diferită de NOT_INDEPENDENT. Pe codul actual eșuează exact pe a treia aserțiune (verificat cu `--runxfail`). Când comportamentul se schimbă, testul devine XPASS, deci eroare, iar registrul trebuie actualizat odată cu remedierea.
  * `test_exact_pcm_copy_is_its_own_evidence`, control: copia PCM exactă dă `pcm` NOT_INDEPENDENT și total NOT_INDEPENDENT. Trece și trebuie să treacă și după remediere.
* **Criteriul de acceptare.**
  * Trei stări distincte, separate în JSON, în `.md` și în CLI: **copia PCM exactă** (dovadă), **candidatul de suprapunere acustică** (ipoteză, cu poziții și BER, de confirmat) și **căutarea incompletă** (neverificat).
  * Un candidat neconfirmat nu produce singur NOT_INDEPENDENT și nu este etichetat „același conținut”.
  * O confirmare a candidatului trebuie definită și justificată separat; **pragurile actuale nu se ajustează după rezultatul testului de stres**.
  * Copia PCM exactă rămâne NOT_INDEPENDENT. Limita constatată la control (copia exactă a unui conținut staționar dă `content` UNVERIFIED) rămâne consemnată.
* **Stare:** ÎNCHISĂ în L08b (`678a367`): implementată, verificată static, iar cazul minim trece fără marcajul xfail, cu aceleași aserțiuni. Verdictul vechi și cel nou, la nivel de pereche, metodă și corpus, sunt în „Loturi încheiate / L08b”. Nu există încă un criteriu de confirmare acustică: un candidat rămâne UNVERIFIED. Nu redeschide ST-06, ST-17 sau ST-26.

### N-6 · etapa D · rezumatul unei traiectorii nu desemnează același interval fizic între realizații · DESCHIS · lot propus: L25b (separat)

Constatarea a apărut în L23, la urmărirea singurei linii `E` schimbate în copia temporară a lui `test_stage_d4.py` (secțiunea „L23”, regresia). **Decizia utilizatorului (2026-12-12, la autorizarea L24):** N-6 rămâne identificator suplimentar **permanent**, cu starea **DESCHIS**. Nu primește ID canonic, iar bilanțul rămâne 156. Autorizarea L24 acoperă documentarea și planificarea N-6, nu remedierea.

* **Funcțiile care aleg segmentul** (liniile de la `386b1af`):
  * `trajectory.most_informative` (`trajectory.py:966–973`): maximul lui (`n_eff`, `points`) printre segmentele măsurate;
  * apelată de `trajectory._segment_summary` (`:1103`, `:1111` și `:1153`), care scrie rezumatul;
  * segmentele vin din `trajectory.measurable_segments` (`:922`), unde se decide și **numărul de segmente** (împărțirea traiectoriei după gradul polinomului, AC-25 / AC-26). Segmentele indexate sunt scrise de `indexed_segment_features` (`:976`).
* **Proprietățile afectate.**
  * Rezumatele unei componente: `{q}s`, `{q}c`, `{q}3`, cu `_t`, `_se`, `_ub`, `stab`.
  * Rezumatele perechilor și grupurilor: `df_s`, `lr_s`, `lr_c`, `sr<m>_s`, `sr<m>_c`.
  * Segmentele indexate `{q}seg<k>_*`, `sr<m>_seg<k>_*`, când numărul de segmente se schimbă între realizații.
* **Relațiile afectate:** familiile gramaticii „relation:frequency slope” și „relation:frequency curvature” (`fs<r>/f<r>`, `fc<r>/f<r>` și diferențele lor între ranguri), construite din rezumatele de mai sus.
* **Cazul sintetic de referință** (`uncertainty.perturbation_sensitivity`: vibrato și ton staționar, 16 și 32 ms, 10 realizații, SNR 30 dB, sămânța 1; verdictul existent χ²(9) la α = 0,001, deci UNDERESTIMATED pentru SD / SE > 1,76; neschimbat):
  * **rezultatele D4 înainte și după L23:** caracteristici subestimate **18 → 92** (din 4589 → 4741), relații **0 → 15** (din 324), pe `8e2951b` și pe `91d42c7` / `7ad5ea8`;
  * **selecția 6 / 4:** la `crank1` (res32, vibrato), `fs` ia segmentul 1 în 6 realizații (−36…−50 Hz/s, `fs_t` 0,064 s) și segmentul 2 în 4 (+69…+75 Hz/s, `fs_t` 0,199 s); cele două segmente au aceeași durată (0,133 s), iar SD / SE = 3,04.

#### Cauza, verificată caz cu caz (L24, pe datele rulării pe `7ad5ea8`)

Analiza are trei pași: (1) din rândurile fiecărei realizații, se identifică segmentul indexat egal exact cu rezumatul; (2) se recalculează dispersia **condiționată** de segmentul ales, respectiv de numărul de segmente; (3) se compară cu SE-ul raportat. Comparația cu `8e2951b` delimitează cazurile apărute după L23.

* **Cele 18 subestimări vechi** (ratele inflexiunilor `*_inf1_rate`, `alt<r>_lf`, `alt<r>_dL` între rezoluții) sunt prezente identic înainte și după L23. **Nu sunt explicate de N-6** și nici de altă constatare: cauza lor rămâne de explicat.
* **Cele 89 de cazuri noi** (74 de caracteristici și 15 relații) au toate verdictul OVERESTIMATED (80) sau CONSISTENT (9) pe `8e2951b`. Toate sunt pe vibrato, la res32.
* **Mecanismul 1 · alegerea segmentului rezumatului — demonstrat pentru 68 de rezumate.**
  * În toate cele 68, rezumatul este egal exact cu un segment indexat, iar segmentul ales alternează între 1 și 2 între realizații.
  * Condiționată de segmentul ales, dispersia scade sub SE pentru 66 dintre ele (SD / SE condiționat 0,03…0,39, față de 2,37…10,11 necondiționat).
  * Celelalte 2 (`crank1~2~5:sr1_s`, `sr1_c`) rămân la 1,56 și 3,32 condiționat numai de alegere. Ele sunt explicate de mecanismul 2.
* **Mecanismul 2 · numărul de segmente alternează, deci `seg1` desemnează intervale diferite — demonstrat pentru 6 caracteristici indexate și pentru cele 2 rezumate de mai sus.**
  * La rapoartele de grup `crank1~2~5:sr1`, `crank2~3~5:sr1` și `crank1~2~3~5:sr2`, numărul de segmente este 1 în unele realizații și 2 în altele (4, 2 și 1 realizații din 10 cu două segmente). Pe `8e2951b` era 1 în toate.
  * Cu un segment, `seg1` acoperă 0–0,267 s; cu două, 0–0,13 s. De exemplu, `sr1_seg1_d2` are media −5,56 cu un segment și +18,7 cu două.
  * Condiționat de numărul de segmente, SD / SE scade la 0,00…0,24 pentru `seg1_d2` / `seg1_dur`.
  * Pentru cele 2 rezumate, condiționarea pe (număr de segmente, segment ales) dă 0,21 și 0,16.
* **Relațiile — demonstrat pentru toate cele 15.**
  * Fiecare are cel puțin o intrare-rezumat care alternează (mecanismul 1). Valoarea recalculată din intrările fiecărei realizații reproduce exact SD-ul raportat.
  * Condiționată de segmentele alese de intrările ei, dispersia scade la SD / SE 0,05…0,28 (necondiționat 2,59…6,29).
  * Rapoartele `fs<r>/f<r>` și diferențele lor moștenesc deci alternanța intrării. Propagarea SE nu are cum să o conțină, pentru că SE-ul fiecărei intrări este condiționat de segmentul ales.
* **Ce rămâne de explicat.**
  * **(a) De ce alegerea alternează.** Faptul alternării este demonstrat pe valori; cauza ei este doar dedusă. Segmentele au aceeași durată (0,133 s), iar `n_eff` nu este exportat, așa că diferența de `n_eff` dintre segmente nu a fost măsurată pe realizații.
  * **(b) De ce numărul de segmente al rapoartelor de grup se schimbă** de la 1 la 2 între realizații după L23. Decizia de împărțire (gradul ales de `measurable_segments` / `_polynomial_degree`) nu a fost urmărită pe realizații. Nu este stabilit dacă împărțirea este o decizie la limita testului sau un efect al zgomotului asupra raportului de grup.
  * **(c) Cele 18 subestimări vechi**, de mai sus.
  * **(d) Calibrarea.** Pragul χ²(9) cu 10 realizații are propria putere. Un caz CONSISTENT nu este o dovadă de acoperire (EV-03, mai jos).
* **Codul L24 nu schimbă numărătoarea.** Aceeași rulare pe `386b1af` dă rezultatul de la „Loturi încheiate / L24”, iar comparația este acolo.

#### Lotul gazdă: niciunul din plan; propunere de remediere separată

* **Verificarea planului.** S-au citit criteriile loturilor rămase L25–L56 (planul, rândurile din registru și intrările din AUDIT_COMPLET.md și AUDIT_REMEDIERI.md):
  * selecția sau identitatea segmentului unei traiectorii nu apare în criteriul niciunui lot rămas. Loturile care au atins `_segment_summary` și segmentele indexate sunt încheiate: L22 (AC-27, momentul exportat) și L23 (AC-25, AC-26, AC-32);
  * propagarea incertitudinii apare în L25 (3.6, AUDIT_REMEDIERI.md: „Derivați limitele din separările locale ale frecvențelor, ținând seama de tipul mărimii. Folosiți corelația calculată pentru zgomot alb numai în limitele acelui model. Includeți incertitudinea frecvenței și dependențele în reziduul de fază”). Criteriul privește covarianța măsurătorilor și a intrărilor dependente (AC-28, AC-31, DSR-18), nu alegerea intervalului pe care îl desemnează o valoare;
  * L32 (INT-02: SE a unei mediane între unități), L33 (DSR-19), L34 (DSR-08: definiția relației) și L35 (DSR-13, ST-03: consolidarea a două proprietăți după valoare, suport, SE și proveniență; identitatea atribuită unor proprietăți distincte în `contrasts.paths`) acoperă fiecare cel mult unul dintre aspecte și la alt nivel. ST-03 privește căile contrastelor D, nu intervalul unei caracteristici.
  * **Concluzie:** niciun lot nu acoperă ambele aspecte (selecția segmentului și propagarea incertitudinii până la relațiile consumatoare).
* **Propunere: remediere separată L25b**, în afara celor 56 (ca L08b), **imediat după L25 și înaintea L26**.
  * **Dependențe:**
    * L22 și L23 (încheiate): ancora exportată și împărțirea în segmente;
    * **L25:** AC-28 (covarianța perechilor din separările locale, deci SE-urile `df_s`, `lr_s`, `lr_c`) și DSR-18 (corelația intrărilor în propagarea relațiilor). Proba de închidere compară dispersia cu SE-ul raportat până la relații; dacă L25 ar veni după, SE-urile acelor caracteristici și relații s-ar schimba, iar proba ar trebui refăcută.
  * **Trebuie să preceadă §4 (L31–L35):** acolo se fixează o singură stare per rând și proprietate (DSR-24), definiția relației în reevaluare (DSR-08) și consolidarea proprietăților (DSR-13, ST-03). Toate presupun că un nume desemnează aceeași mărime fizică în fiecare rând.
  * L26–L30 (fază, corespondențe, streaming) nu depind de N-6 și nici N-6 de ele.
  * Propunerea așteaptă decizia utilizatorului. Planul celor 56 de loturi nu este modificat.
* **N-6 nu blochează L24.**
  * AC-29 folosește derivatele membrilor pe bucăți comune (`group_relations`, `derivatives`), nu rezumatele.
  * AC-30 privește autocorelația seriilor folosite pentru co-modulație și fază, iar AC-11 unitățile.
  * ST-11 privește tabelul subintervalelor armonice.
  * Niciuna dintre aceste căi nu citește `most_informative`, `_segment_summary` sau numărul de segmente. Prin urmare, implementarea L24 nu a fost extinsă.

#### Probele pentru închiderea viitoare

Ambele probe sunt sintetice, cu semințe fixate înainte de rulare. Ele folosesc verdictul existent din `perturbation_sensitivity` (χ²(R − 1), α = 0,001), fără ajustare după rezultat. Fiecare are un control negativ: pe codul de la `386b1af`, proba 2 trebuie să eșueze cu aceleași nume ca mai sus.

* **Proba 1 · segment reprezentativ stabil.**
  * **Stimulul:** o componentă cu două segmente de informație clar diferită, de exemplu o rampă liniară de frecvență pe 0,20 s urmată de o rampă de semn opus pe 0,06 s (același SNR, aceleași rezoluții, R ≥ 10 realizații). Alegerea trebuie să fie aceeași în toate realizațiile.
  * **Mărimea fizică:** rezumatul `fs` este panta frecvenței pe intervalul segmentului lung, adică derivata întâi a traiectoriei la ancora exportată `fs_t` a acelui interval, în Hz/s.
  * **Verificări:**
    * `fs_t` și durata segmentului sunt identice (la un hop) în toate realizațiile;
    * SD-ul lui `fs` între realizații este descris de SE-ul raportat (verdict CONSISTENT, nu UNDERESTIMATED);
    * același lucru pentru relațiile consumatoare `fs<r>/f<r>` și diferențele lor, cu SE-ul propagat de gramatică;
    * valoarea medie este egală cu panta analitică a rampei în limita SE.
  * Proba este și un control pozitiv: remedierea nu trebuie să schimbe rezumatul când alegerea este stabilă.
* **Proba 2 · alegere care alternează.**
  * **Stimulul:** cazul D4 de mai sus (vibrato, res32, 10 realizații, sămânța 1; selecția 6 / 4 la `crank1`, numărul de segmente 1 / 2 la `sr1` al grupului `crank1~2~5`), plus un stimul construit direct, cu două segmente de aceeași durată și pante opuse.
  * **Mărimea fizică trebuie definită explicit de remediere**, într-una dintre două forme:
    * (i) rezumatul desemnează un interval ales după o regulă independentă de zgomot. De exemplu, toate segmentele cu un rezumat comun pe intervalul lor reunit, sau un rezumat care nu este o pantă locală, ci o mărime a întregii traiectorii cu SE propriu. În acest caz SD / SE trebuie să fie consistent între realizații;
    * (ii) rezumatul declară ambiguitatea: fără valoare unică, cu motivul, iar segmentele indexate rămân singura sursă. Atunci rezumatul nu ajunge ca intrare în relații.
  * O regulă care alege în continuare un singur segment după zgomot nu închide N-6, oricare ar fi SE-ul raportat.
  * **Verificări:**
    * pentru fiecare dintre cele 74 de caracteristici și 15 relații de mai sus, verdictul nu mai este UNDERESTIMATED din cauza alegerii sau, la forma (ii), valoarea nu mai este exportată ca număr;
    * segmentele indexate desemnează același interval când numărul de segmente se schimbă. Altfel, schimbarea numărului de segmente trebuie declarată, iar valorile `seg<k>` cu intervale diferite nu se compară sub același nume (mecanismul 2);
    * incertitudinea raportată a relațiilor consumatoare descrie variația mărimii definite, verificată pe aceleași realizații;
    * cele 18 subestimări vechi se raportează separat și nu se socotesc la N-6.
* **Fără relaxare.** Pragul, numărul de realizații și semințele nu se aleg după rezultat. Segmentele indexate și valorile lor rămân neschimbate (informația spectrală nu se pierde), iar nicio alegere argmax nu rămâne obligatorie pentru valoarea exportată.

#### Separat: calibrarea EV-03 și limita rămasă la AC-32

* **EV-03 (calibrarea acoperirii).**
  * Verdictul `perturbation_sensitivity` este un test χ² cu 10 realizații: decide subestimarea grosieră, nu calibrează acoperirea SE-urilor GLS.
  * Închiderea N-6 nu înlocuiește EV-03 (AUDIT_COMPLET.md: acoperirea GLS și a bootstrap-ului pe unități, cu design, mască și dependențe controlate, raportată cu incertitudinea simulării).
  * Calibrarea testului Hausman (rata 8,7 % la df = 8, L23) aparține tot EV-03.
* **AC-32 (limita rămasă).**
  * `stab` și `_ub` ale rezumatului aparțin segmentului ales. Când alegerea alternează, alternează și ele: la `crank1`, `fs_ub` = 108,3 Hz/s cu segmentul 2 și 76,6 Hz/s cu segmentul 1.
  * Limitele per segment (`seg<k>_ub`, L23) nu sunt afectate.
  * Legarea stării `stab` de o toleranță fizică cerută rămâne la consumator (L23, „Limite rămase”). Niciun consumator D nu o cere încă. N-6 nu închide și nu redeschide această limită.

* **Stare:** **DESCHIS** (identificator suplimentar permanent). Constatare CONFIRMATĂ, cu cauza demonstrată pentru 74 de caracteristici și 15 relații. Implementare NEÎNCEPUTĂ. Lot propus: L25b, neaprobat. NEAUTORIZAT.

## Legendă și reguli

* **Constatare:**
  * DE VERIFICAT: se reverifică în cod la începutul lotului;
  * CONFIRMATĂ: reverificată static în codul curent;
  * INFIRMATĂ: nu mai apare în cod; se notează dovada.
* **Implementare:** NEÎNCEPUTĂ → ÎN LUCRU → IMPLEMENTATĂ (commit) → VERIFICATĂ STATIC (py_compile, pyflakes, import, grep, AST).
* **Test PAS 10:** NEAUTORIZAT → AUTORIZAT → TRECUT sau EȘUAT (cu ieșirea). Scenariile și oracolul sunt rândul cu același ID din AUDIT_TESTE_PAS_10.md.
* **Experiment sau hardware:**
  * NU NECESITĂ: un stimul sintetic determinist este suficient;
  * EV-0n: rămâne deschis după test, conform AUDIT_COMPLET.md § EXPERIMENTAL_VALIDATION_REQUIRED. Asocierea de mai jos este o propunere care se confirmă la lot.
* Un ID trece la **ÎNCHIS** numai cu implementarea verificată static și testul trecut, iar experimentul, dacă este necesar, rămâne marcat separat. Nicio cerință nu devine INTEGRALĂ fără test, iar etapele C și D rămân neaprobate până la decizia utilizatorului.
* Legătura cerută pentru fiecare ID: **ID → lot → modificare (fișier:funcție, commit) → cerință → rezultatul verificării.** Coloanele de mai jos se completează pe măsură ce loturile avansează.

## Planul loturilor

Ordinea respectă dependențele din AUDIT_REMEDIERI.md. Dependențele între secțiuni sunt cele scrise acolo: §2 depinde de §1, §3 de §2, §4 de §3, §5 de §4 și §1, §6 de §2–§5, §7 de §1, §2 și §5, iar §8 se specifică în paralel și se interpretează după contracte. L01 este scos înaintea lui 1.1 și 1.2 (motivul este la „Lotul curent”).

| Lot | AUDIT_REMEDIERI | ID-uri | Depinde de | Tema | Stare |
|---|---|---|---|---|---|
| L01 | 1.3 | DSR-23 | — | Componente conexe de identitate fizică înaintea splitului intern discovery / held-out | ÎNCHIS (`6dba05e`) |
| L02 | 1.1 | INT-05, DSR-33 | — | SHA-256 incremental compatibil Python 3.10; partiția verificată înaintea citirii PCM (CLI și API). În afara celor 156: N-4, găsită și remediată aici | ÎNCHIS (`3070d47`) |
| L03 | 1.2 | DSR-29, AR-09 | — | Unicitatea identității observației la ingestie și îmbinare; comparator de tabele cu cheie injectivă | ÎNCHIS (`d232e0b`, `b38bfa6`) |
| L04 | 1.2 | DSR-26 | L03 | Populația exclusă la aliniere păstrată, cu motiv și numitori, inclusiv în digestul datasetului | ÎNCHIS (`bce33a2`) |
| L05 | 1.3 | DSR-32 | L01 | Disjuncția identităților verificată la orice API care primește discovery și held-out | ÎNCHIS (`807df64`) |
| L06 | 1.3 | ST-20 | — | Valori canonice și reguli de conflict TXT/CSV în raportul de vorbitori | ÎNCHIS (`6741983`) |
| L07 | 1.4 | ST-16, DSR-30 | L06 | Identitatea vorbitorilor: client pe rând, aliasuri univoce, stare ambiguă explicită | ÎNCHIS (`ef7a039`) |
| L08 | 1.5 | ST-06, ST-17, ST-26 | — | Verificarea suprapunerii: sume prefixate, corpusuri nevide, suprapuneri locale, limita detecției | ÎNCHIS (`9319552`, `ce894f2`) |
| L08b | 1.5 | N-5 (în afara celor 156; nu intră în cele 56) | L08 | Concluzia trasă dintr-o potrivire: copia PCM exactă (dovadă) separată de candidatul acustic neconfirmat, în corpus și la utilizarea anterioară | ÎNCHIS (`678a367`) |
| L09 | 1.6 | ST-18, ST-24 | — | Importul negativelor: nume injective, manifest verificat, publicare atomică; licența exactă | ÎNCHIS (`6ec8858`) |
| L10 | 1.6 | ST-19, ST-22 | — | Metadate: rata fiecărei surse, ambiguitatea unității, delimitatori TextGrid | ÎNCHIS (`f0c0a86`) |
| L11 | 1.7 | EN-05, INT-03 | — | Seturi sintetice cu toate partițiile; proveniența valorilor implicite alese pe TEST istoric | ÎNCHIS (`30a3611`) |
| L12 | 2.1 | AC-04, DSR-28, DSR-31 | §1 (L01–L11) | Validarea finitudinii și domeniului parametrilor; buget zero; moduri repetate | ÎNCHIS (`9ea08cd`) |
| L13 | 2.2 | DSR-22, AC-18, AC-14 | §1 (L01–L11) | Rezoluția ca (eșantioane, rată, identificator); parser comun; >64 de stări; admisibilitate pe hop și rată | ÎNCHIS (`00aaa2e`) |
| L14 | 2.2 | EN-02 | L13 | Codare injectivă a selectorilor numerici ai terminalelor | ÎNCHIS (`427656d`) |
| L15 | 2.3 | DSR-06, AC-37, DSR-09 | §1 (L01–L11) | Identități distincte PCM / configurație / producători; proveniență per intrare și revizie | ÎNCHIS (`1d7c502`) |
| L16 | 2.3 | AC-35, AC-36, DSR-20 | L15 | Diagnostic multirezoluție serializat; RESUME parțial; NPZ cu derivate de alt cod | ÎNCHIS (`b7b725f`) |
| L17 | 2.4 | DSR-25, EN-10, EN-34 | L15, L16 | Legarea rând / coloană / valori / stări la încărcarea NPZ; revizie la import; digestul coeficienților | ÎNCHIS (`56dc93d`) |
| L18 | 3.1 | TS-07 | §2 (L12–L17) | Dominanța în bandă pe același suport temporal | ÎNCHIS (`55cceb2`) |
| L19 | 3.2 | AC-01, AC-03, INT-06 | §2 (L12–L17) | Limita formatului din norma L1 a ferestrei; formatul certificabil separat de grila dedusă; energia pe bandă | ÎNCHIS (`d60deb4`, `3f0f39e`) |
| L20 | 3.2 | AC-05, AC-13, AC-15 | L19 | Starea energiei nemăsurabile; toleranța de aliniere per sursă; predicția flat-top | ÎNCHIS (`0e9056d`) |
| L21 | 3.3 | AC-02, AC-23, AC-34 | §2 (L12–L17) | Promovarea operanzilor; aceeași gardă de tip offline / streaming; overflow în statistici | ÎNCHIS (`d3b04e6`) |
| L22 | 3.4 | AC-06, AC-20, AC-22, AC-27 | §2 (L12–L17) | Derivate pe suport comun și grile neregulate; platou zero; momentul exportat | ÎNCHIS (`a875fe1`, `00addae`) |
| L23 | 3.4 | AC-25, AC-26, AC-32 | L22 | Selecția gradului polinomial (Hausman), grad inferior identificabil, detectabilitate per segment | ÎNCHIS (`91d42c7`) |
| L24 | 3.5 | AC-11, AC-29, AC-30, ST-11 | §2 (L12–L17) | Suport temporal: Bartlett pe distanțe reale, ferestre disjuncte, contraste de grup, unități ale înclinării | ÎNCHIS (`386b1af`) |
| L25 | 3.6 | AC-28, AC-31, DSR-18 | §2 (L12–L17) | Covarianța din separări locale; corelația de zgomot alb numai în modelul ei; reziduul de fază | PREGĂTIT (curent) |
| L26 | 3.6 | AC-07, AC-40, AC-43 | L25 | Faza invariantă numai cu raport armonic pe suport comun; comparația coerentă între rezoluții | PLANIFICAT |
| L27 | 3.7 | AC-09, AC-10, AC-16 | §2 (L12–L17) | Corespondențe: căutare incompletă propagată în cluster, buget fără buclă exponențială, confirmare pozitivă | PLANIFICAT |
| L28 | 3.7 | AC-41, AC-42 | L27 | MIXTURE cu două linii valide; limita scurgerii cumulate (INTERFERENCE). În afara celor 156: N-1 (INTERFERENCE pe o singură componentă cu FM) | PLANIFICAT |
| L29 | 3.8 | AC-08, AC-17, AC-19, EN-30 | §2 (L12–L17) | Streaming: convenția întârzierii, disponibilitatea descriptorilor, coada nealiniată, fără viitor | PLANIFICAT |
| L30 | 3.8 | AC-21, AC-24, EN-29 | L29 | Streaming: istoric mărginit, canale de la primul bloc, prefix consumat la eroare | PLANIFICAT |
| L31 | 4.1 | DSR-24, ST-10 | §3 (L18–L30) | O singură stare fizică per rând și proprietate în acoperire, relații, calea rară și export. În afara celor 156: N-2 (stări de periodicitate invalide) | PLANIFICAT |
| L32 | 4.2 | DSR-02, DSR-17, ST-04, INT-02 | §3 (L18–L30), L31 | λ numai pe contraste identificabile; rang și conectivitate; SE a medianelor pe unități informative | PLANIFICAT |
| L33 | 4.3 | DSR-01, DSR-19, INT-01 | §3 (L18–L30), L32 | Produse centrate cu termeni de ordin superior; identitate aritmetică vs incertitudine; constanța pe scară | PLANIFICAT |
| L34 | 4.4 | DSR-08, DSR-12 | L31, L32, L33 | Definiția completă a relației în reevaluare și export; inversarea lanțului | PLANIFICAT |
| L35 | 4.4 | DSR-13, ST-03 | L34 | Consolidarea a două proprietăți numai după valoare, suport, SE și proveniență | PLANIFICAT |
| L36 | 5.1 | ST-23, ST-01, ST-02 | §4 (L31–L35), §1 (L01–L11) | Porți de confirmare: test fonetic valid, IUT cu toate componentele, p = 0 distinct de p lipsă | PLANIFICAT |
| L37 | 5.2 | DSR-11, DSR-16, ST-27 | L36 | Familia statistică: prezență pe unități independente, BH comun, contraste nule păstrate | PLANIFICAT |
| L38 | 5.3 | DSR-15, ST-14, ST-21, ST-28 | L37 | Raportarea pe partiții: motive din măștile proprii, vocabular discovery, pașii complementari, FP unice | PLANIFICAT |
| L39 | 5.4 | AC-12, ST-05, ST-08 | §4 (L31–L35) | Măsuri descriptive: Welford, mase discrete, ranguri medii, constante nedeterminate | PLANIFICAT |
| L40 | 5.5 | ST-09, ST-12, ST-25 | §4 (L31–L35), L37 | Armonicitate pe unități; suport sub transformare înaintea rangului de invarianță | PLANIFICAT |
| L41 | 5.6 | EN-09, EN-17, EN-20, AR-05 | §1 (L01–L11), §2 (L12–L17) | Comparațiile motorului clasic: permutări pe înregistrare, reprezentare per pliu, referință fără monitor | PLANIFICAT |
| L42 | 6.1 | DSR-03, DSR-05, DSR-27 | §2 (L12–L17), §5 (L36–L41) | O tranzacție SQLite pentru lot, cost, țintă, cursor și frontieră; grupuri pe colecție | PLANIFICAT |
| L43 | 6.2 | DSR-07, DSR-14 | L42 | Spațiul de proprietăți versionat per fonem; familii complete numai după frontieră | PLANIFICAT |
| L44 | 6.3 | DSR-04, DSR-10, DSR-21 | L42, L43 | Catalog de istoric pe corpus / etichetă / selecție / revizie; export complet rar; generații atomice | PLANIFICAT |
| L45 | 7.1 | EN-06, EN-07, EN-13 | §1 (L01–L11), §2 (L12–L17) | Semnul zeroului; derivata determinantului; limita de eroare a exportului fix | PLANIFICAT |
| L46 | 7.1 | EN-08, EN-31 | L45 | Eșec de domeniu izolat pe rând; acordul măștilor Float32 / Float64 | PLANIFICAT |
| L47 | 7.2 | EN-03, EN-04, EN-24, EN-26 | §1 (L01–L11), §2 (L12–L17) | Memorie pinned și streamuri; recurența duplicată; OOM în înregistrări mari; dtype CUDA | PLANIFICAT |
| L48 | 7.3 | EN-11, EN-12, EN-14 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | Praguri calibrate profesor / elev; `--target` binar; ponderea worst_pair în AST | PLANIFICAT |
| L49 | 7.3 | EN-19, INT-04, TS-05 | L48 | Scalarea loturilor; efectul maximului neted; extrema pe logits mascați | PLANIFICAT |
| L50 | 7.4 | EN-15, EN-16, EN-18 | §1 (L01–L11), §2 (L12–L17) | Checkpoint al optimizatorului: identitatea intrărilor, dispozitiv / tip, spațiu privat per instanță | PLANIFICAT |
| L51 | 7.4 | EN-23, EN-25, EN-32, EN-33 | L50 | Pași per membru; întrerupere reluabilă; stare conservată după import / calibrare | PLANIFICAT |
| L52 | 7.5 | EN-21, EN-22, EN-27, EN-28 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | Plafonul adaptiv; precizia per formulă; L-BFGS; blocuri înghețate | PLANIFICAT |
| L53 | 8.1 | TS-01, TS-02, TS-03, TS-04 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | Probele C/D aliniate la contractele D11 / C8 (specificarea poate începe în paralel) | PLANIFICAT |
| L54 | 8.1 | AC-38, AC-39, ST-13 | §3 (L18–L30), L53 | Oracole C fără prag absolut depășit; raport numeric fără cazuri nemăsurate. În afara celor 156: N-3 (auditul D oprit de o caracteristică lipsă) | PLANIFICAT |
| L55 | 8.2 | AR-01, AR-03, AR-08, TS-06 | §2 (L12–L17), §3 (L18–L30) | Contabilitatea observabilă: schema înaintea valorilor, cadre distincte, numitor zero | PLANIFICAT |
| L56 | 8.3 | AR-02, AR-06, AR-07, EN-01 | §2 (L12–L17) | Executabilitate: calibrare fixată, coduri de ieșire, gardă __main__, `doctor` | PLANIFICAT |

Total: 56 de loturi și 156 de ID-uri, fiecare atribuit exact unui lot. Constatările suplimentare N-1…N-6 sunt menționate la loturile gazdă (N-5: L08b, lot separat în afara celor 56), dar nu intră în numărătoare.

## Registrul celor 156 de defecte

Ordinea urmează loturile. **Fișiere** sunt căile citate în constatare (AUDIT_COMPLET.md); apelanții și modulele afectate sunt în AUDIT_COVERAGE.md, în tabelul pe module și în fișele fiecărui fișier. **Cerințe** sunt extrase din matricea AUDIT_CERINTE_34.md și din textul constatării.

| # | ID | Sev. | Defect | Lot | Depinde de | Cerințe | Fișiere citate | Constatare | Implementare | Test PAS 10 | Experiment / HW |
|---:|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DSR-23 | CRITICAL | Aceeași înregistrare fizică poate apărea în discovery și held-out | L01 | — | R12, R15, R21, R24, R31; PAS 7.11, PAS 8.7, PAS 9.9 | `phonolab/dataset.py`, `phonolab/cancellation.py` | CONFIRMATĂ static (53c0d19) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`6dba05e`) | TRECUT 8/8 (înainte: 6 eșuate, defect reprodus) | NU NECESITĂ |
| 2 | INT-05 | HIGH | Pe Python 3.10, încărcarea oricărui corpus nevid eșuează la primul WAV | L02 | — | R15, R16, R17, R31 | `phonolab/dataset.py` | CONFIRMATĂ (rulare pe Python 3.10.20 real: `AttributeError` la `dataset.py:584`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`3070d47`) | TRECUT 3/3 INT-05 (17/17 L02) pe 3.13 și pe 3.10.20 real | **Verificat pe Python 3.10.20 real** (uv) |
| 3 | DSR-33 | MEDIUM | Verificarea strictă a partiției în API vine după citire sau procesare | L02 | — | R15, R31; PAS 9.9 | `phonolab/stage_d.py` | CONFIRMATĂ (rulare: sursa mixtă citită, WAV-ul TEST deschis de CLI) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`3070d47`) | TRECUT 14/14 DSR-33 (17/17 L02) pe 3.13 și pe 3.10.20 real | NU NECESITĂ |
| 4 | DSR-29 | HIGH | Două înregistrări ale aceluiași segment pot dubla observația | L03 | — | R13, R15, R16, R21, R27, R31; PAS 9.9 | `phonolab/context.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare: 9 rânduri în analiză pentru 8 observații) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d232e0b`, `b38bfa6`) | TRECUT 11/11 DSR-29 (17/17 L03) pe 3.13 și 3.10.20 | NU NECESITĂ |
| 5 | AR-09 | MEDIUM | Comparația de tabele poate asocia rânduri după o cheie neinjectivă | L03 | — | R16, R20, R27 | `docs/rezultate-2.1/etapa-C2/analyze_c2.py` | CONFIRMATĂ (rulare: fragmentele vechi C2/C3 asociază două intervale cu un rând; tabele disjuncte „identice”) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d232e0b`) | TRECUT 6/6 AR-09: 5 pe comparator, 1 pe scripturi (17/17 L03) pe 3.13 și 3.10.20 | NU NECESITĂ |
| 6 | DSR-26 | HIGH | Segmentele excluse la aliniere dispar din populația analizei D | L04 | L03 | R13, R16, R27; PAS 7.9, PAS 9.3, PAS 9.9 | `phonolab/context.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `bc39ecf`: 10 eligibile, 9 excluse → acoperire 1/1; același digest și aceeași cheie checkpoint cu 9 sau 4 excluderi) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`bce33a2`; `stage_d.py`, `coverage.py`) | TRECUT 7/7 L04 pe 3.13 și 3.10.20 (înainte 0/7) | NU NECESITĂ |
| 7 | DSR-32 | HIGH | API-ul de căutare acceptă mulțimi discovery și held-out suprapuse | L05 | L01 | R15, R21, R24, R31 | `phonolab/cancellation.py` | CONFIRMATĂ (rulare pe `4b88eb8`: o unitate comună, mulțimi identice și copii redenumite acceptate cu ajustare și confirmare; scorurile altei împărțiri refolosite de `confirm`, `search` și registrul D) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`807df64`; `cancellation.py`, `stage_d.py`; garda L01 `6dba05e` păstrată) | TRECUT 10/10 L05 pe 3.13 și 3.10.20 (înainte: 9 eșuate, 1 trecut = controlul) | NU NECESITĂ |
| 8 | ST-20 | MEDIUM | Identitatea de partiție din CSV lipsește din raportul de vorbitori | L06 | — | R31 | `phonolab/speakers.py` | CONFIRMATĂ (rulare pe `be32b12`: partiția numai din CSV ignorată, scurgere 0; `Validation` / `val` dau o scurgere falsă; conflictul TXT/CSV refuzat de încărcător nu apare în raport) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`6741983`; `dataset.py`, `speakers.py`; o singură regulă, `resolve_split`) | TRECUT 8/8 L06 pe 3.13 și 3.10.20 (înainte: 7 eșuate, 1 trecut = cazul numai TXT) | NU NECESITĂ |
| 9 | ST-16 | HIGH | Aliasul local al vorbitorului unește persoane contradictorii | L07 | L06 | R12, R31 | `phonolab/dataset.py`, `phonolab/dataset_audit.py` | CONFIRMATĂ (rulare pe `39bf88e`: B și rândul numai cu aliasul primesc `speaker = acct-A`, `client_id`; auditul numără 5 persoane în loc de 6 și exportă B ca `acct-A`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`ef7a039`; `dataset.py`, `dataset_audit.py`, `context.py`, `stage_d.py`; identitate pe rând, `AMBIGUOUS_ALIAS` explicit, gruparea pentru împărțire neschimbată) | TRECUT 10/10 L07 pe 3.13 și 3.10.20 (înainte: 7 eșuate, 3 trecute = controalele de reordonare) | NU NECESITĂ |
| 10 | DSR-30 | MEDIUM | Modul de vorbitor confirmat pierde aliasuri deja asociate unui cont | L07 | L06 | R12, R15, R27 | `phonolab/dataset.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `39bf88e`: rândurile cu alias univoc ies din `confirmed_speaker`, 20 de rânduri în loc de 24, `UNIT_UNKNOWN` 4, `acct-A` cu o singură înregistrare) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`ef7a039`; `ACCOUNT_BY_ALIAS` cu originea legăturii, folosit de `stage_d.unit_of`; excluderile cu motiv) | TRECUT 10/10 L07 pe 3.13 și 3.10.20 (înainte: 7 eșuate, 3 trecute = controalele de reordonare) | NU NECESITĂ |
| 11 | ST-06 | MEDIUM | O amprentă vidă la final poate opri verificarea independenței | L08 | — | R15, R31 | `phonolab/audio_fingerprint.py` | CONFIRMATĂ (rulare pe `b1e0e35`: `IndexError` în `verifiable` pentru `[100,0]` și `[0,100,0]`; auditul oprit când amprenta goală este ultima; pe alte poziții înregistrarea nu este numită) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`9319552`, `ce894f2`; sume prefixate, coduri comparabile, motivul fiecărei înregistrări neverificabile) | TRECUT 26/26 L08 pe 3.13 și 3.10.20 (înainte: 18 eșuate, 8 trecute = controalele și cazurile deja corecte) | NU NECESITĂ |
| 12 | ST-17 | HIGH | Un set gol sau o amprentă necomparabilă poate certifica independența | L08 | — | R15, R31 | `phonolab/dataset_audit.py`, `phonolab/audio_fingerprint.py` | CONFIRMATĂ (rulare pe `b1e0e35`: `INDEPENDENT` pentru set TEST gol, istoric fără hashuri PCM, parametri incompatibili, coduri 0, suprapunerea a 61-a din 183 de candidați și coduri la un bit) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`9319552`, `ce894f2`; stări pe nivel cu eligibile / comparate / neverificate, buget cu căutare incompletă, candidați Hamming 1, parametri și PCM verificați) | TRECUT 26/26 L08 pe 3.13 și 3.10.20 (înainte: 18 eșuate, 8 trecute = controalele și cazurile deja corecte); reverificat după închidere (clarificarea L08): testele L08 trec în continuare, iar N-5 (candidat acustic neconfirmat → NOT_INDEPENDENT) a fost remediată în L08b (`678a367`): aserțiunile de stare din 3 teste L08 adaptate (UNVERIFIED cu `unconfirmed_acoustic_candidates`), localizarea, pozițiile și BER neschimbate; L08 26/26 pe ambele | NU NECESITĂ |
| 13 | ST-26 | MEDIUM | Raportarea suprapunerii de conținut compară întreaga aliniere | L08 | — | R15, R31 | `phonolab/audio_fingerprint.py`, `phonolab/dataset_audit.py` | CONFIRMATĂ (rulare pe `b1e0e35`: fragmentul comun de 0,3 s inserat în două înregistrări de 2 s nu este găsit, 0 perechi) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`9319552`, `ce894f2`; regiuni locale cu poziții în ambele înregistrări, control pe pereche; limitele în registru) | TRECUT 26/26 L08 pe 3.13 și 3.10.20 (înainte: 18 eșuate, 8 trecute = controalele și cazurile deja corecte); reverificat după închidere (clarificarea L08): testele L08 trec în continuare, iar N-5 (candidat acustic neconfirmat → NOT_INDEPENDENT) a fost remediată în L08b (`678a367`): aserțiunile de stare din 3 teste L08 adaptate (UNVERIFIED cu `unconfirmed_acoustic_candidates`), localizarea, pozițiile și BER neschimbate; L08 26/26 pe ambele | NU NECESITĂ |
| 14 | ST-18 | HIGH | Coliziuni de nume și reluare inconsistentă la importul negativelor | L09 | — | R14 | `phonolab/negatives.py` | CONFIRMATĂ (rulare pe `b5a2e8d`: `a b`/`a_b` și `A`/`a` dau un singur fișier pentru două rânduri, un conținut pierdut; reluarea după întreruperea dintre TXT și CSV refuzată; WAV lipsă nerescris, WAV modificat nedetectat) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`6ec8858`; nume cu sufix sha256 la coliziune, inspecție cu sha256, generație cu pregătire și COMMIT, recuperare idempotentă, manifest v3, `verify_negatives`) | TRECUT 18/18 L09 pe 3.13 și 3.10.20 (înainte, pe `b5a2e8d`: 16 eșuate, 2 trecute = controalele); L01–L09 122 trecute + N-5 xfailed pe ambele | NU NECESITĂ |
| 15 | ST-24 | MEDIUM | Identificatorul licenței este dedus dintr-un substring | L09 | — | R14 | `phonolab/negatives.py` | CONFIRMATĂ (rulare pe `b5a2e8d`: regula `CC-BY-NC` importă NC-ND, NC-SA și o familie inexistentă, toate etichetate „CC-BY-NC”; regulile cu versiune refuzate; licența lipsă raportată ca `license_not_accepted:unknown`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`6ec8858`; URL CC analizat complet: familie exactă, versiune, jurisdicție; `missing_license` și `unknown_license` separate) | TRECUT 18/18 L09 pe 3.13 și 3.10.20 (înainte, pe `b5a2e8d`: 16 eșuate, 2 trecute = controalele); L01–L09 122 trecute + N-5 xfailed pe ambele | NU NECESITĂ |
| 16 | ST-19 | MEDIUM | Scalele temporale în eșantioane se pierd chiar când sunt declarate | L10 | — | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/corpus_links.py` | CONFIRMATĂ (rulare pe `678a367`: eșantioane declarate fără scară, fragmentul repetat verificat la 1 s în loc de 2 s declarat, niciun interval exportat, niciun motiv pentru sursa fără rată; automat: `sample_units_without_rate`; egalitatea ms / samples raportată `s` verificat; rânduri contradictorii raportate `ms` verificat 3/3) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`f0c0a86`; rata fiecărei surse din fișier, motivul ratei nedeterminabile, durata verificată în modul automat, `ambiguous` / `conflicting` fără timpi, intervalul și baza poziției în `corpus-links.csv`) | TRECUT 13/13 L10 pe 3.13 și 3.10.20 (înainte, pe `678a367`: 13 eșuate; cele 4 controale s / ms numai pe coloanele noi de export, valorile comparabile identice); L01–L10, L08b și N-5: 146 trecute, 0 xfail, pe 3.13.18 (105 s) și 3.10.20 (124 s) | NU NECESITĂ |
| 17 | ST-22 | MEDIUM | Legăturile TextGrid pot altera etichete care conțin paranteze pătrate | L10 | — | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/corpus_links.py` | CONFIRMATĂ (rulare pe `678a367`: `a[1]` → `a`, `[]` → gol, `e [ 2 ]` → `e`, tier `phones[2]` → `phones `, în formatul lung și scurt; la export `a[1]` apare `a` cu `label_differs_from_textgrid`, iar dovada TextGrid contopește `a` și `a[1]`: 0 segmente legate) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`f0c0a86`; indicii `[n]` recunoscuți numai în afara șirurilor, prin tokenizator) | TRECUT 13/13 L10 pe 3.13 și 3.10.20 (înainte, pe `678a367`: 13 eșuate; cele 4 controale s / ms numai pe coloanele noi de export, valorile comparabile identice); L01–L10, L08b și N-5: 146 trecute, 0 xfail, pe 3.13.18 (105 s) și 3.10.20 (124 s) | NU NECESITĂ |
| 18 | EN-05 | MEDIUM | Corpusul sintetic admis poate avea partiția TEST goală | L11 | — | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/benchcorpus.py` | CONFIRMATĂ (rulare pe `f0c0a86`: 3 vorbitori → 2 / 1 / 0; (0,2; 0,6; 0,2) → 1 / 2 / 0; 10 vorbitori cu (0,9; 0,05; 0,05) → 9 / 1 / 0; fracții cu zero, negative sau două valori acceptate; corpusurile din `test_integrity` fără TEST și cu `insufficient_independent_groups`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`30a3611`; trei fracții finite și pozitive cerute la construire; `split_counts`: regula istorică păstrată când TEST este nevid, altfel un vorbitor pe partiție și restul după cel mai mare rest, exact; PCM și etichete independente de împărțire) | TRECUT 21/21 L11 pe 3.13 și 3.10.20 (înainte, pe `f0c0a86`: necolectabile, `phonolab.selection` lipsește; generatorul vechi dă TEST 0 pentru cele trei configurații cu 3 vorbitori); L01–L11, L08b și N-5: 167 trecute, 0 xfail, pe 3.13.18 (114 s) și 3.10.20 (132 s) | NU NECESITĂ |
| 19 | INT-03 | MEDIUM | Alegerea unor valori implicite reutilizează scorurile TEST ale benchmarkului istoric | L11 | — | R15, R31 | `phonolab/end_to_end.py`, `docs/rezultate-2.1/etapa-2/classic_worst_pair.py`, `docs/ETAPA-2.md` | CONFIRMATĂ (rulare pe `f0c0a86`: bucla istorică `classic_worst_pair.py` se oprește la prima pondere când TEST este inaccesibil — citiri `train`, `val`, `test`; nu exista un flux de alegere fără setul final; `WORST_PAIR_DEFAULT` și `WORST_PAIR_WEIGHT` păstrate la 0 după tabelele TEST din ETAPA-2 §3.3, fără proveniență) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`30a3611`; `phonolab/selection.py`: `DEFAULT_PROVENANCE`, `select_worst_pair_weight` numai pe TRAIN și VAL, `FROZEN_FINAL_SET` neevaluat; proveniența marcată în `end_to_end.py`, `optimize.py`, `jointbench.py`, `classic_worst_pair.py` și ETAPA-2 §2.3 / §3.3; rezultatele istorice neschimbate; valorile implicite neschimbate) | TRECUT 21/21 L11 pe 3.13 și 3.10.20 (înainte, pe `f0c0a86`: necolectabile, `phonolab.selection` lipsește; generatorul vechi dă TEST 0 pentru cele trei configurații cu 3 vorbitori); L01–L11, L08b și N-5: 167 trecute, 0 xfail, pe 3.13.18 (114 s) și 3.10.20 (132 s) | NU NECESITĂ |
| 20 | AC-04 | HIGH | Configurația admite NaN care dezactivează filtrarea de fiabilitate | L12 | §1 (L01–L11) | R11 | `phonolab/measurement.py` | CONFIRMATĂ (rulare pe `30a3611`, semnal sintetic 1000 Hz + 3000/3020 Hz + debut 5000 Hz: `if_tolerance_bins=NaN` acceptat, 213 → 0 puncte IF incompatibile marcate; `nonstationary_fraction=NaN` acceptat, marcajul dispare și 3 puncte în plus trec filtrul; `snr_db=±∞`, `hop_s=NaN`, `max_gap_frames=−1` etc. acceptate; CLI `measure` cu NaN în JSON a scris `measurements.sqlite`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`9ea08cd`; `FIELD_DOMAINS`: finitudine și domeniu pentru fiecare câmp numeric, verificate înaintea regulii „numai înăsprire”, la construcție — API, `from_dict`, `--config`, RESUME; praguri și valori implicite neschimbate) | TRECUT 20/20 L12 pe 3.13 și 3.10.20 (înainte, pe `30a3611`: 13 eșuate, 7 trecute; trec numai controalele care nu depind de corecție (limitele valide, configurația normală, două moduri distincte, CLI cu un singur mod, bugetul 0 cu continuare și bugetul 1 prin `analyze`, CLI 0 → 3); `cancellation(budget=0)` și `relation_schedule(block=0)` eșuează prin oprirea urmăririi după 200 de pași cu aceeași stare (33, respectiv 20 de relații rămase, bloc 0), nu prin blocare); L01–L12, L08b și N-5: 187/187 pe Python 3.13.18 (164 s) și pe 3.10.20 (207 s): cele 167 anterioare plus 20 L12 | NU NECESITĂ |
| 21 | DSR-28 | HIGH | Repetarea unui mod CLI deplasează clusterele între etichete | L12 | §1 (L01–L11) | R7, R13, R16, R27, R31 | `phonolab/cli.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `30a3611`: `--mode isolated --mode isolated` → 46 de rânduri ca înainte, dar 92 de intrări de clustere și 45/46 de rânduri cu clusterele altui segment, 10/46 cu cluster la frecvența etichetei; `recurrent.json` și `eventset_digest` diferite; API identic) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`9ea08cd`; refuz explicit, nu deduplicare: `context.check_modes` în `collect_events`, `measure_context` și CLI `stage-d` / `context`, înainte de orice citire sau cache; `check_eventset_structure` refuză la încărcare și în `analyze` un tabel cu mai multe intrări de clustere decât rânduri) | TRECUT 20/20 L12 pe 3.13 și 3.10.20 (înainte, pe `30a3611`: 13 eșuate, 7 trecute; trec numai controalele care nu depind de corecție (limitele valide, configurația normală, două moduri distincte, CLI cu un singur mod, bugetul 0 cu continuare și bugetul 1 prin `analyze`, CLI 0 → 3); `cancellation(budget=0)` și `relation_schedule(block=0)` eșuează prin oprirea urmăririi după 200 de pași cu aceeași stare (33, respectiv 20 de relații rămase, bloc 0), nu prin blocare); L01–L12, L08b și N-5: 187/187 pe Python 3.13.18 (164 s) și pe 3.10.20 (207 s): cele 167 anterioare plus 20 L12 | NU NECESITĂ |
| 22 | DSR-31 | MEDIUM | Buget negativ interpretat prin indexare Python și plan fără progres | L12 | §1 (L01–L11) | R16, R33; PAS 8.9 | `phonolab/cli.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `30a3611`: −1 → `ranked[:-1]` (125/126), registru scris cu cererea −1, parserul acceptă −1, NaN și 1,5; blocajul `cancellation(budget=0)` fără bloc CONFIRMAT cu pași limitați: 50 de iterații cu aceeași stare — țintă 0, bloc 0, cursor 0, frontieră 33 — fără progres) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`9ea08cd`; `check_count` / `check_fraction` în `analyze`, `cancellation`, `RelationLedger.plan`, `relation_schedule`, `collect_events` și parser, înainte de evaluări și scrieri; bugetul 0 = zero evaluări în familie, bloc implicit 6000 pentru bugetul 0, sursa raportată) | TRECUT 20/20 L12 pe 3.13 și 3.10.20 (înainte, pe `30a3611`: 13 eșuate, 7 trecute; trec numai controalele care nu depind de corecție (limitele valide, configurația normală, două moduri distincte, CLI cu un singur mod, bugetul 0 cu continuare și bugetul 1 prin `analyze`, CLI 0 → 3); `cancellation(budget=0)` și `relation_schedule(block=0)` eșuează prin oprirea urmăririi după 200 de pași cu aceeași stare (33, respectiv 20 de relații rămase, bloc 0), nu prin blocare); L01–L12, L08b și N-5: 187/187 pe Python 3.13.18 (164 s) și pe 3.10.20 (207 s): cele 167 anterioare plus 20 L12 | NU NECESITĂ |
| 23 | DSR-22 | HIGH | Rezoluțiile fracționare dispar din analiza armonică, acoperire și calibrarea incertitudinii (include AC-33) | L13 | §1 (L01–L11) | R3, R8, R11, R19, R26, R27, R29; PAS 3.8, PAS 5.7, PAS 7.5 | `phonolab/events.py`, `phonolab/stage_d.py`, `phonolab/resolution_study.py`, `phonolab/uncertainty.py` | CONFIRMATĂ, inclusiv manifestarea AC-33 (rulare pe `9ea08cd`, ferestre de 128/136 de eșantioane la 16 kHz și 352/374 la 44,1 kHz): perechile armonice — `res8.5` absent din analiza armonică și din coevoluție, la 44,1 kHz ambele rezoluții absente; acoperirea după durată — `res8.5` absent, la 44,1 kHz raport gol; perturbațiile — fără mască de stabilitate pentru `res8.5` și pentru ambele rezoluții la 44,1 kHz, deci fără seturi instabile raportate pentru ele; auditul fazei — etichetele zecimale necitite | IMPLEMENTATĂ, VERIFICATĂ STATIC (`00aaa2e`; `phonolab/reslabels.py`: etichetă `:g` neschimbată pentru milisecunde întregi, parser comun `COMPONENT_NAME` / `RES_TOKEN` în `stage_d`, `harmonics`, `resolution_study`, `uncertainty`, `phase_audit`; fereastra exactă `eșantioane / rată` pentru acoperire din configurația înregistrată, cu refuzul etichetelor care s-ar suprapune) | Rezultat pe consumator, după (16 kHz și 44,1 kHz, ambele rezoluții): perechile armonice — prezente, `segments_with_3_components` 48 și coevoluția 96 / 48 la fiecare rezoluție, plus coevoluția periodicității între rezoluții; acoperirea după durată — 144 de componente la fiecare rezoluție, cu `window_s` exact (de exemplu 374/44100) și ferestrele în `summary.json`; perturbațiile — mască pentru fiecare rezoluție, iar rezoluțiile noi apar instabile (rezultat negativ raportat: 3 seturi la 16 kHz, 4 la 44,1 kHz); valorile `res8` neschimbate. TRECUT 24/24 L13 pe 3.13 și 3.10.20 (înainte, pe `9ea08cd`: 23 eșuate, 1 trecut (cu 16 rezoluții, deci 15 poziții, codul vechi era exact); toate eșecurile sunt comportamentale: parser comun absent, perechi `[]` pentru `res8.5` și la 44,1 kHz, chei de acoperire lipsă, mască `None` în perturbații, etichete zecimale necitite în auditul fazei, stare > 15 nerefuzată, `OverflowError` (16 poziții cu starea 8 sau 9 sus, 17 poziții, 18 rezoluții, `measure_dataset`), vectori cauzali diferiți la 17 rezoluții (UNAVAILABLE sus citit (0, …, 0, 8) de 34 de ori), admisibilitate 5 în loc de 2 și dependentă de ordine); L01–L13, L08b și N-5: 211/211 pe Python 3.13.18 și pe 3.10.20 (cele 187 anterioare — L01–L12, L08b și N-5 — plus 24 L13), cu modulele importate din `phonolab-v2/` | NU NECESITĂ |
| 24 | AC-18 | HIGH | Configurații cu multe rezoluții depășesc tipul int64 | L13 | §1 (L01–L11) | R8 | `phonolab/crossres.py`, `phonolab/tracking.py` | CONFIRMATĂ (rulare pe `9ea08cd`: cu 18 rezoluții `OverflowError` offline, cauzal și în flux; cu 17 rezoluții, cauzal: 253 din 277 de vectori de stări greșiți după stocare, fără eroare — UNAVAILABLE (9) de pe poziția cea mai înaltă citit 8, stările de jos rotunjite prin `float64`; sub limită, 16 rezoluții: exact) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`00aaa2e`; `crossres.to_words` / `from_words`: un cuvânt `int64` pe punct până la 15 rezoluții mai lungi, ca înainte, apoi rânduri de cuvinte de 60 de biți; folosit în `Track.arrays`, ieșirile cauzale și de flux, `measure_run`; stare > 15, coloană `float` și coloana veche de un cuvânt peste 15 poziții refuzate explicit) | TRECUT 24/24 L13 pe 3.13 și 3.10.20 (înainte, pe `9ea08cd`: 23 eșuate, 1 trecut (cu 16 rezoluții, deci 15 poziții, codul vechi era exact); toate eșecurile sunt comportamentale: parser comun absent, perechi `[]` pentru `res8.5` și la 44,1 kHz, chei de acoperire lipsă, mască `None` în perturbații, etichete zecimale necitite în auditul fazei, stare > 15 nerefuzată, `OverflowError` (16 poziții cu starea 8 sau 9 sus, 17 poziții, 18 rezoluții, `measure_dataset`), vectori cauzali diferiți la 17 rezoluții (UNAVAILABLE sus citit (0, …, 0, 8) de 34 de ori), admisibilitate 5 în loc de 2 și dependentă de ordine); L01–L13, L08b și N-5: 211/211 pe Python 3.13.18 și pe 3.10.20 (cele 187 anterioare — L01–L12, L08b și N-5 — plus 24 L13), cu modulele importate din `phonolab-v2/` | NU NECESITĂ |
| 25 | AC-14 | MEDIUM | Raportul de admisibilitate ignoră hop-ul și frecvențele de eșantionare mixte | L13 | §1 (L01–L11) | R8 | `phonolab/context.py`, `phonolab/measurement.py` | CONFIRMATĂ (rulare pe `9ea08cd`: N=64, hop=8 la 16 kHz — segmente de 65, 71, 71, 72, 72 de eșantioane raportate 5/5 admisibile, enumerarea independentă și `analyze_interior` dau 2; lot 16/48 kHz — 2 admisibile într-o ordine, 1 (segmentul greșit) în ordinea inversă, adevărul fiind 1 pe fiecare rată, respectiv 0 și 1) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`00aaa2e`; `context.admissibility` numără ancorele interne (`interior_anchors`) ale fiecărui segment cu fereastra și hop-ul ratei proprii; un rând pe (rezoluție, rată, split) cu `window_samples`, `hop_samples`, `sample_rate`, `internal_frames`; independent de ordine) | TRECUT 24/24 L13 pe 3.13 și 3.10.20 (înainte, pe `9ea08cd`: 23 eșuate, 1 trecut (cu 16 rezoluții, deci 15 poziții, codul vechi era exact); toate eșecurile sunt comportamentale: parser comun absent, perechi `[]` pentru `res8.5` și la 44,1 kHz, chei de acoperire lipsă, mască `None` în perturbații, etichete zecimale necitite în auditul fazei, stare > 15 nerefuzată, `OverflowError` (16 poziții cu starea 8 sau 9 sus, 17 poziții, 18 rezoluții, `measure_dataset`), vectori cauzali diferiți la 17 rezoluții (UNAVAILABLE sus citit (0, …, 0, 8) de 34 de ori), admisibilitate 5 în loc de 2 și dependentă de ordine); L01–L13, L08b și N-5: 211/211 pe Python 3.13.18 și pe 3.10.20 (cele 187 anterioare — L01–L12, L08b și N-5 — plus 24 L13), cu modulele importate din `phonolab-v2/` | NU NECESITĂ |
| 26 | EN-02 | MEDIUM | Doi selectori fizici distincți suprascriu același terminal | L14 | L13 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/features.py`, `phonolab/config.py` | CONFIRMATĂ (rulare pe `00aaa2e`: 1000,4999 și 1000,5001 Hz, acceptați de configurație, cu pas spectral de 1 Hz aleg binurile 1000 și 1001, dar primesc amândoi numele `hz1000.5`; `domain_inputs` (`sources[source.name] = source`) păstrează numai ultimul selector, gramatica are 6 terminale în loc de 12; pe tonurile 1000 Hz (0,5) și 1001 Hz (0,2), N = 16000: `sub(A, B)` dă 0 în loc de 2400, frunza lui A dă 1600 în loc de 4000, iar supraviețuitorul depinde de ordine; un jurnal vechi cu coliziune se reia fără avertisment) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`427656d`; `features.hz_token`: forma `:g` când reproduce exact valoarea, altfel `repr(float)`, deci nume injective, iar numele neambigue rămân textual cele vechi; `TERMINAL_IDENTITY = 2` înregistrată în domeniul jurnalului; `config.domain_inputs` refuză doi selectori distincți cu același nume (`AmbiguousTerminalError`); jurnal vechi neambiguu reluat cu numele lui, jurnal vechi cu coliziune refuzat la reluare, iar la rejucare / moștenire numele vechi traduse, cele ambigue neimportate și raportate) | TRECUT 10/10 L14 pe 3.13 și 3.10.20 (înainte, pe `00aaa2e`: 9 eșuate, 1 trecut (reîncărcarea configurației, neafectată de coliziune); 7 eșecuri sunt comportamentale: nume identice `hz1000.5` pentru 1000,4999 și 1000,5001 Hz; domeniu cu un singur selector în ambele ordini (supraviețuitorul este ultimul); formula primește o singură intrare în loc de două în ambele ordini; un singur nume în cazul aceluiași bin FFT; jurnalul cu coliziune este reluat (ieșire 0 în loc de 2). Celelalte 2 sunt de interfață: testele jurnalului nou și ale jurnalului vechi neambiguu se opresc la cheia `terminal_identity`, absentă pe bază, înainte de verificările de comportament); după: ambii selectori în aceeași formulă, fiecare egal cu evaluarea separată (4000 și 1600, `sub` = 2400) în ambele ordini; același bin FFT (N = 1600): valori egale, două identități; jurnale vechi reale: `single` și `plain` cu aceleași rezultate la reluare, rejucare și în model, `collide` refuzat (ieșire 2) și ambiguitatea raportată; L01–L13, L08b și N-5: **221/221 pe Python 3.13.18 și pe 3.10.20 (cele 211 anterioare — L01–L13, L08b și N-5 — plus 10 L14), cu modulele importate din `phonolab-v2/`** | NU NECESITĂ |
| 27 | DSR-06 | HIGH | Configurații C și D verificate separat (ipoteza 6) | L15 | §1 (L01–L11) | R6, R8, R16, R31; PAS 6.7, PAS 8.2, PAS 8.4, PAS 8.10, PAS 9.9, PAS 9.11 | `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `427656d`: setul de evenimente cu 16 ms, `blackman-harris`, hop 1 ms; tabele C autentice pentru aceleași surse, segmente și rezoluție nominală, cu altă fereastră (`hann`) sau alt hop (2 ms): VERIFIED la `verify_provenance` și 45 de descriptori fiecare în rezultatul combinat al lui `stage_d.analyze`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`1d7c502`; `stage_d.context_compatibility`: toate câmpurile `MeasureConfig` ale tabelului C egale cu ale setului de evenimente, altfel `CONFIG_INCOMPATIBLE` cu câmpurile și valorile, `CONFIG_UNKNOWN` fără configurație; verificarea înaintea inventarului, deci un tabel exclus nu apare nicăieri; `aggregated_compatibility` în raport) | TRECUT (L15, 3 cazuri: numai fereastra, numai hopul -> excluse cu motivul în raport și în `summary.json`; setări identice -> descriptorii C în descompunere, în analiza combinată și în raport; plus respingerea cu `--accept-assumed-cache`; pe `427656d` 2 eșecuri de comportament și 1 de interfață) | NU NECESITĂ |
| 28 | AC-37 | HIGH | Baza de măsurători C poate combina producători diferiți cu aceeași versiune nominală | L15 | §1 (L01–L11) | R16, R17 | `phonolab/measure_run.py` | CONFIRMATĂ (rulare pe `427656d`: producătorul B, aceeași versiune 2.6.2 și revizie C8, altă implementare: RESUME acceptat, baza amestecă 3 înregistrări A și 2 B (`unresolved_points` [0, 0, 0, 1000, 1000]); citirea unei înregistrări A regenerează derivatele cu B fără avertisment; controlul cu A dă aceleași valori) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`1d7c502`; `measure_run.raw_producer` / `derived_producer` înregistrate în `meta`; RESUME refuzat pentru alt producător sau bază fără înregistrare, înainte de orice scriere; `load_measurement` raportează ambele stări și refuză derivatele altui cod, cu acceptare explicită etichetată `DERIVED_BY_OTHER_PRODUCER`) | TRECUT (L15, 4 cazuri: RESUME cu B refuzat și baza neschimbată, control A reluat; citire cu regenerarea derivatelor refuzată, valorile brute cu statut, acceptarea etichetată, control A VERIFIED; bază fără înregistrare cu statut explicit; reluarea = de la zero; pe `427656d` 3 eșecuri de comportament și 1 de interfață) | NU NECESITĂ |
| 29 | DSR-09 | HIGH | Proveniență atribuită întregii baze și acceptare C inconsistentă (ipoteza 9) | L15 | §1 (L01–L11) | R6, R16, R31; PAS 8.4, PAS 8.5, PAS 8.10, PAS 9.9 | `phonolab/provenance.py`, `phonolab/events.py`, `phonolab/context.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `427656d`: prima scriere B într-o bază cu numai A iese COMPATIBLE_ASSUMED (46 de intrări A numărate), aceeași scriere într-o bază goală VERIFIED, la evenimente și la C; cu `--accept-assumed-cache` EventSet-ul asumat este admis, descriptorii C asumați excluși) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`1d7c502`; revizia stocată pe fiecare intrare, înregistrarea numără intrările reviziei ei; intrările vechi fără revizie contează numai la origine neverificată (`cache_origin`); înregistrările de dinainte de L15 păstrate, cu modul de numărare; `stage_d.context_acceptance`: aceeași regulă pentru EventSet și C, eticheta COMPATIBLE_ASSUMED păstrată în raport, incompatibilitățile demonstrate respinse și cu opțiunea) | TRECUT (L15, 5 cazuri: bază A + prima scriere B = bază goală, raportul reluat = de la zero; intrări vechi cu origine verificată / neverificată / înregistrare veche păstrată; matricea 2 × 2 × 2 a deciziilor; CLI cu opțiunea activată și dezactivată, reluare = de la zero; respingerea incompatibilităților; pe `427656d` 4 eșecuri de comportament și 1 de interfață) | NU NECESITĂ |
| 30 | AC-35 | HIGH | Persistența măsurătorilor pierde diagnosticul multirezoluție | L16 | L15 | R7, R9, R16, R17; PAS 2.6 | `phonolab/measure_run.py`, `phonolab/tracking.py`, `phonolab/causal.py` | CONFIRMATĂ (rulare pe `1d7c502`: P și Q cu câte 21 de puncte marcate și diagnostice diferite (0/21 și 2/19 UNRESOLVED/ambigue, alte stări pe rezoluțiile de 64 și 256 de eșantioane); după `load_measurement` rămânea numai `unresolved_points`, iar `ambiguous_points`, `cross_resolution` și `causal` lipseau, centrat și cauzal; coloanele `cross` / `cross_flags` stocate reproduceau exact diagnosticul) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`b7b725f`; `PAYLOAD_SCHEMA` 2, `compact` scrie diagnosticul și eticheta cauzală; `stored_diagnostics` la citire: STORED / STORED_INCONSISTENT verificat față de coloane și configurație; payload vechi RECOMPUTED_FROM_POINT_COLUMNS din coloanele pe punct sau NOT_RECOVERABLE cu `None`; schemă necunoscută refuzată) | TRECUT (L16, 4 cazuri: totaluri egale cu diagnostice diferite păstrate pe punct și rezoluție după salvare și încărcare; flux cauzal; payload vechi centrat și cauzal, cu cazul contradictoriu și schema necunoscută; pe `1d7c502` 4 eșecuri de comportament) | NU NECESITĂ |
| 31 | AC-36 | HIGH | RESUME parțial poate alătura rezultatul audio vechi metadatelor noi | L16 | L15 | R15, R16, R17, R31 | `phonolab/measure_run.py`, `phonolab/cli.py` | CONFIRMATĂ (rulare pe `1d7c502`: B cu alt PCM sub același ID, reluare numai cu A acceptată; cu alt split, 8 câmpuri de metadate noi scrise peste măsurătoarea și hashul vechi ale lui B, `partition_integrity` curat; reluarea cu B refuzată, baza diferită de cea de la zero; martorii cu PCM identic corecți) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`b7b725f`; `measure_dataset` verifică PCM-ul tuturor rândurilor stocate încă în set, selectate sau nu, înainte de orice scriere; implicit RESUME refuzat; `invalidate_changed` / CLI `--invalidate-changed` arhivează rândul în `invalidated_records` cu identitatea și metadatele vechi, fără hashul nou, și îl elimină înaintea actualizării metadatelor) | TRECUT (L16, 7 cazuri: refuz fără scriere pentru copie a lui A și pentru alt PCM cu alt split; invalidare explicită, apoi reluarea cu B = măsurarea de la zero; martori cu PCM identic, cu și fără alt split = de la zero; CLI; pe `1d7c502` 3 eșecuri de comportament și 2 de interfață) | NU NECESITĂ |
| 32 | DSR-20 | HIGH | Un NPZ cu proprietăți derivate de alt cod poate avea proveniență VERIFIED | L16 | L15 | R6, R16, R17, R31; PAS 8.1, PAS 8.2, PAS 8.4, PAS 8.5, PAS 9.9 | `phonolab/events.py`, `phonolab/stage_d.py` | CONFIRMATĂ (rulare pe `1d7c502`, mecanismul normal al amprentei: copie a arborelui cu numai `apc` din `trajectory.phase_properties` schimbat; amprenta brută identică, NPZ-ul vechi VERIFIED și reutilizat de `stage-d` (suma `apc` −4,7549 față de −2,3775 de la zero); orice NPZ era fără amprenta derivatelor și VERIFIED) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`b7b725f`; `events.FEATURE_PRODUCERS` / `features_producer()` prin `producer_fingerprint` (110 definiții atinse, față de 27 brute); `collect_events` o înregistrează; `eventset_provenance` raportează separat `raw_producer` și `features_producer`, cu FEATURES_PRODUCER_CHANGED / NOT_RECORDED / INVALID_STORED, recolectare din cache-ul brut; `GroupLedger` cheiat și după producătorul derivatelor) | TRECUT (L16, 4 cazuri: mecanismul normal în subproces pe o copie a arborelui, cu recolectare = de la zero și controlul cu codul original; NPZ fără amprentă cu statutul exportat în `summary.json`; amprentă injectată după salvare și redeschidere; registrul grupurilor; pe `1d7c502` 4 eșecuri de comportament) | NU NECESITĂ |
| 33 | DSR-25 | HIGH | Verificarea NPZ nu leagă coloanele și valorile de metadatele declarate | L17 | L15, L16 | R6, R15, R16, R17, R31; PAS 8.1, PAS 8.4, PAS 9.9 | `phonolab/stage_d.py`, `phonolab/context.py`, `phonolab/provenance.py`, `phonolab/cli.py` | CONFIRMATĂ (rulare pe `b7b725f`: `EventSet` cu o valoare, două coloane de aceeași formă, rândurile a două segmente, o stare sau asocierea `meta` schimbate, cu numele și metadatele originale, încărcat VERIFIED și analizat cu `provenance="require"`; `ContextTable` cu o valoare, două coloane, două rânduri sau o stare schimbate, VERIFIED, descriptorii C în analiză) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`56dc93d`; `provenance.content_digest` SHA-256 peste toate tablourile, scris la salvare și verificat la încărcare înaintea interpretării: CONTENT_DIGEST_MISMATCH; verificare structurală la orice încărcare (dimensiuni, indici, perechi unice, stări, subintervale); arhivă fără digest: CONTENT_DIGEST_NOT_RECORDED, nu VERIFIED) | TRECUT (L17, 11 cazuri: 5 modificări `EventSet` și 4 `ContextTable` refuzate, controlul intact VERIFIED; `stage-d` oprit înaintea analizei cu checkpointul neatins; arhive fără digest cu statutul exportat, refuzate în modul `require`, recolectate; pe `b7b725f` 11 eșecuri de comportament) | NU NECESITĂ |
| 34 | EN-10 | HIGH | Importarea rezultatelor permite altă revizie a algoritmului | L17 | L15, L16 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | CONFIRMATĂ (rulare pe `b7b725f`: același corpus, aceeași configurație și versiune 2.6.2, revizie `2.6.1-optimizer-before`, respectiv necunoscută: RESUME refuzat, dar `--inherit-results` a importat 12 rezultate cu scorurile sursei, iar destinația purta revizia curentă fără urma celei sursă) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`56dc93d`; `inherit_compatibility` aplică la import criteriul RESUME (versiune și `algorithm_revision`), verificat înainte de deschiderea jurnalului destinație; refuzul numește ambele identități; importul acceptat înregistrează `inherited_identity`) | TRECUT (L17, 3 cazuri: altă revizie și revizie necunoscută refuzate, destinația necreată, sursa neatinsă, jurnal destinație existent nescris; control cu aceeași revizie importat cu ambele identități; pe `b7b725f` 2 eșecuri de comportament și 1 de interfață) | NU NECESITĂ |
| 35 | EN-34 | MEDIUM | Amprenta setului independent lasă coeficienții din afara blocării | L17 | L15, L16 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | CONFIRMATĂ (rulare pe `b7b725f`: blocarea era `{signature, dataset, external}`; după fixare, coeficientul `weights[0][0]` × 1,5, respectiv primul prag + 0,2, cu același AST și manifest: ambele evaluate sub aceeași blocare, cu 86 de accese la setul final fiecare) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`56dc93d`; `holdout_lock` cu `model_digest` și `decision_rule_digest`; modelul comparat înainte de `load_dataset`: FIXED_MODEL_CHANGED; blocare veche completată din rezultatul independent cu aceeași semnătură sau refuzată: LOCK_WITHOUT_MODEL_IDENTITY) | TRECUT (L17, 4 cazuri: coeficient și prag schimbate refuzate cu 0 accese la setul final; control salvat și reîncărcat fără modificări continuă; blocare dinainte de L17; pe `b7b725f` 2 eșecuri de comportament și 2 de interfață) | NU NECESITĂ |
| 36 | TS-07 | HIGH | Dominanța unei componente în banda proprie împarte puteri evaluate pe intervale diferite | L18 | §2 (L12–L17) | R5, R11, R19 | `phonolab/events.py`, `phonolab/uncertainty.py` | CONFIRMATĂ (rulare pe `56dc93d`: componentă sinusoidală singură în bandă, cu un ton în altă bandă care ține toate cadrele eligibile, pe întreg, jumătate și sfert: `Lb` +0,013 / +3,017 / +6,034 dB față de referința independentă pe suport comun −0,000188 dB; numărătorul pe 968 / 471 / 221 de puncte (mediana), numitorul pe 1000 de cadre eligibile (1/1000); două componente rezolvabile în aceeași bandă deplasate cu 0,05–0,50 dB) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`55cceb2`; `band_dominance`: puterea componentei și energia benzii mediate cu ponderi egale pe aceleași cadre (punct valid ∩ eligibil), fără plafonare la 0 dB; nemăsurabil pentru bandă neseparabilă, sub 3 cadre comune sau energie sub prag; `EVENTS_REVISION` D9-L18, deci cache-urile și `EventSet`-urile vechi nu sunt refolosite; `L−energy` neschimbat) | TRECUT (L18, 10 cazuri: componentă singură pe întreg, jumătate și sfert egală cu referința independentă; valoare peste 0 dB neplafonată; două componente cu cotele 80 % / 20 % recuperate; suport insuficient nemăsurabil; proprietatea D; `L−energy` separat; artefacte dinainte de L18 recolectate; pe `56dc93d` 8 eșecuri de comportament și 2 de interfață) | NU NECESITĂ |
| 37 | AC-01 | HIGH | Pragul determinist este prea mic pentru ferestre cu ponderi negative | L19 | §2 (L12–L17) | R1, R8, R11; PAS 1.2, PAS 1.3, PAS 1.4 | `phonolab/measurement.py` | CONFIRMATĂ (rulare pe `55cceb2`: flat-top N = 512, eroare e = (Δ/2)·sign(w) la DC și (Δ/2)·sign(w·(−1)ⁿ) la Nyquist; coeficientul DFT calculat independent este (Δ/2)Σ|w| = 0,0019644, borna publicată (Δ/2)Σw = 0,0016842, neacoperit; raport 1,1663 în amplitudine (+16,6 %, deficitul vechi 14,3 %) și 1,3603 în putere (+36,0 %, deficit 26,5 %); Hann acoperit cu egalitate; end-to-end coeficient DC 0,0018129 între borne, nemarcat BELOW_FLOOR) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d60deb4`; borna erorii de format a unui coeficient (Δ/2)·Σ|w| din norma L1 a ferestrei efective, atinsă la DC și Nyquist; Hann și Blackman–Harris neschimbate; `MEASUREMENT_REVISION` C9) | TRECUT (L19: flat-top la DC și Nyquist acoperit, martor Hann atins, coeficient între borne marcat BELOW_FLOOR; pe `55cceb2` 3 eșecuri de comportament, 3 controale Hann trecute) | NU NECESITĂ |
| 38 | AC-03 | HIGH | Eticheta de cauză fizică depășește ce identifică grila decodată | L19 | §2 (L12–L17) | PAS 1.3, PAS 1.5, PAS 9.11 | `phonolab/measurement.py`, `phonolab/tracking.py` | CONFIRMATĂ (rulare pe `55cceb2`: aceleași valori decodate din containere PCM16 și float32, fără parametru de proveniență; 123 204 coeficienți cu cauza fizică `format` și BELOW_FLOOR, 1451 numai cu ea, în timp ce `original_format` = NOT_CONFIRMED; digest de cauze identic pentru cele două containere) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d60deb4`; fără certificat, sub borna grilei, cauza de interpretare `format_grid` cu marcajul BELOW_FLOOR păstrat; cauza fizică `format` numai sub `QuantizationCertificate` acceptat: SHA-256 al eșantioanelor, textul atestării, fără prelucrări ulterioare, pas putere a lui 2, eșantioane pe grilă; stările CERTIFIED / NOT_PROVIDED / REJECTED cu motiv; `rejection_summary.interpretation_only`; emitentul nu este verificabil) | TRECUT (L19: grila singură nu este cauză fizică; certificatul face fizici exact aceiași coeficienți, digest egal cu cel vechi; 5 certificate respinse ca absente; clasificarea exportată; pe `55cceb2` 1 eșec de comportament și 7 de interfață) | NU NECESITĂ |
| 39 | INT-06 | HIGH | Pragul pentru energia unei benzi presupune o distribuție uniformă a erorii de format | L19 | §2 (L12–L17) | R5, R11, R26, R27 | `phonolab/surfaces.py`, `phonolab/events.py`, `phonolab/causal.py` | CONFIRMATĂ (rulare pe `55cceb2`: Hann 32 ms, banda 12 cu m/K = 9/257; o eroare admisă |p| ≤ b concentrată în bandă (0,6865·b², peste cota uniformă 0,0700·b²) dădea PRESENT și `band12_db` (1, −41,02 dB), iar aceeași energie dispersată UNMEASURABLE; borna Parseval b²) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d60deb4`, `3f0f39e`; `surfaces.band_floor_energy`: (min(b√(NΣw²), bΣ|w|√C_B) + min(√2P, P√C_B))²/(NΣw²) în unitățile lui `energy_spectrum`, fără ipoteză stocastică; folosită de `_bands` și de coloana de prag a `band_frame_energies`, deci de `Lb`; `EVENTS_REVISION` D9-L19; vederea în flux poartă borna pe eșantion și precizia) | TRECUT (L19: perturbația concentrată și cea dispersată nu sunt PRESENT; controlul pozitiv PRESENT, cu valoarea benzii și `Lb` egale cu L18; borna recalculată independent; efect până la `band_dominance`; cache-ul vechi nerefolosit; flux = offline; pe `55cceb2` 2 eșecuri de comportament și 2 de interfață) | NU NECESITĂ |
| 40 | AC-05 | HIGH | Energia nemăsurabilă devine proprietate PRESENT | L20 | L19 | R5, R27; PAS 9.3 | `phonolab/events.py` | CONFIRMATĂ (rulare pe `3f0f39e`: interval cu cadre, dar fără niciun cadru peste `floor_energy` (tăcere digitală 0,31–0,41 s; clicuri de 1 LSB sub prag 0,43–0,57 s): `energy_db` = −3000,0 dB PRESENT la toate cele 5 rezoluții, 10 relații ale gramaticii cu intrări −3000; intervalul fără cadre NaN UNMEASURABLE; controlul tonului −13,468 dB; intervalul mixt mediat pe cadrele eligibile) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`0e9056d`; `events.interval_energy`: NaN cu motivul NO_FRAMES / DIGITAL_SILENCE / BELOW_FLOOR, transportat în `EventSet.stats`, raportul D, `summary.json` și `energy_unmeasurable.csv`; celelalte `max(…, 1e-300)` primesc numai valori testate; `EVENTS_REVISION` D9-L20) | TRECUT (L20: tăcerea și sub prag UNMEASURABLE cu motivul propriu, fără cadre / cadre tăcute distincte, tonul și intervalul mixt neschimbate, calea D completă până la export, cache-ul vechi nerefolosit; pe `3f0f39e` 3 eșecuri de comportament, 2 de interfață, 2 controale trecute) | NU NECESITĂ |
| 41 | AC-13 | MEDIUM | Localizarea în sursă fixează toleranța la PCM16 | L20 | L19 | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/context.py` | CONFIRMATĂ (rulare pe `3f0f39e`, aceeași configurație de localizare: o diferență de 100 LSB24 primea `exact` la PCM24 și float32; o copie neidentică la poziția declarată (1 LSB16 sau 100 LSB24) era aleasă în locul copiei identice aflate la 700 de eșantioane, iar două poziții plauzibile erau rezolvate tacit spre declarație, în PCM16, PCM24 și float32; la PCM8 toleranța era 1/128 LSB8, 1 LSB8 negăsit) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`0e9056d`; toleranța de 2 unități ale formatului containerului: LSB după biții valizi la PCM, `np.spacing` float32/float64 la float, unitatea mai grosieră dintre sursă și segment; căutare exhaustivă; stările `exact` / `approximate` / `searched` / `searched_approximate`, excluderea `location_ambiguous`; potrivirea și toleranța în proveniență, `verification` comparat; unitatea descrie datele disponibile, nu cuantizarea originală; C4 păstrat, producătorul măsurătorilor neschimbat) | TRECUT (L20: unitatea per format, copia identică aleasă, ambiguitatea semnalată, 100 LSB24 neexact, 1 LSB8 aproximativ, formate mixte, proveniența tabelului C, controlul exact în 4 formate; pe `3f0f39e` 11 eșecuri de comportament, 1 de interfață, 4 controale trecute) | NU NECESITĂ |
| 42 | AC-15 | HIGH | Predicția multirezoluție trunchiază fereastra flat-top | L20 | L19 | R7; PAS 2.5, PAS 4.7, PAS 6.7, PAS 9.11 | `phonolab/events.py` | CONFIRMATĂ (rulare pe `3f0f39e`: flat-top N = 1024, Σw = 220,75, Σ\|w\| = 257,47, componentă modulată numai pe pozițiile negative; față de suma complexă directă pe eșantioanele ferestrei reale, amplitudinea prezisă +7,13 % (+0,598 dB), faza +0,0395 rad (28,5 σ la SNR 60), cazul combinat +0,4045 dB și +0,0753 rad (54 σ); Hann egal cu referința; corespondența traiectoriilor χ² 2804,98 / 3) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`0e9056d`; `_window_shape` cu semn; predicția Σwa/Σw și coeficientul complex Σw·a·e^{iψ}/Σw cu toate ponderile nenule; SD-urile cu \|w\| (raport 1,16634 la flat-top, 1 la Hann); suport semideschis decis pe indicii cadrelor; `EVENTS_REVISION` D9-L20) | TRECUT (L20: amplitudine, fază și coeficient complex egale cu suma directă până la 3·10⁻¹⁷, Hann neschimbat, sensibilitatea stimulului, bornele cu modulul, corespondența traiectoriilor; pe `3f0f39e` 4 eșecuri de comportament, 1 de interfață, 2 controale trecute) | NU NECESITĂ |
| 43 | AC-02 | HIGH | Puterea și avansul de fază se pierd înainte de conversia în Float64 | L21 | §2 (L12–L17) | R1, R17; PAS 1.2, PAS 1.3, PAS 1.4 | `phonolab/measurement.py` | CONFIRMATĂ (rulare pe `43b33c0`, ton 1000 Hz, Hann 32 ms, motor și configurație float32, referință FFT float64 independentă: la câștigul 10⁻²⁶ puterea 0 în toate cadrele (referința 1,6384·10⁻⁴⁸), 0 % puncte valide, `frequency_lag` și `frequency` NaN 100 %; la 10¹⁸ puterea inf și `frequency_lag` 2000 Hz în loc de 1000 Hz; prima operație care pierde informație: pătratul complex64 din `measurement.py:785`, apoi produsul `X·conj(Xp)` din `:802`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d3b04e6`; `Resolution._X64`: coeficienții promovați exact la complex128 înaintea pătratelor, produselor și rapoartelor în `power`, `frequency`, `frequency_lag`, `time_shift`; float64 identic bit cu bit; `MEASUREMENT_REVISION` C10, cache-urile C și D nerefolosite) | TRECUT (L21: puterea, avansul de fază, frecvența și deplasarea la 10⁻²⁶ și 10¹⁸ în borna declarată față de FFT-ul float64; masca egală cu `power > POWER_TINY`; controlul 0,3 și float64 neschimbate; revizia schimbă cheile; pe `43b33c0` 3 eșecuri de comportament, 2 controale trecute) | EV-04 (deschis: numai CPU, dispozitivele reale nemăsurate) |
| 44 | AC-23 | MEDIUM | Configurația Float64 poate folosi un motor Float32 în streaming | L21 | §2 (L12–L17) | R17; PAS 1.6, PAS 2.8 | `phonolab/causal.py`, `phonolab/measurement.py` | CONFIRMATĂ (rulare pe `43b33c0`: offline motorul float32 sub configurația float64 era refuzat; în flux `StreamAnalyzer` îl accepta, cu coeficienți complex64 și borna de precizie float64, eroarea reală de 2,17·10⁷ ori peste borna declarată; tonul de 3·10⁻¹⁰ lângă 0,3: 468 de vârfuri cu float64, 0 cu motorul float32 acceptat; motorul float64 extern identic cu cel implicit) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d3b04e6`; `require_engine_precision`, același mesaj ca offline, în `analyze`, `analyze_interior`, `Resolution` și `StreamAnalyzer.__init__`; refuz la construcție, înainte de primul cadru; motor fără `dtype` refuzat) | TRECUT (L21: ambele nepotriviri refuzate în flux, offline, interior și în `Resolution`, contoarele motorului neschimbate; motoarele compatibile float64 și float32 identice cu cel implicit; stimulul sensibil la precizie; pe `43b33c0` 3 eșecuri de comportament, 3 controale trecute) | EV-04 (deschis: numai CPU, dispozitivele reale nemăsurate) |
| 45 | AC-34 | MEDIUM | Valori finite conduc prin overflow la verdict statistic CONSISTENT | L21 | §2 (L12–L17) | R11, R19, R26 | `phonolab/uncertainty.py` | CONFIRMATĂ (rulare pe `43b33c0`, față de statistica exactă în numere raționale: (1, 2) cu SE 10⁻²⁰⁰ CONSISTENT (w = inf, centrul și statistica NaN), referința UNDERESTIMATED; valori egale, valori repetate și valori la capetele float64 (10³⁰⁸ cu SE 10³⁰⁰) tot CONSISTENT prin NaN; `_verdict(2, 0,7, 10⁻²⁰⁰)` ridica `ZeroDivisionError`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`d3b04e6`; statistica χ² în domeniul logaritmic, valori scalate exact cu o putere a lui 2, ponderi relative la cea mai mică SE; NaN → niciun verdict, niciodată CONSISTENT; semantica SE = 0 păstrată; SE-ul raportat cu `_rms`; α și cuantilele neschimbate) | TRECUT (L21: 11 cazuri egale cu referința exactă fără operații invalide intermediare; SE mici compatibile dau CONSISTENT; invarianța la scară; NaN intermediar → `None`; contractul `test_stage_d4` / `test_stage_d5` păstrat; pe `43b33c0` 16 eșecuri, 3 controale trecute) | NU NECESITĂ |
| 46 | AC-06 | HIGH | Raportul pantelor se formează pe intervale diferite | L22 | §2 (L12–L17) | R3; PAS 3.5, PAS 4.2, PAS 4.5 | `phonolab/events.py` | CONFIRMATĂ (rulare pe `c794c95`: componente fără niciun cadru comun primeau `rsr` = −2,000 (`rsr_se` 0,00439, `lr` NaN); pe intersecție parțială `rsr` 0,503356 = raportul pantelor întregi, față de referința analitică pe porțiunea comună 0,334821; capăt la capăt, două glisandouri disjuncte dădeau caracteristica D `rsr` = −1,48496 PRESENT; prima operație greșită: `pair_relations`, `events.py:754–758`, înaintea intersecției; consumatori: tabelul `EventSet` și `harmonics.co_evolution`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`a875fe1`; `trajectory.common_slope_ratio` în `pair_dynamics`: ambele pante reestimate pe aceleași cadre comune, la același centru, numai cu ambele pante demonstrate, SE cu marginea de covarianță cu abs(ρ) (Cauchy–Schwarz); fără cadre comune nu există `rsr`; `EVENTS_REVISION` D9-L22, `TRAJECTORY_REVISION` D9-L22) | TRECUT (L22: suport gol → NaN; intersecția parțială egală cu raportul analitic; martorul cu intersecție completă neschimbat; termenul de covarianță; audio capăt la capăt; pe `c794c95` 3 eșecuri de comportament, 1 de interfață, martorul trecut) | NU NECESITĂ |
| 47 | AC-20 | MEDIUM | Accelerația amplitudinii pe ancore neregulate folosește un pas greșit | L22 | §2 (L12–L17) | R2; PAS 3.2 | `phonolab/fourier.py` | CONFIRMATĂ (rulare pe `c794c95`: A = 3t² − 2t + 50, referința 2a = 6: grila (0, 1, 3) → 4,5; grila (0, 1, 3, 4, 8) → 4,5 / 9,0 / 3,75; `SpectralEngine.at` pe ancore neregulate → 144 / 288 / 120 în loc de 2a·Σw = 192; grila uniformă corectă; prima operație greșită: `_derivative(velocity)` împărțit la ultimul pas, `fourier.py:409–410`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`a875fe1`; `SpectralTensor._second_derivative`: (v_i − v_{i−1}) / ((t_i − t_{i−2})/2), exact 2a pe orice grilă, identic pe grila uniformă; momentul și unitățile documentate în `property`) | TRECUT (L22: trei grile neregulate, unitatea pe axa fizică, martorul uniform egal cu formula veche, motorul real; pe `c794c95` 5 eșecuri de comportament, martorul trecut) | NU NECESITĂ |
| 48 | AC-22 | MEDIUM | O inflexiune eșantionată exact la zero este omisă | L22 | §2 (L12–L17) | R2; PAS 3.1, PAS 3.6 | `phonolab/tracking.py`, `phonolab/causal.py` | CONFIRMATĂ (rulare pe `c794c95`, ton 1000 Hz, 16 ms, curbura +, 0, − impusă pe ajustările reale: nicio inflexiune offline și în flux; +, − fără zero: 0,2195 s / 0,21956 s; +, 0, +: niciuna; prima operație greșită: `signs[:-1]·signs[1:] < 0`, `tracking.py:531`, `causal.py:566`; consumatori: `frequency_inflections` în rezultatele C stocate, `describe` în flux, `measure_audit`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`a875fe1`; `tracking.first_sign_change`: zerourile exacte sărite, trecerea interpolată între valorile nenule de semn opus, NaN întrerupe; aceeași funcție offline și în flux; identică cu regula veche fără zerouri; `MEASUREMENT_REVISION` C11) | TRECUT (L22: +, 0, − → o inflexiune la 0,2195 s / 0,21956 s; +, 0, + → niciuna; +, − neschimbat; 200 de secvențe fără zerouri egale cu regula veche; pe `c794c95` 2 eșecuri de comportament, 1 de interfață, 4 controale trecute) | NU NECESITĂ |
| 49 | AC-27 | MEDIUM | Valoarea derivatei și momentul exportat aparțin unor ancore diferite | L22 | §2 (L12–L17) | R2, R3, R4; PAS 3.2, PAS 3.6 | `phonolab/trajectory.py` | CONFIRMATĂ (rulare pe `c794c95`, grila asimetrică 0…39, 43, 47: `fs_t` = 0,094 s (mijlocul capetelor), panta 331,43 = f′ la centrul GLS 0,082857 s; referința la 0,094 s: 376,0 (f pătratică), 795,24 (f cubică, exportat 617,88), 56,4 (L, exportat 49,71); după serializarea `EventSet` diferența −44,571 Hz/s; prima operație greșită: `_segment_summary`, `trajectory.py:1007`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`a875fe1`; `gls_fits` / `derivatives` întorc `centre`; `{q}s_t` = centrul fitului; segmentele indexate documentate la centrul fitului lor; `TRAJECTORY_REVISION` D9-L22) | TRECUT (L22: timpul exportat = centrul GLS, f′ și f″ analitice la el la 10⁻⁹ relativ pentru f pătratică, f cubică și L; după `save` / `load`; controlul uniform neschimbat; pe `c794c95` 4 eșecuri de comportament, controlul trecut) | NU NECESITĂ |
| 50 | AC-25 | HIGH | Testul Hausman folosește varianțe incompatibile | L23 | L22 | R2, R3, R11, R26 | `phonolab/trajectory.py` | CONFIRMATĂ (rulare pe `8e2951b`: pe cubica exactă a nivelului, grila 0, 4, …, 20, `Ls` = 169,28 / 1602,8 / 15 938 față de 40 / 310 / 3010 (c₃ = 10⁵ / 10⁶ / 10⁷), cu SE care nu acoperă adevărul; raportul eroare / SE independent de amplitudine; identitatea Var(h − l) = Var(h) − Var(l) are loc numai sub R_w (157,07 față de 160,70 sub R_w′); prima operație greșită: `_stable_derivative`, `trajectory.py:341`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`91d42c7`; `hausman_contrast`: g = w(m+2) − w(m) pe aceleași date albite, max_j g′M_j g, inflația cu χ² al gradului m + 2; jackknife-ul comun pe aceleași ștergeri raportat, nu prag minim (varianta cu prag reintroducea defectul: 15 074 ± 6526 față de 23,3); pragul 2·SD neschimbat; `TRAJECTORY_REVISION` D9-L23) | TRECUT (L23: 20 de cazuri AC-25, contrastul egal cu referința independentă la 10⁻⁸, jackknife-ul egal cu ștergerile explicite, panta exportată = derivata analitică pe 3 grile × 3 amplitudini; pe `8e2951b` 6 eșecuri de comportament, 11 de interfață, 3 controale trecute; efect advers consemnat ca N-6) | EV-03 |
| 51 | AC-26 | HIGH | O pantă măsurabilă dispare dacă un grad încă mai mare nu poate fi ajustat | L23 | L22 | R2, R3, R8; PAS 3.4, PAS 3.6 | `phonolab/trajectory.py` | CONFIRMATĂ (rulare pe `8e2951b`: parabolă pe cinci ferestre independente, gradul 1 respins, gradul 2 adecvat, gradul 3 lipsă → `d1` NaN cu LIMIT_INFORMATION, față de 232 dB/s analitic; prin `component_dynamics` la SNR 30 dB tot NaN; prima operație greșită: `_polynomial_degree`, `trajectory.py:356`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`91d42c7`; comparația nedecidabilă continuă cu gradul următor; LIMIT_INFORMATION numai fără grad ales și cu o comparație nedecidabilă, altfel LIMIT_MODEL; `d{k}_rule`, `d{k}_open` interne) | TRECUT (L23: 5 cazuri; 232 exact, 230,26 ± 2,66 cu zgomot, 227,61 ± 6,71 în lanț; controalele LIMIT_INFORMATION / LIMIT_MODEL; pe `8e2951b` 3 eșecuri de comportament, 2 de interfață) | NU NECESITĂ |
| 52 | AC-32 | MEDIUM | Stabilitatea fiecărui segment indexat își pierde limita de detectabilitate | L23 | L22 | R2, R3, R11; PAS 3.4, PAS 3.7 | `phonolab/trajectory.py` | CONFIRMATĂ (rulare pe `8e2951b`: două segmente cu `stab` = 0 și limite 0,5645 / 99,21 Hz/s, 0,0850 / 14,94 dB/s; se exporta numai `stab`, iar rezumatul păstra limita unui singur segment; `SHAPE_INDEXED` nu accepta `ub`, unitatea „?”; prima operație greșită: `indexed_segment_features`, `trajectory.py:896`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`91d42c7`; `{q}seg<k>_ub` exportat, unitatea pantei din `shape_unit`, statutul IS_UNCERTAINTY; legarea de o toleranță fizică cerută: PARȚIALĂ, niciun consumator D nu o cere) | TRECUT (L23: 3 cazuri; limita și unitatea fiecărui segment, inclusiv după `EventCache` și `EventSet` save / load; pe `8e2951b` 3 eșecuri de comportament) | NU NECESITĂ |
| 53 | AC-11 | MEDIUM | Unitatea derivatei înclinării spectrale pierde octava | L24 | §2 (L12–L17) | R6 | `phonolab/events.py`, `phonolab/trajectory.py` | CONFIRMATĂ (rulare pe `7ad5ea8`: `Ltilt_s` / `Ltilt_seg1_d1` în dB/s, `Ltilt_c` în dB/s^2; `dB/oct` cu dimensiunea lui dB în `grammar.UNITS`; 2 relații generate `gL_s-Ltilt_s`, `gL_c-Ltilt_c`; prima operație greșită: `events.py:187–188`, `trajectory.py:722, 740`, `grammar.py:83`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`386b1af`; `UNITS` cu dimensiunile (s, dB, oct), unitățile `dB/(oct s^n)` pentru rezumate, segmente, `_ub` și rate) | TRECUT (L24: 5 cazuri; unitățile, validatorul refuză înclinare × nivel și acceptă înclinare × înclinare, nicio relație mixtă generată, lanțul audio; pe `7ad5ea8` 5 eșecuri de comportament) | NU NECESITĂ |
| 54 | AC-29 | HIGH | Testul divergenței pentru grup extinde nejustificat formula pentru doi membri | L24 | §2 (L12–L17) | R3, R11, R26; PAS 4.3, PAS 4.5, PAS 6.8 | `phonolab/events.py` | CONFIRMATĂ (rulare pe `7ad5ea8`: factorul 1 + max ρ față de λ_max = 1 + (k − 1)r; varianța reală a contrastului 93,9 față de 30,2 publicată la k = 8, r = 0,6; eroarea de tip I 0,0073 la α = 0,001 (400 000 de realizații: 0,00703, CP 99,9 % [0,00661, 0,00748]); exact la k = 2; prima operație greșită: `events.py:1009`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`386b1af`; `group_inflation` = λ_max al matricei limitelor, demonstrație Perron–Frobenius, folosită pentru frecvență și nivel) | TRECUT (L24: 13 cazuri; limita atinsă, acoperă 40 de covarianțe admisibile la k = 2, 3, 4, 8, `group_relations` = referința, k = 2 neschimbat, tip I 0 / 400 000; pe `7ad5ea8` 3 eșecuri de comportament, 9 de interfață, 1 control trecut) | probă statistică distinctă (fără EV dedicat) |
| 55 | AC-30 | MEDIUM | Corecția Bartlett comprimă întreruperile pe axa temporală | L24 | §2 (L12–L17) | R2, R3, R26; PAS 3.3 | `phonolab/trajectory.py`, `phonolab/events.py` | CONFIRMATĂ (rulare pe `7ad5ea8`: n_B 6,705 / 6,856 / 7,765 față de 8,585 / 9,204 / 9,382 pe goluri de 3 / 20 / 98 de cadre; pe lanțul audio 169 față de 69,07 și 5,61 față de 21,69; prima operație greșită: `trajectory.py:511`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`386b1af`; grila fizică a cadrelor, `hop_s` la toți apelanții, grila uniformă neschimbată) | TRECUT (L24: 6 cazuri; referința prin buclă explicită, perechile per lag, grila uniformă, lanțul audio cu 4 apeluri cu goluri; pe `7ad5ea8` 6 eșecuri de interfață) | NU NECESITĂ |
| 56 | ST-11 | MEDIUM | Ferestre cu eșantioane comune sunt numărate ca independente | L24 | §2 (L12–L17) | R8, R26, R29; PAS 6.8, PAS 7.1, PAS 9.8 | `phonolab/harmonics.py` | CONFIRMATĂ (rulare pe `7ad5ea8`: la 17 / 4 ms pasul 4, 15 ferestre față de 12 disjuncte, `f_se` 0,51078 față de 0,57107, Rayleigh cu 15 faze; prima operație greșită: `harmonics.py:531`) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`386b1af`; `disjoint_step` = plafonul raportului lungimilor în eșantioane; rotunjirea rămasă în alte locuri, neacoperită de ST-11, consemnată în limitele L24) | TRECUT (L24: 4 cazuri; plafonul întreg, tabelul 17/4 ms, SE-urile și Rayleigh pe 12 ferestre, controlul 16/4 ms; pe `7ad5ea8` 1 eșec de comportament, 3 de interfață) | NU NECESITĂ |
| 57 | AC-28 | HIGH | Covarianța per cadru folosește separarea mediană a componentelor | L25 | §2 (L12–L17) | R3, R11, R26; PAS 3.2, PAS 4.5, PAS 6.6, PAS 6.8 | `phonolab/trajectory.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 58 | AC-31 | HIGH | Zgomotul reziduului de fază omite incertitudinea frecvenței și dependențele | L25 | §2 (L12–L17) | R2, R3, R9, R11, R26; PAS 6.8 | `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 59 | DSR-18 | HIGH | Corelația a două binuri sub zgomot alb este folosită ca limită universală | L25 | §2 (L12–L17) | R11, R26; PAS 6.5, PAS 6.6, PAS 6.8, PAS 9.1, PAS 9.11 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 60 | AC-07 | HIGH | Faza relativă a unei perechi nearmonice capătă statut de fază invariantă | L26 | L25 | R9, R30; PAS 4.5 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 61 | AC-40 | HIGH | Testul coerent tratează câștigul ferestrei ca exact la frecvențe incerte | L26 | L25 | R7, R9, R11, R26; PAS 2.5 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 62 | AC-43 | HIGH | Comparația coerentă folosește un coeficient Fourier diferit de cel măsurat | L26 | L25 | R7, R9, R17, R29; PAS 2.5 | `phonolab/events.py`, `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 63 | AC-09 | HIGH | O corespondență poate deveni certă deși un candidat din cluster mai are ipoteze neexaminate | L27 | §2 (L12–L17) | R7; PAS 4.6, PAS 4.8 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 64 | AC-10 | HIGH | Bugetul de corespondențe lasă o buclă exponențială activă | L27 | §2 (L12–L17) | R7; PAS 4.8 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 65 | AC-16 | HIGH | Confirmarea fizică poate proveni din lipsa oricărei măsurători valide | L27 | §2 (L12–L17) | R7; PAS 2.3, PAS 2.4, PAS 2.6, PAS 6.3, PAS 9.11 | `phonolab/crossres.py`, `phonolab/causal.py`, `phonolab/events.py`, `phonolab/surfaces.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 66 | AC-41 | HIGH | Verdictul MIXTURE nu verifică existența a două linii lungi valide | L28 | L27 | R7, R29; PAS 2.4, PAS 2.6 | `phonolab/crossres.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 67 | AC-42 | HIGH | Scurgerea cumulată de la mai multe linii nu este limitată de maximul unei singure linii | L28 | L27 | R7, R11, R26, R29; PAS 1.1, PAS 1.2 | `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-01 |
| 68 | AC-08 | MEDIUM | În modul cauzal întârzierea de grup include întârzierea ferestrei | L29 | §2 (L12–L17) | R9, R30 | `phonolab/events.py`, `phonolab/measurement.py`, `phonolab/tracking.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 69 | AC-17 | HIGH | Markerul temporal al deviației de fază permite citirea viitorului | L29 | §2 (L12–L17) | R9; PAS 1.6, PAS 2.8 | `phonolab/causal.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 70 | AC-19 | HIGH | Reconstrucția cauzală pierde coada nealiniată la hop | L29 | §2 (L12–L17) | R17 | `phonolab/fourier.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 71 | EN-30 | HIGH | Comanda de streaming WAV poate utiliza viitorul semnalului original | L29 | §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/cli.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 72 | AC-21 | MEDIUM | Modul streaming bounded păstrează istoric nemărginit | L30 | L29 | R2, R17; PAS 1.6, PAS 2.8 | `phonolab/causal.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 73 | AC-24 | MEDIUM | Canalele multiple acceptate offline provoacă eroare în streaming | L30 | L29 | R17; PAS 1.6, PAS 2.8 | `phonolab/causal.py`, `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 74 | EN-29 | MEDIUM | O eroare târzie în `push` consumă în tăcere prefixul blocului | L30 | L29 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/recognize.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 75 | DSR-24 | HIGH | Stările de excludere diferă între tabelul de acoperire și relații | L31 | §3 (L18–L30) | R10, R13, R27; PAS 9.3 | `phonolab/coverage.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 76 | ST-10 | HIGH | Absența dovezii armonice este convertită în aperiodicitate | L31 | §3 (L18–L30) | R27, R29; PAS 7.3, PAS 7.6, PAS 9.8 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 77 | DSR-02 | HIGH | λ neidentificabil devine un coeficient exact (ipoteza 2) | L32 | §3 (L18–L30), L31 | R10, R11, R25; PAS 6.1, PAS 6.3, PAS 6.4, PAS 6.9, PAS 9.4, PAS 9.10 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 78 | DSR-17 | HIGH | Efecte de unitate neidentificabile în regresia coeficienților (include ST-07) | L32 | §3 (L18–L30), L31 | R10, R12, R25; PAS 6.4, PAS 9.10 | `phonolab/cancellation.py`, `phonolab/inference.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 79 | ST-04 | HIGH | Separarea înregistrării de vorbitor este declarată și când este imposibilă | L32 | §3 (L18–L30), L31 | R12 | `phonolab/decompose.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 80 | INT-02 | HIGH | O singură unitate poate produce SE finită pentru o mediană între unități | L32 | §3 (L18–L30), L31 | R10, R11, R25, R26; PAS 6.9 | `phonolab/cancellation.py`, `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 81 | DSR-01 | HIGH | Gradient nul al produsului centrat (ipoteza 1) | L33 | §3 (L18–L30), L32 | R10, R11, R26; PAS 6.1, PAS 6.2, PAS 6.3, PAS 6.4, PAS 6.9, PAS 8.7, PAS 9.2 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 82 | DSR-19 | HIGH | Overflow în validarea stabilității și în amprentă | L33 | §3 (L18–L30), L32 | R10, R11; PAS 5.8, PAS 6.1, PAS 6.5, PAS 9.2 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 83 | INT-01 | HIGH | O relație măsurabilă poate fi respinsă ca „constantă” numai din cauza unității numerice | L33 | §3 (L18–L30), L32 | R10, R11, R23, R32; PAS 6.5 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 84 | DSR-08 | HIGH | Confirmarea pierde definiția executabilă (ipoteza 8) | L34 | L31, L32, L33 | R4, R10, R16, R24; PAS 5.2, PAS 5.3, PAS 8.8, PAS 8.10, PAS 9.10, PAS 9.11 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 85 | DSR-12 | HIGH | Inversarea lanțului nu păstrează varianțele codurilor curente | L34 | L31, L32, L33 | R4, R10, R32, R33; PAS 5.4, PAS 5.8 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 86 | DSR-13 | HIGH | Coincidența în discovery elimină ipoteze acustic diferite | L35 | L34 | R10, R11, R24, R33; PAS 5.7, PAS 5.8 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 87 | ST-03 | HIGH | Identitatea atribuită unor proprietăți distincte | L35 | L34 | R10, R24, R33 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 88 | ST-23 | CRITICAL | Calea stabilității native poate declara reproducerea fără test fonetic valid | L36 | §4 (L31–L35), §1 (L01–L11) | R12, R21, R22, R24, R31; PAS 7.11, PAS 8.7, PAS 8.8 | `phonolab/stage_d.py`, `phonolab/decompose.py`, `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 89 | ST-01 | HIGH | Intersecția testelor poate ignora o intrare nedefinită | L36 | §4 (L31–L35), §1 (L01–L11) | R21, R22, R23, R32; PAS 7.11 | `phonolab/inference.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 90 | ST-02 | MEDIUM | Valoarea p exact zero pierde semnificația | L36 | §4 (L31–L35), §1 (L01–L11) | R23 | `phonolab/inference.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 91 | DSR-11 | HIGH | Pseudoreplicare și filtrare înainte de BH la exclusivitatea prezenței (include ST-15) | L37 | L36 | R12, R13, R27, R31; PAS 9.3 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 92 | DSR-16 | MEDIUM | Testele fonemelor rare sunt corectate în două familii | L37 | L36 | R13, R31, R33; PAS 7.9, PAS 9.4 | `phonolab/rare.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 93 | ST-27 | HIGH | Contrastele nule măsurate dispar din familia BH | L37 | L36 | R13, R24, R28; PAS 9.7 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 94 | DSR-15 | MEDIUM | Diagnosticele de discovery includ rândurile held-out | L38 | L37 | R15, R27, R31 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 95 | ST-14 | HIGH | Un fonem exclusiv held-out oprește verificarea tuturor contrastelor | L38 | L37 | R13, R15, R24, R28, R31; PAS 8.8, PAS 9.7 | `phonolab/stage_d.py`, `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 96 | ST-21 | MEDIUM | Raportarea fals-pozitivelor însumează aceleași decizii repetat | L38 | L37 | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/validation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 97 | ST-28 | MEDIUM | Calea complementară pierde judecățile acustice held-out la export | L38 | L37 | R24; PAS 8.8 | `phonolab/stage_d.py`, `phonolab/contrasts.py`, `docs/STADIU-CERINTE-34.md` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 98 | AC-12 | MEDIUM | Corelația cu ranguri raportează 1 pentru două serii constante (include AR-04) | L39 | §4 (L31–L35) | R32 | `phonolab/context.py`, `docs/rezultate-2.1/etapa-C2/analyze_c2.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 99 | ST-05 | HIGH | Scara contrastelor depinde numeric de originea măsurătorii | L39 | §4 (L31–L35) | R11, R13, R24, R28; PAS 9.3, PAS 9.7 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 100 | ST-08 | MEDIUM | Histograma poate raporta suprapunere totală între distribuții disjuncte | L39 | §4 (L31–L35) | R13 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 101 | ST-09 | HIGH | Pseudoreplicare în dovada armonicității pe fonem | L40 | §4 (L31–L35), L37 | R12, R29; PAS 7.4 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 102 | ST-12 | HIGH | O transformare care șterge toate componentele poate îmbunătăți clasificarea fazei | L40 | §4 (L31–L35), L37 | R24, R30; PAS 7.7, PAS 7.8, PAS 8.3 | `phonolab/phase_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 103 | ST-25 | MEDIUM | Un coeficient neinformativ poate produce p semnificativ pentru o medie armonică lipsă | L40 | §4 (L31–L35), L37 | R27, R29; PAS 7.1, PAS 7.6, PAS 9.8 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 104 | EN-09 | HIGH | Rețetele derivate din același audio primesc permutări independente | L41 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 105 | EN-17 | HIGH | Permutările asupra reprezentării învățate folosesc etichetele de două ori | L41 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 106 | EN-20 | MEDIUM | Monitorul pe vorbitori rezervați intră în referința spectrală | L41 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 107 | AR-05 | MEDIUM | Incertitudinea diferenței de scor tratează formulele din același corpus ca replici independente | L41 | §1 (L01–L11), §2 (L12–L17) | R21 | `docs/rezultate-2.1/remediere-2.6.1/paired.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 108 | DSR-03 | HIGH | Rezultate și progres în tranzacții diferite (ipoteza 3) | L42 | §2 (L12–L17), §5 (L36–L41) | R16, R33; PAS 5.5, PAS 5.6, PAS 8.2, PAS 8.9, PAS 9.6 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-06 |
| 109 | DSR-05 | HIGH | Continuarea grupurilor omite frontiera de generare (ipoteza 5) | L42 | §2 (L12–L17), §5 (L36–L41) | R1, R3, R16, R33; PAS 4.3, PAS 5.6, PAS 5.9, PAS 7.10, PAS 8.9, PAS 8.10, PAS 9.6, PAS 9.11 | `phonolab/cli.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 110 | DSR-27 | MEDIUM | Bugetul de grupuri al altei colecții poate modifica o analiză | L42 | §2 (L12–L17), §5 (L36–L41) | R16, R33; PAS 8.1, PAS 8.9 | `phonolab/stage_d.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 111 | DSR-07 | HIGH | Extinderea pool-ului rar invalidează pozițiile vechi (ipoteza 7) | L43 | L42 | R4, R10, R13, R16, R33; PAS 5.5, PAS 5.7, PAS 5.9, PAS 7.10, PAS 8.9, PAS 9.4, PAS 9.6, PAS 9.11 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 112 | DSR-14 | MEDIUM | Inventarele declară acoperire eronată | L43 | L42 | R10, R11, R33 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 113 | DSR-04 | HIGH | Estimările descriptive dispar înainte de export (ipoteza 4) | L44 | L42, L43 | R13, R20, R27; PAS 7.9, PAS 8.10, PAS 9.4 | `phonolab/rare.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 114 | DSR-10 | HIGH | Istoricul nu traversează schimbarea cheii (ipoteza 10) | L44 | L42, L43 | R16, R33; PAS 7.10, PAS 8.6, PAS 9.5 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 115 | DSR-21 | HIGH | Un director de raport poate combina două cercetări | L44 | L42, L43 | R16, R20, R33 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-06 |
| 116 | EN-06 | HIGH | Rescrierea „exactă” schimbă faza prin semnul lui zero | L45 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/simplify.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 117 | EN-07 | MEDIUM | Derivata determinantului este refuzată în puncte unde există | L45 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/ast.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 118 | EN-13 | HIGH | Limita de eroare a exportului fix omite eroarea rescrierii AST | L45 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/export.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 119 | EN-08 | HIGH | O singură valoare în afara domeniului elimină ferestre valide din același lot | L46 | L45 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 120 | EN-31 | MEDIUM | Diferențele de domeniu Float32/64 nu intră în verdictul de abatere numerică | L46 | L45 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 121 | EN-03 | HIGH | Refolosirea memoriei pinned după lansare CUDA parțial eșuată | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/pipeline.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 122 | EN-04 | LOW | A doua implementare a recurenței este inaccesibilă | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/incremental.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 123 | EN-24 | MEDIUM | Reducerea micro-lotului după OOM poate păstra întreaga înregistrare | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 124 | EN-26 | MEDIUM | Verificarea unui PCM rezident pe CUDA încearcă o conversie NumPy implicită | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py`, `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 125 | EN-11 | MEDIUM | Fidelitatea cu praguri calibrate este calculată cu 0,5 | L48 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/distill.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 126 | EN-12 | HIGH | CLI `--target` este incompatibil cu ajustarea clasică | L48 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/cli.py`, `phonolab/optimize.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 127 | EN-14 | MEDIUM | Ponderea `worst_pair` dispare în pasul de ajustare a coeficienților AST | L48 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/optimize.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 128 | EN-19 | MEDIUM | Normalizarea pe masa lotului schimbă obiectivul statistic | L49 | L48 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 129 | INT-04 | LOW | Maximul neted nu garantează că fiecare pereche se îmbunătățește | L49 | L48 | R20 | `docs/REMEDIERE-2.6.1.md`, `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 130 | TS-05 | MEDIUM | Un logit mascat câștigă extrema unui rând valid | L49 | L48 | R19 | `phonolab/end_to_end.py`, `tests/test_gradient_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 131 | EN-15 | HIGH | RESUME al optimizatorului poate combina date și obiective diferite | L50 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 132 | EN-16 | HIGH | RESUME pe CUDA restaurează normalizarea pe CPU | L50 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 133 | EN-18 | HIGH | Două instanțe pot trunchia aceleași fișiere intermediare | L50 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-06 |
| 134 | EN-23 | HIGH | Formulele oprite primesc acoperirea și pașii altor membri | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py`, `docs/REMEDIERE-2.6.2-OPTIMIZATOR.md` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 135 | EN-25 | MEDIUM | Comparația optimizatoarelor numără ca actualizare trecerea dintre epoci | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 136 | EN-32 | HIGH | Întreruperea voluntară a optimizatorului poate primi verdict definitiv | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py`, `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 137 | EN-33 | HIGH | Includerea sau calibrarea unui rezultat elimină starea de optimizare neconcludentă | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 138 | EN-21 | MEDIUM | Bugetul adaptiv poate depăși plafonul solicitat | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 139 | EN-22 | MEDIUM | Sonda colectivă Float32 poate masca o formulă instabilă | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 140 | EN-27 | MEDIUM | L-BFGS ignoră rata configurată, programarea și reducerea după restart | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 141 | EN-28 | HIGH | Antrenarea numai a deciziei eșuează la împărțirea în micro-loturi | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 142 | TS-01 | MEDIUM | Două probe D5 cer rezultate incompatibile cu contractul D11 | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R19, R26, R31 | `tests/test_stage_d5.py`, `phonolab/context.py`, `phonolab/grammar.py` | CONFIRMATĂ (rulare, 2026-12-09) | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 143 | TS-02 | HIGH | Importurile vechi împiedică colectarea modulelor de regresie D2 și D4 | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R19; PAS 4.1, PAS 9.11 | `tests/test_stage_d2.py`, `tests/test_stage_d4.py`, `tests/test_stage_d5.py`, `phonolab/grammar.py` | CONFIRMATĂ (rulare, 2026-12-09) | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 144 | TS-03 | MEDIUM | Probe C cer pragul și interfața dinaintea schimbării de format | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R8, R19 | `tests/test_stage_c_context.py`, `phonolab/measurement.py`, `tests/test_stage_c3.py`, `phonolab/surfaces.py` … | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 145 | TS-04 | MEDIUM | Probele de amestec și întrerupere pot trece după pierderea informației | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R2, R7, R19 | `tests/test_stage_c5.py`, `tests/test_stage_d4.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 146 | AC-38 | HIGH | Verificările sintetice C păstrează un prag absolut depășit de PAS 9 | L54 | §3 (L18–L30), L53 | R11, R19, R26 | `phonolab/measure_audit.py`, `phonolab/surface_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 147 | AC-39 | MEDIUM | Raportul numeric C poate trece cu cazuri nemăsurate sau componente pierdute | L54 | §3 (L18–L30), L53 | R2, R7, R8, R19, R27 | `phonolab/measure_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 148 | ST-13 | MEDIUM | Auditul de calibrare poate accepta o serie fără rezultate | L54 | §3 (L18–L30), L53 | R19, R21 | `phonolab/stage_d_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 149 | AR-01 | MEDIUM | Comparatorul streaming poate raporta zero diferențe după pierderea unor cadre | L55 | §2 (L12–L17), §3 (L18–L30) | R19 | `docs/rezultate-2.1/etapa-C5/streamdiff.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 150 | AR-03 | MEDIUM | Numărătorul de acoperire folosește vârfuri în locul cadrelor | L55 | §2 (L12–L17), §3 (L18–L30) | R7 | `docs/rezultate-2.1/etapa-C5/resolutions.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 151 | AR-08 | LOW | Scenariile cu acoperire nulă primesc o rată numerică de respingere | L55 | §2 (L12–L17), §3 (L18–L30) | R19, R27 | `docs/rezultate-2.1/etapa-C3/sim_report_c3.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 152 | TS-06 | LOW | Raportul benchmarkului de decizie pierde trei diagnostice ale reprezentării | L55 | §2 (L12–L17), §3 (L18–L30) | R12, R19 | `bench/decision_audit.py`, `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 153 | AR-02 | MEDIUM | Calibrarea istorică poate măsura aceeași configurație sub etichete diferite | L56 | §2 (L12–L17) | R11, R19, R26 | `docs/rezultate-2.1/etapa-C5/rho_f.py`, `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 154 | AR-06 | MEDIUM | Lansatoarele de comparație pot termina cu succes după un eșec | L56 | §2 (L12–L17) | R16, R19, R34 | — | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 155 | AR-07 | MEDIUM | Lansatoarele istorice cu multiprocessing nu sunt protejate pentru spawn | L56 | §2 (L12–L17) | aria proprie (B / instrumente; fără cerință R1–34 citată) | `docs/rezultate-2.1/etapa-D4/run_events_d4.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (Windows / spawn) |
| 156 | EN-01 | MEDIUM | `doctor` termină cu succes la verificări numerice eșuate | L56 | §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/doctor.py`, `phonolab/cli.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |

## Manifestări consolidate (nu sunt ID-uri canonice)

Cele 160 de observații inițiale includ patru manifestări reunite cu defectul lor comun. Nu au antet propriu în AUDIT_COMPLET.md, dar fiecare are un rând propriu de regresie în AUDIT_TESTE_PAS_10.md, care trebuie verificat împreună cu defectul canonic.

| Manifestare | Inclusă în | Lot |
|---|---|---|
| ST-15 | DSR-11 | L37 |
| ST-07 | DSR-17 | L32 |
| AR-04 | AC-12 | L39 |
| AC-33 | DSR-22 | L13 |

## Ce nu este defect

Acestea sunt doar urmărite, fără să fie remediate ca defecte:

* **PHYSICAL_LIMITATION**: PL-01 … PL-04. Programul trebuie să păstreze incertitudinea; legăturile sunt AC-03 / INT-06 (PL-02), ST-04 / DSR-17 (PL-03) și AC-17 (PL-04).
* **EXPERIMENTAL_VALIDATION_REQUIRED**: EV-01 … EV-06. Necesită experiment sau hardware real, inclusiv Maxwell SM 5.0 (EV-05) și întreruperi reale de alimentare (EV-06). Nu se închid prin teste sintetice.
* **FUTURE_STAGE**: FS-01 … FS-04 (etapele E, F/G, H/I, J). Etapa E nu începe, iar etapa 7 CUDA rămâne suspendată.

## Verificarea registrului

* ID-urile canonice au fost extrase din antetele `### <ID> · <SEVERITATE> · <titlu>` din AUDIT_COMPLET.md: **156 antete, 156 ID-uri unice**, fără duplicate.
* Pe severitate: CRITICAL 2, HIGH 86, MEDIUM 64, LOW 4, exact ca bilanțul din audit.
* Pe prefix: AC 42, AR 8, DSR 33, EN 34, INT 6, ST 26, TS 7.
* Fiecare ID apare o singură dată în tabelul de mai sus (156 rânduri) și este atribuit exact unui lot. Nu există ID-uri fără lot sau loturi cu ID-uri necanonice.
* Toate cele 156 de ID-uri au rând de oracol în AUDIT_TESTE_PAS_10.md (160 de rânduri: 156 plus cele 4 manifestări).
* Toate ID-urile din AUDIT_REMEDIERI.md sunt acoperite. DSR-33 apare acolo în 1.1 și în 1.3 și a fost atribuit lui L02 (1.1). AC-33, ST-07, ST-15 și AR-04 sunt manifestările consolidate de mai sus.
* Verificarea a fost făcută mecanic, cu aserțiuni care opresc generarea la orice abatere: număr, unicitate, acoperire de loturi și prezență în planul de teste.
* **Reverificat după L23** (2026-12-12), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic. N-6 nu primește ID canonic.
* **Reverificat după L22** (2026-12-12), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L21** (2026-12-12), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L20** (2026-12-12), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L19** (2026-12-12), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L18** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L17** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L16** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L15** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L14** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L13** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56. AC-33 rămâne manifestare a DSR-22 (tabelul manifestărilor), nu ID canonic.
* **Reverificat după L12** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56.
* **Reverificat după L11** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56.
* **Reverificat după L10** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b nu este numărat printre cele 56.
* **Reverificat după L08b** (2026-12-11), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. Rândul L08b din plan nu este numărat printre cele 56; N-5 nu este în tabel.
* **Reverificat după L09** (2026-12-10), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui. N-5 nu este în tabel.
* **Reverificat după L08** (2026-12-10), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui.
* **Reverificat după L07** (2026-12-10), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui.
* **Reverificat după L06** (2026-12-10), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale (ID și severitate) cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri, iar lotul fiecărui rând conține ID-ul lui.
* **Reverificat după L05** (2026-12-10), mecanic: tot **156** de rânduri numerotate 1–156, cu ID-uri unice, egale cu antetele din AUDIT_COMPLET.md; cele 56 de loturi din plan acoperă exact aceleași 156 de ID-uri.
* **Reverificat după L04** (2026-12-10), mecanic: tot **156** de rânduri, cu ID-uri unice, egale cu antetele din AUDIT_COMPLET.md.
* **Reverificat după L03** (2026-12-10), mecanic: tot **156** de rânduri, cu ID-uri unice, egale cu antetele din AUDIT_COMPLET.md. N-1…N-4 și cele 24 de eșecuri C (diagnostic deschis) nu sunt în tabel.
* **Reverificat după L02** (2026-12-09), mecanic: tabelul are tot **156** de rânduri, cu ID-uri unice, egale cu mulțimea antetelor din AUDIT_COMPLET.md. Constatările suplimentare N-1…N-4 nu sunt în tabel și nu schimbă numărătoarea; progresul lor este raportat separat.

## Jurnal

| Data | Lot | Acțiune | Commit | Rezultat |
|---|---|---|---|---|
| 2026-12-09 | — | Organizarea remedierii: registrul celor 156 de ID-uri, 56 de loturi, L01 propus | `e2c4798` | Constatarea DSR-23 reverificată static. Nimic implementat, niciun test rulat. |
| 2026-12-09 | L01 | DSR-23 implementat: split pe componente de identitate fizică, garda pentru split extern în `stage_d.cancellation` | `6dba05e` | Înainte: 6 eșuate / 2 trecute (defect reprodus). După: 8/8 trecute. Regresia D: aceleași 57 trecute / 12 eșuate pe codul vechi și pe cel nou (anterioare L01); testul end-to-end oprit pe ambele după peste 41 min. DSR-32 rămâne deschis. |
| 2026-12-09 | L02 | L02 pregătit: constatările INT-05 și DSR-33 reverificate static, criterii de acceptare | (commitul registrului) | Neautorizat. Nimic implementat. |
| 2026-12-09 | L01 | Analiza celor 12 eșecuri ale regresiei D: bisectare pe `6cdbc53`…`e10e192` (numai cele 12 teste), sonde sintetice, eșantion de stive pentru testul end-to-end | (acest commit) | Cauză confirmată pentru toate 12: 9 probe față de contracte schimbate (L53), #11 probă veche plus validare lipsă (N-2), #1 și #3 defect real de măsurare C introdus la PAS 1 (N-1, în afara celor 156; propunere L28). TS-01 și TS-02 confirmate prin rulare. 2 module necolectabile (63 de teste fără rezultat). Testul end-to-end: cauza duratei necunoscută. Niciun cod sau test modificat. |
| 2026-12-09 | L28 / L31 / L54 | Decizia utilizatorului: urmărirea N-1 (L28), N-2 (L31) și N-3 (L54) aprobată, în afara celor 156 | (acest commit) | Secțiunea „Constatări suplimentare urmărite”, cu criteriu de acceptare pe fiecare; pentru N-1, comportamentul reprodus separat de ipoteza cauzei. Nimic implementat pentru ele. |
| 2026-12-09 | L02 | INT-05 și DSR-33 implementate: `file_sha256` incremental; partiția din manifest verificată înaintea oricărei citiri PCM (`load_dataset(splits=)`, `load_context(splits=)`, `stage_d._selected_sources`, CLI `stage-d`); N-4 remediată | `3070d47` | Înainte: 16 eșuate / 1 trecut pe 3.13, 17 eșuate pe 3.10.20 real (defecte reproduse). După: 17/17 pe 3.13 și **17/17 pe Python 3.10.20 real**. L01: 8/8 pe ambele. Regresia: 163 trecute / 24 eșuate, identic pe codul nou și pe `3762520` (aceleași 24 de teste ale etapei C, anterioare L02, cauză neanalizată). DSR-32 rămâne deschis. |
| 2026-12-10 | L03 | DSR-29 și AR-09 implementate: identitatea observației la ingestie, după localizare, în gărzile API C/D și la îmbinarea C/D; comparator de tabele univoc; scripturile docs C2/C3/D3 | `d232e0b`, `b38bfa6` | Înainte (`3ab41dc`, 3.10.20): 17/17 eșuate, defecte reproduse (9 rânduri în analiză pentru 8 observații; asocieri C2/C3 greșite; tabele disjuncte „identice”). După: 17/17 pe 3.13 și 3.10.20; L01+L02+L03 42/42 pe ambele. Regresie proprie găsită de suita D (`KeyError: 'stop'`) și corectată în `b38bfa6`; după corecție, setul de eșecuri este identic cu baza. |
| 2026-12-10 | L04 | L04 pregătit: DSR-26 reverificat static, criterii de acceptare | `bc39ecf` | Neautorizat. Nimic implementat. |
| 2026-12-10 | L04 | DSR-26 implementat: registrul populației D (excluse cu motiv, duplicate, numărători în afara populației) în tabelul de evenimente, digestul datasetului, cheia checkpoint și proveniență; populația înainte de aliniere pe fonem și unitate în raport și în `population_*.csv` | `bce33a2` | Înainte (`bc39ecf`, 3.10.20): 7/7 eșuate, defect reprodus (acoperire 1/1 pentru 10 eligibile; același digest cu altă listă de excluderi). După: 7/7 pe 3.13 și 3.10.20; L01–L04 49/49 pe ambele. RESUME: reluarea după schimbarea excluderilor = rularea de la zero; reordonarea păstrează rezultatul. Regresia: 79 trecute / 15 eșuate / 2 necolectabile, identic pe cod nou și pe `bc39ecf` (aceleași eșecuri anterioare: 3 C cu diagnostic deschis, 12 D). |
| 2026-12-10 | L05 | L05 pregătit: DSR-32 reverificat static, criterii de acceptare | `4b88eb8` | Neautorizat. Nimic implementat. |
| 2026-12-10 | L05 | DSR-32 implementat: garda de disjuncție (unitate comună, mulțimi identice, componente fizice L01) în `search`, `confirm(discovery=)` și `stage_d.cancellation`, înaintea oricărei ajustări; proveniența împărțirii pe fiecare scor, verificată la refolosire (`confirm` refuză, `search` și registrul D recalculează) | `807df64` | Înainte (`4b88eb8`, 3.10.20): 9 eșuate / 1 trecut (controlul); demonstrația: toate cazurile defecte acceptate, cu ajustări și bootstrapuri held-out, scorurile altei împărțiri refolosite (registrul D: 9/9). După: 10/10 pe 3.13 și 3.10.20, cu zero apeluri de ajustare înaintea refuzului; L01–L05 59/59 pe ambele (L01–L04 49/49). Regresia: 79 / 15 / 2 necolectabile, identic pe cod nou și pe `4b88eb8`, inclusiv mesajele. |
| 2026-12-10 | L06 | L06 pregătit: ST-20 reverificat static, criterii de acceptare | `be32b12` | Neautorizat. Nimic implementat. |
| 2026-12-10 | L06 | ST-20 implementat: o singură regulă de partiție declarată (`resolve_split`: TXT și CSV normalizate, conflict, valoare invalidă) folosită de încărcător și de raportul de vorbitori (`split_declarations`); conflictele listate explicit; totaluri pe persoană și partiție în `speakers-persons.csv` | `6741983` | Înainte (`be32b12`, 3.10.20): 7 eșuate / 1 trecut (numai TXT); demonstrația: partiția numai din CSV ignorată, `validation` / `val` = scurgere falsă, conflictul refuzat de încărcător nesemnalat. După: 8/8 pe 3.13 și 3.10.20; L01–L06 67/67 pe ambele (L01–L05 59/59). Regresia: 154 / 25 / 0 necolectabile, identic pe cod nou și pe `be32b12`, inclusiv mesajele (24 C cu diagnostic deschis; 1 `test_pipeline` din lipsa PyTorch în venv-ul 3.10, trecut pe 3.13 pe ambele). |
| 2026-12-10 | L07 | L07 pregătit: ST-16 și DSR-30 reverificate static, criterii de acceptare | `39bf88e` | Neautorizat. Nimic implementat. |
| 2026-12-10 | L07 | ST-16 și DSR-30 implementate: identitatea statistică pe rând (`ACCOUNT`, `ACCOUNT_BY_ALIAS` cu originea legăturii, `AMBIGUOUS_ALIAS`, `DECLARED_PERSON`, `UNKNOWN`) folosită de auditul datasetului, context și `confirmed_speaker` din D; excluderile D cu motiv; gruparea conservatoare pentru împărțire neschimbată | `ef7a039` | Înainte (`39bf88e`, 3.10.20): 7 eșuate / 3 trecute (controalele de reordonare); demonstrația: B și rândul ambiguu exportate ca `acct-A`, 5 persoane în loc de 6; rândurile aliasului univoc excluse din D; excluderi fără motiv. După: 10/10 pe 3.13 și 3.10.20; L01–L07 77/77 pe ambele (L01–L06 67/67). Amprenta datasetului și grupurile de împărțire identice cu baza. Regresia: 229 / 42 / 2 necolectabile, identic pe cod nou și pe `39bf88e`, inclusiv mesajele (24 C și 5 C3 cu cauză neanalizată, 12 D de la L01, 1 `test_pipeline` din lipsa PyTorch). |
| 2026-12-10 | L08 | L08 pregătit: ST-06, ST-17 și ST-26 reverificate static, criterii de acceptare | `b1e0e35` | Neautorizat. Nimic implementat. |
| 2026-12-10 | L08 | ST-06, ST-17 și ST-26 implementate: numărători pe înregistrare din sume prefixate și coduri comparabile, cu motivul fiecărei înregistrări neverificabile; candidați exacți și la un bit, buget de alinieri cu căutare incompletă raportată; verificare pe ferestre locale cu poziții în ambele înregistrări și control pe pereche; stări pe nivel cu eligibile / comparate / neverificate; PCM și parametrii de amprentare verificați; `dataset-audit --max-alignments` | `9319552`, `ce894f2` | Înainte (`b1e0e35`, 3.10.20): 18 eșuate / 8 trecute (controalele și cazurile deja corecte); demonstrația: auditul oprit de amprenta goală ultima, `INDEPENDENT` în toate cele șase cazuri ST-17, fragmentul comun de 0,3 s negăsit. După: 26/26 pe 3.13 și 3.10.20; L01–L08 103/103 pe ambele. Regresia: 229 trecute / 42 eșuate / 2 erori de colectare, identic pe codul nou și pe bază (set și mesaje); `test_stage_b` și `test_stage_b_fixes` integral trecute. Rezultat negativ consemnat: pe 200 de voci sintetice fără conținut comun, 618–663 de perechi declarate (față de 4) și 159–172 de căutări incomplete; pragurile neschimbate. |
| 2026-12-10 | L09 | L09 pregătit: ST-18 și ST-24 reverificate static, criterii de acceptare | `b5a2e8d` | Neautorizat. Nimic implementat. |
| 2026-12-10 | L08 / N-5 | Clarificarea L08 cerută de utilizator: statutul perechilor false din testul de stres, verdictul final, semnificația celor 0,08 s; N-5 înregistrată ca problemă deschisă | `6ec8858` (caz de regresie), `cad5c2c` | În corpus: 663 de perechi fără stare, scrise „același conținut audio”, `same_pcm` fals, 0 duplicate PCM. La utilizarea anterioară: `content` NOT_INDEPENDENT (21 de înregistrări, 20 de căutări incomplete) cu `pcm` INDEPENDENT → total NOT_INDEPENDENT. 0,08 s = întinderea audio a ferestrei de 24 de coduri, nu durata fragmentului. Copia PCM exactă: `pcm` NOT_INDEPENDENT, dar `content` UNVERIFIED (limită). Pragurile neschimbate. |
| 2026-12-10 | L09 | ST-18 și ST-24 implementate: nume cu sufix sha256 la coliziune; inspecția corpusului existent (nume împărțite, duplicate, WAV lipsă, sha256 diferit) și rescriere din sursă; publicare pe generație cu pregătire, `COMMIT.json`, recuperare idempotentă și carantină; manifest v3 cu sha256; `verify_negatives`; licența CC exactă (familie, versiune, jurisdicție), `missing_license` și `unknown_license` | `6ec8858` | Înainte (`b5a2e8d`, 3.10.20): 16 eșuate / 2 trecute (controalele). După: 18/18 pe 3.13 și 3.10.20; L01–L09 122 trecute + 1 xfailed (N-5) pe ambele. Regresia (5 suite, 3.10.20): 72 trecute / 1 sărit, identic pe cod nou și bază. |
| 2026-12-10 | L10 | L10 pregătit: ST-19 și ST-22 reverificate static, criterii de acceptare | `cad5c2c` | Neautorizat. Nimic implementat. |
| 2026-12-11 | L08b / N-5 | N-5 implementată (autorizare separată, înaintea L10): copia PCM exactă (dovadă) separată de candidatul acustic neconfirmat; `content` găsește numai regiuni confirmate prin PCM; comparat = căutare completă și concludentă; motivele `incomplete_search`, `inconclusive_search`, `unconfirmed_acoustic_candidates`; `audio_across_splits` pe partițiile declarate; concluzie în cuvinte cu metode și populație; Markdown fără „același conținut audio” | `678a367` | Cazul minim: utilizarea anterioară NOT_INDEPENDENT → UNVERIFIED (conținut NOT_INDEPENDENT → UNVERIFIED; PCM, sursă, persoane INDEPENDENT), aceeași pereche ca un candidat; în corpus UNVERIFIED. Înainte (`cad5c2c`, 3.10.20): 16 eșuate / 45 trecute din testele noi și adaptate. După: L01–L09 + L08b + N-5 133 trecute, 0 xfail, pe 3.13 și 3.10.20. Regresia (5 suite, 3.10.20): 72 / 1 sărit, identic cu baza. Stres: aceleași 663 de perechi și 21 de înregistrări (detecția neschimbată); verdictele UNVERIFIED; comparate 99 → 80. Pragurile neschimbate. |
| 2026-12-11 | L08b | Registru: L08b închis (în afara celor 56), N-5 ÎNCHISĂ, verdictul vechi și cel nou pe pereche, metodă și corpus; L10 rămâne pregătit | `9c87a86` | Neautorizat L10. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L10 | ST-19 și ST-22 implementate: eșantioanele citite la rata fiecărei surse (din fișier), motivul ratei nedeterminabile păstrat, modul automat cu poziție și durată verificate, `ambiguous` / `conflicting` fără timpi; intervalul declarat, baza timpului și a poziției în `corpus-links.csv`; indicii TextGrid recunoscuți numai în afara ghilimelelor | `f0c0a86` | Înainte (`678a367`, 3.10.20): 13/13 eșuate; fragmentul repetat verificat la 1 s în loc de 2 s, fără intervale, `a[1]` → `a`. După: 13/13 pe 3.13 și 3.10.20; 1 600 la 16 kHz și 4 410 la 44,1 kHz → 2,0–2,1 s amândouă; L01–L10, L08b și N-5: 146 trecute, 0 xfail, pe 3.13.18 (105 s) și 3.10.20 (124 s). Secundele și milisecundele: coloanele vechi identice. Regresia (5 suite, 3.10.20): 72 / 1 sărit, identic cu baza. |
| 2026-12-11 | L11 | L11 pregătit: EN-05 și INT-03 reverificate static, criterii de acceptare | `2492f51` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L11 | EN-05 și INT-03 implementate: trei fracții finite și pozitive cerute; fiecare partiție cu cel puțin un vorbitor, regula istorică păstrată când TEST era deja nevid; `phonolab/selection.py` cu proveniența valorilor implicite alese pe TEST istoric, selecția ponderii numai pe TRAIN și VAL și setul final înghețat (neevaluat); proveniența marcată în cod și în ETAPA-2 | `30a3611` | Înainte (`f0c0a86`, 3.10.20): 3 vorbitori → 2 / 1 / 0; bucla istorică oprită de TEST inaccesibil. După: 3 vorbitori → 1 / 1 / 1; 4, 5 și 18 vorbitori identici octet cu octet; corpusurile `test_integrity`: numai coloana `split` schimbată (PCM, etichete identice), `insufficient_independent_groups` dispare; selecția se termină fără TEST și nu se schimbă când se înlocuiește numai TEST. L11 21/21; L01–L11, L08b și N-5: 167 trecute, 0 xfail, pe 3.13.18 (114 s) și 3.10.20 (132 s). Regresia (7 suite, 3.10.20): 89 / 1 sărit / 1 eșuat (PyTorch absent), identic cu baza. Valorile implicite neschimbate. |
| 2026-12-11 | L12 | L12 pregătit: AC-04, DSR-28 și DSR-31 reverificate static, criterii de acceptare | `ad8cc9d` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L12 | AC-04, DSR-28 și DSR-31 implementate: domeniul și finitudinea fiecărui câmp numeric `MeasureConfig` verificate înaintea regulii de înăsprire; mod repetat refuzat explicit înainte de colectare (API, CLI) și tabel de evenimente dublat refuzat la încărcare; bugete întregi ≥ 0 și fracții din [0, 1] verificate înainte de evaluări și scrieri, bugetul 0 cu bloc pozitiv | `9ea08cd` | Înainte (`30a3611`, 3.10.20): NaN dezactiva marcajul IF (213 → 0); modul repetat dădea 45/46 de rânduri cu clusterele altui segment la același număr de rânduri; `cancellation(budget=0)` repeta aceeași stare (50 de pași urmăriți). După: refuzuri timpurii fără scrieri; 0 evaluări pentru bugetul 0 și continuare care avansează. L12 20/20 (pe bază: 13 eșuate, 7 trecute; trec numai controalele care nu depind de corecție (limitele valide, configurația normală, două moduri distincte, CLI cu un singur mod, bugetul 0 cu continuare și bugetul 1 prin `analyze`, CLI 0 → 3); `cancellation(budget=0)` și `relation_schedule(block=0)` eșuează prin oprirea urmăririi după 200 de pași cu aceeași stare (33, respectiv 20 de relații rămase, bloc 0), nu prin blocare); L01–L12, L08b și N-5: 187/187 pe Python 3.13.18 (164 s) și pe 3.10.20 (207 s): cele 167 anterioare plus 20 L12. Regresie: C 45 eșuate / 124 trecute / 1 sărit, D 13 eșuate / 57 trecute / 2 erori de colectare, B și audit 66/66 — aceleași mulțimi de eșecuri pe cod nou și bază. |
| 2026-12-11 | L13 | L13 pregătit: DSR-22 (cu AC-33), AC-18 și AC-14 reverificate static, criterii de acceptare | `3a0dfdc` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L13 | DSR-22 (cu AC-33), AC-18 și AC-14 implementate: parser comun al rezoluției și fereastra exactă în cei trei consumatori (perechi armonice, acoperire după durată, perturbații) și în auditul fazei; stările multirezoluție stocate exact pentru orice număr de rezoluții; admisibilitatea internă din ancorele fiecărui segment la rata proprie | `00aaa2e` | Înainte (`9ea08cd`, 3.10.20): `res8.5` și ambele ferestre de 44,1 kHz lipseau din armonice și din acoperire, fără mască în perturbații; 253/277 de vectori de stări greșiți în tăcere (cauzal, 17 rezoluții), `OverflowError` la 18; admisibilitate 5/5 față de 2 și dependentă de ordine în lotul 16/48 kHz. După: toate păstrate și asociate ferestrei lor; 0 vectori diferiți; 2 admisibile, aceeași valoare în ambele ordini. L13 24/24 (pe bază: 23 eșuate, 1 trecut (cu 16 rezoluții, deci 15 poziții, codul vechi era exact); toate eșecurile sunt comportamentale: parser comun absent, perechi `[]` pentru `res8.5` și la 44,1 kHz, chei de acoperire lipsă, mască `None` în perturbații, etichete zecimale necitite în auditul fazei, stare > 15 nerefuzată, `OverflowError` (16 poziții cu starea 8 sau 9 sus, 17 poziții, 18 rezoluții, `measure_dataset`), vectori cauzali diferiți la 17 rezoluții (UNAVAILABLE sus citit (0, …, 0, 8) de 34 de ori), admisibilitate 5 în loc de 2 și dependentă de ordine); L01–L13, L08b și N-5: 211/211 pe Python 3.13.18 și pe 3.10.20 (cele 187 anterioare — L01–L12, L08b și N-5 — plus 24 L13), cu modulele importate din `phonolab-v2/`. Regresie: C 45/124/1 și D 13/57 + 2 erori de colectare, identice cu baza și cu L12; R 66/66. |
| 2026-12-11 | L14 | L14 pregătit: EN-02 reverificat static, criterii de acceptare | `af16fb3` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L14 | EN-02 implementat: nume injective pentru selectorii în Hz (numele neambigue neschimbate), refuzul a doi selectori distincți cu același nume, versiunea identității terminalelor în jurnal, jurnale vechi reluate compatibil sau refuzate explicit la coliziune, ambiguitatea raportată la rejucare și moștenire | `427656d` | Înainte (`00aaa2e`, 3.10.20): 1000,4999 și 1000,5001 Hz deveneau un singur terminal `hz1000.5`; `sub(A, B)` = 0 în loc de 2400, supraviețuitorul depindea de ordine; jurnalul cu coliziune se relua în tăcere. După: două terminale, valorile evaluării separate în ambele ordini; același bin FFT dă valori egale cu identități distincte; jurnalele vechi neambigue își păstrează rezultatele, cel cu coliziune este refuzat și raportat. L14 10/10 (pe bază: 9 eșuate, 1 trecut (reîncărcarea configurației, neafectată de coliziune); 7 eșecuri sunt comportamentale: nume identice `hz1000.5` pentru 1000,4999 și 1000,5001 Hz; domeniu cu un singur selector în ambele ordini (supraviețuitorul este ultimul); formula primește o singură intrare în loc de două în ambele ordini; un singur nume în cazul aceluiași bin FFT; jurnalul cu coliziune este reluat (ieșire 0 în loc de 2). Celelalte 2 sunt de interfață: testele jurnalului nou și ale jurnalului vechi neambiguu se opresc la cheia `terminal_identity`, absentă pe bază, înainte de verificările de comportament); L01–L13, L08b și N-5: **221/221 pe Python 3.13.18 și pe 3.10.20 (cele 211 anterioare — L01–L13, L08b și N-5 — plus 10 L14), cu modulele importate din `phonolab-v2/`**. Regresie: R 162 trecute + 2 omise, identic cu baza (3.10.20: 107 + 4 omise); C 45/124/1 și D 13/57 + 2 erori de colectare, identice cu baza și cu L13. |
| 2026-12-11 | L15 | L15 pregătit: DSR-06, AC-37 și DSR-09 reverificate static, criterii de acceptare | `eca333f` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L15 | DSR-06, AC-37 și DSR-09 implementate: compatibilitatea configurației complete C/D în `stage_d`; producătorii măsurătorilor brute și ai derivatelor înregistrați în baza C, RESUME și citire refuzate pentru alt producător; revizia pe fiecare intrare de cache, înregistrarea numărată pe revizie, originea intrărilor vechi; aceeași regulă de acceptare pentru EventSet și C, cu eticheta păstrată | `1d7c502` | Înainte (`427656d`): tabelele C cu altă fereastră sau alt hop intrau VERIFIED în rezultatul combinat; producătorul B cu aceeași versiune relua baza și regenera derivatele în tăcere; prima scriere B într-o bază A ieșea COMPATIBLE_ASSUMED, iar C asumat era exclus cu `--accept-assumed-cache`. După: excluse cu motivul; refuzat înainte de orice scriere, citirea numai la cerere explicită etichetată; VERIFIED ca într-o bază goală, aceeași decizie pentru EventSet și C. L15 12/12 (pe bază: 12/12 eșuate, 9 de comportament, 3 de interfață); L01–L14, L08b și N-5: **233/233 pe Python 3.13.18 și pe 3.10.20 (cele 221 anterioare — L01–L14, L08b și N-5 — plus 12 L15), cu modulele importate din `phonolab-v2/`**. Regresie: C 45/124/1 și D 13/57 + 2 erori de colectare, identice cu baza și cu L14. |
| 2026-12-11 | L16 | L16 pregătit: AC-35, AC-36 și DSR-20 reverificate static, criterii de acceptare | `ec5ab21` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L16 | AC-35, AC-36 și DSR-20 implementate: diagnosticul multirezoluție și eticheta cauzală în payload-ul versionat, statut explicit la citirea unui payload vechi; RESUME refuzat pentru orice rând stocat cu PCM schimbat, invalidare explicită arhivată; producătorul derivatelor înregistrat și comparat separat de cel brut în EventSet și în registrul grupurilor | `b7b725f` | Înainte (`1d7c502`): P și Q (21 = 21 puncte marcate) păstrau numărători diferite de puncte nerezolvate (0 și 2), dar pierdeau la încărcare numărul de puncte ambigue, distribuția pe rezoluții și marcajul cauzal (formulare corectată în L17); reluarea numai cu A scria 8 câmpuri noi peste măsurătoarea veche a lui B; un NPZ cu `apc` de alt cod era VERIFIED și reutilizat. După: diagnosticul STORED, egal cu cel dinainte de salvare; refuz fără scriere sau invalidare explicită, reluarea = de la zero; FEATURES_PRODUCER_CHANGED și recolectare = de la zero. L16 15/15 (pe bază: 13 eșuate, 11 de comportament și 2 de interfață; 2 martori trecuți); L01–L15, L08b și N-5: **248/248 pe Python 3.13.18 și pe 3.10.20 (cele 233 anterioare — L01–L15, L08b și N-5 — plus 15 L16), cu modulele importate din `phonolab-v2/`**. Regresie: C 45/124/1 și D 13/57 + 2 erori de colectare, identice cu baza și cu L15. |
| 2026-12-11 | L17 | L17 pregătit: DSR-25, EN-10 și EN-34 reverificate static, criterii de acceptare | `61bed82` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L17 | DSR-25, EN-10 și EN-34 implementate: digestul conținutului în arhivele `EventSet` și `ContextTable`, verificat la încărcare înaintea analizei, cu verificare structurală și statut explicit pentru arhivele fără digest; criteriul RESUME aplicat la importul rezultatelor, cu identitatea ambelor jurnale înregistrată; identitatea modelului și a regulii de decizie în blocarea setului independent, verificată înaintea citirii lui. Corectată formularea AC-35 din L16 | `56dc93d` | Înainte (`b7b725f`): arhive cu o valoare, coloane, rânduri, stări sau asocierea segmentelor schimbate erau VERIFIED și analizate; importul din altă revizie sau din una necunoscută aducea 12 rezultate; un coeficient sau un prag schimbat după fixare era evaluat sub aceeași blocare (86 de accese la setul final). După: CONTENT_DIGEST_MISMATCH la încărcare, `stage-d` oprit înaintea analizei; import refuzat, destinația necreată; refuz cu 0 accese. L17 18/18 (pe bază: 18 eșuate, 15 de comportament și 3 de interfață); L01–L16, L08b și N-5: **266/266 pe Python 3.13.18 și pe 3.10.20 (cele 248 anterioare — L01–L16, L08b și N-5 — plus 18 L17), cu modulele importate din `phonolab-v2/`**. Regresie: C 45/124/1 și D 13/57 + 2 erori de colectare, identice cu baza și cu L16; motorul 101/1 omis pe ambii arbori. |
| 2026-12-11 | L18 | L18 pregătit: TS-07 reverificat static, criterii de acceptare | `f5a053d` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-11 | L18 | TS-07 implementat: dominanța în bandă `Lb` măsurată ca raport între puterea componentei și energia benzii ei, mediate cu ponderi egale pe același suport (cadrele cu punct valid care sunt și eligibile), fără plafonare la 0 dB, cu stare nemăsurabilă pentru suport insuficient; revizia evenimentelor D9-L18, deci valorile vechi nu sunt refolosite; `L−energy` neschimbat | `55cceb2` | Înainte (`56dc93d`): componenta singură în bandă dădea +0,013 / +3,017 / +6,034 dB pentru ocupare întreagă / jumătate / sfert (referința pe suport comun −0,000188 dB), iar două componente în aceeași bandă erau deplasate cu 0,05–0,50 dB. După: −0,00004 dB în toate cele trei cazuri; cotele 80 % / 20 % recuperate; un `EventSet` și un cache scrise înainte primesc REVISION_CHANGED și sunt recolectate integral (12 valori `Lb` schimbate, max 0,286 dB). L18 10/10 (pe bază: 10 eșuate, 8 de comportament și 2 de interfață); L01–L17, L08b și N-5: **276/276 pe Python 3.13.18 și pe 3.10.20 (cele 266 anterioare — L01–L17, L08b și N-5 — plus 10 L18), cu modulele importate din `phonolab-v2/`**. Regresie: C 45 eșuate / 124 trecute / 1 omis, D 13 eșuate / 57 trecute + 2 erori de colectare, aceeași listă pe codul nou și pe bază și ca în L17 (preexistente, diagnostic deschis); suitele motorului 101 trecute / 1 omis pe ambii arbori. |
| 2026-12-11 | L19 | L19 pregătit: AC-01, AC-03 și INT-06 reverificate static, criterii de acceptare | `01aa9b4` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-12 | L19 | AC-01, AC-03 și INT-06 implementate: borna erorii de format din norma L1 a ferestrei efective; cauza fizică de cuantizare numai sub certificat legat de eșantioane, altfel cauza de interpretare `format_grid` cu marcajul prudent păstrat; pragul energiei pe bandă din borna deterministă a erorii admise în locul cotei uniforme, propagat în `Lb`; revizii C9 și D9-L19; corecția vederii în flux | `d60deb4`, `3f0f39e` | Înainte (`55cceb2`): coeficientul flat-top atingea (Δ/2)Σ|w|, cu 16,6 % peste borna publicată; grila decodată era cauză fizică pentru 123 204 coeficienți cu formatul NOT_CONFIRMED; o eroare admisă concentrată în bandă dădea PRESENT (−41,02 dB). După: borna acoperă coeficientul (raport 1,0), `format_grid` fără certificat și `format` cu certificat (digest egal cu cel vechi), banda UNMEASURABLE, controlul pozitiv identic. L19 21/21 (pe bază: 15 eșuate, 6 de comportament și 9 de interfață); L01–L18, L08b și N-5: 297/297 (276 anterioare + 21 L19) pe Python 3.13.18 și pe 3.10.20, pe `3f0f39e`, cu importurile verificate din arborele `phonolab-v2`. O primă rulare completă, pornită pe `d60deb4`, a dat pe 3.13 un eșec L04 (`test_resume_after_changing_only_the_exclusions_equals_a_run_from_scratch`, PRODUCER_CHANGED): `causal.py` face parte din închiderea modulelor de măsurare din amprenta producătorului de evenimente și a fost modificat (corecția `3f0f39e`) în timpul acelui test; garda de proveniență a refuzat corect setul. Testul trece izolat pe `3f0f39e`, iar suita a fost reluată integral pe arborele neschimbat. Regresie: C 45/124/1 și D 13/57 + 2 erori de colectare, liste identice cu baza și cu L18; R 101/1. |
| 2026-12-12 | L20 | L20 pregătit: AC-05, AC-13 și AC-15 reverificate static, criterii de acceptare | `30dba57` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-12 | L20 | AC-05, AC-13 și AC-15 implementate: energia unui interval fără cadru eligibil este NaN cu motivul NO_FRAMES / DIGITAL_SILENCE / BELOW_FLOOR, transportat până la `EventSet`, raport și export; toleranța de localizare în unitatea formatului containerului (LSB după biții valizi, spațierea float), cu căutare exhaustivă, stări exacte și aproximative și excluderea `location_ambiguous`, starea comparată în proveniența tabelului C; predicția multirezoluție cu ponderile ferestrei cu semn și coeficientul complex, bornele cu modulul ponderilor, suport semideschis; revizia D9-L20 (C9 și C4 neschimbate) | `0e9056d` | Înainte (`3f0f39e`): tăcerea cu cadre −3000 dB PRESENT și 10 relații pe ea; 100 LSB24 `exact`, copia neidentică declarată aleasă înaintea celei identice, ambiguitatea rezolvată tacit, 1 LSB8 negăsit; predicția flat-top +7,13 % în amplitudine și +0,0395 rad în fază față de suma directă. După: NaN UNMEASURABLE cu motiv până la export; copia identică `searched`, `location_ambiguous`, `approximate` / negăsit după unitatea formatului; predicția egală cu suma directă (≤ 3·10⁻¹⁷), Hann neschimbat. L20 30/30 (pe bază: 22 eșuate, 18 de comportament și 4 de interfață, 8 controale trecute); L01–L19, L08b și N-5: 327/327 (297 anterioare + 30 L20) pe Python 3.13.18 și pe 3.10.20, pe `0e9056d`, worktree neschimbat pe toată durata. Regresie: C 45/124/1 și D 13/57 + 2 erori de colectare, liste identice cu baza și cu L19; R 101/1; aliniere 9/9, energie 3 trecute + 4 eșecuri preexistente, corespondența multirezoluție atinsă de un singur test, eșuat și pe bază. Cache-ul de evenimente vechi nerefolosit; măsurătorile C refolosite (C4, producător neschimbat). |
| 2026-12-12 | L21 | L21 pregătit: AC-02, AC-23 și AC-34 reverificate static, criterii de acceptare | `43b33c0` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-12 | — | Diagnosticul celor 45 de eșecuri C, 13 eșecuri D și 2 erori de colectare: bisectare C pe 18 revizii (`27b3a19`…`0e9056d`), sonde sintetice punctuale, cronometrarea testului D end-to-end | `db47a9e` | C: 31 introduse la PAS 1, 14 la PAS 2, niciunul de un lot L; grupuri C-1…C-7 (N-1/AC-42 în L28, AC-17 în L29, probe vechi TS-03/TS-04 în L53, AC-38/AC-39 în L54), 4 teste și 3 subpuncte cu diagnostic deschis. D: cele 12 reconfirmate; al 13-lea, `test_orchestrator_end_to_end_on_synthetic_events`, se oprește la garda D9 a ferestrei (probă veche, TS-01, L53). Colectare: 63 de funcții / 64 de cazuri blocate (`extend_chains`, `triplet_relations`). Niciun cod sau test modificat. Etapele C și D rămân neaprobate. |
| 2026-12-12 | L21 | AC-02, AC-23 și AC-34 implementate: produsele coeficienților (puterea, avansul de fază, frecvența reasignată, deplasarea în timp) pe coeficienții promovați exact la complex128; garda comună `require_engine_precision` în `analyze`, `analyze_interior`, `Resolution` și `StreamAnalyzer`; verdictul χ² în domeniul logaritmic, cu scalare exactă, fără NaN intermediar (NaN → fără verdict); revizia C10 | `d3b04e6` | Înainte (`43b33c0`): la câștigul 10⁻²⁶ puterea float32 era 0 (0 % puncte valide), la 10¹⁸ inf și avansul de fază 2000 Hz în loc de 1000 Hz (prima pierdere: pătratul complex64, `measurement.py:785`); fluxul accepta un motor float32 sub configurația float64 (eroare de 2,17·10⁷ ori peste borna declarată); (1, 2) cu SE 10⁻²⁰⁰ dădea CONSISTENT prin NaN. După: puterea și avansul în borna declarată față de FFT-ul float64, float64 identic bit cu bit; nepotrivirea refuzată la construcție, înainte de primul cadru, motorul compatibil identic cu referința; cele 11 cazuri egale cu referința exactă în numere raționale, controlul SE mici compatibile CONSISTENT. L21 30/30 (pe bază: 22 eșuate, 19 de comportament și 3 de interfață, 8 controale trecute); L01–L20, L08b și N-5: 357/357 (327 anterioare + 30 L21) pe Python 3.13.18 și pe 3.10.20, pe `d3b04e6`, worktree neschimbat. Regresie față de `0e9056d`, același interpret: C 45/124/1 și D 13/57 + 2 erori de colectare, liste și mesaje identice; R 101/1. Produsele float32 sunt atinse numai de L21; C, D și R folosesc float64. Cache-uri: măsurătorile C și evenimentele scrise sub C9 nerefolosite, `EventSet`-urile C9 refuzate. Testul D end-to-end cronometrat izolat: ~1 h 32 min pe `43b33c0` și pe PAS 9, aceeași oprire D9. EV-04 deschis. |
| 2026-12-12 | L22 | L22 pregătit: AC-06, AC-20, AC-22 și AC-27 reverificate static, criterii de acceptare | `c794c95` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-12 | L22 | AC-06, AC-20, AC-22 și AC-27 implementate: `rsr` numai pe cadrele comune ale perechii (`common_slope_ratio`, cu marginea de covarianță); accelerația amplitudinii ca a doua diferență divizată pe ancorele reale; `first_sign_change` sare zerourile exacte, offline și în flux; momentul exportat al derivatei = centrul fitului GLS; reviziile C11 / D9-L22 | `a875fe1`, `00addae` | Înainte (`c794c95`): 17 eșuate / 7 trecute din 24 (14 de comportament, 2 de interfață, 1 de revizie). După: 24/24; L01–L22, L08b și N-5 381/381 (pe `00addae`, după adaptarea testului de revizie L21, care fixa „C10”) pe 3.13.18 și pe 3.10.20. Regresia C/D/R: C 45 / D 13 + 2 erori de colectare / R 0 eșecuri, liste și linii E identice cu baza. Cache-urile C, de evenimente și D nerefolosite, `EventSet` vechi refuzat (REVISION_CHANGED). Etapele C și D rămân neaprobate; EV-04 deschis. |
| 2026-12-12 | L23 | L23 pregătit: AC-25, AC-26 și AC-32 reverificate static, criterii de acceptare | `8e2951b` | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
| 2026-12-12 | L23 | AC-25, AC-26 și AC-32 implementate: contrastul Hausman din vectorii de ponderi sub aceeași covarianță (max pe covarianțele admisibile, inflația gradului m + 2, jackknife comun raportat); comparația nedecidabilă continuă cu gradul următor; `seg<k>_ub` exportat cu unitatea pantei; revizia D9-L23; clarificarea D4 L22 (28/13 din 41 = invocarea fără auditul de fază; 29/13 din 42 = plus auditul de fază, trecut) | `91d42c7` | Înainte (`8e2951b`): L23 26 eșuate / 3 trecute din 29 (12 de comportament, 13 de interfață, 1 de revizie). După: 29/29; L01–L23, L08b și N-5 410/410 pe 3.13.18 și pe 3.10.20. Regresia C/D/R: C 45 / D 13 + 2 erori de colectare / R 0 eșecuri, liste și linii E identice cu baza; C și R nu ating codul schimbat. Cache-uri: măsurătorile C și evenimentele refolosite (producător neschimbat), `EventSet` vechi refuzat (REVISION_CHANGED), registrul grupurilor reexaminat. Rezultat negativ: în copia D4, subestimările trec de la 18 la 92 (rezumatul pantei pe vibrato alternează între segmente; N-6, neremediată). Etapele C și D rămân neaprobate; EV-04 deschis. |
| 2026-12-12 | L24 | L24 pregătit: AC-11, AC-29, AC-30 și ST-11 reverificate static, criterii de acceptare | (acest commit) | Neautorizat. Nimic implementat. Etapele C și D rămân neaprobate. |
