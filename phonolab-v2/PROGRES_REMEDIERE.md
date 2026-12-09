# Registrul remedierii Phonolab V2 (după auditul PAS 9)

## Lotul curent

**L02 · INT-05 (HIGH), DSR-33 (MEDIUM) · PREGĂTIT, neautorizat.** Implementarea și testele așteaptă autorizarea separată. Etapele C și D rămân **neaprobate**.

* **Repere.**
  * Lucru în `giigii91/piper`, ramura `ccr-f01b93b3-6fni21`, directorul `phonolab-v2/`.
  * Baza este codul de după L01 (commitul `6dba05e`); auditul se referă la `e10e192`. Pentru `dataset.py`, `augment.py`, `context.py` și `cli.py` liniile din audit sunt încă exacte, iar L01 a modificat numai `stage_d.py`, `cancellation.py`, `decompose.py` și `stage_d_audit.py`.
  * În `stage_d.py`, liniile de după `design_for` s-au deplasat cu aproximativ +4, iar cele de după 1663 cu aproximativ +15.
* **Constatările, reverificate static în cod (CONFIRMATE).**
  * **INT-05.** `pyproject.toml:9` declară `requires-python = ">=3.10"`, dar `hashlib.file_digest` (API apărut în Python 3.11) este apelat în:
    * `phonolab/dataset.py:584` (`_read_root`, pentru fiecare WAV);
    * `phonolab/augment.py:284` (`plan_augmentations`, zgomotul ambiental).

    Pe Python 3.10 apare un AttributeError, care nu este prins de handlerul `(OSError, ValueError)`.
  * **DSR-33.**
    * `stage_d.dataset_identity` (`stage_d.py:339`) și `stage_d.collect_events` (`stage_d.py:371`) aleg sursele după `items[0].split`, adică după primul segment, apoi citesc PCM-ul sursei (`read_audio`) și scriu în cache înainte de a verifica fiecare segment. Un `ContextCorpus` construit în memorie, cu segmente TRAIN și TEST din aceeași sursă, este deci citit și măsurat.
    * `dataset_identity` nu aplică `_refuse(splits)`.
    * În CLI, `cli.py:879` cheamă `load_context(args.dataset)`, care decodează toate WAV-urile, inclusiv cele TEST (`dataset.py:582–600`, `context.py:261,280–318`), înainte de filtrul TRAIN din D.
* **Cerințe afectate.**
  * INT-05: R15, R16, R17, R31.
  * DSR-33: R15, R31; PAS 9.9 (identitatea datasetului verificată în CLI).
  * AUDIT_REMEDIERI.md §1.1 și §1.3.
* **Funcții de urmărit:**
  * `phonolab/dataset.py:582–587` `_read_root`;
  * `phonolab/augment.py:280–286` `plan_augmentations`;
  * un helper comun de SHA-256 incremental pe flux, pe blocuri, care trebuie să dea același digest ca `hashlib.sha256(bytes)`;
  * `phonolab/stage_d.py:335–347` `dataset_identity` și `phonolab/stage_d.py:351–392` `collect_events`. Partiția fiecărui segment se validează înainte de orice `read_audio` sau scriere, iar o sursă cu partiții mixte este refuzată;
  * `phonolab/context.py:135–139` `ContextCorpus.by_source` și `context.py:334–342`, unde încărcătorul detectează sursele mixte;
  * `phonolab/cli.py:875–882`: partiția trebuie derivată din manifest înainte de citirea PCM; o înregistrare TEST nu trebuie deschisă de `stage-d --dataset`.
* **Criterii de acceptare pentru cazul defect** (AUDIT_TESTE_PAS_10.md, rândurile INT-05 și DSR-33):
  * INT-05: fără `hashlib.file_digest`, cum este pe Python 3.10, încărcarea unui corpus sintetic cu un WAV trece de citirea primului fișier. Pentru un fișier gol și unul cu mai multe blocuri, digestul este egal cu SHA-256 calculat independent pe octeți.
  * DSR-33: un `ContextCorpus` în memorie cu două segmente TRAIN / TEST ale aceleiași surse, în ambele ordini:
    * `collect_events` și `dataset_identity` refuză înainte de a citi sursa;
    * o sondă pe `read_audio` sau o cale cu deschidere interzisă rămâne neapelată.
  * CLI: un manifest sintetic mixt, cu WAV-ul TEST inaccesibil, nu deschide acel fișier.
* **Criterii de acceptare pentru controlul pozitiv:**
  * același digest ca înainte pe Python 3.11+;
  * o sursă numai TRAIN este colectată normal;
  * o sursă numai TEST este ignorată fără a fi deschisă;
  * evaluarea generală B (care citește toate partițiile pentru integritate) rămâne distinctă de filtrarea obligatorie din D.
* **Experiment sau mediu.** Mediul curent are Python 3.11, 3.12 și 3.13, dar nu 3.10.
  * Cu Python 3.10 real (de exemplu instalat prin `uv`, dacă rețeaua permite), INT-05 poate fi verificat direct.
  * Altfel, testul simulează lipsa `hashlib.file_digest`, iar rularea pe 3.10 real rămâne marcată ca **necesară**.
* **După autorizare:** implementare, verificare statică, test pe cazul defect și pe control, actualizarea registrului, commit și push.

## Loturi încheiate

### L01 · DSR-23 (CRITICAL) · IMPLEMENTAT · VERIFICAT STATIC · TESTAT SINTETIC

* **Commitul codului:** `6dba05e`. Registrul a fost actualizat în commitul următor.
* **Defectul.** Splitul discovery / held-out al etapei D folosea numai hash-ul numelui unității (`cancellation.split_units`). Două copii redenumite ale aceluiași semnal puteau cădea în părți opuse.
* **Modificări (fișier: funcție):**
  * `phonolab/cancellation.py`:
    * noi: `identity_components`, `identity_split`, `split_design`, `check_split`, `SplitIdentityError`, `IDENTITY_KINDS`, `SPLIT_RULE`;
    * `split_units` devine wrapper fără identități, cu același rezultat ca înainte.
  * Regula de unire:
    * unitățile care au în comun aceeași înregistrare sursă (`recording` / `source_record_id`), același `source_pcm_sha256` sau același `segment_pcm_sha256` formează o componentă conexă (union-find, independent de ordinea rândurilor);
    * componenta merge în held-out dacă `sha256(salt:cea mai mică unitate) < 1/3`. O unitate izolată păstrează exact regula veche;
    * valorile goale nu unesc nimic. Hash-urile care nu au 64 de caractere hex (`provenance.valid_fingerprint`) nu unesc nimic;
    * ambele sunt numărate (`missing_values`, `invalid_values`, `rows_without_pcm_identity`), iar rândurile rămân în analiză.
  * `phonolab/decompose.py` `Design`: câmpuri opționale `source_pcm` și `segment_pcm` (implicit `""`), păstrate de `subset`. Constructorii poziționali existenți sunt neschimbați.
  * `phonolab/stage_d.py`:
    * `design_for` transmite `source_pcm_sha256` și `segment_pcm_sha256` ale fiecărui rând;
    * `analyze` face splitul cu `split_design` și raportează `report["protocol"]["physical_identity"]` (componente, componentele unite cu tipul de identitate, `separated_by_name_rule`, `pairs_separated_by_name_rule`, `overlap_after_split`, valorile lipsă sau invalide) și `held_out_unit_ids`;
    * `cancellation`: fallback-ul folosește `split_design`, iar un split primit este verificat cu `check_split`, cu `StageDError` înainte de orice calcul.
  * `phonolab/stage_d_audit.py`: cele patru apeluri folosesc `split_design`. Designurile sintetice de acolo nu au identități PCM, deci partiția lor este neschimbată.
  * `tests/test_remediere_l01.py`: 8 teste sintetice, nou.
* **Cerințe.**
  * R31 și R15 primesc garanția că o componentă de identitate fizică nu traversează splitul intern D.
  * R12, R21 și R24 rămân dependente de alte defecte.
  * Nicio cerință nu devine INTEGRALĂ: R15 și R31 au încă DSR-25, DSR-29, DSR-32, DSR-33, ST-16 și ST-17 deschise.
