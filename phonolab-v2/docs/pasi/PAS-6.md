# PAS 6 — Incertitudinea și stabilitatea matematică

Continuăm de la commit "34496d6".

Mai întâi corectează defectul rămas din pasul 5: în "events.py", aproximativ liniile 1673–1690, emiterea proprietăților grupurilor este indentată greșit în afara buclei "for ranks, _ in chosen_groups" și în interiorul condiției registrului persistent. Astfel, numai ultimul grup este emis, iar fără registru nu sunt emise proprietățile grupurilor. Mută emiterea în bucla corespunzătoare și verifică static integrarea.

Finalizează apoi cerințele 11, 25 și 26:

1. Corectează "grammar.stability()": erorile standard NaN, infinite sau nedeterminate nu trebuie să producă verdictul MEASURABLE.
2. Verifică incertitudinea efectivă pe fiecare rând, nu numai existența coloanei SE.
3. Separă relațiile exploratorii cu incertitudine necunoscută de relațiile acustic fiabile.
4. Propagă incertitudinea coeficientului lambda, a duratei, a coeficienților estimați și a intrărilor dependente.
5. Verifică toate numitoarele, domeniile logaritmilor, singularitățile și condiționarea numerică.
6. Remediază modelul "RHO_F = 0.10", care subestimează erorile pentru Hann, inclusiv cazul raportat de 11,6 ori.
7. Folosește configurația efectivă a ferestrei, nu DEFAULT_WINDOW, pentru calcularea corelațiilor.
8. Tratează dependențele dintre componente, rezoluții, moduri de analiză și descriptori derivați din aceleași eșantioane.
9. Completează incertitudinea familiilor rămase, inclusiv descriptorii agregați C. Unde nu poate fi determinată, păstrează explicit starea necunoscută și justificarea matematică.

Aplică aceste reguli inclusiv proprietăților, grupurilor, traiectoriilor și operatorilor noi din pașii 1–5.

Nu utiliza epsilon arbitrar sau independență nejustificată pentru a obține rezultate favorabile.

EXCLUSIV IMPLEMENTARE. Nu scrii și nu rulezi teste, audituri, benchmark-uri sau TRAIN. Salvează raportul în "docs/pasi/PAS-6.md", publică modificările și oprește-te.

---

## Raport și verificare (statică, fără teste)

Fișiere modificate: `phonolab/events.py`, `phonolab/grammar.py`, `phonolab/trajectory.py`,
`phonolab/cancellation.py`, `phonolab/stage_d.py`, `phonolab/uncertainty.py`, `phonolab/resolution_study.py`.
Revizii: `TRAJECTORY_REVISION` = `D9`, `FEATURES_REVISION` = `D8+D9+S10` (trăsăturile se recalculează din
punctele stocate; cache-ul de măsurare rămâne valid).

### 0. Defectul rămas din pasul 5 (events.py, `segment_features`)
Emiterea proprietăților grupurilor stătea în afara buclei `for ranks, _ in chosen_groups` și în interiorul
condiției registrului. A fost mutată în buclă, după calculul sau reutilizarea grupului. `set_cursor`
rămâne după buclă, condiționat de registru.
- Fiecare grup examinat este emis, cu registru sau fără.
- Verificat prin citirea blocului: `name = "~".join(...)` și emiterea sunt la nivelul corpului buclei.

### 1. `grammar.stability()`: SE NaN / infinit / nedeterminat nu mai dă MEASURABLE
Verdictul se dă pe rânduri. SE-ul rândului = SE-ul de măsurare + contribuția coeficienților.
- Orice rând cu SE infinit dă `UNMEASURABLE`, cu motiv.
- Unele rânduri nedeterminate dau `UNCERTAINTY_PARTIAL`. Fiabilitatea pe rândurile cunoscute se raportează
  separat, ca exploratorie.
- Niciun rând cunoscut dă `UNCERTAINTY_UNDETERMINED`.
- Un coeficient estimat fără SE dă `UNCERTAINTY_UNDETERMINED`.
- `MEASURABLE` apare doar când toate rândurile au SE finit și varianța de măsurare este sub varianța totală.
- Lanțurile au starea `BOUNDED`.
- `nanmean` a fost eliminat (ignora tacit rândurile NaN).

### 2. Incertitudinea efectivă pe fiecare rând
- `_se_column` invalidează pe rând SE-urile care nu sunt PRESENT, sunt NaN sau negative.
- `stability` numără `se_rows_known`, `se_rows_infinite` și `se_rows_undetermined`.
- `extreme_audit` verifică SE-ul rândului, nu existența coloanei.
- Perturbarea din `uncertainty.py` cere SE finit pe toate rândurile.

