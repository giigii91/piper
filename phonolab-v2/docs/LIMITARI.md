# Limitări cunoscute și verificări rămase

## Vocabular și dovezi

- Vocabularul se stabilește din transcrierea de antrenament, cu inventarul declarat al corpusului în audit. O clasă care apare numai în VALIDATION sau TEST are dovezi insuficiente pentru un clasificator comun. Detectorul binar poate evalua etichete noi ca exemple negative. Formulele într-un vocabular extins se refac prin `resume --from-results`.
- Verificările livrate folosesc semnale sintetice. Scorurile, diferențele finite și testele de transfer între identități sintetice arată comportamentul pe familiile generate. Rezultatele Common Voice comunicate în cerință provin din evaluarea utilizatorului. Fragmentele respective nu au fost disponibile pentru reverificare. Generalizarea la voci naturale, context fonetic real, vârste, limbi și dispozitive necesită corpusuri independente cu aceste caracteristici. [Audit](AUDIT.md)
- Phonolab cercetează relații pe fragmente etichetate și poate emite decizii cauzale în flux. Segmentarea automată a vorbirii continue, decodarea secvențelor, atribuirea surselor într-un amestec și transcrierea ASR completă rămân de implementat. Predicțiile multi-label pot indica mai multe foneme simultan fără atribuirea lor vorbitorilor.
- Verificările de contaminare se bazează pe identități și surse documentate și pe hashurile conținutului. Identitățile schimbate, reînregistrările și metadatele greșite necesită verificări în afara hashului. O declarație de proveniență poate fi auditată, iar adevărul ei depinde de sursa corpusului. [Proveniență](CORPUS.md)

## Timp, istoric și reprezentări

- Din 2.1.0 amplitudinea implicită este full-scale (PCM împărțit exact la 2^(biți−1); 8 biți fără semn: se scade 128): PCM16, PCM24, PCM32 și float au aceeași gamă. Jurnalele create înainte de 2.1.0 se reiau automat în unitățile native vechi; pentru o cercetare nouă în unități native folosește `--input-scale native`.
- Masca urmărește eșantioanele reale din buffer și completările introduse de FFT/STFT. Zerourile sau alte semnale istorice înscrise deja în WAV aparțin fișierului. Separarea lor de padding-ul introdus anterior necesită metadate temporale explicite la pregătirea corpusului. Ferestrele cu istoric insuficient sunt excluse din antrenare. În rapoarte, indisponibilitatea rămâne vizibilă și produce ratări pentru exemplele pozitive.
- Etichetele pe ferestre se moștenesc din fragment. Validarea cu poziția fonemului deplasată în context de vorbire naturală și etichete temporale de referință rămâne deschisă. Analiza la fiecare eșantion folosește `--analysis-hop 1` și poate crește mult costul. Ferestrele de referință se reconstruiesc în Float64. În testele de precizie, Float32 poate pierde informație despre PCM24 și PCM32.
- Compensarea are acces la ferestrele și decalajele declarate de formulă. Nu există calibrare sau învățare online din vorbire neetichetată în motorul de inferență. Transformările rămân comune tuturor vorbitorilor, cu parametri dinamici calculați din observația cauzală. Frecvența estimată prin fază are ambiguități la hop mare, într-un amestec și la amplitudine redusă. Activitatea într-un bin se interpretează ca proprietate numerică, fără atribuirea ei automată unei componente fizice distincte. [Matematică](MATEMATICA.md)

## Optimizare, cercetare și validare

