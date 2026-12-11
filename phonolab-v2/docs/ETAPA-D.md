# Etapa D: ce au în comun fonemele aceleiași unități și ce se schimbă sistematic între ele

Versiunea rămâne **2.6.2** (compatibilitate RESUME). Etapa D separă matematic sursele de variație
(unitate, fonem, durată, poziție, context, interacțiune unitate × fonem) pe proprietățile spectrale ale
evenimentelor individuale. **Nu** este un clasificator, nu face descoperirea finală și nu optimizează
predicate. Nimic din acest document nu este un invariant acceptat.

Nu se folosesc LPC, MFCC, formanți prestabiliți, rețele neuronale, clasificatori comuni sau trăsături
fonetice codificate manual. FFT/STFT complex, reconstrucția, RESUME, independența INTERNAL și
compatibilitatea CUDA SM 5.0 din etapele B/C rămân neschimbate (etapa D nu modifică niciun cod de
măsurare). Etapa 7 CUDA rămâne suspendată. TEST nu a fost folosit; VALIDATION nu a fost folosit deloc.

## Rezumat

> **Revizia D4 (finalizarea cerințelor parțiale)** este în §14, iar starea pe cerință în
> [`STADIU-CERINTE-34.md`](STADIU-CERINTE-34.md).
>
> * 78 498 de trăsături de eveniment (D3: 38 718) în 101 familii eligibile (D3: 40).
> * Relațiile de anulare confirmate rămân 0.
> * 2 relații native noi (diferența pantei energiei între 32 și 64 ms) trec BH pe unitățile reținute compromise.
> * Ordinile de apariție sunt aproape toate nedecidabile pe vorbire: în D3, 85 % din valori erau „0”.
> * Pantele sunt fizic nemăsurabile pentru 70–95 % din componente la 16–64 ms; nicio pantă nu este măsurată sub limită.
> * 0 erori standard subestimate.
> * Suita: 542 trecute. Auditul: 115 / 115.
>
> **Revizia D3 (cerințele 21–34)**, cu rezultatele noi pe TRAIN, este în §12–§13.
>
> * Din cele 36 de relații promițătoare din D1, sub bootstrap-ul pereche nu supraviețuiește **niciuna**.
> * Rerularea D3 (80 799 de relații generate, 6 390 evaluate, fără limitele de 4 componente / 3 benzi)
>   nu confirmă nicio relație de anulare.
> * 102 proprietăți native au efect mic al înregistrării; 80 dintre ele rămân LABEL pe unitățile reținute
>   compromise.
> * 284 din 288 de perechi de foneme sunt separabile.
> * Structura armonică este găsită fără f0 impus.
>
> Secțiunile 1–11 descriu D1 și rămân valabile ca istoric.

* **Corpus real, numai TRAIN**: 3170 segmente, 97 unități = 97 înregistrări (`unverified`), 27 de foneme;
  9–22 foneme pe unitate (mediana 17); 1578 din 2619 celule unitate × fonem au cel puțin un segment
  și 852 au cel puțin două. Nivelul dovezilor: `RECORDING_CONFOUNDED`, `inference_status = UNVERIFIED`.
  Un efect al „unității” înseamnă vorbitor + microfon + canal + sesiune, **nu** timbru.
* **Evenimente**: 1485 de proprietăți pe segment (1470 candidate, 15 numai control al dovezilor).
  Numai 182 sunt PRESENT în ≥ 50 % din rânduri; 894 nu ajung la 12 unități (`INSUFFICIENT`). Selectorul
  strict `rank1` este rar PRESENT (≤ 0,36 din rânduri chiar în context la 64 ms), deci aproape toate
  frecvențele de componente utilizabile sunt `crank` (exploratorii).
* **Descompunere** (182 proprietăți de eveniment acoperite): 122 `UNIT_AND_LABEL`, 11 `LABEL`,
  27 `BOUNDED_SMALL`, 21 `UNRESOLVED`, 1 `DURATION_OR_CONTEXT`, **0 `UNIT`**. Pe descriptorii agregați C
  (581 acoperiți): 208 `UNIT_AND_LABEL`, 94 `LABEL`, 18 `UNIT`, 203 `UNRESOLVED`, 45 `BOUNDED_SMALL`,
  13 `DURATION_OR_CONTEXT`. Condiția este `NON_IDENTIFIABLE` peste tot (câmp gol în corpus).
* **Anulare**: 645 de relații pe 64 de unități de descoperire. 452 sunt `COLLAPSE` (șterg și fonemul),
  96 `NO_REDUCTION`, 23 `OUTLIER_DRIVEN`, 4 `RANK_ONLY` (reducere numai pe ranguri, neselectate), 70 candidate. Primele 40 au fost reevaluate pe 33 de unități
  reținute: 36 reduc punctual efectul unității și păstrează fonemul, dar reducerea **nu se separă de
  incertitudine** (`REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY`); 4 sunt `NOT_CONFIRMED`; **niciuna** nu
  atinge `REDUCES_UNIT_EFFECT_HELD_OUT`. Pe date sintetice, aceeași procedură recuperează toate relațiile
  cunoscute (secțiunea 7).
* **Defect de metodă găsit pe corpus și remediat**: rapoartele de diferențe `(f3−f2)/(f2−f1)` aveau, pe
  unitățile de descoperire, ponderea fonemului 0,85, produsă de o singură valoare extremă (scor z robust
  25) într-un fonem rar. Unitățile reținute le-au respins (pondere 0,00), dar ocupau locuri în clasament.
  Acum fiecare scor de descoperire se calculează și pe ranguri (scoruri normale Blom). O relație care
  reduce efectul doar pe valori brute este `OUTLIER_DRIVEN` și nu este selectată (test de regresie
  `test_outlier_driven_relation_is_not_a_candidate`).
* **Teste**: 20 de teste ale etapei D. Auditul matematic: 64/64 verificări pe 5 semințe, cu erorile de
  estimare raportate. Suita completă: 451 trecute, 3 omise.


## 1. Cele două moduri ale unității și nivelul dovezilor

| mod | unitatea | ce rămâne confundat | nivelul dovezilor raportat |
|---|---|---|---|
| `source_recording` | înregistrarea sursă | vorbitor, microfon, canal, sesiune | `RECORDING_CONFOUNDED`; un efect al „unității” **nu** este timbru |
| `confirmed_speaker` | persoana / contul contribuitorului (`source_client_id`, sau unitatea dacă tipul ei este confirmat) | nimic în plus dacă un vorbitor are ≥ 2 înregistrări | `SPEAKER_ACROSS_RECORDINGS`; `SPEAKER_SINGLE_RECORDING` dacă fiecare vorbitor are o singură înregistrare; `NONE` + `NO_CONFIRMED_IDENTITY` fără identități |

Corpusul real nu are identități confirmate (`speaker_unit_kind = unverified`, `source_client_id` gol),
deci pe el rulează numai `source_recording`, cu `inference_status = UNVERIFIED`. Modul
`confirmed_speaker` este implementat complet (vorbitor cu înregistrări imbricate, componente de varianță)
și verificat pe date sintetice cu canal cunoscut; pe corpus raportează explicit `NO_CONFIRMED_IDENTITY`
și se oprește, fără să cadă tacit pe alt mod. Lipsa identificatorilor reali nu a blocat implementarea.

## 2. Evenimentele individuale (`phonolab/events.py`)

Analiza nu se limitează la cei 921 de descriptori agregați din C. Pentru fiecare segment, fiecare mod
(`internal`, `isolated`, `context`) și fiecare rezoluție (4, 8, 16, 32, 64 ms), din aceleași analize STFT
complexe ca în C:

* **componente**: punctele curate ale fiecărei traiectorii din cadrele intervalului (curat = fără niciun
  semnal de alarmă, iar verificarea de amestec a putut rula). Per componentă: frecvența mediană și
  eroarea ei standard, nivelul median, panta și curbura frecvenței și ale nivelului (pe cea mai lungă
  secvență consecutivă curată; pantă ≥ 3 puncte, curbură ≥ 5), timpul primului / ultimului punct curat
  și al maximului de nivel (relativ la începutul intervalului), numărul de puncte și secvența maximă;
* **grupuri de vârfuri**: toate vârfurile candidate (curate sau marcate), grupate în frecvență (golul >
  o jumătate de lob principal desparte grupurile). Un grup marcat înseamnă **dovadă lipsă**, nu absență;
* **benzi**: energia benzilor de o treime de octavă (generice, nu specifice unui fonem) relativ la
  energia intervalului; `UNMEASURABLE` când banda este mai îngustă decât 2 loburi sau sub prag;
* **tranzienți**, **regiuni** de energie distribuită, scalari de dovezi (cadre, fracțiunea vie,
  fracțiunea vârfurilor marcate, `complete`).

Proprietățile numite (`segment_features`, 1485 pe segment) au stările PRESENT / ABSENT / UNMEASURABLE:

* selectorul strict `rankk` (a k-a componentă în frecvență) este PRESENT numai dacă **niciun** grup
  îndoielnic (marcat sau neexplicat de o componentă la un lob) nu se află sub `f_k + lob`: ordinul este
  atunci cert. Este ABSENT numai dacă segmentul este complet curat și are mai puțin de k componente;
* selectorul `crankk` (a k-a componentă curată) este **exploratoriu**: o componentă inferioară ascunsă
  l-ar deplasa;
* absența unei măsurători nu înseamnă absența proprietății; un vârf lipsă nu dovedește că componenta nu
  există.

Cache: `EventCache` (SQLite), cheia = identitatea acustică (hash PCM, rata, lungime, canale, canalul
folosit, revizia măsurării, `EVENTS_REVISION = D1`, configurația completă, intervalul, modul).
Metadatele nu intră niciodată în cheie. Analiza contextului se face o singură dată pe sursă.

## 3. Profiluri robuste incrementale (`phonolab/profiles.py`)

`RobustProfile` păstrează valorile exacte (nu momente aproximative), deci `merge` și actualizarea
incrementală dau exact același rezultat ca prelucrarea dintr-o dată (testat). Rezumatul: mediana,
cuantilele 1–99 %, IQR, MAD, extremele cu identificatorii segmentelor, intervalul robust 5–95 %,
numărul de moduri (KDE, ≥ 10 % masă pe mod), coeficientul de bimodalitate, incertitudinea de măsurare
(eroarea standard mediană a frecvenței), IC 95 % bootstrap al medianei, ocurența
`PRESENT / (PRESENT + ABSENT)` și acoperirea `(PRESENT + ABSENT) / observații`. UNMEASURABLE nu este
niciodată numărat ca absență.

`ProfileStore` ține celulele (unitate, fonem, proprietate), fără să presupună că o unitate are toate
fonemele. `shared_and_specific` compară, într-o unitate, dispersia medianelor pe foneme cu dispersia
din interiorul fonemelor (descriptiv: segmentele unei unități nu sunt independente).

`recurrent_frequencies`: pe o grilă logaritmică (1/24 octavă), fiecare segment este PRESENT dacă un
grup cu cadre curate se află la un lob, ABSENT dacă segmentul este viu și nu există niciun grup acolo,
UNMEASURABLE altfel. O frecvență recurentă este un maxim local al ocurenței (≥ 0,5 pe ≥ 5 segmente cu
dovezi), cu ocurența și frecvența mediană pe fiecare fonem și fonemele în care este comună.

## 4. Descompunerea efectelor (`phonolab/decompose.py`)

Model liniar cu efecte fixe pe rândurile PRESENT ale unei proprietăți:
`y = unitate + fonem + condiție + durată + poziție + vecin anterior + vecin următor + eroare`
(vecinii rari, < 5 apariții, sunt grupați; nivelul acustic **nu** este covariabilă, ar putea absorbi
informație fonetică). Pentru date incomplete și dezechilibrate:

* **SS unică de tip II** pentru fiecare bloc (modelul complet minus blocul), cu gradele de libertate
  efective din **rangul** bazei (SVD-echivalent; bazele ortonormale sunt calculate din matricea Gram
  normalizată, cu o a doua trecere care restabilește ortonormalitatea; diferența față de SVD < 1e-14);
* **identificabilitate** din creșterea rangului: `IDENTIFIABLE`, `PARTIAL` (o parte din niveluri este
  confundată cu alte blocuri) sau `NON_IDENTIFIABLE` (de ex. o condiție constantă, sau unitatea și
  fonemul confundate când fiecare unitate are un singur fonem); un efect neidentificabil este raportat
  separat și nu este estimat;
