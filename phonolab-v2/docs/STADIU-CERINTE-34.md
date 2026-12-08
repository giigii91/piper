# Stadiul celor 34 de cerințe ale etapei D (registru persistent)

Registrul este verificat direct în codul sursă, nu după numele funcțiilor. O cerință este „integrală” numai dacă:
- funcționalitatea rulează în fluxul `stage-d` (`phonolab/stage_d.py::analyze`);
- rezultatele ei sunt scrise în raport și folosite de pașii următori;
- are teste.

Coloanele cerute (descriere, implementat, parțial, lipsă, fișiere, etapă, modificări, teste, verificare, limite) sunt grupate pe fiecare cerință.

**Starea D3** este cea găsită la commit-ul `3e83fa6`, înainte de revizia D4. **Starea D4** este cea finală, după implementare și verificare. Rezultatele pe TRAIN sunt în `docs/ETAPA-D.md` §14 și în `docs/rezultate-2.1/etapa-D4/`.

Legendă:
- **INTEGRAL** = implementat, integrat în flux, testat;
- **PARȚIAL** = există, dar lipsesc subcerințe ale etapei D;
- **ETAPA X** = aparține justificat unei etape ulterioare (dependența este scrisă explicit).

---

## Verificarea inițială (D3, înainte de modificări)

| # | Cerința | Starea D3 verificată în cod | Ce lipsea pentru etapa D |
|---|---|---|---|
| 1 | Fără limita de 4 componente | `events._components`: orice traiectorie cu ≥ 3 puncte curate; selectorii `rank` / `crank` / `lrank` fără rang maxim. **INTEGRAL** | — (reverificat în D4: niciun `RANKS` și niciun rang maxim în `events.py`, `grammar.py`) |
| 2 | Traiectorii complete | Puncte stocate (cadru, timp, f, L, fază, SNR). Pe componentă: f′, f″, A′, A″ cu SE umflată √(n/n_eff), treimi, fracții de urcare / coborâre / stabil, schimbări de direcție. **PARȚIAL** | extremele / inflexiunile nu sunt localizate în timp; f‴ lipsă; intervalele crescătoare / descrescătoare / stabile nu au durată sau ordine; întreruperile nu sunt trăsături; faza φ(t) și întârzierea de grup nu sunt analizate pe traiectorie; SE prin umflare, nu prin covarianța ferestrelor |
| 3 | Relații dinamice | Pe cadrele comune: `lr`, `lr_s`, `lr_c`, `dL`, `dL_s`, `fco`, `Lco`, `Llag`, `phx`, `rph_*`, ordinile. **PARȚIAL** | diferența instantanee Δf(t); relațiile dintre derivate (f′_b/f′_a); decalajul frecvenței; apropierea / îndepărtarea; minimul distanței și momentul lui; extremele / inflexiunile relației; stabilitatea pe subintervale; relații între ≥ 3 componente; SE ale relațiilor |
| 4 | Succesiuni de evenimente | Ordinea apariției / maximului / dispariției pe perechi; lanțuri extinse o singură dată de la primele 50. **PARȚIAL** | valoarea 0 amesteca „nedecidabil” cu „simultan”; ordinea maximelor / minimelor de frecvență și a schimbărilor de direcție lipsea; ordini mixte (apariția lui a față de maximul lui b) lipseau; suprapunerea, creșterea / descreșterea simultană, repetarea lipseau; lanțurile erau limitate la o extensie |
| 5 | Fără `band_span = 3` | Toate perechile de benzi; componentă vs energie. **INTEGRAL** | — (intervale spectrale descoperite automat: etapa E, cer o reprezentare nouă) |
| 6 | Suprafața spectrală | Toți descriptorii de suprafață C (pantă, gradient, curbură, derivată mixtă, punct șa, flux, momente, entropie, regiuni) sunt în tabelul agregat și intră în descompunere, contraste și căi. **PARȚIAL** | descriptorii agregați nu intrau în gramatica relațiilor (anulare / combinații între rezoluții) și nici în exclusivitate |
| 7 | Corespondența fizică între rezoluții | Potrivire prin frecvență + suprapunere temporală; cazurile ambigue sunt numărate. **PARȚIAL** | energia, panta și incertitudinea nu erau criterii; grupurile unu-la-mai-multe nu aveau proprietăți proprii (conservarea energiei, centrul de frecvență); nu exista scor de potrivire |
| 8 | Toate rezoluțiile | Configurația acceptă orice listă ≤ 240 ms, orice hop și fereastră. Rularea folosește 4–64 ms. **PARȚIAL** | lipsea analiza pe ferestre foarte scurte / lungi, alt hop, altă fereastră și a acoperirii în funcție de durată; regula „≥ 4 ferestre independente” nu avea o alternativă justificată cu covarianța ferestrelor suprapuse |
| 9 | Faza și informația complexă | `phc`, `phx`, `rph_c` / `rph_s` / `rph_R`. **PARȚIAL** | întârzierea de grup (cere timpul reasignat al punctului, care nu era stocat); salturile de fază la evenimente; variația temporală a fazei; relația fază–amplitudine |
| 10 | Gramatica | 11 operatori tipați, unități, domenii, echivalențe. **PARȚIAL** | relațiile componentă–grup; relațiile între rezoluții pentru același descriptor; descriptorii agregați; derivate relative; lanțuri mixte |
| 11 | Stabilitatea numerică | Delta-method pentru componente; numitor distins de zero; condiționare; cazul cel mai rău pentru intrări dependente. **PARȚIAL** | perechile, corespondențele, benzile, regiunile și agregații nu aveau SE: marcate doar global; nu exista inventar pe familie și nici test de perturbare |
| 12 | Separarea vorbitor / fonem | Descompunere aplicată tuturor familiilor; `confirmed_speaker` cu efecte imbricate vorbitor / înregistrare. **PARȚIAL** | nu exista o demonstrație completă a fluxului `confirmed_speaker` (anulare + reținute) pe identități sintetice cunoscute |
| 13 | Exclusivitatea pe fonem | Prezența exclusivă (binomial + BH), deviațiile intra-unitate, contrastele d. **PARȚIAL** | suprapunerea distribuțiilor (AUC, OVL), potențialul de separare al observațiilor, clasa rivală, condițiile de nemăsurabilitate pe fonem |
| 14 | Sunete non-vocale | Formatul și importul de negative (B). **ETAPA H / I** | negativele în descoperire (H) și în validare (I): cer negative reale și motorul CEGIS |
| 15 | Protocolul | Împărțire înainte de selecție, aceleași rânduri, reținute exploratorii. **INTEGRAL** | — |
| 16 | Căutare adaptivă / RESUME | Checkpoint pe faze. **PARȚIAL** | amprenta nu conținea etichetele, metadatele, valorile tabelului agregat și reviziile codului; nicio reluare din interiorul căutării; relațiile neevaluate (74 409) nu puteau fi continuate |
| 17 | Păstrarea informației originale | STFT regenerabilă exact, traiectorii stocate. **INTEGRAL** | — (verificarea continuă E–J) |
| 18 | Motorul final | Raportul de latență. **ETAPA J** | compilarea motorului (J) |
| 19 | Teste sintetice | `test_stage_d.py`, `test_stage_d2.py`, `test_stage_d3.py`, `stage-d-audit`. **PARȚIAL** | teste pentru noile familii, flux complet, checkpoint incompatibil |
| 20 | Documentul | §21–§22. **INTEGRAL** | actualizare D4 |
| 21 | Bootstrap pereche | `inference.paired_unit_bootstrap`, IUT, BH. **INTEGRAL** | reverificat |
| 22 | Fără CI înlocuit | **INTEGRAL** | reverificat |
| 23 | Reduceri artificiale | `variance_profile`, φ. **INTEGRAL** | reverificat |
| 24 | Trei căi | **INTEGRAL** | reverificat |
| 25 | λ | `lambda_audit`. **INTEGRAL** | reverificat |
| 26 | Stabilitate cu erori dependente | cazul cel mai rău. **PARȚIAL** (vezi 11) | covarianța ferestrelor suprapuse; inventarul |
| 27 | Acoperirea | `coverage.py`. **INTEGRAL** | extinsă la familiile noi |
| 28 | Contraste | `contrasts.py`. **INTEGRAL** | suprapunerea distribuțiilor (vezi 13) |
| 29 | Identitatea fizică / armonice | sita calibrată; co-evoluția numai pe `fco`. **PARȚIAL** | co-evoluția din raportul instantaneu; amplitudinile seriei; apariția / dispariția periodicității pe subintervale; recurența aperiodică; intonația |
| 30 | Auditul fazei | deplasare, polaritate, ecou, reverberație pe un semnal. **PARȚIAL** | câștig, canal, zgomot pe mai multe niveluri, amplitudini ~0, componente suprapuse, schimbarea rezoluției, mai multe semnale, întârzierea de grup |
| 31 | Protocolul strict | **INTEGRAL** | — |
| 32 | Verificarea pe ranguri | **INTEGRAL** | — |
| 33 | Căutare progresivă | minim pe familie, explorare, lanțuri. **PARȚIAL** (vezi 16) | registrul persistent și cursorul de reluare |
| 34 | Ordinea | **INTEGRAL** pentru D3 | se aplică din nou în D4 |

