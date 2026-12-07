# Stadiul celor 34 de cerințe ale etapei D (registru persistent)

Registrul este verificat direct în codul sursă, nu după numele funcțiilor. O cerință este „integrală” numai dacă:
- funcționalitatea rulează în fluxul `stage-d` (`phonolab/stage_d.py::analyze`);
- rezultatele ei sunt scrise în raport și folosite de pașii următori;
- are teste.

Coloanele cerute (descriere, implementat, parțial, lipsă, fișiere, etapă, modificări, teste, verificare, limite) sunt grupate pe fiecare cerință.

**Starea D3** este cea găsită la commit-ul `3e83fa6`, înainte de revizia D4. **Starea D4** este cea finală, după implementare și verificare. Rezultatele pe TRAIN sunt în `docs/ETAPA-D.md` §14 și în `docs/rezultate-2.1/etapa-D4/`.

Legendă:
- **INTEGRAL** = implementat, integrat în flux, testat;
- **PARȚIAL** = există, dar lipsesc subcerințe ale etapei D;
- **ETAPA X** = aparține justificat unei etape ulterioare (dependența este scrisă explicit).

---

## Verificarea inițială (D3, înainte de modificări)

| # | Cerința | Starea D3 verificată în cod | Ce lipsea pentru etapa D |
|---|---|---|---|
| 1 | Fără limita de 4 componente | `events._components`: orice traiectorie cu ≥ 3 puncte curate; selectorii `rank` / `crank` / `lrank` fără rang maxim. **INTEGRAL** | — (reverificat în D4: niciun `RANKS` și niciun rang maxim în `events.py`, `grammar.py`) |
| 2 | Traiectorii complete | Puncte stocate (cadru, timp, f, L, fază, SNR). Pe componentă: f′, f″, A′, A″ cu SE umflată √(n/n_eff), treimi, fracții de urcare / coborâre / stabil, schimbări de direcție. **PARȚIAL** | extremele / inflexiunile nu sunt localizate în timp; f‴ lipsă; intervalele crescătoare / descrescătoare / stabile nu au durată sau ordine; întreruperile nu sunt trăsături; faza φ(t) și întârzierea de grup nu sunt analizate pe traiectorie; SE prin umflare, nu prin covarianța ferestrelor |
| 3 | Relații dinamice | Pe cadrele comune: `lr`, `lr_s`, `lr_c`, `dL`, `dL_s`, `fco`, `Lco`, `Llag`, `phx`, `rph_*`, ordinile. **PARȚIAL** | diferența instantanee Δf(t); relațiile dintre derivate (f′_b/f′_a); decalajul frecvenței; apropierea / îndepărtarea; minimul distanței și momentul lui; extremele / inflexiunile relației; stabilitatea pe subintervale; relații între ≥ 3 componente; SE ale relațiilor |
| 4 | Succesiuni de evenimente | Ordinea apariției / maximului / dispariției pe perechi; lanțuri extinse o singură dată de la primele 50. **PARȚIAL** | valoarea 0 amesteca „nedecidabil” cu „simultan”; ordinea maximelor / minimelor de frecvență și a schimbărilor de direcție lipsea; ordini mixte (apariția lui a față de maximul lui b) lipseau; suprapunerea, creșterea / descreșterea simultană, repetarea lipseau; lanțurile erau limitate la o extensie |
| 5 | Fără `band_span = 3` | Toate perechile de benzi; componentă vs energie. **INTEGRAL** | — (intervale spectrale descoperite automat: etapa E, cer o reprezentare nouă) |
| 6 | Suprafața spectrală | Toți descriptorii de suprafață C (pantă, gradient, curbură, derivată mixtă, punct șa, flux, momente, entropie, regiuni) sunt în tabelul agregat și intră în descompunere, contraste și căi. **PARȚIAL** | descriptorii agregați nu intrau în gramatica relațiilor (anulare / combinații între rezoluții) și nici în exclusivitate |
| 7 | Corespondența fizică între rezoluții | Potrivire prin frecvență + suprapunere temporală; cazurile ambigue sunt numărate. **PARȚIAL** | energia, panta și incertitudinea nu erau criterii; grupurile unu-la-mai-multe nu aveau proprietăți proprii (conservarea energiei, centrul de frecvență); nu exista scor de potrivire |
| 8 | Toate rezoluțiile | Configurația acceptă orice listă ≤ 240 ms, orice hop și fereastră. Rularea folosește 4–64 ms. **PARȚIAL** | lipsea analiza pe ferestre foarte scurte / lungi, alt hop, altă fereastră și a acoperirii în funcție de durată; regula „≥ 4 ferestre independente” nu avea o alternativă justificată cu covarianța ferestrelor suprapuse |
| 9 | Faza și informația complexă | `phc`, `phx`, `rph_c` / `rph_s` / `rph_R`. **PARȚIAL** | întârzierea de grup (cere timpul reasignat al punctului, care nu era stocat); salturile de fază la evenimente; variația temporală a fazei; relația fază–amplitudine |
| 10 | Gramatica | 11 operatori tipați, unități, domenii, echivalențe. **PARȚIAL** | relațiile componentă–grup; relațiile între rezoluții pentru același descriptor; descriptorii agregați; derivate relative; lanțuri mixte |
| 11 | Stabilitatea numerică | Delta-method pentru componente; numitor distins de zero; condiționare; cazul cel mai rău pentru intrări dependente. **PARȚIAL** | perechile, corespondențele, benzile, regiunile și agregații nu aveau SE: marcate doar global; nu exista inventar pe familie și nici test de perturbare |
| 12 | Separarea vorbitor / fonem | Descompunere aplicată tuturor familiilor; `confirmed_speaker` cu efecte imbricate vorbitor / înregistrare. **PARȚIAL** | nu exista o demonstrație completă a fluxului `confirmed_speaker` (anulare + reținute) pe identități sintetice cunoscute |
| 13 | Exclusivitatea pe fonem | Prezența exclusivă (binomial + BH), deviațiile intra-unitate, contrastele d. **PARȚIAL** | suprapunerea distribuțiilor (AUC, OVL), potențialul de separare al observațiilor, clasa rivală, condițiile de nemăsurabilitate pe fonem |
| 14 | Sunete non-vocale | Formatul și importul de negative (B). **ETAPA H / I** | negativele în descoperire (H) și în validare (I): cer negative reale și motorul CEGIS |
| 15 | Protocolul | Împărțire înainte de selecție, aceleași rânduri, reținute exploratorii. **INTEGRAL** | — |
| 16 | Căutare adaptivă / RESUME | Checkpoint pe faze. **PARȚIAL** | amprenta nu conținea etichetele, metadatele, valorile tabelului agregat și reviziile codului; nicio reluare din interiorul căutării; relațiile neevaluate (74 409) nu puteau fi continuate |
| 17 | Păstrarea informației originale | STFT regenerabilă exact, traiectorii stocate. **INTEGRAL** | — (verificarea continuă E–J) |
| 18 | Motorul final | Raportul de latență. **ETAPA J** | compilarea motorului (J) |
| 19 | Teste sintetice | `test_stage_d.py`, `test_stage_d2.py`, `test_stage_d3.py`, `stage-d-audit`. **PARȚIAL** | teste pentru noile familii, flux complet, checkpoint incompatibil |
| 20 | Documentul | §21–§22. **INTEGRAL** | actualizare D4 |
| 21 | Bootstrap pereche | `inference.paired_unit_bootstrap`, IUT, BH. **INTEGRAL** | reverificat |
| 22 | Fără CI înlocuit | **INTEGRAL** | reverificat |
| 23 | Reduceri artificiale | `variance_profile`, φ. **INTEGRAL** | reverificat |
| 24 | Trei căi | **INTEGRAL** | reverificat |
| 25 | λ | `lambda_audit`. **INTEGRAL** | reverificat |
| 26 | Stabilitate cu erori dependente | cazul cel mai rău. **PARȚIAL** (vezi 11) | covarianța ferestrelor suprapuse; inventarul |
| 27 | Acoperirea | `coverage.py`. **INTEGRAL** | extinsă la familiile noi |
| 28 | Contraste | `contrasts.py`. **INTEGRAL** | suprapunerea distribuțiilor (vezi 13) |
| 29 | Identitatea fizică / armonice | sita calibrată; co-evoluția numai pe `fco`. **PARȚIAL** | co-evoluția din raportul instantaneu; amplitudinile seriei; apariția / dispariția periodicității pe subintervale; recurența aperiodică; intonația |
| 30 | Auditul fazei | deplasare, polaritate, ecou, reverberație pe un semnal. **PARȚIAL** | câștig, canal, zgomot pe mai multe niveluri, amplitudini ~0, componente suprapuse, schimbarea rezoluției, mai multe semnale, întârzierea de grup |
| 31 | Protocolul strict | **INTEGRAL** | — |
| 32 | Verificarea pe ranguri | **INTEGRAL** | — |
| 33 | Căutare progresivă | minim pe familie, explorare, lanțuri. **PARȚIAL** (vezi 16) | registrul persistent și cursorul de reluare |
| 34 | Ordinea | **INTEGRAL** pentru D3 | se aplică din nou în D4 |

---

## Starea finală (D4)

Completată după implementare, teste și rularea pe TRAIN; vezi secțiunile de mai jos.
