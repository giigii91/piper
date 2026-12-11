# Remedierea etapei B (după verificarea commit-ului 216a2e7)

Patru probleme semnalate la aprobarea condiționată a etapei B. Versiunea rămâne 2.6.2, pentru ca RESUME să accepte jurnalele existente.

## 1. `speakers.py`: o identitate ambiguă nu se mai atribuie

**Defectul.** `audio_match_source_group` accepta primul candidat peste prag. Ceilalți candidați din același grup (același vorbitor) nu erau scorați, deci marja față de al doilea cel mai bun clip nu era verificată.

**Remedierea.**
- Fiecare segment este comparat cu **toți** candidații. Scurtătura de grup a fost eliminată.
- Potrivirea este unică doar dacă `cel_mai_bun ≥ min_correlation` **și** `al_doilea ≤ cel_mai_bun − margin`. Altfel segmentul rămâne nelegat cu motivul `ambiguous_audio_match` (sau `ambiguous_audio_match_same_client`). Corelația celui de-al doilea candidat apare în raport (`runner_up_correlation`) și în CSV (`speaker_link_runner_up`).
- Segmentele sub `--min-match-seconds` (implicit 0,025 s) nu se leagă doar prin audio (`segment_too_short_for_audio_match`).
- `--verify-audio all` verifică audio și pentru legăturile textuale:
  - un clip unic diferit de cel declarat dă conflictul `audio_contradicts_textual_evidence`;
  - o legătură textuală neconfirmată de audio primește nota `textual_link_not_confirmed_by_audio`;
  - o potrivire în afara clipurilor aceluiași vorbitor primește nota `audio_match_outside_clips_of_same_speaker_value`.
- Mai multe dovezi textuale care indică clipuri diferite dau conflictul `evidence_names_different_clips`, iar segmentul nu este legat.

**Teste** (`tests/test_stage_b_fixes.py`):
- regresia scurtăturii de grup;
- clipuri foarte asemănătoare (corelație ≈ 0,98 între ele) → ambiguu, nelegat;
- segmente scurte → nelegate;
- dovezi contradictorii în același grup, cu `--verify-audio all` → conflict.

## 2. `negatives.py`: `--update` nu mai poate muta un grup între partiții

**Defectul.** La `--update`, grupurile noi primeau roluri independent de cele existente, iar parametrii importului nu erau comparați cu cei inițiali.

**Remedierea.** `_check_update` refuză actualizarea („import into a new directory instead”) dacă:
- se schimbă un parametru fix (`format`, `seed`, `fractions`, `folds`, `sample_rate`, `chunk_seconds`). Comparația se face cu manifestul și se verifică și pe rândurile existente: fragmentare și pasul fragmentelor, rata WAV, `resampled_from`;
- un grup existent ar primi alt rol. Rolul declarat al unui grup cu fold-uri amestecate se compară prin maxim, aceeași regulă ca la import;
- un grup existent acoperă deja mai multe roluri;
- `transcript.txt` a fost editat și diferă de `negative_role`;
- fișiere ale importului lipsesc de pe disc sau nu mai sunt selectate;
- s-a schimbat selecția (licență, includeri, etichete excluse).

Înainte de scriere, o verificare defensivă confirmă că niciun grup de independență nu traversează partițiile. Manifestul (versiunea 2) păstrează parametrii, selecția și istoricul actualizărilor. Raportul conține `update_checks`.

**Teste:**
- actualizare ESC-50 validă;
- mutarea rolului unui grup, refuzată;
- schimbarea fiecărui parametru (test parametrizat);
- manifest vechi (v1);
- partiții editate manual;
- fișiere șterse;
- rol declarat diferit.

