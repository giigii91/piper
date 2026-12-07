# Remedierea C3 a etapei C (înainte de etapa D)

Versiunea rămâne 2.6.2 (RESUME compatibil). Singura revizie schimbată este `SURFACES_REVISION`, din `"C5"` în `"C6"`. `MEASUREMENT_REVISION = "C4"` și `CONTEXT_REVISION = "C4"` rămân aceleași. Cheile cache-ului se schimbă numai prin revizia suprafețelor (§4).

Nu se folosesc LPC, MFCC, formanți prestabiliți, rețele neuronale, clasificatori comuni sau trăsături scrise de mână pentru anumite foneme. FFT-ul/STFT-ul complex original, reconstrucția, RESUME, independența INTERNAL și compatibilitatea CUDA SM 5.0 sunt neschimbate: codul nou este numai CPU/NumPy, peste analiza existentă. Toleranțele și pragurile nu au fost relaxate. Nimic nu a rulat pe GPU.

**Etapa D nu a fost începută**: nici separarea vorbitor / fonem, nici descoperirea invarianților, nici etapa 7 CUDA. Lucrul se oprește aici și așteaptă aprobarea ta explicită.

Un defect se consideră remediat numai dacă scriptul de reproducere arată defectul pe 88ded3a și corectitudinea pe codul nou, iar un test îl fixează.

| defect | stare | cod | teste (`tests/test_stage_c3.py`) |
|---|---|---|---|
| 1. calibrarea sub dependență temporală | remediat | `context.neighbour_effect`, `context.context_dependence`, `context._cluster_field` | `test_autocorrelated_null_with_time_ordered_labels_is_calibrated[0.0/0.9/0.95]`, `test_position_covariate_keeps_the_null_calibrated_and_gives_power`, `test_unbalanced_groups_ordered_in_time_are_calibrated`, `test_session_dependence_needs_the_session_as_cluster`, `test_duration_confound_is_adjusted_and_flagged`, `test_heavy_tails_and_heteroscedastic_recordings_are_calibrated`, `test_effect_interval_covers_the_true_within_recording_share[0.0/0.8]`, `test_bias_correction_removes_the_null_effect_of_many_small_recordings`, `test_insufficient_when_independent_units_are_too_few_or_groups_unseen`, `test_pseudo_replication_and_a_real_effect_through_context_dependence`, `test_cluster_unit_is_the_coarsest_nesting_identity`, `test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect` |
| 2. continuitatea `long_tracks` | remediat | `surfaces.surface_descriptors` (blocul traiectoriilor) | `test_scattered_clean_points_are_not_a_long_track`, `test_a_run_of_consecutive_clean_points_is_a_long_track`, `test_no_track_candidate_is_evidenced_absence` |
| 3. persistența și stările | remediat | `surfaces.cross_resolution`, `surfaces.surface_descriptors` (vârfuri, energie) | `test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero`, `test_confirmed_absence_and_partial_coverage`, `test_flagged_candidates_are_excluded_frames_not_zeros`, `test_track_count_change_needs_complete_evidence_on_both_sides`, `test_descriptor_catalogue_lists_the_new_descriptors` |
| 4. teste, audit, corpus, livrare | §5–§9 | — | suita completă |


## 0. Defectele reproduse pe 88ded3a și pe codul nou

Același script (`docs/rezultate-2.1/etapa-C3/repro_c3.py`) a rulat pe ambele versiuni. Rezultatele sunt în `defects-before.json` și `defects-after.json`. Seed-ul și designul sunt cele din verificarea ta: 20 de surse × 40 de observații, A = primele 20, B = ultimele 20, durată 70 ms, AR(1), 100 de experimente, 199 de replici, α = 0,05, seed 20261206.

Fluxul aleator nu este identic cu al tău, de aceea cifrele de pe 88ded3a diferă puțin (ale tale: 9/8, 59/60, 68/70).