- Reverse-mode optimizează deformările și compensările definite în `end_to_end.py`, parametrii AST diferențiabili și clasificatorul. Exemplele folosite verifică gradientul prin PCM/FFT, frecvență, timp, amplitudine, fază, transformările de rang redus și un parametru AST. Familia de transformări este parametrizată și locală. Nu există optimizare globală a tuturor transformărilor matematice sau explorare exhaustivă a unui domeniu cu parametri continui. [Optimizare](OPTIMIZARE.md)
- AST-urile nediferențiabile pot fi cercetate prin enumerare, evoluție și metode fără gradient în traseele clasice. Traseul comun respinge candidatul dacă AST-ul nu poate fi diferențiat. Vizualizările scalare suplimentare dintr-o formulă comună pot rămâne fixe, alături de terminalele complexe complete care trec prin legile adaptive. Derivata trece prin RFFT la un buffer PCM fix în timp ce parametrii optimizabili ai reprezentării se află după transformare. Semnalul de referință rămâne disponibil.
- Pierderea comună folosește agregări ale observațiilor, marje și rivalul cu scorul cel mai mare per observație, plus termenul de separare pe toate perechile de clase din reprezentare. Auditul de validare testează separat toate direcțiile disponibile. Din 2.1.0 optimizarea parcurge toate observațiile TRAIN pe epoci (`sampling="epochs"`); subsetul fix vechi rămâne disponibil explicit (`sampling="fixed"`) și este raportat ca `deterministic_sample`. Starea returnată este cea mai bună stare monitorizată, inclusiv starea inițială; monitorul implicit este un subset determinist al TRAIN, nu VALIDATION. Pe benchmarkul sintetic, motorul 2.1 nu depășește motorul vechi ca acuratețe la același număr de pași (vezi [Remediere 2.1](REMEDIERE-2.1.md)); câștigul demonstrat este de robustețe (fără regresie returnată, fără spike nerecuperat, reluare exactă), nu de discriminare. Din 2.1.1 acumularea pe micro-loturi este exactă (VJP în două treceri la granița trăsăturilor): toți termenii, inclusiv cei de grup, sunt calculați pe întregul lot statistic și nu depind de micro-lot. Termenii de grup rămân exacți **pe lot**, nu pe tot TRAIN-ul (estimări consistente, nu nedeplasate); funcția exactă pe TRAIN cere `batch_size` ≥ rândurile TRAIN. Trecerea a doua costă o trecere înainte suplimentară per micro-lot, iar trăsăturile lotului (rânduri × lățime) se țin în memorie. [Etapa 1](ETAPA-1.md)
- Enumerarea este completă în domeniul finit ales. Comutativitatea și regulile de rescriere exacte din `phonolab/simplify.py` (involuții, idempotențe, elemente neutre, identități de tip real; rezultat bit-identic IEEE-754) elimină doar formule echivalente demonstrat, înregistrate ca `proven_equivalent` cu indexul formulei mai mici. Identitățile algebrice care diferă prin rotunjire și amprentele numerice sunt doar raportate, niciodată folosite pentru eliminare. Echivalența simbolică generală (decizia egalității a două expresii arbitrare) rămâne deschisă. Regresia simbolică a studentului folosește un buget finit, iar fidelitatea față de profesor se măsoară separat de acuratețea pe etichete.
- Validarea imbricată folosește relansarea selecției în fiecare pli eligibil din datele de dezvoltare. Un pli cu clase sau grupuri insuficiente este raportat. Testul cu permutări presupune schimbabilitate în blocurile specificate. Controlul nu reconstruiește căutări manuale făcute în alte jurnale. Analiza tuturor formulelor prin permutări poate necesita memorie proporțională cu predicțiile stocate.
- Jurnalul salvează rezultate la limitele loturilor. Optimizarea comună salvează, cu `--joint '{"checkpoint_dir":"..."}'`, un checkpoint complet per formulă (parametri, momente Adam/SGD/AdamW, cursor de lot și epocă, generatoare, cea mai bună stare, urme); reluarea pe aceleași date și configurație este exactă (test: diferență < 1e-10), iar pe alte date sau altă configurație este refuzată. Ajustarea clasică SciPy (L-BFGS-B) din `fit_model` nu se serializează în interiorul unui pas: un candidat clasic întrerupt se reface. La transferul între hardware, ordinea cercetării se păstrează pentru același jurnal, iar rotunjirile numerice pot varia. [Arhitectură](ARHITECTURA.md)

- Din 2.2.0 cercetarea comună antrenează împreună toate formulele cu aceleași terminale (`fit_joint_many`, câte o lege și un optimizator per formulă, intrări și RFFT partajate prin cache); rezultatul este identic cu antrenarea separată (Float64). Câștigul de viteză pe CPU este mic (−4,5% în motorul comun, nemăsurabil în cercetare pe corpusul sintetic), fiindcă legea spectrală a fiecărei formule domină. Termenii pentru perechea cea mai slabă (`decision_worst_pair`, `representation_worst_pair`, `worst_pair` clasic) și media Polyak (`average`) există, dar sunt dezactivați implicit: pe corpusul sintetic nu au îmbunătățit TEST. Raportul de invarianță fără clasificator se calculează pentru fiecare candidat; poarta (`--invariance-gate`) este opțională, cere suficienți vorbitori și înregistrări TRAIN (testul de permutare cu 19 permutări nu poate coborî sub p = 0,05) și nu a fost evaluată pe vorbire naturală. [Etapa 2](ETAPA-2.md)

