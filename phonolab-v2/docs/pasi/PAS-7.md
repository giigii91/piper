# PAS 7 — Armonice, fază și foneme rare

Finalizează cerințele 9, 13, 27, 28, 29 și 30.

1. În "periodicity_subintervals()" utilizează frecvențele, amplitudinile și fazele efective ale fiecărui subinterval, nu valorile reprezentative ale întregii componente.
2. Detectează modificarea periodicității inclusiv când componentele continuă să existe, dar își modifică frecvențele.
3. Nu elimina intervalele necunoscute și nu declara tranziții măsurate peste acestea.
4. Corectează numărarea segmentelor distincte cu apariții și dispariții și modelele statistice care presupun independența subintervalelor corelate.
5. Verifică integrarea co-evoluției armonice și nearmonice la toate modurile și rezoluțiile eligibile. Extinderea din pasul 3 există deja; nu o rescrie inutil.
6. Nu impune frecvența fundamentală sau periodicitatea.
7. Integrează efectiv toate sensibilitățile fazei în selecție: canal, zgomot, reverberație, câștig, polaritate, rezoluție și pierderea măsurabilității.
8. Păstrează proprietățile sensibile pentru cercetarea relațiilor compensatoare.
9. Creează o cale matematică exploratorie pentru proprietățile fonemelor rare, inclusiv cele excluse de pragul global de 12 unități. Nu te limita la analiza AUC a proprietăților deja selectate.
10. Integrează această cale inclusiv în generatorul leneș, lanțuri, grupuri multicomponentă și registrul persistent.
11. Nu relaxa criteriile finale de confirmare.

EXCLUSIV IMPLEMENTARE. Nu scrii și nu rulezi teste, audituri, benchmark-uri sau TRAIN. Salvează raportul în "docs/pasi/PAS-7.md", publică modificările și oprește-te.

---

## Raport de implementare (PAS 7)

Exclusiv implementare. Nu am scris și nu am rulat teste, audituri, benchmark-uri sau TRAIN. Verificarea a fost doar statică (secțiunea „Verificare statică”).

### 1. Valori efective pe subinterval (cerința 29, punctul 1)
- Funcție nouă `harmonics.subinterval_table(components, parts, ...)`. Calculează tabelul **efectiv** pentru fiecare segment și rezoluție direct din punctele de traiectorie stocate. Nu recalculează STFT-ul.
- Pentru fiecare subinterval și fiecare componentă care îl acoperă, tabelul conține:
  - frecvența și nivelul median, cu SE pe ferestrele independente ale subintervalului (incertitudinea calibrată per punct sau, dacă e mai mare, dispersia ferestrelor);
  - punctele și ferestrele independente;
  - coerența reziduurilor de fază;
  - ordinul armonic dat de sită;
  - **blocarea de fază** `plv = |mean exp(i(n_ref·φ_b − n_b·φ_ref))|`. Este exact invariantă la originea timpului, la polaritate și la câștig. Se testează cu Rayleigh (aproximarea Zar), cu Bonferroni pe membri.
- O componentă care acoperă subintervalul, dar nu are niciun punct în el, rămâne NaN (nemăsurată). Valoarea nu este completată.
- `events.segment_features(..., subintervals=)` produce tabelele din aceleași traiectorii și dinamici GLS, fără o a doua trecere.
- `EventSet.subintervals` stochează tabelele `(mode, "res<label>") -> {row: table}`. Sunt incluse în `save`/`load`, în `from_rows`/`from_dense`/`finish` și în `eventset_digest`.
- `FEATURES_REVISION` devine `D8+D9+S11`.
- Un set de evenimente vechi, fără tabele, raportează `SUBINTERVAL_TABLES_MISSING`. Nu se revine la valorile reprezentative ale componentelor întregi.