* ponderea **ω²** corectată de deplasare: `max(SS − df·MSE, 0) / (SS_total + MSE)`;
* **interacțiunea** unitate × fonem din celulele replicate (modelul cu celule unitate×fonem);
* `label_marginal` (fonemul fără durată/context) și `unit_marginal` (unitatea numai după fonem: include
  efectele unității mediate de durată, de exemplu viteza de vorbire); `unit_total` = maximul celor două;
* în modul `confirmed_speaker`: vorbitorul este testat față de pătratul mediu al înregistrărilor din
  vorbitor (design imbricat), iar **componentele de varianță** vorbitor / înregistrare sunt estimate cu
  coeficienții ANOVA pentru date dezechilibrate (Searle, Casella & McCulloch 1992). Cu puține
  înregistrări pe vorbitor, ω² cu efecte fixe al înregistrării vede numai jumătatea din interiorul
  vorbitorului a varianței canalului; `component_share` estimează tot nivelul înregistrării;
* intervale **bootstrap pe unități** (unitățile reeșantionate cu reetichetarea duplicatelor) pentru
  ponderile unității, fonemului, înregistrării, `unit_marginal`, `unit_total`;
* **testul intra-unitate al fonemului**: metoda C3 `neighbour_effect` (efecte fixe ale unității, Wald
  CR1, wild cluster bootstrap restricționat cu ponderi Webb, IC bootstrap al efectului pe unități),
  covariabile durată și poziție; Benjamini–Hochberg peste toate proprietățile unei familii.

Clasele (exploratorii, prag de efect 0,06 fixat dinainte): `INSUFFICIENT`, `DURATION_OR_CONTEXT`
(fonemul are efect marginal, dar dispare după durată/context, care au efect), `UNIT`, `LABEL`,
`UNIT_AND_LABEL`, `BOUNDED_SMALL` (niciun bloc peste prag), `UNRESOLVED` (intervale prea largi, sau
unitate neidentificabilă), plus `LOW_COVERAGE` (PRESENT în < 50 % din rânduri: clasa exploratorie este
păstrată separat, dar proprietatea nu este niciodată declarată comună/stabilă). Lipsa semnificației nu
este dovada eliminării efectului unității: o proprietate este `UNIT`-liberă numai dacă limita superioară
a intervalului ponderii unității este sub prag. O frecvență nu este numită timbru doar pentru că apare
în mai multe foneme.

Indicatorii de fiabilitate, acoperire, disponibilitate și umplere (`coverage`, `alive`, `excluded`,
`unresolved`, `padding`, `eligible`, `track_count_change`, `components`, `frames`) sunt **numai
control al dovezilor**: nu sunt descompuși ca proprietăți candidate.

## 5. Mecanismele de anulare (`phonolab/cancellation.py`)

Relații generate automat, numai între mărimi de același tip (Hz cu Hz, dB cu dB, s cu s), în același mod,
rezoluție și selector:

* frecvențe: `log(f_b/f_a)`, `f_b − f_a`, `(f_b − f_a)/(f_b + f_a)`, `(f_c − f_b)/(f_b − f_a)`, relația de
  putere `log f_b − λ log f_a` (λ estimat **numai pe unitățile de descoperire**: panta efectelor
  unităților lui `log f_b` pe cele ale lui `log f_a`);
* niveluri: `L_b − L_a` (un factor de intensitate comun se anulează); pante/curburi de nivel;
* pante/curburi de frecvență relative: `fs_b/f_b − fs_a/f_a`;
* timpi (maxim, început, sfârșit): `t_b − t_a` și `(t_b − t_a)/durată` (stabilă dacă viteza scalează toți
  timpii);
* benzi apropiate: `band_l − band_j` (|l − j| ≤ 3);
* multirezoluție: aceeași proprietate a aceleiași componente la două rezoluții adiacente.

Proprietățile de intrare nu sunt eliminate: o frecvență dominată de unitate poate participa la o
relație care îi anulează efectul. Pentru fiecare relație se calculează atât **reducerea efectului
unității** (`gain = min(U_intrări) − U_relație`, pe `unit_total`) cât și **păstrarea diferențelor dintre
foneme** (`retention = P_relație / max(P_intrări)`). O relație cu ponderea fonemului sub 0,06 este
`COLLAPSE` (o formulă aproape constantă care șterge și diferențele fonetice): nu este un rezultat. O
relație constantă este `CONSTANT`.

Protocol împotriva selecției: unitățile TRAIN sunt împărțite o singură dată, determinist (hash SHA-256 al
identificatorului), în **descoperire** (~2/3) și **reținute** (~1/3). Generarea, λ și clasamentul se fac
numai pe descoperire (testat: modificarea datelor unităților reținute nu schimbă nimic din descoperire).
Primele relații sunt reestimate pe unitățile reținute, cu intrările pe **exact aceleași rânduri**,
intervale bootstrap pe unități și testul intra-unitate cu BH. `REDUCES_UNIT_EFFECT_HELD_OUT` cere ca
limita superioară a ponderii unității relației să fie sub limita inferioară a fiecărei intrări (bootstrap
separate: regulă conservatoare de nesuprapunere), testul fonemului să treacă BH și limita lui inferioară
să atingă 0,06. Altfel: `REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY`, `COLLAPSE_HELD_OUT`, `NOT_CONFIRMED`.
VALIDATION nu este folosit.

## 6. Teste sintetice cu efecte cunoscute și auditul matematic

`tests/test_stage_d.py` (20 de teste) și `python -m phonolab stage-d-audit` acoperă toate cazurile cerute:

| caz cerut | test / verificare |
|---|---|
| proprietate numai a vorbitorului / numai a fonemului | clasa `UNIT` / `LABEL`, eroarea ω² față de ponderea realizată |
| proprietate comună tuturor fonemelor | clasa `UNIT` + o frecvență recurentă comună în toate fonemele, cele specifice nu |
| proprietate de microfon / canal | `confirmed_speaker`: componenta înregistrării ≈ ponderea canalului, vorbitorul ≈ 0; `source_recording`: clasa `UNIT` cu „confounded” |
| raport de două frecvențe dependente de vorbitor, independent de vorbitor | `log(f2/f1)` și `(f2−f1)/(f2+f1)` `REDUCES_UNIT_EFFECT_HELD_OUT`; λ al relației de putere recuperat |
| două amplitudini dependente de intensitate | `L2 − L1` `REDUCES_UNIT_EFFECT_HELD_OUT` |
| traiectorii temporale stabile la schimbarea vitezei | `(t2 − t1)/durată` redusă; `t2 − t1` `NO_REDUCTION` |
| dependență de vorbitor și fonem | `UNIT_AND_LABEL`; interacțiunea estimată din celule replicate |
| formulă constantă | `CONSTANT`; raport fără diferențe fonetice → `COLLAPSE` |
| efecte neseparabile (date insuficiente) | `INSUFFICIENT` (< 12 unități); unitate ≡ fonem → `NON_IDENTIFIABLE` |
| măsurători lipsă sistematic | `coverage_biased`, `missing_labels` |
| proprietate aparent distinctivă dată de durată / context | `DURATION_OR_CONTEXT`; efectul vecinului următor în blocul `next` |
| profiluri | incremental = în bloc; trei stări; două moduri detectate |
| semnal | evenimente pe sinusoide scalate pe „vorbitor”: frecvențe recuperate, raport constant |
| orchestrator | TRAIN numai (VAL/TEST refuzate), raport scris, `NO_CONFIRMED_IDENTITY` |


## 7. Auditul matematic (`stage-d-audit`, 5 semințe, `docs/rezultate-2.1/etapa-D/stage-d-audit.json`)

64/64 verificări trecute (clase, recuperarea relațiilor, structuri neidentificabile). Erorile de estimare
sunt calculate ca pondere estimată minus ponderea realizată a componentei generate:

| efect | eroare medie | eroare absolută medie | eroare absolută maximă |
|---|---|---|---|
| numai vorbitor: unitate | −0,019 | 0,038 | 0,068 |
| numai vorbitor: fonem (adevărat 0) | 0,000 | 0,000 | 0,001 |
| numai fonem: fonem | −0,045 | 0,045 | 0,087 |
| numai fonem: unitate (adevărat 0) | 0,001 | 0,001 | 0,004 |
| vorbitor + fonem: unitate / fonem | −0,009 / −0,025 | 0,022 / 0,025 | 0,040 / 0,053 |
| zgomot: unitate / fonem (adevărat 0) | 0,005 / 0,001 | 0,005 / 0,001 | 0,019 / 0,005 |
| interacțiune unitate × fonem | −0,052 | 0,052 | 0,075 |
| canal (2 înregistrări/vorbitor): componenta înregistrării | −0,025 | 0,111 | 0,229 |
| canal: componenta vorbitorului (adevărat 0) | 0,057 | 0,057 | 0,208 |
| vorbitor: componenta vorbitorului / înregistrării (adevărat 0) | 0,008 / 0,001 | 0,018 / 0,001 | 0,035 / 0,002 |
| exponentul λ al relației de putere (adevărat 0,5) | −0,001 | 0,002 | 0,004 |

ω² este ușor conservator pentru fonem și interacțiune (−0,03…−0,05). Componentele canal / vorbitor cu
numai 40 de vorbitori × 2 înregistrări au eroare individuală până la 0,23: un singur set de date cu două
înregistrări pe vorbitor nu separă precis canalul de vorbitor. Relațiile cunoscute (`log(f2/f1)`,
`L2 − L1`, `(t2 − t1)/durată`) au fost recuperate pe unitățile reținute la toate cele 5 semințe; `t2 − t1`
nu a fost niciodată o reducere; formula exactă a fost `CONSTANT`, iar raportul fără diferențe fonetice a
fost `COLLAPSE` la toate semințele.

## 8. Rezultate pe corpusul real (TRAIN; exploratorii, UNVERIFIED)

Toate fișierele sunt în `docs/rezultate-2.1/etapa-D/`: `summary.json`, `features_events.csv`,
`features_aggregated.csv` (o linie pe proprietate: clasă, ponderi, intervale, test intra-unitate, BH,
diagnoza pe ranguri), `coverage_unit_label.csv` (matricea unitate × fonem), `coverage_feature_label.csv`
(PRESENT / ABSENT / UNMEASURABLE pe fonem pentru fiecare proprietate), `unit_profiles.json.gz`,
`recurrent.json.gz`, `labels.json`, `modes.json`, `cancellation_discovery.csv`,
`cancellation_held_out.json` și `cancellation_held_out_v1_fara_ranguri.json` (rularea dinaintea
remedierii valorilor extreme).

### 8.1 Acoperire

* Fonemele: e 351, a 297, t 242, r 238, s 215, n 200, i 192, u 178, m 141, l 135, k 132, o 126, ə 108,
  p 104, d 102, tʃ 79, v 58, f 48, b 46, ts 46, ʃ 38, ɨ 33, z 27, g 12, ʒ 11, dʒ 9, h 2 segmente. Unități pe
  fonem: de la 97 (e) la 2 (h). Nicio unitate nu are toate fonemele; analizele nu presupun asta.
* Proprietățile de eveniment PRESENT în mediană: internal 0,08 %, context 0,16 %, isolated 0,35 % din
  rânduri (pe toate cele 490 de proprietăți comune celor trei moduri). Motivul: ferestrele scurte
  (4–8 ms) au loburi de 500–1000 Hz, iar benzile mai înguste decât 2 loburi sunt `UNMEASURABLE`. În
  plus, selectorul strict cere absența oricărui vârf îndoielnic dedesubt. Lipsa măsurătorii nu este
  tratată ca absență.
* `crank1:f` este PRESENT în 0,99 (context, 64 ms), 0,80 (context, 32 ms), 0,65 (isolated, 32 ms),
  0,32 (internal, 32 ms) din rânduri.

### 8.2 Proprietăți comune în înregistrare vs proprietăți care diferențiază fonemele

Într-o unitate, o proprietate este „comună” (descriptiv) dacă dispersia medianelor pe foneme nu
depășește dispersia din interiorul fonemelor (separare ≤ 1). Condiții: ≥ 3 foneme cu valori și ocurență
≥ 0,5 în cel puțin jumătate din fonemele cu dovezi. Este „diferențiatoare” dacă separarea ≥ 2. Pe cele
97 de unități (numai proprietăți acoperite ≥ 50 %), mediana este 49 de proprietăți comune și 55
diferențiatoare pe unitate.