* **Verificare statică.**
  * `py_compile` și `pyflakes` sunt curate pe cele 4 module și pe test.
  * Scanarea AST nu găsește parametri nefolosiți noi; rămâne doar `cancellation.judge(p_in)`, care exista dinainte.
  * `grep`: nu mai există niciun apel `split_units` în etapa D. Rămân numai definiția și `__all__`.
* **Comenzile de test** (din `phonolab-v2/`, cu interpretorul venv al sesiunii, Python 3.13, pytest 9.2.0):
  * `python -m pytest tests/test_remediere_l01.py -q -p no:cacheprovider`
  * pe codul vechi: același fișier, rulat dintr-un worktree la `e2c4798`.
  * regresia D: `python -m pytest tests/test_stage_d.py tests/test_stage_d3.py tests/test_stage_d5.py -q -p no:cacheprovider -rfE`, pe codul nou și pe worktree-ul `e2c4798`.
* **Rezultate efective.**
  * **Înainte de corecție** (`e2c4798`): 6 eșuate, 2 trecute.
    * Cazul defect este reprodus: `copiile sunt în părți opuse: 5 rânduri ale lor în held-out` (sursa A și copia B; modul `confirmed_speaker`; intervalul duplicat din alt fișier).
    * Splitul extern care separă copiile nu este refuzat (`DID NOT RAISE StageDError`).
    * Două controale pozitive eșuează numai pentru că lipsește noul câmp de raport (`held_out_unit_ids`), nu din cauza defectului.
    * Trec: premisa (regula veche separă cele două nume) și determinismul la reordonarea rândurilor.
  * **După corecție** (`6dba05e`): **8 trecute, 0 eșuate**, în 1,5 s.
  * **Regresia D existentă:** identic pe codul nou și pe `e2c4798`: **57 trecute, 12 eșuate**, cu aceleași 12 ID-uri de test, în 670 s fiecare. Comanda a folosit `--deselect tests/test_stage_d.py::test_orchestrator_end_to_end_on_synthetic_events`.
    * Cele 12 eșecuri sunt anterioare lui L01 și au aceleași mesaje pe ambele versiuni: 1 în `test_stage_d.py`, 1 în `test_stage_d3.py`, 10 în `test_stage_d5.py`. Exemple: `stage_d_audit` cu `KeyError 'isolated:res32:crank1~2:rph_s'` (după ce apelul nou `split_design` din audit s-a executat fără eroare), `extend_chains` sau `triplet_relations` lipsă, așteptări D5 neactualizate. Corespund lui TS-01…TS-04 / L53 și altor loturi.
    * `test_orchestrator_end_to_end_on_synthetic_events` (o analiză completă, cu audituri sintetice) **nu s-a terminat** după peste 41 min de CPU nici pe `e2c4798`, nici pe codul nou. A fost oprit pe ambele, deci rezultatul lui este necunoscut. Lentoarea exista dinainte, nu vine din L01. Traseul real `analyze` → split este acoperit de `tests/test_remediere_l01.py`.
  * `tests/test_stage_d2.py` și `tests/test_stage_d4.py` nu se pot colecta nici pe `e2c4798` (ImportError `extend_chains`, `triplet_relations`). Este defectul vechi TS-02, planificat în L53.
* **Controale verificate:**
  * înregistrările independente ajung în ambele părți, iar partiția lor este identică cu regula pe nume;
  * reordonarea rândurilor dă un `report["protocol"]` identic;
  * două hash-uri goale și un hash invalid nu unesc înregistrări: trei unități, cu 15 rânduri raportate fără identitate PCM, iar niciun rând nu este pierdut.
* **Trasabilitate DSR-23 ↔ DSR-32.** Ambele ating `stage_d.cancellation` (`stage_d.py:1644–1675`).
  * L01 acoperă numai refuzul unui split dat din exterior care pune pe ambele părți unități din aceeași componentă de identitate fizică. Asta include aceeași unitate în ambele mulțimi, fiindcă o unitate este propria ei componentă. Testul: `test_external_split_that_separates_a_physical_copy_is_refused`.
  * **DSR-32 rămâne DESCHIS (L05).** Nu sunt acoperite:
    * API-urile publice `cancellation.search`, `cancellation.confirm` și `discover` (`cancellation.py:326–375` în audit), care primesc în continuare mulțimi neverificate;
    * proveniența splitului pentru scorurile precalculate;
    * criteriile proprii DSR-32 (o unitate comună, mulțimi identice, split autentic disjunct, refuz înainte de ajustare), care nu au fost testate.
* **În afara lotului:**
  * duplicatele exacte din aceeași parte încă pseudoreplică: DSR-29 (L03) și DSR-11 (L37);
  * datele reale nu au fost reanalizate; nu s-a rulat nimic pe TRAIN, VALIDATION sau TEST.
* **Consecințe.**
  * Pe un corpus cu copii redenumite, partiția D se schimbă față de rulările anterioare.
  * Fazele din checkpoint se invalidează automat, fiindcă amprenta de cod include `stage_d` și `cancellation`.
  * Raportul are câmpurile noi `protocol.physical_identity` și `protocol.held_out_unit_ids`.
* **Experiment sau hardware:** NU NECESITĂ, fiindcă stimulul sintetic este suficient.

## Legendă și reguli

* **Constatare:**
  * DE VERIFICAT: se reverifică în cod la începutul lotului;
  * CONFIRMATĂ: reverificată static în codul curent;
  * INFIRMATĂ: nu mai apare în cod; se notează dovada.
* **Implementare:** NEÎNCEPUTĂ → ÎN LUCRU → IMPLEMENTATĂ (commit) → VERIFICATĂ STATIC (py_compile, pyflakes, import, grep, AST).
* **Test PAS 10:** NEAUTORIZAT → AUTORIZAT → TRECUT sau EȘUAT (cu ieșirea). Scenariile și oracolul sunt rândul cu același ID din AUDIT_TESTE_PAS_10.md.
* **Experiment sau hardware:**
  * NU NECESITĂ: un stimul sintetic determinist este suficient;
  * EV-0n: rămâne deschis după test, conform AUDIT_COMPLET.md § EXPERIMENTAL_VALIDATION_REQUIRED. Asocierea de mai jos este o propunere care se confirmă la lot.
* Un ID trece la **ÎNCHIS** numai cu implementarea verificată static și testul trecut, iar experimentul, dacă este necesar, rămâne marcat separat. Nicio cerință nu devine INTEGRALĂ fără test, iar etapele C și D rămân neaprobate până la decizia utilizatorului.
* Legătura cerută pentru fiecare ID: **ID → lot → modificare (fișier:funcție, commit) → cerință → rezultatul verificării.** Coloanele de mai jos se completează pe măsură ce loturile avansează.

## Planul loturilor

Ordinea respectă dependențele din AUDIT_REMEDIERI.md. Dependențele între secțiuni sunt cele scrise acolo: §2 depinde de §1, §3 de §2, §4 de §3, §5 de §4 și §1, §6 de §2–§5, §7 de §1, §2 și §5, iar §8 se specifică în paralel și se interpretează după contracte. L01 este scos înaintea lui 1.1 și 1.2 (motivul este la „Lotul curent”).

