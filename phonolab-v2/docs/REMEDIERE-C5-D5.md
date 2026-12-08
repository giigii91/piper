# Remedierea etapei C (C5) și finalizarea etapei D (D5)

Stare: **implementat, testat, auditat, rulat pe TRAIN. Etapa D NU este aprobată. Etapa E nu a început.
Etapa 7 CUDA nu a fost continuată.** Nicio rulare nu a folosit VALIDATION sau TEST (tabelul C5 este
măsurat numai pe `--split train`; D refuză orice altă partiție).

Revizii: `MEASUREMENT_REVISION = C5`, `TRAJECTORY_REVISION = D5`, `EVENTS_REVISION = D5`,
`CONTEXT_REVISION = C4` (tabelul își poartă acum proveniența). Cache-urile C4/D4 nu se refolosesc.

Corpusul (`dataset_foneme`) rămâne **UNVERIFIED** (etapa B): rezultatele pe TRAIN sunt exploratorii.

---

## Partea I — etapa C (C5)

### 1. UNRESOLVED (remediat în C5-A, `phonolab/crossres.py`)

Regula C4 marca un punct `UNRESOLVED` imediat ce o rezoluție mai lungă arăta două vârfuri curate în lobul
lui. Astfel o glisare, un vibrato, o modulație de amplitudine, un salt de fază sau două tonuri succesive (o
singură componentă la un moment dat) își pierdeau punctele. C5 cere o **dovadă**:

* **reziduul de lob** al rezoluției scurte (analiză prin sinteză, overlap-add), văzut cu fereastra lungă:
  conținut pe care sinusoida măsurată nu îl explică, localizat în fereastra punctului → `MIXTURE` →
  `UNRESOLVED`;
* **linii staționare** rezolvate de fereastra lungă care nu aparțin punctului; un tipar simetric centrat pe
  punct = modulație (nu amestec);
* statusuri **pe rezoluție** (`none / single / explained / elsewhere / ambiguous / crossing / mixture /
  modulation`), păstrate separat în `track.cross` și nefuzionate cu calitatea locală. `CROSSING` și cazurile
  ambigue → flag nou `AMBIGUOUS` (128).

### 2. Informația fiecărei rezoluții rămâne separată

Flagurile locale (`flags & ~CROSS_FLAGS`) rămân separate de dovada fiecărei rezoluții mai lungi
(`crossres.unpack`).

`tests/test_stage_c5.py::test_local_measurements_do_not_depend_on_other_resolutions`: măsurătorile locale
sunt identice bit cu bit cu sau fără celelalte rezoluții.

### 3. Fără dublă numărare

Pentru fiecare rezoluție lungă se examinează **un singur cadru**: cel al cărui centru e cel mai apropiat de
punct, în limita a jumătate de hop. Aceeași componentă din două cadre vecine nu mai e numărată de două ori
(`test_each_point_counts_one_frame_per_longer_resolution`). O rezoluție aproape identică nu adaugă nicio
afirmație de amestec (`test_a_nearly_identical_resolution_adds_no_mixture_claim`).

### 4. Paritate offline / streaming, cauzalitate, latență

Aceeași regulă rulează offline, cauzal și în streaming, cu paritate exactă, inclusiv `available_s` și
`onset_available` determinist. Memoria rămâne limitată.

Raportul de latență separă:
* măsurarea locală, disponibilă după fereastra proprie;
* confirmarea multirezoluție, disponibilă după ce reziduul ferestrei lungi este complet.

Testele: `test_causal_engine_applies_the_offline_rule`, `test_stream_equals_offline_causal_with_flags_and_statuses`,
`test_available_sample_covers_the_residual`, `test_latency_report_separates_local_measurement_from_confirmation`.

### 5. Studiul fragmentării (TRAIN, 200 de segmente, 27 de etichete, 84 de surse, seed 7)

Scripturi: `scratchpad/c5/fragment.py` (C4 vs C5) și `scratchpad/c5/track_ends.py` (cauza fiecărei rupturi /
fiecărui capăt). Rezultate: `docs/rezultate-2.1/etapa-C5/`.