- Din 2.6.1, verificarea gradientului face o comparație strictă în punctele diferențiabile. În colțuri (scoruri exact egale, de exemplu decizia inițială zero) verifică doar că valoarea analitică se află între derivatele laterale pe direcția verificată: o condiție necesară, nu o demonstrație completă de subgradient. Separarea celei mai slabe perechi nu e garantată: obiectivul face media penalizărilor pe perechi, iar alternativele testate (`pair_temperature`, `representation_worst_pair`) nu au îmbunătățit-o pe corpusul sintetic. `representation.pair_changes` raportează fiecare pereche degradată. Separarea spectrului log|X'| e un diagnostic, nu un termen al funcției de eroare. [Remediere 2.6.1](REMEDIERE-2.6.1.md)

- Din 2.6.2, erorile software (orice excepție care nu este o respingere matematică declarată) au statusul `software_error`, cu traceback, etapă și formulă. Nu mai apar ca respingeri. Limitări:
  - pragul de oprire (același defect la `--software-error-limit` formule, implicit 3) este operațional, nu matematic;
  - clasificarea depinde de tipul excepției: un defect care ar ridica explicit o `Rejection` ar fi tratat drept respingere. Codul ridică `Rejection` doar pentru domenii numerice, trăsături constante sau nefinite și date insuficiente;
  - formulele respinse eronat în jurnalele 2.6.1 apar acolo ca `rejected` și se recuperează doar prin filtrul de text (`--replay-filter "error:..."`).

  [Remediere 2.6.2](REMEDIERE-2.6.2.md)

- Din 2.6.2 (partea a treia), optimizarea comună este adaptivă. Bugetul se măsoară în epoci (minim 2, maxim 10, între 160 și 2.000 de actualizări pe seturile uzuale), cu oprire pe platou (0,5 % pe epocă). Rata de învățare se alege printr-o sondă scurtă pe monitorul TRAIN. Pentru ieșirile complexe, decizia implicită este pătratică. Limitări:
  - sonda folosește un orizont scurt;
  - bugetul maxim poate opri o formulă care încă se îmbunătățește (`budget_exhausted_still_improving`, iar la respingere `optimization_inconclusive`, reevaluabil);
  - ponderile funcției obiectiv sunt neschimbate, deși unii termeni auxiliari au gradient de lege opus clasificării;
  - scorurile one-vs-rest nu sunt normalizate între clase;
  - alocarea progresivă cu prioritizare a bugetului nu este implementată;
  - oprirea nu folosește vorbitori noi: la 40 de clase, antrenarea mai lungă a dat F1 0,806 față de 0,836 în 2.6.1 (supra-potrivire pe vorbitorii TRAIN);
  - totul este măsurat doar pe CPU și pe date sintetice.

  [Remediere 2.6.2 — optimizator](REMEDIERE-2.6.2-OPTIMIZATOR.md)

- Etapa C (instrumentele de măsurare):
  - rezoluția temporal-frecvențială are limite fizice. Două componente mai apropiate decât jumătatea lobului principal (4 binuri Blackman-Harris) nu se separă la acea rezoluție: punctele sunt marcate, nu măsurate;
  - o fereastră lungă mediază o modulație rapidă (FM sinusoidală de 3 Hz, AM de 4 Hz): eroarea crește cu lungimea ferestrei și este raportată pe fiecare rezoluție;
  - curbura este semnificativă numai la scara ferestrei. La 4 ms eroarea ei depășește valoarea unei curburi de 5000 Hz/s²;
  - sub −85 dBFS (pragul absolut de −100 dBFS plus 15 dB SNR) nu se produc puncte;
  - armonicele de 140 Hz se separă numai la 32 și 64 ms. O armonică de ordin mare cu vibrato rapid nu are, adesea, nicio rezoluție în care distanța depășește lobul plus baleiajul: nu produce puncte curate;
  - în primele și ultimele 64 ms ale înregistrării, verificarea între rezoluții (`UNRESOLVED`) nu are dovezi. Pe complexul armonic, la 4 ms au rămas 2 puncte curate în afara armonicelor, la margini; ele sunt raportate separat în audit;
  - stocarea măsurătorilor ocupă 0,25–0,32 MB pe secundă de audio. Este de 200–256 de ori mai puțin decât matricile, dar nu este neglijabilă;
  - analiza ține în memorie ~125 MB pe secundă de audio: ~4 GB pentru o înregistrare de 30 s;
  - descriptorii costă ~3,7 s CPU pe secundă de audio, într-un singur fir;
  - GPU-ul este folosit numai prin FFT-ul existent. Urmărirea și descriptorii rulează pe CPU și nu au fost testați pe M1000M.

  [Etapa C](ETAPA-C.md)

