# Remedierea integrală a etapei C (C2, înainte de etapa D)

Versiunea rămâne 2.6.2 (RESUME compatibil). Reviziile au trecut la `MEASUREMENT_REVISION = "C4"`, `CONTEXT_REVISION = "C4"` și `SURFACES_REVISION = "C5"`. Cheile de măsurare se schimbă, deci rezultatele vechi nu se amestecă cu cele noi (§2).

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
| 6. stările PRESENT / ABSENT / UNMEASURABLE / EXCLUDED | remediat | `surfaces` (reguli ABSENT, `band_leakage`, `unresolved_coverage`) | `test_low_amplitude_and_unresolved_components_never_become_absent`, `test_absent_requires_every_frame_measurable_and_nothing_flagged`, `test_mixture_check_needs_every_longer_resolution`, `test_metadata_fields_roundtrip_and_excluded_rows` |
| 7. statistica | remediat | `context.neighbour_effect`, `context.context_dependence` | `test_pseudo_replication_no_longer_produces_dependence`, `test_a_real_within_recording_effect_is_detected_with_an_interval`, `test_restricted_permutations_keep_the_recording_structure_and_null_calibration`, `test_effect_size_is_the_excess_over_the_null_expectation`, `test_insufficient_when_the_data_cannot_separate_the_effect` |
| 8. metadate, roundtrip, RESUME | remediat | `context.Segment`, `METADATA_FIELDS`, `ContextTable.save/load` | `test_metadata_fields_roundtrip_and_excluded_rows`, `test_metadata_change_reuses_the_acoustics` |
| 9. streaming cu numărători comparate | remediat | `causal.StreamAnalyzer.analysis_view`, `causal.StreamFrames` | `test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size`, `test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future`, `test_lost_block_restart_equals_a_fresh_stream` |
| 10. auditul numeric pe familii | 201/201 verificări | `phonolab/surface_audit.py`, comanda `surface-audit` | `test_numeric_audit_of_every_descriptor_family_passes`, `test_surface_audit_command_writes_strict_json_and_markdown` |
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

Două defecte noi au apărut abia la rularea pe corpusul real, cu prima versiune remediată (C4). Ambele sunt remediate în C5 și au teste care pică pe C4:

| defect găsit pe corpusul real | C4 | C5 |
|---|---|---|
| complex armonic de 140 Hz, segment intern de 50 / 90 / 200 ms: traiectorii la 4 ms | `PRESENT` 1: amestec de armonice raportat ca traiectorie; pe TRAIN, 46% din segmente la 4 ms în modul intern, față de 7% în context | `UNMEASURABLE`. Verificarea de amestec contează numai dacă **toate** rezoluțiile mai lungi acoperă punctul. 8 ms singur nu poate separa armonice aflate la 140 Hz una de alta |
| zgomot pur, 60 de înregistrări × 2 valori, 6 grupuri de vecini | η² parțial median 0,083; 70% din teste ≥ 0,06, deci „material” fără niciun efect | efectul raportat este excesul peste media nulă: median 0,0015 |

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
- **UNMEASURABLE**: datele nu permit nicio afirmație: prea puține cadre, sub prag, nerezolvat, sau verificarea amestecului nu a putut rula.
  - Un punct de traiectorie este curat numai dacă nu are steaguri **și** verificarea amestecului a rulat cu toate dovezile configurației: **fiecare** rezoluție mai lungă are un cadru cu același centru ±hop/2 (`unresolved_coverage`).
  - O rezoluție mai lungă separă numai componente mai depărtate decât propriul lob. Două armonice la 140 Hz distanță sunt în același lob la 4 și la 8 ms, deci doar 32/64 ms le pot separa. În C4 era suficientă acoperirea de către o singură rezoluție mai lungă; defectul a apărut pe corpusul real (§0, §11).
  - Rezoluția cea mai lungă nu are verificare.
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
- **efectul** este η² parțial **minus media lui sub ipoteza nulă** (`eta_squared_excess`), cu intervalul 95% din **bootstrap pe înregistrări** (200 implicit), deplasat cu aceeași valoare:
  - media nulă este media pe permutările restrânse; fără permutări se folosește media exactă Beta(df1/2, df2/2) = df1/(df1+df2), valabilă pentru erori normale;
  - cu multe înregistrări și puține valori pe înregistrare, η² parțial al zgomotului pur este departe de 0. Pe corpusul real, media nulă mediană este 0,088, mai mare decât pragul de efect 0,06;
  - `material` înseamnă DEPENDENT cu exces ≥ `effect_size`;