**După L09 (ST-18, ST-24).**
- Numele fișierelor sunt injective: două surse care se normalizează la același nume (`a b.wav` și `a_b.wav`, `A.wav` și `a.wav`) primesc fiecare sufixul `-<12 cifre hex din SHA-256 al căii relative>`. Numele fără coliziune nu se schimbă.
- O generație se scrie complet în `.negatives-staging`, se confirmă prin `COMMIT.json` scris atomic, apoi se mută în loc. O întrerupere înainte de confirmare lasă neatinsă generația anterioară; după confirmare, importul următor termină mutările.
- `transcript.txt` este derivat din `transcript.csv`. Manifestul (versiunea 3) păstrează SHA-256 al fiecărui fișier.
- La `--update`, rândurile existente sunt verificate în ambele direcții. Un fișier lipsă sau modificat este scris din nou din sursă. Rândurile care împart un fișier (coliziunea veche) sunt importate din nou sub nume distincte. Fișierele pe care nu le descrie niciun rând sunt mutate în `.negatives-orphans`, nu șterse. O sursă care nu mai poate fi recitită oprește actualizarea; rândul ei nu este eliminat în tăcere.
- Licențele FSD50K sunt identificate exact (familie, versiune, jurisdicție). `CC-BY-NC` acceptă numai BY-NC, nu ND sau SA. O licență lipsă (`missing_license`) sau necunoscută (`unknown_license`) este raportată explicit.
- Comanda `--update` cu `transcript.txt` editat (altă partiție decât `negative_role`) este refuzată ca înainte. Un rând de transcriere lipsă este refăcut din rândul detaliat.

## 3. `dataset_audit.py`: stări INDEPENDENT / NOT_INDEPENDENT / UNVERIFIED

**Defectul.** Lipsa suprapunerilor de ID-uri și de hash-uri PCM era raportată ca independență. Aceeași înregistrare convertită (alt format, altă rată, alt câștig) sau tăiată altfel are însă alt hash.

**Remedierea.**
- **Amprentă de conținut** (`phonolab/audio_fingerprint.py`, în stilul Haitsma–Kalker):
  - semnalul este reeșantionat la 8 kHz; cadre de 32 ms cu pas de 2 ms; 33 de benzi logaritmice între 250 și 3500 Hz; 32 de biți per cadru;
  - biții provin din diferențe de energie, deci sunt invarianți la câștig și robuști la reeșantionare, recuantizare și MP3;
  - pragurile implicite: BER ≤ 0,2 și suprapunere ≥ 0,08 s.
  - **Potrivirea după L08** (ST-06, ST-17, ST-26; detaliile în docstring-ul modulului):
    - se compară numai codurile *comparabile*: cadre puternice cu cod diferit de 0 și de 0xFFFFFFFF;
    - numărătorile pe înregistrare vin din diferențe de sume prefixate, iar o amprentă vidă oriunde în lot nu mai oprește auditul;
    - candidații sunt coduri identice sau la un bit distanță, care votează un decalaj;
    - se verifică cel mult `--max-alignments` alinieri (implicit 50) pe înregistrare; peste buget, căutarea este raportată incompletă;
    - verificarea este locală, pe ferestre de suprapunerea minimă, cu regiunea comună și pozițiile ei în ambele înregistrări;
    - o regiune care se potrivește cu ea însăși la un decalaj fără eșantioane comune (conținut repetitiv, de exemplu un ton pur) este neconcludentă, nu dovadă.
- **Niveluri verificate față de corpusurile anterioare** (`--previous-audit`):
  - `pcm`: hash exact;
  - `content`: amprentă, adică conversii și tăieturi suprapuse;
  - `source_recordings`: identitatea înregistrării-sursă, din metadate (`stem:<clip>`) sau din sursa declarată;
  - `persons`: aceeași persoană.
