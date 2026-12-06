# Comparația 2.6.1 / 2.6.2 a optimizatorului (CPU, Float64, date sintetice generice)

Generat cu `bench/optimizer_benchmark.py`, aceleași date, partiții și semințe pentru ambele versiuni. 2.6.1: `steps 80`, `learning_rate 0.035`, `micro_batch 128`. 2.6.2: automat, `micro_batch 128`. F1 = macro-F1 argmax (diagnostic, nu acceptarea strictă). Timpi: CPU, 2 fire.

## Rezumat

| caz | formula | șansă | F1 vorbitori noi 2,6,1 | F1 vorbitori noi 2,6,2 | pași / epoci 2,6,1 | pași / epoci 2,6,2 | LR 2,6,2 | convergență 2,6,2 | decizie zero 2,6,1 / 2,6,2 | s 2,6,1 / 2,6,2 |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 clase, echilibrat | abs | 0,143 | 0,948 | **0,942** | 80 / 16,00 | 61 / 12,20 | 0,035 | converged | nu / nu | 9 / 9 |
| 7 clase, echilibrat | complex | 0,143 | 0,206 | **0,913** | 80 / 16,00 | 99 / 19,80 | 0,0105 | converged | nu / nu | 9 / 16 |
| 27 clase, echilibrat | abs | 0,037 | 0,877 | **0,881** | 80 / 4,00 | 200 / 10,00 | 0,0105 | budget_exhausted_still_improving | nu / nu | 13 / 22 |
| 27 clase, echilibrat | complex | 0,037 | 0,003 | **0,790** | 60 / 3,00 | 200 / 10,00 | 0,001167 | budget_exhausted_still_improving | da / nu | 13 / 23 |
| 27 clase, altă sămânță a datelor | abs | 0,037 | 0,908 | **0,923** | 80 / 4,00 | 200 / 10,00 | 0,0105 | converged | nu / nu | 12 / 21 |
| 27 clase, dezechilibrat 4:1 | abs | 0,037 | 0,844 | **0,845** | 80 / 3,64 | 220 / 10,00 | 0,0105 | budget_exhausted_still_improving | nu / nu | 13 / 23 |
| 27 clase, înregistrări scurte și lungi | abs | 0,037 | 0,876 | **0,872** | 80 / 1,82 | 429 / 9,75 | 0,0105 | converged | nu / nu | 18 / 48 |
| 40 clase, echilibrat | abs | 0,025 | 0,836 | **0,806** | 80 / 2,67 | 300 / 10,00 | 0,0105 | budget_exhausted_still_improving | nu / nu | 17 / 31 |
| 27 clase, neinformativ | abs | 0,037 | 0,003 | **0,034** | 60 / 3,00 | 60 / 3,00 | 0,0003889 | converged | da / nu | 10 / 10 |
| 27 clase, 97 vorbitori, 480 binuri, zgomot 1,0 | complex | 0,037 | 0,003 | **0,831** | 60 / 0,73 | 820 / 10,00 | 0,001167 | budget_exhausted_still_improving | da / nu | 73 / 219 |
| 27 clase, 97 vorbitori, 480 binuri, zgomot 1,0 | abs | 0,037 | 0,818 | **0,872** | 80 / 0,98 | 820 / 10,00 | 0,0035 | budget_exhausted_still_improving | nu / nu | 55 / 185 |

## Detaliat