### 3. Relațiile exploratorii, separate de cele acustic fiabile
- `grammar.acoustic_class()` întoarce una dintre clasele `ACOUSTICALLY_RELIABLE`,
  `EXPLORATORY_UNCERTAINTY_UNKNOWN`, `UNMEASURABLE`, `INSUFFICIENT`.
- `discover` atașează `acoustic_class` fiecărei relații.
- `select` pune pe fiecare cale relațiile fiabile înaintea celor exploratorii; o relație exploratorie nu ia
  locul uneia fiabile. Lipsa clasei nu înseamnă „fiabil”.
- Rezumatele separă clasele: `by_status_discovery_by_acoustic_class` (stage_d) și
  `by_status_held_out_by_acoustic_class` (confirm).
- `reliability_split` raportează clasa pe held-out și clasa din discovery.

### 4. Propagarea coeficienților, a duratei și a intrărilor dependente
- **λ**: `fit_lambda_se` întoarce λ, SE-ul OLS al pantei efectelor de unitate (unitățile sunt unități de
  eșantionare independente) și `fitted`. Când λ nu este estimat, valoarea fixă 1 este exactă.
- **Medianele** interacțiunii: `median_se`, independent de distribuție, prin intervalul statisticilor de
  ordine cu efectul de design al clusterelor de unități. Fără densitate și fără bandwidth;
  `deff >= 1`, fără câștig de precizie nejustificat.
- Gradienții coeficienților sunt propagați pe rând și adunați **liniar** la eroarea de măsurare, pentru că
  sunt estimați pe aceleași date.
- În `stability`, doar variația gradientului între rânduri contează, `|g − ḡ|·se_c`, deoarece o deplasare
  comună nu schimbă ponderile varianței.
- `evaluate(..., lam_se, medians_se, duration_se)`:
  - fără `duration_se`, durata este marcată explicit `DEFINITIONAL` (intervalul etichetat, exact în
    eșantioane; eroarea de aliniere ține de etichete);
  - cu `duration_se`, durata este propagată și verificată ca numitor.
- **Intrări dependente**: `input_correlation` nu mai întoarce niciodată „independent”. Corelația de
  fereastră se calculează pentru componente din același mod. În toate celelalte cazuri bound-ul este |ρ| = 1:
  - moduri de analiză diferite ale acelorași eșantioane;
  - benzi, cantități de segment, corespondențe, descriptori agregați;
  - fereastră necunoscută;
  - frecvență nemăsurată.
- În `group_series`, la `Ltilt`, erorile de nivel și de frecvență ale aceleiași componente se adună liniar,
  nu în cuadratură.

### 5. Numitori, domenii log, singularități, condiționare
- **Durata**: `DURATION_NOT_POSITIVE` pentru `per_duration` / `abs_per_duration`; cu SE, durata este
  verificată și ca numitor.
- **Condiționarea**: `NUMERICALLY_ILL_CONDITIONED`.
  - Limita erorii de rotunjire este `γ₈ Σ|gᵢxᵢ|`, cu `u = eps/2` pentru float64 și cel mult 8 operații per
    operator; nu este un epsilon arbitrar.
  - Rândul este refuzat când limita atinge SE-ul de măsurare sau, fără SE, valoarea însăși (nicio cifră
    corectă).
- **Ltilt**: numitorul `sxx` trebuie distins de zero (anvergura în octave > 2·SD-ul capetelor), cu ponderi
  finite și pozitive.
- Rămân în vigoare verificările numitorilor (|d| ≤ 2 SE) și ale domeniilor log (> 2 SE) din D5, precum și
  `sr` (|g1| > 2 SD).

### 6. `RHO_F = 0.10` înlocuit
Constanta este eliminată (trajectory.py, resolution_study.py).
- **Familia admisibilă**: corelația erorii de frecvență este familia convexă
  `R(ρ) = (1−ρ)R_w' + ρR_w`, ρ ∈ [0, 1] (`correlation_family`).
- **Cazul cel mai defavorabil**: varianța oricărui estimator liniar este afină în ρ, deci maximul e la un
  capăt. Se raportează maximul peste `{R_w', R_w}`, exact, fără valoare calibrată. Asta acoperă Hann, unde
  0,10 subestima de până la 3,2×.
- **GLS**:
  - covarianța de lucru este `D R_w D`, pozitiv definită, fără exploatarea lobului negativ;
  - varianța sandwich se calculează sub fiecare model;
  - chi² se calculează față de cea mai mare varianță reziduală prezisă, `tr((I−H)M_k)`.