---

## Starea finală (D4)

Verificată în cod după implementare, după suita completă (542 trecute, 3 omise, 0 eșecuri), după `stage-d-audit`
(115 / 115) și după rularea pe TRAIN (`docs/rezultate-2.1/etapa-D4/`, 1 412 s; RESUME 54 s). Testele numite sunt în
`tests/test_stage_d4.py`, dacă nu se indică altfel. Cifrele TRAIN sunt exploratorii (`UNVERIFIED`; unitatea
este înregistrarea; unitățile reținute sunt compromise de D1).

| # | Cerința | Starea D4 | Ce s-a făcut în D4 (fișiere) | Teste / verificare | Limite rămase |
|---|---|---|---|---|---|
| 1 | Fără limita de 4 componente | **INTEGRAL** | reverificat: niciun rang maxim (`events.py`, `grammar.py`) | `test_stage_d3` (ranguri > 4); TRAIN: `crank` până la 13+ | — |
| 2 | Traiectorii complete | **INTEGRAL** | GLS cu covarianța ferestrelor suprapuse, `n_eff ≥ p`, alegerea gradului (χ² / Hausman), f′ f″ f‴ cu SE; extreme / inflexiuni localizate cu limită de timp; intervale crescătoare / descrescătoare / stabile cu durată și ordine; întreruperi; fază φ(t), întârziere de grup, salturi (`trajectory.py`, `events.py`) | `test_noise_correlation_*`, `test_gls_slope_standard_errors_*`, `test_effective_information_*`, `test_frequency_glide_*`, `test_interruptions_*`, `test_group_delay_*`, `test_phase_jump_*` | pe TRAIN componentele durează 6–9 ms: pantele sunt fizic nemăsurabile la 70–95 % din componente la 16–64 ms (raportat, nu ascuns) |
| 3 | Relații dinamice | **INTEGRAL** | Δf(t), raport instantaneu, raportul pantelor, decalaj, apropiere / îndepărtare, minimul distanței și momentul lui, co-evoluție, stabilitate pe treimi, triplete; SE propagate, corelații cu n_eff Bartlett (`trajectory.py`) | `test_approach_and_separation_*`, `test_co_rising_*`, `test_relations_of_three_*`, `test_bartlett_*`, `test_same_aggregates_different_evolution_*` | `lr_s`, `dL_s`, `lr_c` au 0 trăsături eligibile pe TRAIN (n_eff) |
| 4 | Succesiuni de evenimente | **INTEGRAL** | ordini tri-stare cu limite conservatoare de margine și cenzură; ordini mixte, extreme de frecvență, minime de nivel; lanțuri mixte extinse iterativ până la epuizare (`events.py`, `grammar.py`, `stage_d.py`) | `test_event_order_is_tri_state_*`, `test_onsets_censored_*`, `test_mixed_event_chains_*`, `test_peak_time_and_undemonstrated_offset_*` | pe TRAIN 805 ordini de apariție decidabile (D3: 436 852 de valori, 85 % „0” amestecat); lanțurile mixte sunt CONSTANT, deci nu se extind |
| 5 | Fără `band_span = 3` | **INTEGRAL** | reverificat | `test_stage_d3` | intervale spectrale descoperite automat: etapa E |
| 6 | Suprafața spectrală | **INTEGRAL** | descriptorii agregați în gramatică (în aceeași rezoluție și între rezoluții), în exclusivitate și în căi (`grammar.py`, `stage_d.py`, `contrasts.py`) | `test_aggregated_descriptors_enter_the_grammar_*`; TRAIN: 513 + 473 de relații generate, 2 native confirmate pe reținute | relațiile agregatelor sunt UNCERTAINTY_UNDETERMINED (descriptorii C nu au SE) |
| 7 | Corespondența între rezoluții | **INTEGRAL** | scor din frecvență, energie, pantă și incertitudine; fiabilitate; grupuri unu-la-mai-multe cu energie conservată și centru de frecvență; contoare de cazuri ambigue (`events.py`, `cross:*`) | `test_many_to_one_correspondence_*`, `test_one_to_one_correspondence_*` | `cross:dfs` 0 eligibile pe TRAIN (pante) |
| 8 | Toate rezoluțiile | **INTEGRAL** | studiul rezoluțiilor: 4 ferestre × 12 lungimi (2–240 ms) × 4 hop-uri. Imposibilitatea fizică T·Δf < c·b este demonstrată analitic și verificată empiric (0 măsurători unde e imposibil). Acoperirea pe durată se calculează pe TRAIN. Regula „≥ 4 ferestre independente” este înlocuită de n_eff din covarianța ferestrelor (`resolution_study.py`, `trajectory.py`) | `test_analytic_limits_*`, `test_no_slope_is_measured_below_*`, `test_coverage_by_duration_*` (inclusiv regresia de virgulă mobilă) | rularea folosește 4–64 ms; la 128–240 ms segmentele interne lipsesc aproape mereu |
| 9 | Faza și informația complexă | **INTEGRAL** | întârzierea de grup (și la apariție / dispariție, abaterea ei), salturi de fază, variație, coerență fază–amplitudine (`events.py`, `trajectory.py`) | `test_group_delay_*`, `test_phase_jump_*`; audit `phase_*` | `phv`, `phj`, `tphj`, `apc` sunt RECORDING_SENSITIVE (marcate, nerecompensate) |
| 10 | Gramatica | **INTEGRAL** | componentă–grup, între rezoluții, agregați, derivate relative, lanțuri mixte, SE pentru `tmax` / `ton` / `toff` (`grammar.py`) | `test_mixed_event_chains_*`, `test_aggregated_descriptors_enter_the_grammar_*`, familiile noi parsate (163, 0 unități necunoscute) | — |
| 11 | Stabilitatea numerică | **INTEGRAL** | inventarul pe familie (6 stări, `SE_NAMED_MISSING` = 0 pe TRAIN); perturbare χ² fără epsilon; corecții conservatoare (`uncertainty.py`, `trajectory.py`, `events.py`) | `test_uncertainty_inventory_*`, `test_verdict_*`, `test_propagated_standard_errors_are_never_anti_conservative_*`; audit `uncertainty_not_anti_conservative` | 112 familii fără SE propagată (agregații C, forme, contoare, coerențe) → relațiile lor sunt UNCERTAINTY_UNDETERMINED |
| 12 | Separarea vorbitor / fonem | **INTEGRAL** (sintetic) | descompunerea pe toate familiile noi; fluxul complet `confirmed_speaker` (descompunere, anulare, reținute) pe identități sintetice cunoscute | `test_confirmed_speaker_full_flow_*` | pe corpus nu există identități confirmate: `RECORDING_CONFOUNDED` |
| 13 | Exclusivitatea pe fonem | **INTEGRAL** | AUC și OVL pe valori centrate pe unitate, potențial, clasa rivală, IC bootstrap, nemăsurabilitate specifică, clase rare (`contrasts.py`) | `test_exclusivity_*`; TRAIN: 26 de foneme, 21 de perechi rivale reciproce | lista „nemăsurabil aici, măsurabil în altă parte” este limitată la 10 pe fonem |
| 14 | Sunete non-vocale | **ETAPA H / I** | — | — | cere negative reale și CEGIS |
| 15 | Protocolul | **INTEGRAL** | reverificat | `test_stage_d2` | — |
| 16 | Căutare adaptivă / RESUME | **INTEGRAL** | amprenta acoperă etichetele, metadatele, valorile agregate și revizia codului pe fază; manifest verificat; registru SQLite cu cursor; reluare din interiorul căutării; un buget mai mare continuă fără reevaluare (`stage_d.py`) | `test_checkpoint_refuses_*`, `test_a_phase_computed_by_another_algorithm_*`, `test_digests_cover_*`, `test_relation_ledger_continues_*`, `test_an_interrupted_search_resumes_*`; TRAIN: RESUME 54 s, 25 / 26 fișiere identice octet cu octet; o corecție de cod recalculează numai faza ei | — |
| 17 | Păstrarea informației originale | **INTEGRAL** | reverificat: `verify` Float32 / Float64 recuperează PCM exact | `verify` (SNR 301 / 312 dB în Float64) | — |
| 18 | Motorul final | **ETAPA J** | — | — | — |
| 19 | Teste sintetice | **INTEGRAL** | 42 de teste D4 (familii noi, flux complet, checkpoint incompatibil, ledger, perturbare, fază, rezoluții, exclusivitate) | suita completă 542 trecute | GPU / Windows nerulate aici |
| 20 | Documentul | **INTEGRAL** | `ETAPA-D.md` §14, acest registru, `AUDIT.md`, `LIMITARI.md`, `README.md` | — | — |
| 21 | Bootstrap pereche | **INTEGRAL** | reverificat: `cancellation.confirm` → `inference.paired_unit_bootstrap`, IUT, BH | audit: calibrare 48 / 1 000 = 4,8 % sub nul (pe scenariu 4,0–5,5 %; D4 scria greșit 5,3 %) | — |
| 22 | Fără CI înlocuit | **INTEGRAL** | reverificat | `test_stage_d3` | — |
| 23 | Reduceri artificiale | **INTEGRAL** | reverificat; pe TRAIN apar 2 ARTIFICIAL_RESIDUAL_INFLATION și 1 JOINT_REMOVAL | audit `artificial_reduction` (4 cazuri) | — |
| 24 | Trei căi | **INTEGRAL** | reverificat; agregații intră acum în căi | `test_stage_d3` | — |
| 25 | λ | **INTEGRAL** | reverificat | audit `lambda_attenuation_recovered` | — |
| 26 | Stabilitate cu erori dependente | **INTEGRAL** | covarianța ferestrelor suprapuse (GLS, n_eff); inventarul; perturbarea (vezi 11) | vezi 2 și 11 | — |
| 27 | Acoperirea | **INTEGRAL** | familiile noi incluse; acoperirea pe durată (cerința 8) | `test_stage_d3`, `test_coverage_by_duration_*` | — |
| 28 | Contraste | **INTEGRAL** | suprapunerea distribuțiilor (vezi 13) | `test_exclusivity_*` | g–m, g–n, l–ɨ, m–n rămân neseparate |
| 29 | Identitatea fizică / armonice | **INTEGRAL** | amplitudinile seriei, apariția / dispariția periodicității, recurența aperiodică cu BH, intonația, co-evoluția din raportul instantaneu (`harmonics.py`) | `test_harmonic_series_*`, `test_appearance_of_periodicity_*`, `test_co_evolution_*` | intonația este nemăsurabilă la 81–100 % din segmentele armonice; testul de periodicitate tratează segmentele ca independente în unitate (exploratoriu) |
| 30 | Auditul fazei | **INTEGRAL** | 12 proprietăți × 17 transformări × 4 semnale × 2 rezoluții; câștig, canal, zgomot pe 3 niveluri, amplitudine slabă, suprapunere, schimbarea rezoluției; reproductibilitatea în toleranță (`phase_audit.py`) | `test_phase_audit_*` (4); audit `phase_gain_invariant`, `phase_origin_invariant`, `phase_all_properties_audited`, `phase_resolution_reported` | — |
| 31 | Protocolul strict | **INTEGRAL** | reverificat | — | — |
| 32 | Verificarea pe ranguri | **INTEGRAL** | reverificat | `test_outlier_driven_*` | — |
| 33 | Căutare progresivă | **INTEGRAL** | registrul persistent, cursorul, lanțurile iterative (vezi 16) | vezi 16 | — |
| 34 | Ordinea | **INTEGRAL** | implementare → teste → audit → TRAIN → documentare → livrare | — | — |