| defect | 88ded3a | C3 |
|---|---|---|
| AR(1) ρ = 0: fals pozitive / 100 (test principal / F) | 6 / 5, `assumptions_ok` 100/100 | 5 (wild cluster bootstrap) |
| AR(1) ρ = 0,9 | 60 / 60, `assumptions_ok` 100/100 | 6 |
| AR(1) ρ = 0,95 | 64 / 63, `assumptions_ok` 100/100 | 6 |
| `long_tracks`, puncte curate la cadrele [2, 3, 7, 8, 12] ale intervalului, restul UNRESOLVED | `PRESENT` 1,0 | `UNMEASURABLE` (punctele marcate pot ascunde o secvență). `max_consecutive_clean_points` = 2, `clean_track_points` = 5, `track_interruptions` = 2, `interruption_duration_ms` = 6, `track_coverage` = 5/11 |
| sinus 1000 Hz, 16/64 ms, vârfuri lungi curate: `peak_persistence` | `PRESENT` 1,0 | `PRESENT` 1,0; acoperire 1,0; 0 excluse |
| același sinus, toate vârfurile lungi UNRESOLVED | `PRESENT` 0,0 (lipsa dovezii devenea „absență”) | `UNMEASURABLE`; acoperire 0,0; 600 de vârfuri excluse; `clean_peak_persistence` 0,0 rămâne ca indicator tehnic |

## 1. Statistica sub dependență (defectul 1)

### 1.1 De ce eșua testul C2

Permutarea restrânsă presupune că, în interiorul unei înregistrări, etichetele vecinilor sunt **schimbabile**. Ipoteza cade când:
- observațiile unei înregistrări sunt autocorelate (coarticulare, derivă de nivel, canal);
- etichetele sunt ordonate în timp (A la început, B la sfârșit).

Atunci o derivă lentă apare ca diferență A/B. Permutarea o distruge în distribuția nulă, dar nu și în statistica observată. Testul F are aceeași problemă, iar verificarea de normalitate/varianță (`assumptions_ok`) nu detectează dependența. Corectarea η² prin scăderea mediei nule nu repara intervalul: distribuția bootstrap a lui η² nu este o translație a celei adevărate.

### 1.2 Metoda nouă (`neighbour_effect`)

Modelul este `y = media înregistrării + efectul vecinului + γ·covariabile + eroare`.

**Efectele fixe ale înregistrării** (demediere în interiorul înregistrării) absorb nivelul de vorbitor, canal și sesiune.

**Covariabile în interiorul înregistrării:**
- `duration`: durata segmentului;
- `position`: centrul segmentului în înregistrare, în secunde. O derivă liniară în timp nu mai este atribuită vecinului.

**Nicio ipoteză despre erorile din interiorul unei unități independente.** Pot fi autocorelate oricât, heteroscedastice sau cu cozi grele, iar etichetele pot fi ordonate în timp. Unitatea independentă (clusterul) este cea mai grosieră identitate disponibilă care conține fiecare înregistrare: `source_client_id` → `speaker_unit` → `source_record_id` (`--cluster-by auto`).

**Statistica testului:** Wald pe cele k−1 contraste ale vecinului, cu covarianța robustă la cluster CR1, `G/(G−1)·(n−1)/df` (Cameron, Gelbach & Miller 2008).

**Valoarea p:** wild cluster bootstrap **restrâns** (MacKinnon & Webb 2017), cu ponderile Webb în 6 puncte (Webb 2014; potrivite pentru puține clustere).
- Modelul nul (numai covariabile) se ajustează o dată.
- Reziduurile lui se înmulțesc cu aceeași pondere aleatoare pentru toate observațiile unui cluster. Toată dependența internă a clusterului se păstrează în fiecare replică.
- Replicile se calculează vectorizat, din statistici suficiente pe cluster.

**Efectul** este fracțiunea varianței din interiorul înregistrării explicată de vecin: θ = s²_g / (s²_g + s²_e), unde:
- s²_g = βᵀWβ − tr(W·V_CR), limitat jos la 0;
- W = diag(π) − ππᵀ (proporțiile grupurilor);
- s²_e = RSS/df.