| Lot | AUDIT_REMEDIERI | ID-uri | Depinde de | Tema | Stare |
|---|---|---|---|---|---|
| L01 | 1.3 | DSR-23 | — | Componente conexe de identitate fizică înaintea splitului intern discovery / held-out | ÎNCHIS (`6dba05e`) |
| L02 | 1.1 | INT-05, DSR-33 | — | SHA-256 incremental compatibil Python 3.10; partiția verificată înaintea citirii PCM (CLI și API) | PREGĂTIT (curent) |
| L03 | 1.2 | DSR-29, AR-09 | — | Unicitatea identității observației la ingestie și îmbinare; comparator de tabele cu cheie injectivă | PLANIFICAT |
| L04 | 1.2 | DSR-26 | L03 | Populația exclusă la aliniere păstrată, cu motiv și numitori, inclusiv în digestul datasetului | PLANIFICAT |
| L05 | 1.3 | DSR-32 | L01 | Disjuncția identităților verificată la orice API care primește discovery și held-out | PLANIFICAT (parțial atins de L01: doar `stage_d.cancellation`) |
| L06 | 1.3 | ST-20 | — | Valori canonice și reguli de conflict TXT/CSV în raportul de vorbitori | PLANIFICAT |
| L07 | 1.4 | ST-16, DSR-30 | L06 | Identitatea vorbitorilor: client pe rând, aliasuri univoce, stare ambiguă explicită | PLANIFICAT |
| L08 | 1.5 | ST-06, ST-17, ST-26 | — | Verificarea suprapunerii: sume prefixate, corpusuri nevide, suprapuneri locale, limita detecției | PLANIFICAT |
| L09 | 1.6 | ST-18, ST-24 | — | Importul negativelor: nume injective, manifest verificat, publicare atomică; licența exactă | PLANIFICAT |
| L10 | 1.6 | ST-19, ST-22 | — | Metadate: rata fiecărei surse, ambiguitatea unității, delimitatori TextGrid | PLANIFICAT |
| L11 | 1.7 | EN-05, INT-03 | — | Seturi sintetice cu toate partițiile; proveniența valorilor implicite alese pe TEST istoric | PLANIFICAT |
| L12 | 2.1 | AC-04, DSR-28, DSR-31 | §1 (L01–L11) | Validarea finitudinii și domeniului parametrilor; buget zero; moduri repetate | PLANIFICAT |
| L13 | 2.2 | DSR-22, AC-18, AC-14 | §1 (L01–L11) | Rezoluția ca (eșantioane, rată, identificator); parser comun; >64 de stări; admisibilitate pe hop și rată | PLANIFICAT |
| L14 | 2.2 | EN-02 | L13 | Codare injectivă a selectorilor numerici ai terminalelor | PLANIFICAT |
| L15 | 2.3 | DSR-06, AC-37, DSR-09 | §1 (L01–L11) | Identități distincte PCM / configurație / producători; proveniență per intrare și revizie | PLANIFICAT |
| L16 | 2.3 | AC-35, AC-36, DSR-20 | L15 | Diagnostic multirezoluție serializat; RESUME parțial; NPZ cu derivate de alt cod | PLANIFICAT |
| L17 | 2.4 | DSR-25, EN-10, EN-34 | L15, L16 | Legarea rând / coloană / valori / stări la încărcarea NPZ; revizie la import; digestul coeficienților | PLANIFICAT |
| L18 | 3.1 | TS-07 | §2 (L12–L17) | Dominanța în bandă pe același suport temporal | PLANIFICAT |
| L19 | 3.2 | AC-01, AC-03, INT-06 | §2 (L12–L17) | Limita formatului din norma L1 a ferestrei; formatul certificabil separat de grila dedusă; energia pe bandă | PLANIFICAT |
| L20 | 3.2 | AC-05, AC-13, AC-15 | L19 | Starea energiei nemăsurabile; toleranța de aliniere per sursă; predicția flat-top | PLANIFICAT |
| L21 | 3.3 | AC-02, AC-23, AC-34 | §2 (L12–L17) | Promovarea operanzilor; aceeași gardă de tip offline / streaming; overflow în statistici | PLANIFICAT |
| L22 | 3.4 | AC-06, AC-20, AC-22, AC-27 | §2 (L12–L17) | Derivate pe suport comun și grile neregulate; platou zero; momentul exportat | PLANIFICAT |
| L23 | 3.4 | AC-25, AC-26, AC-32 | L22 | Selecția gradului polinomial (Hausman), grad inferior identificabil, detectabilitate per segment | PLANIFICAT |
| L24 | 3.5 | AC-11, AC-29, AC-30, ST-11 | §2 (L12–L17) | Suport temporal: Bartlett pe distanțe reale, ferestre disjuncte, contraste de grup, unități ale înclinării | PLANIFICAT |
| L25 | 3.6 | AC-28, AC-31, DSR-18 | §2 (L12–L17) | Covarianța din separări locale; corelația de zgomot alb numai în modelul ei; reziduul de fază | PLANIFICAT |
| L26 | 3.6 | AC-07, AC-40, AC-43 | L25 | Faza invariantă numai cu raport armonic pe suport comun; comparația coerentă între rezoluții | PLANIFICAT |
| L27 | 3.7 | AC-09, AC-10, AC-16 | §2 (L12–L17) | Corespondențe: căutare incompletă propagată în cluster, buget fără buclă exponențială, confirmare pozitivă | PLANIFICAT |
| L28 | 3.7 | AC-41, AC-42 | L27 | MIXTURE cu două linii valide; limita scurgerii cumulate (INTERFERENCE) | PLANIFICAT |
| L29 | 3.8 | AC-08, AC-17, AC-19, EN-30 | §2 (L12–L17) | Streaming: convenția întârzierii, disponibilitatea descriptorilor, coada nealiniată, fără viitor | PLANIFICAT |
| L30 | 3.8 | AC-21, AC-24, EN-29 | L29 | Streaming: istoric mărginit, canale de la primul bloc, prefix consumat la eroare | PLANIFICAT |
| L31 | 4.1 | DSR-24, ST-10 | §3 (L18–L30) | O singură stare fizică per rând și proprietate în acoperire, relații, calea rară și export | PLANIFICAT |
| L32 | 4.2 | DSR-02, DSR-17, ST-04, INT-02 | §3 (L18–L30), L31 | λ numai pe contraste identificabile; rang și conectivitate; SE a medianelor pe unități informative | PLANIFICAT |
| L33 | 4.3 | DSR-01, DSR-19, INT-01 | §3 (L18–L30), L32 | Produse centrate cu termeni de ordin superior; identitate aritmetică vs incertitudine; constanța pe scară | PLANIFICAT |
| L34 | 4.4 | DSR-08, DSR-12 | L31, L32, L33 | Definiția completă a relației în reevaluare și export; inversarea lanțului | PLANIFICAT |
| L35 | 4.4 | DSR-13, ST-03 | L34 | Consolidarea a două proprietăți numai după valoare, suport, SE și proveniență | PLANIFICAT |
| L36 | 5.1 | ST-23, ST-01, ST-02 | §4 (L31–L35), §1 (L01–L11) | Porți de confirmare: test fonetic valid, IUT cu toate componentele, p = 0 distinct de p lipsă | PLANIFICAT |
| L37 | 5.2 | DSR-11, DSR-16, ST-27 | L36 | Familia statistică: prezență pe unități independente, BH comun, contraste nule păstrate | PLANIFICAT |
| L38 | 5.3 | DSR-15, ST-14, ST-21, ST-28 | L37 | Raportarea pe partiții: motive din măștile proprii, vocabular discovery, pașii complementari, FP unice | PLANIFICAT |
| L39 | 5.4 | AC-12, ST-05, ST-08 | §4 (L31–L35) | Măsuri descriptive: Welford, mase discrete, ranguri medii, constante nedeterminate | PLANIFICAT |
| L40 | 5.5 | ST-09, ST-12, ST-25 | §4 (L31–L35), L37 | Armonicitate pe unități; suport sub transformare înaintea rangului de invarianță | PLANIFICAT |
| L41 | 5.6 | EN-09, EN-17, EN-20, AR-05 | §1 (L01–L11), §2 (L12–L17) | Comparațiile motorului clasic: permutări pe înregistrare, reprezentare per pliu, referință fără monitor | PLANIFICAT |
| L42 | 6.1 | DSR-03, DSR-05, DSR-27 | §2 (L12–L17), §5 (L36–L41) | O tranzacție SQLite pentru lot, cost, țintă, cursor și frontieră; grupuri pe colecție | PLANIFICAT |
| L43 | 6.2 | DSR-07, DSR-14 | L42 | Spațiul de proprietăți versionat per fonem; familii complete numai după frontieră | PLANIFICAT |
| L44 | 6.3 | DSR-04, DSR-10, DSR-21 | L42, L43 | Catalog de istoric pe corpus / etichetă / selecție / revizie; export complet rar; generații atomice | PLANIFICAT |
| L45 | 7.1 | EN-06, EN-07, EN-13 | §1 (L01–L11), §2 (L12–L17) | Semnul zeroului; derivata determinantului; limita de eroare a exportului fix | PLANIFICAT |
| L46 | 7.1 | EN-08, EN-31 | L45 | Eșec de domeniu izolat pe rând; acordul măștilor Float32 / Float64 | PLANIFICAT |
| L47 | 7.2 | EN-03, EN-04, EN-24, EN-26 | §1 (L01–L11), §2 (L12–L17) | Memorie pinned și streamuri; recurența duplicată; OOM în înregistrări mari; dtype CUDA | PLANIFICAT |
| L48 | 7.3 | EN-11, EN-12, EN-14 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | Praguri calibrate profesor / elev; `--target` binar; ponderea worst_pair în AST | PLANIFICAT |
| L49 | 7.3 | EN-19, INT-04, TS-05 | L48 | Scalarea loturilor; efectul maximului neted; extrema pe logits mascați | PLANIFICAT |
| L50 | 7.4 | EN-15, EN-16, EN-18 | §1 (L01–L11), §2 (L12–L17) | Checkpoint al optimizatorului: identitatea intrărilor, dispozitiv / tip, spațiu privat per instanță | PLANIFICAT |
| L51 | 7.4 | EN-23, EN-25, EN-32, EN-33 | L50 | Pași per membru; întrerupere reluabilă; stare conservată după import / calibrare | PLANIFICAT |
| L52 | 7.5 | EN-21, EN-22, EN-27, EN-28 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | Plafonul adaptiv; precizia per formulă; L-BFGS; blocuri înghețate | PLANIFICAT |
| L53 | 8.1 | TS-01, TS-02, TS-03, TS-04 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | Probele C/D aliniate la contractele D11 / C8 (specificarea poate începe în paralel) | PLANIFICAT |
| L54 | 8.1 | AC-38, AC-39, ST-13 | §3 (L18–L30), L53 | Oracole C fără prag absolut depășit; raport numeric fără cazuri nemăsurate | PLANIFICAT |
| L55 | 8.2 | AR-01, AR-03, AR-08, TS-06 | §2 (L12–L17), §3 (L18–L30) | Contabilitatea observabilă: schema înaintea valorilor, cadre distincte, numitor zero | PLANIFICAT |
| L56 | 8.3 | AR-02, AR-06, AR-07, EN-01 | §2 (L12–L17) | Executabilitate: calibrare fixată, coduri de ieșire, gardă __main__, `doctor` | PLANIFICAT |

