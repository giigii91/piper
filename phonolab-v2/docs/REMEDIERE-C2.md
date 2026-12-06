# Remedierea integrală a etapei C (C2, înainte de etapa D)

Versiunea rămâne 2.6.2 (RESUME compatibil). Reviziile `MEASUREMENT_REVISION`, `SURFACES_REVISION` și `CONTEXT_REVISION` au trecut la `"C4"`. Cheile de măsurare se schimbă, deci rezultatele vechi nu se amestecă cu cele noi (§2).

Nu se folosesc LPC, MFCC, formanți prestabiliți, rețele neuronale, clasificatori comuni sau trăsături scrise de mână pentru anumite foneme. FFT-ul/STFT-ul complex original, reconstrucția și compatibilitatea CUDA SM 5.0 sunt neschimbate (codul nou este numai CPU/NumPy, peste analiza existentă). Toleranțele nu au fost relaxate.

**Etapa D nu a fost începută**, iar etapa 7 CUDA rămâne suspendată. Lucrul se oprește aici și așteaptă aprobarea ta explicită.

Un defect se consideră remediat numai dacă un test îl reproduce pe codul vechi (1ff62f1) și trece pe codul nou. Reproducerile sunt în §0.

| punct | stare | cod | teste |
|---|---|---|---|
| 1. INTERNAL independent de exterior | remediat | `measurement.analyze_interior`, `surfaces.measure_interval` | `test_internal_values_and_states_do_not_depend_on_the_exterior[*]`, `test_internal_dependency_interval_is_inside_the_segment_and_catalogued`, `test_record_analysis_cannot_produce_internal_descriptors` |
| 2. identitatea cache-ului | remediat | `context.measurement_key`, `context.MeasureCache` | `test_metadata_change_reuses_the_acoustics`, `test_changed_audio_with_the_same_name_is_remeasured`, `test_interval_change_recomputes_only_that_interval` |
| 3. matematica și unitățile suprafețelor | remediat | `surfaces.bin_weights/energy_spectrum/floor_energy/spectral_shape` | `test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution[*]`, `test_region_floor_is_compared_in_raw_power_units`, `test_spectral_gradient_uses_only_bins_above_the_floor` |
| 4. derivatele nu traversează goluri | remediat | `surfaces.temporal_derivatives` | `test_temporal_derivatives_never_span_a_gap`, `test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps`, `test_track_slope_is_not_fitted_across_an_interruption` |
| 5. relațiile între rezoluții la același timp fizic | remediat | `surfaces.match_frames`, `surfaces.cross_resolution` | `test_cross_resolution_relations_compare_the_same_physical_times`, `test_peak_persistence_counts_only_times_both_resolutions_measure`, `test_causal_resolutions_are_matched_by_window_centre` |
| 6. stările PRESENT / ABSENT / UNMEASURABLE / EXCLUDED | remediat | `surfaces` (reguli ABSENT, `band_leakage`, `unresolved_coverage`) | `test_low_amplitude_and_unresolved_components_never_become_absent`, `test_absent_requires_every_frame_measurable_and_nothing_flagged`, `test_metadata_fields_roundtrip_and_excluded_rows` |
| 7. statistica | remediat | `context.neighbour_effect`, `context.context_dependence` | `test_pseudo_replication_no_longer_produces_dependence`, `test_a_real_within_recording_effect_is_detected_with_an_interval`, `test_restricted_permutations_keep_the_recording_structure_and_null_calibration`, `test_insufficient_when_the_data_cannot_separate_the_effect` |
| 8. metadate, roundtrip, RESUME | remediat | `context.Segment`, `METADATA_FIELDS`, `ContextTable.save/load` | `test_metadata_fields_roundtrip_and_excluded_rows`, `test_metadata_change_reuses_the_acoustics` |
| 9. streaming cu numărători comparate | remediat | `causal.StreamAnalyzer.analysis_view`, `causal.StreamFrames` | `test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size`, `test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future`, `test_lost_block_restart_equals_a_fresh_stream` |
| 10. auditul numeric pe familii | 201/201 verificări | `phonolab/surface_audit.py`, comanda `surface-audit` | `test_numeric_audit_of_every_descriptor_family_passes` |
| 11. corpusul real, înainte/după | rulat pe TRAIN+VAL (TEST neatins) | §11 | — |
| 12. livrare | arhivă, SHA-256, commit, comenzi | §12–§14 | suita completă |