**Lungimea pieselor de traiectorie în interiorul segmentelor.** Mediana ponderată cu punctele, în ms
(hop = 1 ms):

| fereastră | C4 | C5 |
|---|---|---|
| 4 ms | 4 | 3 |
| 8 ms | 4 | 3 |
| 16 ms | 7 | 3 |
| 32 ms | 7 | 4 |
| 64 ms | 5 | 5 |

Mediana „6–9 ms” din raportul anterior se referea la aceste piese la ferestrele de 16–32 ms ale C4. În C5 sunt
mai scurte, pentru că rezoluțiile scurte păstrează acum mult mai multe puncte.

**Puncte la rezoluțiile scurte.** C5 nu mai elimină modulațiile, deci păstrează mult mai multe puncte:

| fereastră | puncte C4 | puncte C5 | fracția curată C4 | fracția curată C5 |
|---|---|---|---|---|
| 4 ms | 64 | 1067 | 0,48 | 0,76 |
| 8 ms | 346 | 2574 | 0,49 | 0,78 |
| 16 ms | 1855 | 5863 | 0,40 | 0,77 |
| 32 ms | 10351 | 15277 | 0,53 | 0,79 |

**Cum se termină o serie curată** (C5, 32 ms): capătul pistei 59 %, gol de cadre 36 %, capătul
segmentului 6,5 %, `UNRESOLVED` 1,3 %, `AMBIGUOUS` 1,0 %. Flagurile între rezoluții mai explică doar
1–2 % din capete, față de 3,4–6,8 % în C4.

**De ce se rup / se termină pistele** (`track_ends.py`, primul cadru fără punct, în poarta propriei
predicții). Cotele sunt din rupturi / capete:

| fereastră | EXCLUDED: interference | BELOW_SNR | MERGED | NO_MAXIMUM | restul |
|---|---|---|---|---|---|
| 4 ms | 73 % / 53 % | 21 % / 37 % | 0,5 % / 1,2 % | 3 % / 6 % | < 3 % |
| 8 ms | 89 % / 73 % | 7 % / 20 % | 1 % / 2 % | 2,5 % / 4 % | < 1 % |
| 16 ms | 92 % / 82 % | 5 % / 11 % | 2 % / 4 % | 1 % / 2 % | < 1 % |
| 32 ms | 90 % / 78 % | 3 % / 7 % | 5,5 % / 13 % | 1 % / 1 % | < 1 % |
| 64 ms | 84 % / 66 % | 3 % / 5 % | 10 % / 28 % | 1 % / 1 % | < 1 % |

**Cauza dominantă este flagul `INTERFERENCE`.** El se pune când coliniaritatea punctelor reasignate ale
binilor k−1, k, k+1 depășește toleranța fixă 0,002. Același flag apare și pe **un singur ton în zgomot alb**
(`scratchpad/c5/collin.py`, 1000 de vârfuri pe celulă). Rata de alarmă falsă:

| SNR semnal | 4 ms | 8 ms | 16 ms | 32 ms | 64 ms |
|---|---|---|---|---|---|
| 10 dB (SNR vârf 23–36 dB) | 54,6 % | 42,7 % | 28,9 % | 15,7 % | 6,8 % |
| 15 dB | 32,0 % | 20,4 % | 9,1 % | 4,3 % | 5,5 % |
| ≥ 25 dB | ≤ 4 % | ≤ 4 % | ≤ 2 % | ≤ 2 % | ≤ 2 % |

**Concluzie.** Fragmentarea reală e dominată de o **limită a estimatorului**, nu de una fizică. Toleranța fixă
de coliniaritate nu ține seama de zgomotul punctelor reasignate, iar la SNR moderat semnalează ca
„interferență” și un ton singur. Remedierea principială este un test de coliniaritate raportat la propria lui
eroare standard (zgomotul reasignării), adică un test statistic în locul unei toleranțe fixe. Ea **schimbă
criteriul de excludere**, deci nu am aplicat-o fără aprobarea explicită. Pragul nu a fost modificat.

