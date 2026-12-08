# Audit Phonolab 2

## Remedierea C5 și finalizarea D5 (NEAPROBATĂ)

- **Defecte găsite și remediate, cu teste de regresie:**
  - **`UNRESOLVED` fără dovadă (C).** Fereastra lungă marca puncte ale ferestrelor scurte. Acum marcarea se face numai cu dovadă fizică pe rezoluție (`crossres.py`), atât offline, cât și în streaming.
  - **Intervalele traiectoriei instabile sub zgomot.** Perturbarea dădea 172 de SE subestimate. Acum un interval există numai unde un pas îl decide, iar SE-ul ratei include zona limitelor; după corecție: 0 subestimate (semințele 1–4).
  - **Amprenta fazei netranzitivă.** Nu acoperea modulele importate indirect. Acum acoperă închiderea importurilor.
  - **Cheia tabelului C fără proveniență.** Acum proveniența intră în cheie și se verifică pe toate cele 3 170 de rânduri (`VERIFIED`).
  - **Abandonul permanent al familiilor peste buget.** Registrul are acum un cursor persistent, iar `--continue-search` continuă căutarea fără nicio reevaluare.
  - **SE lipsă tratat ca zero** în rapoarte, logaritmi și puteri. Acum e necunoscut, iar fiecare numitor e verificat față de propria incertitudine.
  - **Cifra de calibrare.** Documentația D4 scria 5,3 %; valoarea corectă este 48 / 1 000 = 4,8 %.
- **Suita completă:** 615 trecute, 4 omise, 0 eșecuri.
- **Auditurile:** `stage-d-audit` 115 / 115; `measure-audit` 121 / 121; `surface-audit` 216 / 216; `verify` recuperează PCM exact.
- **Limitări ale estimatorului găsite și neremediate** (schimbă criterii de excludere; așteaptă aprobarea):
  - toleranța fixă a testului `INTERFERENCE` (cauza a 73–92 % din rupturi; alarmă falsă pe un ton singur la SNR moderat);
  - pragul absolut −100 dBFS, care nu e invariant la câștig;
  - `RHO_F = 0,10`, care subestimează corelația cu Hann la 8 ms.
- **Corpus (TRAIN, `UNVERIFIED`):**
  - 0 anulări confirmate;
  - 4 relații native confirmate exploratoriu, de fapt un singur fenomen; la bugetul de 12 000 de relații nu mai sunt selectate;
  - 284 / 288 de perechi separate;
  - RESUME: 25 / 25 de fișiere identice.
- **Neverificat aici:** GPU, Windows și `confirmed_speaker` pe identități reale.

[Remedierea C5 / D5](REMEDIERE-C5-D5.md) · [Stadiul celor 34 de cerințe](STADIU-CERINTE-34.md)

## Etapa D, revizia D4 (finalizarea cerințelor parțiale)

- **Defecte găsite și remediate, cu teste de regresie:**
  - **SE anti-conservatoare.** Studiul de perturbare a găsit SE sub dispersia reală pentru `tmax`, panta medie a perechilor (`df`, `lr`, `sr`) și `toff`. Corecții: limita platoului pentru `tmax`, `std / √n_eff` pentru media seriilor în mișcare și limita de margine pentru marginile nedemonstrate. După corecție: 0 SE subestimate pe 808 trăsături și 1 209 relații.
  - **Auditul fazei.** `phv` se mișca la schimbarea câștigului pentru că zgomotul era aproape de podeaua absolută. Vibrato-ul de test depindea de deplasare. Ambele sunt corectate; niciun câștig nu mișcă faza.
  - **Pantă „sub limita fizică” pe TRAIN** (3 componente): era un reziduu de virgulă mobilă, `0,076 − 0,052 < 0,024`, la o durată egală cu limita. Duratele sunt acum pe grila cadrelor; 0 pante sub limită.
  - **Studiul empiric al acoperirii.** Fereastra de 240 ms marca `UNRESOLVED` componentele scurte în configurația comună. Ferestrele se măsoară acum separat, iar interacțiunea este raportată. Limitarea etapei C rămâne, nemodificată.
- **Auditul D4:** `stage-d-audit --seeds 5 --calibration-sims 200` trece **115 / 115** verificări. Cele 5 noi acoperă:
  - invarianța fazei la câștig;
  - invarianța la originea timpului pentru `rph`, coerență și întârzierea de grup;
  - auditul tuturor proprietăților de fază;
  - dependența de rezoluție;
  - SE niciodată anti-conservatoare (1 034 de comparații).

  Bootstrap-ul pereche respinge 4,0–5,5 % sub nul și 100 % cu efect real.
- **Reconstrucție:** `verify` recuperează PCM exact în Float32 și Float64; SNR în Float64: 301 dB (FFT) și 312 dB (STFT).
- **Corpus (TRAIN, `UNVERIFIED`):**
  - 0 relații de anulare confirmate;
  - 2 relații native confirmate pe unitățile reținute compromise (exploratorii);
  - 284 / 288 de perechi de foneme separate, ca în D3;
  - nicio pantă măsurată sub limita fizică;
  - RESUME: 25 / 26 de fișiere identice octet cu octet.
- **Neverificat aici:** GPU și Windows (etapa D nu atinge codul CUDA); `confirmed_speaker` pe identități reale.

[Etapa D](ETAPA-D.md) (§14) · [Stadiul celor 34 de cerințe](STADIU-CERINTE-34.md)

## Etapa D, revizia D3 (cerințele 21–34)

- **Defecte găsite pe TRAIN și remediate, cu teste de regresie:**
  - **15 din 40 de locuri reținute ajungeau `INSUFFICIENT_EVIDENCE`.** Relațiile erau alese fără să se verifice că pot fi testate pe unitățile reținute. Acum un loc se dă numai dacă unități × 33/64 ≥ 12 (pragul este neschimbat). După remediere au rămas 2 locuri insuficiente.
  - **Nulul sitei armonice era saturat** (percentila 95 = 1), din cauza toleranței care crește cu ordinul armonicului.
    - Componentele cu probabilitate de potrivire întâmplătoare ≥ 0,5 sunt acum excluse.
    - Scorul este coada Poisson-binomială, cu p-valoare pe segment și test binomial + BH pe fonem.
  - **Histograma rapoartelor împărțea 2/1 la ±12,5 cenți.** Coșurile sunt acum centrate pe k/48 octavă.
  - **Calea nativă avea elemente duplicate** (internal ≡ isolated la 64 ms). Duplicatele sunt eliminate și marcate.
  - **Descompunerea agregatelor pe unitățile reținute dura 1 915 s.** Cauza reală era suprasolicitarea CPU: N procese × N fire OpenBLAS. Fiecare proces de lucru are acum un singur fir BLAS, iar faza durează 44 s. Rularea completă de la zero produce rezultate identice octet cu octet.
  - **`stage-d` nu ar fi pornit pe Windows** din cauza lui `import resource` (numai POSIX). Memoria se măsoară acum cu `psutil` acolo unde `resource` lipsește, iar procesele folosesc explicit spawn. Testele acoperă fork și spawn; rularea pe Windows nu a fost făcută aici.
