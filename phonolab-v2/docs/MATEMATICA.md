# Matematica laboratorului Phonolab

## Semnalul și transformata Fourier

Un fragment audio este o matrice reală $x[n,c]$, cu indexul discret $n$, canalul $c$ și rata de eșantionare $f_s$. Decodorul expune valorile PCM întregi în unitățile lor native și păstrează o matrice întreagă pentru verificarea reconstrucției. Fișierele WAV cu valori în virgulă mobilă își păstrează scara. Ramura de cercetare primește coeficienții Fourier și funcții ale acestora.

Pentru începutul de fereastră $s_m$, dimensiunea $N$ și fereastra periodică $w[j]$, coeficientul complex este

$$
X[m,k,c]=\sum_{j=0}^{N-1}x[s_m+j,c]\,w[j]\,e^{-2\pi i k j/N},
\qquad 0\leq k\leq\lfloor N/2\rfloor.
$$

Valorile din afara înregistrării sunt completate cu zero conform grilei alese. RFFT păstrează jumătatea independentă a spectrului real. Pentru $0<k<N/2$ se recuperează $X[m,N-k,c]=\overline{X[m,k,c]}$. Binul DC și, la $N$ par, cel Nyquist sunt reale. Metadatele separă rata de eșantionare, poziția de ancorare, începutul ferestrei, alinierea, lungimea, pasul, suprapunerea, tipul ferestrei și canalul. Transformata întregii înregistrări este cazul fără împărțire în ferestre.

Pentru inversarea STFT, fiecare cadru produce valorile $v_m[j,c]=\operatorname{IRFFT}(X[m,\cdot,c])[j]$. Reasamblarea folosește adunarea cadrelor suprapuse și greutatea reală de acoperire

$$
\widehat{x}[n,c]=
\frac{\sum_m w[n-s_m]\,v_m[n-s_m,c]}
     {\sum_m w[n-s_m]^2}.
$$

Termenii cu indici în afara ferestrei sunt omiși. Condiția NOLA cere un numitor strict pozitiv pentru fiecare eșantion din fragment. Implementarea respinge acoperirea numeric degenerată. Reprezentarea de referință folosește ferestre dreptunghiulare contigue, cu completare cu zero la ultimul bloc. Ferestrele Hann, Hamming, Blackman, Blackman-Harris, flat-top și Bartlett furnizează vederi suplimentare, fiecare cu propriile condiții de acoperire.

Pentru $e=\widehat{x}-x$ raportăm maximul erorii absolute, eroarea medie semnată, media erorii absolute, $\sqrt{\operatorname{mean}(e^2)}$, $\lVert e\rVert_2/\lVert x\rVert_2$ și $20\log_{10}(\lVert x\rVert_2/\lVert e\rVert_2)$. Raportul indică separat cazul de referință zero și cazul de reziduu zero. Testul PCM compară $\operatorname{round}(\widehat{x})$ cu fiecare valoare întreagă originală. O eroare sub 0,5 unități este suficientă pentru recuperare prin rotunjire. Raportul execută compararea efectivă pentru fiecare precizie și fiecare transformare.

Analiza la rata nativă păstrează banda digitală a înregistrării. Dacă se solicită conversia de la 48 kHz la 16 kHz, ieșirea are frecvența Nyquist de 8 kHz, iar conținutul spectral original aflat deasupra acesteia este irecuperabil din ieșire. Fișierul sursă rămâne disponibil.

## Rezoluția și traiectoriile spectrale

Lungimea ferestrei $N/f_s$, distanța dintre binurile nominale $\Delta f=f_s/N$ și intervalul de actualizare $H/f_s$ sunt mărimi distincte. La $f_s=16\,000$ Hz, $H=1$ înseamnă o actualizare la 62,5 μs. O fereastră de $N=480$ eșantioane acoperă 30 ms și are binuri distanțate la aproximativ 33,33 Hz, inclusiv când se actualizează la fiecare eșantion. Separabilitatea a două componente depinde și de lățimea lobului principal al ferestrei, de interferență și de zgomot.

