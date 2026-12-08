# PAS 9 — Remedierea defectelor găsite la verificarea independentă a pașilor 1–8

(textul exact primit)

Continuăm de la commit "d07fc6a", după implementarea pașilor 1–8.

În urma verificării independente a celor 22 de module Python modificate, au fost identificate următoarele defecte și implementări incomplete.

Remediază toate punctele de mai jos, fără să refaci inutil funcționalitățile deja implementate corect.

1. Incertitudinea numitorilor — grammar.py

Funcția "combine()" utilizează încă:

return known[i] + known[j] if groups[i] == groups[j] else np.hypot(known[i], known[j])

Aceasta presupune independența erorilor pentru intrările din grupuri diferite, deși provin din aceleași eșantioane audio.

Aplică modelul covarianței efective și verificării numitorilor, inclusiv pentru "reldiff", "distratio" și orice alt operator cu numitor compus.

Dacă dependența nu poate fi determinată, utilizează limita conservatoare justificată matematic.

2. Eliminarea rezultatelor exact egale cu zero — grammar.py

Criteriul "NUMERICALLY_ILL_CONDITIONED" utilizează:

rounding >= np.abs(value)

Acesta poate elimina rezultate exact egale cu zero.

Separă explicit:

- Egalitatea matematică exactă.
- Anularea numerică instabilă.
- Incertitudinea acustică nedeterminată.
- Diferența nedistinctă statistic de zero.

Nu elimina automat rezultatele zero. Acestea pot reprezenta tocmai relațiile matematice pe care le cercetăm.

3. Confundarea absenței cu nemăsurabilitatea — rare.py

Funcția "contrast()" utilizează:

present[a].mean() - present[b].mean()

Masca booleană confundă ABSENT, UNMEASURABLE și EXCLUDED.

Păstrează și transmite prin întregul flux cele patru stări distincte:

- PRESENT;
- ABSENT;
- UNMEASURABLE;
- EXCLUDED.

Corectează numitorii statisticilor de prezență și propagarea stărilor prin relațiile matematice.

O proprietate nemăsurabilă nu trebuie considerată absentă fizic.

Verifică toate funcțiile consumatoare, inclusiv cercetarea exclusivității și a claselor rivale.

4. Cercetarea fonemelor foarte rare — stage_d.py și rare.py

Pragul de șase unități este justificat pentru semnificația statistică a testului semnelor, dar nu trebuie să împiedice cercetarea exploratorie.

Separă eligibilitatea pentru:

- Cercetare matematică.
- Estimare descriptivă.
- Testare statistică.
- Confirmare finală.

Permite cercetarea proprietăților cu mai puțin de șase unități, păstrând verdictul de dovezi insuficiente.

Permite cercetarea proprietăților caracterizate prin absența lor la fonemul țintă.

Nu exclude proprietățile numai pentru că nu sunt prezente în minimum șase unități ale acelui fonem.

Nu exclude structural familiile "power" și "lin". Când coeficienții nu sunt identificabili, păstrează starea corespunzătoare, fără estimări artificiale.

Nu relaxa criteriile finale de confirmare.

5. Amestecarea istoricului fonemelor — stage_d.py

"RelationLedger.history()" citește istoricul tuturor înregistrărilor din fișierul SQLite, inclusiv al altor etichete.

În "_rare_history()" acest istoric poate fi atribuit incorect fonemului curent.

Separă explicit:

- Eticheta fonemului.
- Tipul cercetării.
- Identitatea cercetării.
- Revizia codului.
- Identitatea selecției statistice.

Păstrează istoricul reviziilor anterioare fără contaminare între foneme.

Verifică și faptul că istoricul declarat append-only nu suprascrie înregistrările anterioare.

6. RESUME după întreruperea unei continuări — stage_d.py

"RelationLedger.target()" utilizează:

base = max(budget, cursor, pending_target)
return base + advance

Dacă există 6.000 de relații evaluate, se solicită încă 6.000 și rularea este întreruptă, reluarea aceleiași comenzi poate modifica ținta de la 12.000 la 18.000.

Implementează diferențierea dintre:

- Reluarea unei cercetări întrerupte.
- Continuarea unei cercetări finalizate.
- Solicitarea unui buget nou.

Reluarea unei operațiuni întrerupte trebuie să fie idempotentă.

Aplică mecanismul tuturor registrelor: relații, lanțuri, familii leneșe, grupuri multicomponentă și cercetarea fonemelor rare.