- **Auditul D3:** `stage-d-audit --seeds 5 --calibration-sims 200` trece 110/110 verificări, fără eșecuri. Bootstrap-ul pereche, pe 200 de simulări per scenariu, respinge în 5,0 % din cazuri sub nul, 5,5 % cu AR, 5,0 % cu asimetrie, 4,0 % dezechilibrat, 4,5 % aproape de zero și 100 % cu efect real. Un CI lipsă nu este înlocuit niciodată de o estimare punctuală.
- **Corpus (TRAIN, `UNVERIFIED`):**
  - 0 din 36 de relații promițătoare D1 supraviețuiesc;
  - 0 din 40 de relații D3 sunt confirmate pe unitățile reținute;
  - 80 din 102 proprietăți native rămân `LABEL` pe unitățile reținute.
- **Neverificat aici:** GPU (etapa D nu atinge codul CUDA); `confirmed_speaker` pe identități reale.

[Etapa D](ETAPA-D.md) (§12–§13)

## Etapa D: efectele unității și ale fonemului

- **Audit matematic** (`stage-d-audit`, 5 semințe): 64/64 verificări. Erorile medii ale ponderilor:
  - unitate −0,019 (vorbitor singur), fonem −0,045 (fonem singur), interacțiune −0,052;
  - componenta canalului −0,025, cu eroare individuală până la 0,23 la 2 înregistrări pe vorbitor;
  - λ −0,001.
- **Relații cunoscute recuperate** pe unități reținute la toate semințele: raportul frecvențelor, diferența de nivel, timpul normalizat la durată. Formula constantă dă `CONSTANT`, iar raportul fără fonem dă `COLLAPSE`.
- **Defect găsit pe corpus și remediat:**
  - descoperirea relațiilor era dominată de valori extreme. `(f3−f2)/(f2−f1)` avea ponderea fonemului 0,85 dintr-o singură valoare;
  - acum scorurile se calculează și pe ranguri, iar relațiile `OUTLIER_DRIVEN` nu sunt selectate;
  - test de regresie adăugat.
- **Bazele modelelor:** ortonormalizare Gram în două treceri în loc de SVD. ω² identic cu SVD până la 1e-14, de 3,5 ori mai rapid.
- **Corpus real (numai TRAIN, `UNVERIFIED`, unitate = înregistrare):**
  - 0 proprietăți de eveniment pur `UNIT`; 122 `UNIT_AND_LABEL`, 11 `LABEL`;
  - din 645 de relații, niciuna nu reduce efectul înregistrării separat de incertitudine pe 33 de unități reținute.
- **Neverificat aici:** GPU; modul `confirmed_speaker` pe identități reale (nu există în corpus).

[Etapa D](ETAPA-D.md)

## Remedierea C3 a etapei C

- **Defecte reproduse pe 88ded3a și remediate:**
  - testul de vecini sub AR(1) cu etichete ordonate în timp dădea 60–64 de fals pozitive la 100 (ρ = 0,9–0,95); acum 5–6, iar în simularea cu 200 de experimente rata este 0,05–0,07;
  - `long_tracks` număra puncte curate neconsecutive ([2, 3, 7, 8, 12] → PRESENT 1);
  - `peak_persistence` dădea PRESENT 0,0 când toate vârfurile lungi erau UNRESOLVED; acum UNMEASURABLE, cu acoperire 0 și 600 de vârfuri excluse.
- **Găsit pe corpusul real și remediat:** împărțire la zero în bootstrap-ul efectului pentru descriptori discreți constanți într-o replică.
- **Audit:** `surface-audit` 215/215; `measure-audit` 121/121.
- **Corpus real (TRAIN+VAL, TEST necitit):**
  - 44 de descriptori identici bit cu bit față de C5; 6 schimbați, 14 noi;
  - dependența de vecini: 967 → 744 DEPENDENT; din cele 967, 621 rămân, 315 devin NOT_DETECTED (nu independență), 28 INSUFFICIENT;
  - `inference_status = UNVERIFIED`: 97 de înregistrări, fiecare propria unitate.
- **Neverificat aici:** GPU, Windows.

[Remedierea C3 a etapei C](REMEDIERE-C3.md)

## Remedierea integrală a etapei C (C2)

- **Defecte reproduse pe 1ff62f1 și remediate** (test care pică pe codul vechi și trece pe cel nou):
  - INTERNAL depindea de exterior (până la 7 stări și 13 valori schimbate);
  - energia avea DC/Nyquist dublate (0,185 dB);
  - pragul brut era comparat cu energie normalizată;
  - pantele erau ajustate peste goluri;
  - relațiile între rezoluții comparau momente diferite (−0,341 dB în loc de +0,023);
  - ABSENT era dat pentru componente nerezolvate;
  - pseudo-replicare (p = 2·10⁻⁸ fără efect real).
- **Găsite pe corpusul real și remediate:**
  - verificarea de amestec acoperită de o singură rezoluție mai lungă: amestecuri de armonice raportate ca traiectorii la 4 ms în 46% din segmentele interne;
  - η² parțial deplasat (media nulă 0,088 > pragul 0,06).
- **Audit numeric pe familii:** 201/201 de verificări (`surface-audit`); `measure-audit` 121/121.
- **Streaming = offline cauzal:** 1.386 de valori comparate, 0 diferențe de stare, diferență relativă maximă 5,9·10⁻¹⁶.
- **Corpus real (TRAIN+VAL, TEST necitit):**
  - RESUME: 12.321 de măsurători refolosite, 0 recalculate;
  - dependența de vecini (internal): 19,2% înainte, 14,7% după, plus 516 teste INSUFFICIENT.
- **Neverificat aici:** GPU, Windows, flux real de microfon.

[Remedierea integrală a etapei C](REMEDIERE-C2.md)

## Remedierile etapei C

