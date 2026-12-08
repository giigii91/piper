# Phonolab — arhitectura propusă pentru descoperirea invarianților acustici

Stare: **direcția generală aprobată** după etapa A, cu 12 completări obligatorii integrate în acest document (rezumate în §20). Etapa B este implementată și remediată ([ETAPA-B](ETAPA-B.md), [REMEDIERE-B](REMEDIERE-B.md)); etapa C este implementată ([ETAPA-C](ETAPA-C.md)); etapele D–J nu sunt încă implementate. Fiecare etapă se oprește pentru aprobare. Etapa 7 CUDA rămâne suspendată.

Cifrele de pe corpusul real (Macro-F1 strict 11,05 %, argmax 32,34 %, ~68 % decizii ambigue, 51,33 % în auditul independent cu energie relativă și dinamică multirezoluție, comportamentul LIVE al clasificatorului RBF) sunt cele raportate de dumneavoastră. Nu au fost reproduse aici: corpusul nu este disponibil în acest mediu.

---

## 0. Rezumat

1. **Ținta se schimbă.** Nu mai căutăm o funcție de scor comună tuturor claselor. Pentru fiecare etichetă ℓ descoperită în dataset căutăm un predicat independent `I_ℓ(X) ∈ {adevărat, fals}`. Căutăm și un predicat al vorbirii `V(X)` și, opțional, un predicat explicit de non-vorbire `N(X)`.
2. **Decizia finală** (fără argmax):

   | predicate satisfăcute | status |
   |---|---|
   | niciunul | `UNKNOWN`; `NO_VOICE` numai dacă există dovezi pozitive de non-vorbire (`N` adevărat și `V` fals cu istoric complet) |
   | exact unul | `RECOGNIZED(ℓ)` |
   | mai multe | `AMBIGUOUS` (excepție doar cu demonstrarea separată a mai multor surse) |
   | istoric insuficient | `INSUFFICIENT_HISTORY` |

   `V` **nu este un filtru** înaintea predicatelor fonetice: toate `I_ℓ` se evaluează întotdeauna, iar fiecare exclude singur non-vocalul (§8.4). Absența dovezilor pentru un fonem nu este dovadă de non-vorbire.
3. **Reprezentarea** rămâne STFT complexă, la mai multe rezoluții sincronizate pe o grilă temporală comună. Peste ea se construiesc, fără a o înlocui:
   - vederi derivate: amplitudine, putere, fază, frecvență instantanee, putere relativă;
   - un strat nou de **evenimente**: traiectorii `f(t), A(t), φ(t)`, regiuni de bandă, tranziente.
4. **Gramatica** generează relații între evenimente: diferențe, rapoarte, decalaje temporale, corelații, pante, curburi, relații între rezoluții. Predicatele sunt intervale, conjuncții, disjuncții, negații și succesiuni temporale peste aceste relații.
5. **Separarea vorbitor / fonem** se face pe proprietăți și relații, printr-o descompunere robustă pe efecte (vorbitor, fonem, interacțiune, condiție) și prin comparațiile A–E. Nu se șterge nicio bandă din spectru.
6. **Optimizarea** urmărește **cel mai rău caz**: cel mai slab vorbitor țintă, cea mai apropiată clasă rivală, cel mai periculos grup de zgomot. Gradientul se folosește unde relația este diferențiabilă; pragurile se optimizează exact prin sortare; structura discretă prin căutare combinatorică.
7. **Infirmarea prin contraexemple** este bucla centrală: fals pozitive → conjuncție cu o proprietate nouă; fals negative → disjunct nou, susținut de mai mulți vorbitori.
8. **Validarea strictă** cere zero falsuri pe VALIDATION, vorbitori independenți și sunete non-vocale. Raportează limita statistică a dovezii (de exemplu, limita superioară 95 % a ratei de eroare). TEST rămâne neatins până la evaluarea finală unică.
9. **Nimic din infrastructura existentă nu se elimină.** Calea actuală (clasificator comun) rămâne disponibilă ca **referință diagnostică**. Noua strategie este o comandă separată.

---

## 1. Etapa A — auditul arhitecturii actuale

### 1.1 Componente și verdict

| Componentă (fișier) | Ce face azi | Verdict pentru noua strategie |
|---|---|---|
| `fourier.py`: `SpectralEngine`, `WindowSpec`, `SpectralTensor`, `SpectralAxes`, `inverse_stft_blocks`, `reconstruction_report` | RFFT/STFT complexă, 7 tipuri de fereastră, alinieri `centered`/`causal`/`left`, frecvențe fizice, ISTFT și verificarea reconstrucției în Float32/Float64 | **Păstrat, nucleul nivelului 0.** `INITIAL_SIZES` conține deja toate ferestrele cerute la 16 kHz: 8 = 0,5 ms, 16, 32, 64, 80, 128, 160, 256, 320, 480, 640, 960, 1920, 3840 = 240 ms. Se adaugă grila multirezoluție sincronizată (§4). |
| `incremental.py` | STFT incrementală (hop = 1) pentru ferestre cosinus | **Păstrat** pentru analiza hop = 1 și motorul de streaming. |
| `pipeline.py`, `hardware.py`, `doctor.py`, căile CUDA/CuPy, Maxwell SM 5.0 | Preîncărcare, suprapunere CPU/GPU, profil de capabilități, verificări pe placă | **Păstrat** neschimbat. Etapa 7 CUDA rămâne suspendată. |
| `features.py`: `FeatureSpec`, `PROPERTIES` | Vederi cauzale per bin: `complex`, `amplitude`, `phase`, `energy`, `growth`, `decay`, `acceleration`, `delta_phase`, `observed_frequency`, `frequency_shift`, `appearance`, `disappearance`, `persistence`, `duration` … | **Păstrat ca strat 1.** Proprietățile sunt definite **per bin**, nu per componentă urmărită. Stratul de evenimente (§6) este nou. |
| `ast.py`: operatori, inferența tipurilor, `evaluate`, `value_and_grad`, `evaluate_many` | Expresii tipizate reale/complexe cu `frequency_ratio`, `phase_difference`, `correlation`, `diff`, `derivative`, `integral`, `lag`, reduceri, operații matriciale; diferențiere automată | **Păstrat și extins** cu terminale de eveniment și un strat de predicate (comparații, intervale, AND/OR/NOT, cuantificatori temporali). |
| `enumerate.py`, `simplify.py` | Enumerarea arborilor prin rank/unrank cu cursor reluabil, simplificări demonstrate, amprente numerice | **Păstrat** pentru enumerarea relațiilor și deduplicarea expresiilor echivalente. |
| `end_to_end.py` (`fit_joint`, optimizatorul adaptiv), `optimize.py` (`fit_model`, `AlignmentLaw`) | Transformare comună + decizie one-vs-rest pentru toate clasele, funcție obiectiv **medie ponderată** | **Retrogradat la referință diagnostică.** Mecanismele se refolosesc: LR adaptiv, verificarea gradientului, micro-loturi exacte, checkpoint. Noul obiectiv este per țintă și de tip cel-mai-rău-caz (§11). |
| `invariance.py`: `invariance_report` | Statistici fără clasificator: Fisher, perechea cea mai slabă, fracția de varianță explicată de vorbitor și condiție, LOSO, permutări pe înregistrări | **Păstrat ca bază** pentru analiza în patru direcții (§9). Se extinde la statistici robuste per celulă (vorbitor × fonem). |
| `validation.py`: `evaluate_target`, `AcceptanceCriteria`, `classify`, `_strict_checks`, `BACKGROUND_GROUPS`, `calibrate_permutations`, `leave_one_out`, `adjust_p_values`, `decision_diagnostics` | Metrici pe fereastră, înregistrare, vorbitor și condiție; falsuri pozitive pe fundal; criterii stricte; permutări pe blocuri | **Păstrat.** Se adaugă comparațiile A–E, matricea direcțională a perechilor și limitele exacte de tip Clopper–Pearson. |
| `recognize.py`: `DecisionRule`, `RecognizerModel`, `StreamingRecognizer`; statusuri `UNKNOWN`, `INSUFFICIENT_HISTORY`, `AMBIGUOUS`, `RECOGNIZED` | Scoruri one-vs-rest + praguri pe clasă + marjă de ambiguitate | **Adaptat.** Se adaugă `PredicateRule` (mulțime de predicate independente, fără scoruri comparate între clase) și statusul `NO_VOICE`. `DecisionRule` rămâne pentru modelele vechi. |
| `export.py` | JSON, binar, Python, C (fixed-point doar pentru decizii afine) | **Extins.** Predicatele (comparații, intervale, logică) se compilează în C și fixed-point cu verificarea erorii numerice. |
| `dataset.py`: `Record` (`speaker`, `source_client_id`, `source`, `group`), `_Groups`, `_assign_splits` | Uniune de identități (vorbitor, `source_client_id`, sursă, hash fișier/PCM) și împărțire fără scurgeri | **Păstrat.** Când `client_id` există, devine deja vorbitorul canonic. Etapa B adaugă recuperarea lui din metadatele Common Voice și marcarea explicită a unității de analiză: `speaker_verified` sau `source_recording`. |
| `augment.py` | Variante deterministe: zgomot, liniște, ton, amestecuri, întindere, reverberație | **Păstrat** pentru teste de robustețe și negative artificiale, **marcate ca artificiale**. Nu înlocuiește negativele reale (§13). |
| `state.py`, SQLite, checkpoint, `audit.json`/`formulas.csv` incrementale, `ALGORITHM_REVISION` | Jurnal reluabil, rapoarte incrementale, refuzul amestecării reviziilor | **Păstrat.** Tabele noi pentru evenimente, profiluri, predicate și contraexemple (§16). |
| `distill.py` | Distilarea unui profesor într-o expresie rară | **Neutilizat** în noua strategie (ar importa comportamentul unui clasificator). Rămâne disponibil. |
| `cli.py` (`train`, `resume`, `test`, `export`, `stream`, `doctor` …) | Comenzile existente | **Păstrat.** Comenzi noi: `phonolab speakers`, `phonolab events`, `phonolab profile`, `phonolab invariants`, `phonolab invariants-resume` (§17). |

### 1.2 De ce strategia actuală nu poate atinge obiectivul (cauze structurale)

1. **Reprezentare comună pentru toate clasele.** Transformarea comună este un compromis între 27 de clase. O proprietate care definește un singur fonem poate fi diluată de celelalte 26.
2. **Scoruri, nu predicate.** One-vs-rest cu sigmoid și praguri calibrate rămâne un clasificator de scor. Ambiguitatea mare (~68 %) arată că scorurile mai multor clase depășesc pragurile simultan.
3. **Obiectiv mediu.** Pierderea este o medie ponderată: un grup de vorbitori sau o clasă rivală poate eșua sistematic fără să domine media. Cel mai rău caz apare doar la validare, nu la optimizare.
4. **Negativele non-vocale lipsesc din optimizare.** Fundalul este evaluat la validare, dar nu constrânge descoperirea. De aici comportamentul LIVE: zgomote atribuite lui r, t, p, k, d.
5. **Nu există strat de evenimente.** Proprietățile sunt per bin și per grilă. Aparițiile, disparițiile, traiectoriile și relațiile dintre componente pot fi exprimate doar indirect.
6. **Indexul de bin ca adresă.** Operatorii pot combina binuri cu același index din ferestre diferite. Corect fizic este doar prin `hz` sau prin alinierea explicită.
7. **Unitatea „vorbitor” este înregistrarea-sursă.** Cei 161 de identificatori sunt înregistrări-sursă. Stabilitatea între vorbitori măsurată până acum este, de fapt, stabilitate între înregistrări.

---

## 2. Principii

