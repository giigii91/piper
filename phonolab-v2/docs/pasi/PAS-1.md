# Pasul 1 — INTERFERENCE și pragul de amplitudine

(textul exact primit)

Continuăm de la C5/D5, commit "8ddbff4". NU aprob etapele C și D.

Îți acord explicit permisiunea să modifici criteriile de măsurare din C, cu justificare matematică.

1. Înlocuiește toleranța fixă de coliniaritate 0,002 pentru INTERFERENCE cu un criteriu statistic bazat pe incertitudinea măsurătorilor, zgomot și covarianță.
2. Remediază fragmentarea artificială a traiectoriilor produsă de acest mecanism.
3. Înlocuiește pragul absolut universal de −100 dBFS cu un mecanism adaptat formatului PCM16, PCM24, Float32/64, cuantizării și zgomotului efectiv.
4. Păstrează componentele slabe măsurabile, fără să transformi zgomotul în componente valide.
5. Separă limitele estimatorului de limitele fizice demonstrate.
6. Aplică remedierile atât offline, cât și cauzal.

Nu relaxa arbitrar criteriile și nu inventa informație nemăsurabilă.

În acest pas efectuezi EXCLUSIV modificările codului. Nu scrii și nu rulezi teste, audituri, benchmark-uri sau TRAIN. La final, enumeră succint fișierele modificate și oprește-te pentru următoarea instrucțiune.

---

## Verificare în cod (fără teste, fără rulări de analiză)

Verificări statice efectuate: `py_compile` pe tot pachetul `phonolab`. `pyflakes` pe fișierele modificate: fără mesaje. `grep` pentru referințe rămase la `absolute_floor`, `absolute_floor_dbfs`, `interference_tolerance` și „−100 dBFS” în `phonolab/`: nu a mai rămas niciuna activă. Singurele potriviri sunt textele care spun că pragul a fost înlocuit. Testele din `tests/` încă folosesc vechile nume și **nu** au fost modificate: testele sunt ultimul pas.

Revizia măsurării: `MEASUREMENT_REVISION = "C6"`. Cheile de cache și checkpoint-urile C5 nu mai sunt reutilizate.

| # | Cerință | Unde în cod | Stare |
|---|---|---|---|
| 1 | Toleranța fixă 0,002 înlocuită cu un criteriu statistic: incertitudine, zgomot, covarianță | `measurement.py`: `Resolution._interference_d2`, `collinear_distance`, `chi2_1_quantile`, `_taper_spectra`, `window_leakage`; câmpul `MeasureConfig.interference_alpha = 1e-3` (prag de fiabilitate, direcția +1) | ✔ vezi detaliile 1 |
| 2 | Fragmentarea artificială a traiectoriilor | aceeași sursă (rata de alarmă falsă controlată); `tracking.py`: `Tracker.rejected_by_cause`, `rejection_summary()`, `"rejected_peaks"` în `describe` și în `causal.assemble` | ✔ vezi detaliile 2 |
| 3 | Pragul −100 dBFS înlocuit cu un mecanism adaptat formatului, cuantizării și zgomotului | `measurement.py`: `sample_statistics`, `frame_reduce`, `frame_format`, `Resolution._floors`, `floor`, `format_floor`, `precision_floor`, `artifact_floor`, `dithered`, `noise_variance`; `absolute_floor_dbfs` și `absolute_floor` eliminate | ✔ vezi detaliile 3 |
| 4 | Componentele slabe măsurabile păstrate; zgomotul nu devine componentă | `Resolution.peaks()` (snr față de `floor` **și** putere > `artifact_floor`); `_reliability` | ✔ vezi detaliile 4 |
| 5 | Limitele estimatorului separate de limitele fizice demonstrate | `CAUSE_*`, `CAUSE_NAMES`, `PHYSICAL_CAUSES`, `ESTIMATOR_CAUSES`, `cause_names`; `Resolution.causes`; `Peaks.causes`, `Peaks.interference_d2`; contoarele trackerului `physical` / `estimator_only` | ✔ vezi detaliile 5 |
| 6 | Offline și cauzal | `Resolution` este același cod pentru offline, `analyze_interior` și `StreamAnalyzer.push`; `CausalEngine.ingest(..., floor, artifact_floor)`; `_ResolutionState.ingest`; `FrameStore.append(..., artifact_floor)`; `region_frame(..., artifact_floor)`; `StreamFrames.artifact_floor` / `.floor` | ✔ vezi detaliile 6 |

