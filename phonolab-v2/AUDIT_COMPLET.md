# Audit independent Phonolab V2 după PASUL 9

**C și D au defecte care pot produce dovezi favorabile artificiale.** Două copii ale aceluiași semnal pot participa la ambele faze ale replicării. Separat, clasificarea stabilității native poate declara reproducerea când testul fonetic în interiorul unității nu a dat un rezultat. Niciuna dintre condiții nu dovedește că un anumit rezultat istoric a fost afectat. Pentru această atribuire ar fi necesare populațiile efective, revizia producătoare și urmele deciziei.

Auditul privește numai `phonolab-v2/` de pe ramura `ccr-f01b93b3-6fni21`, la commitul `e10e1927e2c36adea302d591ccdf25c69047a679`. Cele 62 de module din pachet au fost urmărite de la CLI sau API la consumatorii rezultatelor. Au fost citite și cele 36 de fișiere de teste, cele 7 scripturi de benchmark, 64 de scripturi istorice, 3 configurații și 49 de documente. În total, **221 de fișiere și 67.204 linii inspectate**, din **721 de căi inventariate**. Pentru celelalte 500, registrul precizează tipul și verificarea aplicabilă. Revizia a fost citită direct din obiectele Git. Apelurile cu receptor dinamic nedeterminabil sunt inventariate în anexa registrului. Textul după etapa A și prompturile PAS sunt cele păstrate în revizie; conversațiile externe nu pot fi autentificate prin acest arbore. [Arborele exact al auditului](https://github.com/giigii91/piper/tree/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2)

## Bilanț

| Clasificare | Număr | Semnificație în acest raport |
|---|---:|---|
| CRITICAL | 2 | Poate compromite însăși dovada de replicare sau de stabilitate fonetică. |
| HIGH | 86 | Comportament obligatoriu cu rezultat eronat, pierdere de informație, imposibilitate de utilizare ori contract de măsurare încălcat. |
| MEDIUM | 64 | Defect demonstrabil cu efect local, condițional sau limitat la anumite moduri ori instrumente. |
| LOW | 4 | Defect minor de implementare, diagnostic sau documentare. |
| **Total defecte distincte** | **156** | Cele 160 de observații inițiale includ patru manifestări reunite cu problema lor comună. |

Pentru cerințele numerotate, bilanțul este **0 integrale, 32 parțiale, 0 complet lipsă dintre cele scadente și 2 rezervate unor etape viitoare**. Punctul 34 este o obligație de proces documentar. În cazul R5, de exemplu, toate perechile de benzi sunt generate, dar valorile și stările de la intrarea în relații pot fi incorecte. Matricea include cele 81 de puncte numerotate din PAS 1–9, obligația suplimentară de emitere a grupurilor și trimiteri la contractele A–D. [Matricea cerințelor](AUDIT_CERINTE_34.md)

Grupările de mai jos păstrează consecințele și probele distincte fără a dubla totalul. ST-15 este inclus în DSR-11 (exclusivitate și BH), ST-07 în DSR-17 (identificabilitate în ajustare și diagnostic), AR-04 în AC-12 (egalități de rang în două implementări), iar AC-33 în DSR-22 (aceeași reprezentare a rezoluțiilor fracționare, trei consumatori afectați). ST-03 și DSR-13 sunt distincte: prima confuzie apare între rezumate statistice de proprietăți, cealaltă între vectori normalizați ai relațiilor.

**Aria constatărilor.** AC și DSR privesc în principal măsurarea C și cercetarea D. ST include și integritatea datelor în B. EN tratează și motorul anterior, infrastructura de calcul, optimizatorul și exportul deja prezente. AR privește reproductibilitatea instrumentelor istorice. TS și INT includ defecte ale codului executabil descoperite urmărind o probă sau traversând interfața dintre module. Severitatea unei constatări dintr-un instrument istoric se judecă în aria acelui instrument. [Registrul pe fișiere](AUDIT_COVERAGE.md)

## Cele zece ipoteze formulate după PASUL 9

| Nr. | Verdict | Dovada determinantă și limita ei |
|---:|---|---|
| 1 | Confirmată · DSR-01 | Gradientul interacțiunii centrate se anulează în origine. Cu abateri independente de SD 2 și 3 rămâne SE=6 din termenul de produs. |
| 2 | Confirmată · DSR-02 | Calea globală evaluează λ=1 cu SE=0 înainte de a folosi indicatorul de identificabilitate. Calea rară are gardă. |
| 3 | Confirmată · DSR-03 | Pentru lanțuri și familiile lazy, după commitul lotului există o fereastră înainte de salvarea frontierei/cursorului. Opt rezultate pot fi urmate de încă opt deși cererea era de opt. |
| 4 | Confirmată · DSR-04 | Estimările rare fără selecție BH pot lăsa numai contoare în export. O copie opțională în checkpoint nu completează raportul final. |
| 5 | Confirmată · DSR-05 | Continuarea D nu avansează automat frontiera de colectare a grupurilor. La mărirea bugetului se pot recalcula intersecții, chiar când se refolosesc descriptorii. |
| 6 | Confirmată · DSR-06 | Tabele autentice pentru aceeași sursă și aceleași intervale pot fi reunite deși au alte hopuri sau ferestre. |
| 7 | Confirmată · DSR-07 | O familie epuizată pentru un singur descriptor poate rămâne închisă după adăugarea unui al doilea descriptor compatibil. |
| 8 | Confirmată · DSR-08 | Prima evaluare primește lanțul complet. Proiecția de câmpuri pierde `chain`, iar reevaluarea pentru contraexemple poate produce `KeyError`. |
| 9 | Confirmată · DSR-09 | Contorul global poate marca o revizie nouă ca assumed. Opțiunea de acceptare ajunge la EventSet, iar includerea descriptorilor agregați C cere în continuare VERIFIED. |
| 10 | Confirmată condiționat · DSR-10 | Istoricul funcționează între revizii din aceeași bază. Schimbarea cheii care selectează alt fișier SQLite lasă cercetarea precedentă în afara raportului curent. |

## Traseele cu impact asupra deciziei

- **Achiziție și identitate.** CLI → încărcător B → context C → cache de evenimente → EventSet. Verificarea identității PCM la intrare nu asigură păstrarea aceleiași identități în splitul D. Interfețele care acceptă direct un EventSet sau un split necesită gărzi proprii. DSR-06, DSR-20, DSR-23, DSR-25, DSR-26, DSR-32, DSR-33.
- **Semnal și evenimente.** Eșantioane → STFT complexă → vârfuri și praguri → traiectorii → corespondențe între rezoluții → proprietăți și stări. O eroare de unități, de suport temporal sau de certitudine se poate propaga până la proprietățile pe fonem. Modul offline și cel cauzal au convenții distincte de ancorare. AC-02, AC-06, AC-08, AC-09, AC-16, AC-17, AC-19, AC-40–43, TS-07, INT-06.
- **Evidență statistică.** Proprietăți și măști → split intern → ajustarea coeficienților → inferență pe unități → corecție multiplă → confirmarea definiției selectate → verdict/acustică/export. Posibile erori diferite sunt pseudoreplicarea la prezență, un design cu rang deficient și confundarea unui test absent cu rezultat favorabil. DSR-01, DSR-02, DSR-08, DSR-11, DSR-17, ST-01, ST-23, ST-27, ST-28.
- **Continuitate.** CLI → bugetul cererii → generatorul fiecărei familii → lotul evaluat → progres SQLite → istoric și export. Corectitudinea cere aceeași mulțime de rezultate și aceeași cheltuială după repornire. Există cazuri de reevaluare, omisiune și amestec între generații. DSR-03–05, DSR-07, DSR-09–10, DSR-21.

[Ordinea remedierilor](AUDIT_REMEDIERI.md) · [Planul testelor PASUL 10](AUDIT_TESTE_PAS_10.md)

## CRITICAL · 2 defecte

### DSR-23 · CRITICAL · Aceeași înregistrare fizică poate apărea în discovery și held-out

`phonolab/dataset.py:626–647,707–709` grupează fișierele și PCM identice la împărțirea inițială; `context.py:118–123,327–333` transferă în Segment numele sursei, dar nu grupul de identitate B. `stage_d.py:541–545,2467–2475` și `cancellation.py:44–50` refac separarea TRAIN prin hash numai pe numele înregistrării în modul implicit. Două surse TRAIN sub nume diferite cu același PCM pot primi părți diferite, indiferent că `source_pcm_sha256` și hash-urile segmentelor sunt deja disponibile. Atunci o replicare pe aceleași observații poate primi verdict favorabil; o declarație de independență nu corectează suprapunerea. R12/15/21/24/31. Construiți componente conexe de identitate și duplicate înainte de splitul interior, refuzați suprapunerea efectivă și păstrați auditul perechilor interzise. Regresie: copii redenumite ale aceleiași surse și aceleași intervale, cu ID-uri ale căror hash-uri cad în părți opuse.

L48 · `h = int(hashlib.sha256(f"{salt}:{unit}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L48)).

### ST-23 · CRITICAL · Calea stabilității native poate declara reproducerea fără test fonetic valid

`phonolab/stage_d.py:744–758`, `decompose_features`; `phonolab/decompose.py:451–475`, `classify`; `phonolab/contrasts.py:599–607,619–625`, `paths` (D12/21/22/24/31).

Pentru un test intra-unitate neefectuat, `label_dependent=None`. Clasificatorul preia CI separată a blocului label și verifică `label_dependent is not False`, condiție adevărată pentru None. În plus `unit_ci` este doar CI a blocului ajustat chiar când `unit_total` (maxim ajustat/marginal) e mult mai mare. De exemplu IC ajustat între 0 și 0,03, IC marginal între 0,30 și 0,50, IC al etichetei între 0,20 și 0,40, două etichete acoperite și test intra-unitate neinformativ: pragurile actuale permit LABEL. Dacă și pe held-out apare LABEL, `REPRODUCED_HELD_OUT_EXPLORATORY` poate fi publicat deși `within_unit_label_bh` este fals. Lipsa suportului în `neighbour_effect` și un coeficient omega² estimabil pot coexista, fiind criterii diferite.

Remediere propusă. Leagă verdictul nativ de testul predefinit valid, BH afirmativ și limita superioară a CI pentru parametrul `unit_total`. Expune și estimările descriptive când lipsește o premisă.

Regresie PAS 10. Cu subseturi care au cel puțin două etichete acoperite, testează separat test absent, CI absentă și diferență mare între efectul marginal și cel ajustat. Niciuna nu poate confirma stabilitatea în condițiile respective.

L462 · `label_on = label_ci[0] >= effect_size and label_dependent is not False` ([phonolab/decompose.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/decompose.py#L462)).

## HIGH · 86 defecte

### DSR-01 · HIGH · Gradient nul al produsului centrat (ipoteza 1)

`phonolab/grammar.py:1047–1050,1058–1061,1071–1094,1115–1126,1239–1246`, `evaluate/stability`. La x=m și y=n, gradienții măsurătorilor și medianelor sunt nuli. Și limita aritmetică devine zero. Pentru erori independente centrate de SD 2 și 3 și centre cunoscute exact, Var(εx εy)=4·9=36. SE real 6, SE raportat 0. Un zero exact al valorii pe intrările stocate poate fi corect și simultan incert acustic. Media varianțelor pe rânduri poate favoriza o clasă acustică. R10/11/26, PAS 6/9. Propagați produsul cu momente justificate sau limite de interval, cu stare nedeterminată dacă acestea lipsesc. Regresie: ambii factori nuli, unul nul, factori corelați, mediane estimate.

L1050 · `grads = [xs[1] - m[1], xs[0] - m[0]]` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L1050)).

### DSR-02 · HIGH · λ neidentificabil devine un coeficient exact (ipoteza 2)

`phonolab/cancellation.py:107–133,185–199,219–242,344–372`, `fit_lambda_se/discover/confirm`; `stage_d.py:1304–1318`. Ramurile `return 1.0, 0.0, False` ajung în evaluarea globală prin `evaluate(..., lam, lam_se=...)`; indicatorul `lambda_fitted` este stocat după evaluare. Doar calea rară îl folosește ca gardă. Cu unități având efect identic la intrarea a, calculul poate prezenta b−a ca estimarea optimă, cu incertitudine nulă a coeficientului. Pragurile ulterioare pot refuza anumite seturi, fără a repara identitatea formulei. R10/11/25. Propagați neidentificabilitatea până la ieșire și păstrați diferența fixă ca ipoteză proprie. Regresie: varianță zero și sub cinci unități, compararea ambelor căi și a raportului.

L129 · `return 1.0, 0.0, False` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L129)).

### DSR-03 · HIGH · Rezultate și progres în tranzacții diferite (ipoteza 3)

`phonolab/stage_d.py:1133–1166,1215–1246,1371–1377,1706–1725,2256–2263,2314–2339`, `_chain_search/_lazy_search/RelationLedger`. `evaluate_all` comite rezultatele, apoi alte tranzacții persistă frontiera și cursorul. Dacă un proces se oprește după comiterea primelor opt rezultate cu țintă opt și cursor zero, reluarea le consideră cunoscute fără consum și poate calcula încă opt. Dacă frontiera a fost deja salvată, contorul rămâne în urmă. Registrul de relații eager recalculează setul cunoscut separat la 1696–1703, deci exemplul privește lanțurile și familiile lazy, inclusiv cele rare. R16/33, PAS 8–9. Comiteți împreună lotul, operația, cursorul și frontiera sau reconstruiți progresul din jurnal unic. Regresie: oprire între fiecare pereche de scrieri, identitate exactă de mulțimi, contoare și țintă față de parcurgerea continuă.

L1163 · `ledger.set_state(chain_cursor=spent + fresh)` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L1163)).

### DSR-04 · HIGH · Estimările descriptive dispar înainte de export (ipoteza 4)

`phonolab/rare.py:170–186,232–252`, `contrast/select_candidates`; `phonolab/stage_d.py:1394–1412,1541–1561,2958–2961`, `_rare_relations/_rare_path/write_report`. Se calculează estimările de prezență și valoare și numărul unităților, apoi se serializează individual numai intrările trecute de BH. Sub șase unități informative, chiar un contrast descriptiv nenul lasă doar contoare globale. Și proprietățile selectate sunt trunchiate la 200. Un checkpoint poate conține informații suplimentare, dar este opțional și distinct de export. R13/20/27, PAS 7–9. Export complet pe etichetă și proprietate/relație cu stare, estimări, numitori și decizie, păstrând rezumatul scurt. Regresie: etichetă cu 3 unități, relație descriptivă și proprietate nesemnificativă identificabile după citirea raportului.

L1561 · `candidates=props[:top], candidates_total=len(props))` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L1561)).

### DSR-05 · HIGH · Continuarea grupurilor omite frontiera de generare (ipoteza 5)

`phonolab/cli.py:875–916,923–933`, ramura `stage-d`; `stage_d.py:365–370,415–419`; `events.py:963–1015,1688–1723,1988–2006`, `group_candidates/segment_features/GroupLedger.plan`. `--continue-search` trece doar la analiza relațiilor. Același buget de grup și NPZ valid reutilizează întregul EventSet. La creșterea explicită a bugetului, `group_candidates` pornește cu `spent=0; level={}` și recalculează perechi și intersecții anterioare. SQLite refolosește indicatorii grupului după generare. Ex.: un nivel incomplet de triplete este abandonat la 1010–1011 și reconstruit la următoarea cerere. R1/3/16/33. Persistați frontiera, conținutul intersecțiilor și ținta incrementală a colectării. Regresie: comparați succesiunea intersecțiilor și grupurile între continuări repetate și o singură parcurgere.

L987 · `common = np.intersect1d(frame_sets[a], frame_sets[b], assume_unique=True)` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L987)).

### DSR-06 · HIGH · Configurații C și D verificate separat (ipoteza 6)

`phonolab/stage_d.py:491–493,2614–2639,2694–2705`, `eventset_provenance/analyze`; `context.py:661–670,682–706`, `verify_provenance`. D transmite la verificarea C doar dicționarul segmentelor. Cheile fiecărui tabel se reconstruiesc cu propria configurație. Două tabele autentice, aliniate la aceleași intervale, cu aceeași etichetă de rezoluție și hop sau fereastră diferite pot fi combinate ca și cum ar descrie aceeași măsurătoare. R6/8/16/31, PAS 8–9. Definiți și comparați configurația efectivă pentru fiecare combinație care presupune comparabilitate. Regresie: aceleași surse și revizii, schimbarea doar a ferestrei, a hopului și control pozitiv cu configurații identice.

L2618 · `provenance = verify_provenance(context_table, {str(item.get("segment_id")): item for item in eventset.meta})` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L2618)).

### DSR-07 · HIGH · Extinderea pool-ului rar invalidează pozițiile vechi (ipoteza 7)

`phonolab/stage_d.py:1088–1098,1194–1216,1379–1393,1514–1525,1569–1577`; `grammar.py:435–459,613–643`. `pool=admitted[:target]` crește, dar familiile rămân epuizate după nume și pozițiile numerice se aplică unei alte enumerări sortate. Într-un pool cu o singură proprietate familia de diferențe este goală. Adăugarea unei a doua cu aceeași unitate produce o relație la poziția 0 într-o familie exclusă din heap. Și un seed cu un singur token rămâne epuizat la apariția celui de-al doilea. Omisiunea persistă la buget nelimitat. R4/10/13/16/33. Identitate și versiune pentru spațiu, extensie după chei semantice, redeschiderea nodurilor afectate și deduplicare după identitatea relației. Regresie: creștere 1→2→3, compararea universului final cu generarea de la zero.

L1197 · `exhausted = set(state("lazy_exhausted", []) or []) & set(families)` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L1197)).

### DSR-08 · HIGH · Confirmarea pierde definiția executabilă (ipoteza 8)

`phonolab/cancellation.py:363–368`, `confirm`; `grammar.py:215–220,408–420,487,799–804,972–985`; `stage_d.py:1792–1804`. Confirmarea evaluează corect obiectul complet și apoi proiectează o listă de câmpuri care omite `chain`. Reevaluarea pentru contraexemple accesează `relation["chain"]` și oprește analiza cu KeyError chiar dacă verdictul a fost insuficient. Se pierde și `exact` din operatorul abs_per_duration, precum și identitatea intrărilor `cancelled` în obiectul exportat. R4/10/16/24. Transportați definiția completă ca obiect serializabil distinct de rezultat. Regresie: lanț selectat cu și fără suport held-out, apoi reevaluare după serializare, plus egalitatea SE și intrărilor anulate pentru timpi indexați.

L366 · `entry = {k: item.get(k) for k in ("name", "op", "inputs", "family", "lambda", "lambda_se", "medians",` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L366)).

### DSR-09 · HIGH · Proveniență atribuită întregii baze și acceptare C inconsistentă (ipoteza 9)

`phonolab/provenance.py:140–165`, `check_producer`; `context.py:440–445,470–471,704–706`; `events.py:2066–2070,2080–2081`; `cli.py:878,928–932`; `stage_d.py:2393–2397,2614–2632`. `SELECT COUNT(*)` numără și reviziile vechi. O bază cu numai chei A marchează prima revizie B ca `COMPATIBLE_ASSUMED` înainte de a scrie vreo măsurătoare B, iar starea rămâne înregistrată. Mai mult, `--accept-assumed-cache` admite EventSet-ul, însă descriptorii C se includ numai pentru `VERIFIED`. R6/16/31. Atribuiți proveniență fiecărei intrări/revizii și aplicați politica declarată ambelor surse, cu marcaje separate. Regresie: bază mixtă A/B, tabel C asumat cu opțiunea activată/dezactivată, matricea completă a deciziilor.

L2081 · `return int(self.connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L2081)).

### DSR-10 · HIGH · Istoricul nu traversează schimbarea cheii (ipoteza 10)

`phonolab/stage_d.py:1987–2007,2072–2076,2141–2147,2242–2254,2420–2427`, `eventset_digest/Checkpoint.ledger/RelationLedger.history/analyze`. Fișierul este `{self.key}-{name}.sqlite`; cererea SQL privește numai conexiunea curentă. Digestul include revizii de măsurare/features și producător. Aceeași bază permite istoric multi-revizie dacă se schimbă numai codul fazei D. Când se schimbă digestul EventSet sau materialul global, verdictul anterior rămâne în alt fișier și raportul curent îl omite. R16/33. Introduceți catalogul de istoric cu identitatea corpusului și filiația reviziilor, distinct de cheile de reutilizare numerică. Regresie: două revizii ale producătorului pe același corpus, istoric vizibil cu validitate istorică și fără reutilizare a scorurilor.

L2146 · `return RelationLedger(self.directory / f"{self.key}-{name}.sqlite",` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L2146)).

### AC-01 · HIGH · Pragul determinist este prea mic pentru ferestre cu ponderi negative

`phonolab/measurement.py:109–116, 620–622, 699–715, 781–788, 830–833`, `Resolution._floors/peaks`. Formula `format_amplitude = (...) * self.window_sum` aplică Σw în locul lui Σ|w|. Pentru flat-top, w[0]≈−0,000421. La binul DC, alegerea erorilor e[n]=(Δ/2)sign(w[n]) dă exact (Δ/2)Σ|w|, peste pretinsa bornă. Și pentru binuri interioare trebuie demonstrată separat o bornă. Un coeficient poate depăși pragul publicat fără a fi distinct de eroarea de format. Afectează PAS 1/9, cerințele 8/11. Folosiți norma L1 a ferestrei efective. Regresie: tablou sintetic de erori cu semne alternante conform ponderilor, inclusiv comparație cu Hann.

