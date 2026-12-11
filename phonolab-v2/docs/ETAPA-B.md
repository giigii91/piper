# Etapa B — identitatea reală a vorbitorilor și verificarea datasetului

Strategia invarianților ([arhitectura](ARHITECTURA-INVARIANTI.md)), etapa B. Versiunea pachetului rămâne `2.6.2`, iar revizia algoritmului rămâne `2.6.2-adaptive-optimizer`, ca jurnalele de cercetare existente să se poată relua: etapa B nu schimbă algoritmul de cercetare. Etapa se identifică prin `phonolab.STRATEGY_STAGE = "invariants-B"`, înscris în toate rapoartele noi.

## 1. Ce s-a implementat

### 1.1 Vorbitorii reali: `phonolab speakers` (`phonolab/speakers.py`)

**Ce face.** Leagă fiecare segment fonetic de clipul Common Voice din care provine și, prin tabelele originale, de contul de contribuitor `client_id`.

**Tabelele citite:** `validated.tsv`, `invalidated.tsv`, `other.tsv`, `train.tsv` …, atât formatul vechi, cât și cel nou al antetului. Coloanele obligatorii sunt `client_id` și `path`.
- Un clip care apare cu `client_id` diferiți în tabele diferite este un **conflict**: clipul este eliminat din index și raportat, nu ales.

**Dovezile se colectează toate**, nu doar prima găsită. Dovezi care numesc clipuri diferite înseamnă conflict.
1. `metadata:<coloană>`: `path`, `source_wav`, `recording`, `clip`, `source_clip` sau `source_path` din `transcript.csv` numește un clip.
2. `speaker_column`: valoarea `speaker` este chiar numele clipului. Este cazul corpusului dumneavoastră, unde cei 161 de identificatori sunt înregistrări-sursă.
3. `file_name_prefix`: numele fișierului segmentului începe cu numele clipului urmat de un separator.
4. `audio_match` (opțional, cu `--clips`): forma de undă a segmentului este găsită într-un **singur** clip candidat.
   - Măsura este similaritatea cosinus a segmentului cu fereastra cea mai bine aliniată a clipului, după decodarea clipului la rata lui nativă și reeșantionarea polifazică la rata segmentului.
   - Pragul implicit este 0,99, iar distanța față de al doilea candidat 0,05. Ambele valori se înscriu în raport.
   - Doi candidați apropiați înseamnă `ambiguous_audio_match`, nu o alegere.
   - Candidații se restrâng după `word`/`sentence` când acestea există. Peste `--max-candidates` segmentul rămâne nelegat cu motivul raportat; nu se trunchiază în tăcere.
   - Clipul găsit pentru un identificator-sursă este încercat primul pentru celelalte segmente ale aceluiași identificator (`audio_match_source_group`), tot cu pragul complet.
5. **`client_id` existent în `transcript.csv`**, dacă diferă de cel din tabele, devine conflict.

**Decodare:** WAV direct. MP3, FLAC sau OGG prin `soundfile` (dacă este instalat) sau prin `ffmpeg` (dacă este în PATH), fără resamplarea ffmpeg, la rata nativă.

**Fără invenții.** Un segment fără dovezi rămâne nelegat. Cu `--unlinked-unit source_recording`, segmentul este declarat explicit înregistrare-sursă.

**Aplicare (`--apply`):**
- `transcript.csv` primește `source_client_id`, `source_wav`, `cv_table`, `speaker_gender`, `speaker_age`, `speaker_accents`, `cv_locale`, `speaker_link_evidence`, `speaker_link_correlation` și `speaker_link_offset_seconds`;
- valorile existente nu se suprascriu;
- înainte se face o copie de siguranță `transcript.csv.before-speakers-<hash>`, iar scrierea este atomică;
- fără `--apply` se scrie doar `transcript.proposed.csv` în directorul raportului.

**Repartizare fără scurgeri (`--apply --resplit`).** Golește partițiile declarate (cu copie `transcript.txt.before-resplit-<hash>`), iar încărcarea repartizează apoi grupurile de persoane, întregi, în TRAIN, VALIDATION și TEST.
- Fără `--resplit`, încărcarea strictă **refuză** corpusul dacă aceeași persoană apare în partiții diferite. Este comportamentul corect, deja existent; acum devine vizibil pentru că persoana este cunoscută.