### Detalii

**1. Criteriul statistic pentru INTERFERENCE**

Justificarea matematică este că, pentru o componentă cu amplitudine log-liniară și frecvență liniară, `X(t, ω) = x(t) e^{-iωt} G(ν)`. Astfel `ω̂ = 2π f_i(t̂)` pentru orice fereastră: punctele reasignate sunt exact pe dreapta frecvenței instantanee. Necoliniaritatea vine numai din zgomot, din alte componente sau din abaterea de la model.

- **Coordonatele testate**: cele 6 coordonate (t/T, f/B) ale binurilor k−1, k, k+1.
- **Covarianța**: propagată exact la ordinul întâi din zgomotul alb al eșantioanelor, `δr_c = Σ a_c[m] n[m]`.
  - Se folosesc forme închise `P = Σ a_c b̄_d` și `Q = Σ a_c b_d`, calculate din transformatele produselor de ferestre `S_xy` la `k_c−k_d` și `k_c+k_d`.
  - Formulele: `Cov(Re,Re) = σ²Re(P+Q)/2`, `Cov(Im,Im) = σ²Re(P−Q)/2`, `Cov(Re,Im) = σ²Im(Q−P)/2`.
- **Varianța σ² pe vârf** are mai multe surse:
  - varianța zgomotului cadrului (din pragul de zgomot);
  - limitele de format și de precizie;
  - scurgerea celei mai puternice componente din afara lobului (cel mult λ/g ori binul ei maxim; λ și g calculate numeric pentru fiecare fereastră);
  - scurgerea exactă a imaginii-oglindă proprii.
- **Testul**: `D²` este distanța Mahalanobis minimă până la mulțimea configurațiilor coliniare.
  - Calculul: `min_θ eᵀ M(θ)⁻¹ e`, pe o grilă de 90 de unghiuri, urmată de secțiunea de aur.
  - Sub ipoteza unei singure componente liniar modulate, `D² ~ χ²₁`.
  - Vârful este semnalat dacă `D² > χ²₁(1−α)`, cu `α = 10⁻³` (prag 10,83).
- **Puncte sau covarianță ne-finite** → `INTERFERENCE` cu cauza `untestable`.
- **Regula oglinzii** (0 Hz și Nyquist) a rămas neschimbată, cu cauza `image`.
- **Câmpul `collinearity` (SVD)** a rămas doar descriptiv. Nu mai decide nimic.

**2. Fragmentarea traiectoriilor**

Cauza fragmentării era o toleranță fixă, independentă de SNR. Componentele slabe aveau puncte reasignate împrăștiate de propriul zgomot, erau semnalate `INTERFERENCE`, trackerul le excludea și pista se rupea.

Acum rata de semnalare a unei componente unice este α pe vârf, la orice SNR. Probabilitatea de a depăși `max_gap_frames = 4` prin alarme false consecutive este de ordinul α⁵.

Structura trackerului a rămas neschimbată: punctele excluse lasă goluri, nu puncte inventate, iar regula de ocluzie există deja. Se raportează acum `rejected_peaks`, cu numărul total, numărul `physical`, numărul `estimator_only` și defalcarea pe cauză. Astfel se vede dacă o rupere vine dintr-o limită fizică sau dintr-o limită a estimatorului.

**3. Pragul adaptat formatului**

Pentru fiecare cadru, pe propriile sale eșantioane `[start−1, start+size)`, se calculează exact valuarea 2-adică a fiecărui eșantion (`frexp` și biții zero de la coadă).

