# Pasul 5 — Gramatica, lanțurile și cercetarea progresivă

(textul exact primit)

Finalizează cerințele 1, 4, 10 și 33.

1. Elimină restricția "c > b" din generarea și extinderea lanțurilor.
2. Permite indici crescători, descrescători, revenirea la aceeași componentă, evenimente repetate și evenimente diferite ale aceleiași componente.
3. Utilizează identitatea fiecărui eveniment, nu numai rangul componentei.
4. Separă simultaneitatea, succesiunile mixte, incompatibilitatea și informația insuficientă.
5. Elimină abandonarea permanentă a lanțurilor din cauza selecției top-50 și a bugetului fix de 2.000 de extensii.
6. Implementează registru persistent și cursor inclusiv pentru extensiile lanțurilor și grupurilor multicomponentă.
7. Integrează toate familiile măsurabile proprii etapei D în gramatică, inclusiv proprietățile adimensionale compatibile și relațiile dinamice rămase neutilizate.
8. Păstrează verificarea dimensională, echivalențele matematice și generarea leneșă.
9. Mărirea bugetului trebuie să continue cercetarea fără abandonarea familiilor deprioritizate.

Nu transfera funcționalități incomplete ale etapei D către E–J.

EXCLUSIV implementare. Nu scrii și nu execuți teste. Fără audituri, benchmark-uri sau TRAIN. Oprește-te după modificări.

---

## Verificare (statică, fără teste)

Fișiere modificate: `phonolab/grammar.py`, `phonolab/stage_d.py`, `phonolab/events.py`, `phonolab/trajectory.py`,
`phonolab/cancellation.py`.

1. **Restricția „c > b” eliminată** — blocul lanțurilor eager din `generate()` (`by_stem`, `c > b`) și
   `extend_chains` / `_chain_name` / `ORDER_EVENTS` au fost șterse. Grep pe `c > b` și `extend_chains` în
   `phonolab/`: zero apariții. Lanțurile provin numai din `ChainSpace` (grammar.py), unde un lanț se extinde
   cu un eveniment la **oricare** capăt.
2. **Indici crescători/descrescători, revenire, evenimente repetate** — `ChainSpace.candidate` combină orice
   evenimente ale unei tulpini (mode, rezoluție, selector), fără condiție de rang. Fiecare eveniment apare o
   singură dată într-un lanț, dar o componentă poate apărea de mai multe ori prin evenimente diferite (`on@2`,
   `fmax@2`, `off@2`), iar evenimentele repetate au indexul lor (`fmax#k@r`). Orientarea canonică este
   `min(tokens, reversed)` (echivalență exactă: starea se inversează, ponderile rămân).
3. **Identitatea evenimentului** — tokenul este `tip@rang`; timpul indexat este absolut (`ton` + timpul
   relativ), prin `offset`. Numele relației este `chain(on@1,fmax#2@3,...)`. Pentru sincronizarea indexată
   între componente există operatorul nou `abs_per_duration`, cu onset-urile ca intrări exacte.
4. **Stări separate** (`_evaluate_chain`):
   - prezente: +1 / −1 (succesiune strictă), 0 (simultan), ±0.5 (o direcție cu legături simultane),
     2 (succesiune mixtă);
   - neprezente și numărate separat: CHAIN_INCOMPATIBLE (ordine implicită contrazisă de o ordine măsurată
     direct, sau de on ≤ e ≤ off), CHAIN_UNDECIDABLE (informație insuficientă), lipsă de incertitudine,
     INCOMPLETE.

   Cenzurarea vine din `ton_lim` / `toff_lim`, calculate nou în `entry_dynamics` (events.py) și declarate în
   `DYNAMIC_FEATURES` (trajectory.py).
5. **Fără top-50 și fără bugetul fix de 2.000** — bucla veche (`[:50]`, `chain_budget - len(...)`) a fost
   înlocuită cu `_chain_search` (stage_d.py):
   - frontieră servită round-robin după numărul de serviri (timp virtual: un lanț nou pornește de la
     contorul părintelui, deci nici seed-urile, nici lanțurile vechi nu sunt înfometate);
   - prioritatea doar departajează egalitățile;
   - `CHAIN_QUOTA` candidați per servire;
   - tăiere exactă: un lanț intră în frontieră doar dacă este prezent în ≥ `min_units` unități discovery
     (o extensie este prezentă numai unde este și lanțul).