**Raportul** (`speakers-report.json` / `.md`) conține:
- segmentele legate, cu conflicte și nelegate (cu motive), și dovezile pe tip;
- numărul de **persoane (conturi)**, plus segmentele, clipurile, identificatorii `speaker` și fonemele pe persoană;
- persoanele prezente în mai multe partiții declarate;
- sexul și vârsta din metadatele Common Voice.

**Limitarea înscrisă în raport:** `client_id` este un cont de contribuitor. Nu dovedește că un cont este o singură persoană, nici că o persoană are un singur cont.

### 1.2 Unitatea de analiză: `Record.speaker_unit` (`phonolab/dataset.py`)

Fiecare înregistrare are acum `speaker_unit` ∈ {`client_id`, `declared_person`, `source_recording`, `unverified`}:

| unitate | când |
|---|---|
| `client_id` | există `source_client_id`/`client_id` |
| `declared_person` | `dataset.json` sau rândul declară `"speaker_unit": "person"` |
| `source_recording` | declarat explicit |
| `unverified` | implicit |

- Când identificatorii sunt uniți (aliasuri), grupul primește **cea mai slabă** declarație. Un singur alias neverificat face tot grupul neverificat.
- `Dataset.speaker_units` numără unitățile.
- Cercetarea existentă înscrie în `provenance.json` și în `audit.json` (`speaker_analysis`) ce înseamnă „vorbitor” în statisticile ei: `persons`, `mixed` sau `source_recordings_or_unverified`, cu `independent_persons`.
- Identitatea jurnalului nu s-a schimbat, deci jurnalele vechi se reiau.

### 1.3 Exemple negative reale: `phonolab negatives` (`phonolab/negatives.py`)

Importatorii scriu un corpus Phonolab de înregistrări de fundal (`background=true`, fără etichetă), combinabil cu orice corpus de vorbire prin mai multe `--dataset`.

| format | structura citită | licența | grup de independență | roluri |
|---|---|---|---|---|
| `esc50` | `meta/esc50.csv`, `audio/` | CC BY-NC 3.0; refuz fără `--accept-license "CC BY-NC 3.0"` | clipul Freesound sursă (`src_file`) | fold-urile oficiale: 1–3 descoperire, 4 validare, 5 final (configurabil) |
| `fsd50k` | `FSD50K.ground_truth/{dev,eval}.csv`, `FSD50K.{dev,eval}_audio/`, `FSD50K.metadata/*_clips_info_FSD50K.json` | **per clip**, identificată exact din URL (familia exactă, versiunea, jurisdicția: `CC-BY-NC-3.0` ≠ `CC-BY-NC-ND-3.0` ≠ `CC-BY-NC-SA-3.0`); `--accept-license CC-BY-NC` acceptă exact familia, în orice versiune, `CC-BY-NC-3.0` numai versiunea; licență lipsă sau necunoscută raportată explicit (L09); fără fișierul de licențe, refuz | autorul (`uploader`) | dev/train descoperire, dev/val validare, eval final |
| `musan` | `noise/*/`, `music/*/` (niciodată `speech/`) | fișierul `LICENSE` din fiecare director, obligatoriu; acceptare `musan-per-directory` | fișierul | hash determinist |
| `folder` | `<categorie>/**/*.wav` sau `manifest.csv` (`file, category[, group, license, attribution, role]`) | `--license` sau coloana `license`, obligatorie | declarat sau fișierul | declarat sau hash determinist |

**Vorbire și voce excluse implicit.**
- FSD50K: etichetele de vorbire, cânt și voce, inclusiv strămoșul `Human_voice`, plus `Chatter` și `Crowd`.
- MUSAN: muzica cu voce, precum și muzica fără adnotarea vocii.
- **Sunetele vocale umane non-verbale** (râs, plâns, tuse, strănut, respirație, sforăit) sunt excluse implicit, pentru că pot conține segmente asemănătoare fonemelor. `--include-human-vocal` le adaugă ca grup separat, marcat `human_vocal`.

**Roluri.** Descoperire (TRAIN), validare (VALIDATION) și final (TEST).
- Partiția oficială a corpusului se folosește când există; altfel rolul vine dintr-un hash determinist al grupului.
- Un grup cu roluri oficiale diferite (de exemplu un autor FSD50K cu clipuri în dev și în eval) este mutat **întreg** în rolul cel mai târziu.
- Un grup nu traversează niciodată rolurile, iar adăugarea de fișiere (`--update`) nu mută fișierele existente.