## 0. Defectele reproduse pe codul vechi și pe cel nou

Același script (`before_after.py`, rezultatele sunt în `docs/rezultate-2.1/etapa-C2/defects-before.json` și `defects-after.json`) a rulat pe 1ff62f1 și pe codul nou.

| defect | 1ff62f1 | C2 |
|---|---|---|
| eroarea energiei (DC + Nyquist + ton), 4 / 16 / 64 ms | 0,185 / 0,185 / 0,185 dB | 1,7·10⁻⁵ / 3,4·10⁻¹² / 2,7·10⁻¹⁴ dB |
| zgomot alb sub pragul brut: regiuni pe cadru | `UNMEASURABLE` (pragul brut comparat cu energie normalizată) | `PRESENT`, 0 regiuni |
| panta energiei peste un gol de 30 ms (adevărul fără gol: 17,37 dB/s) | `PRESENT` 17,28, ajustată peste gol | `UNMEASURABLE` (golul rupe cadrele consecutive) |
| panta centroidului peste același gol | `PRESENT` 4,95 Hz/s | `UNMEASURABLE` |
| schimbarea energiei 4→64 ms pe AM exponențial (exact: +0,02327 dB) | −0,341 dB (intervale de timp diferite) | +0,023267 dB (eroare 7·10⁻⁷ dB) |
| ton la −110 dBFS: stări | 0 PRESENT, 222 UNMEASURABLE | 5 PRESENT (`alive_fraction = 0`), 237 UNMEASURABLE, 0 ABSENT |
| două tonuri în același lob la 8 ms: `track_ratio` | `ABSENT` (fals: componentele există) | `UNMEASURABLE` |
| pseudo-replicare: 24 de înregistrări, nivelul înregistrării corelat cu compoziția vecinilor, **fără** efect de vecin în interiorul înregistrărilor | `context_dependent = True`: p F = 2,1·10⁻⁸, p permutare individuală = 0,005, η² = 0,048 | `NOT_DETECTED`: p = 0,70, η² parțial = 0,0010 [0,0002; 0,0128]; testul naiv, raportat alături, ar da tot 2,1·10⁻⁸ |
| INTERNAL, 8 exterioare diferite ale aceluiași interior: schimbări de stare / valoare | tonuri 7 / 13, zgomot 2 / 6, tranzient 1 / 3, tare 2 / 12, fază 3 / 10, continuare 2 / 13 | 0 / 0 în toate |

## 1. INTERNAL: independența de exterior (punctul 1)

Defectul: `internal` alegea ferestrele din analiza întregii înregistrări. Ferestrele „interioare” aveau marginile pe grila înregistrării, iar urmărirea, verificările de amestec, steagurile și tranzientele foloseau cadre din afara segmentului. Rezultatul: valori și stări diferite pentru același interior.

Remedierea:
- `analyze_interior(samples, sr, config)` analizează **numai** eșantioanele segmentului, pe grila proprie `j·hop`. Sunt admise doar ancorele cu `[first − 1, first + size) ⊂ [0, L)`: fiecare fereastră, plus eșantionul de întârziere al derivatei temporale, este în interiorul segmentului. Timpii sunt relativi la începutul intervalului, iar `Analysis.kind = "interior"`.
- `measure_interval(samples, sr, start, stop, mode, config)` primește înregistrarea întreagă:
  - `internal` analizează interiorul felii;
  - `isolated` analizează felia cu zerouri în afara ei;
  - `context` analizează înregistrarea și descrierea întreagă.
- `interval_descriptors(..., "internal")` refuză orice analiză care nu este `kind == "interior"` sau un interval diferit de `0..durata`. Exteriorul nu mai poate ajunge în modul intern pe nicio cale.
- Clasele de dependență sunt `INTERNAL`, `INTERIOR_ZERO_PADDED` și `CONTEXT_DEPENDENT`. `catalogue()` dă pentru fiecare descriptor:
  - rezoluția: fereastră, hop, bin, semilobul principal;
  - numărul minim de cadre, unitățile, familia;
  - intervalul de dependență.
