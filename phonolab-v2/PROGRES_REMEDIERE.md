# Registrul remedierii Phonolab V2 (după auditul PAS 9)

## Lotul curent

**L01 · DSR-23 (CRITICAL) · PROPUS, neautorizat.** Implementarea și rularea testelor așteaptă autorizarea separată. Etapele C și D rămân **neaprobate**.

* **Repere.** Lucru în `giigii91/piper`, ramura `ccr-f01b93b3-6fni21`, directorul `phonolab-v2/`. Codul auditat este `e10e1927e2c36adea302d591ccdf25c69047a679`. Commitul `53c0d19f34e58dddf0b2ea7007b465720ed16be3` adaugă numai cele cinci rapoarte AUDIT_*.md; `git diff e10e192 53c0d19 -- phonolab-v2/phonolab` este gol, deci numerele de linie din audit sunt valabile.
* **Constatarea, reverificată static în cod.** Separarea discovery / held-out din D se face prin `sha256("stage-d:" + unitate) < 1/3`, numai pe numele unității:
  * în modul `source_recording`, unitatea este `source_record_id`;
  * în modul `confirmed_speaker`, unitatea este `source_client_id`.

  Grupul de identitate fizică pe care îl construiește B (`dataset._assign_splits`: fișier, PCM, sursă, vorbitor) nu ajunge în `Segment` / EventSet. Două surse cu nume diferite și același PCM, sau același interval copiat, pot cădea în părți opuse. Hash-urile `source_pcm_sha256` și `segment_pcm_sha256` există deja în metadatele fiecărui rând (`context.METADATA_FIELDS`, `stage_d.EVENT_ROW_KEYS`), dar splitul nu le folosește.
* **Cerințe afectate.**
  * principal: **R31** (protocol strict, independența validării) și **R15** (split înaintea selecției, separarea populațiilor);
  * consecințe asupra R12, R21 și R24;
  * subcerințe PAS: 7.11 (criteriile finale nerelaxate), 8.7 (independența validării separată), 9.9 (identitatea datasetului).
* **Funcții de urmărit:**
  * `phonolab/cancellation.py:44–50` `split_units`: hash pe numele unității; aici trebuie introduse componentele conexe de identitate;
  * `phonolab/stage_d.py:537–586` `design_for`: alege unitatea și `recording`. `Design` (`decompose.py:52`) nu poartă hash-urile PCM, deci identitatea trebuie transmisă din `eventset.meta`;
  * `phonolab/stage_d.py:2467–2475` `analyze`: splitul și `report["protocol"]`. Aici se raportează componentele unite și perechile interzise;
  * `phonolab/stage_d.py:1662–1663` `cancellation`: fallback `split_units(design.unit)` când nu primește split;
  * `phonolab/stage_d_audit.py:129,143,208,269`: alți apelanți ai `split_units`, care trebuie să folosească aceeași regulă;
  * `phonolab/context.py:51–54,87–88,118–123,322–333`: `METADATA_FIELDS`, `Segment.metadata`, construcția segmentelor. Câmpul `Record.group` din B nu este transferat;
  * `phonolab/dataset.py:626–712` `_assign_splits`: referința B pentru gruparea fișier / PCM / sursă / vorbitor; nu se modifică;
  * consumatori ai măștilor `in_disc` / `in_held` (doar de verificat că primesc splitul corectat): `contrasts.verify_cover`, `stage_d._rare_path`, `stage_d.cancellation` → `cancellation.search/confirm`.
* **Criterii de acceptare pentru cazul defect** (AUDIT_TESTE_PAS_10.md, rândul DSR-23):
  * Stimul:
    * două surse cu `source_record_id` diferite, de exemplu A și B, cu același `source_pcm_sha256` și aceleași intervale;
    * numele sunt alese astfel încât `sha256("stage-d:A") < 1/3 ≤ sha256("stage-d:B")`, adică în părți opuse sub regula actuală;
    * aceeași construcție în modul `confirmed_speaker`, cu două `source_client_id` diferite;
    * o variantă cu `segment_pcm_sha256` identic din surse diferite.
  * Rezultat cerut:
    * toate rândurile cu aceeași identitate fizică sunt în aceeași componentă și în aceeași parte;
    * `report["protocol"]` listează componentele unite și perechile de unități care ar fi fost separate;
    * nicio reproducere sau confirmare nu este declarată între părți care au aceleași observații fizice;
    * un split furnizat din exterior care separă o astfel de componentă este refuzat înainte de calcul (legătura cu L05 / DSR-32);
    * o declarație `INDEPENDENT:` nu anulează refuzul.
