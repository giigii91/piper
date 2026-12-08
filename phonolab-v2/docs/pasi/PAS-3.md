# Pasul 3 — Traiectorii, derivate și inflexiuni

(textul exact primit)

Finalizează cerințele 2, 8 și 9 din etapa D.

1. Corectează în "shape_events()" și "shape_event_list()" formula "v[2:] - 2*v[1:-1] + v[:-2]", care produce inflexiuni false pe grile temporale neuniforme.
2. Utilizează timpii reali, diferențe divizate și propagarea corespunzătoare a incertitudinii.
3. Nu calcula derivate sau succesiuni de evenimente traversând intervale nemăsurabile.
4. "component_dynamics()" nu trebuie să cerceteze numai piesa cea mai lungă. Cercetează toate piesele și subintervalele măsurabile.
5. Aplică aceleași reguli în "pair_dynamics()".
6. Păstrează traiectoriile complete f(t), A(t), φ(t), derivatele, curburile, accelerațiile și toate evenimentele măsurabile, inclusiv cele repetate.
7. Separă stabilitatea demonstrată de imposibilitatea detectării unei variații.
8. Asigură integrarea efectivă a proprietăților în cercetare la toate rezoluțiile eligibile.

Nu confunda limitele estimatorului GLS cu imposibilitatea fizică universală.

EXCLUSIV modificări în cod. Fără teste, audituri, benchmark-uri sau TRAIN. Oprește-te după implementare.

---

## Verificare (statică: py_compile pe `phonolab/*.py`, pyflakes pe fișierele modificate, grep; fără teste)

Revizii: `TRAJECTORY_REVISION` D6, `EVENTS_REVISION` D7 (`FEATURES_REVISION` = D7+D6). Cache-urile de trăsături vechi devin invalide.

1. **Formula `v[2:] - 2*v[1:-1] + v[:-2]` a fost eliminată** (grep: 0 apariții). Inflexiunile din `shape_events` și `shape_event_list` folosesc `_inflections` (trajectory.py:531), adică diferențe divizate de ordinul doi pe timpii reali (`divided_second`, trajectory.py:413).
2. **Timpi reali, diferențe divizate, incertitudine**:
   - `divided_second` calculează `2[(v2-v1)/(t2-t1) - (v1-v0)/(t1-t0)]/(t2-t0)` cu SE exactă `sqrt(c' D R D c)`, unde R este covarianța ferestrelor suprapuse (`window_correlation`).
   - Pașii folosesc `step_sd`, cu corelația inclusă.
   - Rata la inflexiune = diferența divizată, cu SE.
   - Derivatele GLS lucrau deja pe timpii reali.
3. **Nimic nu traversează intervale nemăsurabile**:
   - `piece_ids` + `_prepared` împart ferestrele independente pe piese.
   - Pașii, run-urile, extremele locale și inflexiunile se calculează pe fiecare piesă separat.
   - `measurable_segments` face derivate doar în interiorul pieselor.
   - În `events`: `_directions` exclude pașii dintre piese și numără schimbările de direcție pe piese; `_piece_scatter` face fiturile pătratice pe fiecare piesă.
   - Pantele `_fit` peste goluri au fost eliminate: câmpurile din tabel sunt înlocuite de GLS în `entry_dynamics`.
   - Pe tot intervalul rămân doar comparațiile de valori (extreme globale, medii), care nu sunt derivate.
4. **`component_dynamics` cercetează toate piesele și subintervalele măsurabile** (`measurable_segments`, trajectory.py:737):
   - se cercetează fiecare piesă;
   - o piesă cu `d1_lim == LIMIT_MODEL` se înjumătățește recursiv până la subintervale măsurabile sau prea mici pentru un fit (`MIN_SPLIT_POINTS = 4`, limita structurală a unui fit de pantă);
   - toate segmentele devin trăsături indexate `fseg<k>_*` / `Lseg<k>_*` (t, dur, d1–d3 cu SE, stab, lim);
   - valorile de top vin din segmentul cel mai informativ (`most_informative`, după n_eff), nu din piesa cea mai lungă.
5. **`pair_dynamics` aplică aceleași reguli**:
   - piese pe cadrele comune;
   - `measurable_segments` pentru lr, df, dL (`lr_seg<k>_*`…);
   - stab, ub, lim, nseg;
   - evenimente pe piese;
   - co-pașii (fcor/fcof/fopp) doar în aceeași piesă (trajectory.py:1064).
6. **Se păstrează traiectoriile complete și toate evenimentele**:
   - punctele f(t), A(t), φ(t) rămân stocate în `trajectories`;
   - derivatele d1/d2/d3 (pantă, accelerație/curbură, derivata a treia) per segment;
   - toate maximele, minimele, inflexiunile (cu rata) și run-urile din toate piesele, sortate în timp, inclusiv cele repetate;
   - `SHAPE_INDEXED` acceptă `seg` și câmpurile `d1..d3`, `stab`, `lim`;
   - `shape_unit` dă unitățile `X/s^2` și `X/s^3`;
   - gramatica și incertitudinea propagă `_se` pentru `d1..d3`.
7. **Stabilitatea demonstrată e separată de variația nedetectabilă**:
   - `stab`: 1 = variație demonstrată, 0 = stabil până la limita `ub = |d1| + 2SE`, absent = nedecidabil;
   - `*_lim` dă motivul (1 informație, 2 model) și este marcat ca evidență (`_lim` în `EVIDENCE_TOKENS`);
   - `stable` din evenimentele de formă înseamnă acum stabilitate decisă de `_decided_steps`; noul `undec` acoperă pașii fără schimbare semnificativă și fără stabilitate demonstrată;
   - `co_evolution` (harmonics) separă `lr_s_bounded` de `lr_s_variation` și raportează `lr_s_ub_median`.
8. **Integrare la toate rezoluțiile eligibile**:
   - trăsăturile noi intră prin `entry_dynamics` → `segment_features` la fiecare rezoluție și mod;
   - co-evoluția armonică din `stage_d` folosea doar `internal:res64`; acum folosește toate rezoluțiile modurilor `internal` și `context` (regex `^(internal|context):res\d+:crank\d+~\d+:lr$`).

**Estimator vs. limită fizică**:
- `derivatives` raportează `d{k}_lim` (limită de informație sau de model a estimatorului GLS).
- Documentația din `trajectory` și `resolution_study` nu mai numește aceste limite „imposibilitate fizică”.
- Chei redenumite:
  - `impossible_below_T_df` → `estimator_limit_T_df`;
  - `measured_when_predicted_impossible` → `measured_below_estimator_limit`;
  - `physically_unmeasurable_slope_share` → `below_gls_limit_slope_share` (consumatorul din stage_d a fost actualizat).

**De actualizat la pasul de teste** (acum nu se modifică testele): `tests/test_stage_d4.py` folosește cheile redenumite (`lr_s_stationary_share`, `impossible_below_T_df` etc.) și vechea semantică pentru `stable`.

**Rezultat static**:
- `py_compile phonolab/*.py`: OK;
- pyflakes pe trajectory, events, grammar, harmonics, stage_d, resolution_study, uncertainty: fără mesaje.

**Neexecutat** (conform instrucțiunii): teste, audituri, benchmark-uri, TRAIN.