**Audio.**
- Implicit fișierele se copiază neschimbate (hash-ul se păstrează).
- `--chunk-seconds` taie felii consecutive, exacte (PCM identic, verificat în teste).
- `--sample-rate` reeșantionează, cu rata originală înscrisă.

**Pentru fiecare fișier se păstrează:** licența, atribuirea, fișierul-sursă, grupul, categoria, etichetele și rolul. Raportul `negatives-report.json` conține fișierele, grupurile, categoriile și licențele pe rol, excluderile cu motive și exemple, și grupurile mutate.

### 1.4 Auditul datasetului: `phonolab dataset-audit` (`phonolab/dataset_audit.py`)

Încarcă corpusul nestrict, ca să raporteze conflictele în loc să se oprească. Scrie trei fișiere.

`dataset-audit.json` / `.md` conține:
- **Identitatea:**
  - unitățile;
  - nivelul analizei, cu declarația explicită. Fără persoane confirmate, raportul spune: „analiză între înregistrări-sursă …, NU între persoane independente”;
  - pe partiție: fișiere, înregistrări-sursă, persoane și identificatori care nu sunt persoane.
- **Scurgeri:** conflictele raportate de încărcare; persoane, surse și audio duplicat în mai multe partiții.
- **Etichetele:**
  - fișiere, surse și persoane pe partiție;
  - repetiții pe unitate;
  - etichete sub numărul minim de unități independente (`--min-units`, implicit 3);
  - etichete lipsă pe partiții.
- **Durate** pe etichetă (cuantile) și valori extreme robuste (|z| > 5 pe MAD), listate, **nu eliminate**.
- **Calitate** (semnalări, nimic eliminat): saturare, aproape liniște, DC, energie scăzută dominantă, durată extremă, aliniere incertă (`ctc_confidence`). Distribuțiile pe etichetă includ energia la margini și energia scăzută la început și sfârșit, ca indicii de segmentare.
- **Condiții:** condiție, emoție, sex și vârstă pe persoană.
- **Negative:**
  - fișiere, grupuri, categorii, licențe și secunde pe partiție;
  - grupuri care traversează partițiile; fișiere fără licență;
  - acoperirea categoriilor cerute (`--expect-negatives`; implicit tastatură, mouse, foșnet, clic, ciocănit, vânt, ploaie, motor, ventilator, zgomot, muzică, liniște), separat pentru descoperire și validare.
- **Independența:** pentru fiecare partiție și etichetă, numărul de unități independente pe trei niveluri (fișier, înregistrare-sursă, persoană) și limita exactă la 0 erori `1 − 0,05^{1/n}`. Ferestrele nu sunt unități.

`dataset-quality.csv` conține variabilele de perturbare per segment: durată, nivel RMS și de vârf, DC, saturare, energia la margini, energia scăzută la început și sfârșit. Sunt păstrate pentru detectarea scurgerilor în etapele următoare și nu sunt terminale ale formulelor.

`dataset-fingerprints.json` conține hash-urile PCM și persoanele pe partiție. Cu `--previous-audit`, un corpus nou este verificat față de corpusurile deja folosite: suprapunere PCM și de persoane în TEST și VALIDATION, plus `test_independent_of_previous`. După L08b, o potrivire acustică aproximativă este raportată ca candidat neconfirmat și lasă independența neverificată (`UNVERIFIED`); numai o dovadă (de exemplu copia PCM exactă) dă `NOT_INDEPENDENT` (docs/REMEDIERE-B.md). Acesta este mecanismul pentru **corpusul final nou, neatins**, cerut la completarea 11.

## 2. Teste și rezultate măsurate (CPU, mediul de dezvoltare)

Suita completă: **288 passed, 3 skipped, 15 subtests passed (CPU, Linux, 90 s)**. pyflakes este curat pe `phonolab` și `tests`.

`tests/test_stage_b.py` conține 20 de teste:
- tabelele Common Voice (format vechi și nou, conflicte, antet invalid);
- legarea textuală fără invenții;
- potrivirea audio unică;
- clipuri identice → ambiguitate, nu alegere;
- dovezi contradictorii și `client_id` existent diferit → conflict;
- aplicarea cu copie de siguranță:
  - încărcarea strictă refuză scurgerea;
  - după `--resplit`, fiecare persoană este într-o singură partiție;