- **Cauzalitate:**
  - `measure_dataset` și `regenerate` folosesc acum calea cauzală pentru o configurație cauzală;
  - un defect vechi (decalajul timpului reasignat adăugat de două ori) făcea toate vârfurile cauzale `NONSTATIONARY`, iar testul de streaming trecea vacuu. Defectul este remediat și testele au acum verificări de non-vacuitate;
  - offline = streaming (complet și limitat): diferența este 0,0 pe 112.244 de valori. Prefixul este identic. Latența declarată acoperă `available_s` măsurat.
- **RESUME:** metadatele (etichetă, partiție, vorbitor, sursă, interval, condiții, proveniență) sunt verificate și actualizate fără recalcul. Audio-ul identic este reutilizat. Rândurile dispărute sunt șterse. `partition_integrity` verifică separarea partițiilor.
- **Streaming cu memorie limitată:** blocuri pierdute, restart și discontinuități sunt testate; memoria nu crește cu lungimea fluxului (20 s).
- **Parametri:** pragurile de fiabilitate pot fi numai înăsprite. Ferestre Nuttall și flat-top; rezoluții de la 0,5 la 240 ms. Forma închisă a transformatei ferestrei: 2,5e-15, de 60× mai rapidă.
- **Descriptori noi:** suprafață, regiuni, gradienți, curburi, deplasarea energiei (W1), relații între rezoluții aliniate după timpul fizic, stări ABSENT / PRESENT / UNMEASURABLE.
- **Context:**
  - 5.022/5.022 de segmente verificate exact în înregistrările sursă; nicio sursă în două partiții; TEST nefolosit;
  - pe TRAIN, testele de dependență de vecini sunt pozitive în 19,2% din cazuri în modul intern, față de 23,4% în context (aceleași teste).
- **Auditul numeric:** 121/121 de verificări trec.
- **Neverificat aici:** GPU, Windows.

[Remedierile etapei C](REMEDIERE-C.md)

## Strategia invarianților, etapa C (instrumentele de măsurare)

- **Ce s-a adăugat:**
  - STFT complex multirezoluție, sincronizat pe o grilă comună, păstrat nemodificat și reconstructibil;
  - frecvența instantanee prin reasignare și prin avansul de fază, timpul reasignat, amplitudinea și faza corectate pentru fereastră și pentru chirp;
  - un fanion de fiabilitate pentru fiecare coeficient;
  - urmărirea componentelor fără listă fixă de frecvențe, cu identitatea păstrată la intersecții;
  - descriptori locali cu erori standard;
  - apariție, dispariție, ordine, relații între componente, salturi de fază, tranzienți și regiuni distribuite;
  - streaming cauzal identic cu analiza offline;
  - stocare compactă cu RESUME (`measure`).
- **Auditul numeric** (`measure-audit`): 108 verificări ale erorii pe semnale cu adevăr analitic, toate trec pe CPU Float64. Ele includ complexul armonic: 24 de armonice, 0 puncte curate false în interiorul verificabil.
- **Remedieri descoperite prin audit, înainte de livrare:**
  - onset nedetectat când primele puncte erau marcate;
  - timpul tranzienților greșit cu câțiva ms;
  - amplitudinea chirp-urilor la ferestre lungi (−27 % la 64 ms), corectată prin `W(ν, c)`;
  - rate de chirp false pe modulații de amplitudine, respinse prin testul de model;
  - marcarea greșită ca amestec a unei componente FM neliniare;
  - interferența cu imaginea în oglindă lângă 0 Hz;
  - piste armonice fragmentate (zona de contopire redusă la 1 lob plus baleiajul pantei);
  - matricea temporară din `W(ν, c)`: memoria de vârf era 665 MB pentru 1 s și 2,5 GB pentru 4 s; după calculul pe blocuri este 190 MB și 504 MB.
- **Neverificat aici:** GPU (Quadro M1000M), Windows, corpusul real. [Etapa C](ETAPA-C.md)

## Remedierea etapei B

Cele patru probleme semnalate la aprobarea condiționată au fost remediate și testate. [Remedierea etapei B](REMEDIERE-B.md)

## Strategia invarianților, etapa B (identitatea vorbitorilor, negative, auditul datasetului)

- **Problema raportată:** cei 161 de identificatori `speaker` ai corpusului real sunt înregistrări-sursă, nu persoane.
- **Ce s-a adăugat:**
  - `speakers` leagă segmentele de conturile `client_id` din tabelele Common Voice, pe baza dovezilor textuale (coloane de clip, coloana `speaker`, prefixul fișierului) și a potrivirii audio unice opționale. Dovezile contradictorii sunt conflicte, nu alegeri. Nimic nu se inventează;
  - `Record.speaker_unit` face unitatea de analiză explicită, iar `speaker_analysis` din jurnalul cercetării spune dacă statisticile „pe vorbitor” sunt între persoane sau între înregistrări-sursă;
  - `negatives` importă negative reale, cu licența verificată și cu roluri separate (descoperire / validare / final) pe grupuri de independență;
  - `dataset-audit` verifică identitatea, scurgerile, acoperirea, calitatea, negativele, limitele pe unități independente și independența unui corpus final nou față de cele folosite.
- **Măsurat** pe CPU, pe un corpus sintetic de tip Common Voice (5.120 de segmente, 40 de conturi): toate segmentele legate, 0 conflicte, 40 de persoane regăsite, 0 scurgeri după `--resplit`.
- **Neverificat aici:** corpusul real, tabelele Common Voice reale și arhivele reale ESC-50 / FSD50K / MUSAN. [Etapa B](ETAPA-B.md)

## Versiunea 2.6.2, partea a treia (auditul și remedierea optimizatorului adaptiv)

Raportat de utilizator pe 2.6.1 (M1000M, 27 de foneme, 97 de vorbitori TRAIN): primele opt formule cu F1 0 %, `selected_state=initial`, `steps_run=60` (0,61–0,85 epoci), decizie zero; cu 300 de pași și LR 0,0035, TRAIN 5,82 % și VALIDATION 0 %.

Cauzele, reproduse pe CPU pe date sintetice generice cu 27 de clase și 97 de vorbitori:

- **Familia deciziei.** Calea comună folosea decizia afină (`JointConfig.decision="linear"`), iar `--decision auto` al cercetării nu ajungea la ea. Pe spectrul complex brut, cu faza nelegată de clasă, optimul afin al funcției echilibrate este decizia constantă. Optimul convex măsurat: F1 0,051 pe vorbitori noi la șansa 0,037, față de 0,830 cu decizie pătratică. Mai multe iterații nu pot ajuta.
- **Oprirea oarbă la epoci.** `eval_every=5`, `patience=4`, două restarturi: oprire mecanică la 60 de pași, sub o epocă. Fiecare restart revenea la starea inițială.
- **LR redus de două ori** după restart (decay^(2r)) și 1/4 la rollback NaN.
- **LR 0,035 prea mare** pentru multe clase. La 160 de pași, F1 pe vorbitori noi: 0,832 (LR 0,035) față de 0,868 (LR 0,0035); complex pătratic 0,642 față de 0,814.

Remedieri:

- decizia `auto` (pătratică pentru ieșiri complexe), transmisă căii comune;
- poarta de epoci;
- reducerea LR aplicată o singură dată;
- buget, rată de învățare, patience, evaluări și restarturi automate, înregistrate și reproductibile;
- diagnosticul explicit al deciziei constante (niciodată „convergentă”) și decizia convexă de rezervă;
- statusul `optimization_inconclusive`, reevaluabil (`--retry-inconclusive`, `--replay-filter inconclusive`);
- acoperirea datelor pe clasă, vorbitor și înregistrare;
- diagnosticul deciziei (argmax doar diagnostic, scoruri, UNKNOWN/AMBIGUOUS);
- rapoartele incrementale în timpul rulării și la RESUME;
- revizia algoritmului în jurnal.

Comparația pe CPU (aceleași date, F1 pe vorbitori noi, 2.6.1 → 2.6.2):

- spectrul complex: 0,206 → 0,913 (7 clase), 0,003 → 0,790 și 0,003 → 0,831 (27 de clase; decizia zero a dispărut);
- `abs` cu 97 de vorbitori: 0,818 → 0,872;
- `abs` pe datele ușoare: egal (−0,006 … +0,015);
- 40 de clase: regresie 0,836 → 0,806 (TRAIN 0,930 → 0,961);
- date neinformative: 0,034 la șansa 0,037, fără rezultat inventat;
- timp pe formulă: de 1–3,4 ori mai mare.

Suita: 268 de teste trecute, 3 omise.

Rezultatele comparative 2.6.1/2.6.2 și auditul matematic complet: [Remediere 2.6.2 — optimizator](REMEDIERE-2.6.2-OPTIMIZATOR.md). Nimic nu a rulat pe GPU în acest mediu.

## Versiunea 2.6.2, partea a doua (cercetarea pe GPU: defecte raportate de utilizator pe M1000M)

Raportat de utilizator, pe Quadro M1000M:
- în cercetarea comună pe GPU, 81 din 100 de formule au fost „respinse” cu `too many values to unpack (expected 2)`, cu zero iterații de optimizare;
- după corecția locală, cercetarea s-a oprit cu `KeyError: 'stream_launches'`.

Ambele defecte sunt reproduse în mediul de dezvoltare (CPU și dispozitiv CUDA simulat), cu același mesaj, la aceeași linie și în aceeași ordine.

- **Defectul 1: verificarea gradientului fără cadre PCM.**
  - Cauza: `_Engine.features` returna un tensor sau o pereche, în funcție de argumente. Pe GPU terminalele rezidente nu au `time_frames`, iar `_gradient_checks` despacheta un tensor.
  - Corecția: fiecare metodă are acum o singură formă de retur (`features`, `features_with_pcm`, `features_with_spectra`; `FeatureExtractor.inputs_with_validity`). Scanarea AST a întregului pachet nu mai arată alte funcții cu formă dependentă de argumente care să fie despachetate inconsistent.
  - Defect de izolare găsit la audit: în `fit_joint_many(errors="collect")`, o excepție la verificarea gradientului unei formule oprea tot grupul și era atribuită tuturor formulelor. Acum este izolată per formulă.
- **Defectul 2: contoarele GPU dinamice.**
  - Cauza: delta statisticilor presupunea că toate cheile există la începutul rulării.
  - `state.stats_delta`: o cheie lipsă valorează 0, un contor care scade contribuie cu valoarea curentă, gabaritele sunt excluse.
  - Defect separat corectat: maximele (`incremental_max_check_error`) se combinau prin adunare; acum se combină cu `max` în SQLite.
  - Reluarea jurnalelor existente, scrise fără aceste chei, este testată.
- **Auditul: erori software ≠ respingeri matematice** (`phonolab/failures.py`).
  - Până acum orice `ValueError` intern era marcat `rejected`.
  - Respingerile legitime au acum clase proprii (`Rejection`: `FormulaError`, `ConstantFeatures`, `InsufficientData`), alături de excepțiile IEEE.
  - Orice altă excepție primește statusul `software_error`, cu traceback complet, etapă, formulă, amprentă și versiune, fără scor.
  - Cercetarea se oprește (cod 2, `SystematicSoftwareError`) când același defect atinge `--software-error-limit` formule (implicit 3), după comiterea lotului și scrierea rapoartelor.
  - Reevaluarea după remediere: `--retry-software-errors` (același jurnal, rezistent la întreruperi) sau `resume --from-results ... --replay-filter software_errors|error:TEXT` (jurnal nou; și pentru jurnalele 2.6.1, unde defectul apărea ca `rejected`). Formulele selectate nu consumă din `--experiments`.
- **Traseul complet de cercetare.**
  - Noua verificare `doctor` `research_end_to_end_cpu_vs_cuda` rulează `discover` clasic și comun (cu `gradient_check`) pe CPU și pe placă. Cere zero erori software, gradiente verificate, pași de optimizare rulați și aceleași statusuri.
  - Pe simulator trece. Pe placă nu a rulat încă.
- **Înainte/după pe CPU:**
  - cercetarea clasică și cercetarea comună cu PCM sunt identice (indice, status, scor, pierdere);
  - pe traseul comun fără PCM (traseul GPU), înainte 4/4 formule antrenabile erau „respinse” de defect; după, sunt antrenate cu 4/4 gradiente verificate.
- **Neschimbate:** toleranțele, verificarea gradientului și principiile matematice.
- Raportarea iterațiilor comune folosește acum `steps_run` (pașii efectiv rulați), nu bugetul.

Suita: 253 de teste trecute, 3 omise. **Cercetarea completă pe M1000M cu 2.6.2 rămâne de confirmat pe placă** (comenzile sunt în [Remediere 2.6.2](REMEDIERE-2.6.2.md), secțiunea 7.7).

## Versiunea 2.6.2 (CuPy pe hardware real, D2H, precizie adaptivă, UTF-8, read-only)