* Cele mai frecvent „comune”: `context:res64/res32/res16:region_bandwidth_hz` (în 54 / 41 / 31 de unități)
  și pantele componentelor la 64 ms (`crank3:Ls`, `crank4:Ls`, `crank4:fs`, `crank1:fs`, `crank1:fc`).
  **Contraexemplu important**: o separare mică nu dovedește o proprietate comună. Lățimea regiunii este
  cuantizată (puține valori distincte, deci MAD-ul medianelor pe foneme este 0), iar pantele sunt
  zgomotoase (dispersie mare în interiorul fonemelor). „Comun” înseamnă aici numai că nu s-a văzut o
  diferență între foneme, nu că proprietatea este a vorbitorului.
* Cele mai frecvent diferențiatoare: centroidul regiunii dominante (`region_centroid_hz`, toate modurile,
  16–64 ms; în 22–31 de unități) și benzile de 1/3 octavă din jurul a 3–5 kHz (`band19_db`).

### 8.3 Frecvențe recurente

Frecvențele recurente comune în ≥ 75 % din fonemele unei unități (≥ 3 foneme cu dovezi) apar la:
internal 64 ms în 81 de unități (mediana 9 recurente pe unitate; cele mai frecvente benzi de 1/6 octavă
sunt 210–236 Hz în 35 de unități, 118–132 Hz în 34, 132–149 Hz în 30); context 4 ms în 68 de unități
(2,1–2,7 kHz în 29); internal 32 ms în 48 de unități (236–297 Hz). La 4–8 ms lobul are 500–1000 Hz, deci
acolo „frecvența recurentă” este o regiune largă de energie, nu o componentă. Isolated 64 ms nu dă
nicio frecvență recurentă comună (prea puține cadre). **Nicio frecvență recurentă nu este numită timbru**:
în modul `source_recording` ea poate veni la fel de bine din vorbitor, din canal sau din sesiune. Unele
dintre aceste benzi joase pot fi componente ale vocii periodice. Etapa D nu le interpretează.

### 8.4 Separarea efectelor

* Proprietăți de eveniment acoperite (182): mediana ponderii unității 0,168, a fonemului 0,178,
  maximul fonemului 0,385 (`internal:res64:band18_db`). Testul intra-unitate al fonemului trece BH la 251
  din 530 de proprietăți testate. Nicio proprietate de eveniment acoperită nu este numai a unității.
* Descriptori agregați acoperiți (581): mediana unității 0,085, a fonemului 0,085, maximul fonemului
  0,416 (`internal:res64:spectral_slope_db_per_octave`); 614 din 702 teste intra-unitate trec BH. Cele 18
  `UNIT` sunt în principal curbura spectrală la 4–8 ms (unitate 0,29–0,42, fonem ≤ 0,011) și
  `region_change_per_ms` la 4 ms. Și acestea sunt efecte de înregistrare, nu timbru.
* Interacțiunea unitate × fonem din celulele replicate: mediana 0,055 (evenimente) și 0,060 (agregați),
  86 și 292 de proprietăți peste 0,06. Valoarea maximă (0,85, `internal:res64:energy_db`) vine dintr-un
  nivel absolut dependent de amplificare, pe celule cu 1–2 segmente. Poate fi un artefact de celule mici
  și este de verificat, nu un rezultat.
* `DURATION_OR_CONTEXT`: `context:res64:crank2:toff` (fonem marginal 0,062, durată 0,40) și 13
  descriptori agregați (`tracks`, `clean_track_duration_ms`, `track_interruptions` la 32–64 ms). Diferența
  lor aparent fonetică vine din durată.
* Robustețe: ponderile pe ranguri diferă cu > 0,1 de cele brute la 1 proprietate de eveniment
  (`internal:res64:energy_db`) și la 18 descriptori agregați (`flatness`, `kurtosis`,
  `region_energy_fraction`). La acestea cozile influențează ω².
* Neidentificabil: condiția (constantă). Unitatea și fonemul sunt identificabile peste tot.

### 8.5 Rezultate pe fiecare fonem (`labels.json`)

Pentru fiecare fonem, deviația standardizată intra-unitate (mediana fonemului minus mediana celorlalte
segmente ale unității, împărțită la MAD-ul lor), apoi testul semnului peste unități cu BH. Exemple (numai
direcții măsurate, nu trăsături impuse): `t`, `k`, `p` au energie mai mică decât restul unității (deviație
mediană −2,4…−2,9, același semn în 97–100 % din unități). `s`, `tʃ`, `ts`, `ʃ` au centroidul regiunii
dominante mult mai sus (deviație 12–17, 74–96 % din unități). `a` are centroidul regiunii mai sus (2,1;
95 %). `i`, `u`, `o`, `n`, `m`, `d`, `b` au benzi medii/înalte mai joase. Unitățile contraexemplu (semn opus)
sunt listate pentru fiecare proprietate. `h` (2 segmente) nu poate fi testat; `g`, `ʒ`, `dʒ` au 9–12
unități.

### 8.6 Internal vs isolated vs context (`modes.json`)

Pe cele 174 de proprietăți estimate în toate cele trei moduri, mediana ponderii fonemului este 0,054
(internal), 0,018 (isolated) și 0,018 (context), iar a unității 0,057 / 0,069 / 0,046. Corelația Spearman
mediană a valorilor între moduri este 0,94 (internal|isolated) și 0,55–0,57 (cu context). Contextul
schimbă mult valorile, deoarece ferestrele lungi văd vecinii. Tabelele de clase încrucișate sunt în
`modes.json`. La 64 ms, internal și isolated dau rezultate aproape identice (aceleași cadre interioare
pe segmentele suficient de lungi).

### 8.7 Descriptori agregați vs evenimente individuale

Proprietățile de eveniment acoperite au ponderi medii mai mari ale fonemului (0,178 vs 0,085), dar și
ale unității (0,168 vs 0,085). Setul acoperit este mult mai mic (182 vs 581). Cele mai bune proprietăți
de fonem sunt similare în ambele familii (energia benzilor înalte și panta spectrală la 32–64 ms, internal).
Evenimentele nu au produs nicio proprietate `UNIT` pură; agregații au produs 18.

### 8.8 Relațiile de anulare (TRAIN: 64 de unități de descoperire / 33 reținute)

| familie | relații | COLLAPSE | NO_REDUCTION | OUTLIER_DRIVEN | RANK_ONLY | CANDIDATE |
|---|---|---|---|---|---|---|
| raport de energie între benzi | 198 | 50 | 94 | 7 | 0 | 47 |
| frecvențe (raport, diferență, putere) | 124 | 97 | 1 | 9 | 2 | 15 |
| amplitudini | 31 | 20 | 0 | 1 | 2 | 8 |
| distanțe între frecvențe | 20 | 16 | 0 | 4 | 0 | 0 |
| temporale (inclusiv /durată) | 186 | 186 | 0 | 0 | 0 | 0 |
| pante / curburi | 64 | 61 | 1 | 2 | 0 | 0 |
| multirezoluție | 22 | 22 | 0 | 0 | 0 | 0 |

Pe unitățile reținute, cele 40 de relații selectate (36 `REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY`, 4
`NOT_CONFIRMED`) sunt în principal diferențe de energie între benzi vecine la 32–64 ms (de ex.
`internal:res64:band15-band12`). Exemplu: ponderea unității 0,098 [0,042; 0,143] față de intrări
[0,035; 0,186] și [0,067; 0,21], ponderea fonemului 0,338, efect intra-unitate [0,42; 0,55]. Reducerea
punctuală există, dar intervalele se suprapun. Se adaugă relații de putere între frecvențe `crank` (de ex.
`isolated:res32:crank:log f3 − λ log f1`: unitate [0,000; 0,037] față de intrări [0,039; 0,16] și
[0,019; 0,122], fonem 0,117) și diferențe de nivel `L4 − L2`. Toate relațiile temporale și
multirezoluție au fost `COLLAPSE`. Ponderea fonemului scade sub 0,06, așa că nu sunt rezultate.
Unitățile reținute cu efect rezidual extrem (scor z robust) sunt listate pe fiecare relație.

**Concluzie**: pe acest corpus, nicio relație nu reduce efectul înregistrării într-un mod separat de
incertitudine pe unități nevăzute. Lipsa semnificației nu dovedește că efectul a fost eliminat, și nici
că nu poate fi eliminat. Rezultatul este exploratoriu (UNVERIFIED) și nu este un invariant.

## 9. Teste, performanță, memorie

* **D3:**
  * `tests/test_stage_d3.py` trece complet: 27 de teste, inclusiv fork / spawn cu un fir BLAS și rularea fără `resource`.
  * Suita completă, după ultima remediere: **500 trecute, 3 omise, 16 subteste (445 s)**. `pyflakes` curat.
  * Testul fork emite un singur `DeprecationWarning` Python 3.13 („proces cu mai multe fire, fork”). Avertismentul
    apare numai în suita completă, unde rămân fire de la testele anterioare. Fork era folosit și înainte; pe
    Windows se folosește spawn.
  * Performanța D3 este în §13.13.
  * Auditul D3 complet (`stage-d-audit --seeds 5 --calibration-sims 200`, 529 s) trece **110/110 verificări, 0 eșecuri** (`docs/rezultate-2.1/etapa-D3/stage-d-audit.json`).
  * Calibrarea testului pereche, cu 200 de simulări pe scenariu:

    | scenariu | rata de respingere |
    |---|---|
    | nul | 5,0 % |
    | AR | 5,5 % |
    | asimetric | 5,0 % |
    | dezechilibrat | 4,0 % |
    | aproape zero | 4,5 % |
    | efect real | 100 % |

  * λ are eroarea medie 0,0003 (maxim 0,002).
* Cifrele de mai jos sunt cele din D1.

* `tests/test_stage_d.py`: 20 de teste, toate trecute. Suita completă: 451 trecute, 3 omise, 16 subteste (311 s). `pyflakes` curat. `surface-audit` 215/215 (niciun cod de măsurare modificat față de C3: numai module noi și comenzi CLI noi).
* Performanță (CPU, 4 procese, fără GPU):

| pas | timp | memorie |
|---|---|---|
| extragerea evenimentelor TRAIN (97 surse, 9510 măsurători) | 842 s | — |
| RESUME (9510 reutilizate, 0 calculate, tabel identic bit cu bit) | 43,8 s | — |
| acoperire | 1,8 s | 277 MB |
| descompunerea a 1470 proprietăți de eveniment (bootstrap 100, test 199) | 300 s | 317 MB + procese 434 MB |
| descompunerea a 780 descriptori agregați | 634 s | 342 MB + 537 MB |
| profiluri pe unitate / frecvențe recurente / foneme | 13 / 2,5 / 16 s | 374 MB |
| anulare (645 relații, 40 reevaluate) | 149 s | 415 MB |
| total analiză | 1117 s | ≤ 415 MB (proces principal) |

* Descompunerea unei proprietăți la dimensiunea corpusului: 3,7 s cu bootstrap 100 + testul cu 199
  replici. Prima versiune avea 12,9 s. Baze construite la cerere și ortonormalizare Gram în două treceri
  în loc de SVD, cu diferență de ω² față de SVD < 1e-14 (verificat).

## 10. Comenzi PowerShell (Windows)

Din directorul `phonolab-v2`, cu mediul Python activ:

```powershell
# 1. teste: toată suita, apoi numai etapa D
python -m pytest -q
python -m pytest -q tests\test_stage_d.py

# 2. auditul matematic al etapei D (efecte cunoscute, 5 semințe)
python -m phonolab stage-d-audit --output runs\audit-etapa-d.json --seeds 5

# 3. evenimentele TRAIN (cache RESUME) și analiza completă, modul source_recording
python -m phonolab stage-d --dataset D:\date\dataset_foneme --event-cache runs\evenimente-d1 `
    --events runs\evenimente-train-d1.npz --context-table runs\context-c6.npz `
    --output runs\etapa-d --unit-mode source_recording --workers 4 --bootstrap 100 --test-bootstrap 199 --top 40

# 4. a doua rulare reutilizează tabelul evenimentelor (sau cache-ul); modul confirmed_speaker
#    raportează NO_CONFIRMED_IDENTITY pe acest corpus și se oprește
python -m phonolab stage-d --events runs\evenimente-train-d1.npz --output runs\etapa-d-confirmat `
    --unit-mode confirmed_speaker
