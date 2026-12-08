# PAS 8

Pasul 8 — Checkpoint, proveniență și integrarea completă
Finalizează cerințele 6, 16, 24, 31, 33 și 34.

1. Include "synthetic_audits", "held_out_independence" și toți parametrii care influențează rezultatele în amprentele checkpoint-ului corespunzător.
2. Implementează dependențele tranzitive dintre rezultatele fazelor, nu numai dintre modulele importate.
3. Faza "held" trebuie invalidată dacă se modifică proprietățile selectate prin auditul fazei.
4. Verifică proveniența măsurătorilor și descriptorilor agregați: PCM, interval, configurație, revizie, metadate și existența tuturor cheilor obligatorii.
5. Invalidează cache-urile afectate de remedierile C și D, păstrând numai rezultatele demonstrabil compatibile.
6. Păstrează istoricul tuturor relațiilor evaluate și al confirmărilor exploratorii. Modificarea selecției top-40 nu trebuie să șteargă dovezile anterioare; separă statutul istoric de validitatea statistică actuală.
7. Separă confirmarea statistică, fiabilitatea acustică și independența validării.
8. Verifică toate cele trei căi de cercetare: nativă, anulare și complementară.
9. Verifică integrarea parametrilor noi în CLI, configurații, cache-uri și checkpoint-uri, inclusiv bugetele grupurilor, lanțurilor și familiilor leneșe. Toate trebuie să poată fi utilizate și continuate efectiv prin comenzile programului.
10. Verifică static toate modificările din pașii 1–8 și toate funcțiile consumatoare. Nu lăsa implementări izolate, parametri neutilizați sau funcționalități inaccesibile.
11. Actualizează registrul celor 34 de cerințe. Completează orice implementare proprie etapei C sau D rămasă incompletă.

Nu declara o cerință integrală numai pentru că există o funcție cu numele corespunzător.

EXCLUSIV IMPLEMENTARE ȘI VERIFICARE STATICĂ. Nu scrii și nu rulezi teste, audituri executabile, benchmark-uri sau TRAIN. Salvează raportul în "docs/pasi/PAS-8.md", publică modificările și oprește-te.

---

## Raport de implementare (PAS 8)

Acest pas a fost exclusiv implementare și verificare statică. Nu am scris și nu am rulat teste, audituri executabile, benchmark-uri sau TRAIN. Verificarea este descrisă la § „Verificare statică”.

### 1. Amprentele checkpoint-ului (cerința 16)

* `Checkpoint.save / load` (`stage_d.py`) — fiecare fișier de fază poartă digestul *intrărilor* sale (`value_digest`, canonic: chei sortate, tablouri prin dtype + formă + octeți, float prin `repr`). Un rezultat salvat cu alte intrări este refuzat (INCOMPATIBLE) sau stă în alt fișier. Manifestul păstrează istoricul fișierelor fazei.
* Intrările fiecărei faze (`cached(name, compute, inputs, depends)`):
  * `held`: lista aleasă, mulțimea sensibilă la înregistrare, clasa de fază a fiecărei proprietăți `deep`, `synthetic_audits`;
  * `cancellation`: nume, ponderi, mulțimea sensibilă, clasele de fază, `synthetic_audits`, `held_out_independence`, țintele celor trei căutări, `top`;
  * `rare`: candidați, eligibile, mulțimea sensibilă, clasele de fază, `synthetic_audits`, ținte, bugete;
  * `contrasts`: nume, mulțimea sensibilă, `synthetic_audits`;
  * `phase_sensitivity`, `perturbation_sensitivity`, `resolution_study`: `synthetic_audits`;
  * `coverage_rates`: candidați, eligibile, regula de acoperire;
  * `point` / `deep`: listele lor;
  * `aggregated`: nume și proveniența verificată;
  * `harmonics`: perechi și runde.
* Materialul checkpoint-ului conține acum `events_provenance` (starea provenienței EventSet-ului). `STAGE_D_REVISION` a trecut de la D4 la D10.
* `top`, `bootstrap_budget` și `held_out_features` au fost scoși din material. Ei sunt intrări ale fazelor pe care le schimbă (selecția din `cancellation`, lista `deep`, alegerea `held`). Astfel, o altă selecție top-40 nu creează alt registru de relații și nu ascunde dovezile anterioare (punctul 6).

### 2. Dependențe tranzitive între rezultate (cerința 16)

Fiecare apel `cached` declară fazele din amonte (`depends`). Digestul de intrare include digestul *rezultatului* fiecărei faze din amonte. Rezultatul acela este, la rândul lui, cheiat de propriile intrări, deci dependența este tranzitivă:

`point → deep → held`; `point (+ aggregated) (+ phase_sensitivity) → cancellation`; `deep (+ aggregated) → contrasts → contrasts_held`; `aggregated → aggregated_held`; `phase_sensitivity → held / cancellation / rare`.