### 2. Modificarea periodicității cu componente persistente (punctul 2)
- Pe lângă marginile date de apariția și dispariția componentelor, `_refine` împarte recursiv un subinterval la jumătate. Condiția: frecvența efectivă a unei componente care acoperă ambele jumătăți diferă între ele peste nivelul bilateral α=0,05 cu Bonferroni pe componente. Fiecare jumătate trebuie să aibă cel puțin o fereastră.
- Între două subintervale HARMONIC adiacente se raportează `modified` când `g` se mută peste `z·hypot(SE)`.
- Se mai raportează pe etichetă:
  - perechile adiacente cu schimbare de frecvență;
  - câte dintre ele au și schimbare de stare;
  - câte au periodicitate modificată;
  - schimbările de stare cu același set de componente;
  - schimbarea pantei seriei de amplitudini între subintervale HARMONIC adiacente.

### 3. Intervale necunoscute (punctul 3)
- Fiecare subinterval primește starea HARMONIC, NOT_HARMONIC sau UNKNOWN.
- UNKNOWN are motivul păstrat: `no_component`, `unmeasured_component`, `fewer_than_3_components`, `no_null_for_k` sau `no_decided_candidate`. Subintervalul nu este eliminat din secvență.
- O tranziție se declară numai între două subintervale decise **adiacente**. O schimbare peste unul sau mai multe UNKNOWN se numără separat, în `changes_unresolved_across_unknown`, și nu este tratată ca măsurată.
- Secvențele armonice se raportează ca limite `[runs_min, runs_max]`, pentru cazul în care sunt separate doar de UNKNOWN.
- `periodicity_coevolution` compară numai stări decise și numără UNKNOWN pentru fiecare rezoluție.

### 4. Numărare și model statistic (punctul 4)
- Numărările sunt distincte:
  - segmente cu apariție, cu dispariție, cu ambele și cu orice schimbare (reuniune);
  - totalul aparițiilor și al dispariițiilor (fiecare tranziție numărată);
  - segmente cu modificare și totalul modificărilor.
- Modelul `1 − α^d − (1 − α)^d` a fost **eliminat**: presupunea subintervale independente.
- Nulul nou: în fiecare rundă, fiecare componentă a segmentului este înlocuită cu frecvența de referință a unei componente extrase din aceeași unitate (permutare în interiorul unității). Extragerea se face **o singură dată pentru toate subintervalele componentei**, păstrând mișcarea relativă și SE-ul relativ. Astfel, subintervalele împart extragerile exact așa cum împart componentele în realitate.
- Din aceleași runde se obțin două lucruri:
  - nulul scorurilor pentru fiecare număr k de componente;
  - distribuția nulă a schimbărilor.
- Pe etichetă se raportează:
  - p Monte Carlo, comparând numărul observat de segmente cu schimbare cu cel din runde;
  - testul t cluster pe unități (observat − așteptat).

### 5. Co-evoluția armonică și nearmonică (punctul 5)
- `harmonic_analysis(modes=None)` folosește implicit **toate** modurile din setul de evenimente, inclusiv `isolated`, și toate rezoluțiile.
- În `stage_d`, coloanele perechilor se colectează pentru orice mod (regex `^\w+:res\d+:crank\d+~\d+:lr$`).
- `co_evolution` (extensia din pasul 3, nemodificată) se calculează acum **pe fiecare (mod, rezoluție)**, nu agregat. Eșantioanele dintre moduri și rezoluții sunt dependente.
- Se listează combinațiile eligibile care nu au perechi.

### 6. Fără frecvență fundamentală sau periodicitate impuse (punctul 6)
- Sita rămâne un test contra nulului.
- `g` este doar candidatul cel mai surprinzător dintre `f_low/n`.
- Absența periodicității și UNKNOWN sunt rezultate, nu eșecuri.