```

`stage-d` refuză VALIDATION și TEST. Nu există nicio opțiune de partiție.

Comenzile D3 (aceleași date, checkpoint pe faze, praguri de acoperire configurabile):

```powershell
# testele D3 și auditul complet (calibrarea testului pereche: 200 de simulări nule)
python -m pytest -q tests\test_stage_d3.py
python -m phonolab stage-d-audit --output runs\audit-etapa-d3.json --seeds 5 --calibration-sims 200

# analiza D3 pe tabelul evenimentelor D2; o rulare întreruptă se reia din checkpoint
python -m phonolab stage-d --events runs\evenimente-train-d2.npz --context-table runs\context-c6.npz `
    --output runs\etapa-d3 --unit-mode source_recording --workers 4 --bootstrap 100 --test-bootstrap 199 `
    --top 40 --checkpoint runs\etapa-d3-checkpoint --coverage-min-rate 0.5 --coverage-min-rows 5 `
    --coverage-min-units 3 --harmonic-rounds 20

# a doua rulare cu același checkpoint reutilizează toate fazele (55 s pe TRAIN)
python -m phonolab stage-d --events runs\evenimente-train-d2.npz --context-table runs\context-c6.npz `
    --output runs\etapa-d3-reluare --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d3-checkpoint
```

Checkpoint-ul are o cheie formată din revizie, amprenta tabelului de evenimente și parametri. O analiză
cu alți parametri nu reutilizează nimic.

## 11. Limitări și ce nu a fost testat

* **Nicio separare timbru / fonem demonstrată**: unitatea este înregistrarea. Vorbitorul, microfonul,
  canalul și sesiunea rămân confundate. `confirmed_speaker` este testat numai sintetic: corpusul nu are
  identități confirmate.
* Toate rezultatele reale sunt exploratorii (`UNVERIFIED`): segmentele unei înregistrări nu sunt
  independente, iar unitățile nu sunt persoane verificate.
* Selectorul strict `rank` are acoperire mică. Frecvențele de componente utilizabile sunt `crank`, care
  pot fi deplasate de o componentă inferioară ascunsă.
* ω² este un estimator cu efecte fixe: ușor conservator (−0,03…−0,05 pe date sintetice pentru fonem și
  interacțiune). Componentele de varianță imbricate sunt imprecise cu 2 înregistrări pe vorbitor (eroare
  individuală până la 0,23 în audit).
* Testul intra-unitate și ω² folosesc valorile brute. Diagnoza pe ranguri este raportată (estimare
  punctuală), dar nu are interval. La 18 descriptori agregați cozile influențează ponderile.
* Interacțiunea pe celule cu 1–2 segmente poate fi supraestimată (maximul 0,85 pe nivelul absolut).
* Profilurile „comun / diferențiator” sunt descriptive (fără inferență). O separare mică poate însemna
  zgomot sau cuantizare, nu o proprietate comună.
* (D1) Regula `REDUCES_UNIT_EFFECT_HELD_OUT` folosea bootstrap separate pentru relație și intrări. În D3
  a fost înlocuită cu bootstrap-ul pereche + IUT + BH (§13), iar regula veche rămâne numai diagnostic.
* (D3) Unitățile reținute sunt compromise (văzute în D1). Puterea pe 33 de unități este mică: o reducere
  reală de 0,05–0,10 a ponderii unității nu este, de regulă, separabilă. Relațiile între traiectorii cer
  ≥ 4 ferestre independente, deci la 32–64 ms sunt aproape mereu nemăsurabile pe segmente de ~70 ms.
* Cu 97 de unități, împărțirea descoperire / reținute (64 / 33) are putere limitată. VALIDATION nu a fost
  folosit deliberat (nu poate fi folosit repetat pentru selecție).
* Nu s-a rulat nimic pe GPU (nu există GPU aici). Etapa D rulează pe CPU și nu modifică niciun kernel CUDA.
  Compatibilitatea SM 5.0 este păstrată pentru că niciun cod CUDA nu a fost atins, nu pentru că a fost
  testată din nou pe hardware.
* Nu s-a făcut nicio descoperire finală, nicio optimizare de predicate și niciun clasificator. Etapele E–J
  nu au fost începute.


## 12. Revizia D2 a reprezentării (evenimente fără limite structurale)

Revizia D2 (`EVENTS_REVISION = "D2"`) elimină limitele structurale ale reprezentării D1. Lista completă,
pe cerințe, este în [ARHITECTURA-INVARIANTI](ARHITECTURA-INVARIANTI.md) §21. Pe scurt:

* **Fără `RANKS = 4`.** Se păstrează toate traiectoriile cu ≥ 3 puncte curate. Pe corpus: rangul maxim
  stocat este 48, iar rangul maxim eligibil (PRESENT în ≥ 12 unități de descoperire) este 30.
* **Fără `band_span = 3`.** Sunt generate toate perechile de benzi.
* **Traiectorii complete.** Pentru fiecare punct curat se stochează timpul, `f`, nivelul, faza și SNR.
  Forma traiectoriei: treimi, f′, f″, A′, A″ cu SE, fracții de urcare / coborâre, schimbări de direcție
  între ferestre independente.
* **Relații între traiectorii pe cadrele comune.** `log(f_b/f_a)` (medie / pantă / curbură),
  `L_b − L_a`, co-modulare, ordinea evenimentelor, faza relativă armonică.
* **Corespondența fizică între rezoluții.** Înlocuiește potrivirea pe indexul de rang.
* **Gramatica tipată.** Unități, scale, domenii și echivalențe afine.
* **Protocol.** Împărțirea descoperire / reținute se face prima.

Tabelul evenimentelor TRAIN D2 are 38 718 proprietăți (34 799 candidate, 3 919 numai control al
dovezilor) și 4 607 941 de intrări stocate rar. D1 avea 1 485 de proprietăți. Extracția D2 este reutilizată
neschimbată de D3.

## 13. Revizia D3: completările 21–34 și rerularea pe TRAIN

`STAGE_D_REVISION = "D3"`. Corecțiile statistice sunt descrise pe cerințe în
[ARHITECTURA-INVARIANTI](ARHITECTURA-INVARIANTI.md) §22, care conține și matricea finală
implementat / parțial / lipsă. Toate rezultatele de mai jos:

* sunt pe TRAIN, în modul `source_recording`;
* au unitatea = înregistrarea (`RECORDING_CONFOUNDED`, `UNVERIFIED`);
* folosesc 64 de unități de descoperire și 33 reținute.

Unitățile reținute sunt **COMPROMISED**: au fost văzute în D1, deci sunt numai exploratorii. TEST nu a
fost folosit, iar VALIDATION nu a fost folosit. Fișierele sunt în `docs/rezultate-2.1/etapa-D3/`.

### 13.1 Defecte găsite și remediate în timpul rulării D3

Toate au teste de regresie în `tests/test_stage_d3.py`.

1. **Locuri reținute pe relații netestabile.**
   * Problema: în prima rulare D3, 15 din cele 40 de locuri au dat `INSUFFICIENT_EVIDENCE` (de exemplu
     9 unități reținute < 12, sau testul de fonem fără 12 unități cu două foneme).
   * Remedierea: selecția cere acum ca acoperirea relației, judecată numai pe descoperire, să prezică
     ≥ 12 unități reținute. Condiția se aplică atât unităților relației, cât și unităților cu ≥ 2 foneme
     pe rândurile ei (factorul 33/64).
   * Relațiile care nu trec rămân în registru cu `held_out_untestable`; nu sunt eliminate. Pe corpus
     acestea sunt 22 de candidate de anulare și 26 de relații native.
   * Rezultat: `INSUFFICIENT_EVIDENCE` a scăzut de la 15 la 2. Pragul (12 unități) nu s-a schimbat.
   * Test: `test_relations_untestable_on_held_out_get_no_slot`.
2. **Sita armonică nu putea decide nimic.**
   * Problema: fereastra `2·hypot(se_k, m·se_g)` crește cu ordinul armonic `m`. Pentru `g = f_low/4`
     ea acoperea tot intervalul dintre armonice, deci orice frecvență părea „explicată”. Nulul ajungea
     la h = 1, percentila lui 95 era 1 la toate K și 0,0–1,4 % din segmente puteau fi declarate armonice.
   * Remedierea, în trei părți:
     * o componentă a cărei fereastră are probabilitatea de nimerire întâmplătoare `2·tol/g ≥ 0,5`
       este *nedecisă* (scoasă din numitor, nu numărată ca explicată);
     * fiecare candidat este punctat cu probabilitatea întâmplătoare a nimeririlor (coada
       Poisson-binomială);
     * per segment se calculează o p-valoare exactă față de nulul cu același K, plus un test agregat
       (media h observată față de media fiecărei runde nule).
   * Test: `test_harmonic_sieve_null_does_not_saturate_with_wide_windows`.
3. **Histograma rapoartelor avea marginile pe rapoartele simple.** log2(2) cădea exact pe o margine de
   bin, iar 2/1 apărea despărțit în două vârfuri la ±12,5 cenți. Binurile sunt acum centrate pe k/48
   octavă, iar 2/1 apare la 0 cenți.
4. **Calea nativă dubla aceeași proprietate.** La 64 ms, 6 055 din 8 071 de trăsături de componentă au
   valori identice în `internal` și `isolated`: punctele curate cer o fereastră complet în suport în
   ambele moduri. Calea nativă le listează acum o singură dată, cu `identical_to` (12 dubluri eliminate).
   Anularea le elimina deja prin amprenta afină (`EQUIVALENT`). D1 nu o făcea: 5 din cele 40 de locuri D1
   erau perechi identice internal / isolated.
5. **Calea nativă nu avea verificare reținută pentru agregați.** Faza nouă, cu checkpoint
   (`aggregated_held`), reestimează pe unitățile reținute cei 89 de descriptori agregați LABEL.
6. **Performanță.** Proprietățile cu aceleași rânduri sunt grupate înainte de împărțirea în blocuri, ca să
   împartă proiectorul. Sămânța bootstrap depinde numai de nume, deci rezultatele sunt identice. Faza
   `aggregated_held` dura 1 915 s fără grupare.
   Gruparea nu era însă cauza principală: cu ea faza dura tot 1 670 s. Măsurat separat, fiecare descriptor
   costă ~1,5 s (116 s serial pentru toți 89).
   **Cauza reală** era suprasolicitarea CPU: fiecare proces de lucru moștenea un OpenBLAS cu 4 fire, deci
   4 procese × 4 fire pe 4 CPU.
   **Remediere:** `limit_blas_threads` lasă un singur fir BLAS în fiecare proces de lucru. Se aplică prin
   `ctypes` pe bibliotecile OpenBLAS / MKL din numpy și scipy și prin mediu pentru spawn (Windows).
   Faza scade la 44 s. Rularea completă de la zero, cu checkpoint nou, dă 822 s în loc de 941 s, iar
   toate cele 22 de ieșiri de rezultat sunt identice octet cu octet. Diferă numai timpii din `summary.json`.
7. **Portabilitate Windows.** `stage_d.py` importa modulul `resource`, care există numai pe POSIX. Comanda
   `stage-d` nu ar fi pornit deloc pe Windows. Memoria se măsoară acum cu `resource` acolo unde există,
   altfel cu `psutil` (vârful working set). Copiii nu sunt măsurați pe Windows. Pe platformele fără
   fork se folosește explicit spawn. Testele acoperă fork, spawn simulat și lipsa lui `resource`.
   Rularea reală pe Windows nu a fost făcută aici.

### 13.2 Cele 36 de relații promițătoare din D1 sub bootstrap-ul pereche (`d1_compare.json`)

Cele 40 de relații ale verdictului D1 (36 `REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY` + 4 `NOT_CONFIRMED`)
au fost reevaluate cu `confirm()` D3 pe aceleași 33 de unități reținute. Testul este bootstrap pereche +
jackknife, IUT peste intrări / brut / ranguri / φ / testul fonemului, cu BH.

| verdict D3 | relații | exemple |
|---|---|---|
| `REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY` | 30 | diferențe de benzi vecine la 32–64 ms; `isolated:res32:crank:log f3 − λ log f1` |
| `ARTIFICIAL_RESIDUAL_INFLATION` | 3 | `crank:L4 − L2` (context res32, internal / isolated res64): U scade, φ = U/(U+P) nu |
| `RAW_ONLY` | 2 | `isolated:res64/res32:band14 − band13` (p brut 0,045 / 0,042; pe ranguri 0,057 / 0,053) |
| `RANK_ONLY` | 1 | `isolated:res32:crank:f3 − f1` |
| `NOT_CONFIRMED` | 4 | `crank:f4 − f1`, `crank:f3 − f1` la 64 ms (Δ < 0) |
| **confirmate** | **0** | — |

**Din cele 36 de relații promițătoare nu supraviețuiește niciuna.** Regula marginală veche
(diagnostic) dă `OVERLAP` la toate cele 40. Tipurile de reducere sunt:

* 35 `NO_SIGNIFICANT_REDUCTION`;
* 3 `ARTIFICIAL_RESIDUAL_INFLATION`;
* 1 `TRUE_UNIT_REMOVAL`;
* 1 `UNDECIDED`.

Cele 40 de locuri conțin 5 perechi identice internal / isolated la 64 ms, deci sunt numai 35 de relații
distincte (33 printre cele 36).

Singurul `TRUE_UNIT_REMOVAL` este `isolated:res32:crank:log f3 − 0,497·log f1`:

* Δ = 0,079, CI95 [0,011; 0,146], reducere relativă 0,98;
* p (brut / ranguri) = 0,012 / 0,012, p φ = 0,025;
* U_relație = 0,002, ponderea fonemului 0,117, 32 de unități.

Totuși, testul intra-unitate al fonemului pe aceleași rânduri reținute nu trece corecția peste relații,
deci p-valoarea IUT finală rămâne peste prag și verdictul este `REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY`.
Acoperirea pe foneme a acestei relații este dezechilibrată (vezi §13.6).

### 13.3 Auditul lui λ (cerința 25; logaritmi cu referința 1000 Hz)

Pentru relația de mai sus (D1: λ = 0,497):

| subset | OLS [CI95] | Theil–Sen | erori-în-variabile [CI95] | Deming | fiabilitate a / b |
|---|---|---|---|---|---|
| descoperire (62 u.) | 0,497 [0,314; 0,669] | 0,586 | 0,680 [0,438; 1,015] | 0,642 | 0,73 / 0,53 |
| reținute (32 u.) | 0,493 [0,227; 0,706] | 0,554 | 0,857 [0,443; 2,271] | 0,695 | 0,58 / 0,48 |
| tot TRAIN (94 u.) | 0,471 [0,344; 0,616] | 0,564 | 0,671 [0,486; 0,910] | 0,621 | 0,70 / 0,50 |

Pe tot TRAIN:

* stabilitatea pe jumătăți: mediana 0,482, IQR [0,438; 0,512];
* fără câte o etichetă: 0,414–0,494;
* pe terțile de durată: 0,42–0,43;
* influența maximă a unei unități: 0,024.

**Interpretare:**

* λ este identificabil.
* Estimatorii robuști și cei corectați pentru erori în variabile îl mută în sus (0,56–0,67). Atenuarea nu
  explică singură diferența (`attenuation_explains = false`): corecția depășește intervalul OLS numai în
  parte.
* Nici ½, nici 1 nu sunt impuse. ½ este în intervalul OLS, iar 1 este exclus pe tot TRAIN.

Celelalte relații de putere D1:

| relație | λ D1 | OLS TRAIN | erori-în-variabile |
|---|---|---|---|
| `log f4 − λ log f1` (64 ms) | 0,558 | 0,537 | 0,987 [0,721; 1,368] |
| `log f3 − λ log f1` (64 ms) | 0,613 | 0,597 | 1,04 [0,79; 1,47] |
| `context:res32:log f4 − λ log f1` | 0,307 | 0,287 | 0,417 [0,267; 0,716] |

Așadar la 64 ms un exponent aproape de 1 (raport simplu de frecvențe) este compatibil după corecția
atenuării, iar λ OLS de ~0,6 este în mare parte atenuare.

În rularea D3 nouă, relațiile `power` / `lin` selectate au auditul în `lambda_audit.json`:

* `internal:res64:crank:log f7 − λ log f2`: OLS 0,29 (descoperire) / 0,43 (reținute); erori-în-variabile
  0,68 / 0,85; `attenuation_explains = true`.
* `context:res64:crank:L11 − λ L5`: OLS 0,75 [0,56; 0,95] pe descoperire și 0,95 pe reținute. Pe
  reținute coeficientul iese din intervalul descoperirii.
* `internal:res64:crank:f11 − λ f10`: neidentificabil pe descoperire (CI erori-în-variabile
  [1,09; 12,6]).

### 13.4 Cele 105 proprietăți LABEL din D1

Pe aceleași date D1, cu descompunerea D3 (populația subsetului corectă, fără CI înlocuit):

* descoperire: 88 `LABEL`, 16 `UNRESOLVED`, 1 `DURATION_OR_CONTEXT`;
* reținute: 88 `LABEL`, 15 `UNRESOLVED`, 2 `DURATION_OR_CONTEXT`;
* **77 rămân `LABEL` pe ambele**. Tranziții: 9 LABEL→UNRESOLVED, 10 UNRESOLVED→LABEL,
  2 LABEL→DURATION_OR_CONTEXT.

Nu sunt invarianți acceptați: unitatea este înregistrarea, iar unitățile reținute sunt compromise.

Contrastele între foneme numai cu aceste 105 proprietăți:

* 231 din 288 de perechi testate sunt separate (|d| intra-unitate cu limita inferioară ≥ 0,505, BH);
* perechile niciodată separate (a–e, a–o, b–d, d–n, m–n, l–r, s–ʃ, …) formează o singură componentă
  conexă de 26 de foneme;
* `dʒ`, `g`, `z`, `ɨ` nu au nicio proprietate unu-contra-restului.

Cu proprietățile D3 (891), aproape toate aceste perechi se separă (§13.7).

### 13.5 Rerularea D3 pe TRAIN și comparația cu cele 645 de relații D1

| | D1 | D3 |
|---|---|---|
| proprietăți de eveniment | 1 485 | 38 718 (11 389 eligibile) |
| rang maxim al componentelor | 4 | 48 stocat, 30 eligibil |
| perechi de benzi | distanță ≤ 3 | toate |
| relații generate / evaluate | 645 / 645 | 80 799 / 6 390 (buget 6 000, 600 aleatoare, 390 lanțuri extinse) |
| inferență reținută | CI marginale separate | bootstrap pereche + jackknife, IUT, BH, ranguri, φ |
| verdict reținut | 36 nesepărate de incertitudine, 4 neconfirmate | 23 nesepărate, 7 colaps reținut, 4 nativ neconfirmat, 2 doar pe ranguri, 2 neconfirmate, 2 dovezi insuficiente |
| confirmate | 0 | **0** |

Statusurile de descoperire D3 (6 390 de relații):

* `INSUFFICIENT` 1 709, `COLLAPSE` 1 569, `EQUIVALENT` 1 153, `CONSTANT` 622, `UNMEASURABLE` 536;
* `NO_REDUCTION` 344, `RANK_ONLY` 190, `CANDIDATE` 158, `OUTLIER_DRIVEN` 68;
* `RESIDUAL_ONLY` 41: U scade, dar φ nu. În D1 acestea ar fi fost candidate.

Pe cele 40 de locuri reținute, 4 relații au tipul `TRUE_UNIT_REMOVAL`, dar niciuna nu trece IUT + BH:

| relație | Δ | CI95 | p brut | p ranguri | p φ |
|---|---|---|---|---|---|
| `context:res64:crank:L11 − energy` | 0,141 | [0,020; 0,263] | 0,037 | 0,008 | 0,014 |
| `context:res64:crank:L13 − energy` | 0,147 | [0,016; 0,278] | 0,029 | 0,011 | 0,009 |
| `context:res64:crank:L9 − energy` | 0,135 | [−0,011; 0,280] | — | — | — |
| `context:res64:crank:L11 − L5` | 0,066 | [−0,009; 0,140] | — | — | — |

Este un tipar nou față de D1: nivelul unei componente de rang înalt (9–13) relativ la energia globală,
la 64 ms în context. Rămâne exploratoriu: reducerea nu este separată de incertitudine după corecția
multiplă.

### 13.6 Controlul varianței reziduale (cerința 23) și acoperirea (cerința 27)

**Reduceri artificiale.** Pe descoperire, 41 de relații ar fi trecut drept candidate după criteriul D1
(U scade, P păstrat), dar φ = U/(U+P) nu scade. Ele sunt `RESIDUAL_ONLY`: reziduul crește, partea
unității din varianța sistematică nu. Pe datele reținute D1, 3 relații sunt
`ARTIFICIAL_RESIDUAL_INFLATION`. Profilul de varianță este raportat per relație și per intrare:

* SS, varianța totală, MSE rezidual;
* unitatea și eticheta (ajustate / marginale);
* variația intra- / inter-fonem, raportul semnal / rezidual, interacțiunea, durata / contextul.

**De ce relațiile aveau `label_coverage_biased` (`bias_probe.json`).** Afirmația că *toate* sunt afectate
nu se confirmă: sunt 20 din 40. Există două mecanisme, ambele reale, niciunul defect de cod:

1. **Excluderea de fereastră (`internal:res64`).**
   * Rata PRESENT a fiecărui fonem este exact 1 − fracția segmentelor mai scurte de 64 ms. De exemplu,
     `r`: 0,213 = 1 − 0,787.
   * Corelația Spearman dintre rata pe fonem și durata mediană este 0,93.
   * Fonemele scurte (r, l, ɨ, d, n: mediana 50–60 ms) sunt sub-reprezentate.
   * `isolated` și `context` la aceeași rezoluție au acoperirea 1,0.
2. **Prezența componentelor (`crank`).**
   * `dʒ`, `g`, `h`, `v` au rata 0 la 32 ms, deși nu sunt scurte: nu au ≥ 3 puncte curate ale
     componentei.
   * Corelația cu durata este mai slabă (0,41–0,79).

Pe toate familiile (`coverage_rates.json`): 563 din 617 familii au acoperirea dependentă de fonem. Dintre
ele:

* 497 în principal prin NEMĂSURABIL;
* 66 în principal prin EXCLUS de fereastră;
* 96 cu dependență de durată ρ ≥ 0,5.

Numitorii sunt populația eligibilă a fiecărui subset. Ratele PRESENT / ABSENT / NEMĂSURABIL / EXCLUS sunt
pe fonem, unitate, condiție, rezoluție, terțilă de durată și familie, cu praguri configurabile
(`--coverage-min-rate/-rows/-units`).

### 13.7 Cele trei căi (cerința 24)

* **NATIVE_STABILITY**: 102 proprietăți distincte (12 dubluri eliminate).
  * Sunt LABEL pe descoperire: limita superioară a CI pentru unitate < 0,06, iar testul intra-unitate
    trece BH.
  * Pe unitățile reținute: **80 rămân LABEL**, 20 devin UNRESOLVED, 2 DURATION_OR_CONTEXT.
  * 91 sunt acoperite în ≥ 10 foneme și 30 au acoperirea dependentă de fonem.
  * Exemple:
    * `internal:res64:crank7:f`: unitate 0,024 [0,007; 0,047], fonem 0,249; reținute: UNRESOLVED;
    * `internal:res32:energy_displacement_hz_per_ms` (agregat): fonem 0,276 pe reținute.
  * Toate sunt proprietăți cu efect mic al înregistrării, **nu** invarianți acceptați.
* **CANCELLATION**: 40 reevaluate, **0 confirmate** (§13.5).
* **COMPLEMENTARY**: acoperirea lacomă a perechilor de foneme are 12 pași și separă 277 din 325 de
  perechi. Cea mai bună proprietate singură separă 174, deci câștigul complementarității este 103.
  * Primii pași: `internal:res8:spectral_slope_db_per_octave` (174 de perechi),
    `internal:res16:band4_rel_db` (+41), `internal:res16:energy_db` (+23), `isolated:res32:band15_db`
    (+14).
  * Combinația R1 ∪ R2 separă perechi pe care niciuna nu le separă singură. Nu este o regulă de decizie
    și nu are praguri optimizate.

Fazele care identifică înregistrarea (`rph_c`, `rph_s`, sensibile la polaritate) sunt excluse din toate
căile.

### 13.8 Contraste între foneme (cerința 28)

Pe 891 de proprietăți acoperite (evenimente + agregați), pe descoperire:

* 288 din 325 de perechi au ≥ 5 unități comune și pot fi testate;
* **284 sunt separate** de cel puțin o proprietate (|d| intra-unitate, limita inferioară a CI ≥ 0,505,
  echivalentul efectului 0,06; BH peste toate testele);
* **niciodată separate**: g–m, g–n, l–ɨ, m–n, adică grupurile {g, m, n} și {l, ɨ}. `g` are numai 8
  unități;
* fiecare fonem are cel puțin o proprietate unu-contra-restului;
* contraexemplele (unitățile cu semn opus) sunt listate pe proprietate și pereche în `contrasts.json`.

### 13.9 Rezultate fără limitele de 4 componente și de 3 benzi; traiectorii complete

Clasele de descompunere ale trăsăturilor de componentă, după rang:

| | LABEL | UNIT_AND_LABEL | UNRESOLVED | estimare punctuală | acoperire mică / insuficient |
|---|---|---|---|---|---|
| componente rang ≤ 4 | 9 | 24 | 19 | 348 | 1 463 |
| componente rang > 4 | 16 | 21 | 34 | 121 | 2 599 |
| forma traiectoriei (fa / fm / fe / fs / fc / urcare / coborâre / întoarceri / span / ton / toff / phc) | 18 | 32 | 37 | 389 | 3 446 |
| relații între traiectorii (perechi: `lr`, `dL`, co-modulare, ordine, fază relativă) | 0 | 0 | 0 | 380 | 12 001 |
| benzi (toate perechile) | — | 88 | 2 | — | — |

* **Peste rangul 4 sunt mai multe proprietăți LABEL decât sub el** (16 față de 9). Cea mai puternică este
  `internal:res64:crank7:f` (fonem 0,249, unitate 0,024), identică în `isolated`. Limita D1 de 4
  componente le excludea.
* **Relațiile dintre traiectoriile complete** (perechi pe cadre comune) sunt acoperite în ≥ 60 de unități
  numai pentru 380 de trăsături. Ponderea fonemului în estimarea punctuală are maximul 0,054, sub pragul
  0,06, deci niciuna nu putea deveni LABEL. Celelalte ~12 000 cer ≥ 4 ferestre independente, pe care
  segmentele de ~70 ms nu le au la 32–64 ms.
* În anulare, familiile „traiectorie” (713 evaluate din 753 generate) și „succesiune de evenimente” (806
  din 32 814) au dat 0 relații confirmate.

### 13.10 Identitatea fizică a frecvențelor recurente (cerința 29; `harmonics.json`)

| mod | segmente decise | armonice | nul | test agregat z | foneme cu dovezi (BH) |
|---|---|---|---|---|---|
| internal 32 ms | 237 | 20,7 % | 5 % | 3,2 | a, e, i, n, o |
| internal 64 ms | 739 | 13,3 % | 5 % | 4,7 | a, e, i, n, o, u, z |
| context 32 ms | 740 | 15,8 % | 5 % | 6,5 | a, e, i, l, m, n, o, r, tʃ, u |
| context 64 ms | 1 731 | 12,8 % | 5 % | 8,0 | a, e, i, l, m, n, o, ə |

* **Rapoarte recurente** (față de nulul permutat în unitate): 2/1 la 0 cenți (z 21–24), 3/1 și 3/2 la −2
  cenți, 4/1, 4/3, 5/4. Structura armonică există și a fost găsită fără normalizare f0 impusă. Vocalele și
  nazalele au dovezi; oclusivele și fricativele surde nu (s 3–8 %, t 3–7 %, d 0–4 %, f 0 %).
* **118–132 Hz și 132–149 Hz.** În segmentele armonice, aceste componente sunt aproape mereu `g` însuși
  (internal 64 ms: 21 din 27 și 17 din 18; context 64 ms: 25 din 31 și 43 din 51). Sunt deci candidați f0.
  Totuși, 85–90 % din aparițiile lor sunt în segmente fără dovezi armonice, unde identitatea rămâne
  nedecisă.
* **210–236 Hz** este mai des un multiplu al lui `g` (internal 64 ms: 10 din 20; context 64 ms: 21 din 35).
  Corelația Spearman cu `g` este 0,82 / 0,57, deci frecvența urmează intonația.
* **Intonația.** Dispersia lui `g` în unitate este de 440–780 de cenți, iar corelația cu poziția în
  înregistrare este −0,79 / −0,36 (scădere). Aceste valori vin însă din 3–16 unități cu ≥ 5 segmente
  armonice, deci sunt slabe.
* Fără periodicitate (fricative, șoaptă), sita raportează „nedecis” sau „fără dovezi”, nu o eroare.

### 13.11 Faza (cerința 30; `phase_sensitivity.json`)

| proprietate | sensibilă la | statut |
|---|---|---|
| unghiul fazei relative armonice (`rph_c`, `rph_s`) | polaritate, ecou, reverberație | **RECORDING_SENSITIVE**: măsurată, niciodată recompensată |
| `phx` (cuplaj de fază) | ecou, reverberație | sensibilă la canal; raportată |
| `rph_R` (coerența Rayleigh) | reverberație | raportată |
| `phc` (coerența fazei) | — | stabilă |

Nu au schimbat nimic: deplasarea originii (37 / 211 eșantioane), câștigul, zgomotul la 20 dB și
amplitudinea aproape nulă. Întârzierea de grup nu este o trăsătură de eveniment, iar relațiile complexe
amplitudine–fază sunt în etapa E.

### 13.12 Spațiul cercetat și cel necercetat

* **Proprietăți.**
  * 11 389 eligibile, din care 23 410 sub pragul de 12 unități nu au fost descompuse;
  * 1 500 au bootstrap (bugetul); 5 024 estimate au numai estimare punctuală (`POINT_ESTIMATE_ONLY`);
  * prioritatea bugetului este max(pondere fonem, pondere unitate) pe estimarea punctuală.
* **Relații.**
  * 80 799 generate, 6 390 evaluate, 74 409 neevaluate;
  * prioritatea maximă neevaluată pe familie: frecvențe / distanțe / temporale / traiectorie ≈ 0,78;
    raporturi de energie 0,55; succesiune 0,45; combinații 0,06;
  * fiecare familie are un minim garantat de 128 de relații evaluate (30 % din buget împărțit pe familii);
  * **neprioritizat nu înseamnă inutil**: registrul listează pe familie ce a rămas.
* **Necercetat din principiu în D**:
  * suprafețele spectrale complete și intervalele descoperite automat (E);
  * relațiile complexe amplitudine–fază (E);
  * compozițiile adânci și condițiile AND / OR (F);
  * validarea independentă (I).

### 13.13 Timp de calcul și memorie (CPU, 4 procese, fără GPU)

| fază (rulare completă de la zero, după remedierea BLAS, `run_stage_d3_blas_fix.log`) | timp | memorie (proces principal / copii) |
|---|---|---|
| acoperire pe stări și dimensiuni | 7,9 s | 580 MB |
| sensibilitatea fazei (sintetic) | 4,9 s | 704 MB |
| descompunere punctuală, 11 389 de proprietăți | 11,5 s | 953 / 894 MB |
| bootstrap descoperire (1 500) | 183 s (înainte 238 s) | 961 / 977 MB |
| reținute (177 de evenimente) | 58 s (înainte 78 s) | 961 / 984 MB |
| agregați: descoperire (780) + LABEL reținute (89) | 418 s (înainte 483 s + 1 915 s) | 979 / 1 104 MB |
| profiluri / frecvențe recurente / foneme / prezență | 12 / 2 / 11 / 0,6 s | 1 006 MB |
| anulare (6 390 de relații + 40 reținute + audit λ) | 89 s | 1 175 / 1 222 MB |
| contraste și căi | 5,7 s | 1 175 MB |
| armonice (5 rezoluții × 2 moduri, 20 de runde nule) | 15 s | 1 175 MB |
| **total, de la zero** | **822 s** (prima rulare: 941 s fără faza reținută a agregaților) | ≤ 1 175 / 1 222 MB |
| **RESUME din checkpoint (totul reutilizat, armonicele recalculate)** | **55 s** | 1 043 MB |
| comparația D1 (`d1_compare.py`) | 616 s | — |

Ieșirile reluate din checkpoint sunt identice octet cu octet cu rularea completă (`cancellation_held_out.json`,
`contrasts.json`, `paths.json`, `lambda_audit.json`, `features_*.csv`, `coverage_rates.json`).

### 13.14 Ce este implementat, parțial, netestat

* **Implementat și testat sintetic, rulat pe TRAIN**: cerințele 21–28, 31–33.
  * Bootstrap pereche (calibrat: 4,8 % respingeri sub nul = 48 / 1 000 de simulări nule (5 scenarii nule × 200: 10, 11, 10, 8, 9; pe scenariu 4,0–5,5 %); corectat în D5 (D4 scria greșit 5,3 %)).
  * φ și tipurile de reducere; fără CI înlocuit.
  * Acoperirea pe stări; λ; stabilitatea numerică cu erori dependente.
  * Contrastele; cele trei căi; protocolul; verificarea pe ranguri; checkpoint / RESUME, registru, minim
    pe familie, testabilitatea pe unitățile reținute.
* **Parțial**:
  * 29: armonice și benzi recurente făcute; co-evoluția raportată numai pe perechile cu `fco`;
  * 30: sensibilitatea fazei făcută; întârzierea de grup nu este trăsătură; relațiile complexe sunt în E.
* **Netestat**:
  * GPU: nimic nu a rulat pe GPU, iar etapa D nu atinge codul CUDA;
  * `confirmed_speaker` pe identități reale: nu există în corpus;
  * validarea pe unități nefolosite: planificată o singură dată, în etapa I.

## 14. Revizia D4: finalizarea cerințelor parțiale și rerularea pe TRAIN

Revizia D4 completează cerințele marcate PARȚIAL în registrul
[`STADIU-CERINTE-34.md`](STADIU-CERINTE-34.md), care conține starea finală pe cerință. Rezultatele sunt în
`docs/rezultate-2.1/etapa-D4/`, iar comparația cu D3 în `compare_d3_d4.json`. Totul rulează numai pe TRAIN,
cu statutul `UNVERIFIED`. VALIDATION și TEST nu au fost folosite. Niciun prag nu a fost schimbat.

### 14.1 Ce s-a adăugat (pe scurt)

| cerința | ce face D4 | modul |
|---|---|---|
| 2 traiectorii | GLS cu covarianța exactă a ferestrelor suprapuse (nivel: autocorelația ferestrei; frecvență: a derivatei ferestrei + 10 % din ea); `n_eff = 1ᵀR⁻¹1 ≥ p`. Gradul este ales prin adecvare χ² sau stabilitate Hausman; f′, f″, f‴ au SE. Pentru extreme, inflexiuni și intervale de urcare / coborâre / stabil se dau timpul, durata și ordinea. Raportul conține întreruperile, faza, întârzierea de grup și salturile de fază | `trajectory.py`, `events.py` |
| 3 relații dinamice | Δf(t) și raportul instantaneu; raportul pantelor; decalaj (`flag`, `Llag`); apropiere / îndepărtare (`df_s`, `ovl`); minimul distanței și momentul lui; co-evoluție (`fco`, `Lco`); stabilitate pe treimi; triplete (`sr`); SE propagate | `trajectory.py` |
| 4 succesiuni | ordini tri-stare (+1 / −1 / 0 = simultan demonstrat; nedecidabilul lipsește), cu limite de timp conservatoare: jumătate de fereastră; marginea nedemonstrată sau cenzurată extinde limita. Ordini mixte (apariția lui a față de dispariția / maximul lui b), extreme de frecvență, minime de nivel. Lanțuri mixte cu același eveniment intermediar, extinse iterativ până la epuizare | `events.py`, `grammar.py` |
| 6 suprafața | descriptorii agregați C intră în gramatică (în aceeași rezoluție și între rezoluții), în exclusivitate și în căi | `grammar.py`, `stage_d.py` |
| 7 corespondența | scor de potrivire pe frecvență, energie, pantă și incertitudine; fiabilitate; grupuri unu-la-mai-multe cu energie conservată și centru de frecvență; contoare de cazuri ambigue / inconsistente | `events.py` (`cross:*`) |
| 8 rezoluții | limite analitice pentru 4 tipuri de fereastră, 12 lungimi (2–240 ms) și 4 hop-uri; imposibilitate fizică demonstrată (T·Δf < c·b); verificare empirică pe salve sintetice; acoperirea pe durată pe TRAIN | `resolution_study.py` |
| 9 / 30 faza | întârzierea de grup și abaterea ei; salturi de fază, variație, coerență fază–amplitudine. Auditul acoperă 12 proprietăți × 17 transformări × 4 semnale × 2 rezoluții (câștig, deplasare, polaritate, microfon, telefon, ecou, reverberație, zgomot 30 / 20 / 10 dB, amplitudine slabă, componente suprapuse, schimbarea rezoluției) | `phase_audit.py` |
| 10 gramatica | componentă vs grup, între rezoluții, descriptori agregați, derivate relative, lanțuri mixte | `grammar.py` |
| 11 / 26 stabilitatea | inventarul incertitudinii pe familie (6 stări) și studiul de perturbare: SE prezisă vs dispersia empirică pe realizări de zgomot, test χ² la 0,001 / 0,999, fără epsilon | `uncertainty.py` |
| 12 separarea | descompunerea pe toate familiile noi (163 de familii parsate, 0 unități necunoscute); fluxul complet `confirmed_speaker` pe identități sintetice cunoscute | teste |
| 13 exclusivitatea | AUC și OVL pe valori centrate pe unitate, potențial de separare, clasa rivală, IC bootstrap pe unități, nemăsurabilitate specifică, clase rare păstrate | `contrasts.py` |
| 16 / 33 RESUME | amprenta checkpoint-ului acoperă etichetele, metadatele, valorile agregate și revizia codului pe fază; registrul SQLite al relațiilor are cursor de reluare din interiorul căutării | `stage_d.py` |
| 29 armonice | amplitudinile seriei (înclinare dB/oct, fundamentala lipsă), apariția / dispariția periodicității pe treimi, componente aperiodice recurente, intonație, co-evoluția raportului instantaneu | `harmonics.py` |

### 14.2 Defecte găsite în D4 și remediate (cu teste de regresie)

* **Erori standard anti-conservatoare** (studiul de perturbare). `tmax`, panta medie a perechilor (`df`, `lr`, `sr`) și
  `toff` aveau SE mai mici decât dispersia reală:
  * `tmax` primește limita platoului (punctele la 2 SE de maxim);
  * media unei serii în mișcare primește `std / √n_eff` cu `n_eff` din covarianța ferestrelor;
  * marginile nedemonstrate primesc limita de margine.
  
  După remediere: 0 SE subestimate pe 808 trăsături și 1 209 relații (în rularea TRAIN) și pe 1 034 (în audit).
* **Auditul fazei**: `phv` se mișca la schimbarea câștigului, pentru că zgomotul semnalului de test era prea aproape de pragul
  absolut de −100 dBFS. Nivelul semnalului și podeaua au fost mutate (45 dB, nivel 3). Testul confirmă acum că niciun câștig nu mișcă
  vreo proprietate de fază. Vibrato-ul de test depindea de deplasarea în timp; f0(t) folosește acum timpul absolut.
* **Acoperirea pe durată** (găsit pe TRAIN în această rulare). 3 componente păreau să aibă panta măsurată sub
  limita fizică. Cauza: `0,076 − 0,052 = 0,02399…` < 24 ms în virgulă mobilă, deși ambele margini sunt pe
  grila de 1 ms și durata este exact limita. Duratele se rotunjesc acum la grila cadrelor. Pe TRAIN rămân
  **0 pante măsurate sub limită**; testul de regresie eșuează fără corecție.
* **Studiul empiric al acoperirii**: în configurația comună (4–240 ms), fereastra de 240 ms marca `UNRESOLVED` componentele scurte.
  Fiecare fereastră se măsoară acum separat, iar interacțiunea se raportează. Limitarea etapei C rămâne (§14.6).

### 14.3 TRAIN: D3 vs D4 (același corpus, aceleași unități de descoperire / reținute)

| mărime | D3 | D4 |
|---|---|---|
| trăsături de eveniment stocate | 38 718 | **78 498** |
| intrări stocate | 4 607 941 | 5 461 598 |
| eligibile în descoperire (≥ 12 unități) | 11 389 | 12 290 |
| familii cu trăsături eligibile | 40 | **101** (66 noi) |
| clase evenimente: LABEL / UNIT_AND_LABEL / POINT_ESTIMATE_ONLY | 25 / 152 / 883 | 25 / **161** / 917 |
| descriptori agregați (780): LABEL / UNIT_AND_LABEL / UNRESOLVED | 89 / 196 / 308 | 89 / 196 / 308 (identic) |
| relații generate | 80 799 | 46 940 |
| relații evaluate (buget 6 000) | 6 390 (390 lanțuri extinse) | 6 000 (0 lanțuri extinse) |
| candidate în descoperire | 158 | **231** |
| selectate pentru reținute | 40 | 40 |
| căi: nativă / anulare / complementară | 102 / 40 / 12 | 102 / 40 / 12 |
| native: LABEL pe reținute | 80 | 80 |
| perechi de foneme separate | 284 / 288 | 284 / 288 (aceleași 4 neseparate: g–m, g–n, l–ɨ, m–n) |
| acoperire complementară | 277 / 325 cu 12 pași | 277 / 325 cu 12 pași |
| relații de anulare confirmate | 0 | **0** |
| relații native confirmate pe reținute (BH) | 0 | **2** (vezi mai jos) |
| proprietăți de fază sensibile la înregistrare | rph_c, rph_s | rph_c, rph_s, **phv, phj, tphj, apc** |
| timp total (CPU, 4 procese) | 822 s | 1 412 s; RESUME 54 s |

**De ce sunt mai puține relații generate, deși trăsăturile s-au dublat.** Scăderea vine din trei familii,
și fiecare este efectul cerut, nu o pierdere:

* **Ordinile evenimentelor.**
  * În D3, 85 % din valorile `o_on` (370 927 din 436 852) erau 0, adică „nedecidabil” amestecat cu „simultan”.
    Toate cele 4 413 ordini erau eligibile și generau 32 814 lanțuri.
  * În D4 nedecidabilul lipsește. Rămân 805 ordini de apariție decidabile, 2 144 de dispariție și 2 037 de maxim.
    Componentele vorbirii pornesc aproape mereu la marginea segmentului (cenzurate) sau au marginea nedemonstrată.
  * Ordinile mixte `o_on_off` / `o_off_on` sunt decidabile, dar aproape deterministe (+1 în 99,96 %).
    Lanțurile din ele (135 evaluate) sunt CONSTANT (124) sau INSUFFICIENT (11). Niciunul nu are pondere de fonem,
    deci niciunul nu poate fi extins.
* **Derivatele.** Pantele și curburile de componentă (`fs`, `Ls`, `fc`, `Lc`), cele ale perechilor (`lr_s`, `dL_s`, `lr_c`)
  și `cross:dfs` cer acum `n_eff ≥ p` din covarianța ferestrelor. Componentele reale durează 6–9 ms (mediana),
  așa că panta este fizic nemăsurabilă pentru 70–95 % din componente la 16–64 ms (§14.4).
  * Eligibile: 224 → 22 (`fs`), 207 → 7 (`fc`), 339 → 0 (`lr_s`).
  * D3 raporta aceste derivate cu SE umflată, pe date care nu le conțin.
* **Combinațiile** (`combination`, 339 în D3) foloseau aceleași pante: 0 în D4.

Familiile noi adaugă 66 de familii eligibile, de exemplu:

* `pair:ovl` 1 509, `pair:df` 551;
* `component:gd*` 4 × 251, `component:phj` 219, `component:cover` / `gaps` / `gapmax` 251;
* intervalele de urcare / coborâre / stabil (96 fiecare) și timpii extremelor (85–88);
* `cross:gdL` / `glf` 34, `triplet:sr` 39;
* relațiile agregatelor: 513 în aceeași rezoluție și 473 între rezoluții.

Niciuna nu ajunge LABEL, iar 0–128 de trăsături pe familie sunt POINT_ESTIMATE_ONLY. UNIT_AND_LABEL crește
cu 9 pe nivelul componentelor (`L`, `La`, `Lm`).

**Cele două relații native confirmate pe reținute** sunt noi în D4. Ele provin din descriptorii agregați intrați în gramatică:
`aggregated:{context,isolated}:res32~res64:energy_slope_db_per_s`, adică diferența dintre panta energiei
măsurată la 32 ms și la 64 ms.

* Pe descoperire: ponderea unității 0,008 / 0,005 și ponderea fonemului 0,10 / 0,07.
* Pe reținute: efectul fonemului în unitate 0,22 [0,19; 0,29] și 0,21 [0,19; 0,25], p = 0,005, BH trecut, acoperire completă pe 27 de foneme.
* Nu depind de durata segmentului: Spearman |ρ| ≤ 0,014, p ≥ 0,6, pe descoperire și pe reținute.

Statutul lor rămâne **exploratoriu**:

* unitățile reținute au fost văzute în D1 (compromise);
* unitatea este înregistrarea;
* pragul este cel vechi. Nu sunt invarianți acceptați.

**Unitățile reținute (40 de relații)**:

| statut | număr |
|---|---|
| REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY | 23 |
| NATIVE_NOT_CONFIRMED | 5 |
| COLLAPSE_HELD_OUT | 4 |
| ARTIFICIAL_RESIDUAL_INFLATION | 2 |
| RANK_ONLY | 2 |
| NATIVELY_STABLE_HELD_OUT | 2 |
| NOT_CONFIRMED | 1 |
| JOINT_REMOVAL | 1 |

Tipurile de reducere ale cerinței 23 apar acum pe corpus: 2 umflări artificiale ale reziduului și 1 eliminare comună unitate + fonem, toate pe diferențele de centroid între rezoluții.

**Pe fonem** (`compare_d3_d4.json`, `per_label`):

* trăsături testate: +13 pentru fiecare fonem cu acoperire completă;
* trăsături cu BH în testul intra-unitate: între −3 (v) și +11 (e), cu cea mai bună trăsătură neschimbată la 24 din 26 foneme. Schimbări: k, de la `internal:res8:energy_db` la `internal:res64:crank2:fm`; tʃ, de la `internal:res32` la `context:res64:region_centroid_hz`;
* exclusivitatea pe valori centrate pe unitate (AUC ≥ 0,9 sau ≤ 0,1, cu IC bootstrap pe unități care exclude 0,5):

| fonem | proprietatea | AUC | rival |
|---|---|---|---|
| s | panta spectrală la 64 ms | 0,947 [0,932; 0,959] | ts |
| tʃ | banda 17 | 0,939 | ʃ |
| ʃ | banda 17 la 32 ms | 0,936 | tʃ |
| ts | panta centroidului la 4 ms | 0,926 | tʃ |
| a | banda 10 | 0,924 | o |
| ʒ | banda 5 relativă | 0,908 | ʃ |
| b | `track_ratio` | 0,04 | u |
| dʒ | `lrank1:fe` | 0,05 | ɨ |
| p | `lrank1:Lm` | 0,06 | t |
| g | `crank8:Lm` | 0,07 | p |

* cele mai slabe potențiale de separare (max |2·AUC − 1|):

| fonem | potențial | rival cel mai frecvent |
|---|---|---|
| l | 0,56 | o |
| e | 0,59 | ə |
| d | 0,60 | b |
| ə | 0,61 | e |
| m | 0,62 | n |

* 21 de perechi rivale reciproce, între care e–ə, m–n, ʃ–ʒ, tʃ–ʃ, ts–tʃ, s–tʃ și o–u;
* niciun fonem nu este rar sub pragul de 5 unități. dʒ (5), ʒ (7) și g (8) sunt la limită și sunt raportate cu IC.

### 14.4 Rezoluțiile și limita fizică (cerința 8)

* **Analitic** (`resolution_study.json`):
  * T_min(k) = c_k · W, iar semilățimea lobului este b / W. Măsurarea derivatei de ordin k este fizic imposibilă
    când T · Δf < c_k · b;
  * Blackman-Harris: c·b = 3,0 / 4,0 / 5,0 pentru panta / curbura / derivata a treia a frecvenței;
  * Hann: 1,5 / 2,0 / 2,5;
  * tabelul complet are 1 536 de rânduri: 4 ferestre × 12 lungimi × 4 hop-uri × 2 mărimi × 4 ordine.
* **Empiric** (salve sintetice cu pantă cunoscută; câte o fereastră pe rând; Blackman-Harris și Hann):
  * **0 măsurători acolo unde limita prezice imposibilitate**;
  * din 35 de configurații posibile, 24 sunt măsurate, iar 23 dintre ele au panta corectă;
  * 11 configurații posibile nu sunt măsurate, din cauza adecvării sau a pragului n_eff (conservator).
  * În configurația rulării (4–64 ms), durata componentelor scurte scade cu mediana 0,93×. în 10 configurații
    componentele de 10–20 ms dispar din cauza `UNRESOLVED` (§14.6).
* **TRAIN** (`coverage_by_duration`). Mediana duratei unei componente este 6–9 ms la orice fereastră.
  Ponderea componentelor cu panta fizic nemăsurabilă:

| fereastra | internal | isolated | context |
|---|---|---|---|
| 8 ms | 44 % | 45 % | 35 % |
| 16 ms | 77 % | 74 % | 70 % |
| 32 ms | 83 % | 81 % | 75 % |
| 64 ms | 95 % | 95 % | 90 % |

  Panta este măsurată la 0,4–11 % din componente la 16–64 ms. **Nicio pantă nu este măsurată sub limită.**

### 14.5 Incertitudine, fază, armonice

* **Inventarul incertitudinii**, pe 227 de familii (trăsături de eveniment + agregați):

| statut | trăsături |
|---|---|
| PROPAGATED | 17 862 |
| BOUNDED (ordini) | 14 238 |
| DISCRETE | 6 247 |
| IS_UNCERTAINTY | 15 081 |
| UNDETERMINED | 25 850 |
| SE_NAMED_MISSING | 0 |

  112 familii nu au SE propagată și relațiile lor sunt UNCERTAINTY_UNDETERMINED: 54 de descriptori agregați C și 58 de familii de eveniment (forme, contoare, coerențe, fază, ocupare).
* **Perturbare** (3 semnale × 12 realizări, 30 dB):
  * 808 trăsături comparate: 346 CONSISTENT, 462 OVERESTIMATED (conservator), **0 UNDERESTIMATED**;
  * 1 209 relații comparate: 251 CONSISTENT, 958 OVERESTIMATED, **0 UNDERESTIMATED**;
  * raportul median dispersie / SE: 0,15–0,17 pentru frecvențe, 0,44–0,49 pentru niveluri și 0,9 pentru pante (cele mai strânse);
  * un set de componente instabil (glide, isolated, 32 ms) este exclus și raportat.
* **Faza** (TRAIN-run, audit sintetic):
  * `phc`, `gd`, `gd_on`, `gd_off` și `gd_sd` nu sunt mișcate de nicio transformare acolo unde sunt măsurate. Se pierd însă uneori (componenta dispare) sub zgomot de 10 dB, reverberație, suprapunere și schimbarea rezoluției;
  * `rph_angle` este sensibil la polaritate, microfon, telefon, ecou și reverberație;
  * `rph_R` este sensibil la ecou, reverberație și suprapunere;
  * `phv`, `phj`, `tphj` și `apc` sunt sensibile la deplasarea originii (grila cadrelor), canal și zgomot de 30 dB. Sunt marcate **RECORDING_SENSITIVE** și nu sunt recompensate în nicio cale;
  * dependența de rezoluție: `tphj` 1,0, `phv` 0,74, `phj` 0,42, `apc` 0,21; `phc` și `gd` 0.
* **Armonice**:
  * fracția armonică este 13–21 % la 32–64 ms (nul 5 %; z 4,7 / 8,0 la 64 ms);
  * înclinarea seriei pentru /a/: −1,9 … −3,4 dB/oct, cu fundamentala lipsă în 19–32 % din segmentele armonice;
  * **intonația** este aproape mereu nemăsurabilă (81–100 % din segmentele armonice), din aceeași limită fizică a pantei;
  * **apariția / dispariția periodicității** pe treimi depășește șansa la 17 din 96 de teste după BH (a, e, o, n, m, u, l, ɨ; mai ales în context). Testul binomial tratează segmentele ca independente în unitate, deci este exploratoriu;
  * **componente aperiodice recurente**: /s/ 5,0–5,7 kHz și 6,3–7,1 kHz (q ≤ 3·10⁻³, 46–56 de unități); /a/ 1,41–1,59 kHz; /e/ 4 benzi (context, 64 ms);
  * **co-evoluția**: perechile aproape întregi vs departe de întreg au `fco` 0,71 vs 0,72 (611 / 430 de perechi). Raportul instantaneu este măsurabil doar pe 9 / 10 perechi, deci nu se poate decide.

### 14.6 Limitări rămase (detaliate în `LIMITARI.md`)

* **Limitarea etapei C, nemodificată.** `tracking.mark_unresolved` ia dovezi și din ferestrele lungi, iar
  benzile laterale FM ale unei glisări rapide la 128 / 240 ms marchează `UNRESOLVED` punctele ferestrelor scurte.
  În configurația rulării (4–64 ms) efectul este moderat: duratele scad, de exemplu 142 vs 156 ms la 4 ms.
  Corecția ar schimba etapa C și cere aprobarea ta.
* Limitele de margine sunt conservatoare: o margine nedemonstrată extinde limita până la primul punct curat.
  Conservatorismul face aproape toate ordinile de apariție nedecidabile pe vorbire.
* Pantele, curburile, intonația și relațiile dintre derivate sunt fizic nemăsurabile pe majoritatea componentelor reale: este o limită a
  datelor (durate de 6–9 ms), nu a codului.
* Unitatea este înregistrarea, iar unitățile reținute sunt compromise. `confirmed_speaker` este verificat numai sintetic.

### 14.7 Teste, audit, reconstrucție, timp

* Suita completă: **542 trecute, 3 omise** (CUDA / compilator / ffmpeg), 0 eșecuri, 19 min pe un fir. Testele D4 sunt 42 în `test_stage_d4.py`.
* `stage-d-audit --seeds 5 --calibration-sims 200`: **115 / 115** verificări (D3: 110). Cele 5 noi:
  * câștigul nu mișcă faza;
  * originea timpului nu mișcă `rph`, coerența și întârzierea de grup;
  * toate proprietățile de fază sunt auditate;
  * dependența de rezoluție este raportată;
  * nicio SE nu este anti-conservatoare.

  Bootstrap-ul pereche respinge, pe 200 de simulări per scenariu:

| scenariu | respingeri |
|---|---|
| nul | 5,0 % |
| AR | 5,5 % |
| asimetric | 5,0 % |
| dezechilibrat | 4,0 % |
| aproape de zero | 4,5 % |
| efect real | 100 % |

* `verify` (FFT / STFT): PCM recuperat exact după rotunjire în Float32 și Float64; SNR 301 dB (FFT) și 312 dB (STFT) în Float64.
* Timp, CPU, 4 procese:

| pas | timp | memorie |
|---|---|---|
| extragerea evenimentelor D4 (97 de surse, 3 procese) | 2 857 s | 420 MB |
| analiza TRAIN de la zero | 1 412 s | ≤ 1,42 / 1,48 GB (principal / copii) |
| perturbare + fază + studiul rezoluțiilor | 290 s | |
| RESUME complet | **54 s** | |
| RESUME după corecția din `resolution_study.py` (numai faza ei recalculată) | 202 s | |

  25 din 26 de fișiere de ieșire sunt identice octet cu octet cu rularea completă. `summary.json` diferă numai prin timpii fazelor.

### 14.8 Comenzi PowerShell (D4)

```powershell
# teste D4 și suita completă
python -m pytest -q tests\test_stage_d4.py
python -m pytest -q