- Remedierea C3 a etapei C:
  - inferența de vecini este validă numai dacă unitățile independente sunt corecte; pe corpus, unitatea este înregistrarea cu identitate neverificată, deci rezultatul este `UNVERIFIED` (o sesiune comună, nemodelată, dă 28,5% fals pozitive în simulare);
  - sub autocorelație puternică puterea scade (ρ = 0,9, δ = 0,5 SD: 69%); 2.678 de teste sunt INSUFFICIENT; Holm este inaccesibil cu 999 de replici;
  - covariabilele durată și poziție sunt liniare;
  - pe vorbire reală, `track_count_change` este aproape mereu UNMEASURABLE, iar acoperirea persistenței are mediana ~0,25;
  - (etapa D a fost implementată ulterior; vezi mai jos).

  [Remedierea C3 a etapei C](REMEDIERE-C3.md)

- Etapa D (efectele unității și ale fonemului):
  - unitatea corpusului este înregistrarea. Vorbitorul, microfonul, canalul și sesiunea rămân confundate, deci nicio separare timbru / fonem nu este demonstrată;
  - `confirmed_speaker` este verificat numai pe date sintetice;
  - selectorul strict `rank` are acoperire mică pe vorbire. Frecvențele de componente utilizabile sunt `crank` (exploratorii);
  - ω² este ușor conservator. Componentele de varianță vorbitor / canal sunt imprecise cu 2 înregistrări pe vorbitor;
  - testul intra-unitate folosește valori brute. Diagnoza pe ranguri este numai o estimare punctuală;
  - interacțiunea pe celule cu 1–2 segmente poate fi supraestimată;
  - profilurile „comun / diferențiator” sunt descriptive. O separare mică poate însemna zgomot sau cuantizare;
  - nicio relație de anulare nu a fost confirmată pe unități reținute. Puterea este limitată (64 / 33 de unități), iar VALIDATION nu a fost folosit;
  - (D3) unitățile reținute au fost deja văzute în D1, deci sunt compromise. Reducerile reale de 0,05–0,10 nu sunt, de regulă, separabile pe 33 de unități;
  - (D3) relațiile între traiectorii complete sunt aproape mereu nemăsurabile pe segmente scurte: 0 clasificate, iar ponderea maximă a fonemului este 0,054;
  - (D3) puterea sitei armonice este limitată când eroarea standard a frecvenței este ~3 Hz. Doar ordinele 2, 3 și 5 pot fi decise, iar corelația lui g cu poziția se bazează pe 3–16 unități;
  - (D3) cerința 29 este parțială: co-evoluția este raportată numai pe perechile cu `fco`;
  - (D3) cerința 30 este parțială: întârzierea de grup nu este trăsătură, iar relațiile complexe sunt amânate pentru etapa E;
  - (D4) ordinile de apariție sunt aproape toate nedecidabile pe vorbire. Componentele pornesc la marginea segmentului (cenzurate) sau au marginea nedemonstrată, iar limita conservatoare de margine o extinde până la primul punct curat. Pe TRAIN rămân 805 ordini de apariție decidabile; în D3, 85 % din valori erau un „0” care amesteca nedecidabilul cu simultanul. Ordinile mixte apariție / dispariție sunt aproape deterministe, iar lanțurile lor sunt CONSTANT și nu se extind;
  - (D4) pantele, curburile, intonația și relațiile dintre derivate sunt fizic nemăsurabile pentru 70–95 % din componente la 16–64 ms (durata mediană este 6–9 ms; T·Δf < c·b). Sunt raportate ca nemăsurabile, nu estimate;
  - (D4) limitarea etapei C, nemodificată: `tracking.mark_unresolved` ia dovezi și din ferestrele lungi. Benzile laterale FM ale unei glisări rapide la 128 / 240 ms marchează `UNRESOLVED` punctele ferestrelor scurte. La 4–64 ms efectul este moderat (duratele scad, de exemplu 142 vs 156 ms la 4 ms). Corecția ar schimba etapa C și cere aprobare;
  - (D4) `phv`, `phj`, `tphj` și `apc` depind de grila cadrelor (deplasarea originii), de canal și de zgomotul de 30 dB. Sunt RECORDING_SENSITIVE și nu sunt recompensate;
  - (D4) 112 familii nu au SE propagată (descriptorii C, formele, contoarele, coerențele). Relațiile lor sunt UNCERTAINTY_UNDETERMINED, iar SE-urile propagate sunt conservatoare (raportul median dispersie / SE este 0,15–0,9);
  - (D4) cele 2 relații native confirmate pe unitățile reținute (diferența pantei energiei între 32 și 64 ms) sunt exploratorii: unitățile reținute sunt compromise, iar unitatea este înregistrarea;
  - (D4) testul de apariție a periodicității pe treimi tratează segmentele ca independente în unitate (exploratoriu). Co-evoluția din raportul instantaneu are numai 9–10 perechi măsurabile;
  - (D4, remediat în C5) `UNRESOLVED` nu mai ia dovezi din ferestrele lungi fără o dovadă fizică pe rezoluție;
  - (C5) toleranța fixă a testului `INTERFERENCE` produce 73–92 % din rupturile pistelor. La SNR moderat, ea semnalează și un ton singur. Corecția (un test raportat la propriul SE) schimbă criteriul de excludere și așteaptă aprobarea;
  - (C5) pragul absolut −100 dBFS corespunde PCM16, dar nu e invariant la câștig: la −40 dB elimină 25–45 % din vârfurile curate, iar în float / PCM24 taie tonuri reale. Un prag dependent de format este propus și așteaptă aprobarea;
  - (C5) ferestrele de 1–2 ms produc foarte puține puncte pe vorbire; panta e nemăsurabilă la 1–4 ms; la 128–240 ms, `NONSTATIONARY` atinge 7–9 % din puncte;
  - (D5) `RHO_F = 0,10` e conservator cu blackman-harris, dar subestimează corelația cu Hann la 8 ms (până la 3,2× la 40 dB);
  - (D5) cele 4 relații native confirmate sunt un singur fenomen (panta energiei față de 64 ms). La un buget de 12 000 de relații, selecția top-40 se schimbă și nicio relație nu mai e confirmată;
  - (D5) lanțurile de evenimente pe TRAIN sunt CONSTANT / INSUFFICIENT, deci extinderea nelimitată nu rulează pe corpus (verificată sintetic);
  - (D5) cu bugetul bootstrap 1 500 împărțit la 21 115 eligibile, deviațiile pe fonem se testează pe 187 de proprietăți (D4: 251);
  - (D5) un SE lipsă nu mai trece drept zero. Gramatica refuză acum 191 977 de rânduri cu argumentul logaritmului nedemonstrat și 107 568 cu numitorul nedemonstrat;
  - (D5) streaming-ul pe un fir CPU rulează la 6,4 × timp real (D4: 4,6 ×), deci nu în timp real;
  - etapele E–J nu au fost începute; etapa 7 CUDA rămâne suspendată.

  [Etapa D](ETAPA-D.md) (§14) · [Remedierea C5 / D5](REMEDIERE-C5-D5.md) · [Stadiul celor 34 de cerințe](STADIU-CERINTE-34.md)