6. **Registru persistent și cursor inclusiv**:
   - lanțuri: tabela `frontier` în `RelationLedger` (`frontier()` / `save_frontier()`), stările
     `chain_cursor` / `chain_pending_target`; frontiera și cursorul se salvează **după** commit-ul lotului în
     registru, iar un candidat deja evaluat nu consumă buget;
   - grupuri multicomponentă: clasa nouă `GroupLedger` (events.py, SQLite), cu tabelele `groups` și
     `cursors` per segment, rezoluție și selector, bazate pe `FEATURES_REVISION`.
     - `segment_features(..., group_budget, group_ledger, key)` refolosește grupurile salvate și pornește de
       la cel puțin cursorul anterior.
     - `group_candidates` include acum în ordine numai nivelurile generate complet, deci ordinea nu depinde
       de buget.
     - Bugetul de generare crește odată cu bugetul de evaluare și nu scade sub cel folosit anterior.
     - `collect_events` deschide registrul lângă cache (`.groups.sqlite`).
   - `FEATURES_REVISION` = `D8+D6+S9`.
7. **Familii măsurabile integrate** — `lazy_families` (grammar.py) produce fluxuri leneșe deterministe pentru
   component / pair / group / cross / segment:
   - aceeași proprietate între membri;
   - aceeași unitate în cadrul unui membru;
   - interacțiuni adimensionale (`1` sau `1/s`), inclusiv mărimile dinamice ale perechilor și grupurilor
     neutilizate de gramatica eager.

   `_lazy_search` (stage_d.py) le servește round-robin, cu `LAZY_QUOTA` candidați per servire, cu cursor,
   număr de serviri și epuizare per familie persistate în registru (`lazy_cursors`, `lazy_served`,
   `lazy_exhausted`, `lazy_cursor`). `inventory()` raportează `properties_reached_lazily` și `lazy_families`;
   `properties_in_no_relation` exclude proprietățile accesibile.
8. **Verificare dimensională, echivalențe, generare leneșă păstrate**:
   - `_typed` verifică `abs_per_duration` (`s` ×4), `chain` (toate `s`) și fiecare candidat leneș;
   - echivalența afină (`fingerprint`) se aplică acum și relațiilor de lanț și celor leneșe (intră în `scored`
     înainte de eliminarea echivalențelor);
   - `ChainSpace` și fluxurile leneșe nu listează nimic înainte de a fi cerut (`candidate(node, i)`,
     `islice(stream, cursor, None)`).
9. **Mărirea bugetului continuă cercetarea**:
   - `RelationLedger.target(budget, advance, prefix)` nu coboară sub cursorul persistent nici sub ținta unei
     căutări întrerupte, pentru relații, lanțuri și familii leneșe;
   - `--continue-search N` avansează toate trei căutările (`chain_advance` / `lazy_advance` iau implicit
     valoarea `advance`);
   - cheia checkpoint-ului fazei este `cancellation-t{rel}-c{chain}-l{lazy}`;
   - `ANALYSIS_DEFAULTS` conține `chain_budget = 2000` și `lazy_budget = 4000`, dar acestea sunt doar poziții
     de cursor, nu limite de abandon.
   - Raportul conține:
     - `chain_search`: frontieră deschisă, seed-uri deschise, lanțuri pe lungimi, min/max serviri;
     - `lazy_search`: per familie, poziție, serviri, epuizare;
     - `chains_evaluated`, `lazy_relations_evaluated`.
10. **Nimic transferat către E–J** — modificările sunt numai în modulele etapei D.

Verificări rulate:
- `py_compile` pe cele 5 fișiere: OK.
- `pyflakes` pe cele 5 fișiere: fără mesaje.
- Import: `phonolab.stage_d`, `phonolab.cli`, `GroupLedger`, `ChainSpace`, `lazy_families`: OK.
- grep: `extend_chains`, `c > b`, `[:50]` în căutarea lanțurilor: absente.

**Notă pentru pasul de teste** (nemodificate, nerulate acum). Testele existente care folosesc:
- `extend_chains`;
- denumirea veche a lanțurilor (`chain(...)` pe ranguri) sau stările vechi;
- numele vechi `per_duration` pentru sincronizarea indexată între componente (acum `abs_per_duration`, cu
  `+ton`);
- cheile `chains_extended` / `chain_rounds` (acum `chains_evaluated`, `chain_search`)

vor trebui actualizate.