Termenul tr(W·V_CR) este așteptarea formei pătratice sub ipoteza nulă, calculată din **covarianța robustă**, deci valabilă și sub autocorelație. Corecția nu mai este o medie nulă scăzută dintr-un η² deplasat.

**Intervalul 95% al efectului:** bootstrap pe perechi de clustere (ponderi multinomiale pe unitățile independente). θ corectat se **reestimează** în fiecare replică, inclusiv corecția și gradele de libertate. Intervalul nu este o translație.

**INSUFFICIENT** (nu se emite niciun verdict) când:
- mai puțin de `min_clusters` (12) unități independente au ≥ 2 grupuri de vecini;
- după eliminarea grupurilor văzute în mai puțin de `min_group_clusters` (5) unități informative, rămân sub 2 grupuri;
- vecinul este confundat cu covariabilele (R² > 0,9 în interiorul înregistrărilor);
- designul este colinear sau df < 2;
- covarianța robustă a contrastelor este singulară.

**Diagnostic:** autocorelația de ordin 1 a reziduurilor, ordonate după poziție în fiecare înregistrare.

**Comparații multiple:** Benjamini-Hochberg peste toate testele. Se raportează și Holm și testul naiv one-way (numai pentru comparație, niciodată pentru decizie).

**`inference_status`:** `VERIFIED` numai dacă unitatea este o identitate verificată (contribuitor sau vorbitor confirmat). Altfel este `UNVERIFIED`, cu nota: dacă două înregistrări au același vorbitor sau aceeași sesiune, rata fals pozitivelor nu este controlată (§1.3, rândul „sesiune”).

**`NOT_DETECTED` nu înseamnă independență.** `bounded_below_effect` apare numai când întreaga limită superioară a intervalului este sub `effect_size` (0,06).

### 1.3 Calibrare și putere (simulare, `sim_report_c3.json`)

Parametrii: 199 de replici bootstrap, α = 0,05, seed 20261206.
- Pentru 200 de experimente, rata nominală 0,05 are banda binomială 95% de [0,02; 0,085].
- Pentru 100 de experimente, banda este [0,01; 0,11].

| scenariu (ipoteza nulă adevărată, dacă nu se spune altfel) | experimente | C3: rata respingerilor | F naiv (segmente independente) |
|---|---|---|---|
| designul tău, AR(1) ρ = 0 | 200 | 0,050 | 0,040 |
| designul tău, ρ = 0,5 | 200 | 0,070 | 0,225 |
| designul tău, ρ = 0,9 | 200 | 0,070 | 0,525 |
| designul tău, ρ = 0,95 | 200 | 0,050 | 0,530 |
| grupuri dezechilibrate (80/15/5%), ordonate în timp, ρ = 0,9, 25 de înregistrări | 200 | 0,045 | 0,365 |
| cozi grele (t₃) și varianțe diferite pe înregistrare (×0,2…×3), 3 grupuri | 200 | 0,050 | 0,075 |
| durata depinde de vecin, iar valoarea depinde numai de durată; ajustat cu `duration` | 200 | 0,045 | 1,000 |
| același, **fără** covariabila durată | 200 | 1,000 (efectul duratei ar fi atribuit vecinului) | 1,000 |
| derivă comună de sesiune (4 înregistrări/sesiune, AR 0,95); cluster = înregistrare | 200 | **0,285** | 0,515 |
| același; cluster = sesiune | 200 | 0,050 | 0,615 |
| **putere**, designul tău, ρ = 0, δ = 0,25 / 0,5 / 1,0 SD | 100 | 0,89 / 1,00 / 1,00 | — |
| **putere**, designul tău, ρ = 0,9, δ = 0,25 / 0,5 / 1,0 SD | 100 | 0,29 / 0,69 / 0,99 | (nul fals 52%) |

