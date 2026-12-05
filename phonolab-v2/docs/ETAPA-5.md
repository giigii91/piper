# Etapa 5 — Fourier incremental (2.5.0)

**Toate măsurătorile sunt pe CPU (4 nuclee, `OMP_NUM_THREADS=2`). Varianta incrementală rulează doar pe CPU; pe GPU motorul folosește în continuare cuFFT direct. Pe GPU nu a rulat nimic.**

Implicit, motorul folosește în continuare FFT-ul direct (`--fft-algorithm batched`), cu rezultate identice bit cu bit cu 2.4.0. Varianta incrementală se alege explicit:

- `--fft-algorithm sliding`: incrementală pe orice rulaj de cel puțin 3 cadre egal distanțate;
- `--fft-algorithm auto`: incrementală doar unde o măsurătoare făcută o dată pe această mașină arată un câștig de cel puțin 10%.

## 1. Ce lipsea sau era greșit în 2.4.0

| Problemă | Efect |
|---|---|
| Recurența exista doar pentru fereastra dreptunghiulară și salt 1 | Hann, Hamming, Blackman, Blackman-Harris și flat-top nu puteau fi calculate incremental, iar salturile > 1 nici atât |
| Recurența pornea din cadrele deja construite (copiate și ponderate) | Nu putea economisi niciodată construirea cadrelor, adică exact partea pe care o evită o recurență. Măsurat: de **3,4–3,9× mai lentă** decât FFT-ul direct la salt 1 |
| Rotațiile se calculau ca `exp(t · 2πik/N)`, fără reducere modulo N | Eroarea de fază crește cu t·k. Eroare relativă măsurată: **2·10⁻¹⁴**, de ~20× peste FFT-ul direct |
| Toleranța verificării era `64 ε max(1, max|X|)` | Absolută sub |X| = 1, deci depindea de scara semnalului: pentru audio cu amplitudine mică accepta erori relative mult mai mari |
| Două FFT-uri de verificare per bloc de 64 de cadre, nepartajate între blocuri | Cost suplimentar fix |
| Cu `sliding` și salt > 1 (sau alt tip de fereastră), motorul lua FFT-ul direct, dar cu loturi limitate la 64 de cadre și fără suprapunerea pe fir de lucru din 2.4.0 | Opțiunea `sliding` era **mai lentă** (0,68–0,80×) chiar acolo unde nu calcula nimic incremental |

## 2. Ce s-a schimbat

**`phonolab/incremental.py`** (nou). Matematica completă e în [MATEMATICA.md](MATEMATICA.md).

- **Recurența, calculată direct din eșantioane.** Pentru un pas constant h, frame-ul t+1 se obține din t: intră h eșantioane, ies h, iar originea se mută cu h. Ancorat într-o FFT directă, fiecare cadru e o sumă cumulată de spectre-diferență rotite. Nu se mai construiesc cadre.
- **Salt h > 1.** Spectrele-diferență se calculează ca produs matriceal real × complex (BLAS), un singur produs pentru tot blocul.
- **Tabele de rotație exacte.** Unghiurile se reduc modulo N în aritmetică întreagă, deci nu există derivă de fază. Tabelele se păstrează în cache.
- **Ferestre de tip sumă de cosinusuri.** Spectrul ferestruit se obține exact din cel dreptunghiular cu un nucleu de 2M+1 coeficienți:

  | Fereastră | Coeficienți (taps) |
  |---|---:|
  | Hann, Hamming | 3 |
  | Blackman | 5 |
  | Blackman-Harris | 7 |
  | flat-top | 9 |

  - Nucleul se derivă numeric din fereastra folosită efectiv de motor și se acceptă doar dacă o reconstruiește la 16 ε. Nu există o listă de ferestre scrisă de mână.
  - Bartlett nu are nucleu scurt și rămâne pe FFT directă.
  - Nicio fereastră nu e aproximată.
- **Verificare.**
  - Un rulaj se împarte în blocuri de cel mult 64 de pași. Capetele blocurilor sunt FFT-uri directe, partajate de blocurile vecine: o singură FFT la 64 de cadre, nu două.
  - Recurența fiecărui bloc trebuie să reproducă ancora următoare în 64 ε·max|X|. Toleranța e relativă, independentă de scară.
  - Un bloc care nu trece se recalculează cu FFT directe, câte un bloc pe rând (memorie mărginită).
  - DC și Nyquist sunt forțate reale (semnal real).
- **Procesare pe bucăți de mărimea cache-ului** (512 KB per tablou de lucru), cu rezultatul scris direct în tensorul final când rândurile sunt contigue.

**`SpectralEngine`:**