- **Starea fiecărui nivel și starea globală:**
  - `NOT_INDEPENDENT` dacă cel puțin un nivel găsește o suprapunere dovedită (după L08b: hash PCM identic, persoană sau înregistrare-sursă comună; o regiune acustică aproximativă singură nu este dovadă);
  - `UNVERIFIED` dacă un nivel nu poate fi verificat (un fișier de amprente vechi v1, înregistrări mai scurte decât suprapunerea minimă, înregistrări fără sursă sau vorbire fără persoană);
  - după L08, tot `UNVERIFIED` și pentru: un domeniu fără înregistrări, un istoric fără hash-uri PCM, parametri de amprentare diferiți, înregistrări numai cu coduri necomparabile, căutări incomplete și regiuni neconcludente. Fiecare nivel raportează câte înregistrări erau eligibile, câte au fost comparate efectiv și câte au rămas neverificate;
  - `INDEPENDENT` numai dacă toate nivelurile sunt verificate și curate.
  - `test_independent_of_previous` este adevărat numai pentru `INDEPENDENT`.
- **Scurgeri între partițiile aceluiași corpus:** `leakage.content_overlaps_across_splits` (perechile, fiecare cu `evidence`) și, după L08b, verdictul `leakage.audio_across_splits` (niveluri `pcm` și `content`, aceleași stări, pe partițiile declarate).
- **După L08b (N-5): interpretarea dovezilor.**
  - Copia PCM exactă (hash identic al înregistrărilor întregi) este dovadă: `NOT_INDEPENDENT`, și când analiza acustică a copiei este neconcludentă.
  - O regiune acustică aproximativă (BER ≤ `max_ber` pe ferestre de `min_overlap_seconds`) este un candidat neconfirmat (`evidence = unconfirmed_acoustic_candidate`): păstrat cu pozițiile și BER pentru investigație, lasă nivelul `UNVERIFIED` (motiv `unconfirmed_acoustic_candidates`) și nu este numit „același conținut audio”.
  - O căutare incompletă rămâne `UNVERIFIED` (motiv `incomplete_search`), cu alinierile verificate, cele candidate și motivul opririi (`alignment_budget_reached`).
  - Fiecare verdict are o concluzie în cuvinte (`conclusion`): dovada, motivele pentru care independența rămâne neverificată sau metodele și populația verificate complet.
  - Pragurile de detecție nu s-au schimbat. Consecință: o conversie sau o tăietură suprapusă a unui audio folosit este găsită și localizată, dar rămâne `UNVERIFIED`, nu `NOT_INDEPENDENT`; confirmarea ei cere un criteriu definit și calibrat separat.
- **Fișiere scrise:** `dataset-fingerprints.npz` (amprentele) și `dataset-fingerprints.json` (versiunea 2: înregistrări, partiții, persoane, surse, parametrii amprentei).

**Teste:**
- corpus independent;
- corpus neverificabil;
- audio convertit și tăieturi suprapuse;
- aceeași sursă în alt format;
- înregistrări scurte și fișier de amprente vechi;
- MP3 prin ffmpeg;
- scurgere între partiții.

## 4. Metadatele corpusului construit

**Defectul.** Numele `speaker1`, `speaker2` … erau tratate ca nume de clipuri Common Voice. Legătura reală se află în metadatele corpusului construit.

**Remedierea** (`phonolab/corpus_links.py`, opțiunea `--corpus` a comenzii `speakers`):
- Se citesc:
  - `state.json`: asocieri cheie–valoare și liste, recunoscute după valori;
  - `segments_info.csv`: delimitator detectat automat. Coloanele fișier, înregistrare, vorbitor, etichetă, început și sfârșit sunt detectate după valori. Unitatea de timp (s sau ms) este verificată prin audio;
  - înregistrările originale din `_work/corpus`;
  - fișierele TextGrid, în format lung, scurt și UTF-16.
- **Lanțul de dovezi:**
  - *segment → înregistrare:* `segments_info`, verificat prin audio la timpul declarat ± 0,05 s. Alternativ, căutare audio în toate înregistrările, cu marjă, `textgrid_interval` (dovadă slabă, numai dacă este unică) sau `state_json`;
  - *înregistrare → clip:* numele înregistrării, `state_json` sau un fragment audio de până la 4 s, cu candidații filtrați după cuvintele din TextGrid.