Verifică salvarea coerentă a cursorului, țintei, rezultatelor și stării operațiunii.

7. Complementaritatea — contrasts.py

În "verify_cover()", acoperirea comună și cea mai bună proprietate individuală sunt evaluate pe mulțimi diferite de perechi și cu familii diferite de teste statistice.

Corectează comparația astfel încât ambele rezultate să utilizeze:

- Același univers de perechi.
- Aceleași unități.
- Aceleași condiții de eligibilitate.
- Aceeași corecție pentru testări multiple.
- Aceleași criterii statistice.

Păstrează separat reproducerea perechilor selectate anterior și evaluarea câștigului complementar.

Nu selecta proprietăți noi folosind datele held-out.

8. Periodicitatea și golurile traiectoriilor — harmonics.py

"subinterval_table()" poate considera componentele măsurabile într-un subinterval fără să demonstreze existența unui suport temporal comun suficient.

Verifică și remediază:

- Golurile interne ale traiectoriilor.
- Componentele observate succesiv în același subinterval.
- Intersecția temporală reală.
- Incertitudinea frecvențelor, amplitudinilor și fazelor.
- Corelația dintre ferestrele suprapuse și dintre componente.

Nu declara periodicitate simultană pe baza unor măsurători nesimultane.

Păstrează intervalele UNKNOWN și nu inventa informație prin interpolare.

9. Proveniența și reutilizarea dataseturilor — stage_d.py, context.py, provenance.py și cli.py

Verificarea:

events_producer().startswith(str(stats["producer"]))

poate accepta inclusiv o amprentă goală.

Corectează verificarea amprentelor în toate modulele:

- Format și lungime obligatorii.
- Compararea exactă conform schemei de amprentare.
- Refuzarea amprentelor goale sau invalide.
- Separarea provenienței verificate de compatibilitatea presupusă pentru cache-urile vechi.

CLI poate reutiliza un EventSet anterior când utilizatorul indică alt dataset, dacă restul configurației coincide.

Verifică identitatea efectivă a datasetului solicitat, inclusiv fișierele PCM, segmentele, etichetele, metadatele și partițiile.

Nu reutiliza rezultate incompatibile.

Păstrează rezultatele demonstrabil compatibile pentru a evita recalculările inutile.

10. Reevaluarea relațiilor cu coeficienți — stage_d.py

La calcularea contraexemplelor pe unitățile reținute, apelul "evaluate()" transmite lambda, dar nu transmite medianele ajustate ale relațiilor "interaction".

Astfel, contraexemplele pot fi calculate pe o expresie diferită de cea cercetată inițial.

Transmite definiția matematică completă și toți coeficienții estimați, inclusiv incertitudinile lor.

Verifică toate apelurile "evaluate()" din întregul proiect, inclusiv:

- Discovery.
- Held-out.
- Contraexemple.
- Auditul coeficienților.
- Perturbări.
- Cercetarea fonemelor rare.
- Checkpoint și RESUME.

Nu permite modificarea implicită a formulei prin omiterea parametrilor săi.

11. Verificarea finală statică a integrării

După aceste corecții, verifică static toate funcțiile afectate și consumatorii lor.

Reverifică toate cerințele originale și rapoartele PAS-1 până la PAS-8.

În special, asigură-te că:

- Separarea calității locale de ambiguitatea multirezoluție este păstrată în întregul flux.
- Nicio măsurătoare validă nu este eliminată numai din cauza ambiguității identității fizice.
- Formatul audio dedus din eșantioane nu este prezentat drept format original confirmat atunci când există interpretări multiple.
- Existența zgomotului nu este considerată automat dovadă a unui dither independent.
- Toate mecanismele de incertitudine utilizează configurația efectivă.
- Toate familiile matematice proprii etapei D sunt accesibile cercetării progresive.
- Nicio funcționalitate obligatorie nu rămâne izolată sau inaccesibilă prin fluxul principal.

Actualizează registrul celor 34 de cerințe fără să declari implementările validate experimental înaintea testării.

Instrucțiuni obligatorii

Acesta este PASUL 9, exclusiv pentru implementare și verificare statică.

- NU scrii teste.
- NU rulezi teste.
- NU rulezi audituri executabile.
- NU rulezi benchmark-uri.
- NU rulezi TRAIN, VALIDATION sau TEST.
- NU refaci inutil pașii 1–8.
- NU începi etapa E.
- NU continui etapa 7 CUDA.

Salvează raportul în "docs/pasi/PAS-9.md", enumeră modificările și publică noul commit pe GitHub.