**Rezumat:**
* 31 de cerințe sunt INTEGRAL;
* 12 este INTEGRAL numai pe identități sintetice, pentru că corpusul nu are identități confirmate;
* 14 (H / I) și 18 (J) aparțin justificat etapelor ulterioare;
* **nicio cerință a etapei D nu mai este PARȚIAL**.

Limitarea etapei C, documentată și nemodificată: `UNRESOLVED` ia dovezi și din ferestrele lungi. Corecția ar schimba etapa C și cere aprobare explicită.

---

## Starea D5 (remedierea C5 + finalizarea D; NEAPROBATĂ)

Detaliile sunt în `docs/REMEDIERE-C5-D5.md`. Cerințele de mai jos sunt punctele 9–25 ale cererii D5,
corelate cu cele 34 de cerințe.

| punct D5 | cerința (34) | starea D5 | unde | teste |
|---|---|---|---|---|
| 9 `LRANK_PAIRS = 4` eliminat | 1, 3 | **INTEGRAL** | `events.LRANK_PAIRS = None` | `test_every_level_ordered_pair_and_every_triplet_is_generated` |
| 10 evenimente de traiectorie căutabile | 2 | **INTEGRAL** | `trajectory.shape_event_list`, `_decided_runs`, `SHAPE_INDEXED` | `test_stage_d5` (4), perturbare: 0 subestimate |
| 11 derivate pe grilă neuniformă | 2, 8 | **INTEGRAL** | `trajectory.pieces`, `component_dynamics` | `test_no_derivative_spans_an_unmeasured_interval` |
| 12 triplete neconsecutive | 3 | **INTEGRAL** | `events` (toate combinațiile) | ca la 9 |
| 13 lanțuri nelimitate, stări distincte | 4, 33 | **INTEGRAL** (sintetic; pe TRAIN lanțurile sunt CONSTANT / INSUFFICIENT, deci 0 extinderi) | `grammar.extend_chains`, stările ±1 / 0 / 2 | `test_chains_extend_beyond_any_rank_distance`, `test_chain_states_are_distinct_and_incomplete_chains_are_counted` |
| 14 proveniența agregaților | 6, 16 | **INTEGRAL** | `context.verify_provenance`, `ContextTable.provenance`, `stage_d` | `test_aggregated_table_is_reused_only_with_verified_provenance` |
| 15 validarea grupurilor în `_match()` | 7 | **INTEGRAL** | `events._group_state`, `GROUP_STATES` | `test_group_correspondence_is_validated_physically`, `test_only_valid_groups_give_group_relations` |
| 16 rezoluții < 4 ms și 128–240 ms | 8 | **INTEGRAL** sintetic; pe corpus raportat (REMEDIERE §5b: 1–2 ms aproape fără puncte, `NONSTATIONARY` 7–9 % la 128–240 ms) | `tests/test_stage_c5b.py`, `scratchpad/c5/fragment.py` | `test_stage_c5b` (22) |
| 17 inventarul gramaticii, rezoluții neadiacente | 10 | **INTEGRAL** | `grammar.inventory`, familiile `(non-adjacent)`, timpii evenimentelor indexate | `test_grammar_inventory_lists_what_no_relation_uses` |
| 18 covarianța și proveniența incertitudinii | 11, 26 | **INTEGRAL**, cu o limită | `grammar.input_correlation`, `trajectory.pair_noise_correlation`, `rho_f` / `rho_L` | `test_inputs_on_shared_samples_carry_their_correlation`, `test_dependent_inputs_use_the_worst_case_propagation`. Limită: `RHO_F = 0,10` nu e valid cu Hann la 8 ms (REMEDIERE §18) |
| 19 `evaluate()`: SE lipsă, numitori, domenii log | 10, 11 | **INTEGRAL** | `grammar.evaluate` | `test_missing_standard_error_is_unknown_not_zero`, `test_each_denominator_is_checked_against_its_own_uncertainty` |
| 20 fiabilitate statistică vs acustică | 21, 24 | **INTEGRAL** | `cancellation.reliability_split` | `test_statistical_and_acoustic_reliability_are_reported_apart` |
| 21 clase rare (exploratoriu) | 13 | **INTEGRAL** (exploratoriu) | `contrasts.rare_label_evidence` | `test_rare_label_gets_an_exploratory_within_unit_path` |
| 22 periodicitate adaptivă, grupată, co-evoluție | 29 | **INTEGRAL** | `harmonics.periodicity_subintervals`, `periodicity_coevolution` | `test_periodicity_state_is_compared_across_resolutions`, testul D4 actualizat |
| 23 tipuri de sensibilitate a fazei, relații compensatoare | 9, 30 | **INTEGRAL** | `phase_audit` (`CATEGORY`, `|diff`, `compensated_by_difference`) | `test_phase_audit_*`, audit `phase_resolution_reported` |
| 24 cheia checkpoint completă, dependențe tranzitive | 16 | **INTEGRAL** | `stage_d.module_closure`, `code_fingerprint`, `context_digest` | `test_phase_fingerprint_covers_transitively_imported_modules`, `test_context_digest_covers_the_provenance` |
| 25 registru cu cursor persistent | 16, 33 | **INTEGRAL** | `RelationLedger.state / target`, `--continue-search` | `test_ledger_cursor_persists_and_continues_without_abandoning_families` |

