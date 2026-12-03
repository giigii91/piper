# Optimizarea diferențiabilă și distilarea simbolică

## Graful de calcul

Antrenarea comună pornește de la observații Fourier cu istoric cauzal complet. Pentru o intrare complexă ce cuprinde toate binurile RFFT, graful PyTorch calculează în Float64 transformata ferestrei reale deja ponderate. Pe CPU, orchestrarea poate construi această fereastră direct din PCM. În fluxul GPU, configurația implicită o recuperează prin IRFFT din spectrul complet de referință, apoi verifică numeric noua RFFT față de referință. Intrările care folosesc un singur bin sau o proprietate derivată rămân terminale spectrale ale formulei. Cel puțin o intrare complexă completă este necesară pentru estimarea unei legi spectrale comune. [Antrenarea comună](../phonolab/end_to_end.py) · [Orchestrarea datelor](../phonolab/research.py)

Pentru un cadru ponderat $v_j$ de lungime $N$, transformata din graf este $X_k=\sum_j v_j e^{-2\pi i k j/N}$. Cu $G_k=\partial L/\partial\Re X_k+i\,\partial L/\partial\Im X_k$, regula lanțului dă

$$
\frac{\partial L}{\partial v_j}
=\Re\sum_{k=0}^{\lfloor N/2\rfloor}\overline{G_k}\,e^{-2\pi i k j/N}.
$$

Graful diferențiază pierderea în sens invers prin clasificator, AST, compensare și RFFT. Astfel poate măsura sensibilitatea la eșantioanele din fereastra ponderată, iar actualizările Adam se aplică parametrilor antrenabili. FFT-urile de intrare și datele PCM rămân de referință. Calculul amortizează transformata comună între iterații. Diagnosticul compară o coordonată per bloc selectat cu diferența finită centrală $[L(\theta+h)-L(\theta-h)]/(2h)$, înregistrează normele gradientului și indică originea cadrelor folosite pentru verificare. Testele acoperă deformațiile de frecvență și timp, amplitudinea, faza, corecțiile matriciale, coeficienții AST și trecerea gradientului până la cadrul PCM ponderat. [Verificarea grafului](../tests/test_end_to_end.py)

## Legea spectrală comună

Pentru o observație $X\in\mathbb C^{T\times K}$, $T$ este numărul pozițiilor din istoricul disponibil și $K$ este numărul binurilor. O configurație cu o singură poziție are $T=1$. Pentru fiecare terminal, $\rho$ este mediana maximelor nenule ale amplitudinii pe observațiile de antrenament. Contextul $c(X)$ conține șase valori calculate din observație și din $\rho$.

1. Coordonata constantă $1$.
2. Nivelul de energie medie pe scară logaritmică și limitat cu $\tanh$.
3. Centrul de energie pe axa frecvenței.
4. Centrul de energie pe axa timpului.
5. Momentul energetic de ordinul doi pe axa frecvenței.
6. Partea imaginară a produselor conjugate între poziții temporale consecutive, normalizată prin energia totală. Valoarea este zero pentru $T=1$.

Momentele folosesc $|X/\rho|^2$ și coordonate normalizate în $[-1,1]$. Contextul păstrează o dependență de fază prin produsele complexe și modulează o transformare aplicată matricei complexe, ale cărei valori sunt intrări ale grafului. La inferență, coeficienții universali sunt cei salvați pentru terminal, iar contextul din semnal furnizează coeficienții dinamici. Etichetele, identitățile și condițiile acustice contribuie la obiectivul de antrenament. Intrarea legii la recunoaștere este exclusiv spectrală. [Implementarea contextului](../phonolab/end_to_end.py)

### Deformări de coordonate

Pentru o axă cu $M$ poziții, coeficienții antrenabili furnizează o sumă de polinoame în coordonata intervalului $z$ și în coordonata normalizată $u$ de pe cealaltă axă. Dacă $q_j(c,u)$ este valoarea potențialului pe intervalul $j$, pozițiile de eșantionare sunt

$$
d_j=\exp\!\bigl(1{,}5\tanh q_j(c,u)\bigr),\qquad
s_0=0,\qquad
s_m=(M-1)\frac{\sum_{j=1}^m d_j}{\sum_{j=1}^{M-1}d_j}.
$$

