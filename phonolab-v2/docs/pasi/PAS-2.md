# Pasul 2 — UNRESOLVED și pierderea informației

(textul exact primit)

Finalizează remedierea mecanismului multirezoluție din "crossres.py", "tracking.py" și "causal.py".

1. Verifică staționaritatea pe întregul interval relevant, nu numai prin compararea a două cadre.
2. Lipsa estimării chirp-ului nu reprezintă dovadă de staționaritate.
3. Simetria spectrală nu demonstrează modulația, iar asimetria nu demonstrează existența mai multor componente. Păstrează interpretările fizice alternative când semnalul nu permite diferențierea lor.
4. Utilizează efectiv "LongFrame.clean". Vârfurile nesigure nu trebuie să devină automat dovezi decisive de amestec.
5. Verifică reziduul spectral, localizarea temporală și identitatea componentelor, inclusiv în modulații simultane de amplitudine și frecvență.
6. Separă calitatea măsurătorii locale de ambiguitatea multirezoluție.
7. Elimină filtrarea globală nejustificată prin "flags == 0". Măsurătorile locale valide trebuie să rămână cercetabile, fără a fi prezentate drept componente fizice individuale confirmate.
8. Păstrează paritatea offline/streaming, cauzalitatea, memoria limitată și disponibilitatea rapidă a măsurătorilor locale.

Verifică toate funcțiile consumatoare ale acestor marcaje, inclusiv etapa D.

EXCLUSIV implementare. Fără scrierea sau executarea testelor, fără audituri, benchmark-uri și TRAIN. Raportează succint modificările și oprește-te.

---

## Verificare (statică: py_compile pe `phonolab/*.py`, pyflakes pe fișierele modificate, grep; fără teste)

Revizii: `MEASUREMENT_REVISION` C7, `SURFACES_REVISION` C7, `EVENTS_REVISION` D6 (cache-urile vechi devin invalide).

1. **Staționaritate pe tot intervalul**: `LongFrame._interval_stationary` (crossres.py:339). Condiții:
   - vârful este valid local;
   - în *fiecare* cadru al rezoluției lungi din jumătatea de fereastră anterioară există un vârf valid la cel mult un bin (fără cadre lipsă, interval observat de la început);
   - panta LS pe toate cadrele produce sub un bin pe fereastră.

   Istoria este furnizată la fel offline (`tracking._history_of`) și cauzal (`_ResolutionState._history`). Comparația cu un singur cadru anterior (`_earlier`) a fost eliminată.
2. **Chirp lipsă ≠ staționar**: un chirp măsurat trebuie să baleieze sub un bin (crossres.py:350); un chirp NaN nu contează, decide doar testul pe interval. `model_parameters` documentează `c = 0` ca model de sinteză, nu ca dovadă.
3. **Simetrie/asimetrie**: `_symmetric` produce doar `detail["pattern"]` (descriptiv). Liniile distincte atribuibile primesc ALTERNATIVES cu `interpretations = ("one_modulated_component", "several_components")` → AMBIGUOUS, nu UNRESOLVED. Statusul MODULATION și `persistent` au fost eliminate.
4. **`LongFrame.clean` folosit efectiv**: reziduul neexplicat doar la vârfuri nevalide dă UNCERTAIN (crossres.py:503), niciodată MIXTURE. Liniile staționare cer `clean`, iar `clean` = `local_valid(...)` atât offline, cât și cauzal.
5. **Reziduu, localizare temporală, identitate** (`_residual_status`):
   - reziduul spectral este comparat cu toleranța conținutului din lob;
   - timpul reasignat al reziduului este verificat față de fereastra punctului (ELSEWHERE în afara ei);
   - identitatea: linia proprie (carrier) se distinge de liniile distincte și de celelalte vârfuri valide ale rezoluției scurte;
   - MIXTURE se dă numai când ambele rezoluții arată două componente în lob;
   - reziduul doar la linia proprie dă OWN_LINE (AM+FM pe aceeași componentă), fără marcaj;
   - AM+FM simultan cu linii laterale asimetrice dă ALTERNATIVES.
6. **Separarea local / multirezoluție**:
   - `flags` = numai calitatea locală;
   - `cross_flags` = UNRESOLVED/AMBIGUOUS (`Track.cross_flags`, tracking.py:75 și :1101; causal `finalize`);
   - grep `flags |=` / `track.flags[...] =` în tracking/causal: nicio apariție;
   - `CROSS_FLAGS` / `LOCAL_FLAGS` sunt definite în measurement.py.
7. **Fără filtrare globală `flags == 0`**:
   - `local_valid` este folosit pentru fituri, fază, relații, reziduul lobului, `LongFrame.clean`, onset/offset și momentele perechilor;
   - `confirmed_mask` (local valid și `cross_flags == 0`) este folosit doar acolo unde se afirmă o componentă individuală confirmată: suprafețele de traiectorie și comparațiile cu adevărul din `measure_audit` și `surface_audit`;
   - noi contoare: `confirmed_points`, `unresolved_points`, `ambiguous_points` (descriptori offline și cauzal), `confirmed_common_frames` (relații), `unconfirmed_track_points` (suprafețe);
   - grep `flags"] == 0` / `flags == 0` în `phonolab/*.py`: rămân doar documentația și `stage_d_audit.py:233`, care se aplică pe vârfuri (locale prin definiție).
8. **Paritate, cauzalitate, memorie, latență**:
   - același `classify` și același istoric (doar trecut) în ambele variante;
   - punctele fără cadru lung primesc UNAVAILABLE în ambele;
   - CROSSING după MIXTURE/ALTERNATIVES în ambele;
   - motorul cauzal calculează măsurătoarea locală la ingest (`_add_point`, `local_available_s` = ancora cadrului): fituri, fază, onset (`by_time = store.end > limit`), momentele perechilor;
   - dovezile multirezoluție sunt calculate la `finalize` (`cross`, `cross_flags`, `available_s`, `pairs.confirm`);
   - memoria: cadrele lungi sunt păstrate încă `size // 2` pentru istoric (`_trim`), `recent`/`_earlier` au fost eliminate;
   - `latency_report` actualizat: clean_point, fituri, fază și onset la `own`; confirmed_point și flag_unresolved la `unresolved`, cu `confirm_past`.

**Consumatori, inclusiv etapa D**:
- `events._components`:
  - punctele valide local formează componentele;
  - câmp nou `confirmed_points`, cu `unconfirmed_points` per interval;
  - `complete` cere `unconfirmed == 0`;
  - `rank` devine nesigur peste o componentă neconfirmată.
- `surfaces`: traiectoriile folosesc puncte confirmate, iar `track_count_change` folosește puncte confirmate.
- `measure_run`:
  - coloanele `cross` și `cross_flags` sunt restaurate ca int64 (`_INTEGER`);
  - rezumatul conține `confirmed_points` și `ambiguous_points`.
- `stage_d_audit`, `trajectory`, `stage_d`: nu folosesc marcajele punctelor de traiectorie (verificat cu grep).

**Rezultat static**:
- `py_compile phonolab/*.py`: OK;
- pyflakes pe crossres, tracking, causal, measurement, events, surfaces, surface_audit, measure_audit, measure_run: fără mesaje.

**Neexecutat** (conform instrucțiunii): teste, audituri, benchmark-uri, TRAIN.