**Etapa C (Partea I):**
* 1–4 (UNRESOLVED, separarea pe rezoluție, fără dublă numărare, paritate / latență): **INTEGRAL** (C5-A).
* 5–7 (fragmentare, prag absolut, limitele estimatorului): **studiate și raportate**. Două corecții
  propuse schimbă criterii de excludere (testul de coliniaritate raportat la propriul SE; pragul absolut
  dependent de format) și **așteaptă aprobarea**; pragurile nu au fost modificate.
* 8 (teste sintetice 0,5–240 ms): **INTEGRAL**.

**Verificarea finală D5** (după implementare, în ordinea cerută). Detaliile sunt în `REMEDIERE-C5-D5.md`, Partea III.

* **Suita completă:** 615 trecute, 4 omise, 0 eșecuri (D4: 542). `pyflakes` curat.
* **Auditurile:**
  * `stage-d-audit`: 115 / 115 (calibrarea testului pereche 48 / 1 000 = 4,8 %);
  * `measure-audit`: 121 / 121;
  * `surface-audit`: 216 / 216;
  * `verify`: PCM recuperat exact.
* **TRAIN:**
  * 157 505 proprietăți, 21 115 eligibile, 61 224 de relații generate, 6 000 evaluate;
  * 266 de candidați la anulare, 0 confirmați;
  * 96 stabile nativ, din care 77 LABEL pe unitățile reținute;
  * 4 relații stabile nativ confirmate exploratoriu: un singur fenomen, diferența pantei energiei față de 64 ms;
  * perechi: 284 / 288 separate, 278 / 325 acoperite;
  * proveniența agregaților este `VERIFIED`.