- **ipotezele** se verifică pe reziduuri: |asimetrie| ≤ 2, kurtoză în exces ≤ 7, raportul varianțelor grupurilor ≤ 4. Dacă nu sunt îndeplinite, se folosește p-valoarea de permutare;
- **comparații multiple**: Benjamini-Hochberg peste **toate** testele (descriptori × etichete × parte × moduri). Se raportează și numărul Holm (FWER) și, pentru comparație, numărul naiv one-way;
- **verdicte**:
  - `DEPENDENT` (trece BH);
  - `NOT_DETECTED`, cu intervalul efectului. `bounded_below_effect` apare când întregul interval este sub `effect_size` (0,06);
  - `INSUFFICIENT`: mai puțin de `min_sources` (5) înregistrări cu ≥ 2 grupuri de vecini, prea puține grade de libertate, sau vecinul confundat cu durata (R² > 0,9).

Teste:
- pseudo-replicarea nu mai produce DEPENDENT;
- un efect real în interiorul înregistrărilor este detectat, cu interval care nu conține 0;
- pe zgomot pur, η² parțial brut are mediana 0,083, iar excesul este centrat pe 0;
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

## 11. Corpusul real: înainte (1ff62f1) și după (C5)

Corpusul `dataset_foneme` are 129 de înregistrări sursă. Rularea folosește TRAIN (3.170 de segmente) și VAL (937); **TEST nu a fost citit**. Statisticile se calculează numai pe TRAIN. Rândurile vechi și cele noi au fost potrivite după fișier: toate cele 3.170 de rânduri TRAIN. Niciun segment nu a fost exclus.

Coloanele:
- 666 de coloane comune;
- 60 de coloane noi: `alive_fraction`, `excluded_peak_fraction`, `unresolved_check_coverage`, `transient_coverage` pe fiecare mod și rezoluție;
- suportul fiecărui interval: cadre, cadre vii, intervalul de dependență, istoria.

Fișiere: `docs/rezultate-2.1/etapa-C2/corpus-real-inainte.json`, `corpus-real-dupa.json`, `corpus-real-dupa-detalii.json`; scripturile `run_ctx.py`, `analyze_c2.py` și `analyze_c2b.py` sunt în același director.

### 11.1 Stări pe mod și rezoluție (TRAIN, media pe cele 38 de coloane comune ale rezoluției; P / A / U în %)

| mod:rezoluție | înainte P / A / U | după P / A / U |
|---|---|---|
| internal:4 ms | 80,3 / 14,4 / 5,3 | 67,9 / 0,2 / 31,9 |
| internal:8 ms | 84,3 / 13,1 / 2,6 | 71,0 / 0,0 / 29,0 |
| internal:16 ms | 90,4 / 9,2 / 0,4 | 74,6 / 0,0 / 25,4 |
| internal:32 ms | 90,4 / 3,2 / 6,4 | 77,4 / 0,0 / 22,6 |
| internal:64 ms | 51,2 / 0,9 / 47,9 | 49,8 / 0,0 / 50,2 |
| isolated:4 ms | 81,4 / 13,4 / 5,3 | 68,9 / 0,2 / 31,0 |
| isolated:16 ms | 90,7 / 9,3 / 0,1 | 79,3 / 0,0 / 20,8 |
| isolated:64 ms | 91,4 / 6,6 / 2,0 | 87,8 / 0,0 / 12,2 |
| context:4 ms | 80,4 / 14,4 / 5,3 | 68,3 / 1,6 / 30,1 |
| context:16 ms | 91,3 / 8,6 / 0,1 | 79,5 / 1,7 / 18,9 |
| context:64 ms | 97,9 / 0,4 / 1,7 | 95,5 / 1,8 / 2,7 |
| internal:x4-8 / x8-16 / x16-32 / x32-64 (P) | 99,4 / 99,9 / 94,9 / 52,9 | 92,4 / 97,0 / 92,1 / 52,2 |
| context:x4-8 / x8-16 / x16-32 / x32-64 (P) | 99,5 / 100,0 / 100,0 / 100,0 | 87,6 / 91,4 / 96,4 / 99,9 |

Tranzițiile de stare pe celulă (TRAIN, coloanele comune), în modul intern:
- A→U 48.094, P→U 72.002, A→P 1.024, P→A 43;
- 493.711 celule au rămas PRESENT și 88.438 au rămas UNMEASURABLE.