* **Criterii de acceptare pentru controlul pozitiv:**
  * Pentru surse cu PCM și intervale distincte, partiția rezultată este identică cu cea de acum (aceleași mulțimi discovery / held-out), deterministă și independentă de ordinea rândurilor.
  * Numărul de rânduri și de unități nu se schimbă, iar unitățile distincte nu sunt unite fals.
  * Cazuri la frontieră:
    * un hash gol (`""`, valoarea implicită din `context.py:87–88`) sau invalid nu unește nimic;
    * rândul fără hash este raportat ca identitate neverificată, fără să fie eliminat.
* **În afara lotului** (doar notat):
  * pseudoreplicarea duplicatelor în aceeași parte rămâne la DSR-29 (L03) și DSR-11 (L37);
  * verificarea disjuncției la API-urile publice rămâne la DSR-32 (L05).
* **De ce DSR-23 merge primul**, deși în AUDIT_REMEDIERI.md §1 are înainte 1.1 și 1.2:
  * este CRITICAL;
  * folosește numai identități care există deja în metadate;
  * nu depinde de INT-05 (Python 3.10; mediul curent este 3.13) și nici de DSR-29 / DSR-26;
  * L05 (DSR-32) depinde de el.
* **Starea în registru.**
  * constatare: CONFIRMATĂ static la 53c0d19;
  * implementare: NEÎNCEPUTĂ;
  * test PAS 10: NEAUTORIZAT;
  * experiment sau hardware: NU NECESITĂ, fiindcă un stimul sintetic este suficient.
* **Pași după autorizare.**
  * L01: implementare, verificare statică, test pe cazul defect și pe control (numai dacă este autorizat), actualizarea acestui registru, commit și push.
  * Lotul următor propus este **L02** (INT-05, DSR-33).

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
| L01 | 1.3 | DSR-23 | — | Componente conexe de identitate fizică înaintea splitului intern discovery / held-out | PROPUS (curent) |
| L02 | 1.1 | INT-05, DSR-33 | — | SHA-256 incremental compatibil Python 3.10; partiția verificată înaintea citirii PCM (CLI și API) | PLANIFICAT |
| L03 | 1.2 | DSR-29, AR-09 | — | Unicitatea identității observației la ingestie și îmbinare; comparator de tabele cu cheie injectivă | PLANIFICAT |
| L04 | 1.2 | DSR-26 | L03 | Populația exclusă la aliniere păstrată, cu motiv și numitori, inclusiv în digestul datasetului | PLANIFICAT |
| L05 | 1.3 | DSR-32 | L01 | Disjuncția identităților verificată la orice API care primește discovery și held-out | PLANIFICAT |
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
| 1 | DSR-23 | CRITICAL | Aceeași înregistrare fizică poate apărea în discovery și held-out | L01 | — | R12, R15, R21, R24, R31; PAS 7.11, PAS 8.7, PAS 9.9 | `phonolab/dataset.py`, `phonolab/cancellation.py` | CONFIRMATĂ static (53c0d19) | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 2 | INT-05 | HIGH | Pe Python 3.10, încărcarea oricărui corpus nevid eșuează la primul WAV | L02 | — | R15, R16, R17, R31 | `phonolab/dataset.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 3 | DSR-33 | MEDIUM | Verificarea strictă a partiției în API vine după citire sau procesare | L02 | — | R15, R31; PAS 9.9 | `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 4 | DSR-29 | HIGH | Două înregistrări ale aceluiași segment pot dubla observația | L03 | — | R13, R15, R16, R21, R27, R31; PAS 9.9 | `phonolab/context.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 5 | AR-09 | MEDIUM | Comparația de tabele poate asocia rânduri după o cheie neinjectivă | L03 | — | R16, R20, R27 | `docs/rezultate-2.1/etapa-C2/analyze_c2.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 6 | DSR-26 | HIGH | Segmentele excluse la aliniere dispar din populația analizei D | L04 | L03 | R13, R16, R27; PAS 7.9, PAS 9.3, PAS 9.9 | `phonolab/context.py`, `phonolab/stage_d.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
| 7 | DSR-32 | HIGH | API-ul de căutare acceptă mulțimi discovery și held-out suprapuse | L05 | L01 | R15, R21, R24, R31 | `phonolab/cancellation.py` | DE VERIFICAT | NEÎNCEPUTĂ | NEAUTORIZAT | NU NECESITĂ |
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
| 2026-12-09 | — | Organizarea remedierii: registrul celor 156 de ID-uri, 56 de loturi, L01 propus | (acest commit) | Constatarea DSR-23 reverificată static. Nimic implementat, niciun test rulat. |
