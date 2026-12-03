| Formulă | vechi VAL | vechi TEST | 2.1 VAL | 2.1 TEST | Δ medie (2.1−vechi) ± abatere între seed-uri | spike max/primul pas vechi | 2.1 | sec vechi | sec 2.1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 abslog(x) | 0.884 | 0.929 | 0.896 | 0.891 | -0.013 ± 0.054 | 3.07 | 3.47 | 14.0 | 25.3 |
| F2 mean(abslog(x)) | 0.563 | 0.624 | 0.644 | 0.715 | +0.086 ± 0.037 | 1.00 | 1.03 | 10.0 | 19.8 |
| F3 mean(mean(abslog(x))) | 0.514 | 0.534 | 0.491 | 0.485 | -0.036 ± 0.018 | 1.00 | 1.03 | 9.7 | 20.9 |
| F4 abs(autocorr1(row2(x))) | 0.372 | 0.388 | 0.337 | 0.395 | -0.014 ± 0.083 | 1.00 | 1.00 | 9.0 | 19.6 |
| F5 norm(row2(p0*x)) | 0.405 | 0.440 | 0.402 | 0.460 | +0.009 ± 0.016 | 1.00 | 1.00 | 9.6 | 19.9 |
| F6 abslog(row2(x)) | 0.878 | 0.890 | 0.895 | 0.921 | +0.024 ± 0.012 | 1.19 | 1.03 | 9.2 | 20.6 |

| Formulă | Fisher spectru inițial → selectat | Fisher trăsături inițial → selectat | fracție vorbitor (trăsături) inițial → selectat | LOSO centroid inițial → selectat |
|---|---:|---:|---:|---:|
| F1 abslog(x) | 0.305 → 0.396 | 0.263 → 0.410 | 0.452 → 0.343 | 0.727 → 0.740 |
| F2 mean(abslog(x)) | 0.305 → 1.134 | 0.089 → 5.167 | 0.830 → 0.609 | 0.205 → 0.697 |
| F3 mean(mean(abslog(x))) | 0.305 → 1.337 | 0.089 → 5.841 | 0.833 → 0.621 | 0.205 → 0.484 |
| F4 abs(autocorr1(row2(x))) | 0.305 → 0.658 | 0.004 → 1.224 | 0.892 → 0.528 | 0.168 → 0.417 |
| F5 norm(row2(p0*x)) | 0.305 → 0.709 | 0.004 → 4.151 | 0.944 → 0.514 | 0.170 → 0.485 |
| F6 abslog(row2(x)) | 0.305 → 0.502 | 0.261 → 0.663 | 0.451 → 0.296 | 0.726 → 0.823 |

Medie generală VAL/TEST: old 0.6185, new 0.6277, new-warmstart 0.6053