* **RESUME:** 42 s, 25 / 25 de fișiere identice. `--continue-search 6000`: 12 000 de relații distincte,
  cursorul 6 000 → 12 000.
* **Rezultat negativ raportat:** la 12 000 de relații, selecția top-40 se schimbă și nu mai rămâne nicio relație
  confirmată. Confirmarea nativă depinde deci de buget.

Etapa D **nu este aprobată**. Etapa E nu a început.

---

## Starea după pașii 1–8 (C6, C7, D6–D10; NEAPROBATĂ, netestată)

Pașii 1–8 au fost **exclusiv implementare**. Verificarea a fost statică: `py_compile`, `pyflakes`, importuri, `grep`
și o scanare AST a parametrilor nefolosiți. Nu s-au scris și nu s-au rulat teste, audituri, benchmark-uri sau TRAIN.
De aceea, după legenda de mai sus, nicio cerință modificată nu poate fi declarată **INTEGRAL**.

Starea folosită aici este **IMPLEMENTAT-STATIC**: funcționalitatea e implementată, este integrată în
`stage-d` / CLI / checkpoint și are consumatori verificați în cod, dar nu are încă teste. Cifrele TRAIN de mai sus
sunt ale D5 (`8ddbff4`) și **nu** descriu codul actual. Rapoartele detaliate sunt în `docs/pasi/PAS-1.md` … `PAS-8.md`.