- **Virgulă fixă**: eșantioanele sunt multipli întregi de `Δ = 2^v`, cu întinderea sub 2³². Asta acoperă PCM 8/16/24/32 la orice câștig putere a lui 2.
  - Fără dither: limita `|E_k| ≤ (Δ/2)Σw`, adică 1 LSB în amplitudine (PCM16 ≈ −90,3 dBFS, PCM24 ≈ −138,5 dBFS).
  - Cu dither (Widrow: `σ̂² − Δ²/12 ≥ Δ²`): eroarea este zgomot alb de varianță Δ²/12. Nu se mai aplică o limită deterministă; eroarea intră în pragul de zgomot.
- **Virgulă mobilă**: `u = 2⁻²⁴` dacă toate eșantioanele sunt reprezentabile float32, altfel `2⁻⁵³`. Limita este `u·|x|max·Σw`.
- **Precizia calculului**: `u_e(log₂N+1)·√(NΣw²)·|x|max`.
- **`artifact_floor`**: `(limită_format + limită_precizie)²`.
- **`floor` (zgomot)**: `max(cuantila cadrului, varianța_format·Σw²·(−ln(1−q)))`.
- **Multicanal**: limitele se combină pentru media canalelor.

**4. Componente slabe și zgomot**

Un vârf trebuie să treacă două condiții:

- să fie cu `snr_db` peste pragul de zgomot al cadrului (neschimbat, 15 dB);
- să fie strict peste `artifact_floor`.

În PCM24 și în float, componentele slabe sub vechiul prag de −100 dBFS rămân măsurabile dacă sunt peste zgomot. În PCM16 fără dither, tot ce este ≤ 1 LSB este exclus, pentru că ar putea fi integral eroare de cuantizare. Niciun criteriu nu a fost relaxat: `snr_db`, `if_tolerance_bins`, `nonstationary_fraction` și `min_chirp_spread` sunt neschimbate.

**5. Limite fizice și limite ale estimatorului**

- **Cauze fizice demonstrate**:
  - `noise`;
  - `format`;
  - `image`;
  - `noncollinear` (necoliniaritate demonstrată la nivelul α: mai multe componente sau o modulație neliniară pe durata ferestrei).
- **Cauze ale estimatorului**:
  - `precision`;
  - `untestable`;
  - `model` (OUTSIDE_LOBE / IF_INCONSISTENT / NONSTATIONARY);
  - `truncated`.

Biții de cauză sunt separați de biții de flag, care au rămas neschimbați pentru compatibilitate.

**6. Offline și cauzal**

- Valorile pe cadru (format, praguri, D²) depind numai de eșantioanele cadrului. Sunt calculate de același cod `Resolution` offline și în streaming.
- Motorul cauzal nu mai recalculează un prag propriu: primește `floor` și `artifact_floor` din `Resolution`.
- `FrameStore`, `transient_at`, `region_frame`, `surfaces` (`floor_energy` pe cadru, `spectral_shape`, `temporal_derivatives`, `cross_resolution`) și `events` (`_bands`, `alive`) folosesc pragul pe cadru.
- `StreamFrames` primește `artifact_floor` și `floor` pe rând. Rândurile fără eșantioane au +∞.

### Limite cunoscute (declarate, nu ascunse)

- Audio reeșantionat sau cu câștig care nu este putere a lui 2 pierde grila de cuantizare. Cadrul este tratat ca float64, iar cuantizarea originală este acoperită numai statistic, prin pragul de zgomot, nu printr-o limită deterministă.
- Termenul de scurgere folosește componenta dominantă din afara lobului (limita lobului lateral de vârf), nu suma tuturor componentelor.
- Distribuția χ²₁ este asimptotică, de ordinul întâi. Calibrarea ei reală, adică rata de alarmă falsă pe SNR și pe rezoluție, se verifică la pasul cu teste.
