# Pasul 4 — Relații dinamice și corespondențe multirezoluție

(textul exact primit)

Finalizează cerințele 3 și 7.

1. Corectează "triplet_relations()": relațiile A–B și B–C calculate pe intervale diferite nu demonstrează o relație simultană A–B–C.
2. Calculează relațiile dinamice multicomponentă pe intersecția temporală reală a tuturor componentelor.
3. Permite grupuri arbitrare de componente, nu numai perechi și triplete.
4. Păstrează traiectoriile relațiilor matematice, nu numai statisticile lor agregate.
5. Completează relațiile dintre frecvențe, amplitudini, faze, derivate, curburi, decalaje și evenimente.
6. În "_match()" și "_group_state()", verifică fizic toate corespondențele unu-la-unu, unu-la-mai-multe și mai-multe-la-unu.
7. Utilizează traiectoriile comune, energia, faza, incertitudinea și identitățile alternative. Nu presupune că suma puterilor reprezintă întotdeauna o limită energetică suficientă pentru componente coerente.
8. Păstrează ambiguitatea dacă există mai multe corespondențe compatibile.

Controlează costul combinatoric prin generare progresivă și bugete, nu prin excluderi structurale permanente.

EXCLUSIV implementare. Fără teste, audituri, benchmark-uri sau TRAIN. Raportează fișierele modificate și oprește-te.

---

## Verificare (statică, fără teste)

Verificat cu `py_compile`, `pyflakes` (fără avertismente), importul modulelor și `grep`. Testele vin la ultimul pas.

| Punct | Ce s-a schimbat | Unde |
|---|---|---|
| 1. `triplet_relations()` | Eliminată. Raportul `sr` nu mai combină `lr` de la perechi măsurate pe cadre diferite. `TRIPLET_FEATURES` și tipul `triplet` au dispărut. | `events.py` (grep `triplet_relations` / `TRIPLET_FEATURES`: 0 apariții în `phonolab/`) |
| 2. Intersecția temporală reală | `_common_all()` reține doar cadrele măsurate la *toți* membrii. `group_series()` / `group_relations()` calculează totul pe aceste cadre: rapoarte, înclinare, nivel total, co-modulare, fază, derivate, decalaje. | `events.py` `_common_all`, `group_series`, `group_relations` |
| 3. Grupuri arbitrare | Grupuri de orice mărime k ≥ 3 (`{selector}a~b~c~…`). `parse_feature` acceptă oricâte `~` și dă `kind = "group"`. `group_candidates()` generează progresiv: un grup de k+1 se formează doar din subgrupuri de k măsurabile împreună. Ordinea de examinare: mărime, apoi informație. | `events.py` `group_candidates`, `parse_feature`, `segment_features` |
| Cost combinatoric | Bugete, nu excluderi: `GROUP_BUDGET` (grupuri examinate) și `GROUP_GENERATION_BUDGET` (intersecții). Ce rămâne neexaminat se numără ca dovadă: `g{groups,pending,truncated,kmax}_{selector}_count`. La corespondențe: `HYPOTHESIS_BUDGET` și `INTERPRETATION_BUDGET`, cu contoarele `hyp_pending_count` și `search_budget_count`. | `events.py` |
| 4. Traiectoriile relațiilor | Fiecare traiectorie de relație (`sr<m>`, `Ltilt`, `gL`) devine trăsături prin `relation_trajectory()`: medie cu SE, pantă și curbură pe fiecare segment măsurabil (indexate `seg<k>`), stabilitate, toate evenimentele localizate (indexate `max/min/inf/run<k>`). `relation_trajectories(events)` întoarce chiar traiectoriile (cadru, timp, valoare, SD) pentru perechi și grupuri. `pair_series()` este sursa comună a traiectoriilor de pereche și o folosește și `pair_dynamics`. | `trajectory.py` `pair_series`, `relation_trajectory`, `SHAPE_INDEXED`; `events.py` `relation_trajectories` |
| 5. Relații complete | Detaliate sub tabel. | `events.py` `group_relations` |
| 6. Verificare fizică în `_match` / `_group_state` | Detaliată sub tabel. | `events.py` `_match`, `_group_check`, `_group_state` |
| 7. Traiectorii, energie, fază, incertitudine, identități alternative | Detaliate sub tabel. | `events.py` `_long_window_prediction`, `_coherent_test`, `_group_check` |
| 8. Ambiguitate păstrată | Detaliată sub tabel. | `events.py` `_interpretations`, `_match`, `segment_features` |