Total: 56 de loturi și 156 de ID-uri, fiecare atribuit exact unui lot.

## Registrul celor 156 de defecte

Ordinea urmează loturile. **Fișiere** sunt căile citate în constatare (AUDIT_COMPLET.md); apelanții și modulele afectate sunt în AUDIT_COVERAGE.md, în tabelul pe module și în fișele fiecărui fișier. **Cerințe** sunt extrase din matricea AUDIT_CERINTE_34.md și din textul constatării.

| # | ID | Sev. | Defect | Lot | Depinde de | Cerințe | Fișiere citate | Constatare | Implementare | Test PAS 10 | Experiment / HW |
|---:|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DSR-23 | CRITICAL | Aceeași înregistrare fizică poate apărea în discovery și held-out | L01 | — | R12, R15, R21, R24, R31; PAS 7.11, PAS 8.7, PAS 9.9 | `phonolab/dataset.py`, `phonolab/cancellation.py` | CONFIRMATĂ static (53c0d19) | IMPLEMENTATĂ, VERIFICATĂ STATIC (`6dba05e`) | TRECUT 8/8 (înainte: 6 eșuate, defect reprodus) | NU NECESITĂ |
| 2 | INT-05 | HIGH | Pe Python 3.10, încărcarea oricărui corpus nevid eșuează la primul WAV | L02 | — | R15, R16, R17, R31 | `phonolab/dataset.py` | CONFIRMATĂ static (L01 → L02) | NEÎNCEPUTĂ | NEAUTORIZAT | Python 3.10 real (indisponibil local) |
| 3 | DSR-33 | MEDIUM | Verificarea strictă a partiției în API vine după citire sau procesare | L02 | — | R15, R31; PAS 9.9 | `phonolab/stage_d.py` | CONFIRMATĂ static (L01 → L02) | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 4 | DSR-29 | HIGH | Două înregistrări ale aceluiași segment pot dubla observația | L03 | — | R13, R15, R16, R21, R27, R31; PAS 9.9 | `phonolab/context.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 5 | AR-09 | MEDIUM | Comparația de tabele poate asocia rânduri după o cheie neinjectivă | L03 | — | R16, R20, R27 | `docs/rezultate-2.1/etapa-C2/analyze_c2.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 6 | DSR-26 | HIGH | Segmentele excluse la aliniere dispar din populația analizei D | L04 | L03 | R13, R16, R27; PAS 7.9, PAS 9.3, PAS 9.9 | `phonolab/context.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 7 | DSR-32 | HIGH | API-ul de căutare acceptă mulțimi discovery și held-out suprapuse | L05 | L01 | R15, R21, R24, R31 | `phonolab/cancellation.py` | DE VERIFICAT | PARȚIAL prin L01 (`6dba05e`: numai componenta fizică în `stage_d.cancellation`); DESCHIS | NEAUTORIZAT (criteriile DSR-32 netestate) | NU NECESITĂ |
| 8 | ST-20 | MEDIUM | Identitatea de partiție din CSV lipsește din raportul de vorbitori | L06 | — | R31 | `phonolab/speakers.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 9 | ST-16 | HIGH | Aliasul local al vorbitorului unește persoane contradictorii | L07 | L06 | R12, R31 | `phonolab/dataset.py`, `phonolab/dataset_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 10 | DSR-30 | MEDIUM | Modul de vorbitor confirmat pierde aliasuri deja asociate unui cont | L07 | L06 | R12, R15, R27 | `phonolab/dataset.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 11 | ST-06 | MEDIUM | O amprentă vidă la final poate opri verificarea independenței | L08 | — | R15, R31 | `phonolab/audio_fingerprint.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 12 | ST-17 | HIGH | Un set gol sau o amprentă necomparabilă poate certifica independența | L08 | — | R15, R31 | `phonolab/dataset_audit.py`, `phonolab/audio_fingerprint.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 13 | ST-26 | MEDIUM | Raportarea suprapunerii de conținut compară întreaga aliniere | L08 | — | R15, R31 | `phonolab/audio_fingerprint.py`, `phonolab/dataset_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 14 | ST-18 | HIGH | Coliziuni de nume și reluare inconsistentă la importul negativelor | L09 | — | R14 | `phonolab/negatives.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 15 | ST-24 | MEDIUM | Identificatorul licenței este dedus dintr-un substring | L09 | — | R14 | `phonolab/negatives.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 16 | ST-19 | MEDIUM | Scalele temporale în eșantioane se pierd chiar când sunt declarate | L10 | — | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/corpus_links.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 17 | ST-22 | MEDIUM | Legăturile TextGrid pot altera etichete care conțin paranteze pătrate | L10 | — | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/corpus_links.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 18 | EN-05 | MEDIUM | Corpusul sintetic admis poate avea partiția TEST goală | L11 | — | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/benchcorpus.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 19 | INT-03 | MEDIUM | Alegerea unor valori implicite reutilizează scorurile TEST ale benchmarkului istoric | L11 | — | R15, R31 | `phonolab/end_to_end.py`, `docs/rezultate-2.1/etapa-2/classic_worst_pair.py`, `docs/ETAPA-2.md` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 20 | AC-04 | HIGH | Configurația admite NaN care dezactivează filtrarea de fiabilitate | L12 | §1 (L01–L11) | R11 | `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 21 | DSR-28 | HIGH | Repetarea unui mod CLI deplasează clusterele între etichete | L12 | §1 (L01–L11) | R7, R13, R16, R27, R31 | `phonolab/cli.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 22 | DSR-31 | MEDIUM | Buget negativ interpretat prin indexare Python și plan fără progres | L12 | §1 (L01–L11) | R16, R33; PAS 8.9 | `phonolab/cli.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 23 | DSR-22 | HIGH | Rezoluțiile fracționare dispar din analiza armonică, acoperire și calibrarea incertitudinii (include AC-33) | L13 | §1 (L01–L11) | R3, R8, R11, R19, R26, R27, R29; PAS 3.8, PAS 5.7, PAS 7.5 | `phonolab/events.py`, `phonolab/stage_d.py`, `phonolab/resolution_study.py`, `phonolab/uncertainty.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 24 | AC-18 | HIGH | Configurații cu multe rezoluții depășesc tipul int64 | L13 | §1 (L01–L11) | R8 | `phonolab/crossres.py`, `phonolab/tracking.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 25 | AC-14 | MEDIUM | Raportul de admisibilitate ignoră hop-ul și frecvențele de eșantionare mixte | L13 | §1 (L01–L11) | R8 | `phonolab/context.py`, `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 26 | EN-02 | MEDIUM | Doi selectori fizici distincți suprascriu același terminal | L14 | L13 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/features.py`, `phonolab/config.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 27 | DSR-06 | HIGH | Configurații C și D verificate separat (ipoteza 6) | L15 | §1 (L01–L11) | R6, R8, R16, R31; PAS 6.7, PAS 8.2, PAS 8.4, PAS 8.10, PAS 9.9, PAS 9.11 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 28 | AC-37 | HIGH | Baza de măsurători C poate combina producători diferiți cu aceeași versiune nominală | L15 | §1 (L01–L11) | R16, R17 | `phonolab/measure_run.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 29 | DSR-09 | HIGH | Proveniență atribuită întregii baze și acceptare C inconsistentă (ipoteza 9) | L15 | §1 (L01–L11) | R6, R16, R31; PAS 8.4, PAS 8.5, PAS 8.10, PAS 9.9 | `phonolab/provenance.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 30 | AC-35 | HIGH | Persistența măsurătorilor pierde diagnosticul multirezoluție | L16 | L15 | R7, R9, R16, R17; PAS 2.6 | `phonolab/measure_run.py`, `phonolab/tracking.py`, `phonolab/causal.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 31 | AC-36 | HIGH | RESUME parțial poate alătura rezultatul audio vechi metadatelor noi | L16 | L15 | R15, R16, R17, R31 | `phonolab/measure_run.py`, `phonolab/dataset.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 32 | DSR-20 | HIGH | Un NPZ cu proprietăți derivate de alt cod poate avea proveniență VERIFIED | L16 | L15 | R6, R16, R17, R31; PAS 8.1, PAS 8.2, PAS 8.4, PAS 8.5, PAS 9.9 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 33 | DSR-25 | HIGH | Verificarea NPZ nu leagă coloanele și valorile de metadatele declarate | L17 | L15, L16 | R6, R15, R16, R17, R31; PAS 8.1, PAS 8.4, PAS 9.9 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 34 | EN-10 | HIGH | Importarea rezultatelor permite altă revizie a algoritmului | L17 | L15, L16 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 35 | EN-34 | MEDIUM | Amprenta setului independent lasă coeficienții din afara blocării | L17 | L15, L16 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 36 | TS-07 | HIGH | Dominanța unei componente în banda proprie împarte puteri evaluate pe intervale diferite | L18 | §2 (L12–L17) | R5, R11, R19 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 37 | AC-01 | HIGH | Pragul determinist este prea mic pentru ferestre cu ponderi negative | L19 | §2 (L12–L17) | R1, R8, R11; PAS 1.2, PAS 1.3, PAS 1.4 | `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 38 | AC-03 | HIGH | Eticheta de cauză fizică depășește ce identifică grila decodată | L19 | §2 (L12–L17) | PAS 1.3, PAS 1.5, PAS 9.11 | `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 39 | INT-06 | HIGH | Pragul pentru energia unei benzi presupune o distribuție uniformă a erorii de format | L19 | §2 (L12–L17) | R5, R11, R26, R27 | `phonolab/measurement.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 40 | AC-05 | HIGH | Energia nemăsurabilă devine proprietate PRESENT | L20 | L19 | R5, R27; PAS 9.3 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 41 | AC-13 | MEDIUM | Localizarea în sursă fixează toleranța la PCM16 | L20 | L19 | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/context.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 42 | AC-15 | HIGH | Predicția multirezoluție trunchiază fereastra flat-top | L20 | L19 | R7; PAS 2.5, PAS 4.7, PAS 6.7, PAS 9.11 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 43 | AC-02 | HIGH | Puterea și avansul de fază se pierd înainte de conversia în Float64 | L21 | §2 (L12–L17) | R1, R17; PAS 1.2, PAS 1.3, PAS 1.4 | `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 44 | AC-23 | MEDIUM | Configurația Float64 poate folosi un motor Float32 în streaming | L21 | §2 (L12–L17) | R17; PAS 1.6, PAS 2.8 | `phonolab/causal.py`, `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 45 | AC-34 | MEDIUM | Valori finite conduc prin overflow la verdict statistic CONSISTENT | L21 | §2 (L12–L17) | R11, R19, R26 | `phonolab/uncertainty.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 46 | AC-06 | HIGH | Raportul pantelor se formează pe intervale diferite | L22 | §2 (L12–L17) | R3; PAS 3.5, PAS 4.2, PAS 4.5 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 47 | AC-20 | MEDIUM | Accelerația amplitudinii pe ancore neregulate folosește un pas greșit | L22 | §2 (L12–L17) | R2; PAS 3.2 | `phonolab/fourier.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 48 | AC-22 | MEDIUM | O inflexiune eșantionată exact la zero este omisă | L22 | §2 (L12–L17) | R2; PAS 3.1, PAS 3.6 | `phonolab/tracking.py`, `phonolab/causal.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 49 | AC-27 | MEDIUM | Valoarea derivatei și momentul exportat aparțin unor ancore diferite | L22 | §2 (L12–L17) | R2, R3, R4; PAS 3.2, PAS 3.6 | `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 50 | AC-25 | HIGH | Testul Hausman folosește varianțe incompatibile | L23 | L22 | R2, R3, R11, R26 | `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 51 | AC-26 | HIGH | O pantă măsurabilă dispare dacă un grad încă mai mare nu poate fi ajustat | L23 | L22 | R2, R3, R8; PAS 3.4, PAS 3.6 | `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 52 | AC-32 | MEDIUM | Stabilitatea fiecărui segment indexat își pierde limita de detectabilitate | L23 | L22 | R2, R3, R11; PAS 3.4, PAS 3.7 | `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 53 | AC-11 | MEDIUM | Unitatea derivatei înclinării spectrale pierde octava | L24 | §2 (L12–L17) | R6 | `phonolab/events.py`, `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 54 | AC-29 | HIGH | Testul divergenței pentru grup extinde nejustificat formula pentru doi membri | L24 | §2 (L12–L17) | R3, R11, R26; PAS 4.3, PAS 4.5, PAS 6.8 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 55 | AC-30 | MEDIUM | Corecția Bartlett comprimă întreruperile pe axa temporală | L24 | §2 (L12–L17) | R2, R3, R26; PAS 3.3 | `phonolab/trajectory.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 56 | ST-11 | MEDIUM | Ferestre cu eșantioane comune sunt numărate ca independente | L24 | §2 (L12–L17) | R8, R26, R29; PAS 6.8, PAS 7.1, PAS 9.8 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 57 | AC-28 | HIGH | Covarianța per cadru folosește separarea mediană a componentelor | L25 | §2 (L12–L17) | R3, R11, R26; PAS 3.2, PAS 4.5, PAS 6.6, PAS 6.8 | `phonolab/trajectory.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 58 | AC-31 | HIGH | Zgomotul reziduului de fază omite incertitudinea frecvenței și dependențele | L25 | §2 (L12–L17) | R2, R3, R9, R11, R26; PAS 6.8 | `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 59 | DSR-18 | HIGH | Corelația a două binuri sub zgomot alb este folosită ca limită universală | L25 | §2 (L12–L17) | R11, R26; PAS 6.5, PAS 6.6, PAS 6.8, PAS 9.1, PAS 9.11 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 60 | AC-07 | HIGH | Faza relativă a unei perechi nearmonice capătă statut de fază invariantă | L26 | L25 | R9, R30; PAS 4.5 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 61 | AC-40 | HIGH | Testul coerent tratează câștigul ferestrei ca exact la frecvențe incerte | L26 | L25 | R7, R9, R11, R26; PAS 2.5 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 62 | AC-43 | HIGH | Comparația coerentă folosește un coeficient Fourier diferit de cel măsurat | L26 | L25 | R7, R9, R17, R29; PAS 2.5 | `phonolab/events.py`, `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 63 | AC-09 | HIGH | O corespondență poate deveni certă deși un candidat din cluster mai are ipoteze neexaminate | L27 | §2 (L12–L17) | R7; PAS 4.6, PAS 4.8 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 64 | AC-10 | HIGH | Bugetul de corespondențe lasă o buclă exponențială activă | L27 | §2 (L12–L17) | R7; PAS 4.8 | `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 65 | AC-16 | HIGH | Confirmarea fizică poate proveni din lipsa oricărei măsurători valide | L27 | §2 (L12–L17) | R7; PAS 2.3, PAS 2.4, PAS 2.6, PAS 6.3, PAS 9.11 | `phonolab/crossres.py`, `phonolab/causal.py`, `phonolab/events.py`, `phonolab/surfaces.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 66 | AC-41 | HIGH | Verdictul MIXTURE nu verifică existența a două linii lungi valide | L28 | L27 | R7, R29; PAS 2.4, PAS 2.6 | `phonolab/crossres.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-02 |
| 67 | AC-42 | HIGH | Scurgerea cumulată de la mai multe linii nu este limitată de maximul unei singure linii | L28 | L27 | R7, R11, R26, R29; PAS 1.1, PAS 1.2 | `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-01 |
| 68 | AC-08 | MEDIUM | În modul cauzal întârzierea de grup include întârzierea ferestrei | L29 | §2 (L12–L17) | R9, R30 | `phonolab/events.py`, `phonolab/measurement.py`, `phonolab/tracking.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 69 | AC-17 | HIGH | Markerul temporal al deviației de fază permite citirea viitorului | L29 | §2 (L12–L17) | R9; PAS 1.6, PAS 2.8 | `phonolab/causal.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 70 | AC-19 | HIGH | Reconstrucția cauzală pierde coada nealiniată la hop | L29 | §2 (L12–L17) | R17 | `phonolab/fourier.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 71 | EN-30 | HIGH | Comanda de streaming WAV poate utiliza viitorul semnalului original | L29 | §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/cli.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 72 | AC-21 | MEDIUM | Modul streaming bounded păstrează istoric nemărginit | L30 | L29 | R2, R17; PAS 1.6, PAS 2.8 | `phonolab/causal.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 73 | AC-24 | MEDIUM | Canalele multiple acceptate offline provoacă eroare în streaming | L30 | L29 | R17; PAS 1.6, PAS 2.8 | `phonolab/causal.py`, `phonolab/measurement.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 74 | EN-29 | MEDIUM | O eroare târzie în `push` consumă în tăcere prefixul blocului | L30 | L29 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/recognize.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 75 | DSR-24 | HIGH | Stările de excludere diferă între tabelul de acoperire și relații | L31 | §3 (L18–L30) | R10, R13, R27; PAS 9.3 | `phonolab/coverage.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 76 | ST-10 | HIGH | Absența dovezii armonice este convertită în aperiodicitate | L31 | §3 (L18–L30) | R27, R29; PAS 7.3, PAS 7.6, PAS 9.8 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 77 | DSR-02 | HIGH | λ neidentificabil devine un coeficient exact (ipoteza 2) | L32 | §3 (L18–L30), L31 | R10, R11, R25; PAS 6.1, PAS 6.3, PAS 6.4, PAS 6.9, PAS 9.4, PAS 9.10 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 78 | DSR-17 | HIGH | Efecte de unitate neidentificabile în regresia coeficienților (include ST-07) | L32 | §3 (L18–L30), L31 | R10, R12, R25; PAS 6.4, PAS 9.10 | `phonolab/cancellation.py`, `phonolab/inference.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 79 | ST-04 | HIGH | Separarea înregistrării de vorbitor este declarată și când este imposibilă | L32 | §3 (L18–L30), L31 | R12 | `phonolab/decompose.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 80 | INT-02 | HIGH | O singură unitate poate produce SE finită pentru o mediană între unități | L32 | §3 (L18–L30), L31 | R10, R11, R25, R26; PAS 6.9 | `phonolab/cancellation.py`, `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 81 | DSR-01 | HIGH | Gradient nul al produsului centrat (ipoteza 1) | L33 | §3 (L18–L30), L32 | R10, R11, R26; PAS 6.1, PAS 6.2, PAS 6.3, PAS 6.4, PAS 6.9, PAS 8.7, PAS 9.2 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 82 | DSR-19 | HIGH | Overflow în validarea stabilității și în amprentă | L33 | §3 (L18–L30), L32 | R10, R11; PAS 5.8, PAS 6.1, PAS 6.5, PAS 9.2 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 83 | INT-01 | HIGH | O relație măsurabilă poate fi respinsă ca „constantă” numai din cauza unității numerice | L33 | §3 (L18–L30), L32 | R10, R11, R23, R32; PAS 6.5 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 84 | DSR-08 | HIGH | Confirmarea pierde definiția executabilă (ipoteza 8) | L34 | L31, L32, L33 | R4, R10, R16, R24; PAS 5.2, PAS 5.3, PAS 8.8, PAS 8.10, PAS 9.10, PAS 9.11 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 85 | DSR-12 | HIGH | Inversarea lanțului nu păstrează varianțele codurilor curente | L34 | L31, L32, L33 | R4, R10, R32, R33; PAS 5.4, PAS 5.8 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 86 | DSR-13 | HIGH | Coincidența în discovery elimină ipoteze acustic diferite | L35 | L34 | R10, R11, R24, R33; PAS 5.7, PAS 5.8 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 87 | ST-03 | HIGH | Identitatea atribuită unor proprietăți distincte | L35 | L34 | R10, R24, R33 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 88 | ST-23 | CRITICAL | Calea stabilității native poate declara reproducerea fără test fonetic valid | L36 | §4 (L31–L35), §1 (L01–L11) | R12, R21, R22, R24, R31; PAS 7.11, PAS 8.7, PAS 8.8 | `phonolab/stage_d.py`, `phonolab/decompose.py`, `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 89 | ST-01 | HIGH | Intersecția testelor poate ignora o intrare nedefinită | L36 | §4 (L31–L35), §1 (L01–L11) | R21, R22, R23, R32; PAS 7.11 | `phonolab/inference.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 90 | ST-02 | MEDIUM | Valoarea p exact zero pierde semnificația | L36 | §4 (L31–L35), §1 (L01–L11) | R23 | `phonolab/inference.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 91 | DSR-11 | HIGH | Pseudoreplicare și filtrare înainte de BH la exclusivitatea prezenței (include ST-15) | L37 | L36 | R12, R13, R27, R31; PAS 9.3 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 92 | DSR-16 | MEDIUM | Testele fonemelor rare sunt corectate în două familii | L37 | L36 | R13, R31, R33; PAS 7.9, PAS 9.4 | `phonolab/rare.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-03 |
| 93 | ST-27 | HIGH | Contrastele nule măsurate dispar din familia BH | L37 | L36 | R13, R24, R28; PAS 9.7 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 94 | DSR-15 | MEDIUM | Diagnosticele de discovery includ rândurile held-out | L38 | L37 | R15, R27, R31 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 95 | ST-14 | HIGH | Un fonem exclusiv held-out oprește verificarea tuturor contrastelor | L38 | L37 | R13, R15, R24, R28, R31; PAS 8.8, PAS 9.7 | `phonolab/stage_d.py`, `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 96 | ST-21 | MEDIUM | Raportarea fals-pozitivelor însumează aceleași decizii repetat | L38 | L37 | aria proprie (B / instrumente; fără cerință R1–34 citată) | `phonolab/validation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 97 | ST-28 | MEDIUM | Calea complementară pierde judecățile acustice held-out la export | L38 | L37 | R24; PAS 8.8 | `phonolab/stage_d.py`, `phonolab/contrasts.py`, `docs/STADIU-CERINTE-34.md` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 98 | AC-12 | MEDIUM | Corelația cu ranguri raportează 1 pentru două serii constante (include AR-04) | L39 | §4 (L31–L35) | R32 | `phonolab/context.py`, `docs/rezultate-2.1/etapa-C2/analyze_c2.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 99 | ST-05 | HIGH | Scara contrastelor depinde numeric de originea măsurătorii | L39 | §4 (L31–L35) | R11, R13, R24, R28; PAS 9.3, PAS 9.7 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 100 | ST-08 | MEDIUM | Histograma poate raporta suprapunere totală între distribuții disjuncte | L39 | §4 (L31–L35) | R13 | `phonolab/contrasts.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 101 | ST-09 | HIGH | Pseudoreplicare în dovada armonicității pe fonem | L40 | §4 (L31–L35), L37 | R12, R29; PAS 7.4 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 102 | ST-12 | HIGH | O transformare care șterge toate componentele poate îmbunătăți clasificarea fazei | L40 | §4 (L31–L35), L37 | R24, R30; PAS 7.7, PAS 7.8, PAS 8.3 | `phonolab/phase_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 103 | ST-25 | MEDIUM | Un coeficient neinformativ poate produce p semnificativ pentru o medie armonică lipsă | L40 | §4 (L31–L35), L37 | R27, R29; PAS 7.1, PAS 7.6, PAS 9.8 | `phonolab/harmonics.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 104 | EN-09 | HIGH | Rețetele derivate din același audio primesc permutări independente | L41 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 105 | EN-17 | HIGH | Permutările asupra reprezentării învățate folosesc etichetele de două ori | L41 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 106 | EN-20 | MEDIUM | Monitorul pe vorbitori rezervați intră în referința spectrală | L41 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 107 | AR-05 | MEDIUM | Incertitudinea diferenței de scor tratează formulele din același corpus ca replici independente | L41 | §1 (L01–L11), §2 (L12–L17) | R21 | `docs/rezultate-2.1/remediere-2.6.1/paired.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 108 | DSR-03 | HIGH | Rezultate și progres în tranzacții diferite (ipoteza 3) | L42 | §2 (L12–L17), §5 (L36–L41) | R16, R33; PAS 5.5, PAS 5.6, PAS 8.2, PAS 8.9, PAS 9.6 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-06 |
| 109 | DSR-05 | HIGH | Continuarea grupurilor omite frontiera de generare (ipoteza 5) | L42 | §2 (L12–L17), §5 (L36–L41) | R1, R3, R16, R33; PAS 4.3, PAS 5.6, PAS 5.9, PAS 7.10, PAS 8.9, PAS 8.10, PAS 9.6, PAS 9.11 | `phonolab/cli.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 110 | DSR-27 | MEDIUM | Bugetul de grupuri al altei colecții poate modifica o analiză | L42 | §2 (L12–L17), §5 (L36–L41) | R16, R33; PAS 8.1, PAS 8.9 | `phonolab/stage_d.py`, `phonolab/events.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 111 | DSR-07 | HIGH | Extinderea pool-ului rar invalidează pozițiile vechi (ipoteza 7) | L43 | L42 | R4, R10, R13, R16, R33; PAS 5.5, PAS 5.7, PAS 5.9, PAS 7.10, PAS 8.9, PAS 9.4, PAS 9.6, PAS 9.11 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 112 | DSR-14 | MEDIUM | Inventarele declară acoperire eronată | L43 | L42 | R10, R11, R33 | `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 113 | DSR-04 | HIGH | Estimările descriptive dispar înainte de export (ipoteza 4) | L44 | L42, L43 | R13, R20, R27; PAS 7.9, PAS 8.10, PAS 9.4 | `phonolab/rare.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 114 | DSR-10 | HIGH | Istoricul nu traversează schimbarea cheii (ipoteza 10) | L44 | L42, L43 | R16, R33; PAS 7.10, PAS 8.6, PAS 9.5 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 115 | DSR-21 | HIGH | Un director de raport poate combina două cercetări | L44 | L42, L43 | R16, R20, R33 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-06 |
| 116 | EN-06 | HIGH | Rescrierea „exactă” schimbă faza prin semnul lui zero | L45 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/simplify.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 117 | EN-07 | MEDIUM | Derivata determinantului este refuzată în puncte unde există | L45 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/ast.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 118 | EN-13 | HIGH | Limita de eroare a exportului fix omite eroarea rescrierii AST | L45 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/export.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 119 | EN-08 | HIGH | O singură valoare în afara domeniului elimină ferestre valide din același lot | L46 | L45 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 120 | EN-31 | MEDIUM | Diferențele de domeniu Float32/64 nu intră în verdictul de abatere numerică | L46 | L45 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-04 |
| 121 | EN-03 | HIGH | Refolosirea memoriei pinned după lansare CUDA parțial eșuată | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/pipeline.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 122 | EN-04 | LOW | A doua implementare a recurenței este inaccesibilă | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/incremental.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 123 | EN-24 | MEDIUM | Reducerea micro-lotului după OOM poate păstra întreaga înregistrare | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 124 | EN-26 | MEDIUM | Verificarea unui PCM rezident pe CUDA încearcă o conversie NumPy implicită | L47 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py`, `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 125 | EN-11 | MEDIUM | Fidelitatea cu praguri calibrate este calculată cu 0,5 | L48 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/distill.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 126 | EN-12 | HIGH | CLI `--target` este incompatibil cu ajustarea clasică | L48 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/cli.py`, `phonolab/optimize.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 127 | EN-14 | MEDIUM | Ponderea `worst_pair` dispare în pasul de ajustare a coeficienților AST | L48 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/optimize.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 128 | EN-19 | MEDIUM | Normalizarea pe masa lotului schimbă obiectivul statistic | L49 | L48 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 129 | INT-04 | LOW | Maximul neted nu garantează că fiecare pereche se îmbunătățește | L49 | L48 | R20 | `docs/REMEDIERE-2.6.1.md`, `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 130 | TS-05 | MEDIUM | Un logit mascat câștigă extrema unui rând valid | L49 | L48 | R19 | `phonolab/end_to_end.py`, `tests/test_gradient_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 131 | EN-15 | HIGH | RESUME al optimizatorului poate combina date și obiective diferite | L50 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 132 | EN-16 | HIGH | RESUME pe CUDA restaurează normalizarea pe CPU | L50 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (hardware) |
| 133 | EN-18 | HIGH | Două instanțe pot trunchia aceleași fișiere intermediare | L50 | §1 (L01–L11), §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-06 |
| 134 | EN-23 | HIGH | Formulele oprite primesc acoperirea și pașii altor membri | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py`, `docs/REMEDIERE-2.6.2-OPTIMIZATOR.md` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 135 | EN-25 | MEDIUM | Comparația optimizatoarelor numără ca actualizare trecerea dintre epoci | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 136 | EN-32 | HIGH | Întreruperea voluntară a optimizatorului poate primi verdict definitiv | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py`, `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 137 | EN-33 | HIGH | Includerea sau calibrarea unui rezultat elimină starea de optimizare neconcludentă | L51 | L50 | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/research.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 138 | EN-21 | MEDIUM | Bugetul adaptiv poate depăși plafonul solicitat | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 139 | EN-22 | MEDIUM | Sonda colectivă Float32 poate masca o formulă instabilă | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 140 | EN-27 | MEDIUM | L-BFGS ignoră rata configurată, programarea și reducerea după restart | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 141 | EN-28 | HIGH | Antrenarea numai a deciziei eșuează la împărțirea în micro-loturi | L52 | §1 (L01–L11), §2 (L12–L17), §5 (L36–L41) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 142 | TS-01 | MEDIUM | Două probe D5 cer rezultate incompatibile cu contractul D11 | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R19, R26, R31 | `tests/test_stage_d5.py`, `phonolab/context.py`, `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 143 | TS-02 | HIGH | Importurile vechi împiedică colectarea modulelor de regresie D2 și D4 | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R19; PAS 4.1, PAS 9.11 | `tests/test_stage_d2.py`, `tests/test_stage_d4.py`, `tests/test_stage_d5.py`, `phonolab/grammar.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 144 | TS-03 | MEDIUM | Probe C cer pragul și interfața dinaintea schimbării de format | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R8, R19 | `tests/test_stage_c_context.py`, `phonolab/measurement.py`, `tests/test_stage_c3.py`, `phonolab/surfaces.py` … | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 145 | TS-04 | MEDIUM | Probele de amestec și întrerupere pot trece după pierderea informației | L53 | §3 (L18–L30), §4 (L31–L35), §6 (L42–L44) | R2, R7, R19 | `tests/test_stage_c5.py`, `tests/test_stage_d4.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 146 | AC-38 | HIGH | Verificările sintetice C păstrează un prag absolut depășit de PAS 9 | L54 | §3 (L18–L30), L53 | R11, R19, R26 | `phonolab/measure_audit.py`, `phonolab/surface_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 147 | AC-39 | MEDIUM | Raportul numeric C poate trece cu cazuri nemăsurate sau componente pierdute | L54 | §3 (L18–L30), L53 | R2, R7, R8, R19, R27 | `phonolab/measure_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 148 | ST-13 | MEDIUM | Auditul de calibrare poate accepta o serie fără rezultate | L54 | §3 (L18–L30), L53 | R19, R21 | `phonolab/stage_d_audit.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 149 | AR-01 | MEDIUM | Comparatorul streaming poate raporta zero diferențe după pierderea unor cadre | L55 | §2 (L12–L17), §3 (L18–L30) | R19 | `docs/rezultate-2.1/etapa-C5/streamdiff.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 150 | AR-03 | MEDIUM | Numărătorul de acoperire folosește vârfuri în locul cadrelor | L55 | §2 (L12–L17), §3 (L18–L30) | R7 | `docs/rezultate-2.1/etapa-C5/resolutions.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 151 | AR-08 | LOW | Scenariile cu acoperire nulă primesc o rată numerică de respingere | L55 | §2 (L12–L17), §3 (L18–L30) | R19, R27 | `docs/rezultate-2.1/etapa-C3/sim_report_c3.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 152 | TS-06 | LOW | Raportul benchmarkului de decizie pierde trei diagnostice ale reprezentării | L55 | §2 (L12–L17), §3 (L18–L30) | R12, R19 | `bench/decision_audit.py`, `phonolab/end_to_end.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 153 | AR-02 | MEDIUM | Calibrarea istorică poate măsura aceeași configurație sub etichete diferite | L56 | §2 (L12–L17) | R11, R19, R26 | `docs/rezultate-2.1/etapa-C5/rho_f.py`, `phonolab/trajectory.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 154 | AR-06 | MEDIUM | Lansatoarele de comparație pot termina cu succes după un eșec | L56 | §2 (L12–L17) | R16, R19, R34 | — | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 155 | AR-07 | MEDIUM | Lansatoarele istorice cu multiprocessing nu sunt protejate pentru spawn | L56 | §2 (L12–L17) | aria proprie (B / instrumente; fără cerință R1–34 citată) | `docs/rezultate-2.1/etapa-D4/run_events_d4.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | EV-05 (Windows / spawn) |
| 156 | EN-01 | MEDIUM | `doctor` termină cu succes la verificări numerice eșuate | L56 | §2 (L12–L17) | aria proprie a motorului livrat anterior (fără cerință R1–34 citată) | `phonolab/doctor.py`, `phonolab/cli.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |

