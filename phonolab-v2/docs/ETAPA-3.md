# Etapa 3 — Quadro M1000M (Maxwell, CC 5.0) (2.3.0)

**Nimic din această etapă nu a rulat pe un GPU.** Mediul de dezvoltare nu are placă video. Etapa conține:

- deciziile luate din capabilitățile documentate ale arhitecturii;
- corecțiile verificabile fără placă;
- comanda `phonolab doctor`, care face verificările și măsurătorile pe laptopul cu M1000M.

Rezultatele de pe placă vor exista numai după ce rulezi comenzile din secțiunea 6.

> **Actualizare 2.6.2:** utilizatorul a rulat `phonolab doctor` pe M1000M (2.6.1 cu corecția `.done`): 9/9 verificări trecute, `passed=true`. Sonda de precizie `auto` descrisă mai jos era vacuă la decizia inițială zero și a fost corectată. Detalii: [Remediere 2.6.2](REMEDIERE-2.6.2.md).

## 1. Ce era greșit sau lipsea pentru M1000M

| Problemă | Efect pe M1000M |
|---|---|
| PyTorch pentru CUDA 12.8 și mai nou nu mai conține kernele `sm_50` (Maxwell). `--device auto` alegea totuși CUDA, fiindcă `torch.cuda.is_available()` întoarce adevărat. | Rularea pornea și cădea la primul kernel („no kernel image is available”), fără explicație. |
| CuPy pentru CUDA 13 (`cupy-cuda13x`) nu mai poate rula pe CC < 7.5. | Traseul FFT CuPy era ales și eșua la execuție. |
| M1000M are FP64 la 1/32 din FP32. Antrenarea comună folosește implicit Float64. | Calculul era de până la 32 de ori mai lent decât în Float32 pe partea limitată de aritmetică. |
| Bufferul pinned dublu din `_RowStore` era rescris de CPU fără a aștepta copia asincronă anterioară din același slot (defect găsit în etapa 2). | Pe 2 GB de VRAM intrările rămân de obicei pe host. Un lot putea ajunge pe GPU cu rândurile lotului următor, fără eroare. |
| Lipsea un instrument de verificare pe placă. | Paritatea CPU/GPU, debitul, VRAM și lățimea de bandă nu puteau fi măsurate. |
| **Regresie 2.2.0 (găsită acum):** câmpul nou `average` făcea ca un checkpoint scris de 2.1.1 să fie refuzat la reluare („other data or another configuration”). | Reluarea antrenărilor lungi pornite cu 2.1.1 era imposibilă. |

## 2. Ce s-a schimbat

**Profilul dispozitivului** (`hardware.cuda_profile`), pentru fiecare GPU, din capabilitatea de calcul:

- arhitectura și raportul FP64/FP32 (tabelul de debit din CUDA C++ Programming Guide; pentru M1000M: 1/32);
- FP16 rapid, BF16, nuclee tensor, TF32 și `torch.compile` (toate absente pe CC 5.0);
- VRAM ≤ 4 GB;
- dacă runtime-ul CUDA (12.x: CC ≥ 5.0; 13.x: CC ≥ 7.5) și build-ul PyTorch (`torch.cuda.get_arch_list()`) pot rula pe placă.

Regula de compatibilitate a build-ului:

- cubin `sm_XY` rulează pe X.Z cu Z ≥ Y;
- PTX `compute_XY` rulează pe orice CC ≥ X.Y.

Profilul apare în `benchmark --inventory-only`, în `doctor` și în diagnosticul fiecărei antrenări comune (`diagnostics["hardware"]`).

**Alegerea dispozitivului PyTorch** (`_torch_devices`):

- `auto` folosește CUDA numai dacă build-ul are kernele pentru placă. Altfel rămâne pe CPU și scrie motivul (`fallback_reason`), inclusiv comanda de instalare cu `cu126`.
- `cuda` explicit pe un build incompatibil se oprește imediat, cu același mesaj.

**CuPy** (`FFTBackend`, `inventory`): un runtime CUDA care nu suportă placa nu mai este folosit. `auto` trece pe CPU cu motiv, `cuda` explicit cere `cupy-cuda12x`.

**Precizia pe GPU-uri cu FP64 lent** (`JointConfig.hardware_profile`, implicit `"auto"`):