### 11.2 Ce s-a schimbat și de ce

1. **ABSENT aproape dispare (≈ 14% → 0–2%) și devine UNMEASURABLE: traiectorii, traiectorii lungi, raport, pante de traiectorii.**
   - Vechea regulă spunea „nicio traiectorie curată = ABSENT”, chiar dacă existau vârfuri marcate (amestec, nerezolvat, nestaționar). Vorbirea are aproape mereu vârfuri, deci „nicio traiectorie curată” înseamnă „nu se poate afirma”, nu „lipsește”.
   - Exemple pe internal: `res4:tracks` 92,1% ABSENT → 0,1% ABSENT și 98,0% UNMEASURABLE; `res4:track_ratio` 99,0% ABSENT → 99,7% UNMEASURABLE.
   - În modul context, ABSENT rămâne posibil pentru tranziente (următorul punct).
2. **Benzile sub lobul principal devin UNMEASURABLE.**
   - La 16 ms, banda 0 (0–125 Hz) trece de la 99,9% PRESENT la 100% UNMEASURABLE: banda este mai îngustă decât lobul (500 Hz).
   - La 64 ms, banda 0 trece în context de la 100% la 35% PRESENT: în restul cazurilor, energia din bandă nu depășește scurgerea calculată din benzile vecine. Fără vocea sub 125 Hz, energia din bandă este scurgere.
   - `internal:res16:band3_rel_db` trece de la 99,9% la 50,1% PRESENT (context: 51,1%). La /i/ scade la 12%: F1 jos, iar banda 500–1000 Hz conține mai ales scurgere din F1. Este o limită de rezoluție, nu o proprietate a fonemului.
3. **Tranzientele în modul izolat: 77,3% → 43,7% PRESENT la 4 ms.**
   - Valoarea nouă este aproape de context (46,1%; înainte tot 46,3%). Exemple pe etichete: /m/ 86% → 22% (context 23%), /b/ 91% → 24% (context 28%), /u/ 86% → 32% (context 35%).
   - Cauza: codul vechi număra un tranzient după `time_s`, chiar dacă fereastra lui era centrată în afara intervalului. Saltul de la zerourile din jurul feliei producea astfel „tranziente” false la margini.
   - Acum un tranzient contează numai pe cadrele selectate (centrul în interval, §5). ABSENT cere ca fiecare cadru să fie testabil, iar cadrele izolate de la margini citesc zerouri.
4. **Tranzientele în context: ABSENT la rezoluții lungi.**
   - La 32 / 64 ms: 28,9 / 3,5% ABSENT → 63,0 / 67,9%; UNMEASURABLE 34,4 / 65,6% → 0,1%.
   - Înregistrarea oferă cadrele de referință din afara segmentului, deci fiecare cadru este testabil, iar absența se poate afirma. Valorile PRESENT sunt neschimbate (36,8 → 36,9% la 32 ms).
5. **Traiectoriile în modul intern scad mult (16 ms: 73,6% → 22,9% PRESENT).**
   - Interiorul are acum numai propriile cadre. Un punct la 16 ms este curat numai dacă și 32, și 64 ms îl acoperă (§6), iar 64 ms nu încape în segmentele sub ~66 ms (50% din TRAIN).
   - În context, aceeași măsură rămâne 71,4%. Diferența internal/context este acum lipsa dovezii, nu o altă valoare.
   - `internal:res32:long_tracks` scade de la 61% la 21%: aceeași cauză, plus faptul că o traiectorie lungă cere puncte curate consecutive în interior.
6. **Relațiile între rezoluții: PRESENT scade la x4-8 (99,4% → 92,4% intern, 99,5% → 87,6% context).** Acum relațiile cer cadre potrivite la același centru, ambele vii. Segmentele scurte nu au suficiente perechi.
7. **Valorile PRESENT (medianele diferențelor |după − înainte|, raportate la IQR-ul vechi, modul context):**
   - < 0,3% din IQR: energie, centroid, dispersie, asimetrie, benzi, pante temporale, deplasarea energiei, traiectorii, tranziente. Diferența vine din ponderile Parseval (DC/Nyquist) și din pragul brut;
   - mai mari, așteptate, pentru descriptorii a căror definiție s-a schimbat:
     - curbura spectrală: 1,45 × IQR, calculată acum numai pe binurile peste prag;
     - derivata mixtă a suprafeței (1,19) și fracția de șa (2,69): șablon central 3×3 pe cadre consecutive vii;
     - schimbarea centroidului (0,78) și schimbarea energiei (0,65) între rezoluții: momente potrivite;
     - fluxul: 0,39, numai pe perechi consecutive vii.