Vechiul pas 9, dedicat testării finale, devine PASUL 10 și va include verificarea tuturor modificărilor din pașii 1–9, inclusiv regresiile pentru toate defectele enumerate aici.

NU APROB ÎNCĂ ETAPELE C ȘI D.

Oprește-te după implementare și așteaptă instrucțiunea pentru PASUL 10.

---

## Raport de implementare (PAS 9)

Pasul 9 a fost **exclusiv implementare și verificare statică**. Nu am scris și nu am rulat teste, audituri executabile, benchmark-uri, TRAIN, VALIDATION sau TEST. Nu am început etapa E și nu am continuat etapa 7 CUDA. Pașii 1–8 nu au fost refăcuți: am modificat numai funcțiile defecte și consumatorii lor.

### 1. Covarianța efectivă a numitorilor compuși (`grammar.py`)

* `evaluate` → `combine(i, j)`: un numitor compus (`x_1 + x_0` în `reldiff`, `x_1 − x_0` în `distratio`) are SE-ul `sqrt(s_i² + s_j² + 2 ρ_ij s_i s_j)`.
* `ρ_ij` este limita din `input_correlation`. Când dependența nu este cunoscută sau ambele intrări vin din aceeași componentă, se folosește ρ = 1, limita conservatoare.
* Înainte, numitorii compuși erau propagați ca și cum intrările ar fi fost independente. Docstring-ul modulului (D11) descrie regula.

### 2. Stările valorilor apropiate de zero (`grammar.py`)

* `VALUE_STATES` are cinci stări:
  * DISTINCT_FROM_ZERO;
  * EXACT_ZERO: egalitate matematică exactă pe intrările stocate (`_exact_zero`);
  * NUMERICAL_CANCELLATION: limita rotunjirii atinge valoarea;
  * NOT_DISTINGUISHABLE_FROM_ZERO: `|v| ≤ 2 se`;
  * UNCERTAINTY_UNDETERMINED: SE-ul lipsește.
* Codul fiecărui rând este în `extra["value_state"]`, iar numărătorile apar în `value_states`.
* **Niciun rând nu este eliminat** pentru că este apropiat de zero. Limita de rotunjire `γ_8 Σ|g_i x_i|` se *adaugă* la SE, iar cazurile în care domină sunt numărate (`ROUNDING_DOMINATES_MEASUREMENT_ERROR`). Înainte, rândurile dominate de rotunjire erau eliminate.

### 3. Cele patru stări PRESENT / ABSENT / UNMEASURABLE / EXCLUDED pe tot fluxul

* `grammar.Columns(window, states)` transportă codurile din `surfaces` (`put`, `subset`, `update`, `__reduce__`).
* `column_states`: un vechi fallback boolean dă PRESENT / UNMEASURABLE, niciodată ABSENT.
* `relation_states`: precedența EXCLUDED > ABSENT > UNMEASURABLE pentru rândurile care nu sunt PRESENT. `evaluate` întoarce `extra["state"]`, inclusiv pe ramura lanțurilor.
* `stage_d.py`: `_columns`, coloanele agregate, `contrast_columns` (`columns.subset`), coloanele acustice și `_LazyColumns` păstrează stările.
* Numitorii prezenței folosesc numai rândurile decise:
  * `rare.contrast`: prezența este PRESENT / (PRESENT + ABSENT), iar rândurile nedecise sunt numărate în `units_undecided`;
  * `stage_d.presence_exclusivity`: dovada = PRESENT | ABSENT;
  * `contrasts.exclusivity`: măsurabil = decis și neexclus; noi câmpuri `presence`, `presence_other`, `rival_presence`, `unmeasurable_rows`, `basis`;
  * `coverage._rates`: `presence_rate_decided`.
* Consumatorii verificați: exclusivitatea, clasele rivale, calea rară și acoperirea.

### 4. Niveluri pentru clasele rare (`rare.py`, `stage_d._rare_path`, `_rare_relations`)

* `TIERS = RESEARCH / DESCRIPTIVE / STATISTICAL / FINAL_CONFIRMATION`; `RARE_REVISION = "R2"`.
* Sub `RARE_MIN_UNITS`, eticheta nu este eliminată. Este scanată descriptiv, cu verdictul INSUFFICIENT_EVIDENCE.
* Statusuri noi:
  * pentru candidați: NO_COMPARABLE_UNITS;
  * pentru etichete: NO_COMPARED_UNITS, NO_PROPERTY_IN_SCOPE, SCANNED, SCANNED_DESCRIPTIVE_ONLY.