| # | Cerința | Pas | Starea | Ce s-a schimbat (fișiere) | Ce lipsește |
|---|---|---|---|---|---|
| 1 | Fără limita de 4 componente | 5 | IMPLEMENTAT-STATIC | lanțuri fără `c > b`, identitatea evenimentului (`grammar.py`, `stage_d.py`) | teste |
| 2 | Traiectorii complete | 3 | IMPLEMENTAT-STATIC | diferențe divizate pe timpii reali, toate piesele măsurabile, fără traversarea golurilor (`trajectory.py`, `events.py`) | teste |
| 3 | Relații dinamice | 4 | IMPLEMENTAT-STATIC | grupuri arbitrare pe intersecția reală, traiectoriile relațiilor (`events.py`, `trajectory.py`) | teste |
| 4 | Succesiuni de evenimente | 5 | IMPLEMENTAT-STATIC | simultan / succesiv / incompatibil / insuficient separate; frontieră persistentă (`grammar.py`, `stage_d.py`) | teste |
| 5 | Fără `band_span = 3` | — | INTEGRAL (D4) | neschimbat | — |
| 6 | Suprafața spectrală | 8 | IMPLEMENTAT-STATIC | proveniența agregaților cere toate cheile (`PROVENANCE_KEYS`, `IDENTITY_KEYS`, `ROW_KEYS`), câmpurile de rând pe ambele părți și amprenta codului producător (`context.verify_provenance`); agregații intră în cele trei căi cu verdict acustic UNDETERMINED (`stage_d.property_acoustics`) | teste |
| 7 | Corespondența între rezoluții | 4 | IMPLEMENTAT-STATIC | verificare fizică unu-la-unu / unu-la-mai-multe / mai-multe-la-unu, ambiguitate păstrată (`events.py`) | teste |
| 8 | Toate rezoluțiile | 3 | IMPLEMENTAT-STATIC | proprietăți la toate rezoluțiile eligibile; `resolution_study.minimum_span(kind)` documentat: limita nu depinde de tip (n_eff din autocorelația ferestrei, ca `trajectory._design`) | teste |
| 9 | Faza | 3, 7 | IMPLEMENTAT-STATIC | φ(t) pe piese; clasele de sensibilitate în selecție (`phase_audit.phase_profiles`) | teste |
| 10 | Gramatica | 5 | IMPLEMENTAT-STATIC | familii leneșe, toate familiile măsurabile D (`grammar.py`) | teste |
| 11 | Stabilitatea numerică | 6 | IMPLEMENTAT-STATIC | SE pe rând, NaN / ∞ ≠ MEASURABLE, numitori, domenii (`grammar.py`) | teste |
| 12 | Vorbitor / fonem | — | INTEGRAL (sintetic, D4) | neschimbat | identități reale confirmate |
| 13 | Exclusivitate / foneme rare | 7, 8 | IMPLEMENTAT-STATIC | calea rară (`rare.py`, `stage_d._rare_path`), registru per etichetă, istoric append-only al candidaților (`_rare_history`) | teste |
| 14 | Sunete non-vocale | — | ETAPA H / I | — | — |
| 15 | Protocolul | — | INTEGRAL (D4) | neschimbat | — |
| 16 | RESUME / checkpoint | 8 | IMPLEMENTAT-STATIC | amprenta fiecărei faze conține intrările ei (selecții, sensibilități, clase de fază, `synthetic_audits`, `held_out_independence`, ținte) și digest-urile rezultatelor din amonte, deci dependențele sunt tranzitive (`Checkpoint`, `cached`); `held` se invalidează când se schimbă proprietățile alese prin auditul fazei; proveniența EventSet-ului este verificată (`eventset_provenance`: PCM, interval, configurație, revizii, cod producător, chei obligatorii) și intră în materialul checkpoint-ului; cache-urile C / D refuză intrările scrise de alt cod producător sub aceeași revizie (`provenance.check_producer`) | teste; intrările scrise înainte de gardă se bazează pe revizie + verificarea statică (PAS-8 §5) |
| 17 | Informația originală | — | INTEGRAL (D4) | neschimbat | — |
| 18 | Motorul final | — | ETAPA J | — | — |
| 19 | Teste sintetice | — | **PARȚIAL** | testele din `tests/` nu au fost actualizate în pașii 1–8 și nu au fost rulate | teste pentru tot ce e mai sus |
| 20 | Documentul | 1–8 | **PARȚIAL** | rapoartele `docs/pasi/PAS-*.md` și acest registru | `ETAPA-D.md` nu descrie încă D6–D10 |
| 21 | Bootstrap pereche | — | INTEGRAL (D4) | neschimbat | — |
| 22 | Fără CI înlocuit | — | INTEGRAL (D4) | neschimbat | — |
| 23 | Reduceri artificiale | — | INTEGRAL (D4) | neschimbat | — |
| 24 | Trei căi | 8 | IMPLEMENTAT-STATIC | fiecare element al celor trei căi are trei judecăți separate: statistic, acustic, independența validării (`cancellation.reliability_split` / `validation_independence`, `contrasts.paths`); acoperirea complementară este retestată pe held-out (`contrasts.verify_cover`); `paths.checks` spune pentru fiecare cale dacă a rulat | teste |
| 25 | λ | 6 | IMPLEMENTAT-STATIC | incertitudinea λ propagată (`grammar.py`) | teste |
| 26 | Erori dependente | 6 | IMPLEMENTAT-STATIC | cel mai rău caz al familiei de corelații, fereastra efectivă (`trajectory.py`, `grammar.py`) | teste |
| 27 | Acoperirea | 7 | IMPLEMENTAT-STATIC | stările necunoscute păstrate (`harmonics.py`, `coverage.py`) | teste |
| 28 | Contraste | 7, 8 | IMPLEMENTAT-STATIC | perechile adăugate de fiecare pas al acoperirii păstrate cu direcția (`pairs_added_pairs`) | teste |
| 29 | Armonice | 7 | IMPLEMENTAT-STATIC | valori efective pe subinterval, stări UNKNOWN, nul pe componente (`harmonics.py`) | teste |
| 30 | Auditul fazei | 7 | IMPLEMENTAT-STATIC | toate sensibilitățile în selecție, proprietăți compensate păstrate | teste |
| 31 | Protocolul strict | 8 | IMPLEMENTAT-STATIC | CLI: `provenance="require"`; independența held-out declarată (`COMPROMISED:` / `INDEPENDENT: <justificare>`), raportată ca `DECLARED_INDEPENDENT`, niciodată dedusă din rezultate; diviziunile colectate sunt înregistrate în EventSet | teste |
| 32 | Ranguri | — | INTEGRAL (D4) | neschimbat | — |
| 33 | Căutare progresivă | 5, 7, 8 | IMPLEMENTAT-STATIC | registre persistente (relații, lanțuri, leneșe, grupuri, rare); istoric append-only al selecțiilor și verdictelor (`RelationLedger.history`, `selection_history`); `top`, `bootstrap_budget`, `held_out_features` scoși din cheia checkpoint-ului (sunt intrări de fază), deci o nouă selecție top-40 păstrează registrul și dovezile; statutul istoric (`historical_status`) este separat de validitatea curentă (`current_validity`); CLI expune `--chain-budget`, `--lazy-budget`, `--group-budget`, `--rare-budget`, `--rare-chain-budget`, iar `--continue-search` avansează toate căutările | teste |
| 34 | Ordinea | 1–8 | **ÎN CURS** | implementarea și verificarea statică s-au încheiat | testele, auditurile, TRAIN și documentarea finală urmează (nu au fost cerute în pașii 1–8) |