Toate intervalele sunt strict pozitive, iar extremitățile rămân fixate. Frecvența se poate deforma diferit la fiecare poziție temporală, iar timpul diferit la fiecare bin. Din 2.1.0 motorul interpolează valorile complexe cu nucleul cubic Keys ($a=-1/2$), exact în pozițiile întregi și de clasă $C^1$ în poziția de eșantionare, apoi aplică întâi deformarea de frecvență și pe cea de timp. Interpolarea liniară anterioară avea derivata în raport cu poziția discontinuă la fiecare nod al grilei, ceea ce schimba brusc semnul gradientului deformării și alimenta oscilațiile; legile salvate fără câmpul `interpolation` sunt reevaluate liniar, exact ca la antrenare. Axele cu mai puțin de trei poziții nu primesc parametri de deformare. [Interpolarea și ordinea operațiilor](../phonolab/end_to_end.py)

### Câștig, fază și corecții matriciale

Polinoamele bidimensionale de grad configurabil folosesc monoamele $t^a f^b$ pentru $a+b$ până la gradul fixat. Contextul $c(X)$ modulează coeficienții de pe aceste suprafețe. Pentru două suprafețe ajustate independent, $g(t,f)$ și $\phi(t,f)$, amplitudinea se multiplică cu $\exp(2\tanh g)$ și faza se deplasează prin factorul complex $\exp(i\pi\tanh\phi)$.

Pe fiecare axă eligibilă, o corecție matricială poate adăuga o matrice de rang cel mult $r$. Pentru o axă așezată la final, actualizarea are forma

$$
X' = X + 0{,}2\bigl(1+0{,}5\tanh(c(X)a)\bigr)XUV,
\qquad U\in\mathbb R^{M\times r},\quad V\in\mathbb R^{r\times M}.
$$

Corecția temporală folosește o transpunere pentru a aplica aceeași structură. Factorii de rang redus apar în termenul de corecție, iar forma completă a spectrului rămâne disponibilă. Deformările parametrice sunt vederi de cercetare suplimentare. Inversarea folosește spectrul de referință și metadatele sale. Compensarea antrenată în comun rămâne locală la terminalele sale și la familia de transformări descrisă. [Compensarea spectrală](../phonolab/end_to_end.py) · [Reconstrucția Fourier](MATEMATICA.md)

## Obiectivul de antrenament

După compensare, operatorii AST produc o valoare scalară sau tensorială pentru fiecare observație. Clasificatorul aplatizează rezultatul și, pentru valorile complexe, concatenează partea reală și partea imaginară. Centrul $\mu$ și scara $\sigma$ se calculează din ieșirile inițiale pe TRAIN și se fixează pe durata ajustării comune. Pentru vectorul rezultat $z$, decizia folosește logiturile $g=((z-\mu)/\sigma)W+b$ și probabilitățile logistice $p_j=(1+e^{-g_j})^{-1}$. [Calculul caracteristicilor și logiturilor](../phonolab/end_to_end.py)

Pierderea este suma ponderată a următorilor termeni.

- Entropie încrucișată logistică, cu masă echilibrată între exemplele pozitive și negative ale fiecărui fonem. Greutățile de observație țin cont de lungimea disponibilă pe înregistrare și de vorbitor.
- Pătratul probabilității la exemplele negative și pătratul lui $1-p_j$ la exemplele pozitive. Aceste penalizări sunt diferențiabile și completează indicatorii de fals pozitiv și fals negativ calculați din decizii.
- Penalizare de marjă între cel mai ridicat logit negativ și cel mai mic logit pozitiv al unei observații eligibile, cu marja fixată la $0{,}75$ în obiectiv.
- Dispersia logiturilor medii în interiorul fonemului, comparând vorbitori, condiții și variante ale aceluiași fragment de origine. Pierderea pe grupurile mai dificile folosește o aproximare netedă prin log-sum-exp peste pierderile grupurilor.
- Diferențe între logiturile pozițiilor consecutive folosite din aceeași înregistrare, penalizări pătratice pentru coeficienți și transformări și un prag de dispersie pentru coordonatele care aveau variație înainte de ajustare.
- Costul și complexitatea estimate pentru structura curentă. Pentru un AST și un rang fix, acești doi termeni sunt constanți în iterațiile de gradient. Ei documentează costul experimentului și pot fi comparați între structuri.