* Proprietățile caracterizate prin absență sunt admise:
  * admiterea se face prin `units_with_presence` ≥ 1 pe unitățile comparate, din oricare parte;
  * `contrast` primește `extra["state"]`, nu doar prezența.
* `power` / `lin` nu mai sunt excluse structural. Gramatica eageră include toți operatorii, iar coeficienții sunt ajustați (`_rare_coefficients`). Când datele nu îi identifică, statusul este COEFFICIENT_NOT_IDENTIFIABLE.
* Confirmarea finală **nu este relaxată**: pragurile STATISTICAL / FINAL_CONFIRMATION sunt neschimbate.

### 5. Istoric append-only pe etichetă / tip / identitate / revizie / selecție (`stage_d.RelationLedger`)

* Tabelul nou este `history_v2 (scope, kind, search_id, revision, search, name, item)`, cu cheia primară `(scope, kind, search_id, name)` și tabelul `searches`. Scrierea folosește numai `INSERT OR IGNORE`, deci nimic nu este suprascris.
* Identitatea căutării (`search_id`) cuprinde scope-ul (etichetă), tipul, identitatea selecției și revizia.
* Vechiul tabel `history` este citit filtrat pe scope-ul extras din `code = "revision|scope"` și este marcat `legacy`.
* Consumatori:
  * `_rare_history`: `record_history` / `history(exclude=)`;
  * `cancellation`: `held_identity` / `discovery_identity`, în `confirmed["history"]["search_identity"]`;
  * `selection_history`: păstrează `search_id`, `revision`, `legacy`.

### 6. Ținte idempotente: reluare / continuare / buget nou

* `RelationLedger.plan / begin / finish` are modurile RESUME_INTERRUPTED, ALREADY_COMPLETED, CONTINUE_COMPLETED, NEW_BUDGET, AT_CURSOR și NEW_REQUEST_OVER_INTERRUPTED.
* Cererea este `[budget, advance, request_id]`.
* Cheile de stare sunt `{prefix}pending`, `{prefix}last`, `{prefix}cursor`. Vechiul `{prefix}pending_target` este citit ca o țintă întreruptă cu o cerere necunoscută.
* `target` rămâne un wrapper peste `plan`.
* Se aplică la:
  * relații (`analyze` → `report["search_operations"]`);
  * lanțuri (`_chain_search`);
  * familii leneșe (`_lazy_search`);
  * grupuri (`events.GroupLedger.plan/begin/finish`, tabelul `operations`; folosit în `collect_events`, în statisticile `group_target` / `group_operation`);
  * calea rară (relații, lanțuri și proprietăți cu prefixul `prop_`).
* CLI: `--search-request` (identificatorul cererii) și `--rare-property-budget`. `ANALYSIS_DEFAULTS["rare_property_budget"] = 20000`.

### 7. `contrasts.verify_cover`

* `_common_pair_tests` aplică același univers, aceleași unități, același BH și aceleași criterii reuniunii și celei mai bune proprietăți individuale. Pentru fiecare pas există `separated_alone_common_universe`.
* Reproducerea (`reproduction`) este separată de complementaritate (`complementarity`).
* Pe held-out nu se face nicio selecție: proprietățile și ordinea vin din TRAIN.
* Cheile vechi (`pairs_replicated`, `best_single_step_held_out`, `complementary_gain_held_out`, `status`) sunt păstrate pentru consumatori.

### 8. `harmonics.subinterval_table`

* Suportul temporal comun este intersecția cadrelor componentelor acoperite.
* `n_common` este numărul de ferestre independente comune (`COMMON_MIN_WINDOWS = 1`). Fără suport comun, rezultatul este NaN / UNKNOWN cu motivul `no_common_support`. Nu se face nicio interpolare.
* Câmpul nou `common` este în `SUBINTERVAL_FIELDS`. `_segment_subintervals` refuză un layout greșit.
* `sieve_members(..., correlated=True)`: valorile din aceeași fereastră au erori corelate, deci toleranța se adună liniar, `2(se + m·sg)`. Se folosește în `subinterval_table` și `_sieve_state`.
* Docstring-ul spune că sita pe segment nu este o afirmație de simultaneitate.
* `FEATURES_REVISION` devine `…+S12`.

### 9. Amprente și identitatea datasetului