**Măsurători reale pe Quadro M1000M (CC 5.0), raportate de utilizator** (2.6.1 cu corecția locală `.done`):
- `doctor` trece 9/9 verificări, `passed=true`.
- Pipeline FFT pe 32.000 de cadre în 125 de loturi: 0,3492427 s secvențial, 0,2858285 s în pipeline, accelerare 1,22186×.
- Identitate numerică exactă; `stream_slot_waits` = 0.
- Nu au fost reproduse în mediul de dezvoltare (fără GPU). 2.6.2 nu a rulat încă pe placă.

Defecte corectate:
- **Evenimentul CuPy** (confirmat pe placă): `cupy.cuda.Event` are `done`, nu `query()`. `pipeline.event_done` le tratează pe amândouă. Simulatorul are acum API-ul CuPy și reproduce eroarea versiunii 2.6.1.
- **D2H blocant:** `ndarray.get(stream, out)` bloca gazda la fiecare lot (de aici 0 așteptări pe M1000M). Copia se face acum cu `blocking=False`; versiunile CuPy fără acest argument revin la copia blocantă. Contoare noi: `async_downloads`, `blocking_downloads`.
- **Precizia adaptivă:**
  - Sonda era vacuă la decizia inițială zero: diferența logiturilor era exact 0, deci Float32 era acceptat fără verificare. Acum se compară și trăsăturile standardizate, cu aceeași toleranță 10⁻⁴.
  - Precizia se reverifică la coeficienții selectați; dacă eșuează, evaluarea finală se face în Float64.
  - Float32 explicit nu mai e raportat „acceptat” când sonda eșuează (`forced`).
- **UTF-8:** stdout/stderr CLI în pagina cp1252 dădeau `UnicodeEncodeError` la etichete IPA și diacritice. Ieșirea e acum reconfigurată la UTF-8; `nvidia-smi` și scripturile de rezultate folosesc UTF-8 explicit.
- **Read-only:** copiile rezidente CUDA (`_RowStore._to_tensor`) foloseau `torch.as_tensor` pe memmap-uri sau coeficienți read-only. Copia se face acum pe blocuri scriibile, fără alias și fără avertisment. Toate celelalte puncte de intrare au trecut testul dinamic cu intrări read-only.

Rezultate CPU identice cu 2.6.1: jurnalele de cercetare clasică și comună, antrenările Float64 și `auto` (bit cu bit). Toleranțele sunt neschimbate. Suita: 236 de teste trecute, 3 omise. [Remediere 2.6.2](REMEDIERE-2.6.2.md)

## Versiunea 2.6.1 (remedierea auditului independent al versiunii 2.6.0)

Cauzele constatărilor din audit, reproduse pe corpusuri sintetice cu 2–6 clase (datele auditului nu au fost disponibile):

- **Eșecul verificării gradientului** (`classifier_bias`, direcția aleatoare) nu provenea dintr-o eroare a gradientului. La decizia inițială zero toate logiturile sunt egale, iar min/max din termenul `separation` stau într-un colț. Diferențele finite centrale nu sunt acolo o derivată, iar valoarea analitică era un subgradient valid.
- **Defecte reale corectate:**
  - subgradientul la egalitate depindea de ordinea alfabetică a fonemelor (`tied_extreme` îl împarte acum egal, simetric);
  - verificarea modifica antrenarea (restaurare prin adunări; acum prin copiere, verificat bit cu bit);
  - cu `strict=False` se accepta o formulă cu fals pozitive la sensibilitate 100% (verificarea nouă `zero_false_positives` se aplică în ambele moduri).
- **Verificarea gradientului:**
  - detectează colțurile prin derivate laterale și rafinează pasul (h, h/16, h/256);
  - verifică strict într-un punct diferențiabil apropiat și după antrenare.

  Pe 6 clase × 6 formule × 3 seed-uri, 18/18 antrenări trec.