# auditul matematic (115 verificări) și reconstrucția FFT / STFT
python -m phonolab stage-d-audit --output runs\audit-etapa-d4.json --seeds 5 --calibration-sims 200
python -m phonolab verify --device cpu --output runs\reconstructie-d4.json

# evenimentele D4 (cache nou: formatul D4 nu reutilizează cache-ul D2) și analiza cu checkpoint
python -m phonolab stage-d --dataset D:\date\dataset_foneme --event-cache runs\evenimente-d4 `
    --events runs\evenimente-train-d4.npz --context-table runs\context-c6.npz `
    --output runs\etapa-d4 --unit-mode source_recording --workers 4 --bootstrap 100 --test-bootstrap 199 `
    --top 40 --relation-budget 6000 --checkpoint runs\etapa-d4-checkpoint --harmonic-rounds 20

# reluare: refolosește toate fazele compatibile; o fază cu alt cod este recalculată
python -m phonolab stage-d --events runs\evenimente-train-d4.npz --context-table runs\context-c6.npz `
    --output runs\etapa-d4-reluare --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d4-checkpoint

# un buget mai mare continuă căutarea din registru, fără a reevalua nimic
python -m phonolab stage-d --events runs\evenimente-train-d4.npz --context-table runs\context-c6.npz `
    --output runs\etapa-d4-buget --unit-mode source_recording --workers 4 --checkpoint runs\etapa-d4-checkpoint `
    --relation-budget 12000