- **Cazul de 11,6×** (selecția cadrelor schimbă identitatea punctelor): SE-ul GLS este cel puțin
  jackknife-ul delete-one exact, cu identitatea variabilei dummy, re-centrat pe anvergura rămasă.
  Jackknife-ul este doar un prag inferior.
  - Raportat per fit: `selection_dominant`, `jackknife`.
- **Celelalte estimatoare liniare** folosesc același maxim peste familie: `mean_se`, `step_sd`,
  `divided_second` și pasul ratei de inflexiune (`window_correlation` întoarce stiva familiei).
- `n_eff` folosește peste tot `R_w`, la fel ca în `_design`.
- **Neverificat empiric** (fără teste sau benchmark-uri în acest pas): efectul asupra celulelor din
  `etapa-C5/rho_f.json`, inclusiv 11,6×, trebuie măsurat în pasul de teste.

### 7. Configurația efectivă a ferestrei
- `DEFAULT_WINDOW` a fost eliminat din grammar.
- `Columns(dict)` poartă `window` din `eventset.stats["window"]` (stage_d `_columns`; perturbarea folosește
  `config.window`). Fără fereastră, bound-ul este 1, niciodată o fereastră implicită.
- În events.py, revenirile la `"blackman-harris"` (`entry.get("window") or ...`, `_window_shape`,
  `cosine_window_response`) sunt înlocuite de `entry_window` / `_required_window`, care ridică eroare dacă
  fereastra lipsește. Fereastra este înregistrată în toate intrările de la D4.
- `coverage_by_duration` primește fereastra efectivă.

### 8. Dependențe între componente, rezoluții, moduri și descriptori derivați
- **Componente și rezoluții din același mod**: corelația ferestrei efective.
- **Aceeași componentă**: sumă liniară.
- **Moduri diferite / descriptori derivați / alte tipuri**: |ρ| = 1 (punctul 4).
- **Ltilt**: nivel–frecvență aceeași componentă, sumă liniară.
- **Coeficienți – măsurare**: sumă liniară.
- **Cadrele suprapuse**: familia admisibilă (punctul 6).

### 9. Familiile rămase și descriptorii agregați C
- **SE nou**:
  - `fspan_se`: Minkowski pe `|df|/f` la cele două capete;
  - `Lmed_se`: mediana este 1-Lipschitz, |Δmed| ≤ max|eᵢ| ≤ √Σeᵢ².

  Ambele sunt adăugate în `SE_OWN["segment"]`.
- **Stare necunoscută explicită**: `uncertainty.UNDETERMINED_JUSTIFICATION` / `justification()`, iar
  `inventory()` raportează `undetermined_justification` per familie:
  - descriptorii agregați C (valorile per cadru și corelația lor nu sunt păstrate; dispersia cadrelor nu
    estimează eroarea);
  - fracții și lungimi de rulări decise (discontinue, fără metoda delta);
  - statistici circulare de fază (lege necentrală, dispersia de fază necunoscută);
  - întârzierea de grup (covarianța între bini nestocată);
  - corelații între serii (variabilitatea traiectoriei, nu eroare de măsurare);
  - lag-uri argmax;
  - verificările de corespondență (statistici de test);
  - cantitățile de segment selectate discret.

### Aplicat proprietăților și operatorilor din pașii 1–5
- Grupuri: `Ltilt`, numitorul `sxx` și emiterea.
- Traiectorii: GLS, segmente, evenimente de formă (prin `window_correlation` / `step_sd` /
  `divided_second`).
- `abs_per_duration`: verificarea duratei. Onset-urile sunt exacte ca poziție de cadru: timpul indexat e
  relativ la primul cadru.
- Lanțuri: `BOUNDED`.
- Familiile leneșe trec prin același `evaluate` / `stability`.

Fără epsilon arbitrar: singurele constante noi sunt `u` pentru float64 cu 8 operații, `1.96` (intervalul de
95% al medianei) și `deff >= 1`. Independența nu se presupune nicăieri.

### Verificări rulate
- `py_compile` pe cele 7 fișiere: OK.
- `pyflakes` pe cele 7 fișiere: fără mesaje.
- Import: `stage_d`, `cli`, `stage_d_audit`, `uncertainty`, `resolution_study`, `harmonics`: OK.
- grep: `RHO_F` și `DEFAULT_WINDOW` nu mai apar în cod (doar menționat istoric în docstring-ul trajectory).

### Notă pentru pasul de teste
Testele nu au fost modificate sau rulate. Vor trebui actualizate cele care se bazează pe:
- `stability` cu SE NaN, care dădea MEASURABLE;
- `input_correlation` care întorcea `None`;
- `window_correlation` 2D;
- SE-urile GLS și `mean_se` vechi;
- fereastra implicită blackman-harris;
- `fit_lambda` ca singura sursă pentru λ.