## Manifestări consolidate (nu sunt ID-uri canonice)

Cele 160 de observații inițiale includ patru manifestări reunite cu defectul lor comun. Nu au antet propriu în AUDIT_COMPLET.md, dar fiecare are un rând propriu de regresie în AUDIT_TESTE_PAS_10.md, care trebuie verificat împreună cu defectul canonic.

| Manifestare | Inclusă în | Lot |
|---|---|---|
| ST-15 | DSR-11 | L37 |
| ST-07 | DSR-17 | L32 |
| AR-04 | AC-12 | L39 |
| AC-33 | DSR-22 | L13 |

## Ce nu este defect

Acestea sunt doar urmărite, fără să fie remediate ca defecte:

* **PHYSICAL_LIMITATION**: PL-01 … PL-04. Programul trebuie să păstreze incertitudinea; legăturile sunt AC-03 / INT-06 (PL-02), ST-04 / DSR-17 (PL-03) și AC-17 (PL-04).
* **EXPERIMENTAL_VALIDATION_REQUIRED**: EV-01 … EV-06. Necesită experiment sau hardware real, inclusiv Maxwell SM 5.0 (EV-05) și întreruperi reale de alimentare (EV-06). Nu se închid prin teste sintetice.
* **FUTURE_STAGE**: FS-01 … FS-04 (etapele E, F/G, H/I, J). Etapa E nu începe, iar etapa 7 CUDA rămâne suspendată.