Acoperirea intervalului 95% al efectului: 30 de înregistrări × 30 de valori, θ adevărat calculat exact, inclusiv varianța așteptată a AR(1) în interiorul înregistrării, 200 de seturi:

| zgomot | θ adevărat | acoperire | medie estimată |
|---|---|---|---|
| independent | 0,2000 | 0,945 | 0,1993 |
| AR(1) ρ = 0,8 | 0,2451 | 0,930 | 0,2463 |

Concluzii:
- testul este calibrat sub autocorelație, dezechilibru, cozi grele și confundare cu durata, cu condiția ca unitatea independentă să fie corectă;
- sub autocorelație puternică, puterea scade: informația efectivă este mai mică. Puterea aparentă a testului naiv vine dintr-un nul fals de 52%;
- **dacă înregistrările nu sunt independente** (sesiune sau vorbitor comun, neidentificat), nicio metodă pe înregistrări nu poate controla erorile. De aceea corpusul real este raportat `UNVERIFIED` (§5.4).

## 2. Continuitatea `long_tracks` (defectul 2)

Defectul: `long_tracks` număra punctele curate totale ale unei traiectorii (`mask.sum() >= 5`), deci cinci puncte izolate formau o traiectorie „lungă”.

Remedierea, pe fiecare traiectorie, numai cu punctele din cadrele selectate ale intervalului:
- un punct este **curat** dacă nu are niciun steag (inclusiv UNRESOLVED) **și** verificarea de amestec multirezoluție a putut rula la cadrul lui (`checked`);
- o **secvență** este un șir maximal de puncte curate în cadre selectate consecutive (diferență de un cadru, ancore la un hop). Orice punct marcat, neverificat, gol al traiectoriei sau cadru lipsă din selecție o rupe;
- `long_tracks` = numărul de traiectorii cu o secvență de ≥ `LONG_TRACK_POINTS` (5) puncte;
- `ABSENT` numai dacă:
  - toate cadrele sunt peste prag;
  - nu există niciun vârf candidat marcat;
  - nu există niciun punct necurat;
  - selecția are cel puțin 5 cadre consecutive (altfel o secvență lungă nici nu ar putea fi observată).

  Altfel `UNMEASURABLE`.

Descriptori noi, separați (informația neconsecutivă se păstrează):

| descriptor | definiție | unitate |
|---|---|---|
| `clean_track_points` | puncte curate în total, pe toate traiectoriile | număr |
| `max_consecutive_clean_points` | cea mai lungă secvență, peste traiectorii | număr |
| `clean_track_duration_ms` | cadre distincte cu ≥ 1 punct curat × hop | ms |
| `max_continuous_duration_ms` | cea mai lungă secvență × hop | ms |
| `track_interruptions` | întreruperi între secvențe, în intervalul fiecărei traiectorii (de la primul la ultimul punct curat) | număr |
| `interruption_duration_ms` | cadre fără punct curat în acele intervale × hop | ms |
| `track_coverage` | puncte curate / lungimea intervalelor traiectoriilor | fracție |

Fără niciun candidat: primii patru sunt `ABSENT`. Întreruperile și acoperirea sunt `UNMEASURABLE`, pentru că nu există traiectorie de întrerupt.

## 3. Persistența și stările (defectul 3)

### 3.1 Relațiile între rezoluții (`cross_resolution`)

Fiecare vârf scurt curat dintr-un cadru potrivit are una din trei stări:
- **persistent**: cadrul lung de la același centru are un vârf **curat** în semilățimea lobului lung;
- **absent confirmat**: în semilățimea lobului nu există **niciun** vârf lung, de niciun fel;
- **nemăsurabil**: acolo există numai vârfuri lungi marcate (UNRESOLVED, INTERFERENCE etc.), deci nicio comparație fiabilă.