- Rândurile cerute se împart în rulaje uniforme (`uniform_runs`). Rulajele eligibile merg pe varianta incrementală, iar restul (cadre izolate, rulaje scurte, ferestre fără nucleu, buget de memorie sub un bloc) pe calea directă, cu pipeline-ul din etapa 4.
- `auto` cere rulaje de cel puțin 16 cadre. Pentru fiecare configurație (dimensiune, salt, număr de coeficienți, precizie, canale) măsoară o dată pe proces ambele căi, pe zgomot sintetic, și alege varianta incrementală doar la o accelerare ≥ 1,1×. Decizia și accelerarea măsurată apar în `engine.incremental_decisions`.
- Statistici noi: `incremental_runs`. Contoarele existente (`incremental_frames`, `incremental_checks`, `incremental_fallbacks`, `incremental_max_check_error`, acum relativă, și `direct_fft_frames`) sunt raportate pe noua cale.
- Calea directă nu mai are ramura glisantă veche: aceleași loturi, același pipeline, aceleași valori ca în 2.4.0.

**CLI:** `--fft-algorithm batched|sliding|auto` (implicit `batched`) la comenzile de cercetare și, nou, la `spectrum`.

**`phonolab doctor`:** raportul conține mereu `cpu_incremental_fourier`. Pentru toate cele 7 ferestre, la salt 1 și 4, raportează:

- numărul de coeficienți ai nucleului;
- eroarea relativă față de FFT-ul direct;
- timpii celor trei variante;
- decizia `auto` cu accelerarea măsurată.

## 3. Verificare și măsurători

### 3.1 Exactitate

| Comparație | Rezultat |
|---|---|
| `incremental_run` vs FFT directă: 6 ferestre, N ∈ {7, 8, 33, 128}, salt 1–6, 1–140 de cadre, 2 canale | eroare relativă ≤ 2,7·10⁻¹⁵ (Float64), ≤ 5,9·10⁻⁷ (Float32); niciun recalcul |
| Motor `sliding` vs `batched`, toate alinierile (`causal`, `centered`, `left`), intrare int16 stereo, margini cu completare cu zero, ancore neregulate | ≤ 10⁻¹³ relativ, verificat în teste; măsurat ≈ 10⁻¹⁵ |
| STFT 4 s, N 256–2048, salt 1–16, 3 ferestre (tabelul 3.2) | ≤ 1,2·10⁻¹⁵ (2.4.0 `sliding`: 2·10⁻¹⁴) |
| Bartlett, rulaje de 2 cadre, `auto` cu cerință imposibilă | identic bit cu bit cu `batched` |
| Tabel de rotație corupt intenționat (fază greșită cu 10⁻⁹) | detectat de verificare; toate blocurile recalculate direct; rezultat corect |
| Cercetare implicită (grilă de 30 ms), `batched` vs `sliding` vs `auto` | statusuri și scoruri identice; calea incrementală nu se aplică (rulaje < 3) |
| Cercetare densă (`--analysis-hop 1`, istoric 3), `batched` vs `sliding` | 98,3% din cadre calculate incremental, 0 recalculări, eroare de verificare ≤ 1,9·10⁻¹⁵; statusuri și scoruri **identice** |

### 3.2 Timp: STFT de 4 s la 16 kHz, fereastră dreptunghiulară (mediana a 5 rulări, secunde)

| N | salt | 2.4.0 `batched` | 2.4.0 `sliding` | 2.5.0 `batched` | 2.5.0 `sliding` | 2.5.0 `auto` |
|---:|---:|---:|---:|---:|---:|---:|
| 256 | 1 | 0,155 | 0,592 | 0,151 | **0,098** | 0,156 |
| 256 | 4 | 0,035 | 0,047 | 0,035 | **0,024** | 0,034 |
| 512 | 1 | 0,322 | 1,114 | 0,302 | **0,206** | 0,226 |
| 512 | 4 | 0,072 | 0,098 | 0,070 | **0,056** | 0,058 |
| 1024 | 1 | 0,571 | 1,975 | 0,660 | **0,362** | 0,371 |
| 1024 | 16 | 0,030 | 0,041 | 0,036 | **0,026** | 0,026 |
| 2048 | 1 | 1,171 | 4,124 | 1,046 | **0,690** | 0,683 |
| 2048 | 4 | 0,261 | 0,382 | 0,269 | **0,205** | 0,226 |

- **Dreptunghiulară, `sliding` față de `batched`:** de **1,17–1,82×** mai rapid. Față de varianta incrementală din 2.4.0: de **1,5–6,0×** mai rapid, cu eroare de 20× mai mică.
- **Hann:** `sliding` e la 0,70–0,98× din `batched`, deci **mai lent**.
- **Blackman-Harris:** `sliding` e la 0,41–0,54×, **mai lent**.
- **`auto`:** evită varianta incrementală pentru ferestrele cu nucleu (0,79–1,13×, adică aceeași cale cu `batched`, diferențele fiind zgomot de măsurare). O alege pentru fereastra dreptunghiulară când câștigul măsurat depășește 10%.