- Suportul fiecărui interval se stochează în tabel: cadre, cadre vii, `dependency_start_s/stop_s`, `history_start_s/stop_s`, cadrele potrivite ale fiecărei relații.

Teste: 10 exterioare (liniște, tonuri, zgomot, tranzient, ton tare, aceeași frecvență cu altă fază, continuarea exactă a semnalului, lungimi asimetrice):
- pentru `internal` și `isolated`, stări identice și valori identice bit cu bit;
- testul este nevacuu: compară peste 150 de valori PRESENT;
- testul de sensibilitate cere ca modul `context` să se schimbe cu exteriorul, ca dovadă că testul ar detecta dependența.

## 2. Identitatea cache-ului (punctul 2)

Defectul: cache-ul era indexat după nume. Un fișier cu același nume și alt audio refolosea măsurătorile vechi, iar o schimbare de metadate (eticheta, vecinii) forța remăsurarea.

Remedierea: `MeasureCache` (SQLite `measures.sqlite`, tabelele `layouts` și `measures`) cu cheia `measurement_key`, formată din:
- SHA-256 al PCM-ului sursă (canalul folosit), rata de eșantionare, lungimea, numărul de canale și codificarea;
- reviziile `MEASUREMENT/SURFACES/CONTEXT_REVISION`;
- configurația completă de măsurare;
- modul și intervalul `[start, stop)` în eșantioane.

Metadatele nu intră în cheie. Ele se citesc din corpus la fiecare rulare și se alătură măsurătorilor. Se recalculează numai intervalele a căror identitate acustică s-a schimbat. Dacă fișierul sursă se schimbă între încărcare și măsurare, `measure_context` ridică `ContextError`.

Teste:
- o schimbare de etichetă și vecini dă 0 recalculări și metadatele noi în tabel;
- același nume cu alt audio dă o remăsurare;
- mutarea unui singur interval recalculează doar acel interval în modurile afectate.

## 3. Matematica și unitățile (punctul 3)

- **Energie**: ponderi Parseval unilaterale (DC și Nyquist 1, celelalte binuri 2) împărțite la `N Σw²`. Energia unui cadru este media pătratică ponderată cu fereastra (eroare ≤ 10⁻¹² relativ, pentru toate ferestrele). Codul vechi dubla DC și Nyquist: eroare 0,185 dB (§0).
- **Pragul**: pragul brut (`absolute_floor`, în unități de putere brută |X|²) se compară numai cu puterea brută. Pragul în energie este `E_floor = A_f²/2 = 2·absolute_floor/(Σw)²`, unde `A_f` este amplitudinea sinusoidei care atinge pragul brut. Codul vechi compara pragul brut cu energia normalizată. În zgomot slab, regiunile deveneau UNMEASURABLE în loc de 0.
- **Forma spectrală**: centroid, dispersie, asimetrie, aplatizare, entropie, planeitate și pantă dB/octavă se calculează pe spectrul energetic mediu. Gradientul și curbura spectrală (dB/kHz, dB/kHz²) folosesc **numai** binurile peste prag; codul vechi includea binurile de zgomot de calcul.
- **Benzi de octavă**:
  - UNMEASURABLE dacă banda este mai îngustă decât lobul principal (2 × semilobul);
  - ABSENT dacă energia ≤ `E_floor`;
  - PRESENT dacă energia depășește scurgerea maximă din afara benzii, calculată în formă închisă din nucleul ferestrei (`leakage_kernel` ρ[d], `band_leakage`);
  - altfel UNMEASURABLE.
- Unitățile fiecărui descriptor sunt în `SURFACE_CATALOGUE` și `CROSS_CATALOGUE` și apar în `catalogue()`.

## 4. Derivatele nu traversează goluri (punctul 4)

`temporal_derivatives` primește centrele cadrelor, consecutivitatea (`hop` exact) și starea fiecărui cadru:
- pantele și curburile ajustate (energie, centroid) există numai dacă **toate** cadrele intervalului sunt vii și consecutive;
- diferențele pe perechi (flux, deplasarea energiei, deriva centroidului, schimbarea regiunilor) folosesc numai perechi consecutive vii;
- derivata mixtă a suprafeței și fracția de șa folosesc un șablon 3×3 cu diferențe centrale, numai pe puncte peste pragul brut și cu vecini consecutivi;
- pantele traiectoriilor nu se ajustează peste o întrerupere.

