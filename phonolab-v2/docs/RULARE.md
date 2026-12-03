# Rularea motorului exportat

## Eligibilitatea artefactelor

Comanda `export` verifică asocierea dintre formula înghețată, coeficienții din jurnal, inventarul de foneme și validarea independentă. Exportul de producție cere statutul `independently_validated`, dovadă independentă pentru modelul exact și un inventar compatibil. Dacă inventarul curent diferă de cel validat, reluarea cu `resume --from-results` permite reevaluarea în cadrul inventarului nou. Datele sintetice pot verifica funcționarea fluxului de calcul și pot produce artefacte experimentale.

```powershell
python -m phonolab export --results .\runs\real --format json --output .\runs\real\recognizer.json
python -m phonolab export --results .\runs\sintetic --experimental --format bin --output .\runs\sintetic\recognizer.bin
```

`--experimental` înregistrează modul experimental în artefact și păstrează statutul candidatului. Comanda afișează semnătura, statutul și modul. În JSON, aceste date apar în câmpul `artifact`. Pentru binar, `phonolab.export.load_model()` citește câmpul după verificarea integrității. În Python, acesta este disponibil prin `MODEL.artifact`. Sursele native expun `phonolab_artifact_json()`.

## Decizii și suport temporal

| Statut | Condiție | Etichete emise |
| --- | --- | --- |
| `RECOGNIZED` | Pragul clasei și criteriile de separare sunt satisfăcute. Modul multi-label permite clase simultane, în limitele deciziei calibrate. | Una sau mai multe |
| `UNKNOWN` | Scorurile disponibile nu satisfac criteriile unei clase sau susțin categoria de fundal. Un rezultat matematic nedefinit este tratat tot ca necunoscut. | Niciuna |
| `AMBIGUOUS` | Diferența față de alternativa concurentă este sub marja regulii înghețate. | Niciuna |
| `INSUFFICIENT_HISTORY` | O dependență a formulei cere eșantioane reale anterioare intervalului disponibil. | Niciuna |

Consultă `status` pentru decizie și `scores` pentru probabilitățile calculate. Un scor `null` indică indisponibilitatea rezultatului numeric la poziția respectivă. Ferestrele fără suport temporal complet sunt mascate înainte de FFT și rămân vizibile în contorii de acoperire. În modul cu o singură țintă, motorul poate emite exclusiv eticheta țintei sau un statut de abținere. O clasă concurentă poate reduce marja țintei.

Fiecare poziție de decizie este indexul inclusiv al ultimului eșantion accesibil. Motorul pornește cu istoric gol. Un interval de decizie mai mic mărește frecvența actualizărilor. Istoricul necesar depinde de ferestre, hop-uri, decalaje și proprietățile formulei.

## WAV, PCM16 și microfon

Fluxul produce JSON delimitat prin linii la ieșirea standard și un sumar de timp, acoperire și memorie la ieșirea de erori.

```powershell
python -m phonolab stream --model .\runs\real\recognizer.json --wav .\foneme\wav\1.wav --chunk 512
python -c "import subprocess,sys; f=open('flux.pcm','rb'); subprocess.run([sys.executable,'-m','phonolab','stream','--model',r'.\runs\real\recognizer.json','--stdin-pcm16','--sample-rate','16000','--channels','1'],stdin=f,check=True)"
python -m pip install sounddevice
python -m phonolab stream --model .\runs\real\recognizer.json --microphone --sample-rate 16000 --channels 1 --chunk 512
```

Intrarea brută folosește PCM16 little-endian, cu canalele intercalate. Calculele folosesc unitățile PCM de la antrenare. Pentru WAV, un model cu rată fixă solicită reeșantionare înainte de inferență dacă ratele diferă. Reducerea ratei pierde informația de peste noua limită Nyquist. Pentru microfon sau intrarea brută, rata este cea declarată în comandă, cea fixată în model sau 16 kHz, în această ordine. O nepotrivire cu rata fixată a modelului sau o pierdere de eșantioane din microfon oprește fluxul.

În Python, apelează `MODEL.predict_status(samples, sample_rate)` pentru etichete și stări, `MODEL.predict_scores()` pentru scoruri și `StreamingRecognizer.push()` pentru blocuri consecutive. Modulul generat cu `--format python` oferă aceleași operații și folosește pachetul `phonolab` instalat. JSON, binar și Python acceptă formule tensoriale și transformări spectrale comune cu optimizarea, cu condiția ca cerințele numerice și cauzale ale formulei să fie satisfăcute.