| descriptor | definiție |
|---|---|
| `peak_persistence` | persistente / (persistente + absente). `UNMEASURABLE` dacă numitorul este 0 |
| `peak_persistence_coverage` | (persistente + absente) / toate vârfurile scurte curate |
| `peak_persistence_excluded` | numărul vârfurilor nemăsurabile |
| `peak_persist_confirmed` | persistente / toate |
| `peak_absence_confirmed` | absente / toate |
| `clean_peak_persistence` | definiția veche, persistente / toate: **indicator tehnic de fiabilitate**, nu o proprietate fonetică |

`track_count_change` cere acum dovezi complete pe **ambele** părți. Este `UNMEASURABLE` dacă în cadrele potrivite există un vârf marcat sau un punct de traiectorie marcat, pe oricare parte: numărul ar fi doar o limită inferioară.

### 3.2 O rezoluție (`surface_descriptors`)

Un cadru este **eligibil** dacă este peste prag și nu are niciun vârf candidat marcat. Un vârf marcat este o dovadă curată lipsă, nu un zero măsurat.

| descriptor | înainte | acum |
|---|---|---|
| `peaks_per_frame` | vârfuri curate / toate cadrele, mereu PRESENT | vârfuri curate în cadrele eligibile / cadre eligibile. `UNMEASURABLE` fără cadru eligibil |
| `peak_energy_fraction` | energia vârfurilor curate / energia tuturor cadrelor, mereu PRESENT | aceeași fracție numai pe cadrele eligibile |
| `peak_frame_coverage` (nou) | — | cadre eligibile / cadre selectate |
| `track_energy_fraction` | energia punctelor curate / energia tuturor cadrelor | pe cadrele eligibile fără puncte de traiectorie necurate sau neverificate |
| `track_frame_coverage` (nou) | — | acoperirea acelor cadre |

Disponibilitatea (`PRESENT`) nu este considerată dovadă a unei proprietăți fonetice. Acoperirile și indicatorii tehnici sunt raportați alături, ca să se vadă pe ce bază s-a calculat fiecare raport.

## 4. Reviziile cache-ului și recalculul

- `SURFACES_REVISION = "C6"`; `MEASUREMENT_REVISION` (C4) și `CONTEXT_REVISION` (C4) sunt neschimbate. Cheia măsurării unui interval conține toate trei, deci numai revizia suprafețelor schimbă cheile. Măsurătorile C5 nu se amestecă cu cele C6.
- Cache-ul stochează descriptorii unui interval împreună (toate familiile de suprafețe dintr-o trecere), deci fiecare interval s-a recalculat o dată, într-un cache nou.
- **Verificare:** pe toate cele 4.107 rânduri TRAIN+VAL, **44 de descriptori sunt identici bit cu bit** (valori și stări) între tabelul C5 și C6. Se schimbă numai cei 6 descriptori vizați: `long_tracks`, `peaks_per_frame`, `peak_energy_fraction`, `track_energy_fraction`, `peak_persistence`, `track_count_change`. Se adaugă 14 descriptori noi. Metadatele diferă numai prin `measurement_keys` (revizia nouă).

## 5. Corpusul real (TRAIN+VAL; TEST neatins)

Măsurarea: 4.107 segmente (TRAIN+VAL), 921 de coloane (726 vechi + 195 noi), 1.367 s pe 4 procese, cache nou `ctxcache4`. Statistica rulează numai pe TRAIN.

### 5.1 Stări și acoperire (TRAIN, toate rezoluțiile)

Tranziții C5 → C6 (A = ABSENT, P = PRESENT, U = UNMEASURABLE):

| descriptor | internal | isolated | context |
|---|---|---|---|
| `long_tracks` | P→U 265, P→P 1.862 | P→U 578, P→P 2.474 | P→U 898, P→P 4.133 |
| `peaks_per_frame`, `peak_energy_fraction` | P→U 8.018, P→P 6.182 | P→U 9.062, P→P 6.788 | P→U 9.038, P→P 6.812 |
| `peak_persistence` | P→U 1.321, P→P 9.433 | P→U 2.342, P→P 9.968 | P→U 852, P→P 11.669 |
| `track_energy_fraction` | P→U 3.478, P→P 764 | P→U 5.734, P→P 2.676 | P→U 7.419, P→P 2.462 |
| `track_count_change` | P→U 7.698, P→P 11 | P→U 5.062, P→P 1 | P→U 6.573, P→P 0 |