Testele:
- un gol de 30 ms face pantele UNMEASURABLE;
- o suprafață pătratică exactă cu goluri neregulate dă derivata mixtă exactă (eroare de rotunjire);
- traiectoria întreruptă nu produce o pantă peste întrerupere.

## 5. Relațiile între rezoluții (punctul 5)

Defectul: relațiile comparau media rezoluției scurte pe intervalul ei cu media rezoluției lungi pe alt interval (ferestrele lungi acoperă alt timp), deci măsurau poziția, nu rezoluția.

Remedierea: `match_frames` potrivește cadrele după centrul ferestrei, în ±hop_lung/2, cu ambele cadre vii. Toate relațiile (schimbarea energiei, a centroidului, a pantei spectrale, a pantelor și curburilor, numărul de traiectorii, persistența vârfurilor, raportul fluxurilor) se calculează pe aceleași momente, iar ajustările folosesc aceiași timpi.

Testele:
- pe AM exponențial, schimbarea energiei 4→64 ms este egală cu termenul exact de netezire al ferestrei, `10·log10(Σw² e^{2ατ}/Σw²)` (eroare 7·10⁻⁷ dB);
- persistența numără numai momentele măsurate de ambele rezoluții;
- în modul cauzal, potrivirea se face după centrul ferestrei, nu după capătul ei.

## 6. Stările (punctul 6)

- **PRESENT**: valoarea există și este măsurată.
- **ABSENT**: o afirmație de absență, permisă numai când fiecare cadru este măsurabil:
  - traiectorii ABSENT numai dacă toate cadrele sunt vii și nu există niciun vârf candidat;
  - traiectorii lungi ABSENT numai dacă nu există niciun punct marcat (amestec, nerezolvat, nestaționar);
  - tranziente ABSENT numai dacă fiecare cadru este testabil (`cadru − lag ≥ 0` și `cadru + lag < n`) și viu;
  - benzi ABSENT numai sub `E_floor` (§3).
- **UNMEASURABLE**: datele nu permit nicio afirmație: prea puține cadre, sub prag, nerezolvat, sau verificarea amestecului nu a putut rula. Un punct de traiectorie este curat numai dacă nu are steaguri **și** verificarea amestecului a rulat, adică o rezoluție mai lungă are un cadru cu același centru ±hop/2 (`unresolved_coverage`). Rezoluția cea mai lungă nu are verificare.
- **EXCLUDED**: segmentul a fost exclus de o regulă de încărcare (poziție nesigură, audio alterat). Rândul este păstrat cu motivul, iar toate valorile lui sunt EXCLUDED.

Nu există praguri artificiale: amplitudinea mică dă UNMEASURABLE, nu ABSENT. Tonul la −110 dBFS are 0 descriptori ABSENT.

## 7. Statistica (punctul 7)

Defectul: un ANOVA one-way pe segmente trata segmentele aceleiași înregistrări ca independente (pseudo-replicare). Diferențele de compoziție a vecinilor între înregistrări (vorbitor, canal) apăreau ca „efecte de vecin”. Lipseau durata, efectul și intervalul de încredere, iar „nedetectat” era raportat ca independență.

Remedierea (`neighbour_effect`, `context_dependence`):
- modelul este `y = media înregistrării + efectul vecinului + β·durată + eroare`:
  - efectele fixe ale înregistrării absorb vorbitorul, canalul și sesiunea;
  - durata este covariabilă în interiorul înregistrării;
  - testul F parțial de tip II este valid pentru grupuri dezechilibrate;
  - totul se calculează din statistici suficiente pe înregistrare;