Optimizatorul (Adam implicit; AdamW, SGD Nesterov, L-BFGS sau `compare`, care rulează fiecare candidat cu același buget, din aceeași stare și pe aceleași loturi și păstrează cel mai bun pe monitor) ajustează împreună coeficienții legii, coeficienții AST prezenți și decizia, pe grupuri de parametri (decizie, AST, deformări, câștig/fază, matrici) cu rate și tăiere a normei gradientului proprii. Detaliile procedurii, ale monitorizării și ale reluării sunt în [Remediere 2.1](REMEDIERE-2.1.md). Varianta `alternating` alternează blocurile antrenabile disponibile. Limitele coeficienților se aplică după fiecare actualizare. O ieșire global constantă în TRAIN determină respingerea modelului. Structurile cu operații în afara traseului diferențiabil pot fi încercate prin metodele fără gradient ale laboratorului. [Obiectivul și optimizatorul](../phonolab/end_to_end.py) · [Optimizarea numerică a AST-ului](../phonolab/optimize.py)

## Protocolul comparației A–F

Variantele folosesc același manifest al datelor, aceeași sămânță, aceeași gramatică configurată și același buget de încercări. Varianta adaptivă poate vizita alți indici din gramatică. Pentru A–E, lista de structuri încercate este același prefix fix. O structură incompatibilă cu metoda curentă rămâne o încercare consemnată. Comanda `ablate` scrie `ablation.json` și câte un jurnal pentru fiecare variantă. Performanța se citește împreună cu numărul de formule care au produs un scor și cu acoperirea temporală reală. [Comparația A–F](../phonolab/experiments.py)

| Variantă | Configurație | Estimarea realizată în TRAIN |
| --- | --- | --- |
| A | `none` | Metoda Powell ajustează coeficienții deciziei, cu parametrii AST fixați. |
| B | `classifier` | Gradientul ajustează coeficienții deciziei, cu parametrii AST fixați. |
| C | `formula` | Se ajustează și coeficienții numerici din AST, cu diferențiere automată unde este disponibilă și reașezarea coeficienților deciziei după ajustare. |
| D | `alignment` | Legea de referință învață separat alinierea pe baza distribuțiilor de energie. Gradientul ajustează decizia pe vederile compensate, cu parametrii AST fixați. |
| E | `joint` | Fiecare structură eligibilă din prefixul fix ajustează prin diferențiere în sens invers compensarea, AST-ul și decizia. |
| F | `joint-symbolic` | Același motor diferențiabil ajustează structurile propuse adaptiv. Structurile și rezultatele intră în auditul explorării. |

VALIDATION se împarte determinist în grupuri de calibrare a deciziei și grupuri pentru evaluarea formulelor. Gruparea păstrează împreună vorbitorii, sursele și augmentările cu origine comună. A–F folosesc aceleași grupuri, iar coeficienții se ajustează doar pe TRAIN. Calibrarea pragurilor și a marjei se face înaintea evaluării, când sunt disponibile grupuri cu suport suficient pe clase. TEST rămâne rezervat evaluării independente cu o formulă fixată. Rapoartele măsoară separat deciziile lipsă din cauza istoricului, numărul observațiilor reale, performanța pe clasă și rezultatele controalelor. [Partiționarea dezvoltării](../phonolab/protocol.py) · [Validarea și controalele](../phonolab/validation.py)

Comanda `nested` pornește o căutare structurală nouă pentru fiecare grup exterior de vorbitor sau de sursă. În fiecare pli, datele rămase formează grupurile interioare de antrenament, calibrare și evaluare. Formula se alege la interior și se aplică grupului exterior după fixare. Un pli cu suport insuficient pe clase sau cu prea puține grupuri este raportat ca atare. [Validarea imbricată](../phonolab/experiments.py)

## Distilarea unui model într-o formulă compactă