L709 · `format_amplitude = (fmt["bound_fixed"] + fmt["bound_float"]) * self.window_sum` ([phonolab/measurement.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measurement.py#L709)).

### AC-02 · HIGH · Puterea și avansul de fază se pierd înainte de conversia în Float64

`phonolab/measurement.py:649–671, 781–795, 829–832`, `Resolution.power/frequency_lag`. Cu coeficienți complex64, `(self.X.real ** 2 + self.X.imag ** 2).astype(np.float64)` și `self.X * np.conj(self.Xp)` operează întâi în precizie simplă. Un ton Float32 scalat la amplitudine ~10⁻²⁶ are FFT reprezentabilă dar putere sub 10⁻⁴⁵. Puterea calculată devine 0, IF devine NaN și punctul dispare, deși termenii proporționali cu amplitudinea permit distingerea lui în principiu. Simetric este posibil overflow. Cerințele 8/9/11, prag adaptiv PAS 1. Promovați operanzii înainte de produse sau normalizați. Regresie: aceleași cadre la câștiguri foarte mici/mari cu puteri și IF de referință Float64.

L651 · `return (self.X.real ** 2 + self.X.imag ** 2).astype(np.float64)` ([phonolab/measurement.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measurement.py#L651)).

### AC-03 · HIGH · Eticheta de cauză fizică depășește ce identifică grila decodată

`phonolab/measurement.py:158–172, 240–253, 275–292, 783–788`, `frame_format/Resolution._reliability`. Grila maximă comună a eșantioanelor este transformată în Δ/2 și apoi în `CAUSE_FORMAT` inclusă în `PHYSICAL_CAUSES`. O secvență pe grila 1/2 poate fi stocată exact în float64. Secvența singură nu demonstrează cuantizare de pas 1/2 la înregistrare. PAS 9 etichetează formatul original `NOT_CONFIRMED`, dar masca încă afirmă limita fizică. Cerințele 11/26–27. Păstrați pragul prudent ca limită a interpretării în lipsa metadatelor și separați un format certificat. Regresie: aceleași valori decodate din containere diferite, cu/ fără certificat de proveniență.

L171 · `PHYSICAL_CAUSES = CAUSE_NOISE | CAUSE_FORMAT | CAUSE_IMAGE | CAUSE_NONCOLLINEAR` ([phonolab/measurement.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measurement.py#L171)).

### AC-04 · HIGH · Configurația admite NaN care dezactivează filtrarea de fiabilitate

`phonolab/measurement.py:405–424, 436–441, 789–806`, `MeasureConfig.__post_init__/Resolution._reliability`. `(value-default)*direction < 0` este fals pentru NaN. Cu `if_tolerance_bins=NaN` orice dezacord finit între cele două estimări IF produce `inconsistent=False`. Similar la `nonstationary_fraction`. Se pot accepta componente pe care pragul auditat le respinge, încălcând protecția parametrilor PAS 1/2, R11. Validați finitudinea și domeniul tuturor parametrilor numerici la intrarea configurației. Regresie: CLI/config JSON cu NaN, infinit și parametri în afara domeniului.

L417 · `if (getattr(self, name) - default) * direction < 0:` ([phonolab/measurement.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measurement.py#L417)).

### AC-05 · HIGH · Energia nemăsurabilă devine proprietate PRESENT

`phonolab/events.py:495–499, 530–535, 1754`, `segment_events → segment_features`. Dacă există cadre și niciunul nu depășește pragul, `if alive.any() else 0.0` urmat de `max(…, 1e-300)` produce −3000 dB. Codul testează doar finitudinea pentru PRESENT. Un interval de zerouri intră astfel în relații și poate separa artificial etichetele. Cerințe: 11/13/23/27. Remediere: transportați starea energetică explicit și omiteți valoarea numerică în lipsa măsurării. Regresie: interval cu cadre de tăcere, comparație cu interval fără cadre până în Columns/raport.

L535 · `energy_db=float(10 * math.log10(max(float(energy[alive].mean()) if alive.any() else 0.0, 1e-300))))` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L535)).

### AC-06 · HIGH · Raportul pantelor se formează pe intervale diferite

`phonolab/events.py:655–668`, `pair_relations`. `rsr=fs_b/fs_a` precedă intersecția `_common`. Două traiectorii demonstrate în prima, respectiv ultima treime, fără niciun cadru comun, produc un raport finit și o SE calculată prin independență. Nu măsoară o relație dinamică simultană. Cerințe: 3/11/26. Remediere: estimați derivatele pe aceeași porțiune comună și propagați covarianța. Regresie: pante nenule pe intervale disjuncte și martor cu intersecție.

L663 · `out["rsr"] = fs_b / fs_a` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L663)).

### AC-07 · HIGH · Faza relativă a unei perechi nearmonice capătă statut de fază invariantă

`phonolab/events.py:703–717`, `pair_relations`. `h=round(median(f_b/f_a))` și o concentrare circulară sunt singurele criterii spectrale. Pentru 100 și 201 Hz într-un segment scurt, ψ variază cu 2π·1 Hz·t și poate avea R aproape 1. Deplasarea originii cu 0,25 s rotește ψ cu π/2. Estimarea direcției nu este invariantă. Cerințe: 9/29/30. Remediere: verificați abaterea de la raportul armonic pe suport comun și incertitudinea fazei în raport cu originea. Regresie: pereche exact armonică și pereche dezacordată cu aceeași durată, la mai multe origini.

L705 · `h = int(round(float(np.median(b[:, 3] / a[:, 3]))))` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L705)).

### AC-09 · HIGH · O corespondență poate deveni certă deși un candidat din cluster mai are ipoteze neexaminate

`phonolab/events.py:1429–1437,1463–1484`, `_match`. La epuizarea bugetului apare `incomplete.add(single)` dar `nodes` conține numai nodurile ipotezelor validate. Luați muchiile candidate a1–b1, a2–b1, a2–b2, dintre care numai a1–b1 trece verificarea individuală. Cu buget 1 se testează și se respinge many_one(b1;a1,a2), iar one_many(a2;b1,b2) rămâne neevaluată. Atunci incomplete={a2}, nodes={a1,b1}, deci a1–b1 poate deveni certă. Dacă b1 și b2 sunt succesive, ipoteza rămasă poate trece la buget mai mare (1265–1286). Cerințe: 7/27/33. Remediere: propagați incompletitudinea pe componentele conexe ale tuturor muchiilor candidate. Regresie: cluster minim cu un candidat singleton acceptat și grup posibil după frontieră, comparați cu buget exhaustiv.

L1478 · `undecided = not complete or bool(nodes & incomplete)` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L1478)).

### AC-10 · HIGH · Bugetul de corespondențe lasă o buclă exponențială activă

`phonolab/events.py:1429–1437`, `_match`. `continue` numără fiecare submulțime rămasă prin enumerare. Cu 50 de candidați ai unei componente, chiar bugetul zero necesită ~2⁵⁰ iterații pentru un singur nod. Analiza nu ajunge practic la checkpoint. Cerințe: 7/16/33. Remediere: numărați combinatoric restul și marcați nodurile afectate fără enumerare. Regresie: 50 de candidați, buget mic, contor exact și cost mărginit.

L1433 · `for subset in combinations(pool, size):` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L1433)).

### AC-15 · HIGH · Predicția multirezoluție trunchiază fereastra flat-top

`phonolab/events.py:1085–1095,1118–1133`, `_window_shape/_long_window_prediction`. `np.maximum(w,0)` și `w_all>0` elimină toți lobii temporal negativi ai flat-top. Suma complexă a semnalului măsurat de FFT folosește aceste eșantioane. O variație a amplitudinii doar acolo schimbă coeficientul real, fără să schimbe predicția. Poate modifica identitatea declarată. Cerințe: 7/8/9. Remediere: păstrați suportul tuturor ponderilor nenule și folosiți semnul la predicție, modulul la borne. Regresie: componentă modulată pe porțiunile negative, comparație cu suma complexă directă.

L1094 · `return np.where((u >= 0) & (u <= 1), np.maximum(w, 0.0), 0.0)` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L1094)).

### AC-16 · HIGH · Confirmarea fizică poate proveni din lipsa oricărei măsurători valide

`phonolab/crossres.py:107–128,452–456`, `classify/flag_of`; `phonolab/causal.py:447–471`, `finalize`; `phonolab/events.py:309–320`; `phonolab/surfaces.py:620–641`. NONE și SINGLE cu `valid=False` au același flag zero ca o verificare favorabilă. `unresolved_coverage` verifică numai poziția ferestrelor, iar pentru ultima rezoluție `None` este interpretat drept verificat. Un punct curat la rezoluția unică sau cu toate ferestrele lungi goale crește `confirmed_points`, putând produce `rank` cert și ABSENT pentru ranguri superioare. Cerințe: 1/7/13/27/32. Remediere: stare pozitivă distinctă de absența unei contradicții și criteriu explicit al evidenței pentru ranguri. Regresie: aceeași componentă cu rezoluție unică, fără vârf lung și cu un singur vârf lung nevalid.

Cazul decisiv este fereastra lungă disponibilă cu NONE sau SINGLE invalid, urmată de numărarea confirmărilor și de selecția de rang (`events.py:529–535,1543–1550`). Pentru o singură rezoluție, absența unui martor mai lung este o convenție explicită (`surfaces.py:620–628`); o etichetă de confirmare fizică necesită totuși dovezi.

L456 · `return SINGLE, {"valid": bool(frame.clean[near[0]])}` ([phonolab/crossres.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/crossres.py#L456)).

### AC-17 · HIGH · Markerul temporal al deviației de fază permite citirea viitorului

`phonolab/causal.py:447–461,519–539,571–590,1209–1221`, `_add_point/_resolve_phase/available_before`. După un gol `phase_deviation` la primul punct următor depinde de mediana mai multor puncte viitoare. `_phase` modifică valoarea, dar nu actualizează timpul rândului (`available_s`) care vine numai din `finalize`. `available_before` expune valoarea după masca rândului. La o singură rezoluție, o schimbare după al doilea capăt al golului poate schimba raportul prefixului anterior. Cerințe: 9/15/17/30, cauzalitate C. Remediere: disponibilitate per cantitate, inclusiv pentru deviații fără salt și pentru final de pistă. Regresie: două semnale cu același prefix, un gol identic și frecvențe ulterioare diferite.

L574 · `state.column_set(item["position"], "phase_deviation", float(residual))` ([phonolab/causal.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/causal.py#L574)).

### AC-18 · HIGH · Configurații cu multe rezoluții depășesc tipul int64

`phonolab/crossres.py:95–106`, `pack`; `phonolab/tracking.py:97–103,1096–1099`, `Track.arrays/cross_resolution_evidence`. Se alocă 4 biți pentru fiecare rezoluție mai lungă, fără limită la `MeasureConfig`. Cu 17 rezoluții mai lungi și un ultim status SINGLE, cuvântul este ≥2⁶⁴ și conversia la `np.int64` eșuează. Cu 16 poate depăși deja 2⁶³−1. Se întrerup analiza și serializarea în ciuda cerinței «toate rezoluțiile». Cerințe: 8/16. Remediere: vector de statusuri sau octeți de lungime variabilă, reprezentare versionată. Regresie: 17 și 18 rezoluții cu ultim status 1 sau 9, offline și streaming.

L101 · `word |= int(status) << (BITS * position)` ([phonolab/crossres.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/crossres.py#L101)).

### AC-19 · HIGH · Reconstrucția cauzală pierde coada nealiniată la hop

`phonolab/fourier.py:558–564,579–583,468–494`, `SpectralEngine._frame_count/stft/inverse_stft_blocks`. Ultima ancoră este `floor((L−1)/hop)*hop` și este chiar ultimul eșantion al ferestrei cauzale. Pentru L=10, hop=4, ultima ancoră 8, eșantionul 9 nu intră în nicio STFT. Inversa NOLA refuză legitim. Păstrarea și reconstrucția întregului semnal nu funcționează pe această cale offline. Cerințe: 8/17. Remediere: finalizare offline cu o fereastră de coadă sau păstrare explicită a restului, delimitând cadrele disponibile pentru analiza live. Regresie: toate resturile modulo hop, inclusiv impuls în ultimul eșantion.

L564 · `return 1 + span // spec.hop` ([phonolab/fourier.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/fourier.py#L564)).

### AC-25 · HIGH · Testul Hausman folosește varianțe incompatibile

`phonolab/trajectory.py:279–296,327–337,343–354`, `gls_fits`, `_stable_derivative`. `sqrt(abs(se_h²-se_l²))` este aplicat după maxime separate peste modele, inflații distincte după reziduuri și jackknife separat. Identitatea diferenței de varianțe cere Cov(h,l)=Var(l) pentru o aceeași covarianță GLS. În general Var(h−l)=Vh+Vl−2Cov(h,l). Două erori standard egale după luarea maximelor nu implică o diferență exactă. Decizia de păstrare a gradului inferior și panta transmisă în D pot fi greșite. Cerințe: R2/3/11/26. Remediere: calculați contrastul celor doi estimatori pe fiecare covarianță comună și pe aceleași replici jackknife, apoi luați limita justificată. Regresie: pe o grilă asimetrică comparați varianța contrastului cu (a−b)Σ(a−b)ᵀ pentru două covarianțe admisibile și cu jackknife comun.

L336 · `spread = math.sqrt(abs(higher[f"d{k}_se"] ** 2 - fit[f"d{k}_se"] ** 2))` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L336)).

### AC-26 · HIGH · O pantă măsurabilă dispare dacă un grad încă mai mare nu poate fi ajustat

`phonolab/trajectory.py:264–270,340–354,369–378`, `_polynomial_degree`. Când gradul m este inadecvat și m+2 lipsește, `return None, LIMIT_INFORMATION` sare peste m+1, chiar dacă `fits[m+1]['adequate']` este adevărat. Cinci observații independente pe o parabolă cu zgomot mic admit gradul 2, dar `len(t)<p+2` elimină gradul 3. Panta solicitată la k=1 este raportată nemăsurabilă. Cerințe: R2/3/8. Remediere: examinați gradele disponibile înaintea verdictului de informație insuficientă și păstrați motivul deciziei. Regresie: cinci ferestre independente, parabolă cu variație mare față de SD, gradul 1 respins, gradul 2 acceptat, gradul 3 lipsă.

L351 · `return None, LIMIT_INFORMATION             # cannot tell motion from extra noise: not decidable` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L351)).

### AC-28 · HIGH · Covarianța per cadru folosește separarea mediană a componentelor

`phonolab/trajectory.py:1086–1099`, `pair_series`, `phonolab/events.py:753–780,791–804`, `group_series`. `median(abs(f_b-f_a))` ori diferența medianelor produce un singur ρ pentru toate cadrele. O pereche poate fi depărtată în majoritatea cadrelor și apropiată în alte cadre curate. |W²(Δf)| depinde de separarea din cadrul evaluat. O mediană cu ρ aproape zero nu limitează erorile locale unde ρ este mai mare. SE pentru distanțe, rapoarte și înclinare pot deveni prea mici. Cerințe: R3/11/26. Remediere: calculați limitele din separările locale sau o anvelopă demonstrată pe cadrele utilizate. Regresie: pereche și triplet cu separare variabilă, comparați SE cu Jacobianul și corelația calculată la fiecare cadru.

L1088 · `separation = float(np.median(np.abs(b[:, 3] - a[:, 3]))) if len(a) else 0.0` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L1088)).

### AC-29 · HIGH · Testul divergenței pentru grup extinde nejustificat formula pentru doi membri

`phonolab/events.py:913–944`, `group_relations`. `var=s²*(1+maxρ)` acoperă o direcție de contrast la doi membri, nu spectrul covarianței reziduale la k arbitrar. De exemplu la k=4, C=(1−r)I+r uuᵀ, u=(1,1,−1,−1), este o corelație admisibilă când perechile admit |r|. Pe contrastul u valoarea proprie este 1+3r, peste 1+r. χ² trimis la `chi2_limit(k−1)` poate declara divergență prea ușor. Cerințe: R3/11/26. Remediere: utilizați covarianța proiectată pe contraste sau demonstrați o majorare pentru întregul grup (de exemplu suma corelațiilor absolute pe rând), cu calibrarea distribuției. Regresie: k=2,3,4,8, covarianțe PSD cu faze opuse între două subgrupuri, verificarea algebrică a limitei și a erorii de tip I.

Exemplu în familia unei ferestre Hann: patru linii depărtate succesiv cu doi binuri. Autocorelația spectrală a lui w² are |ρ|=1/6 între vecini și zero la distanțele de patru și șase binuri. Matricea PSD tridiagonală cu diagonala 1 și valorile −1/6 între vecini admite un contrast cu sumă zero și valoare proprie 1+(2/6)cos(π/5)>1+1/6. Mărimea erorii de tip I în semnale reale rămâne experimentală.

L916 · `inflate = {"frequency": 1 + float(np.max(common["rho_f"][off])), "level": 1 + float(np.max(common["rho_L"][off]))}` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L916)).

### AC-31 · HIGH · Zgomotul reziduului de fază omite incertitudinea frecvenței și dependențele

`phonolab/trajectory.py:905–921,939–955`, `phase_steps`, `phase_properties`. Reziduul este Δφ−πΔt(f_i+f_j). Pentru `phv`, normalizarea conține numai σφi²+σφj². Pentru salturi apar frecvențele, dar se omit covarianțele. Chiar cu frecvențe independente și faze exacte, erorile de frecvență introduc π²Δt²(σfi²+σfj²). Ferestre suprapuse schimbă și Var(Δφ) cu −2Cov(φi,φj). Pot apărea valori mari de neregularitate sau detecții mascate/false fără schimbare fizică. Cerințe: R2/3/9/11/26. Remediere: propagați contrastul comun (−1,+1,−πΔt,−πΔt) prin covarianța estimată ori limite documentate, inclusiv decizia de înfășurare. Regresie: variați separat zgomotul de fază, frecvență și corelația între ferestre, verificați scala phv și pragul salturilor.

L946 · `noise = sd_phase[position] ** 2 + sd_phase[position - 1] ** 2` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L946)).

### AC-35 · HIGH · Persistența măsurătorilor pierde diagnosticul multirezoluție

`phonolab/measure_run.py:90–109,112–137,224–225,373–383`, `compact`, `regenerate`, `load_measurement`, `phonolab/tracking.py:1154–1157`, `phonolab/causal.py:917–918`. `output={'unresolved_points': …,'resolutions':[]}` omite `cross_resolution`, `ambiguous_points` și eticheta cauzală. Ambiguitatea totală mai apare în `summary`, dar încărcarea SELECT nu citește acel câmp, iar tabelul explicativ pe rezoluții dispare din payload. Un rezultat reîncărcat nu reproduce dovezile analizei inițiale. Cerințe: R7/9/16/17. Remediere: conservați câmpurile globale non-derivate în payload, versiune de schemă și tratarea explicită a informațiilor lipsă la date vechi. Regresie: comparare structurală describe→compact→pack→load pe un exemplu ambiguu și un flux cauzal.