`MERGED` crește cu fereastra: la 64 ms două componente apropiate intră în același lob, o limită fizică a
rezoluției. `BELOW_SNR` scade cu fereastra: câștigul de procesare crește.

### 5b. Rezoluțiile 1, 2, 4, 16, 64, 128 și 240 ms pe corpus (`frag_wide`)

TRAIN, 100 de segmente, 63 de surse, aceeași configurație de măsurare C5 cu setul de rezoluții
(1, 2, 4, 16, 64, 128, 240) ms. Timp: 5 927 s pe un fir. Rezultate:
`docs/rezultate-2.1/etapa-C5/frag_wide.json`.

| fereastră | puncte în segmente | fracție curată | piesă: mediana ponderată (p25–p75) ms | `UNRESOLVED` | `AMBIGUOUS` | `NONSTATIONARY` | panta finită |
|---|---|---|---|---|---|---|---|
| 1 ms | 31 | 1,00 | 1 (1–1) | 0 | 0 | 0 | 0 |
| 2 ms | 174 | 0,94 | 2 (1–3) | 10 | 1 | 0 | 0 |
| 4 ms | 515 | 0,68 | 3 (1–8) | 109 | 57 | 1 | 4 |
| 16 ms | 2 636 | 0,79 | 3 (1–6) | 415 | 123 | 5 | 78 |
| 64 ms | 10 082 | 0,77 | 6 (2–14) | 1 834 | 324 | 226 | 2 728 |
| 128 ms | 14 016 | 0,82 | 8 (3–16) | 1 426 | 240 | 1 001 | 6 072 |
| 240 ms | 21 979 | 0,91 | 11 (3–26) | 0 | 0 | 2 033 | 12 727 |

Ce se vede:

* **1 și 2 ms aproape nu produc puncte.** La 16 kHz, lobul principal e de câteva kHz, iar vorbirea are
  puține componente izolate atât de late. Este o limită fizică, nu un defect: rezoluția există, iar ce
  măsoară e raportat.
* **Panta (derivata frecvenței) nu e măsurabilă la 1–4 ms.** Piesele au 1–3 cadre.
* **Piesele cresc cu fereastra:** 3 → 6 → 8 → 11 ms (mediană ponderată).
* **`UNRESOLVED` și `AMBIGUOUS`** apar numai unde există o rezoluție mai lungă care să le dovedească. La
  240 ms (cea mai lungă) sunt 0 prin construcție, iar fracția curată mai mare de acolo nu înseamnă
  calitate mai bună.
* **Aceeași fereastră de 64 ms are fracție curată diferită în cele două studii:** 0,97 ca cea mai lungă
  rezoluție în §5, 0,77 când există 128 și 240 ms. Asta confirmă că flagurile între rezoluții sunt dovezi
  ale rezoluției mai lungi, nu proprietăți locale.
* **`NONSTATIONARY` crește puternic la 128–240 ms** (7 % și 9 % din puncte): fereastra depășește durata de
  staționaritate a vorbirii, o limită fizică.
* **Fără `INTERFERENCE` în piese.** Punctele cu acest flag sunt excluse din piste (`EXCLUDED`), deci nu apar
  în piese. Efectul lor asupra rupturilor e cel din tabelul cauzelor de mai sus.

### 6. Pragul absolut −100 dBFS

Scripturi: `scratchpad/c5/amplitude.py` (TRAIN, 60 de segmente, câștig 0 / −20 / −40 dB) și
`amplitude_syn.py` (ton de 1000,3 Hz la −60…−140 dBFS, float / PCM24 / PCM16, în liniște și în zgomot
−20 dB).

* **Pe corpus, la câștig 0 dB**, pragul aproape nu acționează: 0,07–1,8 cadre-segment active din 60.
  Diferența de vârfuri curate cu / fără prag este de 0–0,4 %.