Ferestrele cu nucleu nu câștigă în NumPy pentru că aplicarea nucleului adaugă 3 treceri prin memorie pentru fiecare pereche de coeficienți. Recurența și nucleul ar trebui fuzionate într-o singură trecere, ceea ce NumPy nu poate face: e subiectul etapei 6 (fuziune de kerneluri).

Datele complete (4 dimensiuni × 4 salturi × 3 ferestre × 3 variante) sunt în `docs/rezultate-2.1/etapa-5/stft-2.4.0.log` și `stft-2.5.0.log`, cu scriptul `engine_bench.py`.

### 3.3 Cercetare

| Scenariu | Rezultat |
|---|---|
| Cercetare densă (`--analysis-hop 1`) | timpul FFT scade de la 0,111 s la 0,073 s (1,52×). Timpul total (5,72 s → 5,58 s) e dominat de validare. |
| Cercetare implicită | nicio schimbare: pozițiile cerute nu formează rulaje |

În cercetarea implicită, FFT-ul reprezintă ~3% din timp (0,2 s din 5,8 s).

## 4. Teste noi

**`tests/test_incremental.py`** (19 teste):

- nucleele exacte pentru fiecare fereastră și lipsa nucleului pentru Bartlett;
- recurența față de FFT-ul directă pe toate ferestrele, salturile, lungimile (inclusiv 1, 2, 3 cadre și N impar), în Float64 și Float32, cu DC și Nyquist reale;
- recalcularea la verificare eșuată (toleranță 0: rezultat identic bit cu bit cu FFT-ul direct);
- detectarea unei derive simulate;
- partiționarea în rulaje;
- motorul pe toate alinierile, cu int16 stereo, margini și ancore neregulate;
- politica `auto` (o singură măsurătoare, nu alege niciodată o cale mai lentă, cache pe proces);
- rulaje scurte și algoritm invalid;
- `doctor`;
- comanda `spectrum --fft-algorithm sliding` (rezultat egal cu `batched` la rotunjire).

Testul existent `test_rectangular_incremental_and_direct_match` trece neschimbat.

Suita completă: 200 de teste trecute, 3 omise (CUDA, fără GPU).

## 5. Limitări

- **Doar CPU.** Pe GPU, FFT-ul direct rămâne (cuFFT); o recurență pe GPU are nevoie de kerneluri proprii (etapa 7).
- **În NumPy, câștigul există doar pentru fereastra dreptunghiulară** (1,17–1,82×). Ferestrele cu nucleu sunt mai lente pe calea incrementală; `auto` le lasă pe FFT directă. Fuziunea recurență + rotație + nucleu într-o singură trecere aparține etapei 6.
- **Măsurătoarea `auto` depinde de mașină și de zgomot.** Pe aceeași mașină, două procese pot decide diferit la limita de 1,1×; valorile diferă atunci doar la nivelul rotunjirii (≤ 2·10⁻¹⁵ relativ). Pentru rezultate reproductibile bit cu bit, implicitul rămâne `batched`.
- **Cercetarea implicită nu beneficiază**: cere poziții pe grila de decizie (30 ms), iar istoricul rapid produce rulaje de 1–2 cadre. Câștigul apare în STFT-uri dense: salt mic, `--analysis-hop` mic, comanda `spectrum`.
- **Recunoașterea în flux (`StreamingRecognizer`)** nu folosește varianta incrementală. Refolosește deja rândurile suprapuse dintre blocuri, iar pozițiile ei sunt tot pe grila de decizie.
- Verificarea compară doar capătul fiecărui bloc cu o FFT directă. Erorile intermediare sunt mărginite de aceeași analiză (sumă cumulată de cel mult 64 de termeni), dar nu sunt măsurate cadru cu cadru în producție. Testele le măsoară pe toate.

## 6. Comenzi (PowerShell)

```powershell
Expand-Archive .\phonolab-v2.5.0-etapa5.zip -DestinationPath . -Force
cd .\phonolab-v2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m pytest -q

# STFT dens incremental, dreptunghiular (verificat la fiecare 64 de cadre)
python -m phonolab discover --dataset .\corpus --results .\runs\densa --device cpu --analysis-hop 1 `
  --windows 256,512 --flows fast --fft-algorithm sliding --experiments 8

# Spectrul complet al unui fișier, incremental (fereastră dreptunghiulară, salt 1)
python -m phonolab spectrum --wav .\exemplu.wav --output .\runs\spectru.npz --size 512 --hop 1 --device cpu --fft-algorithm sliding

# Alegere automată pe această mașină
python -m phonolab discover --dataset .\corpus --results .\runs\auto --device cpu --fft-algorithm auto --experiments 8

# Verificare pe mașina țintă (CPU: cpu_incremental_fourier; GPU: verificările CUDA din etapele 3-4)
python -m phonolab doctor --output .\runs\doctor.json
```