### 11.3 Dependența de vecini (TRAIN, aceleași 16 descriptori × 5 rezoluții + relații, 3 moduri, prev/next)

| | înainte (one-way pe segmente, BH pe mod) | după (efecte fixe de înregistrare + durată, permutări restrânse, BH global) |
|---|---|---|
| internal | 456 / 2375 = 19,2% | 248 / 1689 testabile = 14,7%; 516 INSUFFICIENT |
| isolated | 577 / 2544 = 22,7% | 340 / 1983 = 17,1%; 443 INSUFFICIENT |
| context | 589 / 2598 = 22,7% | 379 / 2030 = 18,7%; 434 INSUFFICIENT |
| prev / next | (pe moduri) 26–32% / 12–14% | 25,5% / 8,5% |

Rezultatele noi:
- Testul naiv one-way, pe aceleași teste noi, cu BH global, ar fi declarat 1.423 de dependențe; cel nou declară 967. 202 dependențe noi nu erau detectate de testul naiv: un efect în interiorul înregistrării, mascat de variația dintre înregistrări.
- Holm (FWER 5%) reține 117 teste.
- Ipotezele testului F (asimetrie, kurtoză, varianțe) sunt îndeplinite numai în 41,2% din teste. Restul folosesc p-valoarea de permutare. F și permutarea concordă la α = 0,05 în 95,5% din teste.
- Efectul: η² parțial median al testelor DEPENDENT este 0,30, iar media nulă mediană 0,088. Excesul median este 0,22, iar limita inferioară mediană a intervalului excesului este 0,11. „Material” (exces ≥ 0,06): 964 din 967.
- NOT_DETECTED nu înseamnă independent. Limita superioară mediană a intervalului excesului este 0,31; numai 13 teste au intervalul întreg sub 0,06.
- INSUFFICIENT: 1.393 de teste, cu sub 5 înregistrări care au ≥ 2 grupuri de vecini. Toate testele pentru /f/, /v/ și /b/ sunt în această categorie. Vechiul test le dădea verdicte (/f/ 8,3%, /v/ 0,9%, /b/ 0% dependente) din segmente ale acelorași câteva înregistrări.
- Pe țintă (internal, dependente / testabile), înainte → după:
  - /r/: 48% → 33%;
  - /s/: 45% → 26%;
  - /i/: 39% → 34%;
  - /t/: 37% → 26%;
  - /a/: 16% → 26%;
  - /e/: 27% → 19%;
  - /u/: 30% → 18%;
  - /n/: 15% → 11%;
  - /k/: 20% → 4%;
  - /m/: 3,5% → 2,3%.

  Scăderea vine din controlul înregistrării: compoziția vecinilor diferă între înregistrări. Creșterea la /a/ vine din efecte în interiorul înregistrărilor pe care variația dintre înregistrări le ascundea.
- Cele mai mari efecte: panta spectrală a lui /ə/ după vecinul precedent (k, r̪, s̪, t̪), η² parțial 0,84–0,91 la 4–32 ms, în toate modurile.
  - Atenție: există doar 9 înregistrări informative din 50, cu 64 de valori, deci efectul nu se poate generaliza.
  - În modul intern efectul există și fără niciun eșantion al vecinului. Este o proprietate a interiorului (coarticulare), nu o scurgere din exterior.

## 12. Teste și benchmark CPU

Suita completă (CPU, Python 3, Linux): **413 trecute, 3 omise (CUDA, fără GPU), 16 subteste trecute**, în 305 s. Noile teste C2 sunt în `tests/test_stage_c2.py` (30 de funcții, 36 de cazuri cu parametrizări), iar testele de context au fost actualizate în `tests/test_stage_c_context.py` (19 funcții, 25 de cazuri). `pyflakes phonolab tests` nu raportează nimic.

### Benchmark CPU

Intel Xeon 2,1 GHz, 4 vCPU, `OMP_NUM_THREADS=1`, timp CPU, cel mai bun din 2 rulări. Sursă sintetică de 3 s, 30 de segmente de 100 ms, configurația implicită (4–64 ms).