- unitatea `source_recording` pentru segmentele nelegate;
- alinierea (decalajul exact, respingerea audio nelegat);
- **decodarea MP3 reală prin ffmpeg** și potrivirea unui segment tăiat din MP3-ul decodat;
- ESC-50:
  - refuz fără licență;
  - excluderea sunetelor vocale umane;
  - grupul mutat întreg în rolul cel mai târziu;
- FSD50K: vorbire exclusă, licență per clip neacceptată exclusă, autor mutat întreg în rolul final;
- MUSAN: `speech/` neimportat, muzică cu voce sau neadnotată exclusă, director fără `LICENSE` exclus;
- înregistrări proprii: licență obligatorie, felii PCM exacte, `--update` incremental, reeșantionare;
- auditul:
  - persoane, negative, limite, utilizare anterioară;
  - corpus fără persoane → „între înregistrări-sursă”;
  - valori extreme păstrate;
  - conflicte de partiție raportate;
- declarațiile `speaker_unit` și aliasul cel mai slab;
- cele trei comenzi CLI;
- `speaker_analysis` în jurnalul cercetării.

**Măsurătoare de timp** (`bench/speakers_benchmark.py`, CPU cu 4 nuclee; rezultatul complet în `rezultate-2.1/etapa-B/speakers-benchmark-160clipuri-5120segmente.json`):

| | valoare |
|---|---|
| corpus | 160 de clipuri de 4 s la 48 kHz, 40 de conturi (4 clipuri fiecare), 5.120 de segmente de 50–150 ms la 16 kHz |
| segmente fără dovezi textuale | 10 % (512) |
| segmente legate | 5.120 / 5.120, 0 conflicte |
| dintre ele prin audio | 151 căutate în toți cei 160 de candidați + 361 prin clipul grupului |
| persoane găsite | 40 (corect) |
| repartizare după `--resplit` | 24 / 8 / 8 persoane, 0 scurgeri |
| timp de legare | 71,5 s (dominat de cele 151 de căutări complete) |
| timp de audit | 2,6 s |

Exemplele de raport generate sunt în `rezultate-2.1/etapa-B/`.

## 3. Ce NU a fost testat aici

- **Corpusul dumneavoastră real și tabelele Common Voice reale** nu sunt disponibile în acest mediu. Numărul real de persoane din cele 161 de înregistrări-sursă rămâne de măsurat cu comenzile din §5.
- **Arhivele reale ESC-50, FSD50K și MUSAN** nu au fost descărcate. Importatorii urmează structura publicată a acestor corpusuri și sunt testați pe fixturi care o reproduc. Dacă o versiune a arhivei diferă (nume de coloane, directoare), importul se oprește cu un mesaj explicit; nu ghicește.
- **Windows și M1000M:** nimic din etapa B nu folosește GPU. Comenzile sunt scrise pentru PowerShell, dar au rulat doar pe Linux.

## 4. Limitări

- `client_id` este un cont, nu o persoană verificată.
- Potrivirea audio cere clipurile originale. Pentru MP3 trebuie `soundfile` (libsndfile ≥ 1.1) sau `ffmpeg`. Un decodor MP3 diferit de cel folosit la segmentare poate coborî similaritatea; pragul de 0,99 este raportat și configurabil, dar nu se coboară implicit.
- Fără `word`/`sentence` pe segmente, fiecare căutare audio parcurge toți candidații. La mii de clipuri crește `--max-candidates` și timpul (~0,47 s pe căutare la 160 de candidați aici).
- `--resplit` schimbă partițiile, deci identitatea de antrenare. Un jurnal de cercetare existent pe vechile partiții nu se reia pe noile partiții: se pornește o cercetare nouă. Setul TEST vechi oricum nu mai este independent (completarea 11).
- Excluderea vorbirii din FSD50K se bazează pe etichete slabe (weak labels). Un clip cu vorbire neetichetată poate trece; auditul și ascultarea eșantioanelor rămân necesare.
- Categoriile negative cerute sunt verificate prin potrivire de nume (subșir) în categoriile importate; este o verificare de inventar, nu una acustică.
- Pragurile semnalărilor de calitate (saturare 0,1 %, −60 dBFS, DC 1 %, |z| > 5) sunt alegeri de inventar. Nu elimină nimic și nu intră în acceptarea formulelor.

## 5. Comenzi PowerShell

