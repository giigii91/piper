# Auditul numeric al etapei C

Configurație `1e4fda4b3e547013`; CPU Float64; erori = |măsurat − adevăr analitic|.

| verificare | valoare | limită | rezultat |
|---|---|---|---|
| reconstruction max |x - istft(X)| | 9.99e-16 | < 1e-14 | trece |
| constant 64: frequency max error (Hz) | 0.604 | < 1.0 | trece |
| constant 64: amplitude max relative error | 0.000125 | < 0.0005 | trece |
| constant 64: phase max error (rad) | 0.000136 | < 0.0002 | trece |
| constant 128: frequency max error (Hz) | 0.144 | < 0.2 | trece |
| constant 128: amplitude max relative error | 0.000177 | < 0.0005 | trece |
| constant 128: phase max error (rad) | 8.28e-05 | < 0.0002 | trece |
| constant 256: frequency max error (Hz) | 0.00761 | < 0.01 | trece |
| constant 256: amplitude max relative error | 2.22e-05 | < 0.0005 | trece |
| constant 256: phase max error (rad) | 6.62e-06 | < 0.0002 | trece |
| constant 512: frequency max error (Hz) | 0.00314 | < 0.005 | trece |
| constant 512: amplitude max relative error | 3.63e-05 | < 0.0005 | trece |
| constant 512: phase max error (rad) | 6.9e-06 | < 0.0002 | trece |
| constant 1024: frequency max error (Hz) | 0.000467 | < 0.001 | trece |
| constant 1024: amplitude max relative error | 4.96e-06 | < 0.0005 | trece |
| constant 1024: phase max error (rad) | 2.88e-06 | < 0.0002 | trece |
| chirp 64: frequency max error (Hz) | 0.161 | < 0.3 | trece |
| chirp 64: slope max error (Hz/s) | 23.1 | < 40.0 | trece |
| chirp 64: amplitude max relative error | 0.000158 | < 0.003 | trece |
| chirp 128: frequency max error (Hz) | 0.0532 | < 0.15 | trece |
| chirp 128: slope max error (Hz/s) | 5.21 | < 30.0 | trece |
| chirp 128: amplitude max relative error | 0.000306 | < 0.003 | trece |
| chirp 256: frequency max error (Hz) | 0.0211 | < 0.15 | trece |
| chirp 256: slope max error (Hz/s) | 0.559 | < 10.0 | trece |
| chirp 256: amplitude max relative error | 0.00277 | < 0.003 | trece |
| chirp 512: frequency max error (Hz) | 0.00975 | < 0.15 | trece |
| chirp 512: slope max error (Hz/s) | 0.123 | < 10.0 | trece |
| chirp 512: amplitude max relative error | 0.000192 | < 0.003 | trece |
| chirp 1024: frequency max error (Hz) | 0.00243 | < 0.15 | trece |
| chirp 1024: slope max error (Hz/s) | 0.0248 | < 5.0 | trece |
| chirp 1024: amplitude max relative error | 2.61e-05 | < 0.003 | trece |
| quadratic 256: curvature max error (Hz/s2, truth 5000) | 164 | < 600.0 | trece |
| quadratic 512: curvature max error (Hz/s2, truth 5000) | 11.4 | < 30.0 | trece |
| quadratic 1024: curvature max error (Hz/s2, truth 5000) | 1.41 | < 5.0 | trece |
| sinusoidal 256: inflections found (3 expected) | 3 | = 3 | trece |
| sinusoidal 256: inflection time max error (s) | 7.38e-06 | < 0.001 | trece |
| exponential decay 64: amplitude max relative error | 0.00136 | < 0.002 | trece |
| exponential decay 128: amplitude max relative error | 0.000252 | < 0.002 | trece |
| exponential decay 128: slope max error (dB/s, truth -43.4) | 0.046 | < 2.1715 | trece |
| exponential decay 256: amplitude max relative error | 0.000218 | < 0.002 | trece |
| exponential decay 256: slope max error (dB/s, truth -43.4) | 0.00884 | < 2.1715 | trece |
| exponential decay 512: amplitude max relative error | 0.000266 | < 0.002 | trece |
| exponential decay 512: slope max error (dB/s, truth -43.4) | 0.00019 | < 2.1715 | trece |
| exponential decay 1024: amplitude max relative error | 0.000996 | < 0.002 | trece |
| exponential decay 1024: slope max error (dB/s, truth -43.4) | 7.08e-05 | < 2.1715 | trece |
| onset/offset 64: max error (s) | 0.00013 | < 0.0006 | trece |
| onset 64: order correct | 1 | = 1.0 | trece |
| onset/offset 128: max error (s) | 0.00016 | < 0.0006 | trece |
| onset 128: order correct | 1 | = 1.0 | trece |
| onset/offset 256: max error (s) | 0.000169 | < 0.0006 | trece |
| onset 256: order correct | 1 | = 1.0 | trece |
| onset/offset 512: max error (s) | 0.000248 | < 0.0006 | trece |
| onset 512: order correct | 1 | = 1.0 | trece |
| onset/offset 1024: max error (s) | 0.00048 | < 0.0006 | trece |
| onset 1024: order correct | 1 | = 1.0 | trece |
| crossing 64: tracks switching identity | 0 | = 0 | trece |
| crossing 128: tracks switching identity | 0 | = 0 | trece |
| crossing 256: tracks switching identity | 0 | = 0 | trece |
| crossing 512: tracks switching identity | 0 | = 0 | trece |
| crossing 1024: tracks switching identity | 0 | = 0 | trece |
| click 64: time error (s) | 4.8e-08 | < 1e-06 | trece |
| noise only 64: clean tracks >= 10 points | 0 | = 0 | trece |
| click 128: time error (s) | 1.1e-07 | < 1e-06 | trece |
| noise only 128: clean tracks >= 10 points | 0 | = 0 | trece |
| click 256: time error (s) | 1.01e-07 | < 1e-06 | trece |
| noise only 256: clean tracks >= 10 points | 0 | = 0 | trece |
| click 512: time error (s) | 2.18e-07 | < 1e-06 | trece |
| noise only 512: clean tracks >= 10 points | 0 | = 0 | trece |
| click 1024: time error (s) | 2.31e-07 | < 1e-06 | trece |
| noise only 1024: clean tracks >= 10 points | 0 | = 0 | trece |
| -120 dBFS 64: clean points | 0 | = 0 | trece |
| fade to zero 64: points after zero | 0 | = 0 | trece |
| -120 dBFS 128: clean points | 0 | = 0 | trece |
| fade to zero 128: points after zero | 0 | = 0 | trece |
| -120 dBFS 256: clean points | 0 | = 0 | trece |
| fade to zero 256: points after zero | 0 | = 0 | trece |
| -120 dBFS 512: clean points | 0 | = 0 | trece |
| fade to zero 512: points after zero | 0 | = 0 | trece |
| -120 dBFS 1024: clean points | 0 | = 0 | trece |
| fade to zero 1024: points after zero | 0 | = 0 | trece |
| phase jump 64: magnitude error (rad) | 0.000151 | < 0.00034007164347134116 | trece |
| phase jump 128: magnitude error (rad) | 0.000348 | < 0.0008399321387038654 | trece |
| phase jump 256: magnitude error (rad) | 0.00432 | < 0.006161367014854386 | trece |
| phase jump 512: magnitude error (rad) | 0.00606 | < 0.008887761100286955 | trece |
| phase jump 1024: magnitude error (rad) | 0.00618 | < 0.008809018666745296 | trece |
| same stationary component at 5 resolutions: frequency spread (Hz) | 0.000151 | < 0.001 | trece |
| same chirp at 5 resolutions: slope spread (Hz/s) | 0.193 | < 1.0 | trece |
| harmonics 64: clean points off harmonics (verifiable interior) | 0 | = 0 | trece |
| harmonics 128: clean points off harmonics (verifiable interior) | 0 | = 0 | trece |
| harmonics 256: clean points off harmonics (verifiable interior) | 0 | = 0 | trece |
| harmonics 512: clean points off harmonics (verifiable interior) | 0 | = 0 | trece |
| harmonics 512: harmonics tracked >= 90% (resolved case) | 24 | = 24 | trece |
| harmonics 512: frequency max error (Hz) | 0.0391 | < 0.05 | trece |
| harmonics 512: amplitude max relative error | 0.000983 | < 0.002 | trece |
| harmonics 1024: clean points off harmonics (verifiable interior) | 0 | = 0 | trece |
| harmonics 1024: harmonics tracked >= 90% (resolved case) | 24 | = 24 | trece |
| harmonics 1024: frequency max error (Hz) | 0.013 | < 0.05 | trece |
| harmonics 1024: amplitude max relative error | 0.000301 | < 0.002 | trece |
| causal 64: tracks with clean points (non-vacuous) | 1 | = 1.0 | trece |
| streaming 64: peaks identical (count, NaN pattern) | 1 | = 1.0 | trece |
| causal 128: tracks with clean points (non-vacuous) | 1 | = 1.0 | trece |
| streaming 128: peaks identical (count, NaN pattern) | 1 | = 1.0 | trece |
| causal 256: tracks with clean points (non-vacuous) | 1 | = 1.0 | trece |
| streaming 256: peaks identical (count, NaN pattern) | 1 | = 1.0 | trece |
| causal 512: tracks with clean points (non-vacuous) | 1 | = 1.0 | trece |
| streaming 512: peaks identical (count, NaN pattern) | 1 | = 1.0 | trece |
| causal 1024: tracks with clean points (non-vacuous) | 1 | = 1.0 | trece |
| streaming 1024: peaks identical (count, NaN pattern) | 1 | = 1.0 | trece |
| streaming (full history): every descriptor, flag, relation |offline - streaming| | 1.11e-10 | < 1e-09 | trece |
| streaming (bounded history): every descriptor, flag, relation |offline - streaming| | 1.11e-10 | < 1e-09 | trece |
| prefix: identical results before the first difference | 0 | < 1e-12 | trece |
| prefix: points compared (non-vacuous) | 1 | = 1.0 | trece |
| closed-form cosine window transform vs direct sum (relative) | 2.52e-15 | < 1e-12 | trece |
| Parseval energy of two tones at 4 resolutions: max error (dB) | 2.33e-09 | < 0.001 | trece |
| chirp 2000 Hz/s: centroid slope error (Hz/s) | 6.24e-08 | < 1.0 | trece |
| chirp 2 Hz/ms: energy displacement (W1) error (Hz/ms) | 1.2e-07 | < 0.01 | trece |
| causal click: window-centre spread across resolutions <= one hop (s) | 0 | < 0.001000001 | trece |
| state: short_interval_64ms_unmeasurable | 1 | = 1.0 | trece |
| state: silence_centroid_unmeasurable | 1 | = 1.0 | trece |
| state: noise_long_tracks_absent | 1 | = 1.0 | trece |
| state: noise_energy_present | 1 | = 1.0 | trece |

## Timp per secundă de audio (CPU)

- analiza (5 rezoluții, STFT complex + transformatele însoțitoare): 0.066 s
- descriptori, urmărire, relații, tranzienți, regiuni: 2.055 s