* `provenance.valid_fingerprint` acceptă numai 64 de cifre hex mici. `compare_fingerprint` face o comparație exactă, cu rezultatele VERIFIED / CHANGED / INVALID_STORED / NOT_RECORDED. O valoare goală sau trunchiată nu mai este niciodată un prefix acceptat.
* `check_producer`:
  * scrie în tabelul `producer_v2` (`recorded_status`, `entries_at_record`);
  * dă VERIFIED numai dacă cache-ul era gol la înregistrare, altfel COMPATIBLE_ASSUMED;
  * tratează un rând PAS 8 ca COMPATIBLE_ASSUMED;
  * întoarce codul complet.
* `context.verify_provenance` și `stage_d.eventset_provenance` folosesc `compare_fingerprint` (PRODUCER_CHANGED / PRODUCER_INVALID_STORED / PRODUCER_NOT_RECORDED) și `valid_fingerprint` pe hash-urile PCM. Statusul final este COMPATIBLE_ASSUMED dacă producătorul nu este VERIFIED. Proveniența verificată rămâne separată de compatibilitatea presupusă.
* Datasetul:
  * `stage_d._dataset_digest` / `dataset_identity` calculează digestul surselor, segmentelor, diviziunilor și `max_sources`;
  * EventSet-ul păstrează `dataset_digest`, `splits`, `max_sources`, `producer_check`;
  * o nepotrivire dă DATASET_DIGEST_MISMATCH.
* CLI (`cli.py`):
  * `--dataset` încarcă corpusul și verifică identitatea: `report["dataset_check"]` = NOT_CHECKED / VERIFIED / DATASET_DIFFERS / COLLECTED_FROM_DATASET;
  * `--accept-assumed-cache` → `provenance="require_or_assumed"`. Fără el, `require` refuză intrările COMPATIBLE_ASSUMED.

### 10. Orice `evaluate()` primește definiția, coeficienții și SE-urile lor

* `grammar.COEFFICIENT_OPS`, `coefficient_arguments`, `evaluate_fitted` și `CoefficientsMissing` (ValueError).
* `_check_coefficients` refuză un `lambda` / `lambda_se` / `medians` / `medians_se` diferit de cel stocat în relație.
* `extra["coefficients_used"]` spune sursa: GIVEN / FIXED_1 / FIXED_0.
* Apelanți modificați:
  * `cancellation.confirm` și contraexemplele din `stage_d.cancellation` folosesc `evaluate_fitted`;
  * wrapper-ul `cancellation.evaluate` ia `lambda` din relație;
  * `uncertainty`: interaction primește medianele realizării. power / lin sunt raportate ca `COEFFICIENT_NOT_IDENTIFIABLE_IN_PERTURBATION` în `relations.not_evaluated` și nu mai sunt evaluate cu λ implicit.
* Verificat cu `grep "evaluate("`: singurul apel direct rămas din D (`cancellation.py:222`) primește `lam`, `medians` și SE-urile lor. Apelurile `evaluate` din `ast.py` / `end_to_end.py` sunt alte funcții.

### 11. Verificarea statică finală și reverificarea pașilor 1–8

* **Defect găsit și remediat: zgomotul era tratat automat ca dither independent.**
  * Problema: în `measurement.Resolution._floors`, masca `dithered` (condiția Widrow pe zgomotul observat) anula limita deterministă `bound_fixed`.
  * Acum limita `(Δ/2)Σw` se păstrează întotdeauna. Condiția este doar raportată (`dither_condition_observed`, `DITHER_STATUS = NOT_PROVEN`, fără efect). `dithered` a rămas ca alias documentat.
  * Consecință: frame-urile cu zgomot în PCM nu mai au un `artifact_floor` mai mic. Criteriul revine la varianta strictă, nu este relaxat.
  * `MEASUREMENT_REVISION` C7 → **C8**, `EVENTS_REVISION` D8 → **D9**. Cheile cache-urilor C și D se schimbă, iar măsurătorile trebuie refăcute.
* **Formatul dedus din eșantioane**:
  * `measurement.FORMAT_INTERPRETATION` are `basis = DECODED_SAMPLE_GRID` și `original_format = NOT_CONFIRMED`;
  * `Resolution.format_interpretation` și `measure_run` (`measure-report.json["sample_format"]`) îl raportează;
  * docstring-urile `frame_format` și `context.pcm_identity` precizează că un grid este compatibil cu mai multe formate originale și că `encoding` este containerul fișierului citit.
