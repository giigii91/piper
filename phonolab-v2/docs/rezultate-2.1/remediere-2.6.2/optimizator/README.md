# Rezultatele auditului optimizatorului (2.6.2, partea a treia)

Toate rulările: CPU, Float64, în mediul de dezvoltare (fără GPU). Date sintetice generice (`bench/optimizer_benchmark.py`): fiecare clasă are vârfuri spectrale la binuri aleatoare, fiecare vorbitor scalează frecvențele și amplitudinea, fiecare cadru are fază aleatoare și zgomot. Vorbitorii „noi” (heldout) nu apar în TRAIN.

- `lr-sweep-2.6.1-k27-s97.txt`: optimizatorul 2.6.1 (buget fix 160 pași, patience 1000, fără restarturi) la patru rate de învățare, 27 de clase, 97 de vorbitori, fereastră 480.
- `convex-reference-k27-s97.txt`: optimul convex al deciziei (`fit_model`) pe aceleași date, liniar și pătratic.
- `objective-audit-*.json`: termenii funcției obiectiv, normele gradientului și cosinusul cu gradientul clasificării (`bench/objective_audit.py`), la start și după 40 de pași.
- `adaptive-preliminary-k27-s97.txt`: prima rulare a optimizatorului adaptiv (înainte de extinderea grilei LR și de bugetul minim de 160 de actualizări; păstrată pentru trasabilitate).
- `comparatie-vechi-nou.jsonl` și `comparatie-vechi-nou.md`: 2.6.1 (configurația raportată: 80 de pași, LR 0,035, micro-lot 128) față de 2.6.2 (totul automat, micro-lot 128), aceleași date, partiții și semințe.
- `decizie-praguri.jsonl`: auditul pragurilor la 7, 27 și 40 de clase (`bench/decision_audit.py`).