**Punctul 5 — relațiile calculate pentru un grup:**
- frecvențe: `sr<m>`, raportul golurilor consecutive în log f;
- amplitudini: `Ltilt` (dB/oct) și `gL`;
- fază: `gphx` și cuplajul de fază pătratic `qpc_*` pentru o triadă f1 + f2 = f3, cu test Rayleigh pe n_eff;
- co-modulare: `gfco` și `gLco`;
- derivate și curburi:
  - `lfs`, `lfc`, `Ls`, `Lc` pe fiecare bucată comună: `*_chi`, `*_df_count`;
  - `*_div` = 1 când divergența membrilor este demonstrată, 0 când nu e detectată, cu limita `*_ub`;
- decalaje: `Llag<m>` și `flag<m>`;
- evenimente, pentru on / off / max / fmax / fmin / Lmin:
  - `*_span` cu `*_span_se`;
  - `*_sync`;
  - `*_first` și `*_last`.

**Punctul 6 — verificarea fizică a fiecărei ipoteze:**
- *unu-la-unu*:
  - tabelele (frecvență, nivel, pantă în 3σ);
  - plus traiectoria lui A prezisă din B (`_trajectory_test`);
- *mai-multe-la-unu*: fiecare submulțime de ≥ 2 candidați A, verificată prin `_group_check`:
  - rezoluție;
  - simultaneitate pe cadre comune;
  - energie coerentă;
  - fază (`_coherent_test`);
- *unu-la-mai-multe*: fiecare submulțime de ≥ 2 candidați B:
  - piese niciodată măsurate în același cadru;
  - traiectoria lui A prezisă din reuniunea pieselor.

**Punctul 7 — ce folosește verificarea:**
- *traiectorii comune*: valoarea ferestrei lungi A este prezisă din traiectoria B ponderată cu fereastra A, doar unde B a măsurat toată fereastra A. Nimic nu este interpolat peste un cadru nemăsurat;
- *energie*: limitele coerente `max(0, 2·max|g·a| − Σ|g·a|) ≤ a_B ≤ Σ|g·a|` (bătăi). Suma puterilor este doar așteptarea pentru fază aleatoare, nu o limită;
- *fază*: suma coerentă `S = Σ g·a·e^{iφ}`, cu fazele A avansate la centrul B. Faza se compară doar unde SD păstrează înfășurarea neambiguă (`PHASE_WRAP_SD`). În `_trajectory_test` se compară doar unde două modele de fază concordă, ca să nu depindă de chirp-ul ferestrei;
- *incertitudine*:
  - SD pe punct, corelate în cazul cel mai defavorabil;
  - χ² pe puncte independente;
  - prag `chi2_limit` (ADEQUACY_ALPHA), nemodificat;
- *identități alternative*: toate ipotezele valide intră în interpretări;
- un membru nemăsurat într-un punct B este considerat necunoscut, nu absent: punctul nu se evaluează.

**Punctul 8 — cum se păstrează ambiguitatea:**
- interpretările sunt toate mulțimile maximale compatibile de ipoteze valide dintr-un cluster;
- o corespondență este *sigură* numai dacă apare în toate interpretările unui cluster căutat complet;
- altfel se emit toate identitățile alternative ale componentei, fără nicio alegere: `nalt_count` și `alt<r>_{n_count,lf,lf_se,dL,dL_se}`;
- un buget epuizat lasă clusterul ambiguu;
- contoare: `ambiguous_count`, `interpretations_count`, `unexplained_count`.

**Consumatori actualizați:**
- `grammar.py`:
  - `SE_OWN["group"]` și `alt_*` cu SE proprii;
  - `se_name` pe baza indexată;
  - `_components_of` / `dependence_group` pentru `group`;
- `uncertainty.py`:
  - `family` colapsează `sr<m>`, `Llag<m>`, `flag<m>`, `alt<r>_`;
  - `*chi` primește statusul IS_UNCERTAINTY;
- `stage_d.py`: `chi` adăugat la `EVIDENCE_TOKENS`, ca statisticile de verificare să nu fie folosite drept trăsături fonetice;
- `EVENTS_REVISION = "D8"`.

**Pentru pasul de teste (nemodificate acum):**
- `tests/test_stage_d4.py` importă `triplet_relations` și folosește `sr`, `sr_se`, `sr_s`. Acum sunt `sr1`, `sr1_se`, `sr1_s` ale grupului, pe cadre comune;
- `tests/test_stage_d5.py` / `test_stage_d2.py` apelează `_group_state` / `_match` cu tabele.
  - Semnătura și tipul rezultatului sunt păstrate.
  - Semantica s-a schimbat:
    - limita superioară este acum suma amplitudinilor, nu a puterilor;
    - unu-la-unu nu mai cere grad 1, ci apartenența la toate interpretările;
    - stările se numără pe ipoteză.