- **P1.** Spectrul complex original este sursa de adevăr. Orice vedere derivată se calculează din el, poate fi recalculată și nu îl înlocuiește.
- **P2.** Nicio etichetă, niciun număr de clase și nicio caracteristică de limbă nu sunt codificate. Etichetele vin din dataset.
- **P3.** Fără LPC, MFCC, formanți impuși sau rețele neuronale. Vârfurile spectrale sunt maxime locale ale oricărui spectru, la orice rezoluție, fără semnificație fonetică presupusă.
- **P4.** Fiecare predicat este evaluat independent. Argmax există doar ca diagnostic, marcat `used_for_acceptance: false`.
- **P5.** Falsurile se raportează pe grup (vorbitor, condiție, clasă rivală, tip de zgomot), nu doar global.
- **P6.** TEST nu participă la descoperire, optimizare, calibrare sau selecție.
- **P7.** Un rezultat cu zero erori pe un corpus finit este „validat experimental pe dovezile X”, nu „universal”.
- **P8.** Lipsa unei soluții găsite este `optimization_inconclusive`, nu dovada inexistenței.

---

## 3. Notații și date

- **Înregistrarea** r: semnal `x_r[n]`, rată `f_s`, etichetă `y_r ∈ L ∪ {∅}` (∅ = non-vocal).
- **Atributele înregistrării:** vorbitor `s_r` (sau înregistrare-sursă, dacă identitatea nu este confirmată), condiție `c_r`, partiție.
- **Variabile de perturbare:** durata, liniștea la capete, completarea cu zerouri, RMS, DC, saturarea, poziția în înregistrarea-sursă, corpusul de proveniență. Se calculează pentru fiecare segment și se folosesc **numai pentru detectarea scurgerilor** (§11.6), niciodată ca terminale.
- **Partițiile:**
  - TRAIN se împarte pe vorbitori în **DISCOVERY** (~2/3) și **REFUTATION** (~1/3), cu rotație k-fold pe vorbitori;
  - VALIDATION servește doar acceptării;
  - TEST servește doar evaluării finale unice.

---

## 4. Nivelul 0 — matricile spectrale complexe multirezoluție

### 4.1 Definiție

Pentru fiecare rezoluție w avem lungimea `N_w` (în eșantioane), fereastra `h_w` (rectangulară implicit; celelalte tipuri sunt variante) și hop-ul `H_w`:

```
X_w[t, k] = Σ_{m=0}^{N_w−1} x[a_w(t) + m] · h_w[m] · e^{−2πi·k·m/N_w},   k = 0 … N_w/2
```

- `a_w(t)` este începutul ferestrei asociate ancorei temporale t (§4.2).
- **Axa frecvenței fizice:** `f_w(k) = k · f_s / N_w`, cu rezoluția spectrală `Δf_w = f_s / N_w` (lărgită de fereastră).
- **Suportul temporal** este `N_w / f_s`; **eșantionarea temporală** este `H_w / f_s`. Cele trei mărimi sunt raportate separat pentru fiecare rezoluție.
- **Zero-padding:** FFT-ul are exact `N_w` puncte. O grilă interpolată prin zero-padding poate exista doar ca vedere marcată `interpolated` și nu este numărată ca rezoluție nouă.

### 4.2 Sincronizarea între rezoluții

- O **grilă comună de ancore** `t_j` (în eșantioane) are pasul cel mai fin cerut: 1 eșantion pentru analiza rapidă, sau un pas lent configurabil.
- Fiecare rezoluție este aliniată la ancoră în unul din două moduri:
  - `centered` (cercetare): fereastra acoperă `[t − N_w/2, t + N_w/2)`;
  - `causal` (motorul final): fereastra acoperă `[t − N_w + 1, t]`.

  Modul este parte din identitatea fiecărei proprietăți. O proprietate necauzală nu poate intra în motorul final fără declararea latenței.
- Cadrul rezoluției w pentru ancora t este cel cu `a_w(t)` determinat de aliniere. Când `H_w > 1`, se ia cadrul cu ancora cea mai apropiată, marcat cu decalajul exact în eșantioane.
- **Comparațiile între rezoluții se fac numai pe axa fizică.** Energia într-un interval `[f₁, f₂]` la rezoluția w este suma puterii normalizate cu `Σ h_w²` (densitate comparabilă între lungimi), ponderată cu suprapunerea fiecărui bin cu intervalul. Două binuri cu același index din rezoluții diferite nu sunt niciodată comparate direct.

### 4.3 Reconstrucția

Pentru fiecare rezoluție w cu `H_w ≤ N_w` și o fereastră care satisface condiția de suprapunere-adunare, ISTFT trebuie să reconstruiască `x_r` la eroarea numerică a preciziei (Float64: eroare relativă ≲ 1e-12). Se folosește `reconstruction_report`, deja existent. Rezultatul se scrie în auditul fiecărei rulări și blochează rularea dacă eșuează.

### 4.4 Structura și bugetul de memorie

- **Stocarea este neregulată:** pentru fiecare înregistrare și rezoluție, un tablou complex `T_w × (N_w/2 + 1)`, cu `T_w = ⌊(L − N_w)/H_w⌋ + 1`.
- **Cu hop = N_w/4,** fiecare rezoluție are ≈ `2L` coeficienți complecși, indiferent de `N_w`. Pentru 14 rezoluții: ≈ 14 × 2 × 16 000 × 16 B ≈ **7,2 MB pe secundă de audio** (Float64).
- **Cu hop = 1 și N = 3840:** ≈ 16 000 × 1921 × 16 B ≈ **492 MB pe secundă**. Această analiză nu se stochează: se calculează în flux (STFT incrementală), iar pe disc se păstrează doar evenimentele și statisticile derivate.
- **Cache-ul** pe disc este adaptiv, cheiat după hash-ul PCM și parametrii ferestrei. Poate fi șters oricând și recalculat determinist.

### 4.5 Descoperirea rezoluțiilor utile

Rezoluțiile nu sunt fixate. Fiecare rezoluție primește o prioritate din rezultatele screening-ului (§11.2), iar `window_sizes(..., strategy="adaptive", priorities=...)` le ordonează. Toate lungimile rămân eligibile; ordinea și cursorul sunt reluabile.

---

## 5. Nivelul 1 — vederi derivate (calculate leneș, din `X_w`)

- `Re X`, `Im X`, `|X|`, `|X|²`, `arg X`.
- **Puterea relativă:** `P_w[t,k] / Σ_k P_w[t,k]` și log-rapoartele ei. Este invariantă la câștig, direcția indicată de auditul independent.
- **Frecvența instantanee și momentul reasignat**, din spectrul complex prin metoda reasignării (STFT cu fereastra derivată și cu fereastra ponderată în timp):
  ```
  f̂ = f_k − f_s · Im(X_{h'} / X_h) / 2π      (h' = derivata ferestrei, în eșantioane)
  t̂ = t + Re(X_{t·h} / X_h)                  (t·h = fereastra ponderată cu timpul, în eșantioane)
  ```
  Semnele depind de convenția STFT folosită și vor fi fixate prin teste pe sinusoide și impulsuri cunoscute. Este o estimare din informația de fază, nu din zero-padding. Avansul de fază între cadre (`observed_frequency`, deja existent) rămâne o variantă, cu limita de ambiguitate raportată.
- **Întârzierea de grup** (derivata fazei în frecvență), pentru tranziente.
- **Derivate temporale** (diferențe finite pe grila hop-ului) ale amplitudinii, puterii relative și frecvenței instantanee: viteză, accelerație, curbură. Derivatele de ordin mai mare sunt calculate pe mai multe scări temporale, nu netezite arbitrar.

Vederile existente din `features.py` rămân valabile. Vederile noi se adaugă ca proprietăți noi, cu același mecanism de istoric cauzal.

### 5.1 Fiabilitatea fazei și a frecvenței instantanee (completarea 5)

Frecvența instantanee nu este definită peste tot. Fiecare valoare derivată din fază are, alături, o **mască de disponibilitate** și o **incertitudine**. Unde măsurarea nu este fiabilă, valoarea este marcată indisponibilă: nu se interpolează și nu se inventează.

| Situație | Tratament |
|---|---|
| amplitudine aproape de zero | `|X_h|²` sub podeaua estimată din date a înregistrării (cuantilă + marjă de zgomot): faza și `f̂` sunt indisponibile; raportul `X_{h'}/X_h` nu se calculează (ar diverge) |
| fază instabilă | dezacordul dintre estimatori independenți (reasignare, avans de fază la două hop-uri, derivata pe ferestre de lungimi apropiate) peste toleranța derivată din zgomot → indisponibil |
| ambiguitatea fazei (avans între cadre) | valabil doar dacă `|f̂ − f_k| < f_s/(2H)`; altfel se folosește doar reasignarea sau hop mai mic; ambiguitatea este raportată |
| componente suprapuse în același bin | criteriul de reasignare: `|f̂ − f_k| ≤ Δf_w/2` și concentrare locală (energia reasignată rămâne în celula ei); încălcarea → „componentă nerezolvată la rezoluția w”, se încearcă rezoluția mai fină în frecvență |
| tranziente | momentul reasignat `t̂` este definit, frecvența instantanee nu; descriptorul de frecvență devine indisponibil, iar evenimentul este tratat ca tranzient (§6.2) |
| zgomot | incertitudinea lui `f̂` se estimează din raportul semnal/zgomot local (varianța teoretică a estimatorului pentru zgomot aditiv, confirmată prin bootstrap pe cadrele vecine) |
| componente fără frecvență instantanee bine definită (benzi largi, zgomot fricativ) | sunt descrise ca regiuni (§6.2), nu ca traiectorii |

**Verificarea numerică (etapa C):** sinusoide pure, AM/FM cunoscute, chirp-uri, două sinusoide apropiate, impulsuri și zgomot cu SNR controlat. Se compară `f̂`, `t̂` și incertitudinea raportată cu valorile analitice; se verifică faptul că măștile de disponibilitate resping exact regiunile nedefinite.

Fiecare descriptor de eveniment (§6) poartă `available` (fracția cadrelor fiabile pe care se sprijină) și `uncertainty`. O relație care folosește un descriptor indisponibil este indisponibilă, nu falsă. La evaluarea predicatelor, indisponibilitatea se raportează separat (ca „neeligibil”), nu se transformă în decizie.

---

## 6. Nivelul 2 — evenimente și structuri spectrale

Evenimentele se extrag separat la fiecare rezoluție.

### 6.1 Traiectorii (componente punctuale în frecvență)

1. **Candidați:** maxime locale ale `log P_w[t, ·]` peste un prag relativ la podeaua locală a zgomotului. Podeaua este estimată pe înregistrare prin cuantile, deci este determinată din date. Frecvența se rafinează prin reasignare.
2. **Legarea în timp:** asociere între cadrele t și t+1 cu cost `|Δf|/Δf_w + β·|Δ log A|`, prin atribuire optimă (algoritmul ungar) cu prag de abandon. Nașterea și moartea folosesc histerezis.
3. **Traiectoria** `τ = {(t_i, f̂_i, A_i, φ_i)}`.
4. **Descriptorii** traiectoriei:
   - frecvența mediană și momentul apariției `t_on`, al dispariției `t_off`, durata;
   - `A(t_on)`, `max A`, `min A`, momentul maximului;
   - vitezele de creștere și de descreștere, panta maximă pozitivă și negativă;
   - forma curbelor de creștere și de descreștere: parametrii ajustării lui `log A(t)` în familiile putere și exponențial, plus eroarea ajustării;
   - curbura, accelerația, punctele de inflexiune (număr și momente);
   - stabilitatea (dispersia robustă a lui f̂ și a lui log A);
   - deriva și viteza derivei frecvenței (`df/dt`, `d²f/dt²`);
   - abaterea avansului de fază față de cel așteptat (coerența fazei).

Parametrii detectorului (pragul relativ, saltul maxim, histerezisul, β) **nu sunt constante fonetice**. Sunt parametri ai căutării, înregistrați în identitatea fiecărei proprietăți. Se aleg pe DISCOVERY prin stabilitatea descriptorilor (comparația A), nu prin separarea claselor, ca să nu fie suprapotriviți etichetelor.

### 6.2 Structuri distribuite (fără vârfuri stabile)

- **Regiuni de bandă:** componente conexe în planul timp-frecvență, cu puterea relativă peste podeaua locală (creștere de regiune pe `log P`, la fiecare rezoluție). Descriptori:
  - limitele inferioară și superioară, centroidul și lățimea (în Hz fizici);
  - planeitatea spectrală, panta spectrală a regiunii;
  - energia relativă, durata, apariția și dispariția.