Fluxul rapid folosește un pas în eșantioane. Fluxul lent convertește intervalul configurat în milisecunde într-un pas întreg, cu 30 ms implicit. Grila de analiză matematică și grila de decizie au pași configurați separat. Pentru o decizie la eșantionul $a$ și un decalaj de $\ell$ cadre, cea mai recentă fereastră cauzală se termină la $(\lfloor a/H\rfloor-\ell)H$. Istoricul unei proprietăți poate adăuga ferestre anterioare. Ferestrele dinaintea începutului folosesc completare cu zero. Măștile de validitate măsoară suportul real al fiecărei dependențe. Un rezultat fără suport integral este exclus din optimizare, iar recunoașterea emite `INSUFFICIENT_HISTORY`. Auditul include acoperirea tuturor pozițiilor cerute și a submulțimii eligibile.

Aceeași fereastră la aceeași poziție reutilizează coeficienții calculați când tipul, dimensiunea, alinierea, sursa audio și precizia coincid.

Motorul spectral are și o variantă incrementală (din 2.5.0, `phonolab/incremental.py`), aleasă cu `--fft-algorithm sliding|auto`; implicit rămâne FFT-ul direct. Pentru cadre care avansează cu un pas constant $h$, spectrul dreptunghiular satisface identitatea exactă

$$
X_{t+1}[k]=e^{2\pi i k h/N}\Bigl(X_t[k]+\sum_{j<h}\bigl(x[p_t+N+j]-x[p_t+j]\bigr)e^{-2\pi i k j/N}\Bigr),
$$

adică intră $h$ eșantioane, ies $h$, iar originea cadrului se mută cu $h$. Ancorată într-o FFT directă $X_a$, cu $R_s[k]=e^{2\pi i\,(s h k \bmod N)/N}$,

$$
X_{a+s}[k]=R_s[k]\Bigl(X_a[k]+\sum_{u<s}\overline{R_u[k]}\,D_u[k]\Bigr),\qquad D_u[k]=\sum_{j<h}d_{u,j}\,e^{-2\pi i\,(jk \bmod N)/N}.
$$

Unghiurile se reduc modulo $N$ în aritmetică întreagă, deci tabelele de rotație nu acumulează eroare de fază. Pentru $h>1$, $D_u$ este un produs matriceal real × complex (BLAS).

Ferestrele periodice de tip sumă de cosinusuri (Hann, Hamming, Blackman, Blackman-Harris, flat-top, dreptunghiulară) au o transformată cu $2M+1$ binuri nenule, $w[n]=\sum_{|m|\le M}W_m e^{2\pi i m n/N}$. Atunci, exact,

$$
\mathrm{DFT}(x\,w)[k]=\sum_{|m|\le M}W_m\,X[k-m],\qquad X[-j]=\overline{X[j]},\quad X[N-j]=\overline{X[j]}\ \text{(semnal real)}.
$$

Nucleul $W$ se calculează numeric din fereastra folosită efectiv de motor și se acceptă numai dacă o reconstruiește la nivelul rotunjirii ($16\varepsilon$). Bartlett nu are nucleu scurt și rămâne pe FFT directă. Nicio fereastră și niciun coeficient nu sunt aproximați: spectrul complet, cu fază, este același până la rotunjire.

Verificare: un rulaj uniform se împarte în blocuri de cel mult `incremental_check_interval` pași (implicit 64), ale căror capete sunt FFT-uri directe, partajate de blocurile vecine. Recurența fiecărui bloc trebuie să reproducă ancora următoare în $64\,\varepsilon\max|X|$ (toleranță relativă, independentă de scara semnalului). Un bloc care nu trece se recalculează cu FFT directe. Cadrele-ancoră sunt întotdeauna directe. Eroarea relativă măsurată față de FFT-ul direct: ≤ 2,7·10⁻¹⁵ în Float64 și ≤ 5,9·10⁻⁷ în Float32, pe toate ferestrele și pașii testați.