L94 · `output = {"unresolved_points": described["unresolved_points"], "resolutions": []}` ([phonolab/measure_run.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measure_run.py#L94)).

### AC-36 · HIGH · RESUME parțial poate alătura rezultatul audio vechi metadatelor noi

`phonolab/measure_run.py:235–251,257–269,312–325,344–361`, `measure_dataset`, `partition_integrity`, `phonolab/dataset.py:553,594–601`. `changed` verifică numai `records` filtrat după split/limită. Metadatele și integritatea globală folosesc `every` și toate rândurile. Dacă B își păstrează calea dar i se schimbă PCM și sursa, reluarea selectând A înregistrează metadatele lui B nou peste rezultatul și hashul vechi. Verificarea separării poate rata o dublură nouă între partiții. Cerințe: R15/16/17/31. Remediere: confruntați toate hashurile stocate care vor primi metadate sau vor participa la raport, marcați/izolați rândurile incompatibile înainte de orice actualizare. Regresie: două înregistrări, înlocuiți fișierul neselectat cu o copie a celuilalt și schimbați splitul, verificați reluarea cu limită.

L248 · `changed = [record.id for record in records if record.id in done and done[record.id]["pcm_hash"] != record.pcm_hash]` ([phonolab/measure_run.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measure_run.py#L248)).

### AC-37 · HIGH · Baza de măsurători C poate combina producători diferiți cu aceeași versiune nominală

`phonolab/measure_run.py:198–209,245–248,272–286,373–392`, `_check_meta`, `measure_dataset`, `load_measurement`. În `meta` se compară exclusiv configurația, `__version__` și `MEASUREMENT_REVISION`. Schimbarea implementării urmăririi ori a regenerării fără schimbarea acestor constante lasă rândurile vechi acceptate și permite adăugarea altora noi. La citire se pot regenera derivate cu algoritmul curent peste descriptori calculați anterior. Este baza per înregistrare a comenzii `measure`, distinctă de cache-urile C/D de interval cu producer_fingerprint. Cerințe: R16/17, PAS 8–9, compatibilitatea reviziilor. Remediere: amprenta producătorului și a regenerării în metadatele SQLite, verificată inclusiv la încărcare, cu statut explicit pentru istoricul anterior. Regresie: modificați numai producătorul într-o revizie de probă și verificați atât reluarea cât și încărcarea înainte de scriere.

L200 · `"version": __version__, "measurement_revision": MEASUREMENT_REVISION}` ([phonolab/measure_run.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measure_run.py#L200)).

### AC-38 · HIGH · Verificările sintetice C păstrează un prag absolut depășit de PAS 9

`phonolab/measure_audit.py:302–317,713–716`, `case_near_zero`, `checks`, `phonolab/surface_audit.py:343–353,364–370`, `family_limits`, `run`. Un sinus Float64 la −120 dBFS este obligat să aibă zero puncte independente de format, zgomot sau precizie. În controlul suprafețelor de la −110 dBFS, energia nu are limită (`bound=None`, deci rândul nu intră în verdict). Numărătoarea globală ABSENT include și structurile realmente absente, iar la −90 dBFS ramura scrie constant 0 fără a testa măsurarea. Un implementator poate fi penalizat pentru detecție reală și poate rata o absență fabricată. Cerințe: R11/19/26, PAS 9 — detectabilitate adaptivă. Remediere: definiți oracle separate pentru semnal Float64 curat și pentru un PCM cuantizat, ținte structurale cu adevăr cunoscut și cazuri detectabil/nedetectabil la același nivel. Regresie: control de scară pe același sinus fără cuantizare și la PCM16; injectați deliberat starea greșită în rândul descriptorului țintă.

L715 · `check(f"-120 dBFS {size}: clean points", results["near_zero_amplitude"]["-120dbfs"][size]["clean_points"], 0, "==")` ([phonolab/measure_audit.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measure_audit.py#L715)).

### AC-40 · HIGH · Testul coerent tratează câștigul ferestrei ca exact la frecvențe incerte

`phonolab/events.py:1198–1202,1213–1219,1227–1240`, `_coherent_test`. Termenul prezis este g(fₘ−f_B) a exp(iφ), dar `spread` înmulțește |termen| numai cu erorile de nivel/fază și avans. SE-ul lui f_B (`sfb`) este calculat și nu este folosit. Chiar la dt=0, lângă un zero simplu al lui g, termenul nominal și contribuția implementată tind la zero, însă incertitudinea reală este aproximativ a·|g′|·SD(Δf). `hypot(sd_b,sd_s)` presupune de asemenea erori independente la două rezoluții ale aceluiași semnal. Testul χ² poate respinge o asociere fizic compatibilă. Cerințe: R7/9/11/26. Remediere: propagarea răspunsului complex și a incertitudinii ambelor frecvențe, inclusiv în vecinătatea unui zero, apoi limitarea covarianței inter-rezoluții. Regresie: sinusoide de aceeași fază cu dt=0 pe flanc și la zero simplu, variați separat f_B și fₘ și comparați cu răspunsul analitic.

L1219 · `spread.append(abs(term) * (2 * sd_l / DB + 2 * np.pi * sd_f * abs(dt)))` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L1219)).

### AC-41 · HIGH · Verdictul MIXTURE nu verifică existența a două linii lungi valide

`phonolab/crossres.py:452–456,483–514`, `classify`, `_residual_status`. Ramura cere două vârfuri lungi brute (`len(near)>1`), un singur reziduu lung valid și localizat (`reliable.any()`) și un vecin scurt (`gap<=lobe_hz`). Vârfurile brute pot fi unul valid și unul invalid. Dacă numai reziduul de la purtătoare trece pragul, codul declară totuși că ambele rezoluții arată două componente. Punctul devine UNRESOLVED fără a fi îndeplinit criteriul dublu documentat. Cerințe: R7/29, PAS 4–9 UNRESOLVED. Remediere: cereți dovezi pentru două linii fizic distincte la rezoluția lungă, altfel păstrați statutul incert și motivele. Regresie: două maxime lungi, marcați numai unul valid (alternativ purtătoarea și vecinul), adăugați vecin scurt și verificați starea și contorul.

L503 · `if not reliable.any():` ([phonolab/crossres.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/crossres.py#L503)).

### AC-42 · HIGH · Scurgerea cumulată de la mai multe linii nu este limitată de maximul unei singure linii

`phonolab/measurement.py:912–916,950–964,968–972`, `Resolution._interference_d2`. `eps=(sidelobe/scallop)*sqrt(outside)+image+…` unde `outside` este maximul puterilor, nu suma efectelor. Contribuțiile unor linii distincte cu aceeași amplitudine se adună complex la binul examinat; fazele pot fi alese pentru adunare constructivă. Limita pe cea mai puternică linie nu poate fi folosită ca limită generală pentru superpoziția unui spectru multicomponent. Mai mult, o scurgere deterministă în cele trei binuri nu are automat covarianța unui zgomot alb echivalent. Probabilitatea nominală a testului nu e demonstrată în acest regim. Cerințe: R7/11/26/29, PAS 9 INTERFERENCE. Remediere: separați perturbația deterministă de covarianța zgomotului, estimați/limitați suma complexă a scurgerilor admisibile și marcați modelul neidentificabil separat. Regresie: construiți sinusoide externe cu faze alese pentru adunare și anulare la binul testat, apoi calibrați separat eroarea de tip I pe zgomot alb și colorat.

În plus, `measurement.py:304–314` caută maximul scurgerii pe o grilă finită cu pas 1/16 bin. Maximul pe grilă este o estimare; singur, nu certifică o bornă superioară între noduri.

L963 · `eps = sidelobe / scallop * np.sqrt(outside) + image + np.sqrt(self.artifact_floor[frame])` ([phonolab/measurement.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measurement.py#L963)).

### AC-43 · HIGH · Comparația coerentă folosește un coeficient Fourier diferit de cel măsurat

`phonolab/events.py:1183–1189,1198–1200,1203–1216,1228–1237`, `_coherent_test`, `phonolab/measurement.py:480–499,892–900`, `cosine_window_response`, `Resolution._peak_rows`. B este o amplitudine demodulată din binul real k: 2|X_k|/|W(f_k−f_B)|, cu faza corectată prin același răspuns complex. Predictorul folosește W(fₘ−f_B)/W(0) la o frecvență virtuală f_B și la N=4096 indiferent de dimensiunea reală. Pentru două linii staționare în același lob și f_B între binuri, suma corectă ignorând imaginea negativă are ponderi W(f_k−fₘ)/W(f_k−f_B). În general acești coeficienți nu sunt egali. Chiar la f_B=f_k semnul offsetului din cod este invers convenției transformatei; efectul de fază rămâne pentru ferestre periodice cu eșantionul marginal nenul. O potrivire poate fi respinsă indiferent de corectitudinea modelului de SE. Cerințe: R7/9/17/29. Remediere: păstrați binul, dimensiunea ferestrei și rata reale și comparați coeficienții complexi în aceeași convenție, inclusiv imaginea sau limita ei. Regresie: două linii fără zgomot, separare sub lob, ton purtător fracționar în bin, faze diferite și dimensiuni 64/128; comparați cu suma DFT directă a celor două contribuții.

L1214 · `float(part[near, 3]) - fbq)) / centre` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L1214)).

### DSR-11 · HIGH · Pseudoreplicare și filtrare înainte de BH la exclusivitatea prezenței

`phonolab/stage_d.py:948–989,2671–2677`, `presence_exclusivity`. Testul `binomtest(k,n,pooled)` folosește segmentele ca încercări independente și rata estimată la ceilalți ca probabilitate nulă cunoscută. Sunt introduse în BH doar marginile strict pozitive. Exemplu: 100 de segmente identice la o înregistrare care conține doar /a/ și 100 absente la alta care conține doar /b/ pot trece testul fără vreo comparație intra-unitate. Raportul exploratoriu de exclusivitate poate atribui fonemului efectul înregistrării. R12/13/27/31. Estimați diferențele pe unități comparabile și corectați familia de teste declarată înainte de observarea semnelor. Regresie: replicarea segmentelor unei singure unități nu crește evidența și etichetele complet confundate nu primesc rezultat pozitiv.

L980 · `p = binomtest(k, n, max(pooled, 1 / (2 * sum(nn for _, nn in others)))).pvalue` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L980)).

**Selecția direcțională înainte de BH (ST-15).**

`phonolab/stage_d.py:948–954,967–988`, `presence_exclusivity` (D13/27/31).

`if margin <= 0 ...: continue` elimină după observarea diferențelor. BH vede numai ipotezele cu semn favorabil și `tested` omite restul. În plus `binomtest(k,n,pooled)` tratează rata rivală estimată ca probabilitate cunoscută, iar segmentele aceleiași unități ca replici independente. Repetarea unei singure înregistrări poate genera dovadă de exclusivitate. Exemplu pentru familia BH: 99 proprietăți cu diferențe nule/negative și una cu p=0,03; familia rămasă are m=1.

Remediere propusă. Calculează ipotezele pe toate proprietățile eligibile cu contrast prestabilit, pe unități independente, ținând seama de incertitudinea ambelor proporții. Aplică selecția direcțională după corecție.

Regresie PAS 10. Repetă același segment fără a schimba numărul de unități apoi adaugă 99 ipoteze neavantajoase. Verifică numitorii și familia corectată.

L978 · `if margin <= 0 or pooled >= 1:` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L978)).

### DSR-12 · HIGH · Inversarea lanțului nu păstrează varianțele codurilor curente

`phonolab/grammar.py:401–405,446–459,540–545`, `canonical_chain/_evaluate_chain`. Canonicalizarea elimină orientarea inversă, dar aplică +1→−1, 0→0 și 2→2 pentru stările mixte. Nicio transformare afină nu satisface aceste trei egalități. De exemplu, pentru eticheta A cu stări {+1, 2} și B cu {0, 0}, diferența mediilor se schimbă de la 1,5 la 0,5 prin inversare, iar dispersia intra-A crește de nouă ori. Scorurile de descompunere folosite pentru selecție depind de orientarea lexicografică. R4/10/32/33. Tratați tipurile de eveniment ca stări categoriale sau folosiți codare echivariantă și o statistică invariantă. Regresie: lanț și inversa sa, toate stările, inclusiv MIXED și simultaneitate parțială.

L405 · `return min(tokens, tokens[::-1])` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L405)).

### DSR-13 · HIGH · Coincidența în discovery elimină ipoteze acustic diferite

`phonolab/grammar.py:1318–1327`, `fingerprint`; `cancellation.py:232–243,319–323`; `stage_d.py:1752–1763`. Amprenta normalizează valorile finite de discovery și rotunjește la 9 zecimale. Nu include SE, identitatea formulei, stările în afara măștii ori domeniul matematic. Prima intrare cu amprenta câștigă indiferent de statut (inclusiv UNMEASURABLE). Un descriptor foarte zgomotos și unul precis cu aceleași valori pe discovery și alte surse fizice produc aceeași cheie. Al doilea poate pierde statutul CANDIDATE și slotul de replicare. R10/11/24/33. Separați echivalența demonstrată de coincidența empirică și grupați analogii fără pierderea scorurilor și suportului. Regresie: două definiții cu aceleași valori, dar SE diferite și comportare divergentă pe unități reținute.

L1327 · `return hashlib.sha1(np.packbits(present).tobytes() + z.tobytes()).hexdigest()` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L1327)).

### DSR-17 · HIGH · Efecte de unitate neidentificabile în regresia coeficienților

`phonolab/cancellation.py:85–98,121–133,188–189`, `_unit_effects/fit_lambda_se`. Se ia soluția de normă minimă din `lstsq` fără control de rang sau conectivitate a designului unitate×fonem. Dacă cinci unități formează două blocuri fără etichete comune, adăugarea aceleiași constante la unitățile din blocul fără eticheta de referință și scăderea ei din efectele etichetelor blocului lasă predicțiile neschimbate. Dispersia dintre efectele unităților și panta λ devin dependente de o convenție nedeclarată, iar simplul test `va>0` le poate declara identificate. R12/25. Estimați numai contrastele identificabile, testați rangul și separați blocurile sau refuzați fitul comun. Regresie: permutarea etichetei de referință într-un design deconectat, apoi o observație de legătură.

L97 · `coef = np.linalg.lstsq(X, y[rows], rcond=None)[0]` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L97)).

**Aceeași identificabilitate în diagnosticul EIV (ST-07).**

`phonolab/inference.py:344–359,390–405,424–428,464–474`, `_unit_means`, `lambda_audit` (D12, D25).

`lstsq` livrează o soluție de normă minimă chiar când unitățile și etichetele se confundă. Rangul este folosit numai pentru gradele reziduale. `s2/sizes` ignoră covarianța estimării etichetelor și designul efectiv. Dacă fiecare vorbitor produce doar o etichetă unică, diferențele de fonem sunt atribuite coeficienților de unitate, cu reziduuri arbitrar mici. Bootstrap poate returna `identifiable=True` pe baza reliability_a.

Remediere propusă. Cere estimabilitatea contrastelor de unitate, verifică conectivitatea și folosește matricea de covarianță completă a coeficienților centrați pentru corecția EIV.

Regresie PAS 10. Design cu etichete și unități perfect imbricate, apoi aceeași structură cu observații de legătură. Primul trebuie să oprească estimarea, al doilea să concorde cu o regresie de referință.

L354 · `coef, *_ = np.linalg.lstsq(X, y, rcond=None)` ([phonolab/inference.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/inference.py#L354)).

### DSR-18 · HIGH · Corelația a două binuri sub zgomot alb este folosită ca limită universală

`phonolab/grammar.py:875–884,897–908,921–943,995–1002,1077–1089`, `input_correlation/evaluate`. Formula cu produse de ferestre este o corelație a coeficienților liniari pentru zgomot alb la același timp. Este aplicată și medianelor, derivatelor și caracteristicilor compuse, pe baza separării frecvențelor reprezentative; în plus, separarea este rotunjită la 0,01 cicluri. Contraexemplu: două tonuri îndepărtate trec prin același mic factor aleator de câștig. Erorile nivelurilor logaritmice au corelație +1 indiferent de distanța binurilor. Pentru un operator cu sensibilități de același semn, termenul încrucișat al varianței este subestimat. Pentru `b−a`, erori de semn opus sub perturbație spectrală comună au același efect. R11/26. Folosiți corelația calculată numai pentru un model verificabil care o justifică, în caz contrar o bornă conservatoare sau rezultat condiționat. Regresie: câștig comun, înclinare spectrală comună și zgomot alb independent pe aceleași două componente.

L1086 · `variance = variance + 2 * rho * by_group[ga] * by_group[gb]` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L1086)).

### DSR-19 · HIGH · Overflow în validarea stabilității și în amprentă

`phonolab/grammar.py:1189–1196,1239–1246,1318–1327`, `stability/fingerprint`; `cancellation.py:234–238`. Variabile finite precum [−10²⁰⁰,0,+10²⁰⁰] produc overflow la pătratul deviațiilor în float64. `total=inf` permite `MEASURABLE` pentru zgomot finit, apoi divizarea valorilor centrate la SD infinit produce z=0. `flatnonzero(...)[0]` pe lista goală întrerupe discovery cu IndexError. Nu este necesar ca intrarea brută audio să aibă această scară dacă rândurile provin dintr-un raport cu numitor foarte mic și incertitudine lipsă. R10/11. Standardizare după rescalare numerică, detectarea explicită a valorilor intermediare nefinite și renunțarea controlată la deduplicare. Regresie: scalare comună foarte mare și foarte mică, vector constant și magnitudini finite extreme.

L1325 · `first = z[np.flatnonzero(np.abs(z) > 1e-9)[0]]` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L1325)).

### DSR-20 · HIGH · Un NPZ cu proprietăți derivate de alt cod poate avea proveniență VERIFIED

`phonolab/events.py:2035–2046`, `events_producer`; `stage_d.py:415–446,478–490,524–531`, `collect_events/eventset_provenance`; `cli.py:881–904`. Amprenta verificată acoperă producătorul evenimentelor brute. EventSet-ul salvează însă și ieșirea `segment_features`, tabele subinterval și rezultate din GroupLedger. Schimbarea numai a formulei derivate în `segment_features`, fără schimbarea constantei FEATURES_REVISION, păstrează amprenta verificată. NPZ-ul vechi rămâne VERIFIED și poate intra într-o analiză D cu noul cod. R6/16/31, PAS 8–9. Înregistrați producătorul efectiv separat pentru valorile brute, derivate și grupurile persistate; recompunerea derivatelor poate reutiliza evenimentele brute. Regresie: două revizii cu același producător brut și producători de feature diferiți.

L2037 · `EVENT_PRODUCERS = (("events", "measure_events"), ("events", "segment_events"))` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L2037)).

### DSR-21 · HIGH · Un director de raport poate combina două cercetări

`phonolab/stage_d.py:2863–2874,2949–2975,3006–3021`, `write_report`; `cli.py:939–942`. Fișierele finale sunt scrise direct, în ordine; fișierele opționale se scriu numai când există date în raportul curent. O analiză cu anulare urmată de `--no-cancellation` în același director lasă CSV/JSON de anulare din prima, lângă rezumatul celei de-a doua. O oprire în timpul unei scrieri poate și trunchia JSON-ul. Lista de fișiere tipărită la succes descrie numai scrierile noi. R16/20/33. Exportați fiecare generație sub identitate proprie și publicați atomic un manifest către generația completă. Regresie: exporturi succesive cu faze diferite și oprire la fiecare fișier.

L2970 · `path.write_text(json.dumps(jsonable(data), ensure_ascii=False, indent=1), encoding="utf-8")` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L2970)).

### DSR-22 · HIGH · Rezoluțiile fracționare dispar din analiza armonică, acoperire și calibrarea incertitudinii

`phonolab/events.py:491`, producerea etichetei `f"{resolution.spec.size * 1000 / resolution.sample_rate:g}"`; `phonolab/stage_d.py:2804–2820`, `analyze`. `re.match(r"^\w+:res\d+:crank\d+~\d+:lr$", name)` admite doar milisecunde întregi. O fereastră de 176 eșantioane la 44,1 kHz are eticheta în jur de 3,99093 ms, deci perechea măsurată nu ajunge în `pair_features` pentru coevoluție. Celelalte componente ale analizei armonice pot totuși rula. R3/8/29. Folosiți parserul comun pentru identificarea felului, selectorului și proprietății. Regresie: două etichete de rezoluție, una întreagă și una fracționară, ambele cu o relație lr și fco.

L2808 · `if re.match(r"^\w+:res\d+:crank\d+~\d+:lr$", name):` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L2808)).

**Alți doi consumatori ai etichetei fracționare (AC-33).**

`phonolab/events.py:491,1632`, `segment_events`, `segment_features`, `phonolab/resolution_study.py:44,213–225`, `coverage_by_duration`, `phonolab/uncertainty.py:48,155–170,257–271`, `_stable_rows`, `perturbation_sensitivity`. Eticheta reală `:res8.5` (136 eșantioane la 16 kHz) conține punct. Expresiile `res\d+` o resping, iar calculul acoperirii convertește cheia la int. Raportul D omite rezoluția, iar studiul perturbației nu aplică masca pentru schimbarea numărului de componente la acest stem. Sunt afectate și ferestrele cerute în ms întregi când rata și rotunjirea produc fracțiuni. Cerințe: R8/11/19/26/27. Remediere: transportați dimensiunea în eșantioane, rata și identificatorul în structură, sau folosiți un parser comun care păstrează tokenul. Regresie: 136/16000, ferestre la 44,1 kHz, comparație cu 128/16000 și realizări în care numărul componentelor variază.

L44 · `_RES = re.compile(r"^(?P<mode>[^:]+):res(?P<ms>\d+):crank(?P<k>\d+):(?P<prop>\w+)$")` ([phonolab/resolution_study.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/resolution_study.py#L44)).

### DSR-24 · HIGH · Stările de excludere diferă între tabelul de acoperire și relații

`phonolab/coverage.py:59–68,98–101`, `states_with_exclusion`, marchează EXCLUDED la o durată sub fereastra internă/izolată. `stage_d.py:191–206,1269–1279,1531–1533,2357–2363` folosește direct `eventset.column` în cercetare și în calea rară, care returnează UNMEASURABLE pentru intrarea absentă din reprezentarea rară; `grammar.py:765–776` nu reconstruiește excluderea structurală. Un segment de 3 ms la 64 ms poate fi EXCLUDED în coverage și UNMEASURABLE în contrastul aceleiași etichete și proprietăți. Ambele stări sunt scoase din numitor în rare.contrast, dar motivele și numărul fiecărei stări sunt greșite. R10/13/27, PAS 9. Centralizați calculul stării pe fiecare rând și folosiți aceleași coduri la toți consumatorii. Regresie: același segment în exportul de acoperire, proprietate, relație și raport rar.

L198 · `out_s = np.full(len(self.meta), UNMEASURABLE, dtype=np.int8)` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L198)).

### DSR-25 · HIGH · Verificarea NPZ nu leagă coloanele și valorile de metadatele declarate

`phonolab/stage_d.py:146–160,228–269,458–532,1987–2007,2393–2397`; `context.py:626–639,670–706`. `eventset_provenance` verifică chei de măsurare, producător și digestul metadatelor. Nicio comparație cu valoarea originală nu leagă `names/rows/cols/values/states`, clusterele sau subintervalele de acele rânduri. Permutarea accidentală numai a coloanelor de valori ori numai a intrărilor `names` păstrează verdictul VERIFIED. Digestul checkpoint se schimbă, dar astfel doar separă două analize, inclusiv una cu valori atribuite proprietății greșite. Analog la permutarea rândurilor numerice C sub metadate neschimbate. R6/16/17/31. Validați schema, indicii și unicitatea și legați matricile finale de identitățile rândurilor și descriptorilor la producere, cu control la încărcare. Un digest salvat în aceeași arhivă protejează împotriva amestecului accidental, fără a demonstra autenticitatea externă. Regresie: arhivă structurată valid cu valori/coloane permutate, chei de sursă identice, verificarea trebuie să distingă datele modificate înainte de selecție.

L526 · `if out["status"] == "VERIFIED" and _dataset_digest(sources, eventset.meta, stats["splits"],` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L526)).

### DSR-26 · HIGH · Segmentele excluse la aliniere dispar din populația analizei D

`phonolab/context.py:272–278,313–315,598–608`, `load_context/measure_context`; `stage_d.py:338–347,371–380,409–429,2476–2486`. C păstrează separat segmentele excluse și poate insera rânduri EXCLUDED în tabel. D iterează doar `corpus.by_source()`, construit din `corpus.segments` la `context.py:135–139`. `dataset_identity` folosește aceeași listă redusă. Dacă 9 din 10 segmente ale unui fonem nu pot fi localizate, acoperirea raportată în D poate fi 1/1; modificarea exclusiv a listei de excluși nu schimbă nici digestul. Rezultatul descrie o populație selectată, fără numitorul și motivul cerute pentru evaluarea selecției. R13/16/27. Includeți registrul excluderilor cu etichetă, unitate, partiție și motiv în identitatea populației și raportați distinct acoperirea înainte/după aliniere. Regresie: corpus cu același singur segment măsurabil și liste diferite de excluderi.

L413 · `for segment in grouped[name]:` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L413)).

### DSR-28 · HIGH · Repetarea unui mod CLI deplasează clusterele între etichete

`phonolab/cli.py:408,875,911–914`, `stage_d.py:383–389,413–429,807–817`. Opțiunea `--mode` folosește `action="append"`, iar lista se transmite fără unicitate. Cu `--mode internal --mode internal`, aceeași cheie este măsurată o singură dată, dar la alcătuirea EventSet se face `clusters[(mode,label)].append(...)` de două ori pe segment. Pentru două segmente A/B, lista devine [A,A,B,B], metadatele rămân [A,B]. `recurrent_summary` accesează poziția 1 pentru B, deci atribuie clusterele lui A lui B. Digestul și verificarea cheilor nu detectează cardinalitatea greșită. R7/13/16/27/31. Normalizați/refuzați modurile duplicate înainte de colectare și verificați un set de clustere per rând. Regresie: două etichete cu frecvențe disjuncte și mod repetat prin CLI/API.

L423 · `clusters[(mode, entry["label"])].append({"clusters": np.asarray(entry["clusters"]).reshape(-1, 4),` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L423)).

### DSR-29 · HIGH · Două înregistrări ale aceluiași segment pot dubla observația

`phonolab/context.py:252–270,291–298,327–342`; `stage_d.py:383–389,412–429,500–529,2621–2638`. Tabelul `segments_info.csv` este parcurs ca listă. Repetarea identică a unei linii valide creează două obiecte cu același `segment_id`; tripla sursă/partiție/unitate rămâne consistentă. Cache-ul deduplică măsurătoarea, dar EventSet creează ambele rânduri. La alinierea C, dicționarul `index={segment_id:i}` folosește ultimul rând de două ori. Un singur segment duplicat selectiv modifică medianele dintr-o unitate și ponderile între foneme; starea VERIFIED rămâne posibilă pentru duplicatul exact. R13/15/16/21/27. Validați unicitatea identității observației la ingestie și la îmbinarea tabelelor, cu reprezentare explicită pentru adnotări distincte legitime. Regresie: linie identică repetată, aceeași identitate cu alt interval și adnotări legitime nemestecate.

L2622 · `index = {item.get("segment_id"): i for i, item in enumerate(context_table.meta)}` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L2622)).

### DSR-32 · HIGH · API-ul de căutare acceptă mulțimi discovery și held-out suprapuse

`phonolab/cancellation.py:326–339,360–375`, `search/confirm`; `stage_d.py:1644–1665,1789–1794`, `cancellation`. API-ul acceptă seturile de unități ca parametri și nu testează disjuncția lor. Pentru două seturi identice, ambele măști selectează aceleași observații. Coeficienții se ajustează pe unitățile pe care sunt ulterior confirmate statistic. Apelul normal din `stage_d.analyze:2468–2472` construiește seturi disjuncte după ID; exemplul vizează interfața publică și alte integrări care transmit un split. R15/21/24/31. Validați disjuncția identităților la orice intrare care primește ambele seturi, înainte de ajustare, și proveniența splitului pentru scorurile calculate anterior. Regresie: o singură unitate comună, mulțimi identice, apoi un split autentic disjunct; suprapunerile trebuie refuzate înainte de calcul.

L335 · `out = confirm(columns, design, selected, held_out=held_out, mode=mode, effect_size=effect_size, bootstrap=bootstrap,` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L335)).

### EN-03 · HIGH · Refolosirea memoriei pinned după lansare CUDA parțial eșuată

`phonolab/pipeline.py:225–265,280–285`, `StreamedRFFT.launch/drain`, și `pipelined_batches:115–126`. `device_in.set(host_in, stream=stream)` poate iniția DMA; dacă `rfft` ridică apoi o excepție OOM, instrucțiunea `slot["done"], slot["keep"] = done, ...` nu este atinsă. `drain()` așteaptă evenimentul anterior ori nu găsește eveniment. La retry, `np.copyto(host_in, frames)` poate scrie într-un buffer încă citit de GPU. Rezultatul depinde de planificare. Este demonstrată lipsa relației de sincronizare pe această cale, nu o corupere observată. Cerință FFT batched cu retry și egalitate numerică CPU/GPU, inclusiv Maxwell. Remediere: sincronizarea streamului deținător și păstrarea alocărilor până la final pe toate căile de excepție. Regresie: coadă DMA întârziată, OOM după upload, probe de durată de viață plus rezultat vs CPU la retry.