O fază care cere o dependență încă necalculată este refuzată cu `StageDError`. Amprenta codului (`code_fingerprint`, închiderea tranzitivă a importurilor) rămâne în numele fișierului. `module_closure` a fost mutat în `phonolab/provenance.py` și este reexportat de `stage_d`.

### 3. Invalidarea fazei `held`

Faza `held` depinde de `deep` și, când auditul fazei a rulat, de `phase_sensitivity`. Intrările ei conțin lista aleasă, mulțimea sensibilă și clasele de fază ale tuturor proprietăților `deep`. Orice schimbare a proprietăților selectate prin auditul fazei (clasă, sensibilitate, ordine, audit rulat sau nu) schimbă cheia, iar `held` se recalculează.

### 4. Proveniența măsurătorilor și a descriptorilor agregați

* `collect_events` înregistrează în `EventSet.stats`: configurația (`config`, `config_key`), reviziile (măsurare, evenimente, trăsături), amprenta codului producător (`producer`, `producer_check`), modurile, diviziunile, `group_budget`, `max_sources` și identitatea PCM a fiecărei surse (`source_identities`: sha256, rată, lungime, canale, canal folosit).
* `eventset_provenance` (nou) cere toate cheile obligatorii (`EVENT_STATS_KEYS`, `EVENT_ROW_KEYS`, `SOURCE_IDENTITY_KEYS`, o cheie pentru fiecare mod) și reviziile curente. Codul producător trebuie să fie cel curent, iar configurația trebuie să-și dea propria cheie. Pentru fiecare rând, PCM-ul și rata trebuie să fie ale sursei, iar fiecare cheie de eveniment trebuie să fie egală cu `events_key` recalculat din configurație, identitatea PCM, mod și interval.
  * Stări posibile: VERIFIED, PROVENANCE_MISSING, MISSING_KEYS, REVISION_CHANGED, PRODUCER_CHANGED, CONFIG_MISMATCH, MODE_MISSING, UNKNOWN_SOURCE, SOURCE_MISMATCH, KEY_MISMATCH.
  * Starea este raportată (`report["events_provenance"]`) și intră în material.
* `analyze(..., provenance="report" | "require")`: CLI folosește `"require"`, deci refuză un EventSet neverificat. Valoarea implicită `"report"` există pentru EventSet-urile construite în memorie fără proveniență.
* `context.verify_provenance` cere toate cheile (`PROVENANCE_KEYS`, `IDENTITY_KEYS`, `ROW_KEYS`, o cheie de măsurare pentru fiecare mod). Câmpurile `PROVENANCE_ROW_FIELDS` trebuie să existe pe ambele părți: un câmp absent este nepotrivire, nu mai este sărit. Hash-ul PCM al rândului trebuie să fie al identității, iar amprenta codului producător, când există, trebuie să fie cea curentă. Tabelele scrise înainte de D10 primesc `producer: NOT_RECORDED`.
* CLI `stage-d` reutilizează `--events` numai dacă proveniența este VERIFIED și au fost cerute aceeași configurație, aceleași moduri, același `--max-sources` și același `--group-budget`. Altfel (sau cu `--recollect`) recolectează din `--event-cache`, iar evenimentele compatibile nu sunt remăsurate.

### 5. Cache-urile afectate de remedierile C și D

* **Gardă nouă** (`phonolab/provenance.py`):
  * `producer_fingerprint` combină sursele întregi ale modulelor de măsurare (și ale importurilor lor) cu sursa fiecărei definiții atinse, prin graf de apeluri AST, din punctele de intrare ale producătorului.
  * Puncte de intrare: `events.measure_events` / `segment_events` (+ `trajectory.piece_ids`), respectiv `context._measure_source`, `pcm_identity`, `_mono`.
  * `check_producer` păstrează amprenta per revizie în cache (`EventCache.verify_producer`, `MeasureCache.verify_producer`). Aceeași revizie scrisă de alt cod este refuzată (`ProducerChanged`), deci intrările nu sunt reutilizate.
* **Verificare statică a compatibilității** (git diff):
  * Modulele de măsurare C (`measurement`, `tracking`, `surfaces`, `context` și închiderea lor: `causal`, `crossres`, `dataset`, `fourier`, `hardware`, `incremental`, `pipeline`, `speakers`, `corpus_links`) nu s-au schimbat de la `038fb0b` (C7) și nici de la `17e6b16` (D8).
  * În `events.py`, de la `17e6b16` nicio modificare nu atinge producătorii (`_components`, `_clusters`, `_bands`, `segment_events`, `measure_events` și ce apelează aceștia). Modificările sunt în derivarea trăsăturilor (`segment_features`, grupuri, relații), care se recalculează la fiecare colectare și sunt cheiate de `FEATURES_REVISION`.
  * În `trajectory.py`, `piece_ids` nu s-a schimbat.
  * Concluzie: intrările cache-ului de evenimente D8 și ale cache-ului de măsurare C7/C7/C4 sunt demonstrabil compatibile și sunt păstrate. Intrările scrise înainte de gardă sunt marcate `RECORDED_WITH_EARLIER_ENTRIES`.