Din $X$ se pot obține partea reală, partea imaginară, amplitudinea $\lvert X\rvert$, faza $\arg X$ și energia per coeficient $\lvert X\rvert^2$. Acestea sunt vederi, iar coeficientul complex rămâne disponibil pentru reconstruire. Operatorii cauzali pentru amplitudine folosesc diferențe înapoi cu pasul fizic $\Delta t=H/f_s$. De exemplu, $\dot A_m=(A_m-A_{m-1})/\Delta t$, iar $\ddot A_m=(A_m-2A_{m-1}+A_{m-2})/\Delta t^2$. Apariția și dispariția din gramatica de descoperire marchează trecerea dintre zero și nenul. Persistența și durata dintr-un istoric finit numără cadrele active. În semnal zgomotos, criteriul nenul poate marca activitate aproape continuă. Proprietățile `activity_score` și `soft_persistence` oferă criterii relative la spectrul complet al canalului, cu prag configurabil pentru observabilele discrete. Interfața de inspecție a tensorului permite un prag explicit pentru aceste măsurători, păstrând toți coeficienții.

Frecvența nominală este $f_k=k f_s/N$. Un selector în Hz se rezolvă separat pe grila fiecărei ferestre. Același indice pe ferestre sau rate diferite poate desemna frecvențe fizice diferite. Raportul a două frecvențe nominale la geometrii fixe descrie grila. Pentru o componentă coerentă în două cadre consecutive, estimația bazată pe progresia fazei este

$$
\widehat f_m[k]=f_k+\frac{
\operatorname{wrap}_{(-\pi,\pi]}\big(
\arg(X_m[k]\overline{X_{m-1}[k]})-2\pi f_k\Delta t
\big)}{2\pi\Delta t}.
$$

Reziduul de fază se observă modulo $2\pi$. Abaterea față de bin devine ambiguă când amplitudinea se apropie de zero, mai multe componente interferează sau abaterea depășește jumătate din rata cadrelor $1/(2\Delta t)$. În gramatica de descoperire, un coeficient zero declanșează revenirea estimației la frecvența nominală, iar `frequency_shift` reprezintă diferența între două estimații consecutive. În inspecția brută a unui tensor, deplasarea este reziduul $\widehat f_m-f_k$, cu valori nedeterminate unde comparația lipsește. Aceste măsurători descriu binurile și evoluția lor locală. Urmărirea identității unui oscilator fizic în amestecuri rămâne o problemă de inferență.

## Spațiul finit al formulelor

O intrare a arborelui sintactic abstract, AST, fixează canalul, fereastra, fluxul, proprietatea, coordonata spectrală, decalajul și lungimea istoricului. Poate desemna un singur bin, un selector în Hz sau vectorul spectral complet. Axele de înregistrare, vorbitor, fonem și condiție se adaugă prin manifest și evaluare pe loturi. Datele de proveniență pot grupa rezultatele fără a deveni intrări ale AST-ului. Grila de ferestre, decalaje și proprietăți definește domeniul curent al experimentului.

Fiecare nod primește o formă logică, un tip real sau complex, o estimare de cost și memorie, o indicație de diferențiabilitate și dependențele temporale. Verificarea statică respinge formele incompatibile, rezultatele literale nedefinite, dependențele viitoare în regimul cauzal și expresiile care depășesc bugetele. Pentru domeniile dependente de semnal, cum ar fi un divizor ce poate fi zero, evaluatorul verifică rezultatul numeric la rulare. Operația obișnuită de împărțire și operația stabilizată `sdiv` au semantici distincte și ambele pot apărea în gramatică.

Gramatica suportă operații analitice și structurale, inclusiv puteri, logaritmi, funcții trigonometrice, conjugare, produse scalare și exterioare, covarianță, corelație, autocorelație, transpuse, diagonale, rang, determinanți, valori proprii, valori singulare și contracții. Diferența și suma cumulativă din AST acționează pe ultima axă logică la pas unitar. Pentru o derivată în unități fizice pe axa temporală se poate folosi proprietatea spectrală cu $\Delta t$ sau o expresie care aplică factorul de scară adecvat. Rezultatele pot rămâne scalari, vectori, matrici sau tensori pe parcursul calculului. Un graf aciclic partajează subexpresiile identice. Dimensiunile lotului rămân separate de dimensiunile logice ale operanzilor.