L256 · `device_in.set(host_in, stream=stream)` ([phonolab/pipeline.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/pipeline.py#L256)).

### EN-06 · HIGH · Rescrierea „exactă” schimbă faza prin semnul lui zero

`phonolab/simplify.py:94–99,209–216`, `_exact_step/verify_equivalence`; `ast.py:373–380`, `_apply`; `research.py:1245–1255`, `discover`. Rescrierea recursivă `x+0 → x` schimbă `phase(x+0)` pentru `x=-0.0`: unghiul realului +0 este 0, al lui −0 este π în NumPy. Un operand ca `neg(abs(amplitudine))` produce −0 și pentru liniște. `array_equal` consideră ±0 egale în verificarea regulii locale. Candidatul întreg poate fi arhivat ca echivalent și sărit fără evaluare. Cerință: echivalență matematică și epuizare autentică a domeniului AST clasic. Remediere: păstrarea semnului zero sau dovadă de echivalență sub operatorii din context; compararea reprezentărilor relevante. Regresie: compuneri cu phase și atan2 la ±0, selecție și reluare din jurnal.

L98 · `if _is_const(this, 0):` ([phonolab/simplify.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/simplify.py#L98)).

### EN-08 · HIGH · O singură valoare în afara domeniului elimină ferestre valide din același lot

`phonolab/research.py:656–676,690–704`, `Experiment.evaluate_group`; în `ast.py:826–853` validitatea se reduce peste toate observațiile fiecărei formule. La `log(x)` pentru x=[1,−1,2], eroarea conduce la `np.full((count,*shape),np.nan)` și apoi se elimină întregul rezultat din fit. Cu câte o observație pe lot se păstrează log(1) și log(2). Memoria, autotuningul sau formule coevaluate pot modifica concluzia științifică. Calea de inferență `RecognizerModel.predict_scores` izolează deja erorile pe rând. Cerință: egalitate offline și inferență, propagarea datelor nemăsurabile. Remediere: mască de validitate per rând sau subdivizare până la rândul problematic. Regresie: aceeași formulă pe loturi de 1, 2 și toate ferestrele, comparând suportul, valorile și fitul.

L675 · `result = np.full((count, *measure.shape), np.nan)` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L675)).

### EN-09 · HIGH · Rețetele derivate din același audio primesc permutări independente

`phonolab/research.py:728–746`, `Experiment.invariance`, folosește `owners.extend([str(record.id)] * len(rows))`. `augment.py:298–307`, `plan_augmentations`, creează câte un `variant_id` per rețetă. `invariance.py:149–159` permută apoi codurile acestor „înregistrări”. Originalul și zece versiuni la câștig ușor diferit sunt aproape duplicate, dar pot primi unsprezece permutări distincte. Unitatea independentă raportată nu corespunde originii, iar p folosit la filtrul `--invariance-gate` poate fi artificial mic. Cerință: independență statistică în motorul care folosește augmentări. Remediere: unități de permutare bazate pe înregistrare/originile comune, cu restricții de schimbabilitate și raportarea numărului efectiv. Regresie: replicarea aceleiași înregistrări în mai multe rețete nu mărește numărul de unități.

L742 · `owners.extend([str(record.id)] * len(rows))` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L742)).

### EN-10 · HIGH · Importarea rezultatelor permite altă revizie a algoritmului

`phonolab/research.py:985–1007,1012–1034`, `_inherit`, verifică versiunea pachetului, configurația și identitatea datelor, dar omite `algorithm_revision`; `state.py:107–118`, `Journal.initialize`, verifică separat revizia la RESUME. Cu aceeași versiune și o revizie diferită două jurnale pot refuza RESUME direct și totuși importa coeficienți și scoruri prin `discover --inherit-results`. Cerință: compatibilitatea rezultatelor după modificarea codului. Remediere: același criteriu de compatibilitate pentru ambele fluxuri, reevaluarea structurilor pentru revizii diferite. Regresie: două jurnale cu aceleași date/versiune și revizii incompatibile.

L1005 · `if incompatible or old.get("training_identity") != identity or old.get("version") != journal.get("version"):` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L1005)).

### EN-12 · HIGH · CLI `--target` este incompatibil cu ajustarea clasică

`phonolab/cli.py:125` acceptă o etichetă împotriva restului. `research.py:595`, `evaluate_group`, construiește exact `(self.config.target,)`, iar `optimize.py:339–348,568–577`, `_targets/fit_model`, refuză orice vocabular cu mai puțin de două coloane. Chiar cu numeroase exemple pozitive și negative pentru /a/, valoarea parametrului `classes` este ('a',) și niciun clasificator clasic nu se ajustează. Cerință: accesibilitate reală a evaluării binare prin interfață. Remediere: permiteți o coloană cu ambele valori binare și aplicați tratamentul pe grupuri fără a cere două etichete nominale. Regresie: discover clasic cu o țintă, exemple pozitive/negative, reîncărcarea modelului și decizii pentru rival.

Calea de ajustare comună reutilizează `_targets` prin `end_to_end.py:46–48,1173–1179`. Includeți o țintă binară și pe această cale de regresie.

L342 · `if len(set(vocabulary)) < 2 or len(set(vocabulary)) != len(vocabulary) or any(not label for label in vocabulary):` ([phonolab/optimize.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/optimize.py#L342)).

### EN-13 · HIGH · Limita de eroare a exportului fix omite eroarea rescrierii AST

`phonolab/export.py:585–607,624–654,670–682`, `_affine/_fixed`, separă termenii și constantele înainte să calculeze limita `(peak * max_terms + 1)/(2*q)`. Aceasta acoperă rotunjirea coeficienților fuzionați. Pentru model nativ cu AST `(x + 2**53) - 2**53`, x=1 exact (binul DC al [1,0]), IEEE64 produce zero. Expansiunea afină produce x, deci logit 1 cu coeficient unitar. Guard-ul calculat poate fi mult sub 0,001, iar un prag 0,6 distinge sigmoid(0) și sigmoid(1). Cerință: export nativ clasic cu garanția declarată de echivalență numerică. Motorul invariant final J rămâne separat. Remediere: includeți limita rotunjirii arborelui original/reordonării și a evaluării DFT, refuzați exporturile necertificabile. Regresie: contraexemplul de anulare, comparație cu evaluatorul Python și garanția de abținere.

L673 · `error = (peak * max_terms + 1) / (2 * q)` ([phonolab/export.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/export.py#L673)).

### EN-15 · HIGH · RESUME al optimizatorului poate combina date și obiective diferite

`phonolab/end_to_end.py:1151–1161,1347,2611–2631` (`_data_identity`, `_Engine.__init__`, `_train`) include în digest `array[::max(1,len(array)//64)]`, țintele și indicii. `research.py:417–435` (`_joint_models`) scoate `objective` din opțiuni înainte de construirea numelui. La 128 de rânduri sunt verificați numai indicii pari. Schimbarea rândului 1 fără modificarea etichetei trece aceeași verificare. La aceleași fișiere poate fi schimbată și ponderea clasificării. Ponderile de eșantion, grupările vorbitor/înregistrare și obiectivul pot schimba optimul, deși starea anterioară și momentele optimizatorului sunt acceptate drept continuare. Cerință transversală de identitate a datelor/configurației la checkpoint. Remediere prin hash incremental al tuturor intrărilor și al specificației canonice complete, inclusiv graful membrilor. Regresie cu schimbare izolată de rând impar, ponderi, vorbitor sau obiectiv și cu un martor identic care trebuie să reia.

L1157 · `probe = np.ascontiguousarray(array[:: max(1, len(array) // 64)])` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1157)).

### EN-16 · HIGH · RESUME pe CUDA restaurează normalizarea pe CPU

`phonolab/end_to_end.py:1112–1117,1125–1130,1692–1693,2629–2648`, `_load_checkpoint`, `_Member.restore/logits`, `_train`. După `map_location="cpu"`, parametrii sunt copiați în tensorii dispozitivului, însă `self.center = state["__center__"].clone()` și clona pentru `scale` rămân pe CPU. Scăderea unui vector CPU din trăsături CUDA generează eroare de dispozitiv la primul scor, inclusiv când se restaurează starea optimă. Afectează checkpoint CUDA și portabilitate. Remediere prin mutarea întregii stări în dispozitivul/tipul țintă înainte de utilizare. Regresie pe CUDA cu întrerupere după două actualizări, reluare din alt proces și compararea scorurilor cu rularea continuă.

L1129 · `self.center = state["__center__"].clone()` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1129)).

### EN-17 · HIGH · Permutările asupra reprezentării învățate folosesc etichetele de două ori

`phonolab/end_to_end.py:1460–1488,1998–2021,2700–2719,3136–3137` (`terms`, `_train`, `_invariance`) și `research.py:772–784` (`Experiment._evaluate_joint_group`, în bucla de rezultate). Coeficienții reprezentării sunt optimizați cu țintele vorbitorilor TRAIN. `invariance_report(values, labels, speakers,...)` reutilizează aceleași înregistrări și reprezentarea selectată. Scoaterea unui vorbitor din calculul centroizilor păstrează influența acestuia asupra reprezentării. Sub nul, permutările nu refac adaptarea care a avut loc pentru etichetele observate. O reprezentare suficient de flexibilă poate păstra o separare învățată pe etichete aleatoare. Poarta `_gated` primește statistica optimistă. Efectul privește interpretarea invarianței TRAIN pentru motorul comun, fără acces necesar la partițiile independente. Cerință de separare a selecției de dovada statistică. Remediere prin ajustare în interiorul fiecărui pliu și protocol nul echivalent sau evaluarea pe înregistrări neutilizate la ajustare. Regresie cu etichete sintetice permutate pe înregistrări și o reprezentare capabilă de memorare.

L2002 · `rows = engine.train_rows` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L2002)).

### EN-18 · HIGH · Două instanțe pot trunchia aceleași fișiere intermediare

`phonolab/end_to_end.py:889–915,919–940`, `SpillPool.__init__/append/result/close`, apelat din `research.py:420,444`. Un `spill_directory` configurat este folosit direct, cu `open(... / "column0.rows", "wb")`. Două rulări independente care depășesc bugetul în același director trunchiază și rescriu aceeași coloană. Prima memorie mapată poate primi coeficienții celeilalte rulări sau poate rămâne mai lungă decât fișierul. Cerință de integritate în execuție simultană și recuperare. Remediere prin subdirector privat unic per instanță și ciclu de viață explicit al mapărilor. Regresie cu două instanțe intercalate, coloane de lungimi și valori distincte, același director părinte, pe Linux și Windows.

L908 · `other["handle"] = open(self.directory / f"column{list(self.columns).index(key)}.rows", "wb")` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L908)).

### EN-23 · HIGH · Formulele oprite primesc acoperirea și pașii altor membri

`phonolab/end_to_end.py:2706–2723,2791–2798,3166–3172`, `_train/_finish_evaluation`. `seen[batch]=True; uses[batch]+=1` precede verificarea individuală `if state["stopped"]: continue`, iar fiecare diagnostic copiază aceleași `steps_run`, `coverage`, `observations_seen`. Două formule care se opresc la pașii 2 și 40 raportează ambele 40 și aceleași date acoperite. Bugetul și dovada examinării datelor rare pe formulă sunt fals atribuite. Cerința explicită este în `docs/REMEDIERE-2.6.2-OPTIMIZATOR.md:201–211,233–239`. Remediere prin contoare per membru actualizate după rezultatul operației și persistate în checkpoint. Regresie cu oprire timpurie diferită și reluare între cele două opriri.

L3169 · `"convergence": _convergence(state, result, member, selected), "coverage": result["coverage"],` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L3169)).

### EN-28 · HIGH · Antrenarea numai a deciziei eșuează la împărțirea în micro-loturi

`phonolab/end_to_end.py:1591–1598,1613–1622`, `_Engine.batch_objective`. Pentru o formulă care nu depinde de vreun parametru antrenabil al reprezentării, graful scorului include decizia, dar tensorul intermediar `features` nu cere gradient. Calea cu două treceri apelează necondiționat `features.backward(...)` după ce gradientele deciziei au fost deja calculate. Exemplu pentru API cu transformarea și ajustarea AST dezactivate, terminal variabil pe rânduri și cel puțin două micro-loturi. Același obiectiv merge într-o singură trecere. Cerință de echivalență a acumulării cu lotul complet. Remediere prin omiterea produsului vector-Jacobian când tensorul nu are parametri antrenabili în amonte. Regresie cu decizie afină pe terminal fix, lot complet și două micro-loturi, verificând aceeași pierdere și aceleași actualizări.

L1621 · `features.backward(upstream[offset:offset + len(piece)].to(features.dtype))` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1621)).

### EN-30 · HIGH · Comanda de streaming WAV poate utiliza viitorul semnalului original

`phonolab/cli.py:579–589`, `_stream`, execută `resample_audio(read_audio(...), model.sample_rate)` înainte de a fragmenta înregistrarea. `dataset.py:396–404` apelează filtrul polifazic centrat `scipy.signal.resample_poly` pe întregul semnal. Pentru frecvențe diferite, o mostră de ieșire poate depinde de mostre ulterioare ale intrării, deși `recognize.py:577–585` raportează `lookahead_samples=0`. Două WAV cu prefix identic urmat de impuls/apoi zero pot modifica eșantioane deja raportate la frontiera prefixului. Afectează afirmația de cauzalitate cap-coadă pentru WAV cu conversie de rată. Remediere prin resampler cauzal cu stare și întârziere raportată, ori prin restricție explicită la rata nativă în mod strict cauzal. Regresie prin modificarea exclusivă a sufixului la conversie 44,1→16 kHz, cu verificarea scorurilor anterioare frontierei.

L583 · `audio = resample_audio(read_audio(args.wav, model.input_scale), model.sample_rate)` ([phonolab/cli.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cli.py#L583)).

### EN-32 · HIGH · Întreruperea voluntară a optimizatorului poate primi verdict definitiv

`phonolab/end_to_end.py:2696–2697,2788–2796,3074–3079`, `_train/_convergence`, raportează explicit `interrupted` după `stop_after`. `research.py:551–589,815–845`, `Experiment._finish/_optimization_status`, clasifică formula, apoi reclasifică numai unele respingeri, cu o listă care omite `interrupted`. Cu `stop_after=1` și mai multe actualizări planificate, o formulă respinsă rămâne definitiv respinsă și nu intră în `--retry-inconclusive`. Comanda RESUME poate sări semnătura deja în jurnal deși checkpoint-ul este reluabil. Cerință de diferențiere între verdict matematic și cercetare întreruptă. Remediere prin stare reluabilă pentru orice întrerupere și finalizarea clasificării după terminarea planului. Regresie prin compararea succesiunii întrerupere→RESUME cu rularea continuă.

L817 · `INCONCLUSIVE_CONVERGENCE = ("budget_exhausted_still_improving", "decision_from_convex_fallback", "no_progress")` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L817)).

### EN-33 · HIGH · Includerea sau calibrarea unui rezultat elimină starea de optimizare neconcludentă

`phonolab/research.py:585–586,1012–1029,1517–1529`, `Experiment._finish/_inherit/calibrate`. Evaluarea inițială trece prin `_classification` și apoi `_optimization_status`. La import și la recalibrare se execută numai `row.update(_classification(...))`. O formulă respinsă al cărei optimizator încă progresa era marcată `optimization_inconclusive`. La aceleași controale eșuate, importul sau calibrarea o rescrie `rejected`, deși istoricul de convergență este identic. Nu mai este selectată pentru reevaluare pe criteriul statusului curent. Cerința de păstrare a distincției respingere/inconcludent și a istoricului. Remediere printr-o singură funcție de decizie folosită de toate căile și conservarea stării potrivite după import. Regresie prin import și calibrare pe date sintetice a unei formule cu monitor încă descrescător și verificarea eligibilității pentru retry.

L1026 · `row.update(_classification(criteria, row["training"], row["validation"], row))` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L1026)).

### INT-01 · HIGH · O relație măsurabilă poate fi respinsă ca „constantă” numai din cauza unității numerice

`phonolab/cancellation.py:219–245`, `discover`. Înainte de analiza varianței brute și pe ranguri, `np.ptp(chosen) <= 1e-12 * max(1.0, max_abs)` termină evaluarea. Un vector în care jumătate dintre valorile unei diferențe sunt 0 și jumătate sunt 2⁻⁴² are variație nenulă, exact reprezentabilă în Float64. Cu SE mult sub 2⁻⁴², constanța nu rezultă nici din rezoluția aritmetică, nici din cea acustică. Exprimarea aceleiași proprietăți la o scară de 10⁶ ori mai mare schimbă ramura. R10/11/23/32. Remediere: separați constanța exactă, rezoluția aritmetică și nedistingerea pe baza măsurării, folosind unitățile descriptorului. Regresie: semnal sintetic cu valori 0 și 2⁻⁴², apoi multiplicarea valorilor și a SE cu aceeași constantă. Ordinea și eligibilitatea trebuie păstrate.

L239 · `if len(chosen) and np.ptp(chosen) <= 1e-12 * max(1.0, float(np.max(np.abs(chosen)))):` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L239)).

### INT-02 · HIGH · O singură unitate poate produce SE finită pentru o mediană între unități

`phonolab/cancellation.py:136–157,185–198,219–237`, `median_se/fit_coefficients/discover`; `phonolab/grammar.py:1058–1061,1196–1212`. `if n < 5` numără rândurile. Pentru 100 de valori distincte distribuite simetric în aceeași înregistrare, suma influențelor de rang a singurului cluster este zero, deci `deff=max(0,1)`. Funcția raportează un interval finit din cuantilele rândurilor. Între unități independente există un singur exemplar, deci variația medianei între înregistrări nu este estimabilă. Pot exista mai multe unități în corpus și numai una cu descriptorul PRESENT. Gărzile de suport ale verdictului final reduc căile de promovare, dar nu corectează incertitudinea coeficientului publicată ca fiind cunoscută. R10/11/25/26. Remediere: definiți populația țintă și verificați numărul de unități informative ale fiecărei mediane, marcați SE nedeterminată dacă nu se poate estima dispersia între ele. Regresie: 100 rânduri dintr-o singură înregistrare, apoi o replică tehnică a lor și mai multe înregistrări independente cu niveluri distincte.