- Remedierea integrală a etapei C (C2):
  - unitatea de vorbitor este înregistrarea sursă; efectele fixe de înregistrare absorb vorbitorul, canalul și sesiunea împreună;
  - pe TRAIN, 1.393 din 7.095 de teste de dependență sunt INSUFFICIENT (sub 5 înregistrări cu ≥ 2 grupuri de vecini), între care toate testele pentru /f/, /v/ și /b/;
  - NOT_DETECTED nu înseamnă independență: limita superioară mediană a intervalului excesului de η² este 0,31; numai 13 teste au intervalul sub 0,06;
  - în modul intern, 64 ms lipsește în 50% din segmentele TRAIN, iar traiectoriile la 4–16 ms sunt aproape mereu UNMEASURABLE: verificarea de amestec cere toate rezoluțiile mai lungi;
  - benzile mai înguste decât lobul principal sunt UNMEASURABLE;
  - codul nou nu a fost rulat pe GPU sau Windows; streamingul este testat numai pe semnale sintetice;
  - etapa D nu a fost începută.

  [Remedierea integrală a etapei C](REMEDIERE-C2.md)

- Remedierile etapei C:
  - pe corpusul real, unitatea de vorbitor este înregistrarea sursă (`unverified`); efectele de „vorbitor” sunt efecte de înregistrare (vorbitor, canal, sesiune);
  - (remediat în C2) testul de dependență de vecini nu controla înregistrarea și durata;
  - la 64 ms, 47% din segmentele TRAIN nu au nicio fereastră internă (UNMEASURABLE); la 128–240 ms, 95–99%. În modul context, aceste ferestre descriu secvența de foneme, nu fonemul;
  - la 4 ms lobul principal are ±1.000 Hz: armonicele vocii nu se separă, deci traiectoriile lungi apar doar în 1–2% din segmente;
  - segmentul izolat produce tranziente false la margini: 77% față de 46% în context, la 4 ms;
  - măsurarea în context costă ~20 s CPU pe sursă de ~3 s; cu `--workers > 1` setează `OMP_NUM_THREADS=1`;
  - etapa D nu a fost începută.

  [Remedierile etapei C](REMEDIERE-C.md)