## Compilarea C și C++

C și C++ acceptă formule scalare și concatenări de termeni scalari din subsetul portabil de operatori. Sursele folosesc un singur bin sau un selector în Hz per termen, cu decalaje explicite. Fișierul generat calculează direct coeficienții Fourier selectați în precizie dublă. Transformările spectrale învățate și formulele tensoriale generale primesc un mesaj de eroare la export.

```powershell
python -m phonolab export --results .\runs\real --format c --output .\runs\real\recognizer.c
python -m phonolab export --results .\runs\real --format cpp --output .\runs\real\recognizer.cpp
cc -std=c99 -O2 -c .\runs\real\recognizer.c -o .\runs\real\recognizer_c.o
c++ -std=c++11 -O2 -c .\runs\real\recognizer.cpp -o .\runs\real\recognizer_cpp.o
```

Comenzile de compilare presupun GCC sau Clang disponibil în `PATH`. La legarea aplicației, adaugă biblioteca matematică `-lm` unde o cere platforma. Folosește unul dintre cele două fișiere obiect. Simbolurile au aceeași interfață C, inclusiv în sursa C++.

`phonolab_label_count()` dă dimensiunea vectorului de scoruri. `phonolab_label(i)` returnează eticheta UTF‑8. `phonolab_predict_at(samples, frames, offset, anchor, sample_rate, channels, scores)` primește un bloc `double` cu canalele intercalate și poziții globale exprimate în eșantioane. Varianta `phonolab_predict` presupune `offset=0`.

Funcția de calcul al scorurilor întoarce `0` pentru succes, `-1` pentru argumente invalide, `-2` pentru un rezultat numeric nedefinit și `-3` pentru istoric insuficient. După succes, `phonolab_decide(scores)` întoarce indexul etichetei sau `-1` pentru `UNKNOWN` și `-2` pentru `AMBIGUOUS`. `phonolab_decide_multilabel(scores, accepted)` completează un vector de `int`, cu valoarea `1` în dreptul etichetelor acceptate, și folosește aceleași coduri de abținere. `phonolab_decision_hop(sample_rate)` întoarce distanța dintre pozițiile de decizie, în eșantioane.

## Reprezentarea fixed-point

```powershell
python -m phonolab export --results .\runs\real --format fixed --fixed-bits 16 --fixed-logit-error 0.001 --output .\runs\real\recognizer_fixed.c
cc -std=c99 -O2 -c .\runs\real\recognizer_fixed.c -o .\runs\real\recognizer_fixed.o
```

Formatul acceptă formule reale afine, eventual concatenate, pe părțile reale sau imaginare ale unor coeficienți Fourier individuali. Intrarea folosește valori PCM întregi semnate reprezentate prin `int32_t`. Adâncimea PCM aleasă limitează valorile primite. Exportul verifică limitele acumulatorilor și toleranța erorii în logit pe întreaga gamă PCM declarată. Dacă verificarea nu trece, comanda se oprește înainte de a scrie fișierul.

`phonolab_predict_fixed()` primește blocul și pozițiile globale și scrie logituri `int64_t`. `phonolab_logit_fraction_bits()` precizează exponentul fracționar al reprezentării. `phonolab_decide_fixed()` și `phonolab_decide_multilabel_fixed()` folosesc interpolare sigmoidă între valori întregi, pragurile și marja de decizie. Incertitudinea de cuantizare poate determina o abținere lângă praguri. Limitele raportate prin `phonolab_logit_error_bound()` și `phonolab_probability_error_bound()` privesc cuantizarea și interpolarea. Diferențele dintre transformatele calculate prin coeficienți precompilați și FFT în virgulă mobilă se verifică separat.

## Verificare automată

```powershell
python -m pytest -q .\tests\test_export.py
```

Testele acoperă încărcarea artefactelor, causalitatea, mascarea istoricului, abținerea, lipsa unei predicții implicite, exportul cu marcaj experimental, calibrarea păstrată în C/C++, calculul fixed-point, inferența de tip streaming și comenzile pe PCM16. Verificarea nativă compilează fișierele generate când compilatoarele sunt disponibile, apoi compară numeric inferența de pe aceleași semnale cu implementarea Python.