- Se aplică pe CUDA când toate plăcile au FP64 ≤ 1/8 din FP32. O cerere Float64 devine `precision="auto"`.
- Float32 este acceptat numai dacă logiturile lui coincid cu Float64 pe un lot-sondă, în `precision_tolerance` (1e-4 relativ). Altfel antrenarea rămâne în Float64. *(2.6.2: la decizia inițială zero logiturile sunt identic 0, deci comparația era vacuă; acum se compară și trăsăturile standardizate și se reverifică starea selectată.)*
- Verificarea gradientului rulează în continuare în Float64.
- Nu se schimbă nimic pe CPU, pe plăci cu FP64 complet (A100, P100, V100, H100) sau dacă ai cerut explicit Float32.
- `{"hardware_profile":"off"}` păstrează configurația exact cum ai dat-o.
- FP16 și BF16 nu se folosesc nicăieri.

**Bufferul pinned dublu:**

- Fiecare slot are un eveniment CUDA înregistrat după copia lui. Înainte ca CPU-ul să rescrie slotul, se așteaptă evenimentul.
- Așteptările reale sunt numărate în `staging_waits`.
- A dispărut și copia suplimentară pe host a fiecărui lot.

**Checkpoint-uri:** opțiunile care lipsesc dintr-un checkpoint mai vechi se citesc cu valoarea lor implicită, adică valoarea pe care o aveau atunci. O valoare diferită de cea implicită este refuzată în continuare.

**Antrenarea comună raportează și** `cuda_peak_memory_bytes` (VRAM maximă alocată pe fiecare placă).

**`phonolab doctor`** (nou) scrie un singur JSON. Fiecare verificare e independentă și o eroare nu le oprește pe celelalte:

- inventar, profil, build PyTorch/CuPy și dacă au kernele pentru placă;
- RFFT Float64 și Float32 (PyTorch și CuPy) față de SciPy Float64 pe CPU, plus debitul GPU față de CPU;
- un kernel CuPy compilat cu NVRTC;
- debitul matriceal FP32 și FP64 (raportul FP64/FP32 măsurat);
- lățimea de bandă host→device (pageable și pinned) și device→host;
- 128 de citiri succesive prin bufferul pinned dublu, comparate exact cu NumPy;
- o antrenare comună CPU vs CUDA în Float64, cu intrările pe GPU și cu intrările pe host prin bufferul pinned;
- precizia aleasă de profil și VRAM maximă.

`passed` este `null` (nu `true`) dacă nicio verificare CUDA nu a putut rula.

## 3. Verificare și măsurători (CPU)

| Verificare | Rezultat |
|---|---|
| Benchmarkul comun (6 formule, seed 0, 80 de pași, `--together`): 2.2.0 → 2.3.0 | pierderi, VAL și TEST identice bit cu bit pentru toate cele 6 formule |
| Timp, aceeași mașină, rulări succesive | 2.2.0: 112,6 s; 2.3.0: 113,9 s (+1,2%, în limita zgomotului; rezultate identice) |
| Checkpoint scris de 2.1.1, reluat | 2.2.0: refuzat; 2.3.0: reluat, pierdere identică cu rularea neîntreruptă (0,29952200168013005) |
| Suita completă | 168 de teste trecute, 3 omise (CUDA, fără GPU) |

Pe CPU nu se schimbă niciun calcul: profilul nu se aplică pe CPU, iar bufferul pinned este folosit doar pe CUDA.

## 4. Teste noi (`tests/test_maxwell.py` și unul în `test_end_to_end.py`)

| Test | Verifică |
|---|---|
| `test_m1000m_profile_follows_the_maxwell_capabilities` | CC 5.0: FP64 1/32, fără FP16 rapid, BF16, nuclee tensor sau `torch.compile`; VRAM mică; precizie `auto`; A100/P100 rămân pe Float64; CC necunoscută: nimic presupus |
| `test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected` | `sm_50` vs `sm_52`, PTX, build cu128 fără Maxwell, CUDA 11/12/13 |
| `test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly` | `auto` → CPU cu motiv; `cuda` → eroare clară cu `cu126` |
| `test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile` | CUDA ales; Float64 → `auto`; Float32 explicit și `off` păstrate; CPU neschimbat |
| `test_cupy_built_for_cuda_13_is_not_used_on_maxwell` | `cupy-cuda13x` respins, `cupy-cuda12x` acceptat, profil în inventar |
| `test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied` | cu fluxuri și evenimente simulate, niciun slot nu e rescris cât timp copia lui e în curs |
| `test_the_staging_check_detects_the_previous_unsynchronized_reuse` | același test detectează comportamentul 2.2.0 (rescriere fără așteptare) |
| `test_doctor_without_cuda_records_no_verdict` | fără GPU: `passed = null`, nicio verificare declarată |
| `test_doctor_checks_run_end_to_end_with_a_simulated_device` | funcțiile doctorului rulează cap-coadă (pe CPU, printr-un spațiu de nume în forma CUDA) |
| `test_checkpoints_written_before_new_options_existed_still_resume` | checkpoint fără opțiunile noi: reluare exactă; o valoare nouă diferită e refuzată |