* **La câștig −20 / −40 dB** pragul elimină vârfuri reale din cele curate:
  * −20 dB: −2,4 % (4 ms), −4,7 % (16 ms), −7,7 % (64 ms);
  * −40 dB: −25 %, −32 % și −45 %.

  Un prag absolut nu este invariant la câștig. Proprietățile relative (rapoarte, diferențe în dB) nu depind de el doar cât timp
  nu taie.
* **Sintetic:**
  * în float și PCM24, −100 dBFS elimină tonuri reale de la −85 dBFS în jos, unde fără prag nu apare niciun
    vârf curat fals;
  * în PCM16, fără prag apar vârfuri curate false din cuantizare: 33–1308 per celulă, de la −60 dBFS în jos;
    cu prag, niciunul.

**Concluzie.** Criteriul fizic este **zgomotul de cuantizare al formatului** (PCM16 ≈ −101 dBFS/eșantion,
PCM24 ≈ −149, float: niciunul), nu o constantă unică. −100 dBFS corespunde PCM16, adică formatul
corpusului. Pentru alte formate e prea strict. Implicitul nu a fost schimbat; propunerea (prag dependent de
format, din `sample_format`-ul sursei) așteaptă aprobarea.

### 7. Limitele estimatorului vs limitele fizice

| limită | tip | dovadă |
|---|---|---|
| fereastra de 8 eșantioane (0,5 ms) nu măsoară nimic: lobul principal acoperă toată banda | fizică (principiul incertitudinii) | `test_half_millisecond_window_measures_nothing` |
| hann 1 ms măsoară numai banda 2–6 kHz; blackman-harris 1 ms, nimic | fizică (lățimea lobului) | `test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed` |
| două tonuri la 80 Hz într-o fereastră de 4 ms singură: puncte „curate” | fizică pentru o rezoluție; detectată numai cu dovezi multirezoluție | `test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence` |
| `INTERFERENCE` pe un ton singur la SNR moderat | **estimator** (toleranță fixă) | §5 |
| prag absolut fix pentru orice format | **estimator / convenție** | §6 |
| `MERGED` la ferestre lungi | fizică (rezoluția în frecvență) | §5 |
| `RHO_F = 0,10` cu Hann 8 ms la SNR mare | **estimator** (corelația erorilor depinde de fereastră) | §D-18 |

### 8. Teste sintetice cu adevăr cunoscut, 0,5–240 ms

`tests/test_stage_c5b.py` (22) și `scratchpad/c5/resolutions.py`. Toate rezoluțiile 0,5, 1, 2, 4, 8, 16, 32,
64, 128 și 240 ms sunt testate singure și în multirezoluție, cu ferestrele hann și blackman-harris:

* **ton de 1000,3 Hz:** ≥ 95 % din cadre curate, eroarea mediană < 0,01 Hz la fiecare rezoluție
  utilizabilă (la 240 ms: < 0,001 Hz);
* **chirp 2000→5000 Hz:** frecvența instantanee la timpul reasignat, eroarea mediană < 0,05 Hz pentru
  4–240 ms (blackman-harris);
* **pereche 1000 + 1080 Hz:**
  * nerezolvată la 4 ms (singură apare curată: limită);
  * în multirezoluție, toate punctele de 4 ms sunt semnalate;
  * la 64 ms ambele tonuri sunt măsurate curat;
* **reconstrucția STFT** (overlap-add) pe toate rezoluțiile: eroare ≤ 1,8·10⁻¹⁵ (testul cere < 10⁻¹²).

Rezoluțiile reale 1, 2, 128 și 240 ms pe corpus (`frag_wide`) sunt raportate în §5b.

---

## Partea II — etapa D (D5)

### 9. `LRANK_PAIRS = 4` eliminat

`events.LRANK_PAIRS = None`: perechile pe rangul de nivel acoperă toate componentele sigure.

Tripletele acoperă **toate combinațiile** de 3 componente sigure (`itertools.combinations`), nu doar
consecutive.

