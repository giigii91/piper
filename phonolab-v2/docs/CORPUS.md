# Corpusuri și inventare fonetice în Phonolab 2

Laboratorul formează inventarul de clase din etichetele `phoneme` prezente în TRAIN. Același flux acceptă vocale, consoane, diftongi, segmente cu diacritice IPA și alte etichete definite de corpus. Numărul de etichete se schimbă odată cu datele. `provenance.json` consemnează atât clasele observate în TRAIN, cât și inventarul declarat în întregul corpus.

## Fragmente WAV și metadate

Fiecare corpus pregătit are un fișier `transcript.txt` și un director `wav/`. `transcript.csv` și `dataset.json` sunt opționale. Poți repeta `--dataset` pentru a reuni corpusuri fără să le modifici fișierele.

```text
foneme/
    transcript.txt
    transcript.csv
    dataset.json
    wav/
        1.wav
        2.wav
        3.wav
```

`transcript.txt` folosește UTF-8 și separatorul `|`. Antetul trebuie să includă `file`, `speaker` și `phoneme`. `file` indică o cale relativă în `wav/`. `emotion`, `condition` și `split` sunt opționale. Exemplul arată convenția pentru etichete IPA și pentru o înregistrare de fundal.

```text
file|speaker|phoneme|emotion|condition|split
1.wav|persoana-01|t͡ʃ||normal|train
2.wav|persoana-02|n̥||şoaptă|val
3.wav|persoana-03|||background|test
```

Etichetele sunt aduse la forma Unicode NFC. Semnele IPA, diacriticele și diferențele dintre majuscule și minuscule rămân semnificative. Două transcrieri se reunesc numai dacă sunt identice după NFC sau dacă alegi un alias explicit. Aliasurile sunt exacte, se rezolvă tranzitiv și nu pot forma cicluri. De exemplu, `--label-aliases '{"tʃ":"t͡ʃ"}'` declară o convenție de transcriere pentru corpusul respectiv. O etichetă compusă rămâne o singură clasă dacă apare într-un singur câmp `phoneme`.

`transcript.csv` asociază metadate suplimentare prin coloana `file`. Păstrează `source_client_id`, `recording`, `source_wav` și, dacă este disponibil, `source_row`, pentru a urmări proveniența segmentului. `ctc_confidence`, `quality` și `boundary` pot semnala alinieri incerte, iar `sample_rate` și `bits` sunt verificate față de fișierul WAV. O aliniere marcată ca incertă rămâne identificabilă în raport și poate fi examinată înainte de a folosi scorul pentru o concluzie fonetică.

Rata WAV nativă se folosește implicit. Formatele acceptate includ mono și multicanal, PCM 16, 24 și 32 biți și WAV cu numere în virgulă mobilă. Când alegi `--sample-rate 16000` pentru un WAV de 48 kHz, banda de peste 8 kHz este irecuperabilă din semnalul convertit. Fișierul sursă rămâne disponibil pentru analiză la rata nativă.

## Proveniență și Common Voice

Adaugă `audio_origin` sau `provenance` în `transcript.csv` ori în `transcript.txt` pentru declarații la nivel de fragment. `dataset.json` poate furniza proveniența și furnizorul implicite, precum și limba ori localizarea. O declarație la nivel de fragment are prioritate pentru corpusurile mixte.

| Proveniență | Cum apare în manifest |
| --- | --- |
| `natural` | Înregistrare vocală declarată umană sau fragment dintr-un corpus Common Voice declarat, cu identificator de participant și proveniență a sursei. |
| `tts` | Vorbire declarată sintetizată din text, de exemplu `audio_origin=tts` sau `is_tts=true`. |
| `synthetic` | Semnale de laborator, augmentări sau fragmente marcate explicit drept sintetice. |
| `unknown` | Metadate absente, insuficiente ori contradictorii. `synthetic=false` singur lasă originea necunoscută. |