Enumerarea grupează formulele după număr de noduri, adâncime, număr de apariții ale terminalelor spectrale, formă și tip. Numărul de apariții include reutilizările aceluiași terminal. O combinație cu $N$ componente se poate exprima prin compunerea operatorilor binari în limita configurată. Pentru două grupe distincte de operanzi combinațiile formează un produs cartezian. Pentru o grupă cu $m$ termeni și un operator comutativ canonic, cele $m(m+1)/2$ perechi cu indici ordonați reprezintă toate combinațiile grupei. Echivalențele aplicate la enumerare sunt permutările locale pentru adunare și înmulțire elementară. Asociativitatea, anulările și identitățile speciale de domeniu rămân în spațiu.

Indexarea permite construirea expresiei de la un indice și recuperarea indicelui pentru o expresie admisă. Acoperirea evaluată este raportul între formulele cu scor din domeniu și cardinalitatea domeniului canonic. Acoperirea încercată include și formulele respinse înainte de un scor, de exemplu cele care dau un rezultat nedefinit pe date. Rândurile de jurnal cu origine adaptivă contează în indicele finit atunci când se pot proiecta în aceeași gramatică. Formulele posibile fără limite de structură alcătuiesc un spațiu infinit. Parametrii continui sunt optimizați numeric, în timp ce constantele literale enumerate provin din grila finită configurată.

## Variație, compensare și clasificare

Legea de aliniere din biblioteca Phonolab construiește marginale de energie $\sum_k\lvert X[t,k]\rvert^2$ și $\sum_t\lvert X[t,k]\rvert^2$ pentru o vedere timp–frecvență. O parte din regularizare apropie cuantilele țintă de coordonatele identității. Referințele se pot ajusta pe date de antrenament cu masă egală pentru fiecare grup. La aplicare, cuantilele observației sunt transformate prin funcții liniare pe segmente, diferite pe cele două axe. Compensarea amestecă funcția de deformare cu identitatea, astfel încât transformările rămân monotone și pot varia local. Coordonatele pot fi exprimate în secunde și în Hz când metadatele sunt furnizate. Opțiunea `--alignment` adaugă în domeniu perechi de intrări complexe brute și compensate pentru istoric mai mare de o fereastră. Fitul referinței folosește ultima poziție de decizie a fiecărui fragment TRAIN. Aplicarea folosește separat istoricul cauzal din dreptul fiecărei poziții de decizie.

Legea estimează și un câștig mărginit pe baza raportului dintre amplitudinea de referință și amplitudinea observației. Pentru spectre complexe cu istoric, poate compensa parțial derapajul fazei din produsele dintre cadre consecutive. Această vedere este separată de spectrul original. Coeficienții calculați din observație folosesc exclusiv cadrul și istoricul disponibile dacă se aplică legea pe observații cauzale. Legea folosește o referință comună fixată la antrenare. Ea explică un set particular de deformări monotone ale axelor, fără a rezolva arbitrar toate amestecurile și transformările timbrale. Pentru o comparație experimentală, se măsoară separat rezultatele cu spectrul brut și cele cu compensare.

Pentru fiecare observație, vectorul $z$ conține rezultatul AST. O ieșire complexă contribuie prin părțile reală și imaginară. Centrul $\mu$ și scara $\sigma$ se estimează în TRAIN asupra acestei ieșiri, fără a altera PCM sau spectrul de referință. Clasificatorul determinist calculează

$$
g=((z-\mu)/\sigma)W+b,\qquad
p_j=\frac{1}{1+\exp(-g_j)}.
$$

Scorurile logistice sunt calculate separat pentru fiecare fonem. În modul cu o etichetă, decizia poate folosi maximul scorurilor și o marjă minimă. În modul cu etichete multiple se compară fiecare scor cu pragul său. Regula unui fragment folosește media scorurilor pozițiilor de decizie, în timp ce istoricul spectral rămâne disponibil la nivelul formulei. Identitatea, condiția și eticheta reală lipsesc din intrările de recunoaștere.