- **Tranziente:** vârfuri ale fluxului spectral pe toate binurile la ferestrele scurte (0,5–4 ms), cu momentul reasignat, banda afectată și raportul energiei înainte/după.
- **Pauze:** intervale fără energie relativă peste podea, cu durata și poziția lor.

### 6.3 Succesiuni și dependențe temporale între evenimente (completarea 2)

Pe lângă proprietățile fiecărui eveniment, motorul descoperă automat relațiile dintre evenimente, la toate tipurile: traiectorii, regiuni, tranziente și pauze.

- **Prezență și absență:** predicatul `∄ eveniment de tipul E în fereastra W` (absența este o proprietate, nu o lipsă de date; se cere disponibilitatea măsurării în W).
- **Co-variație:** componentele care cresc sau descresc simultan (corelația derivatelor `dA/dt` pe intervalul comun, cu decalaj optimizabil); anticorelațiile.
- **Ordine:** `t_on(a) < t_on(b)`, `t_off(a) < t_off(b)`, `t_max(a) < t_max(b)`; relațiile de interval ale lui Allen (înainte, se suprapune, conține, începe, se termină, egal), calculate cu toleranța incertitudinii momentelor.
- **Diferențele dintre momente:** `t_max(a) − t_max(b)`, `t_on(a) − t_off(b)`.
- **Relațiile dintre viteze și forme:** rapoarte și diferențe între vitezele de creștere și descreștere, între pante, curburi și accelerații ale unor evenimente diferite.
- **Suprapunerea temporală:** durata comună și fracția ei din fiecare eveniment.
- **Duratele:** rapoarte între duratele evenimentelor.
- **Succesiuni:** secvențe de stări (apariție → modificare → dispariție) ale mai multor evenimente, codificate ca șiruri ordonate de momente; gramatica admite tipare „E₁ urmat de E₂ în `[δ₁, δ₂]`, apoi E₃”.

**Timp absolut și timp normalizat.** Fiecare relație temporală există în două variante:

1. **absolută** (secunde);
2. **normalizată**: momentele împărțite la durata segmentului sau la intervalul dintre două evenimente de referință din același segment.

Rapoartele de intervale sunt invariante la o accelerare sau încetinire **uniformă**. Relațiile de ordine (ranguri, Allen) sunt invariante la orice deformare temporală **monotonă**. Invarianța la tempo este verificată experimental, nu presupusă: comparația A/C se repetă pe versiuni ale aceluiași segment cu tempo modificat (deformare fără schimbarea frecvenței, marcată artificială), pe pronunțiile naturale lente și rapide dacă metadatele le identifică, și prin corelația relației cu durata segmentului (o relație invariantă la tempo nu trebuie să depindă de durată).

### 6.4 Ce se păstrează

Pentru fiecare segment se stochează **lista evenimentelor** cu traiectoriile eșantionate (comprimate), nu matricile complete. Orice eveniment poate fi recalculat din WAV și din parametrii înregistrați, verificat prin hash.

---

## 7. Nivelul 3 — gramatica relațională

Gramatica este tipizată și construită peste `ast.py`. Termenii au tip (real, complex, vector, traiectorie, eveniment) și unitate (Hz, s, raport adimensional, dB, rad).

### 7.1 Selectori de eveniment (adresare relativă, nu prin frecvență absolută)

- „a k-a traiectorie după frecvență / amplitudine / momentul apariției, în intervalul temporal `[t₀, t₁]` al segmentului, la rezoluția w”;
- „traiectoria cea mai apropiată de raportul ρ față de o traiectorie de referință”;
- „traiectoria de referință = cea mai joasă traiectorie cu persistență > p”.

Referința este determinată din date în același segment, cauzal. **Nu este o f0 impusă**: gramatica o poate folosi sau ignora.

- regiunea de bandă cea mai energică, regiunea a k-a după frecvență, primul tranzient, ultima pauză.

### 7.2 Funcționale scalare

Descriptorii din §6.1 și §6.2, plus funcționalele din `ast.py`: `diff`, `derivative`, `integral`, `cumsum`, `norm`, `mean`, `autocorrelation`, cuantile robuste.

### 7.3 Relații binare și n-are

- `g₁ − g₂`, `g₁ / g₂`, `log(g₁/g₂)`, `(g₁ − g₂)/(g₁ + g₂)`, `(g₃ − g₂)/(g₂ − g₁)`;
- decalaje temporale: `t_on(a) − t_on(b)`, `t_off(a) − t_off(b)`, `t_max(a) − t_max(b)`, ordinea aparițiilor;
- corelația și anticorelația traiectoriilor pe intervalul comun, cu decalaj optimizabil;
- `dA_a/dt − dA_b/dt`, rapoarte de curburi, de pante și de viteze de derivă;
- relații de fază: diferența de fază, valoarea de blocare a fazei (PLV) între componente;
- **relații între rezoluții:** aceeași structură (asociată prin suprapunere în timp și frecvență fizică în `max(Δf_a, Δf_b)`) măsurată la două rezoluții, ca raport sau diferență;
- energia relativă în intervale de frecvență cu limite **optimizabile**, absolute (Hz) sau relative la o traiectorie de referință.

### 7.4 Controlul spațiului

- Adâncimea maximă și costul de evaluare (mecanismul existent);
- deduplicarea prin amprente numerice (`simplify.py`);
- tipul și unitatea interzic combinațiile fără sens (de exemplu Hz + s).

Enumerarea este reluabilă prin cursor (`enumerate.py`).

---

## 8. Nivelul 4 — predicate, invarianți și regula de decizie

### 8.1 Predicatul atomic

```
p_θ(X) = [ l ≤ g_θ(X) ≤ u ]    (sau unilateral)
```

- `g_θ` este o relație din §7, cu parametrii interni θ: limitele intervalelor de frecvență, ferestrele temporale, coeficienți ca a în `g₁ − a·g₂`, indicii de rang, rezoluția.
- `l, u` sunt pragurile.

### 8.2 Cuantificatori temporali (peste segment sau istoricul cauzal)

- `∃t ∈ W: p(t)`;
- `frac{t ∈ W: p(t)} ≥ q`;
- `p₁` urmat de `p₂` în intervalul `[δ₁, δ₂]`.

### 8.3 Invariantul candidat pentru eticheta ℓ

Formă normală disjunctivă cu buget de complexitate:

```
I_ℓ = ⋁_j ⋀_i p_ij      (negațiile permise ca ¬p)
```

Disjuncții permit familii distincte ale aceluiași fonem (de exemplu pronunție normală și șoptită), dar fiecare disjunct trebuie susținut independent de mai mulți vorbitori (§11.6).

### 8.4 Predicatul vorbirii și non-vorbirii

`V` se descoperă cu același algoritm, cu ținta „orice etichetă” față de non-vocal. **`V` nu este un filtru obligatoriu** (completarea 4):

- toate predicatele `I_ℓ` se evaluează întotdeauna, indiferent de `V`;
- fiecare `I_ℓ` exclude **singur** non-vocalul (comparația E, cu negativele reale direct în obiectivul lui);
- acoperirea lui `V` se raportează separat pe șoaptă, consoane nevoce și segmente foarte scurte; un `V` care nu le acoperă nu poate bloca un `I_ℓ` corect;
- `NO_VOICE` cere **dovezi pozitive** de non-vorbire (un predicat `N` validat pe negative și `V` fals cu istoric complet). Lipsa oricărui `I_ℓ` adevărat dă `UNKNOWN`, nu `NO_VOICE`;
- dacă `V` este fals dar un `I_ℓ` este adevărat, rezultatul este `RECOGNIZED(ℓ)`, iar conflictul este numărat în diagnostic.

### 8.5 Regula de decizie

Este tabelul din §0. Statusul `NO_VOICE` se adaugă la `STATUSES` din `recognize.py`, păstrând codurile existente. Mai multe surse simultane rămân `AMBIGUOUS`; demonstrarea separată a surselor nu face parte din primele etape.

---

## 9. Separarea proprietăților vorbitorului de proprietățile fonemului

### 9.1 Modelul de descompunere (robust, fără presupunerea aditivității)

Pentru o proprietate scalară g, evaluată pe segmentul repetiției r a etichetei ℓ rostite de vorbitorul s:

```
g_{s,ℓ,r} ≈ μ + α_s + β_ℓ + (αβ)_{s,ℓ} + γ_c + ε
```

Componentele se estimează robust:

- medianele celulelor `m_{s,ℓ}` și împrăștierea în celulă `MAD_r`;
- descompunere pe ranguri (aliniere de ranguri) pentru fracțiile vorbitor / fonem / interacțiune / condiție;
- praguri de semnificație din **permutări**, nu constante arbitrare:
  - etichetele de vorbitor permutate în interiorul fiecărui fonem;
  - etichetele de fonem permutate în interiorul fiecărui vorbitor, pe blocuri de înregistrare.

Modelul nu presupune că spectrul se separă prin scădere. Descompunerea privește valorile proprietății, nu spectrul.

### 9.2 Analiza intra-vorbitor (pașii 1–5 din cerință)

Pentru fiecare vorbitor s (sau înregistrare-sursă, marcat ca atare):

1. Toate segmentele lui s, toate etichetele.
2. Evenimentele și proprietățile din §6–§7.
3. **Proprietăți frecvente în multe etichete ale lui s:** apar în ≥ q din etichete, cu `MAD_ℓ(m_{s,ℓ})` mic față de împrăștierea în celulă.
4. **Proprietăți stabile indiferent de etichetă:** profilul vorbitorului `S_s`, cu distribuțiile lor.
5. **Proprietăți care se schimbă sistematic cu eticheta:** separarea intra-vorbitor `B_s(ℓ, ℓ')` mare.

Pasul 6 compară profilurile `S_s` între vorbitori. O proprietate stabilă intra-vorbitor dar diferită între vorbitori este de vorbitor / canal.

### 9.3 Comparațiile A–E (pentru fiecare proprietate și fiecare țintă ℓ)

| | Comparația | Măsura robustă |
|---|---|---|
| **A** | același fonem, același vorbitor | împrăștierea în celulă `MAD_r g_{s,ℓ,r}` (mediana și maximul peste s) |
| **B** | foneme diferite, același vorbitor | `AUC_s(ℓ vs ℓ')` și suprapunerea intervalelor robuste; **minimul** peste s, apoi peste ℓ' |
| **C** | același fonem, vorbitori diferiți | dispersia medianelor `m_{s,ℓ}` față de A; acoperirea = fracția vorbitorilor la care predicatul este adevărat pe ≥ q din repetiții |
| **D** | foneme diferite, vorbitori diferiți | AUC încrucișat `P(g_{s,ℓ} vs g_{s',ℓ'})` cu `s ≠ s'`; detectează separarea care există doar prin vorbitor |
| **E** | ținta față de non-vocal și falsuri artificiale | fracția exemplelor non-vocale (pe grup de zgomot) care satisfac predicatul; cel mai rău grup |

### 9.4 Clasificarea proprietăților (semnificativ față de nulul de permutare)

| Tip | Semnătură |
|---|---|
| specifică vorbitorului / canalului | fracția vorbitor mare, fracția fonem mică; stabilă în B, instabilă în C |
| comună vorbirii | prezentă la toate etichetele și toți vorbitorii, absentă în E |
| specifică fonemului | fracția fonem mare, fracțiile vorbitor și interacțiune mici; trece A, B, C, D |
| specifică mediului | corelată cu `c` sau cu sesiunea de înregistrare, constantă între etichete în aceeași sesiune |
| interacțiune vorbitor × fonem | fracția `(αβ)` mare |

### 9.5 Folosirea proprietăților vorbitorului fără a le șterge

