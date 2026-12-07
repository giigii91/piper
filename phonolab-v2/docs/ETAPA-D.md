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
* Regula `REDUCES_UNIT_EFFECT_HELD_OUT` folosește bootstrap separate pentru relație și intrări. Este o
  regulă conservatoare de nesuprapunere: o reducere reală, dar mică, poate rămâne
  `REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY`.
* Cu 97 de unități, împărțirea descoperire / reținute (64 / 33) are putere limitată. VALIDATION nu a fost
  folosit deliberat (nu poate fi folosit repetat pentru selecție).
* Nu s-a rulat nimic pe GPU (nu există GPU aici). Etapa D rulează pe CPU și nu modifică niciun kernel CUDA.
  Compatibilitatea SM 5.0 este păstrată pentru că niciun cod CUDA nu a fost atins, nu pentru că a fost
  testată din nou pe hardware.
* Nu s-a făcut nicio descoperire finală, nicio optimizare de predicate și niciun clasificator. Etapele E–J
  nu au fost începute.