* **Cache-uri invalidate** (prin cheie sau prin refuz):
  * măsurările C ≤ C6 și evenimentele ≤ D7 (revizia este în cheie);
  * EventSet-urile `.npz` scrise înainte de D10 (PROVENANCE_MISSING; `FEATURES_REVISION` a trecut la S11 în PAS 7) — CLI le recolectează;
  * tabelele C ale altor revizii (REVISION_CHANGED, nefolosite);
  * registrul grupurilor (cheiat de `FEATURES_REVISION`);
  * checkpoint-urile (`STAGE_D_REVISION` D10, amprentele codului).

### 6. Istoricul relațiilor și al confirmărilor exploratorii (cerința 33)

* `RelationLedger` are un tabel nou `history`, în care rândurile doar se adaugă (`record_history`, `history`). Fiecare căutare înregistrează:
  * statutul de descoperire al fiecărei relații evaluate (`discovery`);
  * fiecare relație selectată, cu verdictul held-out (`held_out`: statut, verdict pe trei axe, p, BH, `top`, numărul selectat, independența, digestul planificării).
* Rândurile altor revizii de cod rămân citibile (`code_current`).
* `selection_history` adaugă fiecărei relații curente `history` (verdictele anterioare) și `current_validity` (`TESTED_IN_THIS_SELECTION`). Relațiile selectate anterior, dar nu și acum, sunt listate cu `historical_status`, `last_status`, `ever_confirmed`, statutul de descoperire actual și `current_validity = NOT_RETESTED_IN_THIS_SELECTION`. O decizie BH ține de selecția ei și nu este o confirmare a selecției curente. Raportul scrie `cancellation_history.json`.
* Calea rară are același istoric append-only, separat pe etichete (`_rare_history`, starea `rare_searches`).

### 7. Trei judecăți separate (cerința 24)

* `cancellation.validation_independence` dă o stare dedusă numai din declarație, niciodată din rezultate:
  * `COMPROMISED`;
  * `DECLARED_INDEPENDENT` — numai pentru `INDEPENDENT: <justificare>`, declarată, neverificată;
  * `UNVERIFIED` — orice altceva, inclusiv un `INDEPENDENT` gol.
* `reliability_split` returnează, pe lângă `statistical_reliability` / `acoustic_reliability` / `evidence`, câmpul `validation_independence` și `verdict = {statistical, acoustic, validation_independence}`. Rezumatul are `by_verdict` și `validation_independence`.

### 8. Cele trei căi

* `contrasts.paths` primește clasele de fază, fiabilitatea acustică a proprietăților, independența și verificarea held-out a acoperirii. Elementele sunt completate astfel:
  * **NATIVE_STABILITY**: `phase_class`, `acoustic_discovery` / `acoustic_held_out`, `verdict`. Componenta statistică este `REPRODUCED_HELD_OUT_EXPLORATORY` / `NOT_REPRODUCED_HELD_OUT` / `NOT_RE_ESTIMATED` și nu se numește confirmare. Independența este `NOT_VALIDATED` fără re-estimare held-out.
  * **CANCELLATION**: `verdict`, `evidence`, clasa acustică, clasele de fază, compensarea, `history`, `current_validity`, plus lista `previously_selected_not_current`.
  * **COMPLEMENTARY**: clasa de fază și fiabilitatea acustică a fiecărui pas, plus `held_out` (`verify_cover`, nou). Fiecare pereche adăugată de un pas este retestată pe held-out cu același contrast, aceeași regulă BH / `D_MIN` și aceeași direcție. Complementaritatea este rejudecată ca perechile separate împreună minus cel mai bun pas singur. Nimic nu este selectat pe held-out.
* `paths.checks` spune pentru fiecare cale dacă a rulat (de exemplu `NOT_RUN (--no-cancellation)`) și numără verdictele.
* `stage_d.property_acoustics` (nou) măsoară fiabilitatea acustică a proprietăților individuale cu `grammar.stability`, din SE-ul propagat pe rând (`_se_column`, coloane leneșe). Agregații C nu au SE, deci sunt UNDETERMINED, niciodată zero. Faza nouă de checkpoint este `contrasts_held`.

### 9. Integrare CLI / configurații / cache-uri / checkpoint-uri