Teste: `test_every_level_ordered_pair_and_every_triplet_is_generated`.

### 10. Evenimente de traiectorie căutabile

`trajectory.shape_event_list` listează **toate** evenimentele traiectoriei, fiecare cu timpul lui și cu
limita de timp, fără să păstreze doar primul sau evenimentul global. Pentru f, L și relațiile de pereche
lr / dL / df, trăsăturile indexate sunt (`SHAPE_INDEXED`):

* maxime și minime: `<q>max<k>_t / _t_se / _v / _v_se`;
* inflexiuni: `<q>inf<k>_t / _t_se`;
* intervale: `<q>run<k>_dir / _t / _t_se / _dur / _dur_se / _rate / _rate_se`.

**Identitatea intervalelor sub zgomot** (corectat în această rundă, după un eșec al testului de perturbare):

* Un interval există numai unde un pas decide clasa cu `|z| > 3 + 2` (marja de identitate: în altă
  realizare de zgomot pasul rămâne decis cu ~98 %).
* „Stabil” cere ≥ 3 pași consecutivi cu `|z| < 1` și o variație totală sub 1σ. Un singur pas mic este ce
  arată orice punct de întoarcere.
* Pasul de la marginea traiectoriei nu decide singur.
* Pașii ambigui nu creează și nu despart intervale: ei **localizează limitele**. Limita are timpul la mijlocul
  zonei ambigue și o limită de jumătate de zonă plus jumătate de fereastră.
* SE-ul ratei include schimbarea pantei când capetele se mută în zona lor sau cu jumătate de fereastră.

Studiul de perturbare (vibrato / staționar / glisare, 16 și 32 ms, 10 realizări, 4 semințe) dă
**0 trăsături subestimate**. Înainte de corecție erau 172 (raport până la 62×).

Teste: `test_every_extremum_inflection_and_interval_is_listed_with_its_time`, `test_no_event_is_claimed_within_the_noise`,
`test_intervals_exist_only_where_a_step_decides_them`, `test_propagated_standard_errors_are_never_anti_conservative_under_noise`.

### 11. Derivate pe grilă neuniformă

Derivatele (GLS, ordinele 1–3) se calculează **numai în interiorul unei piese măsurabile continuu**
(`trajectory.pieces`): un salt de peste o fereastră între cadre măsurate nu e acoperit de nicio fereastră
măsurată. Se folosește piesa cu cea mai multă informație, pe timpii ei reali.

Trăsături noi: `pieces_count`, `fs_t` / `Ls_t` (timpul centrului) și `fs_ub` / `Ls_ub` (limita demonstrată
a ratei: |d1| + 2 SE).

Teste: `test_no_derivative_spans_an_unmeasured_interval`, `test_pieces_split_where_no_window_covers_the_interval`.

### 12. Triplete neconsecutive

Vezi §9.

### 13. Lanțuri nelimitate cu stări distincte

`grammar.extend_chains` ia **fiecare continuare**, nu doar una. Starea unui lanț este:

* ±1: strict ordonat;
* 0: toate evenimentele simultane;
* 2: mixt.

Motivele de refuz sunt `CHAIN_INCOMPLETE`, `CHAIN_MIXED` și `CHAIN_SIMULTANEOUS`.

Teste: `test_chains_extend_beyond_any_rank_distance`, `test_chain_states_are_distinct_and_incomplete_chains_are_counted`.

### 14. Proveniența descriptorilor agregați

`ContextTable.provenance` cuprinde:
* reviziile de măsurare, suprafețe și context;
* configurația și modurile;
* identitatea PCM a fiecărei surse (SHA-256).

`context.verify_provenance` recalculează `measurement_key` pe fiecare rând și întoarce una dintre stările
`VERIFIED`, `PROVENANCE_MISSING`, `REVISION_CHANGED`, `UNKNOWN_SOURCE`, `KEY_MISMATCH` sau
`SEGMENT_MISMATCH`.