- **Fisher crește, iar cea mai slabă pereche scade:**
  - Fenomenul se reproduce în 39–44% din antrenări (spectru log|X'|).
  - Cauza: obiectivul face media penalizărilor pe perechi, practic media geometrică a raporturilor.
  - Raportul nou `pair_changes` arată fiecare pereche degradată.
  - Opțiunea `pair_temperature` (log-mean-exp) există, dar nicio agregare testată nu îmbunătățește semnificativ cea mai slabă pereche pe TEST, așa că implicitul rămâne media.
- **Efecte măsurate:**
  - Cercetarea clasică e neschimbată.
  - Antrenarea comună fără egalități e identică bit cu bit cu 2.6.0.
  - Cu egalități, rezultatele se schimbă de la primul pas (acuratețe TEST −0,021 ± 0,015, nesemnificativ).

Suita: 224 de teste trecute, 3 omise (CUDA, fără GPU). [Remediere 2.6.1](REMEDIERE-2.6.1.md)

## Versiunea 2.6.0 (etapa 6: fuziune manuală de kerneluri)

Locurile fierbinți găsite prin profilare au fost fuzionate pe CPU, la nivel NumPy, cu rezultate **identice bit cu bit** cu 2.5.0:
- decizia pe toate ferestrele deodată (`DecisionRule.decide_codes`), fără buclă Python: de 19,3× mai rapidă;
- acumularea metricilor de validare (`_summary_totals`, aceeași ordine a adunărilor prin `cumsum`): de 7,7× mai rapidă;
- leave-one-speaker-out și permutările de invarianță pe coduri întregi și centroizi tabelari: de 1,44× mai rapide;
- construirea cadrelor STFT dintr-un singur gather pe o vedere cu pas (`gather_frames`): STFT de 1,5–2,2× mai rapid.

Cercetarea cap-coadă pe CPU, cu jurnale identice: clasică de 1,65× mai rapidă, comună de 1,09×, densă (`--analysis-hop 1`) de 3,0–3,3×.

Corectat pe parcurs: o primă variantă a constructorului de cadre era mai lentă cu salt mare (`np.take` pe vedere cu pas) și nu trata poziții nesortate. Ambele au fost corectate înainte de livrare și sunt testate.

Respins după măsurare: fuziunea gather-urilor cubice din antrenarea comună (de 1,7–2,1× mai lentă, gradienți diferiți cu 4·10⁻¹⁵).

pyflakes curat. Doar CPU; pe GPU nu a rulat nimic, iar căile GPU sunt neschimbate. Suita: 214 teste trecute, 3 omise (CUDA, fără GPU). [Etapa 6 — schimbări, verificări, limitări, comenzi](ETAPA-6.md)

## Versiunea 2.5.0 (etapa 5: Fourier incremental)

Varianta incrementală a STFT-ului a fost rescrisă (`phonolab/incremental.py`):
- Se calculează direct din eșantioane, fără construirea cadrelor.
- Acceptă orice salt constant, cu tabele de rotație reduse modulo N (fără derivă de fază).
- Acoperă ferestrele de tip sumă de cosinusuri (Hann, Hamming, Blackman, Blackman-Harris, flat-top), printr-un nucleu spectral exact derivat din fereastra motorului. Bartlett rămâne pe FFT directă.
- Verificarea e relativă la scară, cu ancore FFT partajate la cel mult 64 de cadre și recalcul direct pe bloc.

Defecte corectate în varianta veche:
- eroare de fază de 2·10⁻¹⁴ (acum ~10⁻¹⁵);
- toleranță dependentă de scara semnalului;
- viteză de 3,4–3,9× mai mică decât FFT-ul direct;
- opțiunea `sliding` încetinea și calculele directe.

`--fft-algorithm` acceptă `batched` (implicit, identic bit cu bit cu 2.4.0), `sliding` și `auto` (alege calea incrementală doar unde o măsurătoare pe mașină arată ≥ 1,1×).

Rezultate măsurate pe CPU:
- Fereastra dreptunghiulară: `sliding` e de 1,17–1,82× mai rapid decât FFT-ul direct și de 1,5–6,0× mai rapid decât varianta din 2.4.0.
- Ferestrele cu nucleu sunt mai lente în NumPy (0,41–0,98×), deci `auto` le lasă pe FFT directă. Fuziunea aparține etapei 6.
- Cercetarea densă (`--analysis-hop 1`): 98,3% din cadre sunt calculate incremental, FFT-ul e de 1,52× mai rapid, iar statusurile și scorurile sunt identice.
- Cercetarea implicită nu se schimbă.
- `phonolab doctor` raportează `cpu_incremental_fourier`.

Doar CPU; pe GPU nu a rulat nimic. Suita: 200 de teste trecute, 3 omise (CUDA, fără GPU). [Etapa 5 — schimbări, verificări, limitări, comenzi](ETAPA-5.md)

## Versiunea 2.4.0 (etapa 4: pipeline GPU, fluxuri CUDA, memorie pinned, dublă bufferizare)

**Nimic nu a rulat pe GPU.** FFT-ul de cercetare nerezident lucrează acum în pipeline. Pe CUDA are două sloturi pe placă, cu buffere pinned de intrare și de ieșire, un flux non-blocking și un eveniment pe slot: copierea, cuFFT și copierea înapoi ale unui lot se suprapun cu construirea lotului următor. Pe CPU, FFT-ul rulează pe un fir de lucru cât timp se construiesc cadrele următoare. Înregistrările se decodează și se resamplează în avans, iar antrenarea comună nu mai decodează de două ori fiecare înregistrare. La lipsă de memorie, pipeline-ul se golește și lotul se înjumătățește, ca înainte. Rezultatele sunt identice bit cu bit cu 2.3.0, verificat pe spectre și pe cercetări clasice și comune complete. Pe CPU, STFT-ul e cu 25–41% mai rapid, iar raportul de invarianță de 1,78× mai rapid (identic). Cercetarea cap-coadă pe corpusul de test nu se schimbă măsurabil, fiind dominată de validare. Logica CUDA e verificată cu un simulator în care copierile rulează doar la așteptarea evenimentului. Simulatorul a găsit și un defect latent în `StreamedRFFT.finish`, corectat înainte de livrare. Suita: 181 de teste trecute, 3 omise (CUDA, fără GPU). [Etapa 4 — schimbări, verificări, limitări, comenzi](ETAPA-4.md)

## Versiunea 2.3.0 (etapa 3: Quadro M1000M, Maxwell CC 5.0)

**Nimic nu a rulat pe GPU.** Pentru M1000M, alegerea dispozitivului ține cont acum de build: PyTorch fără kernele `sm_50` (CUDA ≥ 12.8) și CuPy pentru CUDA 13 nu mai sunt folosite. `auto` trece pe CPU cu motivul scris, iar o cerere explicită se oprește cu un mesaj clar și cu comanda de instalare `cu126`. Profilul fiecărei plăci (FP64 1/32, fără FP16 rapid, nuclee tensor sau `torch.compile`, VRAM mică) apare în inventar și în diagnostic. Pe plăcile cu FP64 lent, o cerere Float64 de antrenare comună devine `precision="auto"`: Float32 este folosit numai dacă e verificat față de Float64, iar `hardware_profile="off"` dezactivează ajustarea. Pe CPU nu se schimbă nimic: benchmarkul comun e identic bit cu bit cu 2.2.0. S-a corectat o condiție de cursă reală în bufferul pinned dublu (un slot era rescris înainte de terminarea copiei asincrone) și o regresie din 2.2.0 (checkpoint-urile 2.1.1 erau refuzate la reluare). Noua comandă `phonolab doctor` măsoară pe placă paritatea cu CPU Float64, debitul FP32/FP64, lățimea de bandă, bufferul pinned și o antrenare CPU vs CUDA. Suita: 168 de teste trecute, 3 omise (CUDA, fără GPU). [Etapa 3 — schimbări, verificări, limitări, comenzi](ETAPA-3.md)

## Versiunea 2.2.0 (etapa 2: optimizarea cercetării și autocorectarea matematică)

`fit_joint_many` este integrat în motorul de cercetare: candidații comuni cu aceleași terminale se antrenează împreună, cu intrările și RFFT partajate, iar fiecare formulă își păstrează legea, optimizatorul și starea cea mai bună. Rezultatele sunt identice bit cu bit cu antrenarea separată și cu 2.1.1 (cercetare cu 13 formule), o formulă invalidă este izolată fără a le afecta pe celelalte, iar domeniul finit este parcurs în continuare complet și în ordine. Câștigul de viteză măsurat pe CPU este mic (−4,5% în motorul comun, nemăsurabil în cercetare). S-au adăugat termeni netezi pentru perechea cea mai slabă (comun și clasic, gradient verificat) și media Polyak a parametrilor; măsurați pe 3 seed-uri, nu au îmbunătățit TEST, deci sunt dezactivați implicit. Înaintea clasificatorului, fiecare candidat primește un raport de invarianță fără clasificator (Fisher, cea mai slabă pereche, fracțiunea de vorbitor, acuratețe leave-one-speaker-out și test de permutare pe înregistrări), cu poartă opțională `--invariance-gate`. Argumentele JSON funcționează acum și în PowerShell 5.1 (ghilimele eliminate de shell) și prin `@fisier.json`. Suita: 158 de teste trecute, 3 omise (CUDA, fără GPU). Nimic rulat pe GPU. [Etapa 2 — schimbări, măsurători, limitări, comenzi](ETAPA-2.md)

## Versiunea 2.1.1 (etapa 1: acumulare exactă pe micro-loturi)

În 2.1.0 termenii neaditivi ai funcției de eroare (separarea centroizilor claselor, componenta de vorbitor, stabilitățile pe grupuri, cel mai slab grup, perechile temporale) erau calculați pe fiecare micro-lot și apoi mediați; cum micro-loturile sunt grupate pe înregistrări, separarea dintre clase ieșea 0 în micro-loturile cu o singură clasă, iar gradientul legii spectrale varia cu până la 93% în funcție de micro-lot. Același calcul afecta monitorul celei mai bune stări și echilibrarea termenilor. Corecția calculează funcția o singură dată pe trăsăturile întregului lot și propagă gradientul înapoi prin fiecare micro-lot (VJP în două treceri): termenii devin identici pentru orice împărțire, iar gradientele coincid până la rotunjire (6,4 × 10⁻¹⁴ relativ), verificat și prin diferențe finite. Acuratețea pe benchmarkul sintetic rămâne la paritate (medie VAL/TEST 0,628 → 0,638, în limita variației între seed-uri). Suita: 144 de teste trecute, 3 omise (CUDA). Nimic rulat pe GPU. [Etapa 1 — defect, demonstrație, măsurători, limitări, comenzi](ETAPA-1.md)

## Versiunea 2.1.0 (remediere)

Defectele care explică simptomele raportate (subset fix de 512 observații, returnarea ultimei iterații chiar mai slabe decât starea inițială, spike-uri fără tăierea gradientului, interpolare cu derivată discontinuă, unități PCM dependente de adâncimea de biți, suprapuneri tratate ca o clasă opacă, decizie monotonă pe trăsături scalare) au fost corectate și testate. Pe corpusul sintetic dificil, cu 3 seed-uri și același buget, acuratețea medie VAL/TEST este 0,6277 în 2.1 față de 0,6185 în 2.0, adică **paritate** în limita variației între seed-uri. Legea învățată crește separarea claselor în spectrul transformat pentru toate formulele măsurate. Nimic nu a fost măsurat pe vorbire naturală sau pe GPU. Suita: 139 de teste trecute, 3 omise (CUDA). Secțiunile de mai jos descriu livrarea 2.0 și rămân valabile ca istoric. [Remediere 2.1 — cauze, schimbări, măsurători, limitări, comenzi](REMEDIERE-2.1.md)

## Rezultat

Inventarul, ponderile clasificatorului și validarea sunt dimensionate din etichete. Testele au parcurs 40, 100 și 200 de clase, au reantrenat structuri existente după extinderea cu o etichetă IPA și au verificat respingerea unei cereri de export de producție pentru un candidat sintetic. Exemplul anterior cu șapte vocale rămâne un corpus de test.

Rezultatul Common Voice raportat de utilizator a fost de 27,78% pe 18 fragmente pentru candidatul anterior, cu 12 fals pozitive și specificitate 7,69% pentru clasa analizată. Aceste înregistrări și jurnalul experimentului nu au fost furnizate în spațiul de lucru. Valorile sunt referința utilizatorului, nu o măsurătoare repetată în această livrare.

## Gradient prin reprezentarea spectrală

Testul controlat cu 16 observații din două identități sintetice ținute separat a executat alternanța parametrilor temporali, spectrali și de decizie. Pierderea a scăzut de la 0,838791 la 0,164427, iar clasificarea celor 16 observații a avut acuratețe 1,00. Toate cele zece verificări prin diferențe finite au trecut, cu discrepanță absolută maximă de 6,70 × 10⁻¹⁰. Au fost inspectate gradientele pentru deformările de timp și frecvență, câștig, fază, matricile de rang redus, un coeficient AST și bufferul PCM al RFFT. Discrepanța relativă între RFFT din grafic și referința salvată a fost 1,57 × 10⁻¹⁶. [Teste și procedură](../tests/test_end_to_end.py) · [Matematica grafului](OPTIMIZARE.md)

## Comparația A–F

Au fost folosite trei clase IPA sintetice, 24 de identități, două fragmente per clasă și patru tipuri de controale fără vorbire. Fiecare variantă a încercat 12 structuri din același domeniu canonic. Patru dintre ele au primit scor în fiecare variantă. A–E au folosit același prefix. F a schimbat ordinea prin propuneri adaptive. Selecția și ajustarea pragurilor au precedat TEST.

| Variantă | Macro-F1 în evaluarea VALIDATION | Potrivire exactă | Statut |
| --- | ---: | ---: | --- |
| A · metode fără gradient | 0,1111 | 0,3667 | respinsă |
| B · gradient la clasificator | 0,6000 | 0,7333 | respinsă |
| C · gradient la coeficienți AST | 0,6000 | 0,7333 | respinsă |
| D · aliniere energetică | 1,0000 | 1,0000 | candidat promițător |
| E · optimizare spectrală comună | 0,6190 | 0,8000 | respinsă |
| F · optimizare comună și propuneri adaptive | 0,6190 | 0,8000 | respinsă |

Alinierea energetică D a avut cel mai mare scor în această comparație. E și F au rămas sub D. În cel mai bun candidat E, pierderea de antrenament a scăzut de la 0,823795 la 0,630987. Referința Float64 și RFFT din grafic au diferit relativ cu 2,83 × 10⁻¹⁶. Măsurarea CPU a indicat 0,158 s pentru operațiile backward în 12 pași, din aproximativ 0,576 s în bucla de antrenare a candidatului. [Ablații complete și urme de optimizare](rezultate-v2/ablation.json)

Formula comună evaluată ulterior pe TEST a avut macro-F1 **0,2222**, 50 de fragmente și cinci identități sintetice. Fracția pozițiilor matematice cu istoric real complet a fost 0,7612. Candidatul a rămas respins, fără export de producție. Calibrarea cu 29 de permutări a avut p ajustat 0,2667 la opt structuri încercate. Două pliuri exterioare după vorbitor au reluat fiecare căutarea pe cinci structuri și au produs evaluări diagnostice. [TEST](rezultate-v2/independent.json) · [Permutări](rezultate-v2/calibration.json) · [Validare imbricată](rezultate-v2/nested-speaker.json)

## Distilare

Pentru profesorul din experimentul comun, un student cu patru termeni a avut același macro-F1 de 0,6190 în VALIDATION. Eroarea RMSE a probabilităților față de profesor a fost 0,0744, iar concordanța etichetei cu scor maxim a fost 0,8563. Profesorul și studentul rămân artefacte experimentale.

Separat, testul controlat cu relație neliniară cunoscută a încercat toate cele 24.270 de structuri din gramatica specificată. A recuperat un produs între patru componente Fourier la ferestre și poziții diferite, cu o relație de fază și componente individual slabe. Pe 48 de forme de undă sintetice separate, eroarea RMSE a probabilităților a fost 2,81 × 10⁻⁹. [Auditul distilării pe profesor](rezultate-v2/distillation.json) · [Studentul experimental](rezultate-v2/student.json) · [Testul relației controlate](../tests/test_distill.py)

## Verificări numerice și hardware

- Verificarea FFT/IFFT Float64 pe PCM16 sintetic a dat eroare absolută maximă 6,18 × 10⁻¹¹ unități PCM. Pentru STFT/ISTFT Float64 eroarea maximă a fost 2,55 × 10⁻¹¹. Compararea efectivă a confirmat recuperarea eșantioanelor întregi după rotunjire în acest control. [Reconstrucție](rezultate-v2/verify.json)
- Tunerul de pipeline a comparat nouă combinații de loturi de poziții și formule AST. A recomandat 48 de poziții și 16 formule pe bloc în acest profil. [Profilul pipeline CPU](rezultate-v2/pipeline-cpu.json)
- Benchmarkul CPU a măsurat aproximativ 940.000 de transformări pe secundă pentru lotul de 128 ferestre de 512 eșantioane. Aceasta este rata benchmarkului FFT, distinctă de rata de evaluare a întregului laborator. [Benchmark](rezultate-v2/benchmark-cpu.json)
- În ultima suită au trecut 106 teste și 15 subteste. Trei teste CUDA au fost omise. Verificările automate includ controale pentru zgomot fără legătură cu eticheta, semnale insuficiente pentru istoric, clase în plus, ordinea transcrierii, ferestre temporale, măști de inferență, deduplicare, export și gradient. Testele CUDA sunt condiționale și au fost omise în acest mediu.
- Rămân de măsurat pe hardware Nvidia paritatea și debitul GPU, scalarea multi-GPU, costurile transferurilor, VRAM maximă și compatibilitatea Maxwell/A100. Validarea pe vorbire naturală și transcrierea ASR continuă rămân deschise. [Limitări verificabile](LIMITARI.md)

## Trasabilitatea cerințelor

| Cerință | Implementare și probă disponibilă |
| --- | --- |
| Inventar independent de limbă | Teste de încărcare și de dimensionare a clasificatorului pentru 40, 100 și 200 de clase. Test de reluare pentru vocabular extins și reevaluare a direcțiilor de confuzie. [Dataset](../tests/test_dataset.py) · [Flux CLI](../tests/test_pipeline.py) |
| 1. Referința Common Voice | Rezultate furnizate de utilizator și delimitate în audit. Repetarea cere corpusul și jurnalul original. |
| 2. Discriminare strictă | Metrici direcționale, fundal, acoperire, marje și criterii de suficiență. Teste cu etichete Unicode și detector cu o singură țintă. [Validare](../tests/test_validation.py) |
| 3. Arhive și controale | Jurnal distinct, arhive JSONL, prioritate pentru validare independentă, baseline-uri și test de blocare a exportului de producție. [Jurnal](../phonolab/state.py) |
| 4. Predicții neforțate | Praguri calibrate, ambiguitate, necunoscut și istoric insuficient. Teste de paritate inferență pe porțiuni și export nativ. [Export](../tests/test_export.py) |
| 5. Optimizare comună | Reverse-mode prin FFT și legi adaptative cu gradient verificat prin diferențe finite. Căutare structurală separată pentru configurații nediferențiabile. [Graful comun](../phonolab/end_to_end.py) |
| 6. Învățare multivoce și multiclasă | Pierdere comună și grupuri pentru vorbitor, condiție și origine. Rivalul maxim din observație penalizează confuzia. Auditul indică agregarea completă sau rândurile eșantionate. |
| 7. Aliniere adaptivă | Deformări monotone, compensări de fază și amplitudine, matrici de rang redus, legi cauzale comune. [Optimizare](OPTIMIZARE.md) |
| 8. Informație spectrală | FFT/STFT complex reconstructibil, proprietăți derivate și verificarea deplasării prin fază. [Teste Fourier](../tests/test_fourier.py) |
| 9. Istoric și grile | Măști pe dependențe, analiză la un eșantion și teste pentru fragmente prea scurte. Contextul fonetic natural cu etichete temporale rămâne de verificat. |
| 10. Traseu GPU | FFT și observabile rezidente pentru traseul compatibil, AST batched și transfer DLPack. Teste CUDA condiționale. Profilarea kernelurilor și buffering CUDA avansat rămân deschise. |
| 11. Scalabilitate | Benchmark FFT și profil de blocuri AST. Ajustarea automată a întregului optimizator și măsurătorile pe Maxwell, A100 și multi-GPU rămân deschise. |
| 12. Căutare combinatorică | Indexuri canonice, cursor, reluare, acoperire efectivă, propuneri adaptive și compunerea proprietăților slabe. [Teste simbolice](../tests/test_symbolic.py) |
| 13. Corpus și validare imbricată | Grupuri disjuncte, proveniență și relansarea selecției structurale în fiecare pli eligibil. [Corpus](CORPUS.md) |
| 14. Controale și ablații | Teste pe relații cunoscute și etichete fără legătură cu semnalele. Comparație A–F cu aceleași partiții și buget structural. |
| 15. Formulă finală | Distilare cu scoruri de profesor pe TRAIN și verificarea separată a studentului. [Artefact student](rezultate-v2/student.json) |
| 16. Audit și reluare | Rapoarte, rate observate, comenzi PowerShell și checkpoint logic. Starea din interiorul pașilor optimizatorului, telemetria GPU completă și testele naturale rămân deschise. |
| 17. Obiectiv comun | Motorul comun optimizează reprezentarea și decizia, iar distilarea verifică o formulă alternativă. Rezultatele pe controalele sintetice și respingerea candidatului TEST sunt raportate. |