* Calitatea locală este separată de ambiguitatea multirezoluție: `events.py:317` folosește `local_valid(flags)`, nu `confirmed_mask`. Același lucru se vede în comentariile C7 din `tracking.py` / `crossres.py`.
* Nicio măsurătoare validă nu este eliminată numai pentru ambiguitatea de identitate: `surfaces.py:102` raportează UNRESOLVED / AMBIGUOUS ca dovadă.
* Configurația efectivă: fereastra efectivă circulă prin `Columns(window=…)` și `events.entry_window` (`events.py:1031, 1588, 1646, 1776`).
* Familiile D sunt accesibile:
  * `lazy_families` și `NOT_GENERATED` sunt raportate (`stage_d.py:1918`, `grammar.py:342`);
  * calea rară include acum power / lin / interaction.
* Nimic izolat: numele noi au consumatori, de exemplu `dataset_identity` → CLI, `evaluate_fitted` → stage_d / cancellation / uncertainty, `FORMAT_INTERPRETATION` / `DITHER_STATUS` → measure_run, `GroupLedger.plan` → `collect_events`, `compare_fingerprint` → context / stage_d / provenance.
* Registrul celor 34 de cerințe este actualizat (`docs/STADIU-CERINTE-34.md`, „Starea după pasul 9”), fără afirmații de validare experimentală.

### Verificare statică

* `py_compile`: OK pe cele 14 fișiere modificate.
* `pyflakes`: fără mesaje pe cele 14 fișiere. Importurile nefolosite apărute în `stage_d` (CoefficientsMissing, relation_states, cancellation.evaluate) au fost eliminate.
* Import: toate cele 60 de module `phonolab` (fără `__main__`) se importă fără erori.
* Scanarea AST a parametrilor nefolosiți nu găsește nimic nou. În fișierele modificate rămân doar cei doi parametri dinainte: `cancellation.judge(p_in)` și `context.robust(beta)`.
* `grep`: apelurile `evaluate(`, cheile de stare ale registrelor, consumatorii `dithered` (niciunul în afara `measurement.py`) și referințele la C7 / D8 din `tests/` (doar `test_stage_d5.py` importă `MEASUREMENT_REVISION` dinamic).
* Am citit `tests/test_stage_d5.py` (liniile 403–435) fără să-l rulez. Semantica registrului este compatibilă: `pending_target` vechi, `searches == 3`, `target(10) == cursor + 30`.

### Fișiere modificate

`phonolab/grammar.py`, `phonolab/cancellation.py`, `phonolab/uncertainty.py`, `phonolab/rare.py`, `phonolab/stage_d.py`, `phonolab/contrasts.py`, `phonolab/coverage.py`, `phonolab/harmonics.py`, `phonolab/events.py`, `phonolab/provenance.py`, `phonolab/context.py`, `phonolab/measurement.py`, `phonolab/measure_run.py`, `phonolab/cli.py`, `docs/pasi/PAS-9.md`, `docs/STADIU-CERINTE-34.md`.

### Limitări și consecințe

* **Nimic nu este validat experimental.** Testele din `tests/` nu au fost actualizate și nu au fost rulate. Unele așteptări ale lor se pot schimba:
  * `dithered` nu mai reduce pragul;
  * clasele rare sub 6 unități apar acum ca INSUFFICIENT_EVIDENCE;
  * `verify_cover` are câmpuri noi.
  Toate acestea vor fi verificate în PASUL 10.
* Cache-urile de măsurare C7 și cache-urile de evenimente D8 nu mai sunt folosite. Revizia nouă schimbă cheile, deci este nevoie de o nouă măsurare.
* Cache-urile existente înainte de înregistrarea producătorului rămân COMPATIBLE_ASSUMED. `stage-d` le acceptă numai cu `--accept-assumed-cache`, iar statusul apare în raport.
* `--search-request`: același identificator reia o țintă întreruptă sau recunoaște o țintă încheiată (ALREADY_COMPLETED). Un identificator nou cu buget nou deschide o operație nouă (NEW_BUDGET / CONTINUE_COMPLETED).
* `STAGE_D_REVISION` rămâne intenționat D10. Este cheia fișierului de registru, iar păstrarea ei asigură continuitatea istoricului. Fazele sunt invalidate prin amprentele codului.
* Covarianța din `combine` folosește limita `input_correlation`. Când aceasta lipsește, se aplică ρ = 1, conservator, care poate supraestima SE-ul.
* Etapele C și D **nu sunt aprobate**. Mă opresc aici și aștept instrucțiunea pentru PASUL 10.