## Verificarea registrului

* ID-urile canonice au fost extrase din antetele `### <ID> · <SEVERITATE> · <titlu>` din AUDIT_COMPLET.md: **156 antete, 156 ID-uri unice**, fără duplicate.
* Pe severitate: CRITICAL 2, HIGH 86, MEDIUM 64, LOW 4, exact ca bilanțul din audit.
* Pe prefix: AC 42, AR 8, DSR 33, EN 34, INT 6, ST 26, TS 7.
* Fiecare ID apare o singură dată în tabelul de mai sus (156 rânduri) și este atribuit exact unui lot. Nu există ID-uri fără lot sau loturi cu ID-uri necanonice.
* Toate cele 156 de ID-uri au rând de oracol în AUDIT_TESTE_PAS_10.md (160 de rânduri: 156 plus cele 4 manifestări).
* Toate ID-urile din AUDIT_REMEDIERI.md sunt acoperite. DSR-33 apare acolo în 1.1 și în 1.3 și a fost atribuit lui L02 (1.1). AC-33, ST-07, ST-15 și AR-04 sunt manifestările consolidate de mai sus.
* Verificarea a fost făcută mecanic, cu aserțiuni care opresc generarea la orice abatere: număr, unicitate, acoperire de loturi și prezență în planul de teste.

## Jurnal

| Data | Lot | Acțiune | Commit | Rezultat |
|---|---|---|---|---|
| 2026-12-09 | — | Organizarea remedierii: registrul celor 156 de ID-uri, 56 de loturi, L01 propus | `e2c4798` | Constatarea DSR-23 reverificată static. Nimic implementat, niciun test rulat. |
| 2026-12-09 | L01 | DSR-23 implementat: split pe componente de identitate fizică, garda pentru split extern în `stage_d.cancellation` | `6dba05e` | Înainte: 6 eșuate / 2 trecute (defect reprodus). După: 8/8 trecute. Regresia D: aceleași 57 trecute / 12 eșuate pe codul vechi și pe cel nou (anterioare L01); testul end-to-end oprit pe ambele după peste 41 min. DSR-32 rămâne deschis. |
| 2026-12-09 | L02 | L02 pregătit: constatările INT-05 și DSR-33 reverificate static, criterii de acceptare | (commitul registrului) | Neautorizat. Nimic implementat. |