Pierderea echilibrează exemplele pozitive și negative pentru fiecare fonem. Pentru $y\in\{-1,1\}$ și logitul $g$, termenii principali sunt pierderea logistică $\log(1+e^{-yg})$ și penalizarea de marjă $\max(0,1-yg)^2$. Regularizarea $L^2$ controlează coeficienții. Termenii suplimentari penalizează dispersia centroizilor logiturilor pentru același fonem între vorbitori, între condiții și între condiții asociate aceluiași fragment de origine. Intensitatea, zgomotul, timbrul și durata intră în această evaluare prin exemplele care acoperă efectiv asemenea variații. Parametrii sunt mărginiți, iar formulele cu ieșiri constante pe TRAIN sunt respinse. Costul AST contribuie la ordonarea formulelor, iar acceptarea finală are criterii separate pentru generalizare și, dacă pragurile sunt configurate, pentru cost și stabilitate numerică. Estimările statice descriu costul pe observație al AST-ului și sumele intermediarelor DAG, separat de costul FFT, memoriile de lucru ale bibliotecilor și durata măsurată.

Pierderea clasificatorului are gradient analitic. Optimizarea poate utiliza L-BFGS-B, gradient proiectat sau Powell. Funcția `ast.value_and_grad` propagă automat un Jacobian înainte pentru parametrii reali ai expresiilor compatibile. Operațiile nesigure pentru diferențiere, inclusiv rangul și descompunerile spectrale dependente de parametri, pot folosi căutarea fără gradient. Verificarea derivatelor folosește diferențe finite centrale. Optimizarea parametrilor din AST ajustează mai întâi o regulă de decizie pentru valorile inițiale, o ține fixă în timpul pasului de optimizare simbolic-numeric și o reajustează pe ieșirile noii formule. În cercetarea evolutivă, mutarea și recombinarea structurii folosesc rezultatele TRAIN. Scorurile VALIDATION ordonează candidații, iar enumerarea finită continuă să reprezinte formulele fără a filtra terminalele după scorul lor individual.

### Colțuri ale obiectivului comun și subgradienți (2.6.1)

În optimizarea comună, termenul de separare al deciziei este, pentru un rând cu clasele pozitive $P$ și negative $N$,

$$
s=\max\bigl(0,\;0{,}75+\max_{j\in N} g_j-\min_{i\in P} g_i\bigr)^2 .
$$

Termenul este convex în logituri. Este nediferențiabil doar acolo unde extremele sunt atinse de mai multe clase. La decizia inițială ($W=0$, $b=0$), toate logiturile sunt egale, deci punctul de start este un astfel de colț.

- **Subgradientul ales.** Pentru maximul atins pe mulțimea $T$, gradientul $\partial/\partial g_j = 1/|T|$ pentru $j\in T$ este un subgradient. Spre deosebire de alegerea primului indice, el este simetric la orice permutare a claselor.
- **Ce verifică diferențele finite în colț.** Pe o direcție $d$, derivatele laterale sunt $f'_+(d)=\max_{j\in T}d_j$ și $f'_-(d)=\min_{j\in T}d_j$. Diferența centrală este media lor și nu e o derivată. Verificarea cere atunci $f'_-(d)\le \nabla f\cdot d\le f'_+(d)$ (în toleranță).
- **În punctele diferențiabile** cere egalitatea cu diferența centrală, la unul dintre pașii $h$, $h/16$, $h/256$. Interpolarea cubică este doar $C^1$, iar o egalitate aproape exactă poate cădea între $\pm h$. O eroare reală de gradient nu dispare odată cu micșorarea pasului.

Separarea reprezentării este media pe perechile $(a,b)$ a $\operatorname{softplus}(\log m-\log r_{ab})$, cu $r_{ab}=d^2_{ab}/(s_a+s_b)$.

- **Sub marjă ($r\ll m$)** media este aproximativ $\log m-\overline{\log r}$, adică logaritmul mediei geometrice a raporturilor: o pereche poate pierde dacă altele câștigă.
- **Varianta `pair_temperature` $T$** înlocuiește media cu $T\log\frac1P\sum e^{\text{penalizare}/T}$. Ea se află între medie și perechea cea mai slabă; implicitul rămâne media (măsurători în [Remediere 2.6.1](REMEDIERE-2.6.1.md)).