- Contradicțiile devin conflicte, iar segmentul nu este legat. Etichetele care diferă de TextGrid primesc nota `label_differs_from_textgrid`.
- Rezultatul este scris în `corpus-links.csv` și într-o secțiune a raportului.
- **După L10 (ST-19, ST-22):**
  - *eșantioane:* `--time-unit samples` (sau unitatea recunoscută automat) citește fiecare rând la rata propriei înregistrări-sursă (antetul WAV sau decodorul): 1 600 de eșantioane la 16 kHz și 4 410 la 44,1 kHz sunt amândouă 0,1 s. Ratele folosite sunt în `time_unit.source_rates`; o sursă fără rată determinabilă (de exemplu înregistrarea lipsește) rămâne fără timp, cu motivul în `time_unit.rate_unknown` și în coloana `time_unknown_reason`;
  - *modul automat:* o unitate (s, ms sau eșantioane) explică un rând numai dacă audio este găsit la începutul declarat și durata declarată se potrivește cu segmentul (ambele în toleranța `tolerance_seconds`). Egalitatea între unități dă `ambiguous`, iar o unitate majoritară care lasă rânduri explicate numai de alta dă `conflicting`; în ambele cazuri nu se folosesc timpi;
  - `corpus-links.csv` are coloanele `declared_start_seconds`, `declared_end_seconds`, `time_basis` (`s`, `ms`, `samples@<rată>`), `time_unknown_reason` și `position_basis` (`declared_time`, `whole_recording_search`, `audio_search_all_recordings`, `textgrid_interval`);
  - *TextGrid:* indicii structurali (`item [1]:`, `intervals [3]:`) sunt recunoscuți numai în afara șirurilor între ghilimele; etichetele `a[1]`, `[]` și numele de tier `phones[2]` rămân întregi și distincte de `a`.

**Teste:** parsare TextGrid; corpus construit cu `speakerN`, `state.json` și `segments_info.csv` cu `;` și milisecunde; corpus fără `state.json` (cu fallback audio); contradicții și etichete suspecte.

## 5. Rezultate măsurate (CPU)

- `tests/test_stage_b_fixes.py`: 23 de teste trec. Cele 20 de teste inițiale ale etapei B trec neschimbate.
- Benchmark `speakers` (160 de clipuri, 5120 de segmente), în `rezultate-2.1/etapa-B/speakers-benchmark-160clipuri-5120segmente-remediere.json`:
  - toate segmentele legate, 0 conflicte, 40 de persoane, repartizare 24/8/8;
  - legare 268,3 s, față de 71,5 s înainte: fiecare candidat este acum scorat;
  - audit 6,1 s.

## 6. Comenzi PowerShell

```powershell
# Legarea prin metadatele corpusului construit (state.json, segments_info.csv, _work\corpus, TextGrid)
python -m phonolab speakers --dataset .\foneme --corpus D:\corpus-construit `
  --common-voice "$cv\validated.tsv" --common-voice "$cv\invalidated.tsv" --common-voice "$cv\other.tsv" `
  --clips "$cv\clips" --verify-audio all --report runs\speakers-corpus
Get-Content runs\speakers-corpus\speakers-report.md -Encoding UTF8
Import-Csv runs\speakers-corpus\corpus-links.csv | Select-Object -First 20
#   coloane cu nume neobișnuite:  --segments-columns '{"file":"seg","recording":"src","start":"t0","end":"t1"}' --time-unit ms

# Actualizarea unui import negativ (refuzată dacă s-ar schimba rolul unui grup sau parametrii)
python -m phonolab negatives --format esc50 --source D:\date\ESC-50-master --output .\negative\esc50 `
  --accept-license "CC BY-NC 3.0" --update

# Independența față de corpusurile deja folosite (stări pe niveluri)
python -m phonolab dataset-audit --dataset .\corpus-final-nou --output runs\audit-final `
  --previous-audit runs\audit-dataset --independence-scope test
$p = (Get-Content runs\audit-final\dataset-audit.json -Raw -Encoding UTF8 | ConvertFrom-Json).previous_use
$p.state; $p.levels
```