**Etapa C (pașii 1–2):** INTERFERENCE statistic, prag adaptat formatului, UNRESOLVED pe tot intervalul, calitatea locală
separată de ambiguitatea multirezoluție (`MEASUREMENT_REVISION` / `SURFACES_REVISION` C7). Starea este
IMPLEMENTAT-STATIC, fără teste.

**Rezumat:**
* 10 cerințe au rămas neschimbate față de D4: 5, 12, 15, 17, 21, 22, 23 și 32 sunt INTEGRAL (12 numai pe date sintetice), iar 14 și 18 aparțin etapelor ulterioare;
* 21 de cerințe sunt IMPLEMENTAT-STATIC (1–4, 6–11, 13, 16, 24–31, 33);
* 19 și 20 sunt PARȚIAL;
* 34 este ÎN CURS.

Etapa D **nu este aprobată**.

## Starea după pasul 9 (D11, C8; NEAPROBATĂ, netestată)

Pasul 9 a remediat defectele găsite la verificarea independentă a pașilor 1–8. A fost **exclusiv implementare și verificare statică** (`py_compile`, `pyflakes`, importuri, `grep`, scanare AST). Nu s-au scris și nu s-au rulat teste, audituri, benchmark-uri, TRAIN, VALIDATION sau TEST. Nicio cerință nu trece la INTEGRAL. Detaliile sunt în `docs/pasi/PAS-9.md`.