## Evaluare și semnificație statistică

Rezultatele echilibrează întâi vorbitorii, apoi fragmentele fiecărui vorbitor și apoi ferestrele fiecărui fragment. Măsurătorile pe fereastră moștenesc etichetele de fragment. Această evaluare are rezoluția anotării disponibile, inclusiv în amestecurile în care anumite ferestre pot conține doar una dintre etichetele fragmentului. O abținere reduce acoperirea și rata de potrivire exactă. Măsurătorile matricei de confuzie sunt condiționate de predicțiile disponibile. Rapoartele separă exemplele naturale de cele sintetice și arată precizie, sensibilitate, F1, specificitate, rate de fals pozitiv și fals negativ, suport, separarea scorurilor și marje. O clasă fără exemple pozitive sau negative poate avea măsurători nedefinite, înregistrate ca valori lipsă. Pentru $S$ vorbitori, $R_s$ fragmente ale vorbitorului $s$ și $T_{s,r}$ ferestre ale fragmentului $r$, greutatea fiecărei ferestre este proporțională cu $1/(S R_s T_{s,r})$. F1 pe clasă se calculează din numărătorile ponderate ca $2 TP/(2 TP+FP+FN)$, iar F1 macro are greutate egală între clasele pentru care măsurarea este definită.

Separarea pe vorbitor, sursă audio și duplicate este verificată pe manifestul datelor. Leave-one-speaker-out exclude din antrenare și sursele și originile asociate fragmentelor reținute. Leave-one-source-out exclude toate sursele și originile implicate în fragmentul de test al pliului. Pentru amestecuri, același exemplu poate fi eligibil în mai multe pliuri și este omis din scorul agregat unic al acestei verificări, cu numărul de omisiuni raportat. Pliurile fără suport de antrenament suficient pentru clase sunt raportate. Validarea pe pliuri reajustează coeficienții unei structuri fixate anterior. O estimare complet imbricată a întregului proces de descoperire ar cere repetarea selecției structurale în fiecare pliu.

Calibrarea compară statistica observată cu $B$ permutări ale etichetelor și folosește estimatorul

$$
p=\frac{1+\#\{T_{\mathrm{permutat}}\geq T_{\mathrm{observat}}\}}{B+1}.
$$

Permutările implicite schimbă etichetele între înregistrările aceluiași vorbitor. Alte unități permit permutarea între toate înregistrările, între înregistrările aceleiași surse sau între blocurile de surse de aceeași dimensiune. Augmentările dependente păstrează eticheta atribuită originalului, iar amestecurile moștenesc reuniunea etichetelor componentelor. Inferența presupune o unitate de permutare compatibilă cu dependențele corpusului. Când grupurile de permutare au etichete identice, raportul marchează lipsa unei permutări informative.

Pentru un candidat dintr-o familie de $m$ încercări, corecția Bonferroni folosește $\min(1,mp)$. Calibrarea pe toată familia evaluabilă poate compara statisticile cu maximul aceleiași permutări peste familie. O semnificație care rezistă la corecție necesită suficiente permutări. De exemplu, rezoluția minimă Monte Carlo este $1/(B+1)$ înainte de corecție. Selecția bazată pe etichetele de validare cere includerea întregii familii relevante sau reluarea procedurii de selecție sub permutări. Scorurile TEST nu aleg structuri, praguri sau coeficienți.

Un candidat primește o clasificare în funcție de criteriile fixate, inclusiv acoperire, suport, performanță pe clase, stabilitate pe grupuri, diferența TRAIN–VALIDATION și controlul statistic. Validarea independentă cere în plus un set de test separat, iar configurația implicită cere dovezi pe vorbire naturală. Pragurile și loturile analizate, inclusiv rezultatele nereușite, fac parte din audit. Un scor perfect pe un corpus finit susține doar afirmații despre protocolul și populația măsurate. Universalitatea rămâne o ipoteză deschisă.