* **`stage-d` are acum:**
  * `--chain-budget`, `--lazy-budget`, `--group-budget` (transmis la `collect_events` și la registrul grupurilor; o altă valoare impune recolectarea);
  * `--recollect`;
  * `--held-out-independence` (validat: `COMPROMISED:` sau `INDEPENDENT: <justificare>`);
  * `--no-synthetic-audits` (diagnostic; faza devine NOT_AUDITED).
* **Valori implicite:** `--bootstrap-budget`, `--relation-budget`, `--exploration` și `--held-out-features` au implicit `None`, deci se folosesc valorile din `ANALYSIS_DEFAULTS`, o singură sursă pentru CLI și bibliotecă.
* **Continuare:** `--continue-search N` avansează relațiile, lanțurile, familiile leneșe și căutările rare. Țintele fiecăreia sunt în numele fazei, iar registrele continuă de la cursor. Bugetele grupurilor continuă prin cursorul din `GroupLedger`, care nu dă înapoi.
* **Raport:** `write_report` scrie `cancellation_history.json` și `path_acoustics.json`. Rezumatul conține `paths_checks` și `cancellation_history`.

### 10. Verificarea statică a pașilor 1–8 și a consumatorilor

* **Scanare AST a parametrilor nefolosiți** în toate modulele modificate de pașii 1–8:
  * Două cazuri noi au fost corectate: `grammar._member_label(kind)` → `_member_label(stem)`; `resolution_study._correlation(kind)` și `n_eff_span(kind)` → fără `kind`.
  * `minimum_span(kind)` validează acum tipul (`KINDS`) și documentează că limita nu depinde de el, deoarece `n_eff` vine din autocorelația ferestrei ca în `trajectory._design`. Parametrul a rămas pentru apelanți.
  * Cazurile rămase există din `8ddbff4`, dinaintea pașilor: `context.robust(beta)`, `cancellation.judge(p_in)`, `inference.paired_unit_bootstrap(effect_size)`, `trajectory.interruptions(times)`, `trajectory.phase_steps(hop_s)`.
* **Consumatori verificați prin `grep`:**
  * `reliability_split` (un singur apelant, `confirm`);
  * `paths` (`stage_d.analyze`);
  * `verify_provenance` (`stage_d.analyze`);
  * `EventCache` / `MeasureCache` (`collect_events` / `measure_context`, ambele cu gardă);
  * `n_eff_span` / `_member_label` (toți apelanții actualizați);
  * `module_closure` (reexportat pentru `stage_d.module_closure`).
* **Parser-ul CLI** acceptă toate opțiunile noi (verificat cu `parser().parse_args`, fără rulare).

### 11. Registrul cerințelor

`docs/STADIU-CERINTE-34.md` are o secțiune nouă, „Starea după pașii 1–8”. Pentru că nu există teste, nicio cerință modificată nu este declarată INTEGRAL:

* 21 de cerințe sunt IMPLEMENTAT-STATIC;
* 19 (testele nu sunt actualizate) și 20 (`ETAPA-D.md` nu descrie D6–D10) sunt PARȚIAL;
* 34 este ÎN CURS;
* celelalte 10 sunt neschimbate.

### Limite și rezultate negative (nu sunt ascunse)

* Nu există niciun test pentru pașii 1–8, iar testele vechi din `tests/` pot presupune API-ul anterior (de exemplu cheia de material cu `top`, vechiul `verify_provenance` care sărea câmpurile lipsă).
* Intrările cache-urilor scrise înainte de gardă sunt considerate compatibile numai pe baza reviziei și a verificării statice de la § 5, nu a amprentei înregistrate.
* Garda producătorului este conservatoare: orice modificare a unui modul de măsurare (inclusiv `dataset.py`) cere o nouă revizie.
* Verdictul statistic al căii native pe held-out rămâne exploratoriu, iar unitățile held-out sunt COMPROMISED (D1).
* Cifrele TRAIN din documente sunt ale D5 și nu descriu codul actual.

### Fișiere modificate

* `phonolab/provenance.py` (nou)
* `phonolab/stage_d.py`
* `phonolab/context.py`
* `phonolab/events.py`
* `phonolab/cancellation.py`
* `phonolab/contrasts.py`
* `phonolab/cli.py`
* `phonolab/grammar.py`
* `phonolab/resolution_study.py`
* `docs/STADIU-CERINTE-34.md`
* `docs/pasi/PAS-8.md`

### Verificare statică

* `py_compile` pe tot `phonolab/*.py`: fără erori.
* `pyflakes` pe toate fișierele modificate: fără mesaje.
* Import: `phonolab.stage_d`, `cli`, `contrasts`, `cancellation`, `context`, `events`, `provenance`, `resolution_study`, `grammar`.
* Calculul amprentelor producătorilor: AST din fișiere, fără măsurători.
* `parser().parse_args` pentru opțiunile noi.
* `grep` al consumatorilor.
* Scanarea AST a parametrilor nefolosiți.