- p-valoarea prin **permutări restrânse**: etichetele vecinilor se amestecă numai în interiorul fiecărei înregistrări (999 implicit), deci dependența observațiilor aceleiași înregistrări se păstrează;
- **efectul** este η² parțial, cu interval 95% din **bootstrap pe înregistrări** (200 implicit);
- **ipotezele** se verifică pe reziduuri: |asimetrie| ≤ 2, kurtoză în exces ≤ 7, raportul varianțelor grupurilor ≤ 4. Dacă nu sunt îndeplinite, se folosește p-valoarea de permutare;
- **comparații multiple**: Benjamini-Hochberg peste **toate** testele (descriptori × etichete × parte × moduri). Se raportează și numărul Holm (FWER) și, pentru comparație, numărul naiv one-way;
- **verdicte**:
  - `DEPENDENT` (trece BH);
  - `NOT_DETECTED`, cu intervalul efectului. `bounded_below_effect` apare când întregul interval este sub `effect_size` (0,06);
  - `INSUFFICIENT`: mai puțin de `min_sources` (5) înregistrări cu ≥ 2 grupuri de vecini, prea puține grade de libertate, sau vecinul confundat cu durata (R² > 0,9).

Teste:
- pseudo-replicarea nu mai produce DEPENDENT;
- un efect real în interiorul înregistrărilor este detectat, cu interval care nu conține 0;
- permutările păstrează structura pe înregistrare; pe 60 de seturi nule cu niveluri de înregistrare, respingerile la 5% sunt ≤ 8 (≈ 3 așteptate), deci testul nu este anti-conservator;
- datele care nu pot separa efectul dau INSUFFICIENT.

## 8. Metadate și RESUME (punctul 8)

`Segment` și `METADATA_FIELDS` conțin:
- `segment_id`, `label`, `split`;
- `speaker_unit`, `speaker_unit_kind`, `raw_speaker`, `source_client_id`, `source_record_id`;
- `source_pcm_sha256`, `segment_pcm_sha256`;
- `start`, `stop`, `sample_rate`, `prev`, `next`;
- `condition`, `emotion`, `provenance` (JSON), `identity_confidence`, `verification`.

`ContextTable.save/load` păstrează valorile, stările, metadatele, numele suportului și suportul. Testul de roundtrip compară fiecare câmp, inclusiv rândurile EXCLUDED și motivul lor. RESUME folosește `MeasureCache` (§2).

## 9. Streaming (punctul 9)

`StreamAnalyzer.analysis_view()` dă, pentru istoria păstrată, aceleași cadre ca analiza offline cauzală (`StreamFrames`). Descriptorii de suprafață calculați din flux se compară cu cei offline:
- la blocuri de 1, 97 și 1000 de eșantioane;
- pe prefixe: valorile unui prefix nu depind de viitor;
- după pierderea unui bloc: repornirea este egală cu un flux nou.

Fiecare test cere un număr minim de valori PRESENT comparate și raportează numărătorile. Pe semnalul de control: 1386 de valori comparate, 0 diferențe de stare, diferență relativă maximă 5,9·10⁻¹⁶.

## 10. Auditul numeric pe familii (punctul 10)

`python -m phonolab surface-audit --output <dir>` scrie `surface-audit.{json,md}`. Pe CPU Float64: **201 rânduri verificate, 0 eșecuri**, plus 10 rânduri raportate fără limită (valori fizice care depind de lobul principal, documentate ca atare).

| familie | verificări | ce se verifică |
|---|---|---|
| energie | 144 | Parseval unilateral față de domeniul timp pentru fiecare fereastră și rezoluție; A²/2 pentru tonuri; DC + Nyquist |
| formă spectrală | 20 (+4 fizice) | centroid, dispersie, asimetrie, aplatizare, entropie, planeitate, pantă: definiția față de un `rfft` NumPy independent; benzi; gradient/curbură pe binurile peste prag |
| temporal | 17 (+4 fizice) | pantă și curbură de energie, FM: definiția în punctele folosite (limită 60) și eroarea maximă pe punct (limită 150); goluri |
| suprafață | 3 | derivata mixtă, fracția de șa pe suprafețe exacte |
| structuri | 12 | traiectorii, regiuni, vârfuri, tranziente, relații între rezoluții |
| limite | 5 (+2 fizice) | amplitudine mică, lob nerezolvat, interval prea scurt: stările cerute |

`measure-audit` (auditul anterior al instrumentului): 121/121.

Rapoarte: `docs/rezultate-2.1/etapa-C2/surface-audit.{json,md}` și `measure-audit.{json,md}`.

<!-- CORPUS -->