- **Nu se elimină.** Pot intra în relații: o relație poate **anula** efectul vorbitorului. De exemplu, raportul a două frecvențe scalate la fel de anatomia vorbitorului poate avea fracția vorbitor mult mai mică decât fiecare frecvență separat.
- **Câștigul de anulare** = fracția vorbitor a componentelor minus fracția vorbitor a relației. Este o măsură raportată și un criteriu de prioritizare în screening.
- **Normalizarea intra-segment** (relativ la o referință măsurată cauzal în același segment) este permisă în motorul final.
- **Adaptarea la vorbitor nu face parte din motorul principal** (completarea 10). Motorul principal funcționează imediat pentru un vorbitor complet necunoscut: fără calibrare individuală, fără învățare din rostirile anterioare, fără profil de vorbitor la rulare. Adaptarea poate fi investigată ulterior doar ca experiment separat, marcat ca atare, care nu constituie dovada unui invariant universal.

### 9.6 Ce se analizează la nivelul vorbitorului (completarea 1)

Analiza intra-vorbitor nu se limitează la frecvențele absolute comune. Pentru fiecare vorbitor confirmat se descompun pe efecte **toate** tipurile de proprietăți:

- frecvențe absolute și **relații între frecvențe** (diferențe, rapoarte, rapoarte de diferențe);
- amplitudini relative și rapoarte de energie;
- pante, curburi, accelerații și rapoartele lor;
- durate, rapoarte de durate, decalaje temporale și succesiuni (§6.3).

Componentele asociate vorbitorului **nu se elimină**. Pentru fiecare componentă cu fracția vorbitor mare se caută automat relațiile în care participă și care au fracția vorbitor mică și fracția fonem mare (câștigul de anulare). Componenta rămâne disponibilă gramaticii.

**Verificabilitate și dependențe.** Modelul nu presupune independența timbrului, microfonului și fonemului:

- interacțiunea `(αβ)` vorbitor × fonem se estimează explicit și se raportează;
- efectul canalului se separă de vorbitor doar unde datele o permit (aceeași persoană în condiții diferite sau persoane diferite cu același canal); altfel cele două rămân **confundate** și sunt raportate ca „vorbitor sau canal”;
- fiecare clasificare a unei proprietăți (§9.4) are un test experimental: permutarea corespunzătoare, plus repetarea pe vorbitori ținuți deoparte (stabilitatea clasificării);
- pe datele fără vorbitori confirmați, aceeași analiză este etichetată „între înregistrări-sursă”.

---

## 10. Profilurile incrementale ale fonemelor și vorbitorilor

Pentru fiecare tuplu (proprietate, etichetă, vorbitor, condiție, rezoluție) se stochează statistici suficiente și combinabile:

- numărul de observații;
- mediana și cuantilele 1, 5, 10, 25, 50, 75, 90, 95, 99 % dintr-o schiță de cuantile combinabilă, cu valorile exacte recalculabile din referințe;
- media și dispersia (Welford);
- minimul și maximul cu identificatorii segmentelor;
- histograma pe grila proprietății;
- testul de multimodalitate (dip și BIC pe amestecuri 1–3, raportate, nu impuse);
- frecvența apariției evenimentelor discrete;
- incertitudinea: interval bootstrap pe vorbitori.

**Profilul unui fonem ℓ** reunește:

- structurile și distanțele recurente, relațiile de amplitudine, traiectoriile recurente cu pante și curburi, ordinea aparițiilor și disparițiilor;
- variația între vorbitori și între condiții;
- **proprietățile exclusive** (trec E și sunt absente la toate ℓ' în B și D), **proprietățile partajate** (cu lista etichetelor care le au) și **contraexemplele** fiecărei proprietăți (identificatorii segmentelor, cu partiția).

**Familii de relații (completarea 3).** Un fonem poate avea mai multe moduri de pronunție, deci un invariant poate fi o reuniune de familii. Familiile se descoperă automat, fără codificarea condițiilor:

- pe vectorul proprietăților candidate ale segmentelor unei etichete se caută structura multimodală (amestecuri robuste cu număr de componente ales prin BIC, verificat pe vorbitori ținuți deoparte);
- o familie este acceptată doar dacă este susținută de mai mulți vorbitori confirmați (sau înregistrări-sursă, etichetat ca atare) și este stabilă la reeșantionare;
- metadatele (condiție, emoție, sex, vârstă) se folosesc **doar pentru a descrie** familiile după descoperire, nu pentru a le crea;
- fiecare familie primește propriul profil, iar disjuncții lui `I_ℓ` (§8.3) corespund familiilor.

Profilurile se construiesc pentru fiecare fonem, pentru fiecare vorbitor confirmat și pentru fiecare pereche (vorbitor, fonem).

**Actualizarea incrementală la fișiere noi:**

1. Evenimentele se calculează doar pentru segmentele noi.
2. Statisticile se combină în profiluri.
3. Predicatele existente sunt reevaluate pe segmentele noi.
4. Contraexemplele noi se înregistrează.
5. Predicatele afectate trec în starea `reopened` și reintră în bucla din §11.4.

Istoricul fiecărei versiuni de predicat este păstrat.

---

## 11. Algoritmul de descoperire, optimizare și infirmare (pentru fiecare țintă ℓ)

### 11.1 Obiectivul (cel-mai-rău-caz, nu medie)

Pentru un predicat p și ținta ℓ, ratele se calculează pe grupuri:

- `FN_s` = fracția segmentelor țintă ale vorbitorului s respinse (pentru fiecare s și fiecare condiție);
- `FP_{ℓ'}` și `FP_{ℓ',s}` = fracția segmentelor clasei ℓ' (pe vorbitor) acceptate;
- `FP_{E,g}` = fracția exemplelor grupului de zgomot g acceptate.

**Ordinea lexicografică pe evaluarea exactă (dură):**

1. numărul de grupuri cu erori și eroarea maximă pe grup;
2. marja minimă normalizată: distanța semnată a celui mai dificil pozitiv și a celui mai dificil negativ la limită, împărțită la împrăștierea robustă;
3. complexitatea (lungimea descrierii structurii plus a parametrilor la rezoluția incertitudinii lor).

**Surogatul neted** pentru parametrii continui (doar ca mijloc de optimizare):

```
p̃ = σ((g − l)/τ) · σ((u − g)/τ)
J = smoothmax_κ({FN_s} ∪ {FP_{ℓ'}} ∪ {FP_{ℓ',s}} ∪ {FP_{E,g}}) + λ·C
```

`smoothmax` este log-sum-exp, iar τ și κ scad treptat. La final se evaluează predicatul dur. Acceptarea folosește doar evaluarea dură.

### 11.2 Screening (ieftin, masiv, reluabil)

- Enumerarea relațiilor g (§7) cu cursor.
- Pentru fiecare g și fiecare ℓ, din profiluri:
  - intervalul robust al țintei;
  - acoperirea per vorbitor;
  - **matricea direcțională** `FP(ℓ' → ℓ)` pentru fiecare rival;
  - excluderea E;
  - fracțiile din §9.
- **Scorul de screening** = rata de eroare a celui mai rău grup la pragurile optime exacte. Pragurile se obțin prin sortare: pentru un interval, optimul minimax este exact și nu cere gradient.
- **Se rețin:**
  - primii K atomi per țintă;
  - primii K atomi per **pereche orientată** (ℓ, ℓ'), ca piese pentru conjuncții;
  - atomii buni pentru E.

### 11.3 Rafinarea parametrilor continui

- **Relații diferențiabile în θ** (limite de bandă prin măști netede, coeficienți, ferestre temporale netede): gradient prin `value_and_grad`, cu verificarea gradientului activă și LR adaptiv.
- **Parametri nediferențiabili** (indici de rang, parametri de detector, rezoluție): căutare fără derivate, prin coordonate, Nelder–Mead sau o strategie evolutivă cu sămânță fixă, pe grilă mai întâi.
- **Pragurile `l, u`:** exact, prin sortare, maximizând marja minimă la zero erori pe DISCOVERY, sau minimizând cel mai rău grup dacă zero erori nu este atins.

### 11.4 Bucla de contraexemple (CEGIS)

```
R ← cel mai bun atom pentru ℓ
repetă:
  F⁺ ← negativele din DISCOVERY care satisfac R    (pe grup: clasă rivală, vorbitor, zgomot)
  F⁻ ← pozitivele din DISCOVERY care nu satisfac R
  dacă F⁺ ≠ ∅:
     caută atomul S (din screening și din screening-ul țintit pe F⁺) cu
       S adevărat pe aproape toate pozitivele care satisfac R și S fals pe F⁺;
     candidat R ∧ S (sau R ∧ ¬S)
  dacă F⁻ ≠ ∅:
     fie relaxează parametrii lui R (dacă nu readuce F⁺),
     fie învață un disjunct R' pe F⁻ (aceeași procedură), candidat R ∨ R'
  acceptă pasul doar dacă:
     - pe REFUTATION, cel mai rău grup nu se înrăutățește;
     - fiecare disjunct are suport minim (≥ m vorbitori, ≥ n înregistrări);
     - complexitatea rămâne în buget;
     - atomul nou trece testele de scurgere (§11.6)
până când: zero erori pe DISCOVERY și REFUTATION → candidat pentru VALIDATION
     sau: niciun pas acceptat / buget epuizat → optimization_inconclusive
```

Fiecare pas este jurnalizat: contraexemplele adresate, atomul adăugat și efectul pe fiecare grup.

**Controlul efectelor secundare (completarea 6).** Fiecare modificare propusă se reevaluează pe **întregul corpus de cercetare** (DISCOVERY + REFUTATION, toate clasele, toate negativele de descoperire), nu doar pe contraexemplele vizate:

- o conjuncție adăugată pentru un fals pozitiv este respinsă dacă introduce **orice** fals negativ nou;
- un disjunct adăugat pentru un fals negativ este respins dacă introduce **orice** fals pozitiv nou;
- raportul pasului conține explicit: erorile eliminate, erorile noi (pe grup) și diferența de complexitate.

**Complexitate.** Plafon dur pe numărul de atomi și disjuncți, plus costul de descriere; un disjunct sau un atom nou trebuie justificat de exemple din mai multe persoane (sau înregistrări-sursă). Un disjunct care acoperă exemple dintr-o singură persoană sau dintr-un singur fișier este respins ca memorare.

**Erori de formulă față de erori de etichetare sau segmentare.** Un exemplu este marcat `suspect_label_or_segmentation` (pentru verificare umană) când este contraexemplu persistent pentru mai multe predicate altfel valide, din familii independente, și are indicii independente: aliniere cu încredere mică, discontinuitate de energie la limite, durată atipică, scoruri de diagnostic apropiate de altă clasă. Exemplul **nu se elimină**: rezultatele oficiale îl includ; raportul arată separat erorile pe exemplele suspecte.

### 11.5 Separarea față de fiecare rival

`I_ℓ` trebuie să aibă `FP(ℓ' → ℓ) = 0` pentru **fiecare** ℓ', nu în medie. Matricea N × N a perechilor orientate se raportează pentru fiecare țintă, cu:

- proprietățile comune și cele diferite;
- diferențele de amplitudine, frecvență, structură, dinamică, apariție și dispariție, traiectorie;
- suprapunerea distribuțiilor, marja de separare și contraexemplele perechii.

### 11.6 Prevenirea memorării și a scurgerilor

- **Suport minim** per disjunct: număr de vorbitori și de înregistrări, nu doar de ferestre.
- **Selecție stabilă:** un atom trebuie ales în ≥ x % din reeșantionările bootstrap pe vorbitori.
- **Detectoare de scurgere:**
  - informația mutuală dintre fiecare atom și variabilele de perturbare (§3), pe pozitive și pe negative separat;
  - predictibilitatea vorbitorului din atom pe clasele non-țintă;
  - un **predicat de referință construit doar din variabile de perturbare**. Dacă acesta separă comparabil, problema este semnalată în dataset, nu în formulă.
- **Rotația DISCOVERY / REFUTATION** pe vorbitori. Un atom care ajută doar pe partea pe care a fost găsit este respins.
- **Permutări pe blocuri** (vorbitor, înregistrare) pentru predicatul final: p-valoare raportată, corectată pentru numărul de candidați încercați (Holm sau statistica maximă, deja existente).

---

## 12. Validarea unui invariant și statusurile

### 12.1 Criteriile stricte (pe VALIDATION, vorbitori independenți)

Un predicat devine `invariant_validated_experimentally` numai dacă sunt îndeplinite toate criteriile:

1. zero fals pozitive: toate clasele rivale, toate grupurile de zgomot;
2. zero fals negative pe pozitivele eligibile;
3. separare față de fiecare ℓ' (matricea completă);
4. separare față de non-vocal;
5. stabilitate între vorbitori (acoperire 100 % pe vorbitori, cu suport minim);
6. stabilitate între condiții;
7. marjă minimă normalizată ≥ pragul declarat **înainte** de evaluare;
8. acoperire temporală suficientă;
9. dovezi suficiente pentru fiecare comparație (număr minim declarat);
10. validare independentă.

### 12.2 Limitele dovezii

Fiecare predicat raportează:

- pentru 0 erori din n: limita superioară 95 % Clopper–Pearson a ratei de eroare (≈ 3/n), per comparație;
- numărul de vorbitori, înregistrări și condiții care au susținut fiecare criteriu.

Exemplele neeligibile, ambigue și necunoscute se raportează separat, **fără excludere**.

**Independența observațiilor (completarea 11).** Ferestrele suprapuse ale aceluiași fișier nu sunt observații independente, iar segmentele aceleiași persoane nici ele. Limitele se calculează pe unități independente, separat pe trei niveluri:

| nivel | unitate | raportat |
|---|---|---|
| fișier | segmentul | totdeauna (cel mai optimist) |
| înregistrare-sursă | clipul original | când este cunoscut |
| persoană confirmată | `client_id` (cont Common Voice) | când este cunoscut |

- O unitate „are eroare” dacă oricare dintre segmentele ei are eroare.
- Pentru 0 erori din n unități, limita superioară exactă la nivelul `1 − α` este `1 − α^{1/n}` (≈ 3/n pentru α = 0,05).
- Ferestrele nu sunt niciodată unități.
- **Multiplicitate:** dacă M formule sunt evaluate pe VALIDATION, limita și p-valoarea se calculează la `α/M` (Bonferroni) sau cu statistica maximă prin permutări pe blocuri de persoane.

**Protocolul VALIDATION.** Rafinarea se face numai pe DISCOVERY și REFUTATION. O formulă evaluată pe VALIDATION nu mai poate fi modificată pe baza rezultatului; o versiune modificată primește identitate nouă și intră în M. Bugetul de evaluări pe VALIDATION este declarat înainte și jurnalizat.

**TEST.** Setul TEST existent a fost deja folosit într-un experiment anterior, deci nu mai este independent. Validarea finală cere un **corpus nou, neatins**, verificat la încărcare: zero suprapunere de hash PCM și zero persoane comune cu tot ce a fost folosit anterior (auditul datasetului din etapa B păstrează amprentele pentru această verificare).

### 12.3 Statusurile

| Status | Semnificație |
|---|---|
| `invariant_validated_experimentally` | toate criteriile §12.1, cu limitele §12.2 |
| `candidate` | zero erori pe DISCOVERY și REFUTATION, încă neevaluat pe VALIDATION |
| `rejected` | motiv explicit: dependent de vorbitor, de canal sau de mediu, scurgere, suprapunere cu ℓ', nu exclude non-vocalul |
| `optimization_inconclusive` | căutarea nu a ajuns la zero erori în buget; reevaluabil |
| `insufficient_evidence` | prea puține date pentru o comparație |
| `software_error` | ca în 2.6.2 |

### 12.4 VALIDATION nu devine set de antrenare prin evaluări repetate

Fiecare evaluare pe VALIDATION este jurnalizată și numărată în corecția pentru comparații multiple. Un predicat care trece abia după multe reîncercări pe VALIDATION primește o p-valoare corectată corespunzător. TEST se folosește o singură dată, pe mulțimea finală fixată.

---

## 13. Datele (pregătirea etapei B)

### 13.1 Vorbitorii reali

- **Mecanismul existent:** dacă `transcript.csv` are `client_id`/`source_client_id`, acesta devine deja identitatea canonică. Uniunea identităților interzice ca aceeași persoană să apară în două partiții.
- **Comandă nouă `phonolab speakers`:**
  - citește metadatele originale Common Voice (`validated.tsv`, `invalidated.tsv`, `other.tsv`: coloanele `client_id`, `path`, `age`, `gender`, `accents`);
  - le leagă de segmente prin `path`/`source_wav`/`recording`;
  - dacă legătura lipsește, o caută prin potrivirea PCM a segmentului în clipul original (corelație exactă pe eșantioane, cu verificare prin hash);
  - scrie un `transcript.csv` completat și un raport.
- Nicio identitate nu se inventează. Segmentele nelegate rămân cu unitatea `source_recording`, iar analiza lor este etichetată ca analiză per înregistrare-sursă.

### 13.2 Verificarea datasetului

- acoperirea fonemelor per vorbitor și per partiție;
- numărul de repetiții per (vorbitor, fonem);
- distribuția duratelor per fonem și valorile extreme;
- calitatea segmentării: `ctc_confidence` (deja citit), discontinuitatea de energie la limitele segmentului, liniștea sau vorbirea vecină la capete;
- conținutul pe condiții: normal, grav, acut, șoptit, dacă metadatele există;
- fonemele rare nu se elimină și nu se completează cu exemple artificiale prezentate ca naturale.

### 13.3 Negativele non-vocale

- Sunt necesare **înregistrări reale**: tastatură, mouse, foșnet, pocnituri, lovituri, vânt, ploaie, motoare, ventilatoare, zgomot electric, muzică instrumentală, ambient, liniște.
- Zgomotele generate (alb, roz, tonuri, imitații artificiale ale vorbirii, prin `augment.py`) se folosesc ca grup separat `artificial`, pentru limitele formulelor. Nu înlocuiesc negativele reale.
- Formatul este cel existent pentru fundal (`background`, fără etichetă), cu `condition` = tipul zgomotului, ca să existe grupuri pentru cel-mai-rău-caz.
- **Corpusuri publice** (completarea 8): importatori pentru ESC-50, FSD50K, MUSAN și pentru înregistrările proprii, cu verificarea licenței (refuz fără acceptarea explicită a licenței exacte), excluderea vorbirii și a sunetelor vocale umane (configurabilă) și păstrarea licenței și a atribuirii pentru fiecare fișier.
- **Rolurile negativelor:** descoperire (TRAIN), validare (VALIDATION) și final (TEST). Repartizarea se face pe grupuri (clip-sursă, autor) prin hash determinist, deci un grup nu traversează rolurile, iar adăugarea de fișiere nu mută fișierele existente.
- **Vorbitorii** (completarea 7): identificatorii înregistrărilor nu sunt considerați persoane. Unitatea de analiză este explicită pentru fiecare segment (`client_id`, persoană declarată, înregistrare-sursă, neverificat). O analiză fără `client_id` recuperat este raportată ca analiză între înregistrări-sursă și nu este prezentată ca validare între persoane independente.

---

## 14. Motorul final de recunoaștere

- **Compilare:** din mulțimea predicatelor acceptate se extrag doar rezoluțiile, binurile sau benzile și detectoarele de eveniment necesare. Coeficienții izolați se calculează prin DFT glisant sau Goertzel (mecanismul existent `_kernel` din `export.py`), iar benzile întregi prin FFT.
- **Determinist,** fără rețele neuronale, fără antrenare la rulare, fără adaptare la vorbitor, fără argmax obligatoriu. Ieșirea este regula din §8.5.
- **Doar informația disponibilă la momentul deciziei.** În cercetare sunt permise proprietăți necauzale (completarea 9), ca toate relațiile utile să fie descoperite înainte de a decide implementarea. Pentru **fiecare** proprietate și fiecare predicat se raportează:
  - audio anterior necesar (eșantioane și ms);
  - audio ulterior necesar (eșantioane și ms);
  - latența minimă de achiziție = audio ulterior + întârzierea de confirmare;
  - timpul efectiv de calcul (măsurat);
  - memoria necesară (stare și tampon);
  - implementabilitatea: cauzală, cu întârziere limitată D (ms) sau neimplementabilă în flux.

  Motorul final folosește numai proprietăți cauzale sau cu întârziere limitată, cu decizia emisă la `t + D`.
- **Latențele separate:**
  - latența de achiziție = suportul ferestrei + întinderea temporală a predicatului + întârzierea de confirmare a detectorului;
  - latența de calcul, măsurată separat.

  O formulă calculată în nanosecunde nu poate decide înainte ca eșantioanele necesare să existe.
- **Export:** JSON, binar, Python, C. Fixed-point se acceptă doar după măsurarea erorii pe fiecare comparație și a marjei rămase.
- **Streaming:** `StreamingRecognizer` primește `PredicateRule` alături de `DecisionRule`.

---

## 15. Fluxul complet al datelor

```
WAV + transcript (+ metadate Common Voice) + negative non-vocale reale
  │  dataset.py  ─ etapa B: vorbitori reali, partiții fără scurgeri, verificări
  ▼
segmente (PCM, hash, eticheta | fundal, vorbitor/unitate, condiție, variabile de perturbare)
  │  fourier.py  ─ etapa C: STFT complexă la rezoluțiile w (cache după hash PCM), verificarea ISTFT
  ▼
X_w[t,k] (neregulat, pe rezoluție; hop = 1 doar în flux)
  │  vederi (nivelul 1) ─ amplitudine, putere relativă, fază, frecvență reasignată, derivate
  ▼
evenimente (nivelul 2) ─ traiectorii f(t), A(t), φ(t), regiuni de bandă, tranziente, pauze
  │  stocate comprimat, recalculabile
  ▼
proprietăți și relații (nivelul 3, gramatica) ─ enumerare reluabilă
  │  etapele D, E, F: profiluri pe (proprietate, etichetă, vorbitor, condiție, rezoluție),
  │  descompunerea vorbitor/fonem, comparațiile A–E, matricea perechilor
  ▼
screening per țintă și per pereche orientată ─ atomi (predicate de interval)
  │  etapa G: rafinarea parametrilor (gradient / fără derivate / praguri exacte)
  │  etapa H: CEGIS pe DISCOVERY, verificare pe REFUTATION, detectoare de scurgere
  ▼
candidați I_ℓ, V
  │  etapa I: VALIDATION strictă (vorbitori independenți, non-vocal, condiții)
  ▼
mulțimea acceptată ─ etapa J: TEST unic, compilare, export C / fixed-point, streaming
```

---

## 16. Stocarea și reluarea

Se folosește jurnalul SQLite existent, cu revizia algoritmului nouă. Tabele noi:

- `segments`: segmentul, hash-ul PCM, unitatea de vorbitor, variabilele de perturbare;
- `events`: referința la un blob NPZ comprimat per (segment, rezoluție, parametri detector), cu hash;
- `properties`: identificatorul expresiei, tipul, unitatea, amprenta numerică;
- `profiles`: schițele statistice per tuplu (§10);
- `predicates`: ținta, expresia, θ, statusul, versiunea, părintele în bucla CEGIS;
- `counterexamples`: predicatul, segmentul, tipul (FP/FN), partiția, momentul descoperirii;
- `evaluations`: fiecare evaluare pe REFUTATION și VALIDATION, pentru contabilizarea testelor multiple.

Matricile STFT nu se stochează permanent: sunt recalculabile din WAV. Cursorul de enumerare, checkpoint-urile și rapoartele incrementale funcționează ca în 2.6.2.

---

## 17. Planul etapelor B–J

Fiecare etapă livrează codul cumulativ, testele, rezultatele măsurate, limitările și comenzile PowerShell, apoi se oprește pentru aprobare.

> **Revizuit:** pentru etapele E–J planul valabil este cel din §21.1 (completarea cu cele 20 de cerințe). Etapa D a fost implementată ca [ETAPA-D](ETAPA-D.md) (D1 și completarea D2). Ea include și câștigul de anulare prevăzut inițial în E. Tabelul de mai jos este păstrat pentru trasabilitate.

| Etapa | Ce se implementează | Teste și măsurători |
|---|---|---|
| **B** (implementată, [ETAPA-B](ETAPA-B.md)) | `phonolab speakers` (Common Voice TSV, potrivire PCM), unitatea de analiză explicită, raportul de verificare a datasetului (§13), formatul și verificarea negativelor | sintetic cu identități cunoscute (inclusiv aceeași persoană în mai multe înregistrări), potrivire PCM exactă, refuzul identităților inventate, partiții fără scurgeri; pe corpusul real numai dacă primesc metadatele |
| **C** (implementată, [ETAPA-C](ETAPA-C.md)) | grila multirezoluție sincronizată, axa fizică, verificarea ISTFT pe toate rezoluțiile, vederile noi (reasignare, putere relativă), detectorul de traiectorii, regiuni și tranziente, cache-ul | semnale cu traiectorii cunoscute analitic (chirp-uri, sinusoide modulate AM/FM, impulsuri, zgomot în bandă): eroarea frecvenței, a momentelor apariției și dispariției, a pantelor; reconstrucția; determinismul; timpul și memoria pe CPU |
| **D** (implementată, [ETAPA-D](ETAPA-D.md), D1 + D2) | profilurile intra-vorbitor, descompunerea pe efecte, nulul de permutare | date sintetice cu efecte vorbitor și fonem cunoscute și cu interacțiune: recuperarea corectă a tipului fiecărei proprietăți |
| **E** | comparațiile C și D între vorbitori, câștigul de anulare | proprietăți care se anulează prin raport (scalare de vorbitor) recunoscute ca specifice fonemului |
| **F** | profilurile fonemelor (cuantile, multimodalitate, contraexemple), matricea perechilor, actualizarea incrementală | adăugarea de fișiere identică cu recalcularea completă; distribuții bimodale (normal/șoptit) detectate |
| **G** | gramatica relațională, predicatele, obiectivul cel-mai-rău-caz, rafinarea (gradient cu verificare, fără derivate, praguri exacte) | gradient verificat; invarianți plantați în date sintetice regăsiți; date neinformative fără predicat acceptat |
| **H** | CEGIS, REFUTATION, detectoarele de scurgere, suportul minim, selecția stabilă | scurgere plantată (durată, padding, vorbitor) detectată și respinsă; conjuncții necesare regăsite |
| **I** | validarea strictă, `PredicateRule`, `NO_VOICE`, rapoartele cu limitele dovezii | pe corpusul real și pe negativele reale (rulate de dumneavoastră; aici doar sintetic) |
| **J** | compilarea motorului final, export C și fixed-point, streaming cu latențele separate, test LIVE | egalitate cercetare / motor final, eroarea fixed-point; LIVE doar pe hardware-ul dumneavoastră |

---

## 18. Riscuri și limitări cunoscute de la început

- **Explozia combinatorică:** gramatica peste evenimente este mult mai mare decât cea actuală. Screening-ul pe profiluri, prioritizarea rezoluțiilor și bugetele explicite sunt necesare. Exhaustivitatea completă nu este realistă pe M1000M.
- **Detectorul de evenimente** introduce parametri. Sunt aleși prin stabilitate (A), nu prin separare, și sunt înregistrați, dar rămân o sursă de variație de raportat.
- **Ferestrele foarte scurte:** la 0,5 ms (8 eșantioane la 16 kHz) există 5 binuri cu `Δf = 2 kHz`. Sunt utile pentru momentul tranzientelor, nu pentru structura în frecvență. Rezoluția timp-frecvență este limitată fundamental.
- **Segmentarea aliniată automat** (CTC) poate include sunet din fonemele vecine. Coarticularea face ca un invariant „pur” să fie posibil doar pe porțiuni din segment. De aceea cuantificatorii temporali sunt parte din gramatică.
- **Corpusul:** 27 de etichete, 5.022 de segmente și un număr încă necunoscut de persoane reale. Zero erori pe acest corpus dau limite de eroare de ordinul `3/n` per comparație, nu universalitate.
- **Fără negative reale nu poate fi validat nimic** la comparația E. Zgomotele generate arată doar limite, nu absența falsurilor în lumea reală.
- **Este posibil ca pentru unele foneme să nu existe un predicat cu zero erori** în această gramatică, pe aceste date. Rezultatul va fi atunci raportat ca `optimization_inconclusive` sau `rejected` cu motivul exact, nu mascat.

---

## 19. Decizii luate după etapa A

1. Arhitectura: aprobată în direcția generală, cu completările din §20.
2. Metadatele Common Voice: recuperarea `client_id` se investighează în etapa B (`phonolab speakers`).
3. Negativele: importatori pentru corpusuri publice (după verificarea licenței) și pentru înregistrările proprii.
4. Proprietățile necauzale sunt permise în cercetare; motorul final folosește doar informația disponibilă la decizie.
5. Adaptarea la vorbitor nu este aprobată în motorul principal; doar ca experiment separat, ulterior.

Întrebările inițiale (păstrate pentru trasabilitate):

1. **Aprobarea arhitecturii** de mai sus, sau modificările dorite.
2. **Metadatele Common Voice:** aveți fișierele originale (`validated.tsv` / `invalidated.tsv` / `other.tsv` pentru limba corpusului) și clipurile sursă? Păstrează `transcript.csv` coloana `path` sau `source_wav` pentru fiecare segment? Fără ele, analiza rămâne per înregistrare-sursă.
3. **Negativele reale:** aveți înregistrări proprii (tastatură, mouse, foșnet etc.)? Altfel, le puteți descărca dintr-un corpus public cu licență potrivită (de exemplu ESC-50, FSD50K, MUSAN), după verificarea licenței.
4. **Alinierea în cercetare:** se permit proprietăți `centered` (necauzale) în descoperire, cu latență declarată în motorul final? Sau doar proprietăți cauzale de la început?
5. **Varianta `speaker_context`** (adaptare la vorbitor din rostirile anterioare, la rulare): se permite ca variantă separată, raportată distinct, sau se exclude complet?

---

## 20. Completările obligatorii după etapa A (rezumat)

| # | Completarea | Unde |
|---|---|---|
| 1 | Separarea vorbitor / fonem pe toate tipurile de relații; fără eliminarea componentelor vorbitorului; fără presupunerea independenței timbru / microfon / fonem; verificabilă experimental | §9.5, §9.6 |
| 2 | Succesiuni și dependențe temporale între evenimente, timp absolut și normalizat, absența proprietăților, invarianța la tempo verificată | §6.3 |
| 3 | Profiluri pe fonem și pe vorbitor confirmat; familii de relații descoperite automat | §10 |
| 4 | `V` nu este filtru; fiecare `I_ℓ` testat direct pe non-vocal; absența dovezilor ≠ non-vorbire | §0, §8.4 |
| 5 | Fiabilitatea fazei și a frecvenței instantanee; disponibilitate și incertitudine pe descriptor; fără traiectorii inventate | §5.1 |
| 6 | Fiecare conjuncție / disjuncție verificată pe tot corpusul de cercetare pentru erori noi; plafon de complexitate; erori de etichetare / segmentare marcate, nu eliminate | §11.4 |
| 7 | `client_id` din Common Voice; unitatea de analiză explicită; fără prezentarea înregistrărilor ca persoane | §13, etapa B |
| 8 | Corpusuri publice cu licență verificată și înregistrări proprii; negative de descoperire separate de cele de validare | §13.3, etapa B |
| 9 | Necauzal permis în cercetare; latențe, calcul și memorie raportate pentru fiecare proprietate | §14 |
| 10 | Fără adaptare la vorbitor în motorul principal | §9.5, §14 |
| 11 | Limite pe unități independente (fișier, înregistrare-sursă, persoană); multiplicitate; protocol VALIDATION; corpus final nou | §12.2 |
| 12 | Păstrarea tuturor remedierilor 2.6.2, CUDA Maxwell, STFT complexă, verificarea gradientului, cercetarea incrementală, RESUME; fără LPC/MFCC/formanți/rețele neuronale; criterii nerelaxate | §2, §1.1 |

---

## 21. Completarea arhitecturii generale — extinderea spațiului de cercetare (20 de cerințe)

Această secțiune înlocuiește, pentru etapele E–J, planul din §17. Pentru fiecare cerință se arată ce există după etapa D2 (`EVENTS_REVISION = "D2"`, `STAGE_D_REVISION = "D2"`), ce este parțial, ce lipsește, etapa care o implementează, cum se verifică și limitele matematice, fizice sau hardware. „Parțial” înseamnă că reprezentarea permite deja cerința, dar căutarea sau statistica completă vine într-o etapă ulterioară. Rezultatele reale pe TRAIN, înainte și după D2, sunt în [ETAPA-D](ETAPA-D.md) §12.

**Principii comune ale celor 20 de cerințe:**

- Spațiul nu are limite structurale fixe: nici număr de componente, nici distanță între benzi, nici rezoluție unică.
- Limitele de calcul sunt bugete explicite, configurabile și raportate. Prioritizarea folosește doar unitățile *discovery*. O fracție din buget este explorare aleatoare, ca nicio regiune să nu rămână necercetată.
- Registrul (*ledger*) arată ce s-a generat, ce s-a evaluat și ce nu. „Neprioritizat” nu înseamnă „dovedit inutil”.
- Un invariant nu este declarat inexistent pe baza unui spațiu restrâns. Nu se promite un invariant universal fără dovezi.

| # | Cerința | Există (D2) | Parțial | Lipsește | Etapa | Verificare | Limite |
|---|---|---|---|---|---|---|---|
| 1 | Fără `RANKS = 4`: toate componentele măsurabile | `events.py` păstrează *toate* traiectoriile cu ≥ 3 puncte curate (pe corpus, până la 40 la 64 ms). Selectorii `rank` / `crank` / `lrank` nu au rang maxim. Clasele de componente se exprimă prin proprietăți măsurate, nu prin praguri: dominantă (`lrank`), slabă dar fiabilă (SE mic la nivel mic), tranzitorie / locală (`span`), recurentă (`recurrent.json`), care dispare (`toff`, `o_off`). Registrul raportează trăsăturile stocate / eligibile / insuficiente pe familie și rangul maxim stocat și eligibil. | Componentele „care se transformă” (o traiectorie care își schimbă natura) se văd doar prin forma traiectoriei, nu printr-o relație explicită între două traiectorii consecutive. | Legarea traiectoriilor întrerupte (identitate peste goluri lungi) | D2 (făcut); legare: E | `test_every_component_is_measured_without_a_rank_cap`, `test_invariant_between_high_rank_components_is_found_without_a_rank_limit` | Rezoluția: două componente mai apropiate decât lobul principal nu sunt separabile. Ferestrele ≤ 8 ms nu dau componente pe segmente fonetice: o componentă cere ≥ 3 puncte curate. |
| 2 | Traiectorii complete și forma lor | Fiecare punct curat este stocat: cadru, timp, `f`, nivel, fază, SNR (`trajectories`). Pe componentă: f′, f″, A′, A″ cu SE corectate pentru suprapunerea ferestrelor; treimi început / mijloc / sfârșit; fracții de urcare / coborâre / stabil și schimbări de direcție, numărate între ferestre *independente* și numai peste incertitudine; coerența fazei. Regenerare deterministă din PCM + configurație (cheia cache). | Inflexiunile și extremele locale sunt numărate (`fturn`, `Lturn`), dar nu localizate ca evenimente cu timp propriu. Derivatele de ordin > 2 nu sunt calculate. | Derivate superioare, segmentarea traiectoriei în subintervale optime | E (forma completă) | `test_same_median_different_trajectories_are_separated_by_shape_features` | f‴ cere ≥ 4 ferestre independente. La 64 ms și segmente de ~100 ms există 1–2 ferestre independente: derivatele mari sunt nemăsurabile (SE mare), nu zero. |
| 3 | Relații dinamice între componente | Pe cadrele *comune* ale fiecărei perechi: medie / pantă / curbură `log(f_b/f_a)`, medie / pantă `L_b − L_a`, co-modulare `f` și `L` (detrend), lag de nivel, cuplaj de fază, fază relativă armonică. Măsurabile numai cu ≥ 4 ferestre independente și variație peste incertitudine. | `f′_b/f′_a`, `A′_b/A′_a`, diferențele instantanee de curbură și extremele relației sunt calculabile din traiectoriile stocate, dar nu sunt încă trăsături. | Descoperirea automată a relațiilor noi (căutare peste operatori aplicați pe traiectorii, nu pe scalari) | F | `test_pair_relations_use_common_frames_only`, `test_relative_phase_is_distinctive_and_time_shift_invariant` | Corelațiile între ferestre suprapuse sunt corelații de zgomot. Regula cu ferestre independente le elimină, dar reduce acoperirea la ferestrele lungi. |
| 4 | Succesiuni de evenimente | Ordinea apariției / maximului / dispariției pe fiecare pereche (+1 / 0 / −1, unde 0 = neseparabil sub o fereastră), timp absolut și relativ la durată (`per_duration`). Lanțuri de 3 evenimente generate, apoi de 4, 5 … extinse progresiv pornind de la cele mai distinctive. | Evenimentele de tip „transfer de energie între regiuni” și „tranzient înaintea unei structuri” se văd doar indirect (`first_transient_s`, regiunea dominantă). | Evenimente de regiune și de suprafață în lanțuri; ordinea repetată | E (evenimente de suprafață), F (lanțuri mixte) | `test_event_order_is_the_only_distinctive_property`, lanțuri în `test_grammar_respects_units_scales_and_has_no_fixed_span` | Rezoluția temporală = fereastra: la 64 ms ordinea sub ~64 ms este fizic nedecidabilă și raportată 0. |
| 5 | Fără `band_span = 3`; intervale spectrale | Toate perechile de benzi (apropiate și îndepărtate). Componentă versus energia globală (`L − energy`). Dominanța componentei în banda ei (`Lb`). | Benzile rămân treimi de octavă fixe (generice, nu fonetice). | Descoperirea automată a intervalelor spectrale (limite, lățimi, relații) din date | E | `test_grammar_respects_units_scales_and_has_no_fixed_span` (`band19-band0`) | O bandă mai îngustă decât doi lobi principali este nemăsurabilă (nu zero). |
| 6 | Suprafața spectrală completă | Benzile, regiunile (centroid, lățime), tranzientele; descriptorii de suprafață C (pantă, momente, derivate temporale) în tabelul agregat. | Forma fără vârfuri stabile se vede doar prin benzi (`test_spectral_shape_without_peaks_is_seen_by_the_band_family`). | Gradienți temporali / spectrali, derivate mixte, curbură, margini, deplasare, expansiune / compresie, despărțire / unire, relații între regiuni îndepărtate | **E** | teste sintetice cu suprafețe cunoscute (de planificat în E) | Gradienții pe STFT sunt limitați de principiul de incertitudine timp-frecvență. Nu se interpolează informație inexistentă. |
| 7 | Corespondența fizică între rezoluții | `x{A}~{B}`: potrivire prin frecvență (lobul cel mai mare + 2·SE combinat) și suprapunere în timp. Unu-la-unu → `log(f_B/f_A)`, `ΔL`, `Δf′`. Unu-la-mai-multe / mai-multe-la-unu → numărate, nemăsurabile. Relația D1 pe același index de rang a fost eliminată. Numele poartă indexul `crank` la fereastra lungă, etichetat explicit ca atare. | Energia și comportamentul temporal intră doar prin suprapunerea în timp, nu ca criteriu de potrivire. | Potrivirea pe regiuni și suprafețe; criteriu energetic | E | `test_cross_resolution_correspondence_is_physical_not_by_rank` | Identitatea nu este stabilită când lobul scurt acoperă mai multe componente lungi: cazul ambiguu nu este forțat. |
| 8 | Toate rezoluțiile relevante | `MeasureConfig.resolutions_s` acceptă orice listă până la 240 ms; `hop_s` și ferestrele sunt parametri de cercetare (C). Rularea D2 folosește 4–64 ms, hop 1 ms, Blackman-Harris. | Fără analiza de sensibilitate pe alte rezoluții / hop-uri / ferestre pe corpus (costul extracției: ~15 min pe rulare pe 4 CPU). | Căutarea automată a rezoluțiilor utile; combinarea proprietăților rapide și lente | **E** | rulări comparate pe corpus, cu aceeași protocol discovery | Zero-padding nu adaugă informație. Sub ~1 ms nu există structură în frecvență (5 binuri la 0,5 ms). |
| 9 | Faza și informația complexă | Faza la centrul ferestrei per punct. Coerența fazei după eliminarea frecvenței măsurate; cuplajul de fază între componente (incremente); faza relativă armonică ψ = φ_b − h·φ_a, invariantă la deplasare, cu test Rayleigh. Faza absolută nu este folosită. | Relațiile amplitudine–fază și real / imaginar normalizate nu sunt trăsături. | Schimbarea fazei la evenimente; relații complexe normalizate | E | `test_relative_phase_is_distinctive_and_time_shift_invariant`, audit `relative_phase_time_shift_invariant` | ψ are sens numai pentru rapoarte întregi (armonice). Pentru rapoarte neîntregi, faza relativă depinde de originea timpului. |
| 10 | Gramatica matematică extensibilă | `grammar.py`: operatori tipați (`diff`, `logratio`, `reldiff`, `ratio`, `power`, `lin`, `distratio`, `relrate`, `per_duration`, `chain`, `interaction`). Unități, scale (raport / interval / semn / ordine) și domenii verificate: dB nu se înmulțește, nu se împarte, nu intră în logaritm. Coeficienții (`λ`, medianele) sunt potriviți pe discovery. Echivalențele sunt eliminate (canonic + amprentă afină). | Compoziția are adâncime 1 (în afară de lanțuri); `abs`, `min` / `max`, integralele și puterile libere nu sunt generate. | Condiții / inegalități / AND-OR cu praguri optimizate; compoziții adânci; coeficienți prin gradient | **F** (condiții, compoziție), G (gradient) | `test_grammar_respects_units_scales_and_has_no_fixed_span`, `test_only_a_combination_of_two_properties_is_distinctive`, `test_affinely_equivalent_expressions_have_one_fingerprint` | Explozia combinatorică: pentru 40 de componente există zeci de mii de relații pe grup. Bugetul și prioritizarea sunt necesare, iar ce nu s-a evaluat este raportat. |
| 11 | Stabilitatea numerică | Incertitudinea per punct este calibrată empiric (raportul măsurat / model 0,23–0,27 pentru `f` și 1,00–1,18 pentru `L`; s-au ales valorile conservatoare 0,30 și 1,3, parte din cheia cache). Propagarea delta. Numitorul trebuie distins de zero (`|d| > 2·SE`); altfel rândul este NEMĂSURABIL, fără epsilon. Numărul de condiționare este raportat pe rând. Fiabilitatea ≤ 0 face relația NEMĂSURABILĂ. Extremele nu sunt eliminate, ci clasificate: lângă singularitate / în propria incertitudine / asociere ambiguă / extrem real. Evaluarea se face pe valori brute *și* pe ranguri; OUTLIER_DRIVEN / RANK_ONLY rămân în registru cu motivul. | Independența erorilor de intrare este presupusă: erorile a două componente din aceleași cadre pot fi corelate. Pentru benzi, corelații și regiuni incertitudinea nu este propagată (marcat `MEASURABLE_UNCERTAINTY_NOT_PROPAGATED`). | Propagare cu covarianță; sensibilitate prin perturbare pe corpus | F | `test_relation_distinctive_only_through_an_extreme_value_is_flagged`, `test_reliability_marks_relations_drowned_in_measurement_noise`, `test_per_point_uncertainty_calibration_is_conservative`, audit `uncertainty_model_conservative` | Calibrarea este pentru zgomot alb staționar; vocea reală are zgomot colorat și modulații, deci SE poate fi subestimat local. Reziduul fitului pătratic îl acoperă parțial. |
| 12 | Separarea vorbitor / fonem pe toate familiile | Descompunerea D se aplică automat fiecărei familii noi (componente de orice rang, perechi, corespondențe între rezoluții, benzi, relații compuse). Proprietățile comune unității nu sunt eliminate. Colapsul (relație care șterge și diferențele fonetice) nu este recompensat. Înregistrarea ≠ vorbitor confirmat (`confirmed_speaker` refuză fără identități). | Pe corpusul actual unitatea este înregistrarea-sursă (`RECORDING_CONFOUNDED`): vorbitorul, microfonul și sesiunea sunt confundate. | Separarea între persoane confirmate pentru același fonem (cere `client_id`) | D (făcut pe familii), H (persoane confirmate, când există metadatele) | testele D + `test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation` | Fără identități confirmate, „vorbitor” nu poate fi separat de canal. |
| 13 | Exclusivitatea pe fonem | `presence_exclusivity`: prezența proprietății în ținta față de fiecare altă etichetă (dovadă = PRESENT sau ABSENT, nu NEMĂSURABIL), test binomial, BH pe etichetă, pe *toate* candidatele (nu doar cele eligibile pentru descompunere). Deviațiile intra-unitate pe etichetă cu unitățile-contraexemplu (D1). | Condițiile de apariție / dispariție și proprietățile care elimină contradicțiile (R1 AND R2) nu sunt căutate. | Căutarea exclusivității pe compoziții; contraexemple pe segment | **G** | `test_property_specific_to_a_single_rare_class_is_kept` | Clasele rare au puține unități: intervalele sunt largi, iar descompunerea varianței rămâne INSUFFICIENT (onest). |
| 14 | Sunete non-vocale | Formatul și importatorii de negative (B); stările RECOGNIZED / UNKNOWN / AMBIGUOUS / NO_VOICE sunt definite (§8.4). | Negativele nu intră încă în descoperirea D. | Negative în descoperire (H) și în validare (I); NO_VOICE numai cu dovezi suficiente | H, I | sintetic + negative reale rulate de dumneavoastră | Absența dovezilor fonetice ≠ non-vorbire. Fără negative reale nu se poate valida nimic la comparația E. |
| 15 | Corectitudinea protocolului | Împărțirea discovery / held-out se face *prima*. Eligibilitatea (prezent în ≥ `min_units` unități discovery), bugetele, prioritățile, coeficienții și selecția folosesc numai discovery. Relația și intrările sunt comparate pe *aceleași* rânduri, atât în discovery, cât și pe held-out. Acoperirea este raportată per fonem (`coverage_feature_label.csv`) și per unitate (`coverage_unit_kind.json`). LOW_COVERAGE se acordă numai când < 2 etichete au acoperire ≥ 50% (nu printr-un prag global). Exploratoriu (discovery) și held-out sunt raportate separat. Unitățile held-out sunt marcate `COMPROMISED` (văzute în D1). TEST nu este folosit, iar VALIDATION nu este folosit pentru dezvoltare. | — | Validarea pe unități nefolosite: toate cele 97 de unități TRAIN au fost deja folosite. Validarea ulterioară se face o singură dată, pe VALIDATION (sau pe un corpus nou), cu ipotezele înregistrate înainte (etapa I). | D2 (făcut), I (validarea unică) | `test_selection_never_looks_at_held_out_values`, `test_held_out_units_never_influence_discovery` | Cu 97 de unități, held-out are ~33: intervalele sunt largi, iar puterea de confirmare este limitată. |
| 16 | Căutare adaptivă fără explozie combinatorică | Ordinea: proprietăți individuale → relații simple → lanțuri extinse progresiv. Bugete de bootstrap și de relații, explorare aleatoare (10%), eliminarea echivalențelor, reutilizarea proiectorilor (cache pe rânduri), extracție RESUME (SQLite), registru pe familie. | Fără checkpoint *în timpul* analizei: o analiză întreruptă se reia de la capăt, iar extracția se reia din cache. Complexitatea nu este adaptată după rezultat dincolo de lanțuri. | Motorul de căutare incremental cu checkpoint / RESUME, cache adaptiv, explorarea periodică a regiunilor necercetate pe rulări succesive | **F** | registrul + teste de reluare (F) | Exhaustivitatea completă nu este realistă pe CPU sau pe M1000M. |
| 17 | Păstrarea informației originale | STFT complexă multirezoluție regenerabilă exact din PCM + configurație (C, ISTFT verificat). Traiectoriile complete sunt stocate. Descriptorii sunt instrumente, nu înlocuiri; nu există preprocesare ireversibilă obligatorie. Fără LPC / MFCC / formanți / NN. | — | Verificarea, la fiecare etapă, că nicio decizie nu depinde de o reprezentare nereversibilă | E–J (verificare continuă) | auditul de suprafață C (215/215), cheile cache | Stocarea STFT complete pe tot corpusul nu este necesară (se regenerează). |
| 18 | Motorul final | Raportul de latență pe proprietate (C) separă acumularea acustică de calcul. | — | Compilarea: determinist, cauzal, C/C++, fixed-point cu echivalență dovedită, microcontrolere, SIMD, CPU/GPU, fluxuri paralele; fără adaptare obligatorie la vorbitor | **J** | egalitate cercetare / motor, eroarea fixed-point | CUDA (etapa 7) rămâne suspendat. Fără rezultate hardware netestate. |
| 19 | Teste sintetice obligatorii pe familie | `tests/test_stage_d2.py` (22 de teste) și `stage-d-audit` (verificările D2): rang înalt, frecvențe îndepărtate, aceleași mediane / traiectorii diferite, ordinea ca singura proprietate, formă spectrală (parțial, benzi), corespondență între rezoluții, fază relativă, două proprietăți dependente de vorbitor → relație independentă (`lin`), numai combinația, clasă rară, extrem / singularitate, acoperire mică, componente care se încrucișează, niciun invariant. | Suprafața completă și relația distinctivă între rezoluții (dincolo de corespondență) se testează odată cu familiile din E. | Testele familiilor din E–G | fiecare etapă | `pytest tests/test_stage_d2.py`, `phonolab stage-d-audit` | — |
| 20 | Acest document | Secțiunea de față | — | Actualizare la fiecare etapă | toate | — | — |

### 21.1 Planul revizuit al etapelor E–J

| Etapa | Ce se implementează (din cele 20 de cerințe) |
|---|---|
| **E** | Suprafața spectrală completă (6). Intervale spectrale descoperite automat (5). Rezoluții / hop-uri / ferestre suplimentare și analiza de sensibilitate (8). Evenimente de suprafață și de regiune în succesiuni (4). Potrivirea între rezoluții pe regiuni (7). Relații complexe amplitudine–fază (9). Forma completă a traiectoriilor și legarea peste goluri (1, 2). |
| **F** | Motorul de căutare adaptiv cu checkpoint / RESUME și cache adaptiv (16). Condiții, inegalități, AND / OR cu praguri și compoziții adânci (10). Descoperirea automată a relațiilor pe traiectorii (3). Propagarea incertitudinii cu covarianță (11). |
| **G** | Exclusivitatea pe fonem pe compoziții, contraexemple pe segment (13). Obiectivul cel-mai-rău-caz și rafinarea coeficienților prin gradient verificat (10). |
| **H** | CEGIS / infirmare, detectoarele de scurgere. Negative non-vocale în descoperire (14). Separarea pe persoane confirmate, dacă există metadatele (12). |
| **I** | Validarea strictă unică pe unități nefolosite / VALIDATION, cu ipotezele înregistrate înainte (15). NO_VOICE și stările finale cu negative reale (14). |
| **J** | Motorul final (18) cu verificarea păstrării informației (17). |

Fiecare etapă păstrează: remedierile anterioare, compatibilitatea CUDA Maxwell SM 5.0 și criteriile nerelaxate. Etapa 7 CUDA rămâne suspendată.

---

## 22. Completările 21–34 (corecții statistice și de protocol înainte de o nouă rulare completă)

Cerințele 21–34 corectează defecte statistice și matematice găsite în rezultatele D2 înainte de rularea completă. Ele au prioritate față de extinderea spațiului. Ordinea obligatorie (cerința 34) este: documentul → matricea de implementare → defectele din `cancellation.py` / `decompose.py` → acoperirea și protocolul → cele trei căi → evenimentele → limitele structurale → corespondența fizică și traiectoriile → testele sintetice → auditurile → reutilizarea măsurătorilor → rularea pe TRAIN cu comparația față de cele 645 de relații D1. Revizia care le implementează este **D3** (`STAGE_D_REVISION = "D3"`); extracția evenimentelor D2 rămâne neschimbată și este reutilizată.

| # | Cerința | Implementarea D3 (modul) | Stare | Verificare | Rezultat pe TRAIN (ETAPA-D §13) |
|---|---|---|---|---|---|
| 21 | Bootstrap pereche pe unități în `confirm()`, Δ = min(U_intrări) − U_relație, CI, replici valide / invalide, semnificație, corecție multiplă | `inference.paired_unit_bootstrap`: un proiector per replică pentru relație + toate intrările (brute și rang-normale), aceleași rânduri; jackknife pe unități; t unilateral cu SE = max(bootstrap, jackknife). Pentru `min` se folosește IUT (fiecare U_k − U_rel > 0), valid și la intrări aproape identice. BH peste relații. Regula marginală veche rămâne doar diagnostic | **implementat** | `test_stage_d3`: nul (≤ α), efect real, autocorelație, asimetrie, unități dezechilibrate, efecte ~0, min / argmin; audit: 4,8 % respingeri sub nul = 48 / 1 000 de simulări nule (5 scenarii nule × 200: 10, 11, 10, 8, 9; pe scenariu 4,0–5,5 %); corectat în D5 (D4 scria greșit 5,3 %) | 36 de relații D1 promițătoare → 0 confirmate |
| 22 | Niciun CI absent înlocuit cu estimare punctuală | `confirm()` și `decompose.classify()` → `INSUFFICIENT_EVIDENCE`; intrările eșuate nu sunt eliminate | **implementat** | teste de regresie pe ambele funcții | — |
| 23 | Reduceri artificiale ale ponderii unității | `inference.variance_profile` (SS, varianța totală, MSE rezidual, unitate / etichetă ajustate și marginale, intra- / inter-fonem, semnal / rezidual, interacțiune, durată / context). φ = U/(U+P) adimensional. Tipuri: `TRUE_UNIT_REMOVAL`, `ARTIFICIAL_RESIDUAL_INFLATION`, `JOINT_REMOVAL`, `SCALE_ONLY`, `UNDECIDED`. În descoperire: `RESIDUAL_ONLY` | **implementat** | 4 cazuri sintetice (eliminare reală, zgomot, eliminare comună, scară) | 41 `RESIDUAL_ONLY` în descoperire; 3 relații D1 `ARTIFICIAL_RESIDUAL_INFLATION` |
| 24 | Trei căi: NATIVE_STABILITY, CANCELLATION, COMPLEMENTARY | `cancellation.discover` (calea pe relație), `cancellation.select` (o pătrime din locuri pentru calea nativă), `contrasts.paths` / `complementary_cover`. Fără cerința universală gain > 0. Dublurile numerice sunt eliminate. Calea nativă are reestimare reținută (evenimente + agregați) | **implementat** | teste sintetice pe fiecare cale + `test_native_path_lists_identical_features_once_with_their_held_out_class` | nativ 102 (80 LABEL pe reținute); anulare 0 / 40; complementar 277 / 325 perechi |
| 25 | Verificarea lui λ | `inference.lambda_audit`: OLS, Theil–Sen, erori-în-variabile, Deming, fiabilitate, CI bootstrap, jumătăți, fără câte o etichetă, terțile de durată, influența unității, `identifiable`, `attenuation_explains`. Log cu referința explicită 1000 Hz | **implementat** | λ sintetic = 1 atenuat, recuperat prin corecție | λ = 0,497: OLS 0,47 [0,34; 0,62], EIV 0,67 [0,49; 0,91]; nici ½, nici 1 impuse |
| 26 | Stabilitatea numerică | `grammar.evaluate`: domeniu, numitor distins de zero (fără epsilon), condiționare; propagare în cazul cel mai rău când intrările provin din aceeași componentă / aceleași cadre (`dependent_inputs`, `se_independent`) | **implementat** | test cu erori dependente | 536 de relații `UNMEASURABLE` |
| 27 | Acoperire per fonem / unitate / condiție / rezoluție / timp / familie | `coverage.py`: PRESENT / ABSENT / măsurabil / NEMĂSURABIL / EXCLUS; numitorul este populația subsetului; praguri configurabile; `selection_effects` | **implementat** | teste pe numitori | 563 / 617 familii dependente de fonem (497 NEMĂSURABIL, 66 EXCLUS de fereastră); cauza `label_coverage_biased`: 20 / 40, excludere de fereastră + prezența componentelor |
| 28 | Contraste unu-contra-restului și pe perechi, perechi grele, grupuri din date | `contrasts.py`: d intra-unitate standardizat, CI t peste unități, BH, coerența semnului, contraexemple, perechi grele, componente conexe ale perechilor neseparate | **implementat** | test sintetic cu pereche grea | 284 / 288 perechi separate; neseparate {g, m, n}, {l, ɨ} |
| 29 | Identitatea fizică a frecvențelor recurente | `harmonics.py`: rapoarte față de nul permutat (binuri centrate), sită cu ferestre informative și scor Poisson-binomial, p-valoare exactă per segment, test agregat, BH pe foneme, benzi (g / multiplu / corelația cu g), intonația | **parțial**: co-evoluția numai pe perechile cu `fco` | `test_harmonic_structure_is_found_without_imposing_periodicity`, `test_harmonic_sieve_null_does_not_saturate_with_wide_windows` | 13–21 % segmente armonice (nul 5 %); 118–149 Hz = g, 210–236 Hz = multiplu al lui g |
| 30 | Faza: sensibilitate la deplasare, polaritate, ecou, reverberație, zgomot, amplitudine ~0 | `phase_audit.py`; `rph_c` / `rph_s` → `RECORDING_SENSITIVE`, excluse din selecții și căi | **parțial**: întârzierea de grup nu este trăsătură de eveniment (cere reextracție); relațiile complexe → E | audit sintetic + test de polaritate | `rph_angle`: polaritate / ecou / reverberație; `phc` stabil |
| 31 | Protocol: decizii numai pe descoperire, aceleași rânduri, reținute exploratorii, validare ulterioară fără TEST | împărțire înainte de selecție; testabilitatea reținută judecată pe descoperire; cele 33 de unități marcate COMPROMISED | **implementat**; validarea unică: etapa I | testele de protocol + `test_relations_untestable_on_held_out_get_no_slot` | — |
| 32 | Verificarea pe ranguri obligatorie | bootstrap pereche și pe scoruri rang-normale; IUT cere ambele; `RAW_ONLY` / `RANK_ONLY` raportate | **implementat** | test cu relație dominată de extreme | 2 `RAW_ONLY`, 1 `RANK_ONLY` (D1); 2 `RANK_ONLY` (D3) |
| 33 | Căutare adaptivă progresivă | minim pe familie (30 % din buget), explorare aleatoare 10 %, lanțuri extinse progresiv, checkpoint / RESUME pe faze (`--checkpoint`), registru cu prioritatea maximă neevaluată pe familie, controlul selecției multiple | **implementat** | `test_checkpoint_resumes_only_identical_analyses`, `test_every_family_keeps_a_floor_of_the_budget` | RESUME complet în 55 s, ieșiri identice octet cu octet |
| 34 | Ordinea înainte de rularea completă | urmată: document → matrice → defecte → acoperire / protocol → căi → evenimente → limite → traiectorii → teste → audituri → reutilizarea măsurătorilor (extracția D2 refolosită) → rularea TRAIN cu comparația D1 | **implementat** | — | ETAPA-D §13, `docs/rezultate-2.1/etapa-D3/` |

**Ce schimbă D3 în tabelul §21.**

* Cerința 16: checkpoint / RESUME pe fazele analizei este acum implementat (`--checkpoint`). Motorul de
  căutare incremental pe rulări succesive rămâne în etapa F.
* Cerința 11: propagarea pentru intrări dependente (cazul cel mai rău) este implementată. Covarianța
  estimată rămâne în etapa F.
* Cerința 1: rezultatele peste rangul 4 sunt raportate în ETAPA-D §13.9 (16 proprietăți LABEL peste
  rangul 4, față de 9 sub el).
* Cerința 3: relațiile dintre traiectoriile complete sunt măsurate, dar pe corpus niciuna nu ajunge la
  ponderea fonemului 0,06 (maximul punctual este 0,054).

Starea „parțial” la cerințele 29–30 este explicată în tabel.