| # | Cerința | Punct PAS 9 | Starea | Ce s-a schimbat | Ce lipsește |
|---|---|---|---|---|---|
| 6 | Suprafața spectrală | 9 | IMPLEMENTAT-STATIC | amprente comparate exact (64 hex, `compare_fingerprint`), hash-uri PCM validate (`context.verify_provenance`) | teste |
| 10 | Gramatica | 3, 10 | IMPLEMENTAT-STATIC | stările PRESENT / ABSENT / UNMEASURABLE / EXCLUDED în `Columns` și în relații (`relation_states`); orice evaluare primește coeficienții și SE-urile lor (`evaluate_fitted`, `_check_coefficients`) | teste |
| 11 | Stabilitatea numerică | 2 | IMPLEMENTAT-STATIC | `VALUE_STATES` (zero exact / anulare numerică / incertitudine nedeterminată / nedistingibil de zero); rotunjirea este adăugată la SE, niciun rând nu este eliminat | teste |
| 13 | Exclusivitate / foneme rare | 3, 4 | IMPLEMENTAT-STATIC | numitorii prezenței pe rândurile decise; niveluri RESEARCH / DESCRIPTIVE / STATISTICAL / FINAL_CONFIRMATION; mai puțin de 6 unități → INSUFFICIENT_EVIDENCE; proprietăți prin absență; power / lin ajustate (COEFFICIENT_NOT_IDENTIFIABLE); confirmarea finală nerelaxată | teste |
| 16 | RESUME / checkpoint | 6, 9 | IMPLEMENTAT-STATIC | ținte idempotente (`plan` / `begin` / `finish`) pentru relații, lanțuri, familii leneșe, grupuri și calea rară; VERIFIED separat de COMPATIBLE_ASSUMED (`producer_v2`); C8 / D9 → cache-uri noi | teste; o nouă măsurare |
| 24 | Trei căi | 7 | IMPLEMENTAT-STATIC | `verify_cover`: univers, unități, BH și criterii comune reuniunii și celei mai bune proprietăți; reproducerea separată; nicio selecție pe held-out | teste |
| 25 | λ | 10 | IMPLEMENTAT-STATIC | λ / medianele și SE-urile lor sunt obligatorii la evaluare; perturbarea nu mai folosește λ implicit | teste |
| 26 | Erori dependente | 1, 8 | IMPLEMENTAT-STATIC | numitorii compuși sub covarianța efectivă (ρ din `input_correlation`, altfel 1); sita armonică cu erori corelate | teste |
| 27 | Acoperirea | 3 | IMPLEMENTAT-STATIC | `presence_rate_decided` | teste |
| 28 | Contraste | 7 | IMPLEMENTAT-STATIC | `_common_pair_tests`, `separated_alone_common_universe` | teste |
| 29 | Armonice | 8 | IMPLEMENTAT-STATIC | suport temporal comun (intersecția cadrelor), UNKNOWN `no_common_support`, fără interpolare, câmpul `common` | teste |
| 31 | Protocolul strict | 9 | IMPLEMENTAT-STATIC | identitatea datasetului verificată în CLI (`dataset_identity`, `report["dataset_check"]`); `--accept-assumed-cache` este explicit | teste |
| 33 | Căutare progresivă | 5, 6 | IMPLEMENTAT-STATIC | istoric `history_v2` append-only pe etichetă / tip / identitate / revizie / selecție; `--search-request`, `--rare-property-budget` | teste |
| 19 | Teste sintetice | — | **PARȚIAL** | neschimbat: testele nu au fost actualizate sau rulate | PASUL 10 |
| 20 | Documentul | — | **PARȚIAL** | `PAS-9.md` și acest registru | `ETAPA-D.md` nu descrie D6–D11 |
| 34 | Ordinea | — | **ÎN CURS** | implementarea PAS 9 este încheiată | PASUL 10: teste și regresii pentru toate defectele PAS 9 |

**Etapa C (punctul 11):**
* Zgomotul nu mai este tratat automat drept dither independent: limita deterministă a formatului se păstrează, iar condiția Widrow este doar raportată (`DITHER_STATUS = NOT_PROVEN`).
* Formatul dedus este gridul eșantioanelor decodate, nu formatul original confirmat (`FORMAT_INTERPRETATION`).
* `MEASUREMENT_REVISION` este C8, iar `EVENTS_REVISION` este D9.
* Starea este IMPLEMENTAT-STATIC, fără teste.

**Rezumat:**
* Celelalte cerințe păstrează starea de după pașii 1–8.
* Sunt 21 de cerințe IMPLEMENTAT-STATIC, 8 INTEGRAL (5, 12, 15, 17, 21, 22, 23, 32; 12 numai pe date sintetice), 2 aparțin etapelor ulterioare (14, 18), 2 sunt PARȚIAL (19, 20), iar 34 este ÎN CURS.
* Nicio validare experimentală nu este afirmată.

Etapele C și D **nu sunt aprobate**.