D folosește valorile agregate **numai** dacă starea este `VERIFIED`. Altfel raportează
`aggregated.status = PROVENANCE_…` și nu le analizează. Proveniența intră și în cheia checkpoint-ului
(`context_digest`).

Teste: `test_aggregated_table_is_reused_only_with_verified_provenance`, `test_context_digest_covers_the_provenance`.

### 15. Validarea fizică a grupurilor în `events._match()`

O corespondență unu-la-mulți sau mulți-la-unu între rezoluții este un **grup**. Grupul primește o stare
(`GROUP_STATES`):

* `SIMULTANEOUS_PIECES`: piesele unui „unu-la-mulți” se suprapun în timp cu peste 2 × jumătate de fereastră,
  deci nu sunt fragmente succesive ale aceleiași componente;
* `SUCCESSIVE`: membrii unui „mulți-la-unu” nu se suprapun, deci nu formează un amestec simultan;
* `RESOLVABLE`: membrii sunt depărtați mai mult decât rezoluția ferestrei lungi plus 2 SE, deci fereastra
  lungă i-ar fi separat;
* `ENERGY_EXCESS` / `ENERGY_DEFICIT`: puterea componentei unice iese din limitele energetice ale
  membrilor:
  * limita superioară este suma puterilor (mediana nivelului unei sume care bate este suma puterilor);
  * limita inferioară este Σ p_k·g_k², cu g = răspunsul ferestrei la abaterea de frecvență;
  * toleranța este 3·hypot(SE);
* `VALID`: niciuna dintre stările de mai sus.

Relațiile de grup `glf / gdL / slf` se emit **numai** pentru grupurile `VALID`. Starea fiecărui grup este o
trăsătură (`gvalid`, `svalid`), iar numărul de membri apare mereu (`gn_count`, `sn_count`).

Teste: `test_group_correspondence_is_validated_physically`, `test_only_valid_groups_give_group_relations`.

### 16. Rezoluții < 4 ms și 128–240 ms pe corpus

Sintetic: §8. Pe corpus: §5b (`frag_wide`, 1, 2, 4, 16, 64, 128 și 240 ms; 100 de segmente).

### 17. Inventarul gramaticii și relații între rezoluții neadiacente

* Relațiile între rezoluții (`diff`) se generează pentru **toate** perechile de rezoluții. Perechile
  neadiacente au familia proprie `… (non-adjacent)`.
* Relații noi pentru evenimentele indexate:
  * „indexed event timing”: același eveniment la componente diferite, raportat la durată;
  * „frequency-level event coupling”: `(L<eveniment>_t − f<eveniment>_t) / durată`.
* `grammar.inventory` este scris în registru. El cuprinde:
  * relațiile pe operator și pe familie (generate, propagate, cu incertitudine nedeterminată);
  * intrările folosite;
  * trăsăturile și proprietățile care nu intră în nicio relație;
  * familiile negenerate, cu motivul.

Teste: `test_grammar_inventory_lists_what_no_relation_uses`.

### 18. Covarianța și proveniența incertitudinii

* **SE lipsă ≠ zero.** Un SE lipsă este NaN, deci relația are incertitudine nedeterminată, niciodată
  „exactă”.
* **Corelația erorilor între intrări** (`grammar.input_correlation`). Două componente ale aceleiași
  rezoluții și moduri au coeficienți STFT corelați prin scurgerea spectrală:

  ρ = |Σ w₁ w₂ e^{−i2πΔf t}| / √(Σw₁² Σw₂²)

  Pentru frecvență se folosește fereastra derivată. Corelația intră în SE ca termen încrucișat cu semnul cel
  mai defavorabil, 2ρ·v_g·v_h, între grupuri de dependență. Cu frecvența necunoscută, ρ = 1 (conservator).
  Pentru 400 Hz la 64 ms, ρ ≈ 4·10⁻⁴.