Nicio tranziție U→P sau U→A: remedierile doar retrag valori nefondate, nu inventează.

Ce arată datele reale:
- **Persistența:** acoperirea mediană a comparațiilor fiabile este 0,25 (internal) și 0,26 (context). În ~75% din vârfurile scurte curate, vârful lung corespunzător este marcat (INTERFERENCE / UNRESOLVED), deci nu se poate compara. Unde comparația este posibilă, vârful persistă: `peak_persistence` median 1,0, `peak_absence_confirmed` median 0. Vechea valoare mediană (~0,25) era în mare parte lipsă de dovezi, nu absență.
- **Continuitatea:**
  - internal: secvența curată maximă are mediana 4 puncte, cu o întrerupere mediană;
  - context: 3 puncte, cu 2 întreruperi.

  `long_tracks` este PRESENT în 11,8% / 26,1% din combinațiile segment × rezoluție (internal / context).
- **Cadrele eligibile** (fără niciun vârf marcat) sunt rare în vorbire: acoperirea mediană este 0, iar `peaks_per_frame` / `peak_energy_fraction` sunt PRESENT în ~40%.
- **`track_count_change`** este aproape mereu UNMEASURABLE pe vorbire reală (0,09% PRESENT în internal, 0% în context): aproape fiecare cadru are un vârf marcat pe o parte. Este o limită reală a dovezilor, nu un defect de calcul.

### 5.2 Dependența de vecini: C5 → C3

Comparația folosește aceleași 16 descriptori × 3 moduri × etichete × (prev, next) și `min_group 10`.
- C5 a fost reprodus cu codul 88ded3a pe tabelul C5: **967 DEPENDENT / 7.095 teste** (aceleași cifre ca în livrarea C2).
- C3 a rulat pe tabelul C6, cu bootstrap 999 și IC cu 400 de replici. Fișierul pe teste este `corpus-real-c3-teste.csv`.

| | C5 (permutări restrânse) | C3 (wild cluster bootstrap) |
|---|---|---|
| teste formate | 7.095 | 6.748 |
| DEPENDENT | 967 | **744** |
| NOT_DETECTED | 4.735 | 3.326 |
| INSUFFICIENT | 1.393 | 2.678 |
| DEPENDENT pe mod: internal / isolated / context | 248 / 340 / 379 | 205 / 257 / 282 |
| fracție DEPENDENT din testele decise: internal / isolated / context | 14,7% / 17,1% / 18,7% | 17,1% / 18,2% / 19,3% |
| BH naiv one-way (segmente independente) | 1.423 | 1.427 |
| Holm (FWER) | 117 | 0 (vezi mai jos) |

Cele 347 de teste C5 care nu mai sunt formate aparțin toate descriptorilor modificați (`peak_persistence`, `peak_energy_fraction`, `long_tracks`). Acum au mai puține valori PRESENT, deci mai puține grupuri cu ≥ 10 valori.

**Ce s-a întâmplat cu cele 967 de dependențe C5:**

| verdict C3 | număr | ce înseamnă |
|---|---|---|
| DEPENDENT | 621 (64%) | rămân, sub inferența robustă la dependență |
| NOT_DETECTED | 315 | nu mai trec sub inferența robustă. **Nu sunt independență**: efectul nu poate fi separat de dependența internă cu datele disponibile |
| INSUFFICIENT | 28 | sub 12 unități informative sau grupuri văzute în sub 5 unități |
| neformate | 3 | descriptori modificați |