| caz | K | vorbitori | formula | versiune | F1 TRAIN | F1 vorbitori noi | pași | epoci | LR | oprire / convergență | decizie zero | s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| k7_balanced | 7 | 24 | abs | 2.6.1 | 1.000 | 0.948 | 80 | 16.00 | 0.035 | budget_exhausted | nu | 9 |
| k7_balanced | 7 | 24 | abs | 2.6.2 | 1.000 | 0.942 | 61 | 12.20 | 0.035 | early_stopping_patience_exhausted / converged | nu | 9 |
| k7_balanced_complex | 7 | 24 | complex | 2.6.1 | 0.370 | 0.206 | 80 | 16.00 | 0.035 | budget_exhausted | nu | 9 |
| k7_balanced_complex | 7 | 24 | complex | 2.6.2 | 1.000 | 0.913 | 99 | 19.80 | 0.0105 | early_stopping_patience_exhausted / converged | nu | 16 |
| k27_balanced | 27 | 24 | abs | 2.6.1 | 0.970 | 0.877 | 80 | 4.00 | 0.035 | budget_exhausted | nu | 13 |
| k27_balanced | 27 | 24 | abs | 2.6.2 | 0.979 | 0.881 | 200 | 10.00 | 0.0105 | budget_exhausted / budget_exhausted_still_improving | nu | 22 |
| k27_balanced_complex | 27 | 24 | complex | 2.6.1 | 0.003 | 0.003 | 60 | 3.00 | 0.035 | early_stopping_patience_exhausted | da | 13 |
| k27_balanced_complex | 27 | 24 | complex | 2.6.2 | 0.935 | 0.790 | 200 | 10.00 | 0.001167 | budget_exhausted / budget_exhausted_still_improving | nu | 23 |
| k27_seed1 | 27 | 24 | abs | 2.6.1 | 0.919 | 0.908 | 80 | 4.00 | 0.035 | budget_exhausted | nu | 12 |
| k27_seed1 | 27 | 24 | abs | 2.6.2 | 0.940 | 0.923 | 200 | 10.00 | 0.0105 | budget_exhausted / converged | nu | 21 |
| k27_imbalanced | 27 | 24 | abs | 2.6.1 | 0.946 | 0.844 | 80 | 3.64 | 0.035 | budget_exhausted | nu | 13 |
| k27_imbalanced | 27 | 24 | abs | 2.6.2 | 0.966 | 0.845 | 220 | 10.00 | 0.0105 | budget_exhausted / budget_exhausted_still_improving | nu | 23 |
| k27_short_long | 27 | 24 | abs | 2.6.1 | 0.954 | 0.876 | 80 | 1.82 | 0.035 | budget_exhausted | nu | 18 |
| k27_short_long | 27 | 24 | abs | 2.6.2 | 0.969 | 0.872 | 429 | 9.75 | 0.0105 | converged_plateau / converged | nu | 48 |
| k40_balanced | 40 | 24 | abs | 2.6.1 | 0.930 | 0.836 | 80 | 2.67 | 0.035 | budget_exhausted | nu | 17 |
| k40_balanced | 40 | 24 | abs | 2.6.2 | 0.961 | 0.806 | 300 | 10.00 | 0.0105 | budget_exhausted / budget_exhausted_still_improving | nu | 31 |
| k27_noninformative | 27 | 24 | abs | 2.6.1 | 0.003 | 0.003 | 60 | 3.00 | 0.035 | early_stopping_patience_exhausted | da | 10 |
| k27_noninformative | 27 | 24 | abs | 2.6.2 | 0.054 | 0.034 | 60 | 3.00 | 0.0003889 | converged_plateau / converged | nu | 10 |
| k27_hard_complex | 27 | 97 | complex | 2.6.1 | 0.003 | 0.003 | 60 | 0.73 | 0.035 | early_stopping_patience_exhausted | da | 73 |
| k27_hard_complex | 27 | 97 | complex | 2.6.2 | 0.970 | 0.831 | 820 | 10.00 | 0.001167 | budget_exhausted / budget_exhausted_still_improving | nu | 219 |
| k27_hard | 27 | 97 | abs | 2.6.1 | 0.869 | 0.818 | 80 | 0.98 | 0.035 | budget_exhausted | nu | 55 |
| k27_hard | 27 | 97 | abs | 2.6.2 | 0.958 | 0.872 | 820 | 10.00 | 0.0035 | budget_exhausted / budget_exhausted_still_improving | nu | 185 |

## Observații

Ce arată comparația (măsurat, CPU Float64; fișierul complet: `rezultate-2.1/remediere-2.6.2/optimizator/comparatie-vechi-nou.jsonl`, tabelul detaliat: `comparatie-vechi-nou.md`):

- **Decizia zero a dispărut acolo unde datele au informație.** 2.6.1 a produs decizia zero (starea inițială selectată, `best_step 0`) în trei cazuri: cele două spectre complexe cu 27 de clase și cazul neinformativ. Pe spectrul complex, 2.6.2 ajunge la 0,790 și 0,831. Ultimul este la nivelul optimului convex pătratic pentru aceleași date (0,830, §3.1).
- **Spectrul complex cu 7 clase:** 0,206 → 0,913. 2.6.1 nu avea decizie zero aici, dar decizia afină extrăgea foarte puțin.
- **`abs` pe datele ușoare: practic egal.** Diferențele sunt de −0,006 până la +0,015 (7 clase −0,006; 27 clase +0,004; altă sămânță +0,015; dezechilibrat +0,001; scurte/lungi −0,004). Pe aceste date LR 0,035 cu 80 de pași era deja aproape bun. Nu pretind o îmbunătățire acolo.
- **`abs`, 97 de vorbitori, 480 de binuri:** 0,818 → 0,872. 2.6.1 se oprea sub o epocă (0,98).
- **Regresie la 40 de clase: 0,836 → 0,806 pe vorbitori noi**, deși TRAIN a crescut (0,930 → 0,961). Antrenarea mai lungă (10 epoci) a crescut potrivirea pe vorbitorii TRAIN mai mult decât generalizarea. Bugetul, LR și oprirea se aleg numai din monitorul TRAIN (VALIDATION și TEST nu sunt folosite la optimizare), deci nu există aici o oprire după vorbitori noi. Rămâne o limitare (§12).
- **Date neinformative: niciun rezultat inventat.** F1 0,034 la șansa 0,037. Statusul `converged` descrie optimizatorul (platou atins), nu existența semnalului. Acceptarea strictă respinge formula (testul cu date neinformative).
- **Convergența.** Șapte din unsprezece rulări 2.6.2 se termină cu `budget_exhausted_still_improving`: monitorul TRAIN încă scădea la 10 epoci. În cercetare, o astfel de formulă respinsă devine `optimization_inconclusive` și poate fi reevaluată, nu este declarată respinsă matematic.
- **LR ales automat:** 0,035 (7 clase, `abs`), 0,0105 (majoritatea), 0,0035 (`abs`, 97 de vorbitori), 0,00117 (complex, grila extinsă), 0,00039 (neinformativ).
- **Timpul** pe formulă este de 1–3,4 ori mai mare (de exemplu 73 → 219 s pe complexul mare): 2.6.2 antrenează până la convergență sau 10 epoci, în loc de 60–80 de actualizări. Pe complex, timpul 2.6.1 producea însă decizia zero. Cost suplimentar al sondei LR: 16–96 de actualizări pe loturi de un sfert.