* **Perechile** emit `rho_f` și `rho_L`, iar lr / df / dL folosesc √(x² + y² + 2ρ|xy|).
* **Validitatea `RHO_F = 0,10`** (`scratchpad/d5/rho_f.py`): 216 celule cu 4 semnale, 2 ferestre, 3
  rezoluții (8 / 32 / 128 ms), 3 SNR (15 / 25 / 40 dB) și 16 realizări. Raportul împrăștiere / SE:

  | RHO_F | mediană fs | p90 fs | celule > 1,5 (fs / fc) |
  |---|---|---|---|
  | 0 | 0,81 | 2,18 | 16 / 14 |
  | **0,10** | 0,51 | 1,15 | **3 / 3** |
  | 0,20 | 0,48 | 1,14 | 4 / 3 |

  **Toate cele 6 celule subestimate la 0,10 sunt cu fereastra Hann.** Cele mai multe sunt la 8 ms și SNR
  40 dB (până la 3,2×); există un caz de 11,6× la 8 ms / 15 dB pe traiectoria neliniară, unde selecția
  cadrelor schimbă identitatea punctelor. **Cu blackman-harris (implicitul) niciuna din 108 celule nu
  depășește 1,5.** Concluzie: 0,10 este conservator pentru fereastra implicită, dar **nu** este valid
  universal. Cu Hann la ferestre scurte SE-ul pantei poate fi subestimat. Limita este documentată, nu
  ascunsă.

### 19. `grammar.evaluate()`: SE lipsă ≠ zero, fiecare numitor verificat, domenii log, propagare completă

* Un SE lipsă este NaN. Relația este marcată nepropagată, iar motivul se înregistrează.
* `relrate` verifică **fiecare** dintre cei doi numitori față de propriul SE. Singularitate = numitorul nu
  este distins de zero, adică |d| ≤ 2 SE; fără SE contează doar d = 0, iar motivul
  `DENOMINATOR_UNCERTAINTY_MISSING` se înregistrează.
* Domeniile log (`logratio`, `power`, `reldiff`) cer argumente > 2 SE. Fără SE se verifică doar semnul, cu
  motivul `LOG_ARGUMENT_UNCERTAINTY_MISSING`.
* Propagarea include termenii încrucișați ai intrărilor dependente (§18). Câmpurile întoarse:
  * `dependent_inputs` și `input_rho_max`;
  * `se_independent`, pentru comparație.

Teste: `test_missing_standard_error_is_unknown_not_zero`, `test_each_denominator_is_checked_against_its_own_uncertainty`,
`test_inputs_on_shared_samples_carry_their_correlation`, `test_dependent_inputs_use_the_worst_case_propagation`.

**Verificarea SE pe zgomot** (`uncertainty.perturbation_sensitivity`) folosește un test χ² **heteroscedastic**:
Σ((x−x̄_w)/se_i)², cu n−1 grade de libertate, unde x̄_w este media cu ponderi inverse ale varianței. Cu SE
egale el coincide cu testul combinat (`test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors`).
Un fragment scurt cu SE mare nu mai face să fie respins un SE corect.

### 20. Fiabilitate statistică vs acustică

`cancellation.reliability_split` raportează **separat**:
* fiabilitatea statistică: decizia pe held-out, BH;
* fiabilitatea acustică: stabilitatea măsurării la zgomot / înregistrare.

Concluzia (`evidence`) este una dintre:
* `STATISTICAL_AND_ACOUSTIC`;
* `STATISTICAL_ONLY_ACOUSTICALLY_UNRELIABLE`;
* `STATISTICAL_ONLY_ACOUSTIC_UNDETERMINED`;
* `NOT_CONFIRMED`.

Rezumatul are `evidence_of_confirmed`.

Test: `test_statistical_and_acoustic_reliability_are_reported_apart`.

### 21. Clase rare (AUC / OVL, exploratoriu)

Pentru cele mai bune 5 proprietăți ale fiecărei etichete rare, `contrasts.rare_label_evidence` adaugă un drum
**în interiorul unității**:
* comparația pe fiecare unitate care are eticheta;
* ponderea unităților în care eticheta este mai mare;
* testul semnelor (binomial exact);
* numărul de unități necesar ca intervalul AUC să excludă 0,5.