```

Cu `--workers > 1`, setează înainte `$env:OMP_NUM_THREADS = "1"`.

**L12 (DSR-28, DSR-31).**

- **Moduri.** Fiecare `--mode` este o cheie pe rând; clusterele sunt stocate într-o listă indexată după rând. Înainte de L12, un mod cerut de două ori adăuga clusterele fiecărui rând de două ori. Astfel, de la al doilea segment, rândurile purtau clusterele altui segment, iar numărul de rânduri rămânea același. Comportamentul ales este **refuzul explicit**, nu deduplicarea:
  - un mod repetat, o listă goală sau un mod necunoscut este refuzat (`context.check_modes`) de `collect_events`, `measure_context` și de comenzile `stage-d` și `context`;
  - refuzul are loc înainte de citirea corpusului și înainte de crearea vreunui cache.

  Un tabel `--events` scris de codul vechi cu un mod repetat (mai multe intrări de clustere decât rânduri) este refuzat la încărcare și de `analyze`. Trebuie recolectat.
- **Bugete.** Bugetele (`--bootstrap-budget`, `--relation-budget`, `--chain-budget`, `--lazy-budget`, `--continue-search`, `--held-out-features`, `--group-budget`, `--rare-*`) sunt întregi ≥ 0. `--exploration` este o fracție finită din [0, 1]. O valoare negativă este refuzată de parser și, în API, de `analyze`, `cancellation`, `RelationLedger.plan` și `collect_events`, înainte de orice evaluare și scriere.
- **Bugetul 0.** Este valid: zero evaluări în familia respectivă, iar o cerere ulterioară cu buget pozitiv continuă de la același cursor.
- **Blocul de planificare.** Un bloc explicit este un întreg ≥ 1. Când lipsește, blocul este bugetul; pentru bugetul 0 este `ANALYSIS_DEFAULTS["relation_budget"]`. Raportul păstrează sursa în `summary.schedule_block_source`. Înainte de L12, `cancellation(budget=0)` fără bloc repeta aceeași stare a planificării la nesfârșit.

**L13 (DSR-22, inclusiv AC-33).** O rezoluție este identificată de fereastra ei `(eșantioane, rată)`.
- **Eticheta.** Numele unei proprietăți poartă `res{etichetă}`, cu eticheta `eșantioane × 1000 / rată` în format `:g` (`phonolab.reslabels`). O etichetă întreagă (`res16`) rămâne neschimbată, iar o fereastră fracționară are o etichetă zecimală. Exemple:
  - 136 de eșantioane la 16 kHz → `res8.5`;
  - 352 de eșantioane la 44,1 kHz → `res7.98186`.
- **Înainte de L13.** Consumatorii recunoșteau numai `res\d+`:
  - analiza armonică și perechile ei (`lr` și coevoluția) omiteau rezoluțiile zecimale, iar la 44,1 kHz le omiteau pe toate;
  - acoperirea după durată (`coverage_by_duration`) le omitea și ea;
  - calibrarea perturbațiilor (`perturbation_sensitivity`) nu le aplica masca de stabilitate a numărului de componente, astfel că realizările cu un alt număr de componente intrau în aceeași coloană `crank`;
  - auditul fazei nu le citea.
- **Acum.** Toți acești consumatori folosesc același parser (`reslabels.COMPONENT_NAME` / `RES_TOKEN`), iar sortarea se face după valoare.
- **Fereastra exactă.** Acoperirea după durată primește fereastra exactă a fiecărei etichete din configurația înregistrată și din ratele rândurilor (`reslabels.resolution_windows`). Raportul conține `window_s = eșantioane / rată`, `windows` și limita GLS a pantei pentru acea fereastră. O etichetă rotunjită care ar numi două durate diferite este refuzată.
- **Limită rămasă.** Rotunjirea duratelor la `hop_s` în acoperire rămâne aceeași ca înainte; L13 nu o modifică.