```powershell
Expand-Archive .\phonolab-v2-etapa-B.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pip install soundfile          # decodare MP3 pentru clipurile Common Voice (sau ffmpeg în PATH)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new()
python -m pytest -q
python -m pytest -q tests\test_stage_b.py

# 1) Identitatea vorbitorilor: întâi fără modificări (raport + transcript.proposed.csv)
$cv = "D:\cv-corpus\ro"                  # directorul limbii din arhiva Common Voice originală
python -m phonolab speakers --dataset .\foneme `
  --common-voice "$cv\validated.tsv" --common-voice "$cv\invalidated.tsv" --common-voice "$cv\other.tsv" `
  --clips "$cv\clips" --report runs\speakers
Get-Content runs\speakers\speakers-report.md -Encoding UTF8

# 2) Aplicare (copie de siguranță automată) și repartizare a persoanelor fără scurgeri
python -m phonolab speakers --dataset .\foneme `
  --common-voice "$cv\validated.tsv" --common-voice "$cv\invalidated.tsv" --common-voice "$cv\other.tsv" `
  --clips "$cv\clips" --report runs\speakers-aplicat --apply --resplit
#    segmentele nelegate pot fi declarate explicit înregistrări-sursă:  --unlinked-unit source_recording

# 3) Negative reale (după citirea licențelor)
python -m phonolab negatives --format esc50  --source D:\date\ESC-50-master --output .\negative\esc50 `
  --accept-license "CC BY-NC 3.0"
python -m phonolab negatives --format fsd50k --source D:\date\FSD50K --output .\negative\fsd50k `
  --accept-license "CC0,CC-BY" --chunk-seconds 2
python -m phonolab negatives --format musan  --source D:\date\musan --output .\negative\musan `
  --accept-license musan-per-directory --chunk-seconds 2
python -m phonolab negatives --format folder --source .\inregistrari-proprii --output .\negative\proprii `
  --license "inregistrare proprie" --chunk-seconds 2
#    structura proprie: .\inregistrari-proprii\tastatura\*.wav, .\inregistrari-proprii\mouse\*.wav, ...
#    fișiere noi adăugate ulterior:  aceeași comandă cu --update
Get-Content .\negative\esc50\negatives-report.json -Raw -Encoding UTF8 | ConvertFrom-Json | Select-Object roles, excluded

# 4) Auditul complet al datasetului (vorbire + negative)
python -m phonolab dataset-audit --dataset .\foneme --dataset .\negative\esc50 --dataset .\negative\fsd50k `
  --dataset .\negative\musan --dataset .\negative\proprii --output runs\audit-dataset
Get-Content runs\audit-dataset\dataset-audit.md -Encoding UTF8
$a = Get-Content runs\audit-dataset\dataset-audit.json -Raw -Encoding UTF8 | ConvertFrom-Json
$a.identity.statement
$a.identity.per_split
$a.labels.missing_in_split
$a.negatives.missing_for_discovery
Import-Csv runs\audit-dataset\dataset-quality.csv | Where-Object flags -ne "" | Select-Object -First 30 file,label,flags

# 5) Corpusul final nou: verificarea independenței față de tot ce a fost folosit
python -m phonolab dataset-audit --dataset .\corpus-final-nou --output runs\audit-final `
  --previous-audit runs\audit-dataset
(Get-Content runs\audit-final\dataset-audit.json -Raw -Encoding UTF8 | ConvertFrom-Json).previous_use

# Cercetarea existentă rămâne disponibilă; negativele intră ca înregistrări de fundal:
python -m phonolab train --dataset .\foneme --dataset .\negative\esc50 --results runs\train-cu-negative --device cuda `
  --windows 480 --flows fast --properties complex --histories 1 --full-spectra-only `
  --operators abs,mul,take:0 --depth 2 --experiments 64 --batch-size 8 `
  --joint '{"gradient_check":true,"precision":"float64","hardware_profile":"off"}'
(Get-Content runs\train-cu-negative\audit.json -Raw -Encoding UTF8 | ConvertFrom-Json).speaker_analysis
```

Surse publice (descărcate de dumneavoastră, după verificarea licenței): ESC-50 (github.com/karolpiczak/ESC-50), FSD50K (Zenodo, înregistrarea 4060432) și MUSAN (openslr.org, resursa 17).

Remedierile cerute la aprobarea condiționată sunt descrise în [REMEDIERE-B.md](REMEDIERE-B.md).