### 7. Sensibilitățile fazei în selecție (punctul 7)
- Funcția nouă `phase_audit.phase_profiles` atribuie fiecărei proprietăți de fază o clasă și un rang `PHASE_CLASSES`, în ordinea: invariantă în audit < dependentă de rezoluție < măsurabilitate limitată (pierdută sub o transformare) < sensibilă la zgomot < sensibilă la canal, ecou sau reverberație < neauditată < sensibilă la înregistrare (câștig, polaritate, origine de timp).
- Profilul include separat câștigul, polaritatea, originea timpului, canalul, primul nivel de zgomot care o mișcă, pierderile de măsurabilitate și starea de rezoluție.
- `gphx`, `qpc_*` și toate proprietățile, când auditul e oprit, sunt `NOT_AUDITED` (necunoscut, niciodată presupus invariant).
- Integrarea în selecție:
  - `stage_d`, selecția held-out: proprietățile sunt sortate întâi după `phase_rank`;
  - `cancellation`: fiecare relație primește `phase_classes` și `phase_rank` după cea mai slabă intrare de fază;
  - `cancellation.select`: ordinea este fiabilitate acustică → rang de fază → scor.
- Nimic nu este eliminat.
- `report["phase_profiles"]` este scris și în JSON.

### 8. Relații compensatoare (punctul 8)
- `phase_audit.compensation`: o diferență a **aceleiași** proprietăți la doi membri (`diff`; `logratio` pentru tipul ratio, de exemplu `phv`) se păstrează ca CANDIDATE/NATIVE în locul `RECORDING_SENSITIVE`, cu `phase_compensated`.
- Condiția: auditul a măsurat diferența și a găsit că nu este mișcată și nu este pierdută de nicio transformare de înregistrare care mișcă proprietatea.
- Proprietățile sensibile rămân în gramatică, în căutarea leneșă, în lanțuri și în fondurile căii rare.
- Rezumat: `phase_compensated_relations`, `by_phase_class_discovery`.

### 9–11. Calea exploratorie a fonemelor rare (punctele 9, 10, 11)
- Modul nou `phonolab/rare.py`:
  - **Statistica:** contrast pereche în interiorul unității, pentru prezență și pentru valoare (Hodges-Lehmann pe unități, scalat cu MAD-ul din interiorul unității). Testul este testul semnelor exact bilateral pe unități; unitatea este observația independentă.
  - **Pragul exact:** `RARE_MIN_UNITS = 6`, cel mai mic n cu `2^(1−n) ≤ 0,05`. Sub el niciun set de date nu poate atinge nivelul, deci starea este NOT_TESTABLE. Este o limită matematică, nu un parametru ales.
  - Corecție BH pe etichetă, peste toate testele de prezență și de valoare.
- Domeniul, în `stage_d._rare_path`:
  - **toate** proprietățile etichetelor rare (< min_units unități de descoperire), eligibile sau nu;
  - pentru **toate** etichetele, proprietățile excluse de pragul global de 12 unități.
- Calea nu se limitează la AUC-ul proprietăților deja selectate.
- Prezența pe etichetă și unitate se calculează din intrările rare (sparse), fără coloane dense. Coloanele se încarcă la cerere (`_LazyColumns`), cu memorie limitată la o etichetă pe rând.
- Relațiile căii rare se caută pentru fiecare etichetă, în `_rare_relations`:
  - prin **generatorul leneș** (`lazy_families`, round-robin persistent);
  - prin gramatica eageră fără coeficienți estimați (`power`/`lin` sunt excluse, pentru că ar fi estimate pe sub 12 unități);
  - prin **lanțuri** de evenimente (`ChainSpace`, frontieră persistentă, tăiere exactă la `RARE_MIN_UNITS` unități ale etichetei);
  - pe **grupuri multicomponentă**: proprietățile grupurilor de k ≥ 3 intră în fond și în familiile `group:`. Se raportează și grupurile lăsate neexaminate de registrul persistent de grupuri (`gpending`/`gtruncated`) în segmentele etichetei.
