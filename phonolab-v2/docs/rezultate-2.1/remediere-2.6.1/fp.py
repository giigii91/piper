import numpy as np
from phonolab.validation import AcceptanceCriteria, Observation, Prediction, classify, evaluate
L = ("a", "e", "i")
def row(rec, spk, labels, decision):
    obs = Observation(rec, spk, rec, "normal", labels, False)
    s = np.where(decision, 0.9, 0.1)
    return Prediction(obs, s, s[None, :], np.asarray(decision))
rows = []
for spk in ("s1", "s2", "s3", "s4"):
    for k, lab in enumerate(L):
        for rep in range(3):
            d = np.zeros(3, bool); d[k] = True
            rows.append(row(f"{spk}{lab}{rep}", spk, (lab,), d))
# one false positive: an "a" recording also decided as "e" (sensitivity stays 100%)
rows[0] = row("s1a0", "s1", ("a",), np.array([True, True, False]))
rep = evaluate(rows, L)
for strict in (False, True):
    r = classify(rep, AcceptanceCriteria(strict=strict), train_macro_f1=1, adjusted_p=0.01)
    print("strict", strict, r["status"], {k: v for k, v in r["validation_checks"].items() if not v})
print({k: (v["recall"], v["false_positive"], v["specificity"]) for k, v in rep["per_record"]["per_label"].items()})