Alte tranziții:
- NOT_DETECTED → DEPENDENT: 123. Ajustarea pentru poziție și covarianța robustă schimbă și în sens invers.
- NOT_DETECTED → INSUFFICIENT: 1.361. Pragurile noi pe unități independente sunt mai stricte decât `min_sources 5`.
- Restricționat la cei 44 de descriptori nemodificați (deci numai efectul metodei): 951 DEPENDENT C5 → 620 rămân, 304 NOT_DETECTED, 27 INSUFFICIENT; 112 NOT_DETECTED → DEPENDENT.

Alte rezultate C3:
- **Efectul** testelor DEPENDENT: mediana θ = 0,174. `material` (DEPENDENT și θ ≥ 0,06) apare în 614 teste. Numai 19 teste NOT_DETECTED au întregul interval sub 0,06.
- **Partea vecinului:** prev 573 DEPENDENT / 2.114 decise, next 171 / 1.956.
- **Holm 0:** cu 999 de replici, valoarea p minimă este 0,001, dar pragul Holm la ~4.070 de teste decise este 0,05/4.070 ≈ 1,2·10⁻⁵. Holm este inaccesibil cu acest număr de replici (ar trebui ≥ ~80.000 pe test). BH nu are această limită practică. Nu am relaxat nimic.
- **Motivele INSUFFICIENT:**
  - 1.443: sub 2 grupuri văzute în ≥ 5 unități informative;
  - 1.235: sub 12 unități informative.
- **Autocorelația reziduurilor** are mediana −0,356 (percentila 90: −0,243; niciun test > 0,2). Valoarea negativă este artefactul așteptat al demedierii cu puține segmente pe înregistrare (≈ −1/(m−1)), nu dependență pozitivă. Metoda nu depinde de această valoare.

### 5.3 Sensibilitate (`corpus-real-c3-sensibilitate.json`)

| variantă | DEPENDENT |
|---|---|
| cluster `auto` (= `speaker_unit`), covariabile durată + poziție | 744 |
| cluster = înregistrare | 738 |
| numai durata | 759 |

Diferența dintre primele două vine doar din variabilitatea Monte Carlo a bootstrap-ului (±6 teste la B = 999): pe TRAIN, clusterele sunt identice.

### 5.4 De ce rezultatul este `UNVERIFIED`

Pe TRAIN, `speaker_unit` coincide cu înregistrarea sursă: 97 de unități, 97 de înregistrări, câte una pe unitate. Identitatea nu este verificată (`speaker_unit_kind = unverified`). Dacă un vorbitor are mai multe înregistrări sau mai multe înregistrări împart o sesiune, ele nu sunt independente. În simularea cu sesiune comună, testul pe înregistrări respinge în 28,5% din cazuri la un nul adevărat. Cele 744 de dependențe sunt deci valide **numai** sub ipoteza că înregistrările sunt independente. Raportul o declară (`inference_status = "UNVERIFIED"` și `inference_note`).

## 6. Teste și audit

- Suita completă: **431 de teste trecute, 3 omise (CUDA, fără GPU), 16 subteste**, rulată pe CPU în 275 s.
- `tests/test_stage_c3.py`: 20 de funcții de test (23 de cazuri cu parametrizare). Fiecare reproduce condiția care pica pe 88ded3a (cele trei defecte, plus împărțirea la zero găsită pe corpusul real, §7) și verifică remedierea. Testele vechi de permutări restrânse din `test_stage_c2.py` au fost scoase: verificau o metodă invalidă sub dependență.
- `surface-audit`: **215/215** verificări (201 + 14 noi: continuitatea unui ton staționar la 32/64 ms, persistența 32–64, „PRESENT dacă și numai dacă acoperirea > 0” pe ciripituri care se încrucișează).
- `measure-audit`: 121/121.
- `pyflakes`: curat.
- Testul de streaming (`test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size`) compară în continuare toate stările offline/streaming. Excepția: nu mai cere ca `x4-16:track_count_change` să fie PRESENT, fiindcă semnalul de test are vârfuri INTERFERENCE la 4 ms și relația este corect UNMEASURABLE.

## 7. Un defect nou găsit pe corpusul real