Pentru Common Voice, folosește o versiune disponibilă a corpusului oficial și pregătește fragmentele cu o aliniere fonetică externă. Laboratorul consumă fragmentele și transcrierea pregătită. În `dataset.json` poți declara furnizorul, de exemplu `{"source_dataset":"mozilla-foundation/common_voice_17_0","language":"ro"}` dacă acestea sunt versiunea și limba sursei folosite. [Common Voice](https://commonvoice.mozilla.org/)

Comanda `phonolab speakers` completează automat `source_client_id` din tabelele Common Voice originale ([Etapa B](ETAPA-B.md)); `phonolab negatives` importă sunete non-vocale reale ca înregistrări de fundal. Păstrează `client_id` ca `source_client_id` și identificatorul clipului original în `source_wav` sau `recording`. Pentru un corpus declarat Common Voice, sunt înțelese și coloanele `client_id` și `path` ale sursei. Identificatorul WAV din `file` aparține fragmentului local, iar `path` aparține clipului original. Exemplul ilustrează metadatele de proveniență pentru primul rând de mai sus.

```csv
file,client_id,path,word,ipa,ctc_confidence
1.wav,participant-cv-001,clips/common_voice_ro_clip_original.mp3,exemplu,t͡ʃ,0.91
```

Proveniența declarată trebuie să corespundă modului în care a fost obținut fișierul. Manifestul consemnează `origin` și `origin_evidence`, iar rapoartele de validare defalcă scorurile după origine. Scorurile pe TTS, semnale sintetice și proveniență necunoscută pot orienta cercetarea. Exportul de producție cere și dovada obținută pe date naturale independente, cu pragurile și inventarul validate.

## Independența partițiilor și exemplele negative

`split` acceptă `train`, `val` sau `validation` și `test`. În lipsa unei atribuiri explicite, laboratorul repartizează determinist grupurile legate prin vorbitor, sursă și duplicate de fișier ori de PCM decodat. Conflictele dintre partiții se raportează înainte de cercetare. Păstrează identificatori stabili în corpusuri diferite când provin de la aceeași persoană sau din aceeași înregistrare. Augmentările rămân în partiția originalului, iar sursele unui amestec provin din aceeași partiție.

Pregătește exemple pentru fiecare clasă în fiecare partiție și suficienți vorbitori independenți în VALIDATION pentru calibrarea pragurilor și evaluarea separată. TEST se folosește după fixarea formulei. Pentru un corpus de test distinct, comanda verifică suprapunerea cu TRAIN și VALIDATION prin identități, proveniență și hashuri.

Un fragment real de fundal primește `background=true`, `is_background=true` sau o valoare explicită precum `role=background` ori `condition=background`. Coloana `phoneme` poate fi goală în aceste cazuri. O etichetă literală din `phoneme` rămâne o etichetă, inclusiv atunci când este numită `silence`. Pentru materialul de fundal marcat explicit, mulțimea etichetelor este vidă.

Implicit, laboratorul estimează erorile pe patru controale sintetice de fundal pentru fiecare vorbitor din partiție. `silence` generează liniște, `noise_only` zgomot alb, `tone` un ton artificial și `no_voice` zgomot limitat în bandă. `--no-background-controls` dezactivează generarea implicită. Poți solicita individual controalele prin `--augment`. `discover --target 't͡ʃ'` evaluează această țintă împotriva celorlalte clase disponibile și a controalelor de fundal. Sensibilitatea la un fonem concurent necesită exemple etichetate cu acel fonem. Raportul indică lipsa dovezii când o comparație rămâne fără suport.

## Reluarea și extinderea

Comenzile PowerShell folosesc executabilul Python al mediului instalat, stocat în `$py`. În exemplu, `foneme-baza` și `foneme-noi` sunt directoare pregătite, iar `runs/foneme-baza` este jurnalul unei cercetări anterioare.

### Aceleași date și aceeași gramatică

```powershell
& $py -m phonolab resume --results runs/foneme-baza --device cpu --experiments 128
```

Comanda recitește configurația și continuă de la ultimul cursor comis. După mutarea jurnalului pe alt calculator, poți furniza din nou căile `--dataset` în ordinea inițială.

### Vocabular nou ori corpus de dezvoltare schimbat

```powershell
& $py -m phonolab resume --from-results runs/foneme-baza --dataset foneme-baza --dataset foneme-noi --results runs/vocabular-extins --device cpu --experiments 128
& $py -m phonolab resume --results runs/vocabular-extins --device cpu --experiments 128
& $py -m phonolab calibrate --results runs/vocabular-extins --device cpu --permutations 999
& $py -m phonolab test --results runs/vocabular-extins --device cpu
```

`--from-results` pornește un jurnal distinct folosind configurația matematică din arhivă și inventarul prezent în noul TRAIN. Structurile arhivate compatibile cu gramatica sunt reevaluate înaintea propunerilor noi. Coeficienții, pragurile, scorurile, calibrările și validarea independentă se obțin din nou, corespunzător noului corpus. Noul jurnal înregistrează legătura cu semnăturile anterioare. Păstrează jurnalul sursă accesibil pe durata reevaluării.

### Gramatică extinsă pe aceleași date de dezvoltare

Presupunând că jurnalul anterior a folosit ferestrele `128,480` și valorile implicite pentru restul configurației, comanda următoare adaugă fereastra `1024`.

```powershell
& $py -m phonolab discover --dataset foneme-baza --results runs/ferestre-extinse --inherit-results runs/foneme-baza --device cpu --windows 128,480,1024 --experiments 64
```

`--inherit-results` verifică identitatea TRAIN și VALIDATION, inclusiv rețetele de augmentare, versiunea și configurația de evaluare. Rezultatele eligibile se preiau numai când același AST poate fi indexat și verificat în gramatica nouă. Raportul de acoperire numără încercările moștenite. Dovezile din testarea independentă rămân în jurnalul lor inițial.

## Verificare sintetică cu un inventar ales

```powershell
& $py -m phonolab synth --output runs/corpus-control --labels 'ɲ,t͡ʃ,ɹ,ə,n̥' --speakers 12 --repeats 1
& $py -m phonolab discover --dataset runs/corpus-control --results runs/control --device cpu --experiments 64
```

Generatorul atribuie raporturi de amplitudine cunoscute etichetelor furnizate. Folosește aceste semnale pentru a verifica încărcarea, acoperirea căutării și rezultatul formulelor pe o relație calculabilă. Pe vorbire naturală, inventarul se încarcă din propriul corpus etichetat.
