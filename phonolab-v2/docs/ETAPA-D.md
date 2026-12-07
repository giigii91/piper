# Etapa D: ce au în comun fonemele aceleiași unități și ce se schimbă sistematic între ele

Versiunea rămâne **2.6.2** (compatibilitate RESUME). Etapa D separă matematic sursele de variație
(unitate, fonem, durată, poziție, context, interacțiune unitate × fonem) pe proprietățile spectrale ale
evenimentelor individuale. **Nu** este un clasificator, nu face descoperirea finală și nu optimizează
predicate. Nimic din acest document nu este un invariant acceptat.

Nu se folosesc LPC, MFCC, formanți prestabiliți, rețele neuronale, clasificatori comuni sau trăsături
fonetice codificate manual. FFT/STFT complex, reconstrucția, RESUME, independența INTERNAL și
compatibilitatea CUDA SM 5.0 din etapele B/C rămân neschimbate (etapa D nu modifică niciun cod de
măsurare). Etapa 7 CUDA rămâne suspendată. TEST nu a fost folosit; VALIDATION nu a fost folosit deloc.

<!-- RESULTS -->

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

`tests/test_stage_d.py` (19 teste) și `python -m phonolab stage-d-audit` acoperă toate cazurile cerute:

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

<!-- AUDIT -->