Testele GPU simulate verifică logica din partea de host, nu placa. Testul real CUDA vs CPU (`test_joint_cuda_matches_cpu_on_a_small_float64_fit`) rămâne condiționat de prezența unei plăci și a fost omis.

## 5. Limitări și ce rămâne neverificat

- **Nimic nu a rulat pe M1000M.** Neverificate: paritatea, debitul, VRAM, lățimea de bandă, raportul FP64/FP32 real, acceptarea Float32 pe datele tale, stabilitatea sub driverul Windows.
- **Build-urile PyTorch:**
  - Pe 2026-12-05, indexul `cu126` oferă PyTorch 2.14.1 pentru Windows, dar nu am putut verifica dacă acel build mai conține `sm_50`. `doctor` și comanda de la pasul 2 din secțiunea 6 verifică asta pe mașina ta.
  - Dacă lipsește, ultimul build cu CUDA 11.8 din index este 2.7.1 (`cu118`, și pentru Python 3.13). Din câte știu, acesta include `sm_50`, dar nici asta nu am verificat; se confirmă cu aceeași comandă.
- **Driverul:** din câte știu, NVIDIA a anunțat ramura R580 ca ultima cu suport pentru Maxwell. Pentru `cu126` e nevoie de un driver care raportează CUDA 12.x în `nvidia-smi` (ideal ≥ 12.6).
- **WDDM:** pe Windows, driverul resetează placa dacă un kernel rulează peste ~2 s (TDR). Kernelele noastre sunt scurte, dar comportamentul nu a fost măsurat. La o resetare, fixează `micro_batch` mai mic (de exemplu `{"micro_batch":128}`).
- **Precizia:** precizia `auto` se decide pe lotul-sondă la start. Din 2.6.2 se reverifică la coeficienții selectați (evaluarea finală trece în Float64 dacă reverificarea eșuează), dar abaterea Float32 nu este monitorizată pas cu pas.
- **FFT-ul de cercetare (CuPy)** rămâne în Float64, fără pierdere de informație. Pe M1000M, FFT-ul Float64 poate fi mai lent decât pe CPU; `doctor` raportează ambele debite. Alegerea automată CPU/GPU după măsurătoare ține de autotuning (punctul 10).
- Fluxurile CUDA, memoria pinned și dubla bufferizare există de dinainte; optimizarea lor ține de punctul 4.

## 6. Comenzi PowerShell (laptopul cu Quadro M1000M)

Le rulezi pe Windows, în PowerShell, după dezarhivare. Trimite-mi `runs\doctor-m1000m.json` și celelalte fișiere JSON: sunt primele măsurători reale de pe placă.

```powershell
cd .\phonolab-v2
python -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip install -e .
New-Item -ItemType Directory -Force runs | Out-Null
# 1. Driverul: versiunea CUDA raportată trebuie să fie 12.x (ideal >= 12.6)
nvidia-smi
# 2. PyTorch cu kernele Maxwell (CUDA 12.6), apoi verificarea sm_50
& $py -m pip uninstall -y torch
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cu126
& $py -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available()); print(torch.cuda.get_arch_list()); print(torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0))"
# Dacă lista nu conține sm_50: build-ul CUDA 11.8
# & $py -m pip uninstall -y torch
# & $py -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cu118
# 3. Opțional, FFT-ul CuPy (pachetul pentru CUDA 12, nu cel pentru CUDA 13)
& $py -m pip install cupy-cuda12x
# 4. Testele
& $py -m pytest -q tests/test_maxwell.py
& $py -m pytest -q
# 5. Verificarea pe placă
& $py -m phonolab doctor --output runs/doctor-m1000m.json
& $py -m phonolab benchmark --inventory-only --output runs/inventar-m1000m.json
# 6. FFT CuPy Float64 și Float32 (dacă ai instalat CuPy)
& $py -m phonolab benchmark --device cuda:0 --precision float64 --output runs/fft-m1000m-f64.json
& $py -m phonolab benchmark --device cuda:0 --precision float32 --output runs/fft-m1000m-f32.json
# 7. Benchmarkul comun: CPU, apoi GPU cu profilul automat
& $py -m phonolab benchmark --joint --device cpu --joint-steps 40 --output runs/joint-m1000m-cpu.json
& $py -m phonolab benchmark --joint --device cuda:0 --joint-steps 40 --output runs/joint-m1000m-gpu.json
# 8. GPU strict Float64, pentru comparație
& $py -m phonolab benchmark --joint --device cuda:0 --joint-steps 40 --joint-options '{"hardware_profile":"off"}' --output runs/joint-m1000m-gpu-f64.json
```