- Etapa B (strategia invarianților):
  - `client_id` din Common Voice identifică un cont de contribuitor, nu o persoană verificată;
  - segmentele fără dovezi rămân nelegate (analiză între înregistrări-sursă);
  - potrivirea audio cere clipurile originale și un decodor MP3 (`soundfile` sau `ffmpeg`);
  - importatorii de negative sunt testați pe fixturi care reproduc structura publicată ESC-50 / FSD50K / MUSAN, nu pe arhivele reale;
  - excluderea vorbirii din FSD50K se bazează pe etichete slabe.

  [Etapa B](ETAPA-B.md)

## Hardware, performanță și export

- **Quadro M1000M (CC 5.0), măsurat de utilizator pe 2.6.1 cu corecția `.done`:**
  - `doctor` 9/9 verificări trecute;
  - pipeline FFT 1,22186× (0,3492427 s → 0,2858285 s, 32.000 de cadre, 125 de loturi);
  - identitate exactă, 0 așteptări de slot.

  Cercetarea comună pe GPU (2.6.1) a eșuat pe placă din cauza a două defecte software, corectate în 2.6.2: verificarea gradientului fără cadre PCM și contoarele GPU dinamice. Cercetarea completă pe M1000M cu 2.6.2 nu a rulat încă; `doctor` o verifică acum (`research_end_to_end_cpu_vs_cuda`).

  Din 2.6.2, copia device→host nu mai blochează gazda (`blocking=False`). Efectul pe placă, decizia de precizie `auto` pe datele reale și antrenarea comună pe GPU nu sunt încă măsurate. Precizia `auto` verifică acum trăsăturile standardizate și starea selectată; o divergență Float32 apărută în timpul antrenării afectează doar pașii deja făcuți, iar evaluarea finală trece în Float64. [Remediere 2.6.2](REMEDIERE-2.6.2.md)