Prima rulare C3 pe TRAIN s-a oprit cu `ZeroDivisionError` în bootstrap-ul efectului. Un descriptor discret variază numai în câteva înregistrări, iar o replică fără ele nu are nicio variație în interiorul înregistrărilor (RSS = 0 și efect brut 0).

Remedierea: fracțiunea este nedefinită (NaN) în acea replică. Replica nu se folosește (`effect_bootstrap_used` < cerute) și nu devine 0. Testul `test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect` pică pe bb8635f și trece acum.

## 8. Comenzi PowerShell (Windows)

Din directorul `phonolab-v2`, cu mediul Python activ:

```powershell
# 1. teste: toată suita, apoi numai remedierile C3
python -m pytest -q
python -m pytest -q tests\test_stage_c3.py

# 2. auditul numeric pe familii (215 verificări) și auditul instrumentului (121)
python -m phonolab surface-audit --output runs\audit-suprafete-c3
python -m phonolab measure-audit --output runs\audit-masurare-c3

# 3. corpusul real, TRAIN + VAL (TEST este refuzat), cache nou pentru revizia C6
$env:OMP_NUM_THREADS = "1"
python -m phonolab context --dataset .\dataset_foneme --cache runs\context-cache-c6 --output runs\context-c6.npz --workers 4

# 4. raportul: moduri și dependența de vecini (numai TRAIN), inferență robustă la dependență
python -m phonolab context-report --table runs\context-c6.npz --output runs\context-raport-c6.json --min-group 10 --bootstrap 999 --effect-bootstrap 400 --min-clusters 12 --min-group-clusters 5 --cluster-by auto

# 5. sensibilitate: cluster = înregistrare; numai covariabila durată
python -m phonolab context-report --table runs\context-c6.npz --output runs\context-raport-c6-inregistrare.json --min-group 10 --cluster-by source_record_id
python -m phonolab context-report --table runs\context-c6.npz --output runs\context-raport-c6-durata.json --min-group 10 --covariate duration
```

`--permutations` rămâne alias pentru `--bootstrap`, ca vechile scripturi să ruleze. Opțiunea `--min-sources` a fost înlocuită de `--min-clusters` / `--min-group-clusters`.

## 9. Limitări și ce nu a fost testat

- **Unitatea independentă** este o înregistrare cu identitate neverificată (§5.4). Rezultatul corpusului este `UNVERIFIED`. Fără identitatea contribuitorului sau a sesiunii, dependența între înregistrări nu poate fi modelată.
- **Puterea:** sub autocorelație puternică puterea scade (ρ = 0,9, δ = 0,5 SD: 69%). 2.678 de teste sunt INSUFFICIENT. NOT_DETECTED nu este independență.
- **Holm** este inaccesibil cu 999 de replici. Pentru FWER pe toate testele ar fi nevoie de ~10⁵ replici pe test.
- **Wild cluster bootstrap-ul** este asimptotic în numărul de clustere. Cu 12–20 de clustere informative, simulările arată calibrare (0,045–0,07), dar nu există garanție exactă. Testul nu este exact ca o permutare validă.
- **Covariabilele** sunt liniare (durată, poziție). O derivă neliniară în timp sau un efect neliniar al duratei rămâne parțial în reziduuri. Dependența internă este tratată de clustere, dar media unei derive neliniare corelate cu vecinul poate rămâne confundată.
- **Descriptori aproape fără dovezi pe vorbire reală:** `track_count_change` (aproape mereu UNMEASURABLE) și `track_energy_fraction` (PRESENT în 5–16%). Persistența are acoperire mediană ~0,25.
- **GPU (Quadro M1000M, SM 5.0) și Windows:** codul nou nu a fost rulat pe ele. Este numai NumPy pe CPU; calea CUDA nu a fost atinsă.
- **Ce nu s-a făcut:**
  - etapa D: separarea vorbitor / fonem, descoperirea invarianților;
  - etapa 7 CUDA.

  Ambele așteaptă aprobarea ta explicită.