| | 1ff62f1 | C5 |
|---|---|---|
| internal, 30 de segmente | 17,15 s | 7,22 s (analiza numai a interiorului) |
| isolated, 30 de segmente | 10,39 s | 10,43 s |
| context, 30 de segmente | 16,96 s | 15,65 s |
| streaming cauzal, 3 s + `analysis_view` | — | 13,49 s |
| corpus real TRAIN+VAL, 3 moduri, 4 procese | 1.380 s | 1.446 s |
| RESUME pe același cache | — | 2,8 s (12.321 refolosite, 0 recalculate) |
| dependența de vecini | 24 s (7.517 teste, 199 permutări, fără bootstrap) | 105 s (7.095 teste, 999 permutări + 200 bootstrap) |

Fișier: `docs/rezultate-2.1/etapa-C2/benchmark-cpu.json`.

## 13. Comenzi PowerShell (Windows)

Din directorul `phonolab-v2`, cu mediul Python activ:

```powershell
# 1. teste: toată suita, apoi numai remedierile C2
python -m pytest -q
python -m pytest -q tests\test_stage_c2.py tests\test_stage_c_context.py

# 2. auditul numeric pe familii (201 verificări) și auditul instrumentului (121)
python -m phonolab surface-audit --output runs\audit-suprafete
python -m phonolab measure-audit --output runs\audit-masurare

# 3. corpusul real, TRAIN + VAL (TEST este refuzat); RESUME după identitatea PCM
$env:OMP_NUM_THREADS = "1"
python -m phonolab context --dataset .\dataset_foneme --cache runs\context-cache-c5 --output runs\context-c5.npz --workers 4

# 4. raportul: moduri și dependența de vecini (numai TRAIN)
python -m phonolab context-report --table runs\context-c5.npz --output runs\context-raport-c5.json --min-group 10 --permutations 999 --bootstrap 200 --min-sources 5

# 5. a doua rulare pe același cache: nimic nu se recalculează
python -m phonolab context --dataset .\dataset_foneme --cache runs\context-cache-c5 --output runs\context-c5.npz --workers 4
```

Cache-ul vechi (`runs\context-cache`) nu se refolosește: cheile conțin reviziile C4/C5.

Din C3, `context-report` nu mai are `--min-sources` (înlocuit de `--min-clusters` / `--min-group-clusters`), iar `--permutations` este alias pentru `--bootstrap`. Comenzile actuale sunt în [REMEDIERE-C3 §8](REMEDIERE-C3.md).

## 14. Limitări și ce nu a fost testat

- **GPU (Quadro M1000M, SM 5.0) și Windows:** codul nou nu a fost rulat pe ele. Codul de suprafețe este numai NumPy pe CPU; calea CUDA nu a fost atinsă.
- **Unitatea de vorbitor:** este înregistrarea sursă. Efectele fixe de înregistrare absorb vorbitorul, canalul și sesiunea împreună, iar testul nu le poate separa.
- **Puterea statistică:**
  - 1.393 de teste sunt INSUFFICIENT;
  - intervalul bootstrap pe înregistrări este larg: limita superioară mediană a excesului este 0,31 la NOT_DETECTED;
  - bootstrap-ul percentil al lui η² este el însuși deplasat; excesul îl corectează numai aproximativ (aceeași medie nulă scăzută din ambele capete).
- **Ipotezele F:** sunt îndeplinite în 41% din teste. Restul folosesc permutarea restrânsă, iar înregistrările cu o singură valoare nu contribuie la ea.
- **Modul intern:**
  - la 64 ms, 50% din segmentele TRAIN nu au nicio fereastră internă (UNMEASURABLE);
  - traiectoriile la 4–16 ms sunt aproape mereu UNMEASURABLE în segmentele scurte, fiindcă verificarea de amestec cere și 32/64 ms. Este o limită fizică (rezoluția), nu o absență.
- **Benzile mai înguste decât lobul principal:** sunt UNMEASURABLE (banda 0 la 4–32 ms, benzile 0–4 la 4 ms).
- **Relațiile între rezoluții:** cer cadre potrivite și vii. În segmentele scurte, x32-64 rămâne fără perechi în ~48% din cazuri.
- **Streaming:** echivalența cu analiza offline cauzală este testată pe semnale sintetice (blocuri 1 / 97 / 1000, prefix, bloc pierdut). Nu a fost rulat un flux real de microfon.
- **Ce nu s-a făcut:**
  - etapa D: separarea vorbitor / fonem, profilurile fonetice, descoperirea invarianților;
  - etapa 7 CUDA.

  Ambele așteaptă aprobarea ta explicită.