- Din 2.6.0, decizia per fereastră, acumularea metricilor, invarianța și construirea cadrelor STFT sunt fuzionate manual pe CPU (NumPy), cu rezultate identice bit cu bit cu 2.5.0. Căile GPU sunt neschimbate și nemăsurate. Antrenarea comună (PyTorch) nu a fost fuzionată: singura variantă încercată era mai lentă. Recurența incrementală cu nucleu rămâne mai lentă decât FFT-ul direct; fuziunea ei cere cod compilat (etapa 7). [Etapa 6](ETAPA-6.md)
- Din 2.5.0, `--fft-algorithm sliding|auto` calculează STFT-ul incremental din eșantioane (orice salt constant; ferestre dreptunghiulară, Hann, Hamming, Blackman, Blackman-Harris, flat-top; verificare la cel mult 64 de cadre, eroare ~10⁻¹⁵). Doar pe CPU. În NumPy câștigă doar fereastra dreptunghiulară (1,17–1,82×); ferestrele cu nucleu sunt mai lente și `auto` le lasă pe FFT directă. Cercetarea implicită (grila de decizie) nu formează rulaje și nu beneficiază. Decizia `auto` depinde de mașină; implicitul `batched` rămâne reproductibil bit cu bit. [Etapa 5](ETAPA-5.md)
- Din 2.4.0, FFT-ul nerezident și citirea înregistrărilor lucrează în pipeline (fluxuri CUDA, buffere pinned duble, fire de lucru pe CPU; `--overlap off` le dezactivează), cu rezultate identice. Accelerarea pe GPU nu a fost măsurată; pe CPU câștigul apare doar în STFT-urile cu multe loturi. Traseul rezident și primul micro-lot al fiecărei actualizări din antrenarea comună rămân nesuprapuse. [Etapa 4](ETAPA-4.md)
- Din 2.3.0, build-urile PyTorch/CuPy fără kernele pentru placă (de exemplu PyTorch CUDA ≥ 12.8 sau CuPy CUDA 13 pe Maxwell) sunt detectate înainte de rulare. Pe plăcile cu FP64 ≤ 1/8 din FP32 (M1000M: 1/32), antrenarea comună încearcă Float32 verificat față de Float64 (`hardware_profile="auto"`). Până la 2.6.1 nu rulase nimic pe Quadro M1000M; utilizatorul a rulat apoi `phonolab doctor` (9/9 verificări trecute, vezi primul punct). Debitul antrenării comune, VRAM și comportamentul WDDM/TDR sub sarcină lungă rămân nemăsurate. [Etapa 3](ETAPA-3.md)
- Traseul rezident CuPy păstrează ferestrele, FFT-ul complex și observabilele pe dispozitiv pentru etapele compatibile. Optimizarea comună 2.1 păstrează datele pe dispozitiv când încap (sub 35% din memoria liberă), altfel le aduce pe loturi prin două buffere pinned alternante și un stream CUDA separat; intrările care depășesc bugetul se scriu în fișiere memory-mapped în loc să oprească rularea. Lotul de calcul (`micro_batch="auto"`) se alege prin măsurarea debitului, iar OOM micșorează micro-lotul fără a schimba lotul statistic. Precizia Float32 se acceptă numai după compararea trăsăturilor standardizate și a logiturilor cu Float64 pe un lot-sondă, cu reverificare la coeficienții selectați (din 2.6.2; înainte, comparația doar pe logituri era vacuă la decizia inițială zero). `torch.compile` se activează automat numai pe CUDA cu compute capability ≥ 7.0 (deci nu pe Quadro M1000M, CC 5.0) și revine la eager la eroare. **Niciunul dintre traseele CUDA nu a putut fi rulat în mediul de dezvoltare (fără GPU); singurele rulări pe placă sunt cele `doctor` raportate de utilizator pe M1000M**: paritatea CPU/GPU, debitul, VRAM maximă, scalarea multi-GPU, A100 și Maxwell rămân neverificate pe hardware; testele CUDA sunt condiționale și au fost omise.
- Tuning-ul măsoară loturile FFT, blocuri comune de observabile și AST, iar în optimizarea comună micro-lotul. Mai multe formule și populații de coeficienți se optimizează simultan pe aceleași loturi (`fit_joint_many`, `population`), cu transferul și FFT-ul plătite o singură dată pe lot. Din 2.6.0 există fuziune manuală pe CPU (NumPy) pe locurile fierbinți măsurate ([Etapa 6](ETAPA-6.md)). Kerneluri CUDA personalizate nu au fost scrise: fără GPU în acest mediu, beneficiul lor nu poate fi măsurat aici.
- Profilarea acoperă FFT, transferurile contorizate, intrările, AST, ajustarea, validarea și gradientul PyTorch. Timpul de dispatch GPU ar necesita sincronizare explicită pentru a măsura toate kernelurile. Numărul lansărilor kernel, utilizarea GPU continuă, VRAM maximă pe toate fazele și capacitatea live pentru fluxuri simultane rămân de măsurat pe platformele țintă.
- JSON, binar și Python acoperă formula completă și legea spectrală antrenată. C/C++ acceptă scalar și concatenări scalare din subsetul documentat, inclusiv decizia cu termeni pătratici. Fixed-point acceptă numai expresii afine compatibile cu decizie afină (`--decision linear`) și protejează deciziile cu incertitudine de cuantizare; convenția de intrare full-scale se pliază exact în nuclee (testat față de Python). **Legea spectrală comună (deformări, câștig, fază, matrici) nu are export C/C++ sau fixed-point**: modelele `joint` se exportă doar JSON, binar sau Python. Exportul de producție cere validare naturală strictă și folosește Float64. [Rulare](RULARE.md)