Starea este mereu `EXPLORATORY_RARE`. Cu 4 unități din 4, p = 0,125: niciodată „semnificativ”.

Test: `test_rare_label_gets_an_exploratory_within_unit_path`.

### 22. `periodicity_subintervals` adaptiv, statistică grupată, co-evoluție

* Subintervalele sunt **adaptive**: limitele sunt începuturile și sfârșiturile componentelor, nu o grilă fixă.
* Sunt numărate și segmentele cu o singură parte decisă.
* Testul pe etichetă este **grupat pe unități**: t = Σ(O−E) / √(Σd²·m/(m−1)), cu m−1 grade de libertate
  (`change_unit_clustered`). Testul binomial vechi rămâne doar ca diagnostic, cu numele explicit
  `change_binomial_p_segments_as_independent`.
* `periodicity_coevolution` compară, pentru fiecare pereche de rezoluții, starea periodic / aperiodic a
  acelorași părți: acordul și ponderea „armonic doar la rezoluția X”.

Teste: `test_periodicity_state_is_compared_across_resolutions` și testul D4 al periodicității (actualizat).

### 23. Tipurile de sensibilitate ale fazei și relațiile compensatoare

`phase_audit` raportează, pentru fiecare proprietate:
* **tipul** fiecărei sensibilități (înregistrare, filtru de canal, ecou, reverberație, zgomot, condiție,
  rezoluție), separat de tipul fiecărei **pierderi** de măsurabilitate;
* diferențele `gd`, `gd_on`, `gd_off`, `tphj`, `phv`, `phc` și `phj` între două componente (`<p>|diff`);
* `compensated_by_difference`: sensibilitățile proprietății pe care diferența nu le are (o întârziere,
  polaritate sau fază de canal comune se anulează).

Pe semnalele auditului aproape nimic nu este compensat: numai `tphj`, de transformarea `weak`. Rezultatul
negativ este raportat. Starea dependenței de rezoluție este explicită (`MEASURED`,
`LOST_AT_THE_LONGER_RESOLUTION`, `ONLY_AT_THE_LONGEST_RESOLUTION`), nu `None`.

### 24. Checkpoint: completitudinea cheii și dependențele tranzitive

* Amprenta de cod a fiecărei faze include **închiderea tranzitivă** a importurilor `phonolab`
  (`stage_d.module_closure`, din sursă, fără import). Exemplu: `cancellation` depinde acum și de `trajectory`,
  `measurement`, `tracking`, `crossres`, `phase_audit` etc. Modificarea oricărui modul importat indirect
  invalidează exact fazele care îl folosesc.
* `phase_audit` a fost adăugat explicit la faza `cancellation`, fiindcă aceasta folosește
  `recording_sensitive_properties`.
* Cheia tabelului C include proveniența (§14).

Teste: `test_phase_fingerprint_covers_transitively_imported_modules`, `test_context_digest_covers_the_provenance`.

### 25. Registru cu cursor persistent, fără abandon permanent

`RelationLedger` păstrează în SQLite (tabelul `state`):
* `cursor`, poziția atinsă în planificare;
* `pending_target`, ținta unei căutări întrerupte;
* `searches`, numărul de căutări;
* `schedule_digest`, amprenta planificării.

Reguli:
* O căutare nu coboară niciodată sub cursor: un buget mai mic nu pierde ce s-a atins.
* Nu coboară nici sub ținta unei căutări întrerupte.
* `--continue-search N` evaluează următoarele N relații ale aceleiași planificări deterministe.
* Nicio relație nu este evaluată de două ori.

Registrul raportează pe familie:
* următoarea poziție în planificare;
* numărul de continuări până la ea;
* familiile evaluate complet.

Fiecare familie are o poziție finită: nicio familie nu este abandonată permanent.

Test: `test_ledger_cursor_persists_and_continues_without_abandoning_families`.