L152 · `deff = max(float(np.sum(sums ** 2)) / (n / 4), 1.0)` ([phonolab/cancellation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cancellation.py#L152)).

### INT-05 · HIGH · Pe Python 3.10, încărcarea oricărui corpus nevid eșuează la primul WAV

`pyproject.toml:5–10,15–16`, `phonolab/dataset.py:534–551,582–587` (`_read_root`), `augment.py:264–286` (`plan_augmentations`), `context.py:261`, `cli.py:879`. Pachetul admite Python ≥3.10. Apelul `hashlib.file_digest(handle, "sha256")` folosește un API introdus în Python 3.11. Pe versiunea 3.10 cheia lipsește din modul, deci apare AttributeError înaintea decodării primei intrări. Handlerul local tratează OSError și ValueError. Aceeași incompatibilitate există pe calea zgomotului ambiental. Condiția se aplică pe Linux și Windows. Impact asupra interfețelor de achiziție B/C/D, R15/16/17/31 și compatibilității declarate. Remediere: calculați același SHA-256 incremental pe flux pe versiunile suportate și centralizați operația. Regresie: fișier gol, fișier multi-bloc și corpus sintetic cu un WAV pe Python 3.10 și 3.11+, cu același digest și progres până la verificările domeniului.

L584 · `file_hash = hashlib.file_digest(handle, "sha256").hexdigest()` ([phonolab/dataset.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/dataset.py#L584)).

### INT-06 · HIGH · Pragul pentru energia unei benzi presupune o distribuție uniformă a erorii de format

`phonolab/measurement.py:703–715`, `Resolution._floors`; `surfaces.py:176–183`, `floor_energy`; `events.py:447–465,502–511,1745–1749`, `_bands/segment_events/segment_features`. Erorile de format și precizie produc un prag F pentru puterea unei sinusoide. Pentru o bandă cu m binuri din K, testul `e > floor * band.sum()` folosește F·m/K. O margine deterministă în domeniul timp ori pentru o sinusoidă nu impune împărțirea uniformă a puterii între K binuri. O perturbație sinusoidală cu amplitudinea sub eroarea de cuantizare admisă poate concentra energia în banda aleasă. De exemplu, pentru m/K<0,1, o perturbație cu puterea 0,15 F trece pragul de bandă dacă lobul său este conținut în bandă. La pragul dominat de eroarea fixă Δ/2 din cod, F≈Δ²/2 și amplitudinea acelei perturbații este sub Δ/2. Un alt ton puternic face cadrul eligibil. Astfel, aceeași logică ce refuză să certifice dither alb la nivelul cadrului permite prezența unei benzi fără a putea distinge conținutul ei de o eroare coerentă admisibilă. Nu se deduce de aici cât de des se întâmplă pe o înregistrare. R5/11/26/27. Remediere: derivați o bornă de perturbație pentru energia proiectată în banda efectivă și limitați ponderarea cu lățimea benzii la un model de zgomot cu ipoteze justificate. Regresie: aceeași energie totală de eroare concentrată în bandă sau dispersată pe grilă, cu/fără dovadă a dither-ului și cu un ton independent în altă bandă.

L457 · `floor = float(np.mean(floor_energy(resolution, np.asarray(frames)[alive]))) / max(len(resolution.frequencies), 1)` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L457)).

### ST-01 · HIGH · Intersecția testelor poate ignora o intrare nedefinită

`phonolab/inference.py:57–65,215–224,229–245,271–272,282–289`, `_point`, `paired_unit_bootstrap`, `_se` (D21, D23, D32).

`max(item["phi_p_value"] for item in per_input)` folosește ordonarea Python cu NaN. Pentru p=[0,002, NaN] maximul este 0,002, iar ordinea inversă produce NaN. Cazul apare pentru o intrare cu U+P=0 sau cu prea puține replici finite, chiar când toate coloanele au statut ESTIMATED. Regula IUT cere dovezi pentru fiecare intrare. Un rezultat brut poate susține artificial reducerea reală. În plus, pragul global de replici valide nu garantează validitatea statisticii φ individuale (20 valori finite din 400 pot fi suficiente).

Remediere propusă. Solicită suport bootstrap și jackknife suficient pentru fiecare diferență și fiecare intrare. Propagă nedeterminarea înainte de IUT/BH.

Regresie PAS 10. Permută două intrări cu p finit și NaN, inclusiv cazul φ nedefinit numai în replici. Verdict insuficient în ambele ordine.

L272 · `"phi_p_iut": max(item["phi_p_value"] for item in per_input),` ([phonolab/inference.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/inference.py#L272)).

### ST-03 · HIGH · Identitatea atribuită unor proprietăți distincte

`phonolab/contrasts.py:598–606,619–627`, `paths` (D10, D24, D33).

Cheia `(rows, units, unit_total, label, labels_covered)` conține rezumate, iar `continue` sare peste clasificarea acustică și held-out a următoarei proprietăți. Două proprietăți y și −y au aceleași sume de pătrate și acoperire, chiar dacă pe held-out una devine sensibilă la canal. Raportul pretinde `identical_to` și îi pierde verdictul propriu.

Remediere propusă. Verifică identitatea valorilor, măștilor, provenienței și selecției sau păstrează fiecare verdict separat.

Regresie PAS 10. O pereche y/−y pe discovery cu comportament diferit pe held-out trebuie să păstreze două rezultate.

L602 · `key = (r.get("rows"), r.get("units"), r.get("unit_total"), label, r.get("labels_covered"))` ([phonolab/contrasts.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/contrasts.py#L602)).

### ST-04 · HIGH · Separarea înregistrării de vorbitor este declarată și când este imposibilă

`phonolab/decompose.py:244–252,269–276,319–344`, `_shares`, `_components` (D12).

Cu o singură înregistrare per vorbitor (în subsetul PRESENT), `df_rec=0`, dar eroarea vorbitorului devine `mse`, iar `sigma_rec=0.0` este folosit la estimarea `sigma_spk`. Un offset de microfon perfect specific fiecărei înregistrări poate fi raportat ca efect identificabil de vorbitor. Mai multe rânduri din aceeași înregistrare nu permit identificarea.

Remediere propusă. Verifică rangul și replicarea la nivelul înregistrării în subsetul fiecărei proprietăți. Păstrează efectul comun ca atare.

Regresie PAS 10. Minimum 12 vorbitori, câte o înregistrare utilizabilă, offseturi exclusiv de canal. Componenta vorbitor trebuie să rămână neidentificabilă.

L252 · `error = max(error, mse) if math.isfinite(error) else mse` ([phonolab/decompose.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/decompose.py#L252)).

### ST-05 · HIGH · Scara contrastelor depinde numeric de originea măsurătorii

`phonolab/contrasts.py:73–84,90–94,297–303,456–460`, `cell_means` (D11, D13, D24, D28).

`ss = s2 - n * mean ** 2` scade două valori mari aproape egale. Pentru o celulă [2³⁰−1, 2³⁰+1] în float64, suma pătratelor pierde exact 2 și rezultă SS=0 în loc de 2. Aplicat tuturor celulelor, `sd<=0` elimină complet proprietatea și poate schimba acoperirea și clasamentul.

Remediere propusă. Calculează suma pătratelor abaterilor centrate, prin a doua parcurgere sau Welford.

Regresie PAS 10. Translatează măsurătorile cu 2³⁰. Varianța internă, perechile testabile și contrastele trebuie să rămână echivalente.

L80 · `ss = s2 - n * mean ** 2` ([phonolab/contrasts.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/contrasts.py#L80)).

### ST-09 · HIGH · Pseudoreplicare în dovada armonicității pe fonem

`phonolab/harmonics.py:277–305,347–349`, `harmonic_analysis` (D12, D29).

`binomtest(..., sel.sum(), ALPHA)` tratează segmentele ca încercări independente. Unitatea independentă a studiului este înregistrarea sau vorbitorul. Dublarea segmentelor unui singur vorbitor cu aceeași etichetă și p pozitiv reduce artificial valoarea p. BH pe etichete nu corectează dependența din testul fiecărei etichete.

Remediere propusă. Construiește testul pe permutările agregate pe unitate sau folosește un test pe unități independente. Publică numărul lor.

Regresie PAS 10. Un efect la un singur vorbitor duplicat de 100 ori nu trebuie să genereze dovezi de recurență între vorbitori.

L291 · `"binomial_p": float(binomtest(int(harmonic[sel].sum()), int(sel.sum()), ALPHA,` ([phonolab/harmonics.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/harmonics.py#L291)).

### ST-10 · HIGH · Absența dovezii armonice este convertită în aperiodicitate

`phonolab/harmonics.py:269–277,368–369,993–1021`, `harmonic_analysis`, `aperiodic_recurrence` (D27/29).

`~harmonic[:,None] | (members == 0)` atribuie toate componentele finite ale unui segment testat, nesemnificativ, categoriei aperiodice, inclusiv membri `-1` explicit nedecidabili sau armonice compatibile. Lipsa puterii sitei produce astfel proprietate aperiodică pozitivă în testul pe etichete. Într-un segment cu patru componente și una fără SE, aceasta devine aperiodică imediat ce p al celorlalte trei depășește 0,05.

Remediere propusă. Păstrează trei stări pe componentă. Cere criteriu pozitiv de incompatibilitate pentru aperiodicitate.

Regresie PAS 10. Amestecă componente fără SE, armonice explicabile dar cu nul insuficient de discriminatoriu și o componentă demonstrabil incompatibilă. Numai ultima poate furniza dovada solicitată.

L1001 · `aperiodic = np.isfinite(F) & tested[:, None] & (~harmonic[:, None] | (members == 0))` ([phonolab/harmonics.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/harmonics.py#L1001)).

### ST-12 · HIGH · O transformare care șterge toate componentele poate îmbunătăți clasificarea fazei

`phonolab/phase_audit.py:243–267,293–316,332–354,373–386,439–463`, `_compare`, `phase_sensitivity`, `compensation` (D24/30).

Când în țintă dispare perechea mod–rezoluție, `continue` sare peste toate cheile din bază. `lost_under` rămâne gol. Mai mult, o pierdere într-o replică setează spread=Inf, apoi orice schimbare finită a transformării este numărată ca măsurată și nesensibilă. Compensarea verifică diferențele de mulțimi fără a cere observații pereche pentru fiecare transformare și fără a verifica mod–rezoluție în cele două intrări. O relație poate urca în priorități pe baza unei comparații inexistente.

Remediere propusă. Înregistrează pierderea pe fiecare cheie și transformare. Reproductibilitatea nedeterminată nu poate autoriza invarianța. Leagă dovada compensării de pereche, mod și rezoluție.

Regresie PAS 10. Elimină toate componentele transformate la o rezoluție și o componentă din replică. Cere LOST ori UNKNOWN. Încearcă aceeași proprietate în rezoluții diferite și verifică lipsa compensării implicite.

L256 · `if (mode, res) not in maps:` ([phonolab/phase_audit.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/phase_audit.py#L256)).

### ST-14 · HIGH · Un fonem exclusiv held-out oprește verificarea tuturor contrastelor

`phonolab/stage_d.py:2785–2787`, `analyze` → `phonolab/contrasts.py:132–135,502–512,446–460,67–74`, `verify_cover`, `cell_means` (D13/15/24/28/31).

Indexul `li` conține etichetele din discovery. `li[lab] for lab in label[rows]` încearcă să insereze și fonemele prezente numai pe held-out. Dacă proprietatea aleasă are măcar o măsurătoare finită pentru un astfel de fonem, apare KeyError la verificarea acoperirii. Split-ul determinist pe unitate permite acest caz fără date corupte.

Remediere propusă. Filtrează explicit rândurile la vocabularul fixat în discovery. Raportează separat etichetele necunoscute și suportul lor.

Regresie PAS 10. Discovery cu A/B și o acoperire selectată. Held-out cu A/B/C, C cu valori finite. Raport final pentru A/B și un contor pentru C.

L72 · `r_l = np.array([li[lab] for lab in label[rows]], dtype=np.int64)` ([phonolab/contrasts.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/contrasts.py#L72)).

### ST-16 · HIGH · Aliasul local al vorbitorului unește persoane contradictorii

`phonolab/dataset.py:626–639,649–659`, `_assign_splits`; `phonolab/dataset_audit.py:126–127,258–274`, `_person`, `_identity` (B, D12/31).

Dacă două înregistrări au `speaker=speaker1` și client_id diferite, `clients[0]` devine vorbitorul ambelor și `speaker_unit="client_id"`. Avertismentul privind conflictul nu împiedică estimarea unei singure persoane confirmate. `_person` exportă identitatea canonică greșită. Etapa D cu `source_client_id` explicit pe ambele rânduri îl preferă la `stage_d.py:550–554`, ceea ce limitează impactul în acea cale.

Remediere propusă. Păstrează uniunea conservatoare pentru separarea partițiilor. Pentru efecte personale păstrează clientul cert per rând sau starea ambiguă la rândurile fără client.

Regresie PAS 10. Două corpuri cu aliasul `speaker1`, dar conturi diferite, plus un rând fără client. Verifică separat numărul persoanelor și grupul de împărțire.

L653 · `canonical = clients[0] if clients else min(records[index].speaker for index in members)` ([phonolab/dataset.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/dataset.py#L653)).

### ST-17 · HIGH · Un set gol sau o amprentă necomparabilă poate certifica independența

`phonolab/dataset_audit.py:405–435,439–471`, `_previous_use`; `phonolab/audio_fingerprint.py:114–120,127–145,158–166`, `verifiable`, `matches` (B, D15/31).

`scope_ids=[]` face toate numărătorile zero și poate produce `test_independent_of_previous=True` cu zero înregistrări comparate. `verifiable` numără cadrele puternice chiar dacă toate codurile sunt 0 ori 0xffffffff, pe care indexul le elimină. Lipsa unui vot exact și plafonul de 50 alinieri nu demonstrează că nu există o aliniere cu BER acceptabilă. Dacă fișierul vechi nu are `pcm_hashes`, nivelul PCM este de asemenea declarat complet la L418. Combinații de aceste lipsuri pot produce INDEPENDENT fără verificarea cerută.

Remediere propusă. Cere domeniu nevid, inventar PCM complet, parametri de amprentare compatibili și material efectiv comparabil. Distinge «niciun candidat detectat» de independență demonstrată.

Regresie PAS 10. Acoperă set TEST vid, amprente puternice identice cu cod 0, coduri apropiate fără potrivire exactă, mai mult de 50 alinieri și JSON vechi fără hashuri. Cere UNVERIFIED sau dovadă directă a suprapunerii.

L418 · `levels["pcm"] = {"state": _state(len(pcm_hits), True), "overlaps": len(pcm_hits), "examples": pcm_hits[:20]}` ([phonolab/dataset_audit.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/dataset_audit.py#L418)).

### ST-18 · HIGH · Coliziuni de nume și reluare inconsistentă la importul negativelor

`phonolab/negatives.py:101–104,414–435,447–462,517–542`, `import_negatives`, `_check_update` (B, D14 în partea de import).

Sursa `noise/a b.wav` și `noise/a_b.wav` dau același nume prin `_token`. Al doilea WAV suprascrie primul și manifestul conține două rânduri pentru același fișier. După o întrerupere între cele două `_atomic_rows`, un rând din TXT poate lipsi din CSV fără să fie respins de `_check_update`; reluarea îl adaugă încă o dată. Un WAV lipsă se raportează doar în `missing`, dar cheia din CSV declanșează `continue`, deci nu e refăcut.

Remediere propusă. Denumire injectivă sau cu hash și verificare prealabilă bidirecțională a manifestelor și artefactelor. Scrie tranzacțional o generație întreagă cu reluare verificabilă.

Regresie PAS 10. Coliziune după normalizare, întreruperi după fiecare salvare, WAV lipsă într-un corpus cu manifeste complete. Compară cu un import curat.

L433 · `name = f"{kind}/{_token(item.category.split(':')[-1])}/{_token(Path(relative).with_suffix('').as_posix())}{suffix}.wav"` ([phonolab/negatives.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/negatives.py#L433)).

### ST-27 · HIGH · Contrastele nule măsurate dispar din familia BH

`phonolab/contrasts.py:49–59,90–108,118–122,139–157,467–476,505–513`, `contrasts`, `_bh_mask`, `analyze_contrasts`, `verify_cover` (D13/24/28).

Cu suficiente unități și dispersie reziduală pozitivă, mediile A și B pot fi identice în fiecare unitate. Atunci `mean / se = 0/0`, iar reparația `p[(se == 0) & (mean != 0)] = 0` lasă acest contrast măsurat la NaN. `_bh_mask` numără numai p finite. Un lot cu nouă astfel de proprietăți și o proprietate cu p = 0,04 devine o singură ipoteză în loc de zece. La α = 0,05, proprietatea poate fi declarată separatoare dacă trece și D_MIN. Același caz primește p = 1 în ramura one-vs-rest și în `_common_pair_tests` pentru acoperirea comună held-out. Regula diferă chiar între cele două verificări held-out.

Remediere propusă. Pentru suport suficient, SE zero și contrast exact zero, conservă ipoteza ca p = 1. Păstrează un motiv distinct pentru suport insuficient și folosește aceeași rutină în discovery, reproducere și complementaritate.

Regresie PAS 10. Două etichete și cel puțin cinci unități, cu variație între observații în interiorul fiecărei celule dar aceeași medie la cele nouă proprietăți de control. Verifică numărul de ipoteze, valoarea p, rezultatul BH și concordanța celor două trasee de confirmare.

L106 · `p[(n >= min_units) & (se == 0) & (mean != 0)] = 0.0` ([phonolab/contrasts.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/contrasts.py#L106)).

### TS-02 · HIGH · Importurile vechi împiedică colectarea modulelor de regresie D2 și D4

`tests/test_stage_d2.py:18,346`, `tests/test_stage_d4.py:13–14,190,634–642`, `tests/test_stage_d5.py:107–114`. La nivel de modul, `from phonolab.grammar import extend_chains` și `from phonolab.events import ... triplet_relations` solicită două simboluri inexistente în revizia auditată. Enumerarea lanțurilor operează acum pe evenimente și tokenuri (`phonolab/grammar.py:366–478`). Python trebuie să rezolve numele înainte de înregistrarea testelor D2/D4. În plus, un test D5 importă același helper la rulare. Acesta este un blocaj de colectare R19, independent de orice toleranță numerică sau hardware. Remediere: actualizarea probelor la intrările reale pentru triplete și frontieră progresivă. Regresie: colectarea întregii suite, apoi verificarea unui triplet pe suport comun, a extensiilor pe mai multe bugete și a unui lanț cu eveniment intermediar incompatibil. A se păstra oracolele fizice și contabilizarea, nu doar importuri care reușesc.

L18 · `from phonolab.grammar import extend_chains, extreme_audit, fingerprint, generate, stability` ([tests/test_stage_d2.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/tests/test_stage_d2.py#L18)).

### TS-07 · HIGH · Dominanța unei componente în banda proprie împarte puteri evaluate pe intervale diferite

`phonolab/events.py:315–336,359–369,438–452,458–469,502–511`, `_components/_bands/segment_events`; `events.py:125,143`, exportul `Lb`. Numărătorul din `np.median(amp) ** 2 / 2` folosește exclusiv cadrele valide ale traiectoriei. Numitorul este puterea medie a benzii pe toate cadrele cu energie măsurabilă din interval. Luați o componentă sinusoidală constantă, singură în banda ei, care ocupă jumătate dintr-un interval. Un alt ton din altă bandă ține toate cadrele active. Când intervalul este lung față de fereastră, numărătorul tinde la A²/2 și numitorul la A²/4, deci dominanța raportată tinde la +3,0103 dB, adică 200%. Pe suport comun, singura componentă explică toată puterea din bandă și raportul tinde la 0 dB. În consecință durata de ocupare poate apărea ca diferență de dominanță între foneme. R5/11/19. Remediere: specificați suportul estimandului, agregați puterile pe aceleași cadre cu aceleași ponderi și transportați incertitudinea ori starea de indisponibilitate. Regresie: segmente aproape integral ocupate, ocupate pe jumătate și pe un sfert, cu o a doua bandă mereu activă și energii cunoscute.

Separat, `grammar.py:239–243,1005–1007` calculează literal L−energy, cum precizează cerința. Pentru un ton pur de amplitudine de vârf A acest descriptor este +3,0103 dB deoarece 20 log₁₀ A și 10 log₁₀(A²/2) au referințe diferite. Aceasta delimitează interpretarea acelui descriptor. Defectul de mai sus privește suportul temporal al lui Lb.

L363 · `dominance = float(10 * math.log10(max(float(np.median(amp)) ** 2 / 2, 1e-300)) - band_abs_db[band])` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L363)).

## MEDIUM · 64 defecte

### AC-08 · MEDIUM · În modul cauzal întârzierea de grup include întârzierea ferestrei

`phonolab/events.py:329–331`, `_components`, `phonolab/measurement.py:683–686, 898–900`, `phonolab/tracking.py:86,98`. `time-frame_time` are originea în ancoră. Fereastra cauzală are ancora la capăt și centrul la `centre_offset`. Pentru un ton cu centroidul în centru, rezultatul este aproximativ −N/(2fs), în loc de zero față de centru. Același descriptor își schimbă originea între moduri. Cerințe: 9/30. Remediere: scădeți timpul centrului efectiv înainte de stocare, versionați cache-ul. Regresie: centru identic cu ancoră centrată și cauzală pentru același cadru PCM.

L330 · `group_delay = (np.asarray(arrays["time"], dtype=float)[mask] - np.asarray(arrays["frame_time"], dtype=float)[mask]` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L330)).

### AC-11 · MEDIUM · Unitatea derivatei înclinării spectrale pierde octava

`phonolab/events.py:170–179,1872–1887`, `COMPONENT_GROUP_FEATURES/feature_units`, `phonolab/trajectory.py:640`, `shape_unit`. `Ltilt` este dB/octavă dar derivatele au etichetele dB/s și dB/s². Octava este adimensională în sens SI. Totuși valoarea înclinării depinde de convenția log₂ (și ar avea alt număr pe decadă). Gramatica tipată poate combina viteza acelei înclinări cu viteza unui nivel fără a distinge mărimile reprezentate. Cerințe: 3/10. Remediere: propagați dimensiunea dB/(octavă·s) și derivata a doua în ambele hărți. Regresie: test de unități pentru proprietățile grupului și refuzul combinației cu panta nivelului.

L170 · `for _q, (_value, _rate, _curvature) in {"sr": ("1", "1/s", "1/s^2"), "Ltilt": ("dB/oct", "dB/s", "dB/s^2"),` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L170)).

### AC-12 · MEDIUM · Corelația cu ranguri raportează 1 pentru două serii constante

`phonolab/context.py:738–756`, `compare_modes/_rank_correlation`. `argsort(argsort(x))` rupe egalitățile prin poziția rândului. Pentru x=y=[1,1,1], ambele ranguri devin [0,1,2], deviația standard este nenulă, iar raportul declară corelație perfectă pentru două serii fără variație. Cerințe: 8/32, comparație C între moduri. Remediere: folosiți ranguri medii și marcați constantele nemăsurabile. Regresie: constante, ranguri cu egalități și permutări comune ale rândurilor.

L753 · `rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))` ([phonolab/context.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/context.py#L753)).

**Același estimand în comparatorul istoric (AR-04).**

`docs/rezultate-2.1/etapa-C2/analyze_c2.py:64–75` — compararea descriptorilor pe celule PRESENT. Fragment `np.argsort(np.argsort(x))`.

Fiecărei observații i se atribuie un rang distinct chiar când toate valorile coincid. Pentru două coloane constante de lungime 10, permutările sunt identice și rho devine 1. Filtrul pe deviația rangurilor nu detectează constanța. R32 și documentarea comparativă pot primi acord artificial.

Remediere propusă. Folosiți ranguri medii la egalități și verificați variația coloanelor originale.

Regresie PAS 10. Coloane constante și coloane cu grupuri de egalități permutate. Prima corelație trebuie marcată nedeterminată.

L72 · `rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y))` ([docs/rezultate-2.1/etapa-C2/analyze_c2.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-C2/analyze_c2.py#L72)).

### AC-13 · MEDIUM · Localizarea în sursă fixează toleranța la PCM16

`phonolab/context.py:203–218, 287–291, 307–318`, `_locate/load_context`. `tolerance_lsb/32768` devine 512 LSB pentru PCM24 la implicitul 2. Un segment care diferă de sursă cu 100 LSB la toate punctele poate primi `exact` și se măsoară alt semnal decât cel oferit. Cerințe: 15/16/17/31. Remediere: definiți explicit unitatea toleranței pornind de la container/grila decodată și distingeți exact de aproximativ. Regresie: PCM8/16/24/float cu aceeași diferență în LSB.

L290 · `tolerance = tolerance_lsb / 32768.0` ([phonolab/context.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/context.py#L290)).

### AC-14 · MEDIUM · Raportul de admisibilitate ignoră hop-ul și frecvențele de eșantionare mixte

`phonolab/context.py:358–369`, `admissibility`, `phonolab/measurement.py:1027–1036`, `interior_anchors`. Testul `length >= spec.size+1` nu verifică existența ancorei pe grilă, iar specificațiile se iau de la primul segment. Pentru N=64, hop=8, aliniere centrată, lungimea 65: prima ancoră admisă 40, ultima 33, deci niciun cadru. Cerințe: 8/27. Remediere: calculați admisibilitatea cu interior_anchors pe rata proprie. Regresie: segmente imediat sub și deasupra primei ancore și lot mixt 16/48 kHz.

L365 · `internal = sum(1 for segment in chosen if segment.stop - segment.start >= spec.size + 1)` ([phonolab/context.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/context.py#L365)).

### AC-20 · MEDIUM · Accelerația amplitudinii pe ancore neregulate folosește un pas greșit

`phonolab/fourier.py:372–380,407–411`, `SpectralTensor._derivative/_property`. `_derivative(velocity)` împarte diferența dintre două pante secante la ultimul pas, în loc de distanța dintre mijloacele celor două intervale. Cu t=(0,1,3), A=t², pantele sunt 1 și 4, rezultă 1,5 în loc de 2. Interfața `at` acceptă ancore arbitrare. Cerințe: 2/3/8. Remediere: diferențe divizate pe grilă neregulată, documentarea timpului estimării. Regresie: semnal quadratic, pași inegali și martor uniform.

L410 · `return self._derivative(velocity)` ([phonolab/fourier.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/fourier.py#L410)).

### AC-21 · MEDIUM · Modul streaming bounded păstrează istoric nemărginit

`phonolab/causal.py:218–226,430–435,549–569,711–745,1021–1038,1077–1084`, `StreamAnalyzer._start/restart`, `_ResolutionState`. La fiecare restart se păstrează un nou obiect engine în `segments`, chiar după drain în modul bounded. Pe o singură pistă, după prima curbură semnificativă, fiecare punct nesemnificativ se adaugă în `inflection_buffer` până la următorul punct semnificativ. Repetarea pierderilor de audio sau un segment lung liniar face memoria dependentă de durată. Cerințe: streaming C, R2/17. Remediere: eliberați segmente încheiate când istoricul e dezactivat și țineți pentru inflexiune doar punctele necesare încadrării. Regresie: multe restarturi cu drain și o pistă lungă după un singur episod curbat, inspectați toate referințele reținute.

L1038 · `self.segments.append({"start_sample": start, "engine": self.causal})` ([phonolab/causal.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/causal.py#L1038)).

### AC-22 · MEDIUM · O inflexiune eșantionată exact la zero este omisă

`phonolab/tracking.py:503–523`, `descriptors`; `phonolab/causal.py:549–569`, `_inflection`. Condiția `signs[:-1]*signs[1:] < 0` ratează +,0,− deși flancurile au semne opuse și sunt semnificative. Interpolarea nu mai este apelată și evenimentul dispare din raport. Cerințe: 2/4. Remediere: tratați explicit zero sau un platou zero dintre flancuri. Regresie: curbură +1,0,−1 în ambele moduri și caz fără schimbare de semn.

L516 · `change = np.flatnonzero(signs[:-1] * signs[1:] < 0)` ([phonolab/tracking.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/tracking.py#L516)).

### AC-23 · MEDIUM · Configurația Float64 poate folosi un motor Float32 în streaming

`phonolab/causal.py:1010–1021,1055–1058`, `StreamAnalyzer.__init__/push`; `phonolab/measurement.py:604–638,709–715,1015–1018`. Offline se verifică dtype al motorului. Calea stream îl acceptă ca atare și calculează borna numerică din `config.precision`. Un motor Float32 cu config Float64 raportează o eroare de precizie mult prea mică și compromite comparația offline. Cerințe: 8/11/26. Remediere: aceeași gardă înainte de procesarea primului cadru. Regresie: combinațiile reale și incompatibile de motor/config în ambele moduri.

L1019 · `self.engine = engine or SpectralEngine("cpu", precision=config.precision)` ([phonolab/causal.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/causal.py#L1019)).

### AC-24 · MEDIUM · Canalele multiple acceptate offline provoacă eroare în streaming

`phonolab/causal.py:1027–1032,1040–1049`, `_start/push`; `phonolab/measurement.py:597–600,640–642`, `Resolution`. Bufferul inițial are forma (0,), iar `concatenate` primește o bucată stereo (n,2), ceea ce ridică ValueError. Offline media canalelor și pragurile per canal sunt definite. Aceleași eșantioane nu au trasee echivalente. Cerințe: 8/17, streaming C. Remediere: inițializați forma bufferului la prima bucată și validați consecvența canalelor. Regresie: mono [N], mono [N,1], stereo [N,2], restart și schimbare de dimensiune explicată.

L1047 · `self.buffer = np.concatenate((self.buffer, chunk))` ([phonolab/causal.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/causal.py#L1047)).

### AC-27 · MEDIUM · Valoarea derivatei și momentul exportat aparțin unor ancore diferite

`phonolab/trajectory.py:255–262,294–296,993–1009`, `gls_fits`, `_segment_summary`. Coeficientul este derivata la `mean(t)` a selecției de puncte. Exportul pune `{slope}_t` la `(t_first+t_last)/2`. La t=(0,1,2,3,4,8) cele două centre diferă. Pentru f=t² eroarea între panta raportată și adevărul la data exportată este de două ori diferența centrelor. Se poate produce și la selecția unui subșir neregulat. Cerințe: R2/3/4. Remediere: returnați centrul folosit de fit sau evaluați polinomul și varianța derivatei la timpul exportat. Regresie: grile nesimetrice cu un gol, funcție pătratică și cubică, verificare valoare și timp după serializare.

L1007 · `out[f"{slope}_t"] = 0.5 * (best["t"] + best["t_end"]) - origin` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L1007)).

### AC-30 · MEDIUM · Corecția Bartlett comprimă întreruperile pe axa temporală

`phonolab/trajectory.py:411–437`, `bartlett`, `phonolab/events.py:879–895`, `group_relations`. `times` intervine numai la detrend. `np.correlate(z,z)` formează întârzieri între indici succesivi din șirul compactat. Cadrele 0,1,2,100,101,102 includ în lagul 1 și o distanță de 98 hop-uri. `n_B` și decizia de publicare a co-modulației nu mai corespund lagurilor fizice. Cerințe: R2/3/26. Remediere: grupați produsele după diferențe de cadre sau estimați pe bucăți consecutive, cu combinare justificată. Regresie: autocorelații de referință pe două secvențe cu gol, schimbarea doar a distanței golului și comparație cu grilă uniformă.

L429 · `full = np.correlate(z, z, mode="full")[n - 1:]` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L429)).

### AC-32 · MEDIUM · Stabilitatea fiecărui segment indexat își pierde limita de detectabilitate

`phonolab/trajectory.py:850–854,873–890,1002–1009`, `measurable_segments`, `indexed_segment_features`. `stab=0` semnifică pantă compatibilă cu zero până la `ub=abs(d1)+2*se`. `seg{k}_stab` este exportat fără `seg{k}_ub`. Numai segmentul ales pentru rezumat păstrează limita. Al doilea segment poate avea stab=0 din cauza unui SE mare, cu același scalar ca o măsurare precisă. Limita poate fi reconstruită din d1 și d1_se, dar nu însoțește decizia în inventarul de proprietăți. Cerințe: R2/3/11. Remediere: exportați pentru fiecare segment limita și unitatea, legați folosirea stării de toleranța fizică solicitată. Regresie: două segmente compatibile cu zero dar cu limite superioare diferite, inclusiv după RESUME.

L888 · `out[base + "stab"] = item["stab"]` ([phonolab/trajectory.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/trajectory.py#L888)).

### AC-34 · MEDIUM · Valori finite conduc prin overflow la verdict statistic CONSISTENT

`phonolab/uncertainty.py:189–211`, `_verdict_each`. `w=1/se**2` cu se=1e−200 produce inf. Pentru valori (1,2) centrul devine inf/inf, iar statistica NaN. Ambele comparații sunt false și funcția returnează `CONSISTENT`, deși abaterea depășește de multe ordine SE raportat. Cerințe: R11/19/26. Remediere: rescalarea ponderilor cu cel mai mic SE pozitiv și tratarea explicită a unui centru/statistici nefinite, separând incompatibilitatea certă de lipsa măsurării. Regresie: valori (1,2), SE egale de 1e−200, valori repetate și valori finite la capetele intervalului Float64.

L204 · `w = 1.0 / se ** 2` ([phonolab/uncertainty.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/uncertainty.py#L204)).

### AC-39 · MEDIUM · Raportul numeric C poate trece cu cazuri nemăsurate sau componente pierdute

`phonolab/measure_audit.py:64–89,373–389,665–675,705–707,724–727,758,800–806`, `checks`, `write_audit`. `rows` elimină componentele negăsite înainte de limitele de eroare. Dispersia între rezoluții poate fi zero pentru o singură valoare. La crossing se verifică numai `tracks_switching_identity==0`, adevărat și când nicio traiectorie nu acoperă trecerea. Pentru `cases=['distributed_regions']` nu se produce nicio verificare și `all([])` dă True. Configurațiile cu alt set de rezoluții pot produce KeyError din cauza listei fixe `sizes`. Cerințe: R2/7/8/19/27. Remediere: contabilizați toate cazurile așteptate cu praguri de acoperire și suport minim, stări distincte pentru caz neexecutat/neaplicabil și verificări indexate după configurația efectivă. Regresie: lipsa unei componente, o singură rezoluție utilă, nicio traversare, rulare doar pentru regiuni și configurație cu rezoluții diferite.

L806 · `result["all_checks_passed"] = all(item["passed"] for item in result["checks"])` ([phonolab/measure_audit.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/measure_audit.py#L806)).

### AR-01 · MEDIUM · Comparatorul streaming poate raporta zero diferențe după pierderea unor cadre

`docs/rezultate-2.1/etapa-C5/streamdiff.py:16–29` — walk. Fragment `zip(a, b)`.

Perechile de liste se opresc la lungimea minimă. O matrice cu altă formă sare complet ramura de comparație. O valoare finită înlocuită cu NaN nu depășește toleranța. De exemplu, o traiectorie în plus numai în offline produce zero diferențe dacă prefixul coincide. Compromite diagnosticul de echivalență PAS 2, fără a stabili o diferență reală între motoare.

Remediere propusă. Comparați întâi schema, lungimile, tipurile și măștile de finitudine, apoi valorile pe suport comun.

Regresie PAS 10. Eliminați ultimul cadru, adăugați o cheie, înlocuiți o valoare finită cu NaN și modificați o componentă imaginară. Fiecare mutație trebuie localizată.

L20 · `for i, (u, v) in enumerate(zip(a, b)): yield from walk(u, v, path + f"[{i}]")` ([docs/rezultate-2.1/etapa-C5/streamdiff.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-C5/streamdiff.py#L20)).

### AR-02 · MEDIUM · Calibrarea istorică poate măsura aceeași configurație sub etichete diferite

`docs/rezultate-2.1/etapa-C5/rho_f.py:20–32,38–48 și amplitude_syn.py:12–22,34; phonolab/trajectory.py:148–169 și measurement.py:698–716` — bucla de calibrare și run. Fragment `tj.RHO_F = rho`.

Revizia curentă folosește o familie de corelații independentă de acel atribut de modul. Setarea dinamică a absolute_floor_dbfs nu intră nici ea în pragul curent. Aplicate reviziei auditate, aceste scripturi pot produce rânduri distinct etichetate pentru aceeași metodă. În plus, hash-ul Python pe un tuplu ce include șiruri face sămânța dependentă de proces. Problema privește reutilizarea scripturilor pentru R11/19/26. Rezultatele vechii revizii nu au fost rejudecate.

Remediere propusă. Fixați revizia suportată sau folosiți o configurație verificabilă. Derivați sămânța dintr-un digest stabil și înregistrați metoda efectiv utilizată.

Regresie PAS 10. Caz pereche cu aceeași sămânță între procese și două configurații realmente diferite. O opțiune fără consumator trebuie refuzată.

L21 · `tj.RHO_F = rho` ([docs/rezultate-2.1/etapa-C5/rho_f.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-C5/rho_f.py#L21)).

### AR-03 · MEDIUM · Numărătorul de acoperire folosește vârfuri în locul cadrelor

`docs/rezultate-2.1/etapa-C5/resolutions.py:17–39` — stats. Fragment `np.sum(near) / max(1, frames)`.

Datele se concatenează pe traiectorii, apoi se împart la numărul de cadre. Două vârfuri eligibile în același cadru contribuie de două ori. Pe două cadre cu două vârfuri potrivite numai în primul, valoarea este 1 în loc de 1/2. Mai mult, filtrul de ambiguitate al amestecului caută 32/128 în flags, deși la revizia auditată aceste informații sunt în cross_flags (tracking.py:94–103,1101). Rezultă o acoperire imposibil de interpretat la R7–8/19.

Remediere propusă. Calculați cardinalul cadrelor distincte și citiți canalul de calitate al reviziei folosite. Aplicați aceeași alegere în fragment.py:69–82.

Regresie PAS 10. Două traiectorii în primul din două cadre și ambiguitate numai în cross_flags. Așteptați acoperire 0,5 și numărare nenulă a ambiguității.

L37 · `out["clean_on_truth_frames_fraction"] = float(np.sum(near) / max(1, frames))` ([docs/rezultate-2.1/etapa-C5/resolutions.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-C5/resolutions.py#L37)).

### AR-05 · MEDIUM · Incertitudinea diferenței de scor tratează formulele din același corpus ca replici independente

`docs/rezultate-2.1/remediere-2.6.1/paired.py:3–9` — agregarea perechilor. Fragment `d.std(ddof=1)/np.sqrt(len(d))`.

Fiecare formulă dintr-o sămânță este evaluată pe aceleași observații. Duplicarea formulelor păstrează media, dar reduce SE către zero fără noi date independente. Rezultatul este auxiliar, afectează interpretarea comparativă și principiul R21.

Remediere propusă. Construiți contrastul pe unitatea independentă, păstrați asocierea și numărul efectiv de replici. Raportați separat dispersia între formule.

Regresie PAS 10. Duplicați fiecare formulă de zece ori pe aceleași trei semințe. SE pentru același contrast trebuie să rămână invariantă.

L9 · `print(f"{b} - {a} TEST {key:20s} mean {d.mean():+.4f}  sd {d.std(ddof=1):.4f}  se {d.std(ddof=1)/np.sqrt(len(d)):.4f}  better {np.sum(d>0)}/{len(d)} worse {np.sum(d<0)}")` ([docs/rezultate-2.1/remediere-2.6.1/paired.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/remediere-2.6.1/paired.py#L9)).

### AR-06 · MEDIUM · Lansatoarele de comparație pot termina cu succes după un eșec

`docs/rezultate-2.1/etapa-4/research_time.sh:3–13, etapa-6/run.sh:3–15 și etapa-3/checkpoint_compat.py:14–31` — corp shell și run. Fragment `echo ... ; except Exception as e: out = ...`.

În ambele scripturi shell, ultima comandă tipărește durata indiferent de codul de ieșire al cercetării. La reluare între versiuni, excepția devine text JSON și nu se verifică nici egalitatea pierderilor, nici codul procesului. Un import eșuat urmat de calculul reușit al timpului poate trece drept comparație încheiată. R16/19/34.

Remediere propusă. Păstrați codul procesului măsurat și validați explicit rezultatul reluării potrivit contractului de compatibilitate testat.

Regresie PAS 10. Simulați program absent, reluare incompatibilă și diferență între pierderi. Fiecare trebuie să apară distinct și să nu poată fi numărat ca reușită.

L13 · `echo "$(echo "$(date +%s.%N) - $s" | bc)"` ([docs/rezultate-2.1/etapa-4/research_time.sh](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-4/research_time.sh#L13)).

### AR-07 · MEDIUM · Lansatoarele istorice cu multiprocessing nu sunt protejate pentru spawn

`docs/rezultate-2.1/etapa-D4/run_events_d4.py:5–12, etapa-D/run_events.py:5–10, etapa-C2/run_ctx.py:5–10 și etapa-C3/run_ctx.py:5–10; phonolab/stage_d.py:402–405` — corp principal al scripturilor. Fragment `ev = collect_events(... workers=...)`.

Pe Windows, cu mai multe sarcini, workerul importă scriptul principal și încearcă să creeze alt pool înainte de terminarea inițializării. run_events_d4 mai importă necondiționat resource pe Windows după salvare. Afectează reproducerea și portabilitatea acestor comenzi istorice.

Remediere propusă. Separați intrarea scripturilor într-o funcție apelată sub protecția __main__ și condiționați raportarea memoriei de platformă.

Regresie PAS 10. Pe Windows spawn, două surse sintetice și doi workeri trebuie să scrie un singur rezultat, cu ieșire 0 inclusiv fără resource.

L7 · `ev = collect_events(c, sys.argv[3], splits=("train",), workers=int(sys.argv[5]), max_sources=int(sys.argv[6]) if len(sys.argv) > 6 else None,` ([docs/rezultate-2.1/etapa-D4/run_events_d4.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-D4/run_events_d4.py#L7)).

### AR-09 · MEDIUM · Comparația de tabele poate asocia rânduri după o cheie neinjectivă

`docs/rezultate-2.1/etapa-C2/analyze_c2.py:16–25, analyze_c2b.py:9–11 și etapa-C3/analyze_c3.py:33–41` — construirea old_index. Fragment `old_index = {m['file']: i ...}`.

Dacă două segmente folosesc același nume de fișier în aceeași partiție, ultimul index îl înlocuiește pe primul. Ambele rânduri noi se compară cu același rând vechi. Când nu există niciun rând comun, all(...) din raportul C3 poate și declara metadatele identice prin adevăr vid. Impact limitat la comparațiile de revizie, R16/20/27.

Remediere propusă. Potriviți univoc identificatorul segmentului, intervalul și identitatea PCM. Separați lipsa suprapunerii de egalitate.

Regresie PAS 10. Două intervale diferite cu același nume de fișier și două tabele disjuncte. Niciun rând vechi nu trebuie reutilizat implicit.

L17 · `old_index = {m["file"]: i for i, m in enumerate(old_meta) if m["split"] == "train"}` ([docs/rezultate-2.1/etapa-C2/analyze_c2.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-C2/analyze_c2.py#L17)).

### DSR-14 · MEDIUM · Inventarele declară acoperire eronată

`phonolab/grammar.py:307–317,321–342,654–668`, `inventory/lazy_coverage`; `stage_d.py:2493–2499,2680–2693,2701–2707,1855–1859,1927–1931`. Inventarul testează existența SE în `pool=set(names)`, dar apelantul separă numele eligibile de coloanele auxiliare SE. O diferență între frecvențe poate avea SE complet disponibilă și apărea fără propagare. De asemenea, `families_completely_evaluated = set(generated)-set(next_position)` folosește numai pozițiile listei eager; o familie lazy cu cursor 1 și multe alte perechi apare completă. `lazy_coverage` omite interacțiunile și atribuie accesibilitatea la nivel de nume de proprietate pe toate scope-urile. R10/11/33. Inventariați suportul real din coloane și cereți epuizarea fiecărei frontiere specifice. Regresie: buget lazy 1 din 3, SE auxiliară încărcată, două scope-uri cu disponibilitate diferită.

L316 · `propagated = all(se_name(i)[0] in pool for i in r["inputs"])` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L316)).

### DSR-15 · MEDIUM · Diagnosticele de discovery includ rândurile held-out

`phonolab/grammar.py:548–560,1063–1067,1095–1114,1179–1185`, `evaluate/stability`; `cancellation.py:219–238,363–369`; `stage_d.py:1863–1866`. Se comprimă motivele de refuz în `extra["reasons"]` înainte de aplicarea măștii. `stability` filtrează valorile, dar raportează aceleași contoare globale în discovery și held-out. Numitorul singular într-un singur rând held-out mărește deja contorul publicat ca rezultat de discovery. Afectează interpretarea diagnosticelor și separarea informațiilor, fără dovadă că acest contor modifică selecția automată. R15/27/31. Păstrați măștile motivelor până la raportarea pe partiție. Regresie: variați numai valorile held-out, apoi verificați invariabilitatea tuturor diagnosticelor discovery.

L1112 · `reasons["DENOMINATOR_NOT_DISTINGUISHABLE_FROM_ZERO"] += int(singular.sum())` ([phonolab/grammar.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/grammar.py#L1112)).

### DSR-16 · MEDIUM · Testele fonemelor rare sunt corectate în două familii

`phonolab/rare.py:29,232–250`, `select_candidates`; `stage_d.py:1394–1403,1541–1549,1569–1577`. Contractul descrie BH peste toate testele unei etichete. Codul corectează separat proprietățile și relațiile, apoi raportează reuniunea candidaților. Pentru o etichetă cu un test de proprietate p=0,03125 și un test de relație p=1, primul trece separat, dar nu la BH comun cu pragul 0,05. Cele două p-uri sunt realizabile prin testul de semne. Rezultatul este exploratoriu, însă selecția pentru replicare diferă. R13/31/33. Construiți familia explicită pe etichetă înainte de selecția și replicarea candidaților. Regresie: cazurile cu sens opus și cele două valori de mai sus.

L1541 · `chosen = select_candidates(items)` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L1541)).

### DSR-27 · MEDIUM · Bugetul de grupuri al altei colecții poate modifica o analiză

`phonolab/stage_d.py:361–370,415–419,440–445`; `events.py:1969–2006`, `GroupLedger.plan/begin/finish`. Starea operației este indexată prin `(FEATURES_REVISION,"completed")` în aceeași bază. După o colecție A cu țintă 1000, un corpus B fără niciun segment comun care cere 10 începe la 1000. Descriptorii obținuți, costul și spațiul de cercetare pentru B depind de ce a rulat înainte pe un alt corpus. Cache-ul de valori pe chei acustice poate fi partajat în siguranță; istoria bugetară globală nu are aceeași identitate. R16/33. Separați cererile/țintele prin identitatea colecției și permiteți reutilizarea valorilor individuale. Regresie: două corpusuri fără PCM comun, cu baze partajate vs separate și bugete 1000, apoi 10.

L1992 · `pending, completed = self._op("pending"), self._op("completed")` ([phonolab/events.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/events.py#L1992)).

### DSR-30 · MEDIUM · Modul de vorbitor confirmat pierde aliasuri deja asociate unui cont

`phonolab/dataset.py:629–632,649–659`, `_assign_splits`; `context.py:327–333`; `stage_d.py:81,549–556`, `design_for`. Dacă două înregistrări folosesc același alias local și numai prima declară `source_client_id`, B unește aliasul și scrie ambelor `speaker=canonical, speaker_unit="client_id"`. La a doua, câmpul direct al contului rămâne gol. D acceptă tipuri `confirmed/person/contributor/client`, însă nu acceptă valoarea reală de tip `client_id`. Rezultă pierderea înregistrării secundare a aceleiași persoane, inclusiv a contrastului între înregistrări. Această situație este distinctă de identitatea unei persoane doar declarate. R12/15/27. Transmiteți identitatea canonică și tipul din aceeași reprezentare, după verificarea lipsei conflictelor de alias. Regresie: două înregistrări, un alias, un singur cont atribuit fără contradictoriu și control cu aliasuri contradictorii.

L553 · `ids.append(client or (item.get("speaker_unit", "") if kind in CONFIRMED_KINDS else ""))` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L553)).

### DSR-31 · MEDIUM · Buget negativ interpretat prin indexare Python și plan fără progres

`phonolab/cli.py:419–435,448–453`, `stage_d.py:1037–1063,1504–1525,2574–2580,2593–2598`, `relation_schedule/analyze`. Cu `--bootstrap-budget -1`, `ranked[:-1]` analizează aproape toate proprietățile. Cu explorare în afara [0,1] sau NaN, programarea este distorsionată ori conversia în int eșuează. API-ul public de anulare folosește `block=schedule_block or budget` la 1674; pentru buget 0 fără bloc explicit și listă nevidă, while nu extrage nimic și nu termină. CLI-ul normal D transmite un bloc pozitiv, deci acest ultim efect e limitat la apelul direct. R16/33. Validați bugetele nenegative și fracțiile finite în API și CLI, definiți separat blocul de planificare, acceptați explicit bugetul zero ca zero muncă pentru acea familie. Regresie: −1, 0, 1, NaN, fracție peste 1, atât API cât și CLI.

L2576 · `deep = ranked[:bootstrap_budget]` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L2576)).

### DSR-33 · MEDIUM · Verificarea strictă a partiției în API vine după citire sau procesare

`phonolab/stage_d.py:335–347,351–356,371–392,2450–2452`; `context.py:135–139,334–342`. `collect_events` verifică argumentul `splits`, dar filtrează o sursă numai pe `items[0].split`; `dataset_identity` folosește aceeași regulă și nici nu impune TRAIN argumentului. Un ContextCorpus public construit cu două segmente TRAIN/TEST ale aceleiași surse poate măsura și persista ambele în cache înainte ca analiza ulterioară să refuze metadata mixtă. În CLI, încărcătorul normal detectează sursele cu partiții mixte; prin acel traseu contraexemplul este oprit. R15/31. Validați toate metadatele și partiția fiecărui segment înainte de accesul la PCM și de orice scriere, inclusiv în interfața publică de identitate D. Regresie: corpus construit în memorie cu ambele permutări ale segmentelor, colectarea și identitatea refuză înainte de citirea sursei.

În CLI, inclusiv cu partiții intern coerente, `cli.py:879` apelează `load_context(args.dataset)`. Încărcătorul decodează WAV-urile prin `dataset.py:582–600`, iar `context.py:261,280–318` citește surse și caută segmente prin potrivire de eșantioane înainte de filtrul TRAIN de la `stage_d.py:371`. Un WAV TEST deteriorat poate opri D înainte de colectarea unui singur segment TRAIN. Citirea și verificarea localizării sunt demonstrabile. Acest traseu singur nu demonstrează folosirea scorurilor VALIDATION/TEST la selecție. Regresie CLI separată pe manifest sintetic cu deschiderea fișierului TEST interzisă și omolog TRAIN valid.

L371 · `grouped = {name: items for name, items in corpus.by_source().items() if items[0].split in set(splits)}` ([phonolab/stage_d.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d.py#L371)).

### EN-01 · MEDIUM · `doctor` termină cu succes la verificări numerice eșuate

În `phonolab/doctor.py:499–505`, `run` calculează verdictul. În `phonolab/cli.py:711–719,958–964`, `main` afișează `result["passed"]`, apoi `return 0`. De exemplu, o comparație GPU/CPU eșuată dar prinsă de diagnosticul intern dă `"passed":false` și exit 0. Un apelant care verifică codul de ieșire continuă cu un backend neverificat. Cerință de diagnostic hardware și precizie, transversală A–D. Remediere: cod nenul pentru eșec demonstrat și statut explicit pentru probe omise. Regresie: simularea unei probe numerice eșuate, verificarea JSON și a exit code.

L964 · `return 0` ([phonolab/cli.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/cli.py#L964)).

### EN-02 · MEDIUM · Doi selectori fizici distincți suprascriu același terminal

`phonolab/features.py:99–103`, `FeatureSpec.name`, folosește `f"hz{self.hz:g}"` (șase cifre semnificative). `phonolab/config.py:180–187`, `ResearchConfig.domain_inputs`, stochează terminalele în `sources[source.name] = source`. Pentru o FFT cu pasul 1 Hz, 1000.4999 Hz și 1000.5001 Hz aleg binuri diferite dar ambele nume sunt `hz1000.5`. Ultimul selector elimină primul înainte de enumerare și identificarea în jurnal. Cerință domeniu fizic și căutare exhaustivă a motorului AST. Remediere: codare float injectivă și versiune a identității în jurnale. Regresie: ambii selectori în ambele ordine, verificare binuri/identități/reluare.

L101 · `coordinate = f"hz{self.hz:g}" if self.hz is not None else f"b{self.bin}" if self.bin is not None else "all"` ([phonolab/features.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/features.py#L101)).

### EN-05 · MEDIUM · Corpusul sintetic admis poate avea partiția TEST goală

`phonolab/benchcorpus.py:42–48,133–137`, `CorpusSpec.__post_init__/generate`. Pentru trei vorbitori și fracțiile implicite, `round(3*.6)=2` și `max(1,round(3*.2))=1`; niciun rang pentru TEST. Verificarea acceptă explicit trei vorbitori. Cerință: benchmark cu trei partiții disjuncte utilizabile. Remediere: alocare cu cel puțin o unitate per partiție și validare a fracțiilor. Regresie: 3, 4, 5 vorbitori și fracții extreme; toate partițiile au suport și rămân disjuncte.

L137 · `splits[int(index)] = "train" if rank < train_count else "val" if rank < train_count + val_count else "test"` ([phonolab/benchcorpus.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/benchcorpus.py#L137)).

### EN-07 · MEDIUM · Derivata determinantului este refuzată în puncte unde există

`phonolab/ast.py:685–687`, `_tangent`, folosește `det(A)*trace(solve(A,dA))`. Formula cere inversabilitate, dar determinantul este polinomial și derivabil pe toate matricile pătrate. Pentru A(p)=diag(p,1) la p=0, derivata este 1 și solve eșuează. Cerință: diferențiere corectă și tratarea singularităților în motorul clasic. Remediere: formulă prin cofactori inclusiv pentru rang n−1 sau fallback controlat. Regresie: rang n, n−1, n−2 cu direcții analitice și valori apropiate de singularitate.

L687 · `return result * xp.trace(xp.linalg.solve(a, da), axis1=-2, axis2=-1)` ([phonolab/ast.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/ast.py#L687)).

### EN-11 · MEDIUM · Fidelitatea cu praguri calibrate este calculată cu 0,5

`phonolab/distill.py:112–118,164–183`, `DistillationResult.fidelity/_fidelity`. Pragurile primite sunt validate, dar expresia finală este `(student>=0.5)==(teacher>=0.5)`. Un scor elev 0,7 și profesor 0,9 par echivalente la un prag de decizie real 0,8. Impact: raportul de fidelitate supraestimează acordul deciziilor. Cerință: propagarea coeficienților calibrării la exportul și evaluarea elevului. Remediere: folosiți vectorul `thresholds` în ambele comparații și transmiteți pragurile profesorului acolo unde acesta este disponibil. Regresie: praguri eterogene per clasă și acord diferit față de convenția 0,5.

L183 · `"threshold_labelset_agreement": float(weights @ np.all((student >= 0.5) == (teacher >= 0.5), axis=1)),` ([phonolab/distill.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/distill.py#L183)).

### EN-14 · MEDIUM · Ponderea `worst_pair` dispare în pasul de ajustare a coeficienților AST

`phonolab/optimize.py:465–520,1063–1088,1123–1130`, `classifier_objective` și `fit_formula_parameters.objective_on_logits`. Clasificatorul folosește pierderea `_worst_pair` dacă ponderea este pozitivă. Obiectivul parametrilor AST copiază ponderile, folosește clasificare/separare/stabilitate, apoi returnează fără termenul perechii slabe. Cu același clasificator fix și aceeași relație parametrizată, schimbarea doar a acestei ponderi nu afectează direct obiectivul/gradientul pasului AST. Cerință: propagarea opțiunilor obiectivului de optimizare clasică. Remediere: aceeași implementare a pierderii pe logits și a regulii lanțului. Regresie: 3 clase, pereche slabă unică, compararea valorii și a derivatei analitice cu diferențe finite ale obiectivului complet.

L1088 · `return loss, gradient` ([phonolab/optimize.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/optimize.py#L1088)).

### EN-19 · MEDIUM · Normalizarea pe masa lotului schimbă obiectivul statistic

`phonolab/end_to_end.py:1460–1476`, `_Engine.terms`, folosește `scale = 1.0 / mass` și înmulțește suma lotului cu acest factor deși comentariul afirmă că estimatorul este nedeplasat. Două loturi parcurse uniform, cu mase 0,9 și 0,1 și aceleași proporții de clasă, dar pierderi medii 1 și 0, dau în medie 0,5 în loc de 0,9. La înregistrări de durate sau ponderi diferite, gradientul mediu poate favoriza loturile cu masă mică. Cerință de respectare a ponderilor pe înregistrare/vorbitor. Remediere prin probabilități de includere pentru termenii aditivi și precizarea tratamentului termenilor neliniari. Regresie prin enumerarea exactă a două loturi ponderate și compararea cu gradientul global.

L1468 · `scale = 1.0 / mass` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1468)).

### EN-20 · MEDIUM · Monitorul pe vorbitori rezervați intră în referința spectrală

`phonolab/end_to_end.py:1243–1269,1319–1331`, `_Engine.__init__`, separă `train_rows` și `monitor_rows`, apoi calculează `references[name]=median(peak[peak>0])` din `selected`, care include monitorul. Referința intră în transformarea legii (`1102–1108`). Dacă se amplifică doar înregistrările vorbitorului rezervat astfel încât mediana comună să treacă la altă valoare, se schimbă transformarea aplicată celorlalți. Afectează independența monitorului intern în modul explicit `speaker_holdout`. Remediere prin estimarea tuturor statisticilor de ajustare exclusiv din `train_rows`. Regresie cu amplificarea numai a înregistrărilor rezervate și verificarea referințelor și a primei actualizări la LR fix.

L1324 · `probe_rows = selected if len(selected) <= 8192 else np.sort(` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1324)).

### EN-21 · MEDIUM · Bugetul adaptiv poate depăși plafonul solicitat

`phonolab/end_to_end.py:2442–2448`, `_plan`, folosește `maximum=max(minimum,min(config.max_steps,...))`. La 1.100 loturi/epocă, minimum două epoci și `max_steps=2000`, planul cere 2.200 actualizări deși documentul optimizatorului, liniile 171–174, definește plafonul 2.000. Impact asupra timpului și contabilizării bugetului. Remediere prin refuzarea explicită a opțiunilor incompatibile sau limitarea bugetului cu raportarea porții imposibile. Regresie cu limita exactă și prima valoare imediat deasupra ei.

L2446 · `maximum = max(minimum, min(config.max_steps, max(math.ceil(config.max_epochs * per_epoch), 4 * config.min_steps)))` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L2446)).

### EN-22 · MEDIUM · Sonda colectivă Float32 poate masca o formulă instabilă

`phonolab/end_to_end.py:2282–2317,2320–2326,2976–3005`, `_precision_probe/_prepare_rest/_finish`. Criteriul compară maximul erorilor tuturor membrilor cu toleranța înmulțită cu maximul scărilor tuturor membrilor. Cu scări 1 și 10⁴ și erori 0,01 și 0, primul ar pica singur la 10⁻⁴, dar grupul trece. Recontrolul final pe membru poate modifica precizia evaluării după ce actualizările au avut deja loc. Cerință de fidelitate Float32/64 și independență față de împachetarea formulelor. Remediere prin verificare pe membru și apoi conjuncția verdictelor ori selecție separată. Regresie cu aceleași două formule evaluate separat și împreună.

L2313 · `accepted = bool(finite and feature_error <= tolerance * feature_scale and logit_error <= tolerance * logit_scale)` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L2313)).

### EN-24 · MEDIUM · Reducerea micro-lotului după OOM poate păstra întreaga înregistrare

`phonolab/end_to_end.py:1550–1564,1589–1607,2852–2869`, `_Engine.chunks/batch_objective`, `_update`. Condiția `len(current)>=size and record!=last` nu taie un grup de 400 de rânduri consecutive din aceeași înregistrare nici pentru `size=1`. Reîncercarea după OOM înjumătățește numărul declarat până la 1 și ridică eroarea, deși ar încăpea micro-loturi reale mai mici. Afectează procesarea în memorie limitată pe CPU/GPU. Remediere prin împărțirea calculului trăsăturilor în interiorul unei înregistrări cu păstrarea ordinii, perechilor temporale și obiectivului global. Regresie cu o singură înregistrare lungă, plafon sintetic de memorie și egalitate față de calculul de referință.

L1557 · `if len(current) >= size and record != last:` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1557)).

### EN-25 · MEDIUM · Comparația optimizatoarelor numără ca actualizare trecerea dintre epoci

`phonolab/end_to_end.py:2660–2681`, `_train`, execută `continue` la sfârșitul epocii în interiorul `for trial_step in range(budget)`, apoi înscrie `"steps":budget`. La o singură mini-partiție pe epocă, bugetul 4 produce două actualizări. Programarea LR folosește de asemenea indexul ce include iterațiile goale. Se compară rezultate la un buget diferit de cel declarat. Remediere prin contorizarea exclusivă a apelurilor reușite la `_update`. Regresie pentru unul și două loturi pe epocă cu număr exact de actualizări egal cu bugetul.

L2674 · `continue` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L2674)).

### EN-26 · MEDIUM · Verificarea unui PCM rezident pe CUDA încearcă o conversie NumPy implicită

`phonolab/research.py:417–420,440–444`, `_joint_models`, permite `direct_pcm=True` cu surse CuPy rezidente. `phonolab/end_to_end.py:2195–2209`, `_prepare`, citește tipul prin `np.asarray(engine.raw[name]).dtype`. Pentru un tablou CuPy real, conversia implicită la NumPy ridică TypeError. Fluxul se oprește chiar când spectrul și PCM coincid. Cerință de compatibilitate CUDA și RFFT direct pentru modurile oferite. Remediere prin citirea directă a atributului `dtype`, comun back-end-urilor. Regresie cu referință CuPy rezidentă și cadre PCM explicite, fără transfer implicit pe gazdă.

L2207 · `tolerance = 4e-6 if np.asarray(engine.raw[name]).dtype == np.complex64 else 2e-10` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L2207)).

### EN-27 · MEDIUM · L-BFGS ignoră rata configurată, programarea și reducerea după restart

`phonolab/end_to_end.py:1652–1670,2832–2845`, `_optimizer/_restart/_update`. Pentru L-BFGS se aplatizează grupurile și se trece `lr=1.0`. Ulterior se modifică numai grupurile cu `base_lr`, atribut absent în noul grup L-BFGS. Rapoartele de sondă și restart pot prezenta o rată aleasă distinctă, deși pasul inițial al căutării liniare este identic. Configurațiile 0,01 și 0,5 generează același obiect optimizator. Cerință de propagare și raportare fidelă a opțiunilor. Remediere prin aplicarea ratei suportate sau refuzarea opțiunilor neaplicabile și raportarea regulii interne a căutării liniare. Regresie prin inspecția grupului înainte și după restart și verificarea parametrilor efectivi ai comparației.

L1670 · `lr=1.0, max_iter=4, history_size=10, line_search_fn="strong_wolfe")` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L1670)).

### EN-29 · MEDIUM · O eroare târzie în `push` consumă în tăcere prefixul blocului

`phonolab/recognize.py:522–575`, `StreamingRecognizer.push`, verifică finitudinea în bucla internă. Dacă primul sub-bloc e valid și al doilea conține NaN, `_next_anchor`, `_samples`, `_tail` și contoarele primului sunt deja avansate. Lista locală de decizii dispare odată cu excepția. Apelantul corectează NaN și reîncearcă blocul inițial, ceea ce dublează prefixul și schimbă momentele deciziilor. Cerință de consistență a fluxului la excepție. Remediere prin validarea integrală a intrării înainte de mutație și fie rollback pentru alte eșecuri parțiale, fie un contract care returnează exact prefixul consumat. Regresie cu bloc intern de 2 cadre, patru mostre și un NaN în a treia.

L570 · `self._samples = end` ([phonolab/recognize.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/recognize.py#L570)).

### EN-31 · MEDIUM · Diferențele de domeniu Float32/64 nu intră în verdictul de abatere numerică

`phonolab/research.py:1403–1417,1421–1434`, `independent_test`, reduce eroarea la `max(array[np.isfinite(array)])`, apoi transmite doar acest maxim la `_classification`. `validation.py:1027–1032`, `classify`, verifică `measured<=bound`. Cu o fereastră identică la ambele precizii și una validă doar în Float64, `drift=0` și `max_numeric_error=0` trece. Incompatibilitatea de domeniu este numărată separat în JSON, fără a limita certificarea numerică atunci când aceasta este cerută. Evaluarea finală de producție este declarată Float64. Remediere prin criteriu explicit pentru acordul domeniilor și raportarea separată a maximului condiționat de suport comun. Regresie pe date sintetice cu suport parțial comun, fără acces la TEST.

L1413 · `errors = [float(np.max(array[np.isfinite(array)])) for array in agreement if np.isfinite(array).any()]` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L1413)).

### EN-34 · MEDIUM · Amprenta setului independent lasă coeficienții din afara blocării

`phonolab/research.py:918–921,1167–1172,1369–1377,1395–1403,1438–1444`, `_candidate/discover/independent_test`; `state.py:170–198,208–212`, `Journal.release_software_errors/best`. Semnătura este SHA al arborelui AST. `holdout_lock` include semnătura, manifestul și modul extern. Modelul ajustat și pragurile sunt amprentate abia în rezultatul ulterior. Un model neconcludent poate fi selectat explicit și apoi reevaluat prin retry sub aceeași semnătură. Dacă reajustarea schimbă coeficienții, verificarea independentă acceptă aceeași blocare, deși formula numerică s-a schimbat. Riscul privește protocolul „model fixat” și nu demonstrează acces anterior la vreo partiție. Remediere prin includerea digestului modelului serializat și a regulii calibrate în blocarea inițială. Regresie cu două reguli sintetice cu AST și manifest identice, dar coeficienți/praguri diferite.

L1395 · `expected = {"signature": candidate["signature"], "dataset": digest(manifest), "external": external}` ([phonolab/research.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/research.py#L1395)).

### INT-03 · MEDIUM · Alegerea unor valori implicite reutilizează scorurile TEST ale benchmarkului istoric

`phonolab/end_to_end.py:504–505,517–543,1530–1539`, `DEFAULT_JOINT_OBJECTIVE/_Engine.terms`; `docs/rezultate-2.1/etapa-2/classic_worst_pair.py:28–49` și `docs/ETAPA-2.md:74–106`. Comentariul executabilului justifică valoarea implicită prin scăderea acurateței TEST la 0,1. Scriptul exportă scorurile de test pentru fiecare pondere încercată. Decizia umană de păstrare a configurației a beneficiat de aceste scoruri. Ele descriu acest benchmark sintetic și nu pot servi și ca dovadă independentă pentru alegerea respectivă. Aceasta nu demonstrează acces la TEST din fluxul `stage-d`. Protocol de independență, R15/31 și validitatea documentării. Remediere: marcați proveniența selecției și rezervați un set sintetic separat, înghețat, pentru o comparație independentă viitoare. Regresie: în fluxul de alegere a ponderilor, modificarea sau indisponibilitatea setului final nu trebuie să schimbe selecția ori să împiedice finalizarea ei.

L504 · `WORST_PAIR_DEFAULT = 0.0  # measured: 0.1 lowered TEST accuracy (docs/ETAPA-2.md); enable via objective` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L504)).

### ST-02 · MEDIUM · Valoarea p exact zero pierde semnificația

`phonolab/inference.py:221–224,309–328`, `reduction_type` (D23).

`(item["residual_increase_p_value"] or 1.0)` și expresia pentru pierderea de etichetă înlocuiesc 0,0 cu 1,0. Ramura SE=0 și diferență pozitivă produce exact acest zero. Când φ nu trece și eticheta e păstrată, o inflație reziduală poate ajunge UNDECIDED.

Remediere propusă. Tratează explicit valorile lipsă și nefinite.

Regresie PAS 10. Folosește diferențe pozitive constante între replici, cu p=0, respectiv p lipsă. Rezultatele trebuie să difere.

L323 · `inflated = all((item["residual_increase_p_value"] or 1.0) <= alpha for item in raw["per_input"])` ([phonolab/inference.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/inference.py#L323)).

### ST-06 · MEDIUM · O amprentă vidă la final poate opri verificarea independenței

`phonolab/audio_fingerprint.py:54–55,92–96,114–121`, `FingerprintSet.verifiable` (B, D15/D31).

`np.add.reduceat(..., self.offsets[:-1])` primește len(codes) ca indice atunci când ultimul fișier este prea scurt, după cel puțin un fișier cu amprentă. NumPy ridică IndexError înainte de mascarea `lengths>0`. Exemplu: lungimi [100,0], indici [0,100].

Remediere propusă. Folosește diferențele sumelor prefixate la limitele segmentelor.

Regresie PAS 10. Testează [100,0], [0,100,0], [0,0] și set vid, ultimul segment scurt trebuie marcat neverificabil.

L116 · `counts = np.add.reduceat(self.strong.astype(np.int64), self.offsets[:-1]) if len(self.codes) else None` ([phonolab/audio_fingerprint.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/audio_fingerprint.py#L116)).

### ST-08 · MEDIUM · Histograma poate raporta suprapunere totală între distribuții disjuncte

`phonolab/contrasts.py:238–250,309–311,334–341`, `_histograms`, `exclusivity` (D13).

După `np.unique` și `clip(...,len(edges)-2)`, când marginile unice sunt doar [a,b] ambele mase sunt puse în singurul interval. De exemplu un set mare cu puține valori b și cuantile interioare toate a. OVL=1 în ciuda maselor pe valori diferite, afectând identificarea rivalului. O SD pozitivă în altă celulă poate face proprietatea eligibilă.

Remediere propusă. Tratează valorile discrete și masele la margini explicit, cu o estimare de suprapunere care respectă suportul.

Regresie PAS 10. Distribuții concentrate separat la două valori și grup minoritar sub procentila primei margini. Verifică individual OVL și rivalul.

L246 · `which = np.clip(np.searchsorted(edges, z, side="right") - 1, 0, max(len(edges) - 2, 0))` ([phonolab/contrasts.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/contrasts.py#L246)).

### ST-11 · MEDIUM · Ferestre cu eșantioane comune sunt numărate ca independente

`phonolab/harmonics.py:439–448,483–490,527–548,556–563`, `subinterval_table`, `_effective`, `_phase_locking` (D8/26/29).

`round(window_s / hop_s)` devine 4 pentru 17 ms / 4 ms. Două ferestre la distanța de 16 ms au 1 ms     în comun, dar cresc `n_eff` și `plv_n`. SE și testul Rayleigh folosesc acest număr ca număr de observații independente. Chiar și ferestrele disjuncte pot fi dependente fizic.

Remediere propusă. Folosește `ceil` pe lungimi efective în eșantioane și distinge lipsa suprapunerii de independența statistică.

Regresie PAS 10. Grilă de 17/4 ms și caz exact divizibil. Verifică separat indicii de cadre, SE și câte faze intră în test.

L527 · `step = max(1, int(round(window_s / hop_s)))` ([phonolab/harmonics.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/harmonics.py#L527)).

### ST-13 · MEDIUM · Auditul de calibrare poate accepta o serie fără rezultate

`phonolab/stage_d_audit.py:364–368,377–386,452–456`, `paired_rejections`, `d3_checks` (D19/21).

`count / max(valid,1)` produce rată zero pentru zero simulări valide și trece regula pentru nul. Limita binomială folosește `sims`, deși rata are ca numitor `valid`. Criteriul final pentru subestimare acceptă și `compared=0` când ambii contori sunt zero. Rezultatul sintetic poate ascunde lipsa totală de acoperire într-un scenariu.

Remediere propusă. Aplică un criteriu de suport minim și o stare nedeterminată pentru lipsa comparațiilor, calculează intervalul cu numitorul efectiv.

Regresie PAS 10. Forțează ieșire insuficientă la toate replicile unui scenariu și zero relații comparabile la perturbare. Niciun control nu trebuie să fie marcat trecut.

L368 · `return {"scenario": scenario, "sims": sims, "valid": valid, "rejections": count, "rate": count / max(valid, 1)}` ([phonolab/stage_d_audit.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/stage_d_audit.py#L368)).

### ST-19 · MEDIUM · Scalele temporale în eșantioane se pierd chiar când sunt declarate

`phonolab/corpus_links.py:485–505,525–535,647–685`, `_time_unit`, `recover_corpus_links` (B).

Cu `time_unit='samples'`, valoarea scalei este `None`; ramura care produce `segment_times` este omisă. Se caută în întreaga înregistrare. Două segmente identice la secunda 1 și 2 pot fi atribuite ambelor primei apariții chiar când indexul declarat indică secunda 2. La autodetecție, voturi egale s/ms, de pildă numai poziții zero, produc `verified_by_audio` pentru prima unitate.

Remediere propusă. Folosește rata sursei pentru fiecare rând și tratează egalitățile drept ambiguitate.

Regresie PAS 10. Înregistrări cu rate diferite și segmente repetate la timpi cunoscuți în eșantioane. Fără dovadă discriminantă, auto trebuie să rămână ambiguu.

L655 · `return {"scale": None if requested == "samples" else {"s": 1.0, "ms": 1e-3}[requested], "how": "declared",` ([phonolab/corpus_links.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/corpus_links.py#L655)).

### ST-20 · MEDIUM · Identitatea de partiție din CSV lipsește din raportul de vorbitori

`phonolab/speakers.py:325–336,392–396,492–510,546`, `link_speakers`, `_report` (B, D31).

Fluxul citește metadatele combinate pentru potrivirea segmentului, dar raportul folosește exclusiv `rows[link.file].get("split")` din TXT. Datasetul permite split în CSV (`dataset.py:562–564,597–600`). Pentru aceeași persoană cu două clipuri repartizate explicit în CSV pe train/test și rubrica absentă în TXT, raportul afirmă zero persoane în mai multe partiții.

Remediere propusă. Calculează raportul pe aceleași valori canonice și reguli de conflict precum loaderul.

Regresie PAS 10. Aceleași înregistrări cu split numai în CSV, apoi în TXT; raportul trebuie să indice conflictul în ambele situații.

L506 · `person["splits"].add(rows[link.file]["split"].casefold())` ([phonolab/speakers.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/speakers.py#L506)).

### ST-21 · MEDIUM · Raportarea fals-pozitivelor însumează aceleași decizii repetat

`phonolab/validation.py:605–612,886–906,934–936`, `evaluate`, `false_positive_count` (motorul existent de evaluare).

O decizie greșită poate figura la nivel per-record și din nou în comparația direcțională țintă–rival. Aceeași fereastră poate apărea în rezultatul global, în `per_window` și în `per_eligible_window` ale comparației. De exemplu un B prezis și ca A, cu o fereastră eligibilă, poate fi numărat de cinci ori (două erori distincte). Poarta booleană `==0` rămâne corectă, dar cardinalitatea publicată este supraestimată.

Remediere propusă. Numără identificatori unici de decizie sau returnează separat numărătorile globale și pe direcții.

Regresie PAS 10. Un fals pozitiv pe un rival contribuie o dată per granularitate. Poarta de respingere rămâne activă.

L905 · `total += int(result.get("false_positive") or 0)` ([phonolab/validation.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/validation.py#L905)).

### ST-22 · MEDIUM · Legăturile TextGrid pot altera etichete care conțin paranteze pătrate

`phonolab/corpus_links.py:91–102,121–129`, `parse_textgrid` (B).

Expresia `re.sub(r"\[\s*\d*\s*\]", " ", text)` șterge și conținutul ghilimelelor. Un interval etichetat `a[1]` este exportat `a`, schimbând asocierea cu transcrierea și eventual identificarea înregistrării.

Remediere propusă. Recunoaște indicii Praat numai în tokenurile de structură din afara șirurilor.

Regresie PAS 10. Fișier în formatul lung cu etichetele `a[1]`, `[]` și nume de tier cu cifre; verifică păstrarea literală.

L94 · `text = re.sub(r"\[\s*\d*\s*\]", " ", text)  # "item [1]:" / "intervals [3]:" indices are not values` ([phonolab/corpus_links.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/corpus_links.py#L94)).

### ST-24 · MEDIUM · Identificatorul licenței este dedus dintr-un substring

`phonolab/negatives.py:145–154,184–194`, `_license_name`, `_fsd50k` (B, importul asociat D14).

Fragmentul `licenses/by-nc` identifică și `licenses/by-nc-nd/...` ori `licenses/by-nc-sa/...` drept CC-BY-NC. Un manifest extins sau incorect poate importa material cu condiții suplimentare deși utilizatorul a acceptat doar licența fără aceste condiții. Este un defect al verificării per clip, independent de existența acestor variante în distribuția oficială.

Remediere propusă. Parsează identitatea exactă și versiunea licenței, refuză identificatorii necunoscuți.

Regresie PAS 10. Acceptă CC-BY-NC exclusiv pentru segmentul URL exact. Verifică explicit NC-ND și NC-SA.

L152 · `if fragment in lowered:` ([phonolab/negatives.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/negatives.py#L152)).

### ST-25 · MEDIUM · Un coeficient neinformativ poate produce p semnificativ pentru o medie armonică lipsă

`phonolab/harmonics.py:237–249,266–284`, `harmonic_analysis` (D27/29).

Dacă nulul conține scoruri valide, dar niciun segment observat nu are un `k` cu minimum 20 scoruri nule și un scor propriu finit, `observed_mean=NaN`. Comparația `nm >= observed_mean` este falsă peste tot, deci la 20 runde finite `p_rounds=1/21`, deși numărul de segmente observate testabile este zero. Exemplu constructibil: 30 segmente cu două componente și multe segmente cu configurații insuficient informative în datele proprii; redistribuția frecvențelor și a SE dă candidați informativi în permutări.

Remediere propusă. Cere statistică observată finită și comparabilă ca populație și număr de componente cu nulul.

Regresie PAS 10. Grupează SE astfel încât nicio configurație observată să nu decidă, dar permutările să permită asemenea configurații. Verifică p lipsă și `INSUFFICIENT` pentru testul agregat.

L284 · `"p_rounds": float((np.sum(nm >= observed_mean) + 1) / (len(nm) + 1)) if len(nm) else None}` ([phonolab/harmonics.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/harmonics.py#L284)).

### ST-26 · MEDIUM · Raportarea suprapunerii de conținut compară întreaga aliniere

`phonolab/audio_fingerprint.py:168–180`, `FingerprintIndex._verify` → `phonolab/dataset_audit.py:386–401,424–435` (B, D15/31).

BER este media tuturor cadrelor puternice de la offsetul candidat. Două semnale cu aceeași secundă de voce la început și nouă secunde diferite au ~0,45 BER pe ansamblu, deși suprapunerea locală de 1 s poate avea BER 0 și depășește pragul de 0,08 s. Detecția conversiilor și decupajelor funcționează numai dacă restul alinierii nu diluează suficient porțiunea comună.

Remediere propusă. Verifică intervalele contigue locale de lungime minimă și raportează coordonatele lor, cu control asupra alarmelor întâmplătoare.

Regresie PAS 10. Alinieri cu segmente comune numai intern, cu margini necorelate. Indicatorii de independență trebuie să raporteze suprapunerea.

L180 · `"overlap_seconds": (frames * HOP + FRAME) / RATE, "ber": float(errors.sum()) / (32.0 * frames)}` ([phonolab/audio_fingerprint.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/audio_fingerprint.py#L180)).

### ST-28 · MEDIUM · Calea complementară pierde judecățile acustice held-out la export

`phonolab/stage_d.py:2785–2800`, `analyze`; `phonolab/contrasts.py:592–597,639–653,665–666`, `paths` (R24, PAS 8 §7–8, `docs/STADIU-CERINTE-34.md:205`).

`property_acoustics` produce rezultate pentru ambele partiții ale fiecărui pas al acoperirii. `step["acoustic_discovery"] = acoustic_of(..., "discovery")` este singurul transfer acustic în pașii COMPLEMENTARY. `checks.verdicts` iterează doar peste NATIVE_STABILITY și CANCELLATION. Un pas cu măsurare precisă la descoperire și nedeterminată la reevaluare afișează numai judecata favorabilă în această cale. Detaliile pot fi recuperate prin corelare cu tabelul separat `path_acoustics`. Statistica și independența există la alte niveluri ale raportului.

Remediere propusă. Adaugă rezultatul acustic held-out, starea statistică a reproducerii și independența la fiecare pas. Distinge verdictul ansamblului de verdictul perechilor atribuite fiecărui pas și include a treia cale în rezumatele declarate pentru R24.

Regresie PAS 10. Construiește o acoperire cu un pas acustic măsurabil exclusiv pe discovery și un al doilea pas măsurabil pe ambele partiții. Verifică exportul complet pe pas și coerența cu `path_acoustics`, `verify_cover` și `checks.verdicts`.

L643 · `step["acoustic_discovery"] = acoustic_of(step["feature"], "discovery")` ([phonolab/contrasts.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/contrasts.py#L643)).

### TS-01 · MEDIUM · Două probe D5 cer rezultate incompatibile cu contractul D11

`tests/test_stage_d5.py:242–268,285–304`, funcțiile `_table`, `test_aggregated_table_is_reused_only_with_verified_provenance`, `test_inputs_on_shared_samples_carry_their_correlation`. Tabela de probă conține `segment_id`, dar niciun `label`. Verificatorul cere `label` în `ROW_KEYS` și incrementează `missing_keys` înaintea comparațiilor (`phonolab/context.py:623,675–677,700–706`). Aserțiunea pentru `VERIFIED` obține `MISSING_KEYS`. Chiar cu etichetă, producătorul și verificarea cache-ului lipsesc, deci verdictul ar fi cel mult presupus compatibil. A doua probă transmite un dicționar fără atributul `window`: `input_correlation` întoarce vectorul de unu (`phonolab/grammar.py:742–743,909–914`), în timp ce aserțiunea cere `rho[2] < 1e-3`. Sunt contradicții deductibile chiar fără rulare. Afectează demonstrabilitatea R19, R26, R31. Remediere și regresie: cazuri pozitive cu etichete și proveniență autentică, obiect Columns cu fereastra cunoscută; cazuri negative separate pentru orice cheie absentă și fereastră necunoscută, verificând explicit verdictul și limita conservatoare.

L268 · `assert verify_provenance(table, segments)["status"] == "VERIFIED"` ([tests/test_stage_d5.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/tests/test_stage_d5.py#L268)).

### TS-03 · MEDIUM · Probe C cer pragul și interfața dinaintea schimbării de format

În `tests/test_stage_c_context.py:32–41`, `MeasureConfig(**relaxed)` trebuie să ridice ValueError, însă cheile `interference_tolerance` și `absolute_floor_dbfs` nu există în constructorul dataclass (`phonolab/measurement.py:379–423`). Pe ele se ridică TypeError. `tests/test_stage_c3.py:426–437` impune revizia literală C6, iar `phonolab/surfaces.py:64` definește C7. `tests/test_stage_c2.py`, în `test_region_floor_is_compared_in_raw_power_units`, citește `resolution.absolute_floor`; implementarea oferă plafoanele per cadru (`measurement.py:699–741`). În `tests/test_stage_c.py::test_near_zero_amplitude` și în comanda de audit `phonolab/measure_audit.py:302–317,713–716`, verdictul obligă la zero puncte curate la −120 dBFS pentru un ton Float64 generat direct. Amplitudinea singură nu justifică acest verdict cu prag adaptiv. Consecință: regressii false în verificarea R8/R19 și a pașilor C1/C9. Remediere: păstrarea invalidărilor pentru API vechi, dar verificarea parametrilor reali (inclusiv direcția lui alpha), a plafoanelor în unități de putere corespunzătoare și a efectului de schimbare a reviziei asupra cheilor. Regresie: ton scalat la mai multe amplitudini pe Float32/64 și pe PCM16/24, cu SNR și cuantizare controlate; verificarea stării și a recuperării frecvenței în domeniul măsurabil.

L436 · `assert surfaces.SURFACES_REVISION == "C6"` ([tests/test_stage_c3.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/tests/test_stage_c3.py#L436)).

### TS-04 · MEDIUM · Probele de amestec și întrerupere pot trece după pierderea informației

`tests/test_stage_c5.py:136–155`, `test_simultaneous_components_are_detected_where_a_longer_window_resolves_them` și `test_physical_limit_a_window_that_does_not_resolve_says_nothing`: dacă extractorul pierde toate punctele scurte ale amestecului, ambele limite procentuale sunt `0 >= 0`. La `tests/test_stage_d4.py:148–155`, `max(v[1] for v in gaps.values()) >= 0.0` admite zero pentru întreruperea injectată de 40 ms; o acoperire egală cu unu este de asemenea acceptată. Fiecare probă poate rata exact pierderea pe care pretinde s-o identifice (C UNRESOLVED, R2/R7/R19). Testele învecinate cu alte semnale nu validează implicit toți parametrii acestor cazuri. Remediere și regresie: impunerea unui număr minim de cadre eligibile, a unei acoperiri minime pe fiecare amestec și a identificării întreruperii în vecinătatea intervalului cu semnal suprimat, cu toleranțe deduse din fereastră/hop. Control advers: dispariția tuturor punctelor sau raportarea valorii zero trebuie să invalideze proba.

L142 · `assert flagged >= 0.9 * counts["points"], (name, counts)` ([tests/test_stage_c5.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/tests/test_stage_c5.py#L142)).

### TS-05 · MEDIUM · Un logit mascat câștigă extrema unui rând valid

În `phonolab/end_to_end.py:670–687,1477–1484`, `tied_extreme` introduce `-1e4 if largest else 1e4` în celule neeligibile, apoi reduce întreg rândul. Logiturile nu sunt probabilități și pot depăși acești santineli. Pentru clasa pozitivă cu logit 20 000 și cea negativă cu 15 000, minimul pozitiv devine 10 000. Pierderea de separare corectă este zero, dar codul întoarce (5 000,75)². Gradientul minimului pozitiv este zero (santinela n-a fost selectată ca intrare validă). Defectul privește obiectivul optimizatorului existent și demonstrabilitatea R19. Oracolul de la `tests/test_gradient_audit.py:74–92` copiază aceeași constantă. Remediere: reducere cu +∞ / −∞ pe pozițiile mascate și tratarea rândurilor complet mascate după reducere. Regresie: logits de ambele semne de ordin 10⁴–10⁶, rânduri mixte și goale, egalități multiple, valoare și gradient comparate cu extragerea explicită a elementelor valide.

L682 · `fill = torch.full_like(values, -1e4 if largest else 1e4)` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L682)).

## LOW · 4 defecte

### AR-08 · LOW · Scenariile cu acoperire nulă primesc o rată numerică de respingere

`docs/rezultate-2.1/etapa-C3/sim_report_c3.py:15–23` — rate. Fragment `rej / max(tested, 1)`.

Dacă niciuna dintre replici nu produce un test utilizabil, 0/0 este raportat ca 0, iar rata F naivă se referă la toate încercările. Citirea valorii numerice fără numitor poate sugera calibrare în condițiile în care estimatorul nu decide. R19/27.

Remediere propusă. Exportați o valoare absentă și motivul pentru numitor zero. Mențineți numărul de încercări și de estimări admisibile.

Regresie PAS 10. Un generator care produce exclusiv rezultate insuficiente trebuie să dea rată nedefinită și tested=0.

L23 · `return {"trials": trials, "tested": tested, "rejections": rej, "rate": rej / max(tested, 1), "naive_F_rate": naive / trials}` ([docs/rezultate-2.1/etapa-C3/sim_report_c3.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/rezultate-2.1/etapa-C3/sim_report_c3.py#L23)).

### EN-04 · LOW · A doua implementare a recurenței este inaccesibilă

`phonolab/incremental.py:278–326`, `incremental_run`, conține `return output, report` urmat imediat de al doilea calcul al magnitudinii și de 48 de linii ale vechii recurențe. Nicio intrare nu ajunge în aceste linii; contractul apelului vechi la `_block_spectra` a și rămas incompatibil. Impact de întreținere, fără efect direct asupra spectrelor produse. Cerință de trasabilitate a reconstrucției FFT. Remediere: eliminarea copiei moarte; regresie: comparație cu FFT directă pe blocuri complete și ultimul bloc scurt, inclusiv fallback.

L278 · `return output, report` ([phonolab/incremental.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/incremental.py#L278)).

### INT-04 · LOW · Maximul neted nu garantează că fiecare pereche se îmbunătățește

`docs/REMEDIERE-2.6.1.md:59–66` și `phonolab/end_to_end.py:508–514,1530–1535`, `smooth_worst`. Raportul afirmă că pierderea unei perechi nu mai poate fi compensată. Pentru T=1, penalitățile (1,1) dau exact 1. Dacă penalitățile devin [0, 1.1], criteriul scade la log((1+exp(1.1))/2) ≈ 0,694 < 1. Perechea cea mai slabă s-a degradat. Eroarea este garanția documentară despre obiectivul auxiliar, nu calculul log-mean-exp. R20. Remediere: descrieți ponderea mai mare a perechilor slabe și limita la T→0; o garanție de nedegradare individuală ar cere alt criteriu. Regresie: exemplul [1,1] → [0,1.1] trebuie să distingă agregatul de maxim și de criteriul Pareto.

L514 · `return temperature * (torch.logsumexp(values / temperature, dim=0) - math.log(values.numel()))` ([phonolab/end_to_end.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/phonolab/end_to_end.py#L514)).

### TS-06 · LOW · Raportul benchmarkului de decizie pierde trei diagnostice ale reprezentării

În `bench/decision_audit.py:85,98–103`, `audit` filtrează prin `if key in representation` cheile `worst_pair_fisher`, `speaker_fraction` și `leave_one_speaker_out_accuracy`. Producătorul `representation_report` emite `worst_pair_distance_ratio`, `speaker_fraction_of_within_variance` și `leave_one_speaker_out_nearest_centroid_accuracy` (`phonolab/end_to_end.py:1943–1947,1957–1972`). De exemplu, cu două clase și doi vorbitori observați în ambele clase, producătorul calculează toate cele trei mărimi, dar obiectul JSON emis de benchmark conține doar `fisher_ratio`. Impactul privește verificarea R19 și diagnosticul separării vorbitorului de clasă (R12) în acest raport. Remediere: construiți proiecția cu numele producătorului sau definiți o mapare explicită între nume. Regresie: pentru două clase și minimum doi vorbitori comparați valorile JSON cu toate cele patru valori produse de `representation_report` și verificați absența justificată a metricii pentru vorbitor unic.

L102 · `"leave_one_speaker_out_accuracy") if key in representation},` ([bench/decision_audit.py](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/bench/decision_audit.py#L102)).

## PHYSICAL_LIMITATION

Aceste patru limite sunt distincte de cele 156 de defecte. Conduita verificabilă a programului este să păstreze incertitudinea atunci când datele disponibile admit explicații diferite.

| ID | Demonstrație și consecință |
|---|---|
| PL-01 | Două sinusoide de aceeași frecvență cu fazori a și b dau exact aceleași eșantioane ca o singură sinusoidă cu fazorul a+b. Nicio alegere de FFT, hop sau zero-padding nu distinge universal aceste două surse. Pentru frecvențe diferite, separabilitatea depinde de model, durată, zgomot și ferestre. `events.py:1181–1240`, `crossres.py:452–514`. |
| PL-02 | Aceleași valori decodate pot proveni dintr-un container cu precizie mai mare sau din eșantioane cuantizate anterior pe o grilă mai grosieră. Pentru x aflat pe grilă, mai multe amplitudini analogice aparțin aceleiași celule de cuantizare. Identitatea lanțului de conversie și independența dither-ului nu se pot deduce din aceste valori singure. AC-03 și INT-06 descriu etichete și praguri care depășesc informația disponibilă. `measurement.py:240–292,698–716`. |
| PL-03 | Dacă un singur vorbitor este observat într-o singură înregistrare, coloanele efectului persoanei și ale înregistrării sunt coliniare. Adăugarea unui efect la prima și scăderea lui din cealaltă lasă toate predicțiile neschimbate. Sunt necesare înregistrări încrucișate adecvate estimandului. Lipsa identificabilității este demonstrabilă; atribuirea unui coeficient cert este o eroare de inferență. `decompose.py:223–346`, `cancellation.py:85–98`, ST-04, DSR-17. |
| PL-04 | Două semnale identice până la timpul t, care diferă după t, sunt indistincte pentru oricare analizor cauzal evaluat la t. Evenimentele care cer o fereastră ulterioară ori confirmarea inversării pantei devin disponibile numai după observațiile necesare. Data evenimentului și data disponibilității pot fi diferite. `causal.py:447–471,559–577`, `tracking.py:500–523`, AC-17. |

## EXPERIMENTAL_VALIDATION_REQUIRED

Nicio secțiune de sursă, test, script, configurație sau document versionat în directorul indicat nu a rămas fără fișă de lectură. Următoarele șase întrebări depășesc ceea ce stabilește citirea. Nu s-au rulat proiectul, teste, benchmarkuri, cercetări sau analize ale partițiilor. Afirmațiile istorice de performanță și rata de afectare a rezultatelor reale nu au fost verificate experimental.

| ID | Ce rămâne de stabilit | Observația necesară |
|---|---|---|
| EV-01 | Rata efectivă a alarmelor INTERFERENCE sub fiecare model de zgomot și scurgere. `measurement.py:902–974`. | Distribuția statisticii și interval pentru rata de alarmă pe realizări independente, stratificate după ferestre, SNR, dither și număr de componente. |
| EV-02 | Identitatea, fragmentarea și comutarea traiectoriilor foarte apropiate sau tranzitorii; robustețea UNRESOLVED. `crossres.py:452–518`, `events.py:1181–1523`. | Adevăr sintetic cunoscut pe cadre și niveluri de ambiguitate, identitate per traiectorie, acoperire și rate de nedecizie. |
| EV-03 | Acoperirea GLS și a bootstrap-ului pe unități, FDR după selecție și puterea pentru foneme rare în distribuții relevante. `trajectory.py:279–354`, `inference.py:131–306`, `rare.py:135–252`. | Simulare cu design, mască și dependențe controlate. Raportare pe numărul de unități informative, însoțită de incertitudinea simulării. |
| EV-04 | Magnitudinea diferențelor Float32/64 și a erorilor de fază/reconstrucție pe drumurile FFT, streaming și export nativ în dispozitive reale. `fourier.py`, `incremental.py`, `measurement.py`, `export.py`. | Semnale pereche și referință directă, eroare pe interior și margini, teste separate ale domeniului și ale parității pe platformă. |
| EV-05 | Capacitatea efectivă a combinației Maxwell SM 5.0, driver, runtime, cuFFT, CuPy și PyTorch. Windows/spawn, alocările pinned, presiunea de memorie și recuperarea după OOM rămân dependente de platformă. `hardware.py:35–126`, `pipeline.py:215–285`, `doctor.py`. | Hardware identificat cu versiunile consemnate; dovezi separate pentru detecție, lansare, precizie și retry pe calea deja existentă. Timpii simulatorului nu măsoară placa. |
| EV-06 | Rezistența la întreruperea alimentării și consistența vizibilă cititorilor concurenți pe sistemele de fișiere folosite. Rata empirică a incidentelor RESUME nu se deduce din fereastra logică DSR-03. | Introducerea unei opriri înainte și după fiecare commit/înlocuire de fișier pe baze artificiale. Compararea identității materialului, costului și stării vizibile cu rularea continuă. |

## FUTURE_STAGE

| ID | Delimitare conform arhitecturii |
|---|---|
| FS-01 | E include descoperirea limitelor și regiunilor spectrale noi. Generarea tuturor perechilor de benzi existente, dominanța și corectitudinea descriptorilor deja livrați țin de C/D. |
| FS-02 | F/G includ cercetarea peste compoziții mai generale și optimizarea predicatelor. Operatorii, grupurile, lanțurile, ajustările și continuarea specificate pentru D sunt obligații actuale. |
| FS-03 | H/I includ integrarea negativelor în descoperire și validarea independentă a stării NO_VOICE (R14). Metadatele și integritatea importatorilor B rămân verificabile în revizia actuală. |
| FS-04 | J include motorul final derivat din invarianți (R18). Backendurile, streamingul și exportul deja existente au fost auditate în propria lor arie. Etapa 7 CUDA rămâne suspendată. |

Delimitările urmează documentul de arhitectură și amendamentele PAS 1–9. [Arhitectură, delimitarea etapelor](https://github.com/giigii91/piper/blob/e10e1927e2c36adea302d591ccdf25c69047a679/phonolab-v2/docs/ARHITECTURA-INVARIANTI.md#L797)