Distilarea folosește predicțiile profesorului pe aceleași poziții pentru care are intrări spectrale brute. Dicționarul de termeni este construit din propuneri și dintr-un prefix determinist al unei gramatici tipizate. Fiecare termen produce un scalar real pe observație. Termenii pot combina mai multe componente, rezoluții, faze și poziții. Toți termenii neconstanți evaluați rămân eligibili până la selecție. Limitele de buget, formulele încercate și cauzele de respingere pot fi auditate.

Transformarea $y=\log(p/(1-p))$ aplicată scorurilor profesorului este stabilizată numeric la extremități. Din TRAIN se estimează un model rar. Se adaugă succesiv termenul care explică cel mai mult din reziduul curent, cu ajustarea simultană a coeficienților deja selectați prin regresie cu regularizare $L^2$. Se oprește la bugetul de termeni sau când îmbunătățirea cade sub prag. Scorurile constante ale profesorului în TRAIN opresc selecția unui model simbolic. VALIDATION măsoară separat fidelitatea și scorurile de clasificare. Comanda `distill` scrie `distillation.json` și poate exporta studentul în JSON cu statut experimental. Artefactul păstrează terminalele selectate, AST-ul, coeficienții și regula de decizie necesare inferenței fără profesor. [Regresia și formatul distilat](../phonolab/distill.py) · [Evaluarea studentului](../phonolab/experiments.py)

### Verificare măsurată pe forme de undă sintetice

Testul a construit patru pachete Fourier cu ferestre de 12, 16, 20 și 24 eșantioane, la decalaje de 100, 76, 48 și 20 eșantioane. Prima componentă are ordinul de amplitudine spectrală $10^{-8}$ și coexistă în fereastră cu o componentă perturbatoare mult mai puternică. Părțile reale și imaginare luate individual au corelație sub $10^{-7}$ cu scorul țintă pe TRAIN.

Căutarea a încercat toate cele 24.270 de structuri canonice din domeniul testat, dintre care 18.837 au produs termeni reali scalari neconstanți în TRAIN. Formula selectată folosește toate cele patru componente și are forma

$$
\Re X_1\,\Re X_2\,\sin\!\bigl(\arg X_3-\arg X_4\bigr).
$$

Pe 48 de forme de undă de validare generate independent de cele 64 din TRAIN, eroarea RMSE a probabilităților față de profesor a fost $2{,}8094\times 10^{-9}$, iar eroarea maximă absolută $9{,}39565\times10^{-9}$. RMSE pentru logituri a fost $1{,}60175\times10^{-8}$. Pe validarea sintetică, acordul la eticheta cu scor maxim și la pragul 0,5 a fost 100%. Aceste măsurători verifică recuperarea unei relații construite pentru test. Generalizarea fonetică se evaluează separat pe exemple naturale. [Testul de recuperare din forme de undă](../tests/test_distill.py)

## Hardware și limite de verificare

- Calea diferențiabilă folosește PyTorch pentru autodiferențiere și optimizare. Modelul salvat aplică operațiile matematice cu evaluatorul determinist. Formatul distilat poate reduce numărul terminalelor Fourier și costul inferenței în măsura demonstrată de formula selectată. [Antrenarea în sens invers](../phonolab/end_to_end.py) · [Recunoașterea](../phonolab/recognize.py)
- Pe CUDA, PyTorch poate primi tensorii CuPy prin DLPack și poate distribui calculele observațiilor pe dispozitive disponibile. Agregarea caracteristicilor și obiectivul global folosesc dispozitivul principal. Opțiunea de subeșantionare deterministă a agregatului raportează numărul de poziții, indicii selectați și sămânța. Raportul distinge calculul integral de cel pe un subset.
- În mediul de livrare, 9 teste de optimizare comună și distilare au trecut pe CPU. Testul de paritate CUDA în Float64 a fost omis din lipsa unui backend CUDA PyTorch. Configurațiile NVIDIA Quadro M1000M, NVIDIA A100 80 GB și cele cu mai multe GPU-uri rămân de măsurat. Compatibilitatea depinde de versiunile driverului, toolkitului, PyTorch și CuPy. Bugetele controlează alocările planificate și dimensiunea loturilor, în limitele bibliotecilor folosite. [Testul de paritate](../tests/test_end_to_end.py) · [Limitările de hardware și export](LIMITARI.md)