- Fiecare relație primește contrastul rar, `acoustic_class` și `phase_classes`.
- **Registrul persistent** are un cod separat pe etichetă în `RelationLedger` (`Checkpoint.ledger(name, phase, scope)`): relații, cursoare leneșe, frontieră de lanțuri.
- Bugete: `rare_budget=1000`, `rare_chain_budget=500`, plus `--continue-search`. CLI: `--rare-budget`, `--rare-chain-budget`.
- Cheia checkpoint-ului include țintele cursoarelor tuturor etichetelor. `PHASE_MODULES["rare"]` este setat.
- **Confirmarea nu este relaxată:**
  - candidații se retestează pe held-out doar ca replicare exploratorie;
  - `final_confirmation` este `NOT_CONFIRMABLE_BELOW_MIN_UNITS` când eticheta are sub `min_units` unități held-out, altfel `REQUIRES_STANDARD_HELD_OUT_CONFIRMATION`;
  - calea rară nu produce niciodată CONFIRMED (`summary.confirmed = 0`).

### Fișiere modificate
- `phonolab/harmonics.py`: `subinterval_table`, `_effective`, `_refine`, `_phase_locking`, `_rayleigh_p`, `_tilt`, noua `periodicity_subintervals`, `periodicity_coevolution` cu UNKNOWN, moduri implicite, co-evoluție pe (mod, rezoluție), docstring, `__all__`.
- `phonolab/events.py`: parametrul `subintervals` în `segment_features`, `FEATURES_REVISION` cu S11.
- `phonolab/stage_d.py`:
  - `EventSet.subintervals` (save, load, digest, constructori), `collect_events`;
  - co-evoluția pe toate modurile; profilurile de fază în selecție și în `cancellation`; compensarea;
  - `_LazyColumns`, `_rare_relations`, `_rare_path`, faza `rare`, `Checkpoint.ledger(phase, scope)`;
  - `ANALYSIS_DEFAULTS`, `PHASE_MODULES`, ieșiri JSON.
- `phonolab/phase_audit.py`: `PHASE_CLASSES`, `PHASE_SUFFIXES`, `UNAUDITED_PHASE`, `phase_profiles`, `phase_rank`, `compensation`.
- `phonolab/cancellation.py`: `select` ordonează după `phase_rank`.
- `phonolab/cli.py`: `--rare-budget`, `--rare-chain-budget`.
- `phonolab/rare.py` (nou).

### Limitări declarate
- Seturile de evenimente existente trebuie recolectate pentru tabelele S11; STFT-ul nu se recalculează. Până atunci, periodicitatea pe subintervale raportează `SUBINTERVAL_TABLES_MISSING`.
- `plv` nu este măsurat de auditul sintetic al fazei. Invarianța la înregistrare este derivată analitic; sensibilitatea la canal și cameră rămâne o condiție de validitate.
- Testul Monte Carlo al schimbărilor are rezoluția `1/(rounds+1)`, adică 1/21 cu `--harmonic-rounds 20`.
- Familiile cu coeficienți estimați (`power`, `lin`) nu sunt căutate pe calea rară.

### Verificare statică
- `py_compile`: OK pentru `stage_d.py`, `rare.py`, `harmonics.py`, `phase_audit.py`, `events.py`, `cancellation.py`, `cli.py`.
- `pyflakes`: fără mesaje pe aceleași fișiere.
- Import: `phonolab.stage_d`, `phonolab.rare`, `phonolab.harmonics`, `phonolab.phase_audit`, `phonolab.events`, `phonolab.cancellation`, `phonolab.cli` se importă fără erori. Valori verificate:
  - `RARE_MIN_UNITS=6`;
  - `FEATURES_REVISION=D8+D9+S11`;
  - 14 câmpuri în `SUBINTERVAL_FIELDS`;
  - ordinea `PHASE_CLASSES` cea de mai sus;
  - `ANALYSIS_DEFAULTS["rare_budget"]=1000`.
- Grep:
  - în `harmonics.py` nu mai este folosit `ton`/`toff` ca reprezentant al componentei pentru periodicitate;
  - modelul de independență `1 − α^d − (1 − α)^d` nu mai există;
  - faza `rare` este înregistrată în `PHASE_MODULES` și în ieșiri.
