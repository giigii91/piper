# Registrul auditului static Phonolab V2

Revizia e10e1927e2c36adea302d591ccdf25c69047a679 din ramura ccr-f01b93b3-6fni21. Căile sunt relative la phonolab-v2/. Citirea folosește bloburile Git ale reviziei, checkout-ul local indică alt commit. Un interval este creditat numai în fișa de lectură. Inventarul și indexul sintactic de mai jos servesc localizării, separat de lectura semantică.

## Bilanțul lecturii

La revizia indicată sunt 721 de căi versionate. Cele 221 de fișiere care conțin sursă, configurație sau documentație au 67.204 linii fizice. Numărătoarea include liniile goale și ultima linie fără terminator, o singură dată pe cale. Intervalele efectiv parcurse sunt în fișele de mai jos. Reconcilierea finală a comparat inventarul cu cele 721 de căi Git și a verificat pentru fiecare dintre cele 221 de fișiere unirea intervalelor din fișa sa. În toate cele 221 de cazuri aceasta acoperă de la linia 1 la ultima linie fizică, fără goluri.

| Grup | Fișiere citite integral | Linii |
|---|---:|---:|
| Module Python din pachet | 62 | 41.586 |
| Teste Python proprii | 36 | 11.391 |
| Scripturi Python de benchmark | 7 | 558 |
| Scripturi Python istorice | 61 | 2.762 |
| Lansatoare shell istorice | 3 | 32 |
| Configurații de proiect | 3 | 31 |
| Documente Markdown, inclusiv rezultatele istorice versionate | 49 | 10.844 |

Celelalte 500 de căi sunt artefacte sau exemple de date. Pentru fiecare s-au identificat obiectul Git, dimensiunea și tipul. Pentru text s-a inventariat și lungimea. Nu s-au verificat semantic toate celulele și nici valorile tuturor eșantioanelor. Arborele nu conține fișiere C, C++ sau CUDA versionate separat. Codul nativ emis ca text de export și codul CUDA construit în Python sunt incluse la modulele lor.

| Artefact | Număr | Verificare aplicabilă separat de lectura sursei |
|---|---:|---|
| WAV din exemple | 207 | La validare, verificarea antetului, numărului de canale, alinierii cadrelor, formatului PCM și originilor fizice comparate prin amprente. Identitatea unui blob nu dovedește identitatea vorbitorului. Audio neaccesat pentru analiză. |
| Fișiere istorice comprimate gzip | 26 | Verificarea CRC și a dimensiunii decomprimate, a schemei tabelului, producătorului și reviziei metodei înainte de reutilizare. Conținutul numeric nu a fost validat. |
| JSON / JSONL | 193 / 2 | La verificare, cheile, tipurile și identitatea datelor față de serializatorul reviziei emitente. O valoare arhivată nu validează implementarea curentă. |
| CSV | 21 | Se poate verifica schema față de exportator, numărul de rânduri, unicitatea cheii și numitorii. Include două transcrieri de exemplu. |
| Jurnale și text de rezultate/exemple | 43 / 8 | Sunt produse sau intrări ale altor execuții. Pentru reproducere se verifică identitatea intrării, revizia, codul de ieșire și conexiunea cu metadatele. |

Pentru biblioteca standard, NumPy, SciPy, psutil și backends opționale s-au urmărit importurile, convențiile de tip, formele, apelurile și ramurile de eroare din proiect. Codul extern nu aparține arborelui auditat. Paritatea efectivă cu bibliotecile instalate, compilatorul C/C++, driverul și un dispozitiv SM 5.0, planificarea reală pe Windows și preempția la I/O necesită măsurare distinctă. Nicio suită, cercetare sau măsurătoare din proiect nu a fost lansată.

## Inventar inițial

| Cale | Tip | Linii fizice | Octeți | Blob Git |
|---|---|---:|---:|---|
| .gitignore | sursă/config | 5 | 53 | 967b31ee5b6f |
| README.md | document | 321 | 25604 | 1d0de3bfac41 |
| bench/convex_reference.py | sursă/config | 19 | 1172 | ac03be400e48 |
| bench/decision_audit.py | sursă/config | 118 | 6692 | 0335bd370a30 |
| bench/joint_benchmark.py | sursă/config | 16 | 611 | 16618aa3ef46 |
| bench/measure_benchmark.py | sursă/config | 119 | 5684 | 8c7e0c53bdf3 |
| bench/objective_audit.py | sursă/config | 83 | 4143 | aa885db5cf2b |
| bench/optimizer_benchmark.py | sursă/config | 124 | 6590 | 8940e4523e80 |
| bench/speakers_benchmark.py | sursă/config | 79 | 4247 | 3443118b2a3d |
| docs/ARHITECTURA-INVARIANTI.md | document | 842 | 89265 | 13ec2eb0189a |
| docs/ARHITECTURA.md | document | 58 | 13205 | a02068f72849 |
| docs/AUDIT.md | document | 427 | 45692 | 14ead5f2c26a |
| docs/CORPUS.md | document | 107 | 10026 | 4580e9afbf87 |
| docs/ETAPA-1.md | document | 130 | 11810 | 2956c7133481 |
| docs/ETAPA-2.md | document | 166 | 17144 | af353422d3c7 |
| docs/ETAPA-3.md | document | 155 | 12096 | 0c5e82bfa30a |
| docs/ETAPA-4.md | document | 162 | 12366 | 6ae0f3a56b1b |
| docs/ETAPA-5.md | document | 159 | 11991 | 85bd9669c3e0 |
| docs/ETAPA-6.md | document | 157 | 11129 | bf9fa92e8dd1 |
| docs/ETAPA-B.md | document | 248 | 19138 | e62c920a40d5 |
| docs/ETAPA-C.md | document | 207 | 17503 | 5f61d21f9c7f |
| docs/ETAPA-D.md | document | 1188 | 80786 | 57b036d6cd51 |
| docs/LIMITARI.md | document | 154 | 27704 | 47cd6f51dd41 |
| docs/MATEMATICA.md | document | 141 | 22285 | 1a4ab7a5dc06 |
| docs/OPTIMIZARE.md | document | 108 | 15747 | 717cfe5924b2 |
| docs/REMEDIERE-2.1.md | document | 137 | 17308 | 618183ba7942 |
| docs/REMEDIERE-2.6.1.md | document | 161 | 14906 | fc354134c020 |
| docs/REMEDIERE-2.6.2-OPTIMIZATOR.md | document | 392 | 37121 | 7377e772eafe |
| docs/REMEDIERE-2.6.2.md | document | 410 | 33412 | 737ab1edba5d |
| docs/REMEDIERE-B.md | document | 126 | 8834 | c7803e7bb33e |
| docs/REMEDIERE-C.md | document | 377 | 28269 | 5cf049585462 |
| docs/REMEDIERE-C2.md | document | 369 | 33523 | 8ad241caff9b |
| docs/REMEDIERE-C3.md | document | 329 | 27147 | 56dd940691eb |
| docs/REMEDIERE-C5-D5.md | document | 724 | 38465 | fe34a1fb22c4 |
| docs/RULARE.md | document | 76 | 8230 | 2c123f833886 |
| docs/STADIU-CERINTE-34.md | document | 263 | 35571 | e03e9a1dd361 |
| docs/pasi/PAS-1.md | document | 116 | 9764 | 5d2e6ca578b4 |
| docs/pasi/PAS-2.md | document | 77 | 6605 | bee4250b5efa |
| docs/pasi/PAS-3.md | document | 80 | 6194 | a21aaa4cfa06 |
| docs/pasi/PAS-4.md | document | 101 | 7906 | 22ca2dbb5a47 |
| docs/pasi/PAS-5.md | document | 114 | 7881 | 838939f4b040 |
| docs/pasi/PAS-6.md | document | 185 | 12174 | 6f783ab5e71f |
| docs/pasi/PAS-7.md | document | 153 | 14005 | 02ce93c6d3d4 |
| docs/pasi/PAS-8.md | document | 175 | 17069 | 4c17d6d85a46 |
| docs/pasi/PAS-9.md | document | 397 | 23649 | ca3cefb95ad1 |
| docs/rezultate-2.1/etapa-1/benchmark-2.1.1-seed0.json | date/rezultat | 756 | 24999 | b2e9e1e4746c |
| docs/rezultate-2.1/etapa-1/benchmark-2.1.1-seed1.json | date/rezultat | 756 | 24897 | 0f72ed120ffb |
| docs/rezultate-2.1/etapa-1/benchmark-2.1.1-seed2.json | date/rezultat | 756 | 24866 | 0c00396fcedd |
| docs/rezultate-2.1/etapa-1/repro.py | sursă/config | 38 | 2142 | fad2425d8883 |
| docs/rezultate-2.1/etapa-1/stepcost.json | date/rezultat | 30 | 639 | eeff61183cbc |
| docs/rezultate-2.1/etapa-1/stepcost.py | sursă/config | 47 | 2608 | 888a758851f3 |
| docs/rezultate-2.1/etapa-1/timing-2.1.0.json | date/rezultat | 12 | 230 | b7c2e2aca27c |
| docs/rezultate-2.1/etapa-1/timing-2.1.1.json | date/rezultat | 12 | 230 | edd41f2c4926 |
| docs/rezultate-2.1/etapa-1/timing.py | sursă/config | 41 | 2162 | 5aa9f7aa7dce |
| docs/rezultate-2.1/etapa-1/un-pas-2.1.0.json | date/rezultat | 100 | 3089 | 7007a3b48116 |
| docs/rezultate-2.1/etapa-1/un-pas-2.1.1.json | date/rezultat | 198 | 6136 | b95530265b10 |
| docs/rezultate-2.1/etapa-2/averaging/avg_summary.json | date/rezultat | 68 | 2091 | fa65aa0c6ef7 |
| docs/rezultate-2.1/etapa-2/averaging/wp-avg9-seed0.json | date/rezultat | 832 | 28234 | 9cf101882ee6 |
| docs/rezultate-2.1/etapa-2/averaging/wp-avg9-seed1.json | date/rezultat | 832 | 27871 | 908f505927dc |
| docs/rezultate-2.1/etapa-2/averaging/wp-avg9-seed2.json | date/rezultat | 832 | 28101 | 8f30c03228ba |
| docs/rezultate-2.1/etapa-2/averaging/wp-avg97-seed0.json | date/rezultat | 832 | 28131 | 17967a932b2c |
| docs/rezultate-2.1/etapa-2/averaging/wp-avg97-seed1.json | date/rezultat | 832 | 27974 | e2f2a29e3d64 |
| docs/rezultate-2.1/etapa-2/averaging/wp-avg97-seed2.json | date/rezultat | 832 | 28015 | 35556f62077e |
| docs/rezultate-2.1/etapa-2/averaging/wp-base-seed0.json | date/rezultat | 832 | 28130 | cae2bad3f05a |
| docs/rezultate-2.1/etapa-2/averaging/wp-off-seed0.json | date/rezultat | 832 | 28136 | f62460264933 |
| docs/rezultate-2.1/etapa-2/averaging/wp-off-seed1.json | date/rezultat | 832 | 27996 | 5f95f956e779 |
| docs/rezultate-2.1/etapa-2/averaging/wp-off-seed2.json | date/rezultat | 832 | 28021 | 0c874c54d7bd |
| docs/rezultate-2.1/etapa-2/classic_worst_pair.py | sursă/config | 50 | 2638 | 85c2833edd41 |
| docs/rezultate-2.1/etapa-2/profile_step.py | sursă/config | 43 | 2556 | 68ff28438e63 |
| docs/rezultate-2.1/etapa-2/shared/share-separate.json | date/rezultat | 828 | 27980 | 032d30ca4172 |
| docs/rezultate-2.1/etapa-2/shared/share-together.json | date/rezultat | 832 | 28054 | 66eac079bbd6 |
| docs/rezultate-2.1/etapa-2/shared/speed.log | date/rezultat | 6 | 122 | f5524c648def |
| docs/rezultate-2.1/etapa-2/shared/speed2.log | date/rezultat | 6 | 112 | 838d2b1442c3 |
| docs/rezultate-2.1/etapa-2/worst-pair/classic_wp.json | date/rezultat | 1182 | 31423 | 8a11f587310a |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-dec-seed0.json | date/rezultat | 832 | 28123 | a8f2bc3f8074 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-dec-seed1.json | date/rezultat | 832 | 28032 | 7f543eabcaa3 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-dec-seed2.json | date/rezultat | 832 | 28171 | b8f3a37dec8a |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-low-seed0.json | date/rezultat | 832 | 28036 | 82ba68a545b0 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-low-seed1.json | date/rezultat | 832 | 27915 | dd8631338d31 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-low-seed2.json | date/rezultat | 832 | 28189 | 8de40d8774e2 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-off-seed0.json | date/rezultat | 832 | 28136 | f62460264933 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-off-seed1.json | date/rezultat | 832 | 27996 | 5f95f956e779 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-off-seed2.json | date/rezultat | 832 | 28021 | 0c874c54d7bd |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-on-seed0.json | date/rezultat | 832 | 28183 | a1309e4aa9df |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-on-seed1.json | date/rezultat | 832 | 28040 | 064b367aae99 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-on-seed2.json | date/rezultat | 832 | 28152 | 10b60fc12a4e |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-rep-seed0.json | date/rezultat | 832 | 28216 | 89cb427f51c9 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-rep-seed1.json | date/rezultat | 832 | 27993 | a54b106f029e |
| docs/rezultate-2.1/etapa-2/worst-pair/wp-rep-seed2.json | date/rezultat | 832 | 28093 | 7a4d8f8b2049 |
| docs/rezultate-2.1/etapa-2/worst-pair/wp_summary.json | date/rezultat | 112 | 3493 | 2e30466520d8 |
| docs/rezultate-2.1/etapa-2/wp_summary.py | sursă/config | 19 | 1078 | 0ec1d644b70b |
| docs/rezultate-2.1/etapa-3/checkpoint_compat.py | sursă/config | 31 | 1585 | 6bc99c59255b |
| docs/rezultate-2.1/etapa-3/doctor-fara-gpu.json | date/rezultat | 37 | 946 | 27452c527ae8 |
| docs/rezultate-2.1/etapa-3/joint-2.3.0-seed0.json | date/rezultat | 832 | 28132 | 3f7c1242aa76 |
| docs/rezultate-2.1/etapa-3/time-2.2.0-seed0.json | date/rezultat | 832 | 28125 | b57df92760c1 |
| docs/rezultate-2.1/etapa-3/time-2.3.0-seed0.json | date/rezultat | 832 | 28125 | 4c76bfd03e3f |
| docs/rezultate-2.1/etapa-4/cercetare-timp.log | date/rezultat | 18 | 468 | acc348c0576a |
| docs/rezultate-2.1/etapa-4/doctor-fara-gpu.json | date/rezultat | 57 | 1446 | 96b18199adc3 |
| docs/rezultate-2.1/etapa-4/fft_pipe.py | sursă/config | 13 | 871 | 2261722637e5 |
| docs/rezultate-2.1/etapa-4/inv_bench.py | sursă/config | 15 | 1173 | 6fcbf2d5a106 |
| docs/rezultate-2.1/etapa-4/invarianta-timp.log | date/rezultat | 1 | 59 | 3da4a2224096 |
| docs/rezultate-2.1/etapa-4/research_time.sh | sursă/config | 13 | 769 | 90fb5b47363a |
| docs/rezultate-2.1/etapa-4/stft-pipeline.log | date/rezultat | 3 | 214 | 6137b40c9dd0 |
| docs/rezultate-2.1/etapa-5/cercetare-densa.log | date/rezultat | 10 | 805 | 598a63a5c1e1 |
| docs/rezultate-2.1/etapa-5/doctor-fara-gpu.json | date/rezultat | 430 | 10723 | 408cd4bdb80a |
| docs/rezultate-2.1/etapa-5/engine_bench.py | sursă/config | 33 | 2066 | 573b5f6c5c71 |
| docs/rezultate-2.1/etapa-5/stft-2.4.0.json | date/rezultat | 674 | 12467 | fbec3e855087 |
| docs/rezultate-2.1/etapa-5/stft-2.4.0.log | date/rezultat | 48 | 3192 | 65163a4ec539 |
| docs/rezultate-2.1/etapa-5/stft-2.5.0.json | date/rezultat | 1154 | 24268 | 7dbc1b90eb15 |
| docs/rezultate-2.1/etapa-5/stft-2.5.0.log | date/rezultat | 48 | 5688 | f7632e8edbbe |
| docs/rezultate-2.1/etapa-6/cercetare.log | date/rezultat | 31 | 1749 | d1313a173724 |
| docs/rezultate-2.1/etapa-6/compare.py | sursă/config | 28 | 1330 | 7b48546bbf94 |
| docs/rezultate-2.1/etapa-6/gather_torch.log | date/rezultat | 6 | 256 | fb84545ff0c5 |
| docs/rezultate-2.1/etapa-6/gather_torch.py | sursă/config | 28 | 1433 | 6f52a795da1c |
| docs/rezultate-2.1/etapa-6/inv_edge.py | sursă/config | 16 | 1019 | 80b46dd31171 |
| docs/rezultate-2.1/etapa-6/kernel_bench.py | sursă/config | 89 | 3517 | 63362f2eb5a2 |
| docs/rezultate-2.1/etapa-6/kernele.log | date/rezultat | 7 | 666 | 5d2c990f2ffb |
| docs/rezultate-2.1/etapa-6/run.sh | sursă/config | 15 | 1074 | 1cddc4a9353d |
| docs/rezultate-2.1/etapa-6/stft-2.5.0.log | date/rezultat | 21 | 1223 | 7f029ce9fe36 |
| docs/rezultate-2.1/etapa-6/stft-2.6.0.log | date/rezultat | 21 | 1154 | a5358849b85e |
| docs/rezultate-2.1/etapa-6/stft_bench.py | sursă/config | 22 | 1164 | b2d6fee3b031 |
| docs/rezultate-2.1/etapa-B/exemplu-dataset-audit.md | document istoric | 34 | 1365 | 7edbb8f86497 |
| docs/rezultate-2.1/etapa-B/exemplu-speakers-report.md | document istoric | 16 | 1339 | 764421e18608 |
| docs/rezultate-2.1/etapa-B/speakers-benchmark-160clipuri-5120segmente-remediere.json | date/rezultat | 30 | 519 | 1a81c225944d |
| docs/rezultate-2.1/etapa-B/speakers-benchmark-160clipuri-5120segmente.json | date/rezultat | 31 | 554 | ef38bc29705c |
| docs/rezultate-2.1/etapa-C-remedieri/context-train.json | date/rezultat | 7564 | 191753 | 7415fb78b771 |
| docs/rezultate-2.1/etapa-C-remedieri/explore-train.json | date/rezultat | 898 | 21576 | 2c1cf6a82055 |
| docs/rezultate-2.1/etapa-C/latency.json | date/rezultat | 2316 | 62360 | 6a5cc0a5dbdf |
| docs/rezultate-2.1/etapa-C/measure-audit.json | date/rezultat | 3719 | 91061 | 6e3b6f0cbfeb |
| docs/rezultate-2.1/etapa-C/measure-audit.md | document istoric | 133 | 8971 | e88cc40b41e7 |
| docs/rezultate-2.1/etapa-C/measure-benchmark.json | date/rezultat | 121 | 3236 | 162ef8f718ad |
| docs/rezultate-2.1/etapa-C2/analyze_c2.py | sursă/config | 120 | 8213 | 1ca8b03ac183 |
| docs/rezultate-2.1/etapa-C2/analyze_c2b.py | sursă/config | 74 | 5047 | 05401deb2803 |
| docs/rezultate-2.1/etapa-C2/before_after.py | sursă/config | 86 | 4994 | 24ea401a6c5e |
| docs/rezultate-2.1/etapa-C2/bench_c2.py | sursă/config | 52 | 2343 | f0da9d455963 |
| docs/rezultate-2.1/etapa-C2/benchmark-cpu.json | date/rezultat | 10 | 913 | 40cf2adfac24 |
| docs/rezultate-2.1/etapa-C2/corpus-real-dupa-detalii.json | date/rezultat | 3044 | 38207 | fd64e64b363b |
| docs/rezultate-2.1/etapa-C2/corpus-real-dupa.json | date/rezultat | 33860 | 455555 | 55f682333f6f |
| docs/rezultate-2.1/etapa-C2/corpus-real-inainte.json | date/rezultat | 7564 | 191753 | 7415fb78b771 |
| docs/rezultate-2.1/etapa-C2/defects-after.json | date/rezultat | 57 | 1005 | ef02df47566e |
| docs/rezultate-2.1/etapa-C2/defects-before.json | date/rezultat | 54 | 950 | d4602f5eb544 |
| docs/rezultate-2.1/etapa-C2/measure-audit.json | date/rezultat | 3719 | 90992 | 78c5be0b9a39 |
| docs/rezultate-2.1/etapa-C2/measure-audit.md | document istoric | 133 | 8970 | 5c1c49215a4b |
| docs/rezultate-2.1/etapa-C2/run_ctx.py | sursă/config | 10 | 486 | 94154a9ce31d |
| docs/rezultate-2.1/etapa-C2/surface-audit.json | date/rezultat | 3180 | 84843 | f81640d7e891 |
| docs/rezultate-2.1/etapa-C2/surface-audit.md | document istoric | 217 | 33592 | cdbb011d4feb |
| docs/rezultate-2.1/etapa-C3/analyze_c3.py | sursă/config | 145 | 10163 | b9cd13cd0693 |
| docs/rezultate-2.1/etapa-C3/corpus-real-c3-sensibilitate.json | date/rezultat | 107 | 2705 | 1105bee50e2a |
| docs/rezultate-2.1/etapa-C3/corpus-real-c3-teste.csv | date/rezultat | 7096 | 1155720 | a68c90185c66 |
| docs/rezultate-2.1/etapa-C3/corpus-real-c3.json | date/rezultat | 1104 | 26428 | 256982d6233f |
| docs/rezultate-2.1/etapa-C3/defects-after.json | date/rezultat | 103 | 1575 | 1fb991ec82aa |
| docs/rezultate-2.1/etapa-C3/defects-before.json | date/rezultat | 29 | 487 | d33e08350b31 |
| docs/rezultate-2.1/etapa-C3/measure-audit.json | date/rezultat | 3719 | 91057 | d609607f0822 |
| docs/rezultate-2.1/etapa-C3/measure-audit.md | document istoric | 133 | 8970 | 742dc23953a8 |
| docs/rezultate-2.1/etapa-C3/repro_c3.py | sursă/config | 69 | 3784 | ec49b9090ddb |
| docs/rezultate-2.1/etapa-C3/run_ctx.py | sursă/config | 10 | 486 | 94154a9ce31d |
| docs/rezultate-2.1/etapa-C3/sens_c3.py | sursă/config | 23 | 1536 | f19d3431ee8a |
| docs/rezultate-2.1/etapa-C3/sim_report_c3.json | date/rezultat | 131 | 2450 | 9f7f6b19ca42 |
| docs/rezultate-2.1/etapa-C3/sim_report_c3.py | sursă/config | 74 | 4592 | 57a91eb7cc34 |
| docs/rezultate-2.1/etapa-C3/surface-audit.json | date/rezultat | 3390 | 89715 | 79cfba530ba2 |
| docs/rezultate-2.1/etapa-C3/surface-audit.md | document istoric | 231 | 35350 | 1be0c08fee8a |
| docs/rezultate-2.1/etapa-C5/amplitude.json | date/rezultat | 1662 | 34909 | 44ba5e014f8c |
| docs/rezultate-2.1/etapa-C5/amplitude.py | sursă/config | 84 | 3773 | c14fdeac8068 |
| docs/rezultate-2.1/etapa-C5/amplitude_syn.json | date/rezultat | 2162 | 45955 | 253a2fa8aff9 |
| docs/rezultate-2.1/etapa-C5/amplitude_syn.py | sursă/config | 37 | 2138 | d5eb49eb7580 |
| docs/rezultate-2.1/etapa-C5/collin.json | date/rezultat | 290 | 7480 | 66ed68273fff |
| docs/rezultate-2.1/etapa-C5/collin.py | sursă/config | 26 | 1461 | 5e0b4ee2a7fc |
| docs/rezultate-2.1/etapa-C5/ends_c5.json | date/rezultat | 126 | 2977 | a34270d55334 |
| docs/rezultate-2.1/etapa-C5/frag_c4.json | date/rezultat | 333 | 7380 | e3169bc524f3 |
| docs/rezultate-2.1/etapa-C5/frag_c5.json | date/rezultat | 350 | 7759 | 23c51b47d3c1 |
| docs/rezultate-2.1/etapa-C5/frag_wide.json | date/rezultat | 473 | 10441 | f8f58023a700 |
| docs/rezultate-2.1/etapa-C5/fragment.py | sursă/config | 139 | 7342 | c1793584c7ce |
| docs/rezultate-2.1/etapa-C5/resolutions.json | date/rezultat | 2032 | 40448 | a58f410d9dbd |
| docs/rezultate-2.1/etapa-C5/resolutions.py | sursă/config | 62 | 3752 | 681d5cb9fb54 |
| docs/rezultate-2.1/etapa-C5/rho_f.json | date/rezultat | 3422 | 60957 | 7f5d7ae1c912 |
| docs/rezultate-2.1/etapa-C5/rho_f.py | sursă/config | 48 | 2676 | da8dc2e86e51 |
| docs/rezultate-2.1/etapa-C5/signals.py | sursă/config | 53 | 2065 | 9b11307f73c3 |
| docs/rezultate-2.1/etapa-C5/streamdiff.py | sursă/config | 29 | 1585 | b605810d0686 |
| docs/rezultate-2.1/etapa-C5/track_ends.py | sursă/config | 144 | 7328 | 8df7b00ad8dc |
| docs/rezultate-2.1/etapa-D/cancellation_discovery.csv | date/rezultat | 646 | 134359 | 883a9774a1bb |
| docs/rezultate-2.1/etapa-D/cancellation_held_out.json | date/rezultat | 3148 | 78801 | 671a0232b528 |
| docs/rezultate-2.1/etapa-D/cancellation_held_out_v1_fara_ranguri.json | date/rezultat | 2966 | 70204 | 1938d1d0147d |
| docs/rezultate-2.1/etapa-D/coverage_feature_label.csv | date/rezultat | 4456 | 710140 | f4c029803019 |
| docs/rezultate-2.1/etapa-D/coverage_unit_label.csv | date/rezultat | 98 | 8217 | 2393886291f7 |
| docs/rezultate-2.1/etapa-D/features_aggregated.csv | date/rezultat | 781 | 309368 | ad4e7c2059a4 |
| docs/rezultate-2.1/etapa-D/features_events.csv | date/rezultat | 1471 | 315757 | d86ef10df80c |
| docs/rezultate-2.1/etapa-D/labels.json | date/rezultat | 2736 | 76590 | 8c9dea949b4b |
| docs/rezultate-2.1/etapa-D/modes.json | date/rezultat | 81 | 2218 | 38ae0dab0406 |
| docs/rezultate-2.1/etapa-D/recurrent.json.gz | binar | — | 147401 | 3faf79a11b87 |
| docs/rezultate-2.1/etapa-D/run_events.log | date/rezultat | 99 | 1149 | 6a3012e74b25 |
| docs/rezultate-2.1/etapa-D/run_events.py | sursă/config | 11 | 498 | 8100e82158c9 |
| docs/rezultate-2.1/etapa-D/run_stage_d.log | date/rezultat | 9 | 1019 | 69c79c7f40d1 |
| docs/rezultate-2.1/etapa-D/run_stage_d.py | sursă/config | 12 | 697 | d7e7faa7fcef |
| docs/rezultate-2.1/etapa-D/stage-d-audit.json | date/rezultat | 520 | 11928 | 160380d788ae |
| docs/rezultate-2.1/etapa-D/summary.json | date/rezultat | 3915 | 60079 | 69cdeba3fd2f |
| docs/rezultate-2.1/etapa-D/unit_profiles.json.gz | binar | — | 605181 | a65505f37847 |
| docs/rezultate-2.1/etapa-D3/bias_probe.json | date/rezultat | 942 | 17662 | 97a9fd6d713a |
| docs/rezultate-2.1/etapa-D3/bias_probe.py | sursă/config | 47 | 2825 | 197974b092e1 |
| docs/rezultate-2.1/etapa-D3/cancellation_discovery.csv.gz | binar | — | 342115 | d197d510728b |
| docs/rezultate-2.1/etapa-D3/cancellation_held_out.json | date/rezultat | 18085 | 541335 | 05fb220ab796 |
| docs/rezultate-2.1/etapa-D3/contrasts.json | date/rezultat | 4995 | 118156 | 16ce13e18247 |
| docs/rezultate-2.1/etapa-D3/coverage_family_unit.csv.gz | binar | — | 341155 | a7e286e7dab9 |
| docs/rezultate-2.1/etapa-D3/coverage_feature_label.csv.gz | binar | — | 133022 | 3b5978e07cfe |
| docs/rezultate-2.1/etapa-D3/coverage_rates.json.gz | binar | — | 301960 | 2969791b1f2c |
| docs/rezultate-2.1/etapa-D3/coverage_unit_kind.json | date/rezultat | 681 | 12954 | 199bc0d51271 |
| docs/rezultate-2.1/etapa-D3/coverage_unit_label.csv | date/rezultat | 98 | 8217 | 2393886291f7 |
| docs/rezultate-2.1/etapa-D3/d1_compare.json | date/rezultat | 17350 | 513564 | b90d891a6210 |
| docs/rezultate-2.1/etapa-D3/d1_compare.log | date/rezultat | 9 | 1438 | c8b1c5b42c4c |
| docs/rezultate-2.1/etapa-D3/d1_compare.py | sursă/config | 129 | 9283 | 6bf80b48e9ed |
| docs/rezultate-2.1/etapa-D3/features_aggregated.csv | date/rezultat | 781 | 301568 | 2e58e146f23a |
| docs/rezultate-2.1/etapa-D3/features_aggregated_held_out.csv | date/rezultat | 90 | 35655 | 565692ad6da1 |
| docs/rezultate-2.1/etapa-D3/features_events.csv.gz | binar | — | 591501 | 66f68be5424f |
| docs/rezultate-2.1/etapa-D3/features_events_held_out.csv | date/rezultat | 178 | 76401 | b5a28b9ebf98 |
| docs/rezultate-2.1/etapa-D3/harmonics.json | date/rezultat | 1659 | 41735 | b43bfa91f9a0 |
| docs/rezultate-2.1/etapa-D3/labels.json | date/rezultat | 2479 | 67633 | 2ae799e3f688 |
| docs/rezultate-2.1/etapa-D3/lambda_audit.json | date/rezultat | 538 | 12793 | 22a0453afb3f |
| docs/rezultate-2.1/etapa-D3/modes.json | date/rezultat | 94 | 2763 | 71382e090eb3 |
| docs/rezultate-2.1/etapa-D3/paths.json | date/rezultat | 4056 | 104167 | 7be13ddbe103 |
| docs/rezultate-2.1/etapa-D3/phase_sensitivity.json | date/rezultat | 632 | 15118 | a9ad6ddc87d2 |
| docs/rezultate-2.1/etapa-D3/presence.json | date/rezultat | 9 | 73 | 5e65f1819b9f |
| docs/rezultate-2.1/etapa-D3/recurrent.json.gz | binar | — | 139317 | 1f3893c69aac |
| docs/rezultate-2.1/etapa-D3/run_stage_d3.py | sursă/config | 13 | 828 | a8529e1937ae |
| docs/rezultate-2.1/etapa-D3/run_stage_d3_blas_fix.log | date/rezultat | 16 | 1995 | 00906bd59b0d |
| docs/rezultate-2.1/etapa-D3/run_stage_d3_full.log | date/rezultat | 16 | 1942 | 42f12f155bad |
| docs/rezultate-2.1/etapa-D3/run_stage_d3_rerun_selection.log | date/rezultat | 16 | 1967 | 0122ae3c64a8 |
| docs/rezultate-2.1/etapa-D3/run_stage_d3_resume.log | date/rezultat | 15 | 1838 | 8ad1c643811e |
| docs/rezultate-2.1/etapa-D3/stage-d-audit.json | date/rezultat | 989 | 21919 | c0d5845b086c |
| docs/rezultate-2.1/etapa-D3/summary.json | date/rezultat | 5566 | 103545 | 42256ef83346 |
| docs/rezultate-2.1/etapa-D3/unit_profiles.json.gz | binar | — | 571162 | 0a5aa096a1c7 |
| docs/rezultate-2.1/etapa-D4/cancellation_discovery.csv.gz | binar | — | 382780 | 7375ff91c0ff |
| docs/rezultate-2.1/etapa-D4/cancellation_held_out.json | date/rezultat | 17874 | 541668 | cd36061c1693 |
| docs/rezultate-2.1/etapa-D4/compare_d3_d4.json | date/rezultat | 2255 | 42604 | 537e5a30ded2 |
| docs/rezultate-2.1/etapa-D4/compare_d3_d4.py | sursă/config | 105 | 5422 | fbe2530d47e4 |
| docs/rezultate-2.1/etapa-D4/contrasts.json | date/rezultat | 10649 | 275727 | a85d954623e8 |
| docs/rezultate-2.1/etapa-D4/coverage_family_unit.csv.gz | binar | — | 854268 | 13363a07ecff |
| docs/rezultate-2.1/etapa-D4/coverage_feature_label.csv.gz | binar | — | 153026 | 1097312c0553 |
| docs/rezultate-2.1/etapa-D4/coverage_feature_label_states.csv.gz | binar | — | 1351734 | 9c206fa1331a |
| docs/rezultate-2.1/etapa-D4/coverage_rates.json.gz | binar | — | 693565 | 506b7d709ae9 |
| docs/rezultate-2.1/etapa-D4/coverage_unit_kind.json | date/rezultat | 778 | 14911 | a17c08ae8904 |
| docs/rezultate-2.1/etapa-D4/coverage_unit_label.csv | date/rezultat | 98 | 8217 | 2393886291f7 |
| docs/rezultate-2.1/etapa-D4/features_aggregated.csv | date/rezultat | 781 | 301568 | 2e58e146f23a |
| docs/rezultate-2.1/etapa-D4/features_aggregated_held_out.csv | date/rezultat | 90 | 35655 | 565692ad6da1 |
| docs/rezultate-2.1/etapa-D4/features_events.csv.gz | binar | — | 615721 | a619f50fea84 |
| docs/rezultate-2.1/etapa-D4/features_events_held_out.csv | date/rezultat | 187 | 80322 | 4171b8db5ba2 |
| docs/rezultate-2.1/etapa-D4/harmonics.json | date/rezultat | 6532 | 154813 | 9862daa4be21 |
| docs/rezultate-2.1/etapa-D4/labels.json | date/rezultat | 2500 | 68424 | aec6a68d77ef |
| docs/rezultate-2.1/etapa-D4/lambda_audit.json | date/rezultat | 806 | 19249 | 47d80a69e004 |
| docs/rezultate-2.1/etapa-D4/modes.json | date/rezultat | 96 | 2857 | 1497a595c2b4 |
| docs/rezultate-2.1/etapa-D4/paths.json | date/rezultat | 4056 | 104650 | afa2fb775398 |
| docs/rezultate-2.1/etapa-D4/perturbation_sensitivity.json | date/rezultat | 1044 | 27470 | 8c9da67623ef |
| docs/rezultate-2.1/etapa-D4/phase_sensitivity.json | date/rezultat | 26121 | 556701 | d1703a48d640 |
| docs/rezultate-2.1/etapa-D4/presence.json | date/rezultat | 9 | 73 | 90ca05aaa0a0 |
| docs/rezultate-2.1/etapa-D4/pytest_full.log | date/rezultat | 14 | 741 | 21e80128b085 |
| docs/rezultate-2.1/etapa-D4/reconstructie.json | date/rezultat | 53 | 1818 | f33981b7fa31 |
| docs/rezultate-2.1/etapa-D4/recurrent.json | date/rezultat | 43878 | 1199258 | 896fa1c885f8 |
| docs/rezultate-2.1/etapa-D4/resolution_study.json | date/rezultat | 19256 | 421949 | 8c2307afafb2 |
| docs/rezultate-2.1/etapa-D4/run_events_d4.log | date/rezultat | 100 | 1352 | 2f28476ec900 |
| docs/rezultate-2.1/etapa-D4/run_events_d4.py | sursă/config | 12 | 673 | cc09eb6ee19b |
| docs/rezultate-2.1/etapa-D4/run_stage_d4.log | date/rezultat | 18 | 2319 | a8b18e952868 |
| docs/rezultate-2.1/etapa-D4/run_stage_d4.py | sursă/config | 13 | 828 | a8529e1937ae |
| docs/rezultate-2.1/etapa-D4/run_stage_d4_final.log | date/rezultat | 17 | 2115 | 3cbe019dcbb0 |
| docs/rezultate-2.1/etapa-D4/run_stage_d4_resume.log | date/rezultat | 17 | 2084 | 67954117b47b |
| docs/rezultate-2.1/etapa-D4/stage-d-audit.json | date/rezultat | 1036 | 23038 | 774fc4beaa8b |
| docs/rezultate-2.1/etapa-D4/summary.json | date/rezultat | 7093 | 137943 | f3861910a2bf |
| docs/rezultate-2.1/etapa-D4/uncertainty_inventory.json | date/rezultat | 922 | 17988 | 7996322971ca |
| docs/rezultate-2.1/etapa-D4/unit_profiles.json.gz | binar | — | 574112 | 2ce24f956bf1 |
| docs/rezultate-2.1/etapa-D5/bench_d4.json | date/rezultat | 23 | 647 | ecea2dde81de |
| docs/rezultate-2.1/etapa-D5/bench_d5.json | date/rezultat | 164 | 4452 | 8d9abf0975a7 |
| docs/rezultate-2.1/etapa-D5/bench_one.py | sursă/config | 56 | 2618 | 243e497f009e |
| docs/rezultate-2.1/etapa-D5/cancellation_discovery.csv.gz | binar | — | 406188 | e479bbfb3a04 |
| docs/rezultate-2.1/etapa-D5/cancellation_held_out.json | date/rezultat | 18853 | 569150 | c87e9cc0007a |
| docs/rezultate-2.1/etapa-D5/compare_d1_d5.json | date/rezultat | 3123 | 55609 | 8a503e779858 |
| docs/rezultate-2.1/etapa-D5/compare_d1_d5.py | sursă/config | 95 | 5010 | 5e37c7b2a5ab |
| docs/rezultate-2.1/etapa-D5/continue_12000/cancellation_discovery.csv.gz | binar | — | 808124 | 8f929353bd7d |
| docs/rezultate-2.1/etapa-D5/continue_12000/cancellation_held_out.json | date/rezultat | 19304 | 581541 | c3376b552d49 |
| docs/rezultate-2.1/etapa-D5/continue_12000/summary.json | date/rezultat | 8439 | 171630 | 873514dafb88 |
| docs/rezultate-2.1/etapa-D5/contrasts.json | date/rezultat | 10653 | 275987 | ee5ea9cbbd9b |
| docs/rezultate-2.1/etapa-D5/coverage_family_unit.csv.gz | binar | — | 1572945 | 2dc0326a238b |
| docs/rezultate-2.1/etapa-D5/coverage_feature_label.csv.gz | binar | — | 273745 | 02758a5f3989 |
| docs/rezultate-2.1/etapa-D5/coverage_feature_label_states.csv.gz | binar | — | 2335063 | ccd8da028dfc |
| docs/rezultate-2.1/etapa-D5/coverage_rates.json.gz | binar | — | 1334845 | bde087e36802 |
| docs/rezultate-2.1/etapa-D5/coverage_unit_kind.json | date/rezultat | 778 | 15131 | 42e3a5f85939 |
| docs/rezultate-2.1/etapa-D5/coverage_unit_label.csv | date/rezultat | 98 | 8217 | 2393886291f7 |
| docs/rezultate-2.1/etapa-D5/features_aggregated.csv | date/rezultat | 781 | 312043 | 35355d3ff8fa |
| docs/rezultate-2.1/etapa-D5/features_aggregated_held_out.csv | date/rezultat | 91 | 36070 | e40cf3802b13 |
| docs/rezultate-2.1/etapa-D5/features_events.csv.gz | binar | — | 939196 | 5c82ae319ac7 |
| docs/rezultate-2.1/etapa-D5/features_events_held_out.csv | date/rezultat | 146 | 62933 | a4ce824ddbf7 |
| docs/rezultate-2.1/etapa-D5/harmonics.json | date/rezultat | 9859 | 244144 | 960ccfbf7399 |
| docs/rezultate-2.1/etapa-D5/labels.json | date/rezultat | 2392 | 64404 | 88f69e7fa35d |
| docs/rezultate-2.1/etapa-D5/lambda_audit.json | date/rezultat | 270 | 6403 | 18c1101d81a6 |
| docs/rezultate-2.1/etapa-D5/measure-audit/measure-audit.json | date/rezultat | 3884 | 95755 | 1c923e31db11 |
| docs/rezultate-2.1/etapa-D5/measure-audit/measure-audit.md | document istoric | 133 | 9051 | ca701fe0a749 |
| docs/rezultate-2.1/etapa-D5/modes.json | date/rezultat | 93 | 2851 | cbe674bfe05f |
| docs/rezultate-2.1/etapa-D5/paths.json | date/rezultat | 3871 | 99562 | 4c0d71e8e72b |
| docs/rezultate-2.1/etapa-D5/perturbation_sensitivity.json | date/rezultat | 1356 | 36091 | 815636989886 |
| docs/rezultate-2.1/etapa-D5/phase_sensitivity.json.gz | binar | — | 173393 | 8bfb33029888 |
| docs/rezultate-2.1/etapa-D5/presence.json | date/rezultat | 19 | 183 | 5539991bfbf1 |
| docs/rezultate-2.1/etapa-D5/pytest_shardA.log | date/rezultat | 6 | 443 | c81e70df70c8 |
| docs/rezultate-2.1/etapa-D5/pytest_shardB.log | date/rezultat | 6 | 447 | 647a7b0b3830 |
| docs/rezultate-2.1/etapa-D5/reconstructie.json | date/rezultat | 53 | 1818 | f33981b7fa31 |
| docs/rezultate-2.1/etapa-D5/recurrent.json.gz | binar | — | 139317 | 8a7b03c6d6c1 |
| docs/rezultate-2.1/etapa-D5/resolution_study.json | date/rezultat | 19344 | 424136 | 3acd9c2f25e0 |
| docs/rezultate-2.1/etapa-D5/run_events_d5.log | date/rezultat | 100 | 1357 | 83cdc320959a |
| docs/rezultate-2.1/etapa-D5/run_stage_d5.log | date/rezultat | 18 | 2326 | 4503c4cb1ba5 |
| docs/rezultate-2.1/etapa-D5/run_stage_d5.py | sursă/config | 13 | 893 | ede646855ac8 |
| docs/rezultate-2.1/etapa-D5/run_stage_d5_continue.log | date/rezultat | 18 | 2164 | e6d02bb2de21 |
| docs/rezultate-2.1/etapa-D5/run_stage_d5_resume.log | date/rezultat | 17 | 2099 | 2b9f6f176183 |
| docs/rezultate-2.1/etapa-D5/stage-d-audit.json | date/rezultat | 1101 | 23861 | 8f405480316c |
| docs/rezultate-2.1/etapa-D5/summary.json | date/rezultat | 8409 | 171313 | 4bfa27239480 |
| docs/rezultate-2.1/etapa-D5/surface-audit/surface-audit.json | date/rezultat | 3420 | 90722 | 8379db4a354e |
| docs/rezultate-2.1/etapa-D5/surface-audit/surface-audit.md | document istoric | 233 | 35744 | e93fc65e8d56 |
| docs/rezultate-2.1/etapa-D5/uncertainty_inventory.json | date/rezultat | 1226 | 23522 | 56a28be76a2e |
| docs/rezultate-2.1/etapa-D5/unit_profiles.json.gz | binar | — | 580497 | 7349684c7c7e |
| docs/rezultate-2.1/joint-benchmark/new-seed0.json | date/rezultat | 756 | 25043 | 3c894aceeb38 |
| docs/rezultate-2.1/joint-benchmark/new-seed1.json | date/rezultat | 756 | 24780 | bf17944dc836 |
| docs/rezultate-2.1/joint-benchmark/new-seed2.json | date/rezultat | 756 | 24995 | a35ef063cffe |
| docs/rezultate-2.1/joint-benchmark/new-warmstart-seed0.json | date/rezultat | 756 | 25002 | a52ae47f4287 |
| docs/rezultate-2.1/joint-benchmark/new-warmstart-seed1.json | date/rezultat | 756 | 24762 | e22ac5209ba1 |
| docs/rezultate-2.1/joint-benchmark/new-warmstart-seed2.json | date/rezultat | 756 | 25001 | 15b222a3a9fc |
| docs/rezultate-2.1/joint-benchmark/old-seed0.json | date/rezultat | 306 | 9480 | 902de0d77f87 |
| docs/rezultate-2.1/joint-benchmark/old-seed1.json | date/rezultat | 306 | 9406 | cd4694f0d914 |
| docs/rezultate-2.1/joint-benchmark/old-seed2.json | date/rezultat | 306 | 9550 | 4f9a2144f685 |
| docs/rezultate-2.1/joint-benchmark/summary.json | date/rezultat | 724 | 15776 | d696708b98c7 |
| docs/rezultate-2.1/joint-benchmark/summary.md | document istoric | 19 | 1697 | 26775b3bb097 |
| docs/rezultate-2.1/remediere-2.6.1/bench.sh | sursă/config | 4 | 363 | d8bd9e6cbfff |
| docs/rezultate-2.1/remediere-2.6.1/bench_checks.py | sursă/config | 28 | 2183 | 1ad862647403 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/new_s0.json | date/rezultat | 832 | 28118 | 737dbe5c404c |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/new_s1.json | date/rezultat | 832 | 27925 | 0490cdf919d6 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/new_s2.json | date/rezultat | 832 | 28043 | a74775827584 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/old_s0.json | date/rezultat | 832 | 28232 | eb76ce340d73 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/old_s1.json | date/rezultat | 832 | 28043 | ed57ae72ac37 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/old_s2.json | date/rezultat | 832 | 28098 | c04158d8067c |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/t05_s0.json | date/rezultat | 832 | 28095 | bac6edf0899a |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/t05_s1.json | date/rezultat | 832 | 28113 | b3ff7770140a |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/t05_s2.json | date/rezultat | 832 | 28058 | 94d6a1fa4f26 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/t1_s0.json | date/rezultat | 832 | 28115 | e58b7b44219d |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/t1_s1.json | date/rezultat | 832 | 27871 | aec1cec5ce1c |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/t1_s2.json | date/rezultat | 832 | 28152 | 806092ef13ce |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/wp_s0.json | date/rezultat | 832 | 28234 | 2f244caf37cf |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/wp_s1.json | date/rezultat | 832 | 27885 | 5d5ad6d96de0 |
| docs/rezultate-2.1/remediere-2.6.1/benchmark/wp_s2.json | date/rezultat | 832 | 28090 | 1e96ea477f80 |
| docs/rezultate-2.1/remediere-2.6.1/diag.py | sursă/config | 67 | 3917 | 4f4debee5ebd |
| docs/rezultate-2.1/remediere-2.6.1/diagnostic-termeni-2.6.0.log | date/rezultat | 29 | 2568 | 5bf937f4eebf |
| docs/rezultate-2.1/remediere-2.6.1/drift.py | sursă/config | 5 | 355 | 0a5400f25f77 |
| docs/rezultate-2.1/remediere-2.6.1/fals-pozitive-2.6.0.log | date/rezultat | 3 | 246 | 6e5ca60cc6ce |
| docs/rezultate-2.1/remediere-2.6.1/fals-pozitive.log | date/rezultat | 3 | 303 | f4048d58146f |
| docs/rezultate-2.1/remediere-2.6.1/fp.py | sursă/config | 20 | 1068 | d2232869da7a |
| docs/rezultate-2.1/remediere-2.6.1/helpers.py | sursă/config | 21 | 1188 | 12cdbdebee62 |
| docs/rezultate-2.1/remediere-2.6.1/paired.py | sursă/config | 9 | 615 | d55ae6c40399 |
| docs/rezultate-2.1/remediere-2.6.1/restaurare-2.6.0.log | date/rezultat | 1 | 90 | 83d63b5f7f28 |
| docs/rezultate-2.1/remediere-2.6.1/separare-perechi-pereche.log | date/rezultat | 21 | 1929 | 43ef466a7ba0 |
| docs/rezultate-2.1/remediere-2.6.1/separare-perechi.log | date/rezultat | 65 | 4155 | 7665f1fbebe0 |
| docs/rezultate-2.1/remediere-2.6.1/summarize.py | sursă/config | 29 | 1756 | dc6e9f6efa83 |
| docs/rezultate-2.1/remediere-2.6.1/twoclass.py | sursă/config | 10 | 822 | e3b68d1d7678 |
| docs/rezultate-2.1/remediere-2.6.1/verificare-gradient-6-clase.log | date/rezultat | 42 | 4800 | 57c5f811f7ca |
| docs/rezultate-2.1/remediere-2.6.2/after.json | date/rezultat | 606 | 9324 | 5c6520256507 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cercetare-cuda-simulata.log | date/rezultat | 69 | 5025 | cea8f2a5c1e1 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_cercetare_dupa.json | date/rezultat | 595 | 14537 | bd77986e5198 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_cercetare_inainte.json | date/rezultat | 592 | 14495 | 114ca4485e2f |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py | sursă/config | 38 | 2496 | a81f7845d1e4 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/fara_pcm_dupa.log | date/rezultat | 1 | 183 | 1ffff03a50fc |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/fara_pcm_inainte.log | date/rezultat | 1 | 56 | 45a73c5cd791 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm.py | sursă/config | 12 | 788 | cd7d15f7d5ab |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/return_shapes.py | sursă/config | 55 | 2505 | 8072b36bc1ca |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py | sursă/config | 33 | 1861 | 78446ce50392 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/suita-teste.txt | date/rezultat | 1 | 52 | db6fbeead4c4 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/tipuri_returnate_dupa.txt | date/rezultat | 10 | 602 | 353b95cae2b7 |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/tipuri_returnate_inainte.txt | date/rezultat | 13 | 773 | 9631ad75f884 |
| docs/rezultate-2.1/remediere-2.6.2/before.json | date/rezultat | 584 | 8609 | 4c1a1ef77206 |
| docs/rezultate-2.1/remediere-2.6.2/before_after.py | sursă/config | 38 | 2411 | 1e80874637b8 |
| docs/rezultate-2.1/remediere-2.6.2/m1000m-raportat-utilizator.json | date/rezultat | 21 | 977 | 6c9f274874da |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/README.md | document istoric | 10 | 1400 | 5e485a4e9346 |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/adaptive-preliminary-k27-s97.txt | date/rezultat | 2 | 4331 | ebe55ebb56ca |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/comparatie-vechi-nou.jsonl | date/rezultat | 22 | 35488 | 29d401650d49 |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/comparatie-vechi-nou.md | document istoric | 60 | 7767 | e527467186db |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/convex-reference-k27-s97.txt | date/rezultat | 5 | 325 | c97a6af233cf |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/decizie-praguri.jsonl | date/rezultat | 3 | 4093 | bcc3e7a56f8f |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/lr-sweep-2.6.1-k27-s97.txt | date/rezultat | 8 | 4853 | 4ab665f51b81 |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/objective-audit-abs.json | date/rezultat | 1 | 8763 | d7462c1201a2 |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/objective-audit-complex.json | date/rezultat | 1 | 8727 | 70ae95de9cd5 |
| docs/rezultate-2.1/remediere-2.6.2/precision_after.json | date/rezultat | 1436 | 24235 | 2b1f02c2f160 |
| docs/rezultate-2.1/remediere-2.6.2/precision_before.json | date/rezultat | 1316 | 20243 | 105c4f059b1d |
| docs/rezultate-2.1/remediere-2.6.2/precision_probe.py | sursă/config | 18 | 896 | 31fa44684bd4 |
| docs/rezultate-2.1/remediere-2.6.2/readonly_after.log | date/rezultat | 19 | 608 | 1b4f9bc9f40b |
| docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py | sursă/config | 52 | 2866 | cfefa5c2c0b6 |
| docs/rezultate-2.1/remediere-2.6.2/simulator-variante.log | date/rezultat | 28 | 2447 | 995cba41eecd |
| docs/rezultate-2.1/remediere-2.6.2/timing.py | sursă/config | 23 | 1326 | d1ff41c6dd89 |
| docs/rezultate-2.1/remediere-2.6.2/timing_after_1.json | date/rezultat | 7 | 268 | 98299308700d |
| docs/rezultate-2.1/remediere-2.6.2/timing_after_2.json | date/rezultat | 7 | 268 | e5e2a0455cda |
| docs/rezultate-2.1/remediere-2.6.2/timing_before_1.json | date/rezultat | 7 | 269 | 66281a320b43 |
| docs/rezultate-2.1/remediere-2.6.2/timing_before_2.json | date/rezultat | 7 | 269 | b860d98fd508 |
| docs/rezultate-v2/ablation.json | date/rezultat | 1451 | 55539 | dcd3aceff952 |
| docs/rezultate-v2/audit.json | date/rezultat | 10874 | 375841 | 0cf823a235e7 |
| docs/rezultate-v2/benchmark-cpu.json | date/rezultat | 71 | 1963 | 81680300fd97 |
| docs/rezultate-v2/calibration.json | date/rezultat | 30 | 745 | 8bfa459e3c5d |
| docs/rezultate-v2/distillation.json | date/rezultat | 28943 | 824586 | 72dfe3556f47 |
| docs/rezultate-v2/independent.json | date/rezultat | 10782 | 341274 | 549cf1a2ec73 |
| docs/rezultate-v2/nested-speaker.json | date/rezultat | 12360 | 473394 | a10caeee5a72 |
| docs/rezultate-v2/pipeline-cpu.json | date/rezultat | 147 | 4416 | 0acb0f5d18bc |
| docs/rezultate-v2/student.json | date/rezultat | 1 | 1983 | 188366f4d5a6 |
| docs/rezultate-v2/verify.json | date/rezultat | 52 | 1761 | 44788818ce57 |
| docs/rezultate/accepted.json | date/rezultat | 2988 | 101790 | b89a421e4799 |
| docs/rezultate/audit.json | date/rezultat | 3108 | 104295 | e4823e374fff |
| docs/rezultate/benchmark-cpu.json | date/rezultat | 70 | 1918 | 040eec58a209 |
| docs/rezultate/calibration.json | date/rezultat | 15403 | 575273 | 7bf8bbf1aae8 |
| docs/rezultate/formula-sintetica.json | date/rezultat | 1 | 1197 | edb866e15034 |
| docs/rezultate/formulas.csv | date/rezultat | 333 | 62784 | 4ed0c4166e32 |
| docs/rezultate/independent.json | date/rezultat | 2800 | 90631 | 3392c6c7e53e |
| docs/rezultate/reconstructie.json | date/rezultat | 52 | 1761 | 44788818ce57 |
| docs/rezultate/stream-metrics.json | date/rezultat | 1 | 911 | 7d316cc3a005 |
| examples/foneme-sintetic/transcript.csv | date/rezultat | 64 | 6945 | c3935c775c48 |
| examples/foneme-sintetic/transcript.txt | date/rezultat | 64 | 3036 | e8823fb3df20 |
| examples/foneme-sintetic/wav/1.wav | binar | — | 2850 | 124944e57ff5 |
| examples/foneme-sintetic/wav/10.wav | binar | — | 3932 | c8127afba123 |
| examples/foneme-sintetic/wav/11.wav | binar | — | 3622 | b4703326579c |
| examples/foneme-sintetic/wav/12.wav | binar | — | 4674 | a6a2db4e7915 |
| examples/foneme-sintetic/wav/13.wav | binar | — | 3800 | a6fc02414466 |
| examples/foneme-sintetic/wav/14.wav | binar | — | 3668 | a3af8c3c7355 |
| examples/foneme-sintetic/wav/15.wav | binar | — | 4680 | 2919bc334bfb |
| examples/foneme-sintetic/wav/16.wav | binar | — | 4524 | 502ed3b315c5 |
| examples/foneme-sintetic/wav/17.wav | binar | — | 4806 | dccfac2fa196 |
| examples/foneme-sintetic/wav/18.wav | binar | — | 2910 | 0183c966aec4 |
| examples/foneme-sintetic/wav/19.wav | binar | — | 3256 | edad1028917b |
| examples/foneme-sintetic/wav/2.wav | binar | — | 2898 | 7f76f4d67c48 |
| examples/foneme-sintetic/wav/20.wav | binar | — | 4044 | 1ce24263293d |
| examples/foneme-sintetic/wav/21.wav | binar | — | 4696 | 61b948394b30 |
| examples/foneme-sintetic/wav/22.wav | binar | — | 3708 | df174e2454b5 |
| examples/foneme-sintetic/wav/23.wav | binar | — | 3224 | 0fbafbfb53fc |
| examples/foneme-sintetic/wav/24.wav | binar | — | 3186 | 25d5d9262060 |
| examples/foneme-sintetic/wav/25.wav | binar | — | 3736 | e6d8f668e882 |
| examples/foneme-sintetic/wav/26.wav | binar | — | 3134 | a8e5258a73b3 |
| examples/foneme-sintetic/wav/27.wav | binar | — | 4800 | 0379e1483831 |
| examples/foneme-sintetic/wav/28.wav | binar | — | 3026 | 08e9a951217e |
| examples/foneme-sintetic/wav/29.wav | binar | — | 3008 | c6ded981853e |
| examples/foneme-sintetic/wav/3.wav | binar | — | 3746 | 4ef58bc2b71d |
| examples/foneme-sintetic/wav/30.wav | binar | — | 3580 | cc6f1b0a6d82 |
| examples/foneme-sintetic/wav/31.wav | binar | — | 4126 | f10b57095f20 |
| examples/foneme-sintetic/wav/32.wav | binar | — | 3924 | 6a8782d3095c |
| examples/foneme-sintetic/wav/33.wav | binar | — | 4634 | cc53e370fdac |
| examples/foneme-sintetic/wav/34.wav | binar | — | 3264 | c48365291f3e |
| examples/foneme-sintetic/wav/35.wav | binar | — | 4018 | 66402dc97025 |
| examples/foneme-sintetic/wav/36.wav | binar | — | 4138 | a38155369489 |
| examples/foneme-sintetic/wav/37.wav | binar | — | 4112 | e474e1e9f852 |
| examples/foneme-sintetic/wav/38.wav | binar | — | 4742 | 87e2752c7b34 |
| examples/foneme-sintetic/wav/39.wav | binar | — | 4430 | 6f0357bbdb5f |
| examples/foneme-sintetic/wav/4.wav | binar | — | 3216 | 38db79646437 |
| examples/foneme-sintetic/wav/40.wav | binar | — | 3076 | 0b0a834c37fb |
| examples/foneme-sintetic/wav/41.wav | binar | — | 2906 | 856d29fc982e |
| examples/foneme-sintetic/wav/42.wav | binar | — | 3420 | ad3c7903009b |
| examples/foneme-sintetic/wav/43.wav | binar | — | 4120 | c740923a367b |
| examples/foneme-sintetic/wav/44.wav | binar | — | 3468 | c56ffc61708a |
| examples/foneme-sintetic/wav/45.wav | binar | — | 2908 | 84b8052d2aee |
| examples/foneme-sintetic/wav/46.wav | binar | — | 4506 | dcc73196f231 |
| examples/foneme-sintetic/wav/47.wav | binar | — | 3996 | 7e7ded034320 |
| examples/foneme-sintetic/wav/48.wav | binar | — | 3930 | 97207269cbe3 |
| examples/foneme-sintetic/wav/49.wav | binar | — | 2908 | 1477cf3722a9 |
| examples/foneme-sintetic/wav/5.wav | binar | — | 2800 | b9b4fa390853 |
| examples/foneme-sintetic/wav/50.wav | binar | — | 4542 | 986edc2c4b47 |
| examples/foneme-sintetic/wav/51.wav | binar | — | 4440 | 0f9665af05c3 |
| examples/foneme-sintetic/wav/52.wav | binar | — | 3012 | af478d3680d1 |
| examples/foneme-sintetic/wav/53.wav | binar | — | 3644 | b232a1bca567 |
| examples/foneme-sintetic/wav/54.wav | binar | — | 4726 | a59ce8182494 |
| examples/foneme-sintetic/wav/55.wav | binar | — | 4052 | e6c7bedb1c76 |
| examples/foneme-sintetic/wav/56.wav | binar | — | 3426 | b7600384e676 |
| examples/foneme-sintetic/wav/57.wav | binar | — | 3466 | f5bbe2deb29d |
| examples/foneme-sintetic/wav/58.wav | binar | — | 4374 | a7a0dd26a199 |
| examples/foneme-sintetic/wav/59.wav | binar | — | 2798 | 145792546549 |
| examples/foneme-sintetic/wav/6.wav | binar | — | 4200 | f6c0bfe6ea98 |
| examples/foneme-sintetic/wav/60.wav | binar | — | 3398 | c622c8139a0b |
| examples/foneme-sintetic/wav/61.wav | binar | — | 3766 | 84c550adcb81 |
| examples/foneme-sintetic/wav/62.wav | binar | — | 3270 | 91aba6a35f26 |
| examples/foneme-sintetic/wav/63.wav | binar | — | 3520 | f0bb1c22bc57 |
| examples/foneme-sintetic/wav/7.wav | binar | — | 4752 | 652b9d1c4cfc |
| examples/foneme-sintetic/wav/8.wav | binar | — | 3048 | 7d47f4b8862a |
| examples/foneme-sintetic/wav/9.wav | binar | — | 2876 | ffc64a3734b1 |
| examples/ipa-sintetic/transcript.csv | date/rezultat | 145 | 17220 | e2b67ebc5c00 |
| examples/ipa-sintetic/transcript.txt | date/rezultat | 145 | 7287 | 0927812e875c |
| examples/ipa-sintetic/wav/1.wav | binar | — | 1446 | c305ff999f15 |
| examples/ipa-sintetic/wav/10.wav | binar | — | 2034 | fa7371922111 |
| examples/ipa-sintetic/wav/100.wav | binar | — | 1962 | d3182d2666d0 |
| examples/ipa-sintetic/wav/101.wav | binar | — | 2380 | a905683edc58 |
| examples/ipa-sintetic/wav/102.wav | binar | — | 2198 | 979ef243e3bb |
| examples/ipa-sintetic/wav/103.wav | binar | — | 2026 | d3be82a02e1c |
| examples/ipa-sintetic/wav/104.wav | binar | — | 2204 | 80ed6b25cf17 |
| examples/ipa-sintetic/wav/105.wav | binar | — | 1436 | c085031e1b1a |
| examples/ipa-sintetic/wav/106.wav | binar | — | 2064 | 3fd534940b21 |
| examples/ipa-sintetic/wav/107.wav | binar | — | 1594 | c2f8cb6fa792 |
| examples/ipa-sintetic/wav/108.wav | binar | — | 2182 | a6c670b6146e |
| examples/ipa-sintetic/wav/109.wav | binar | — | 2132 | 55bb368f2002 |
| examples/ipa-sintetic/wav/11.wav | binar | — | 1502 | c4e9a9d1bc18 |
| examples/ipa-sintetic/wav/110.wav | binar | — | 1438 | b69701c8419e |
| examples/ipa-sintetic/wav/111.wav | binar | — | 1930 | 3e6529afb113 |
| examples/ipa-sintetic/wav/112.wav | binar | — | 1656 | b160f83c6405 |
| examples/ipa-sintetic/wav/113.wav | binar | — | 1998 | a223ec68484c |
| examples/ipa-sintetic/wav/114.wav | binar | — | 1980 | ccfe3eaa871c |
| examples/ipa-sintetic/wav/115.wav | binar | — | 1520 | 38f8e8a73324 |
| examples/ipa-sintetic/wav/116.wav | binar | — | 1834 | b99fd3ecdc73 |
| examples/ipa-sintetic/wav/117.wav | binar | — | 2348 | b71bb2552c04 |
| examples/ipa-sintetic/wav/118.wav | binar | — | 1624 | 366eb1e49311 |
| examples/ipa-sintetic/wav/119.wav | binar | — | 2130 | 6b0729b550b6 |
| examples/ipa-sintetic/wav/12.wav | binar | — | 1940 | df25e27d2647 |
| examples/ipa-sintetic/wav/120.wav | binar | — | 1984 | 8a9380b00038 |
| examples/ipa-sintetic/wav/121.wav | binar | — | 1404 | fc1e3cef8d0c |
| examples/ipa-sintetic/wav/122.wav | binar | — | 1934 | 959df0e62bdd |
| examples/ipa-sintetic/wav/123.wav | binar | — | 1966 | f1e462bfd1a3 |
| examples/ipa-sintetic/wav/124.wav | binar | — | 2318 | 4339cb1c2e82 |
| examples/ipa-sintetic/wav/125.wav | binar | — | 2090 | 0a8527499833 |
| examples/ipa-sintetic/wav/126.wav | binar | — | 1434 | 3ae40c767e13 |
| examples/ipa-sintetic/wav/127.wav | binar | — | 1980 | 430d7b946bb4 |
| examples/ipa-sintetic/wav/128.wav | binar | — | 1864 | 5c11d297fd87 |
| examples/ipa-sintetic/wav/129.wav | binar | — | 1454 | 75561f74771d |
| examples/ipa-sintetic/wav/13.wav | binar | — | 2100 | d000da8fd54c |
| examples/ipa-sintetic/wav/130.wav | binar | — | 1498 | cef371a8e76b |
| examples/ipa-sintetic/wav/131.wav | binar | — | 1826 | 834cf02be813 |
| examples/ipa-sintetic/wav/132.wav | binar | — | 2288 | a9d3cdb74008 |
| examples/ipa-sintetic/wav/133.wav | binar | — | 2106 | ee2c4cc61896 |
| examples/ipa-sintetic/wav/134.wav | binar | — | 2150 | caba3b67ff78 |
| examples/ipa-sintetic/wav/135.wav | binar | — | 2118 | 4f3f42747b5b |
| examples/ipa-sintetic/wav/136.wav | binar | — | 2440 | 578ac9ebb79a |
| examples/ipa-sintetic/wav/137.wav | binar | — | 1756 | d5e80e9eab34 |
| examples/ipa-sintetic/wav/138.wav | binar | — | 1882 | df21172493cc |
| examples/ipa-sintetic/wav/139.wav | binar | — | 1970 | 4fdc9cb085e2 |
| examples/ipa-sintetic/wav/14.wav | binar | — | 1504 | fce516e58a5d |
| examples/ipa-sintetic/wav/140.wav | binar | — | 1626 | fe2406ae094d |
| examples/ipa-sintetic/wav/141.wav | binar | — | 1568 | cbca151023ed |
| examples/ipa-sintetic/wav/142.wav | binar | — | 2316 | a962de4f57f3 |
| examples/ipa-sintetic/wav/143.wav | binar | — | 1896 | 29c3dc710568 |
| examples/ipa-sintetic/wav/144.wav | binar | — | 2016 | bf85df9cd943 |
| examples/ipa-sintetic/wav/15.wav | binar | — | 2074 | 20f13aef17a2 |
| examples/ipa-sintetic/wav/16.wav | binar | — | 2020 | af5813e69f71 |
| examples/ipa-sintetic/wav/17.wav | binar | — | 1506 | d446e234a3e6 |
| examples/ipa-sintetic/wav/18.wav | binar | — | 2102 | e33456145968 |
| examples/ipa-sintetic/wav/19.wav | binar | — | 1584 | cd73108c4f03 |
| examples/ipa-sintetic/wav/2.wav | binar | — | 2292 | 291fe88ba9e9 |
| examples/ipa-sintetic/wav/20.wav | binar | — | 1586 | 0901894c05f9 |
| examples/ipa-sintetic/wav/21.wav | binar | — | 2114 | f1cc91cc835d |
| examples/ipa-sintetic/wav/22.wav | binar | — | 1586 | e04ddf7e1d6f |
| examples/ipa-sintetic/wav/23.wav | binar | — | 2168 | ee77a51479e7 |
| examples/ipa-sintetic/wav/24.wav | binar | — | 2260 | f1cb070478d9 |
| examples/ipa-sintetic/wav/25.wav | binar | — | 2146 | 7192d081ba14 |
| examples/ipa-sintetic/wav/26.wav | binar | — | 1850 | c0edc2ae8871 |
| examples/ipa-sintetic/wav/27.wav | binar | — | 1752 | bec0021a1b0a |
| examples/ipa-sintetic/wav/28.wav | binar | — | 1976 | 0a1c22ad666e |
| examples/ipa-sintetic/wav/29.wav | binar | — | 1584 | bed9181e06f2 |
| examples/ipa-sintetic/wav/3.wav | binar | — | 2382 | 748b4d87f1f5 |
| examples/ipa-sintetic/wav/30.wav | binar | — | 2320 | 9a15f204c2dc |
| examples/ipa-sintetic/wav/31.wav | binar | — | 2442 | 218133717d15 |
| examples/ipa-sintetic/wav/32.wav | binar | — | 1456 | 6206d19882d3 |
| examples/ipa-sintetic/wav/33.wav | binar | — | 2396 | 0ada7843b572 |
| examples/ipa-sintetic/wav/34.wav | binar | — | 1408 | 708e1046d196 |
| examples/ipa-sintetic/wav/35.wav | binar | — | 2084 | 76ed3061949d |
| examples/ipa-sintetic/wav/36.wav | binar | — | 2442 | 11c8a3247cc6 |
| examples/ipa-sintetic/wav/37.wav | binar | — | 1438 | c2548cbc1b1e |
| examples/ipa-sintetic/wav/38.wav | binar | — | 1868 | c176380c4e51 |
| examples/ipa-sintetic/wav/39.wav | binar | — | 2080 | a28f2d18dfc6 |
| examples/ipa-sintetic/wav/4.wav | binar | — | 1640 | f5b59450a397 |
| examples/ipa-sintetic/wav/40.wav | binar | — | 2002 | 0ee4491d89c7 |
| examples/ipa-sintetic/wav/41.wav | binar | — | 1660 | b69505194e66 |
| examples/ipa-sintetic/wav/42.wav | binar | — | 1452 | 7eae1538b531 |
| examples/ipa-sintetic/wav/43.wav | binar | — | 1774 | 273c0e3a5aef |
| examples/ipa-sintetic/wav/44.wav | binar | — | 2262 | e9488d8d4c49 |
| examples/ipa-sintetic/wav/45.wav | binar | — | 1822 | 3a1aaf585d66 |
| examples/ipa-sintetic/wav/46.wav | binar | — | 2256 | 2e55da3eeb77 |
| examples/ipa-sintetic/wav/47.wav | binar | — | 2080 | e55135b6eba5 |
| examples/ipa-sintetic/wav/48.wav | binar | — | 1796 | 818aef371c3e |
| examples/ipa-sintetic/wav/49.wav | binar | — | 1814 | c9d9435b119d |
| examples/ipa-sintetic/wav/5.wav | binar | — | 1450 | 44ef4d6ac3a8 |
| examples/ipa-sintetic/wav/50.wav | binar | — | 1888 | aee75c7626d2 |
| examples/ipa-sintetic/wav/51.wav | binar | — | 1424 | 824157864c9f |
| examples/ipa-sintetic/wav/52.wav | binar | — | 1492 | 9b4f223bf32b |
| examples/ipa-sintetic/wav/53.wav | binar | — | 2130 | 8559968a48a6 |
| examples/ipa-sintetic/wav/54.wav | binar | — | 1436 | 81f2e9b720b8 |
| examples/ipa-sintetic/wav/55.wav | binar | — | 2140 | da3f31fa212d |
| examples/ipa-sintetic/wav/56.wav | binar | — | 2222 | e1a64a32c407 |
| examples/ipa-sintetic/wav/57.wav | binar | — | 2216 | 013b8469fe6a |
| examples/ipa-sintetic/wav/58.wav | binar | — | 1510 | 332a47eadfb1 |
| examples/ipa-sintetic/wav/59.wav | binar | — | 2260 | e396e4e57dec |
| examples/ipa-sintetic/wav/6.wav | binar | — | 1666 | 9d1a45c0095b |
| examples/ipa-sintetic/wav/60.wav | binar | — | 1858 | 0bfec8b045dd |
| examples/ipa-sintetic/wav/61.wav | binar | — | 1618 | 988d912a00ae |
| examples/ipa-sintetic/wav/62.wav | binar | — | 1782 | 4fed26e85319 |
| examples/ipa-sintetic/wav/63.wav | binar | — | 2064 | 45aab2e77fc1 |
| examples/ipa-sintetic/wav/64.wav | binar | — | 2234 | c724d684cbf9 |
| examples/ipa-sintetic/wav/65.wav | binar | — | 1544 | 350238f267d1 |
| examples/ipa-sintetic/wav/66.wav | binar | — | 2010 | 1aac67620a7a |
| examples/ipa-sintetic/wav/67.wav | binar | — | 2074 | a7be53e3fc0a |
| examples/ipa-sintetic/wav/68.wav | binar | — | 2158 | 7a1d8cfe1766 |
| examples/ipa-sintetic/wav/69.wav | binar | — | 1962 | 6b1bfe5bc038 |
| examples/ipa-sintetic/wav/7.wav | binar | — | 2342 | fa3969751c51 |
| examples/ipa-sintetic/wav/70.wav | binar | — | 1520 | fb1227971b2f |
| examples/ipa-sintetic/wav/71.wav | binar | — | 2438 | edbfbc88c028 |
| examples/ipa-sintetic/wav/72.wav | binar | — | 1480 | 010323161778 |
| examples/ipa-sintetic/wav/73.wav | binar | — | 1508 | bc93599d6293 |
| examples/ipa-sintetic/wav/74.wav | binar | — | 2318 | d8e5acafca8a |
| examples/ipa-sintetic/wav/75.wav | binar | — | 1932 | fe7a05e81a4c |
| examples/ipa-sintetic/wav/76.wav | binar | — | 2226 | 01054fc907f8 |
| examples/ipa-sintetic/wav/77.wav | binar | — | 2376 | 816d72780287 |
| examples/ipa-sintetic/wav/78.wav | binar | — | 1680 | 692bb7c328b4 |
| examples/ipa-sintetic/wav/79.wav | binar | — | 1636 | fa128cbcb305 |
| examples/ipa-sintetic/wav/8.wav | binar | — | 1640 | 0e804c9259bf |
| examples/ipa-sintetic/wav/80.wav | binar | — | 1690 | b2a9c5ec279c |
| examples/ipa-sintetic/wav/81.wav | binar | — | 1764 | 436ebbab68d0 |
| examples/ipa-sintetic/wav/82.wav | binar | — | 2222 | 72dcb9149873 |
| examples/ipa-sintetic/wav/83.wav | binar | — | 2136 | 46365554a032 |
| examples/ipa-sintetic/wav/84.wav | binar | — | 2004 | 00095f63f946 |
| examples/ipa-sintetic/wav/85.wav | binar | — | 1872 | b448cc02e45d |
| examples/ipa-sintetic/wav/86.wav | binar | — | 1914 | a6e6960c2bac |
| examples/ipa-sintetic/wav/87.wav | binar | — | 2138 | 7e82c8318875 |
| examples/ipa-sintetic/wav/88.wav | binar | — | 1474 | 4b69834a5664 |
| examples/ipa-sintetic/wav/89.wav | binar | — | 1836 | 8b0847ccaad7 |
| examples/ipa-sintetic/wav/9.wav | binar | — | 1540 | 62e73f9eebdb |
| examples/ipa-sintetic/wav/90.wav | binar | — | 2272 | 4dbd8ee61e4d |
| examples/ipa-sintetic/wav/91.wav | binar | — | 2214 | 7b617a03ef36 |
| examples/ipa-sintetic/wav/92.wav | binar | — | 2000 | 1e27423903a7 |
| examples/ipa-sintetic/wav/93.wav | binar | — | 1696 | a8130d008630 |
| examples/ipa-sintetic/wav/94.wav | binar | — | 1514 | e3ce1f1bda4f |
| examples/ipa-sintetic/wav/95.wav | binar | — | 1650 | 2bb0c8100939 |
| examples/ipa-sintetic/wav/96.wav | binar | — | 1676 | bf85cc8b9b5e |
| examples/ipa-sintetic/wav/97.wav | binar | — | 1590 | 361cf4e5527a |
| examples/ipa-sintetic/wav/98.wav | binar | — | 1912 | 46096b098a9e |
| examples/ipa-sintetic/wav/99.wav | binar | — | 1920 | 9d13f300f645 |
| phonolab/__init__.py | sursă/config | 10 | 653 | 9e05d913659b |
| phonolab/__main__.py | sursă/config | 3 | 48 | eb53e2f31b2f |
| phonolab/ast.py | sursă/config | 892 | 39335 | fb8d4152354a |
| phonolab/audio_fingerprint.py | sursă/config | 180 | 8813 | 0e49a80a6dc5 |
| phonolab/augment.py | sursă/config | 476 | 20687 | 441b3a0c44e9 |
| phonolab/benchcorpus.py | sursă/config | 200 | 9279 | 8d4a2bfadd4c |
| phonolab/cancellation.py | sursă/config | 524 | 34283 | 2b08c06a36ac |
| phonolab/causal.py | sursă/config | 1234 | 70012 | 94e68c9568af |
| phonolab/cli.py | sursă/config | 964 | 68909 | bfbb53a72b9e |
| phonolab/config.py | sursă/config | 203 | 10334 | 84da1e8c24f2 |
| phonolab/context.py | sursă/config | 1224 | 68944 | 9c735157160d |
| phonolab/contrasts.py | sursă/config | 670 | 39779 | 82b5e38f7d12 |
| phonolab/corpus_links.py | sursă/config | 685 | 34928 | 559e6228dbc4 |
| phonolab/coverage.py | sursă/config | 182 | 9556 | 1afa09937c15 |
| phonolab/crossres.py | sursă/config | 541 | 30734 | b6fe0541a38e |
| phonolab/dataset.py | sursă/config | 815 | 38882 | caedf44db2b2 |
| phonolab/dataset_audit.py | sursă/config | 514 | 31888 | bed5bf620fb9 |
| phonolab/decompose.py | sursă/config | 479 | 24957 | 1333ac1cf81d |
| phonolab/distill.py | sursă/config | 396 | 17877 | 6e43e6b6d9b0 |
| phonolab/doctor.py | sursă/config | 505 | 26935 | 931f67837bb4 |
| phonolab/end_to_end.py | sursă/config | 3212 | 177622 | d09c957d9ff8 |
| phonolab/enumerate.py | sursă/config | 254 | 11335 | b110d68e0dda |
| phonolab/events.py | sursă/config | 2093 | 127899 | cce677fec05b |
| phonolab/experiments.py | sursă/config | 213 | 11554 | b47ca453915c |
| phonolab/export.py | sursă/config | 861 | 43247 | 8673865dfbd7 |
| phonolab/failures.py | sursă/config | 138 | 5720 | 74538fce766e |
| phonolab/features.py | sursă/config | 411 | 21058 | bea690391033 |
| phonolab/fourier.py | sursă/config | 1064 | 51731 | 2f0eb16082b0 |
| phonolab/grammar.py | sursă/config | 1334 | 78653 | 6e7c0b3e4212 |
| phonolab/hardware.py | sursă/config | 517 | 23497 | c5d80ddfa764 |
| phonolab/harmonics.py | sursă/config | 1125 | 66499 | 6088cab45f7a |
| phonolab/incremental.py | sursă/config | 358 | 17549 | a1f1325ae41d |
| phonolab/inference.py | sursă/config | 478 | 27426 | 191a9c77b71a |
| phonolab/invariance.py | sursă/config | 176 | 9581 | 03c95cd58632 |
| phonolab/jointbench.py | sursă/config | 249 | 12541 | 53f36e93d482 |
| phonolab/measure_audit.py | sursă/config | 811 | 46544 | a64038bfc450 |
| phonolab/measure_run.py | sursă/config | 392 | 23052 | 2ebead9d46c7 |
| phonolab/measurement.py | sursă/config | 1074 | 63634 | def2266bff67 |
| phonolab/negatives.py | sursă/config | 570 | 31500 | 58c95b85c41e |
| phonolab/optimize.py | sursă/config | 1130 | 53893 | 66d617d6136a |
| phonolab/phase_audit.py | sursă/config | 477 | 26030 | 38a93d968681 |
| phonolab/pipeline.py | sursă/config | 285 | 11823 | aecc1b2c7c2d |
| phonolab/profiles.py | sursă/config | 289 | 16175 | 5599dfe30c25 |
| phonolab/protocol.py | sursă/config | 94 | 3697 | f1bb5c233b7d |
| phonolab/provenance.py | sursă/config | 171 | 9216 | 891b8d8f0f9a |
| phonolab/rare.py | sursă/config | 271 | 14978 | c8e91227511e |
| phonolab/recognize.py | sursă/config | 596 | 33412 | 9f028cfdf513 |
| phonolab/research.py | sursă/config | 1531 | 93641 | 4b16cb297d02 |
| phonolab/resolution_study.py | sursă/config | 265 | 15792 | 17e9497dc96f |
| phonolab/simplify.py | sursă/config | 223 | 9549 | 2ad254980566 |
| phonolab/speakers.py | sursă/config | 675 | 35465 | c9bfbeb9f3cc |
| phonolab/stage_d.py | sursă/config | 3028 | 191771 | d2016004d549 |
| phonolab/stage_d_audit.py | sursă/config | 457 | 29539 | 4e085de68fa8 |
| phonolab/state.py | sursă/config | 388 | 21179 | fca8d95252ef |
| phonolab/surface_audit.py | sursă/config | 407 | 26504 | 567a4eee7b79 |
| phonolab/surfaces.py | sursă/config | 904 | 54590 | d7b2cf7d112d |
| phonolab/textmap.py | sursă/config | 52 | 1759 | b92148b74081 |
| phonolab/tracking.py | sursă/config | 1266 | 73123 | c8f3e0d96090 |
| phonolab/trajectory.py | sursă/config | 1225 | 73239 | 2c0c2734c49b |
| phonolab/tuning.py | sursă/config | 74 | 3940 | 78b6b851fb06 |
| phonolab/uncertainty.py | sursă/config | 347 | 19462 | f924424f5e4f |
| phonolab/validation.py | sursă/config | 1404 | 74807 | a12a5dcbf242 |
| pyproject.toml | sursă/config | 22 | 520 | 2b21a724778d |
| requirements.txt | sursă/config | 4 | 59 | 0a2a069103ad |
| tests/fake_cuda.py | sursă/config | 288 | 10866 | 5022a9b45bc5 |
| tests/test_dataset.py | sursă/config | 317 | 17664 | 42f18e88ad6e |
| tests/test_distill.py | sursă/config | 194 | 9852 | 6a6a0d965a62 |
| tests/test_end_to_end.py | sursă/config | 517 | 28994 | 2ffbab7c60f3 |
| tests/test_export.py | sursă/config | 367 | 21141 | f48460239166 |
| tests/test_features.py | sursă/config | 125 | 7316 | 03c907bb14bb |
| tests/test_fourier.py | sursă/config | 196 | 11059 | 081ddb414ac8 |
| tests/test_fusion.py | sursă/config | 203 | 10619 | a17e878ffd1b |
| tests/test_gradient_audit.py | sursă/config | 260 | 15395 | 8512a47760f8 |
| tests/test_hardware_remediation.py | sursă/config | 180 | 8420 | 61f77b494646 |
| tests/test_incremental.py | sursă/config | 199 | 10262 | 360aab386e00 |
| tests/test_integrity.py | sursă/config | 82 | 4399 | 5ccc16dd56bc |
| tests/test_invariance.py | sursă/config | 61 | 3254 | da5a7234d23f |
| tests/test_maxwell.py | sursă/config | 241 | 10919 | 6fdd6c182b48 |
| tests/test_optimize.py | sursă/config | 150 | 7012 | 5fdd81eb7a08 |
| tests/test_optimizer_audit.py | sursă/config | 251 | 13982 | d6a3f1915238 |
| tests/test_pipeline.py | sursă/config | 341 | 18927 | cc58fa646fa7 |
| tests/test_pipeline_overlap.py | sursă/config | 262 | 12057 | ecb72afa59eb |
| tests/test_research_audit.py | sursă/config | 476 | 25854 | e80028d5d625 |
| tests/test_simplify.py | sursă/config | 65 | 2698 | 482202805539 |
| tests/test_stage_b.py | sursă/config | 392 | 24879 | 963066fd3f4b |
| tests/test_stage_b_fixes.py | sursă/config | 492 | 29836 | efec129bb3fc |
| tests/test_stage_c.py | sursă/config | 399 | 20097 | dbaf00d866a2 |
| tests/test_stage_c2.py | sursă/config | 624 | 34810 | e30021cffb9c |
| tests/test_stage_c3.py | sursă/config | 455 | 25163 | c76b1a877543 |
| tests/test_stage_c5.py | sursă/config | 309 | 16464 | a6c779092d22 |
| tests/test_stage_c5b.py | sursă/config | 91 | 4610 | f1d24747706d |
| tests/test_stage_c_context.py | sursă/config | 403 | 22499 | bbdf01058c90 |
| tests/test_stage_c_fixes.py | sursă/config | 362 | 18799 | 2d522fc55a35 |
| tests/test_stage_d.py | sursă/config | 434 | 25994 | 0e2fa0b46b65 |
| tests/test_stage_d2.py | sursă/config | 421 | 24870 | 7dd23219c976 |
| tests/test_stage_d3.py | sursă/config | 446 | 24692 | 2546d045ef8b |
| tests/test_stage_d4.py | sursă/config | 811 | 45354 | a3ef476a75a6 |
| tests/test_stage_d5.py | sursă/config | 453 | 24985 | 7476ad3188ba |
| tests/test_symbolic.py | sursă/config | 190 | 8863 | f1764a544af1 |
| tests/test_validation.py | sursă/config | 334 | 16907 | 5de424ceb985 |

## Index structural al surselor Python

Sunt enumerate inclusiv definițiile locale. Intervalul începe la declarație. Importatorii nominali provin din importurile statice din arbore, inclusiv teste și scripturi istorice. Apelurile prin protocol, callback, import dinamic, entry point sau comandă shell sunt tratate în fișe și în traseele de integrare.

* **bench/convex_reference.py** — corp la nivel de modul. Importuri: numpy, optimizer_benchmark, pathlib, phonolab.optimize, sys, time. Importatori nominali: niciunul identificat.
* **bench/decision_audit.py** — predictions(36–57), audit(60–110), audit.brief(87–94). Importuri: __future__, dataclasses, json, numpy, optimizer_benchmark, pathlib, phonolab.ast, phonolab.end_to_end, phonolab.recognize, phonolab.validation, sys, time. Importatori nominali: niciunul identificat.
* **bench/joint_benchmark.py** — corp la nivel de modul. Importuri: importlib.util, pathlib, sys. Importatori nominali: niciunul identificat.
* **bench/measure_benchmark.py** — speech_like(34–47), timing(50–91), main(94–115). Importuri: __future__, argparse, json, numpy, pathlib, phonolab.fourier, phonolab.measure_audit, phonolab.measure_run, phonolab.measurement, phonolab.tracking, sys, time, tracemalloc. Importatori nominali: niciunul identificat.
* **bench/objective_audit.py** — gradients(23–55), main(58–78). Importuri: dataclasses, json, numpy, optimizer_benchmark, pathlib, phonolab, phonolab.ast, sys. Importatori nominali: niciunul identificat.
* **bench/optimizer_benchmark.py** — make(30–64), features(70–72), macro_f1(75–82), run(85–111). Importuri: __future__, json, numpy, pathlib, phonolab.ast, phonolab.end_to_end, sys, time. Importatori nominali: bench/convex_reference.py, bench/decision_audit.py, bench/objective_audit.py.
* **bench/speakers_benchmark.py** — build(26–56). Importuri: csv, json, numpy, pathlib, phonolab.dataset_audit, phonolab.speakers, scipy.io, scipy.signal, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-1/repro.py** — A(12–12). Importuri: json, numpy, phonolab, phonolab.ast, phonolab.end_to_end, sys, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-1/stepcost.py** — A(13–13), old(27–32), new(34–35). Importuri: json, numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, sys, time, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-1/timing.py** — A(18–18). Importuri: importlib.util, json, numpy, phonolab, phonolab.ast, phonolab.end_to_end, sys, time, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-2/classic_worst_pair.py** — Args(22–23). Importuri: json, numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, phonolab.optimize, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-2/profile_step.py** — A(8–8), t(21–25), full(32–34). Importuri: numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, sys, time, torch, torch.profiler. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-2/wp_summary.py** — corp la nivel de modul. Importuri: json, numpy, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-3/checkpoint_compat.py** — corp la nivel de modul. Importuri: json, os, subprocess, sys, tempfile. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-4/fft_pipe.py** — corp la nivel de modul. Importuri: numpy, phonolab.fourier, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-4/inv_bench.py** — load(2–3). Importuri: importlib.util, json, numpy, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-5/engine_bench.py** — corp la nivel de modul. Importuri: json, numpy, phonolab, phonolab.fourier, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-6/compare.py** — clean(7–12), load(14–16). Importuri: json, phonolab.state, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-6/gather_torch.py** — four(3–4), one(5–9). Importuri: time, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-6/inv_edge.py** — load(2–3). Importuri: importlib.util, json, numpy, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-6/kernel_bench.py** — load(11–19), median(22–29), decision(32–38), summary(41–50), invariance(53–58), stft(61–67), fingerprint(70–73). Importuri: importlib, json, numpy, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-6/stft_bench.py** — corp la nivel de modul. Importuri: hashlib, numpy, phonolab, phonolab.fourier, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C2/analyze_c2.py** — group(26–28), cov(29–31), summ(97–101). Importuri: collections, json, math, numpy, phonolab.context, phonolab.surfaces, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C2/analyze_c2b.py** — corp la nivel de modul. Importuri: collections, json, numpy, phonolab.context, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C2/before_after.py** — measure(11–17). Importuri: json, numpy, phonolab, phonolab.context, phonolab.fourier, phonolab.measurement, phonolab.tracking, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C2/bench_c2.py** — timed(17–21), ctx(26–28), stream(30–36), one(42–48). Importuri: json, numpy, os, phonolab, phonolab.causal, phonolab.measurement, phonolab.tracking, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C2/run_ctx.py** — corp la nivel de modul. Importuri: json, phonolab.context, phonolab.measurement, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C3/analyze_c3.py** — corp la nivel de modul. Importuri: collections, csv, json, math, numpy, phonolab.context, phonolab.surfaces, subprocess, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C3/repro_c3.py** — ar1(10–15). Importuri: copy, inspect, json, numpy, phonolab, phonolab.context, phonolab.measurement, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C3/run_ctx.py** — corp la nivel de modul. Importuri: json, phonolab.context, phonolab.measurement, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C3/sens_c3.py** — corp la nivel de modul. Importuri: collections, json, phonolab.context, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C3/sim_report_c3.py** — ar1(7–10), user(11–14), rate(15–23), unbalanced(27–32), session(34–41), duration(44–49), heavy(52–56). Importuri: json, numpy, phonolab.context, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/amplitude.py** — quantize(22–26), clean_peaks(29–41). Importuri: collections, json, numpy, phonolab.context, phonolab.dataset, phonolab.measurement, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/amplitude_syn.py** — quantize(10–11), run(12–23). Importuri: json, numpy, phonolab.measurement, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/collin.py** — corp la nivel de modul. Importuri: json, numpy, phonolab.measurement, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/fragment.py** — summary(114–124). Importuri: collections, json, numpy, phonolab.context, phonolab.dataset, phonolab.measurement, phonolab.tracking, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/resolutions.py** — stats(17–41). Importuri: json, numpy, phonolab.measurement, phonolab.tracking, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/rho_f.py** — corp la nivel de modul. Importuri: json, numpy, phonolab.events, phonolab.measurement, phonolab.trajectory, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/signals.py** — tone(7–8), chirp(11–18), gated(21–24), signals(27–47), extra(50–53). Importuri: numpy. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/streamdiff.py** — walk(16–26). Importuri: collections, numpy, phonolab.causal, phonolab.measurement, phonolab.tracking, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-C5/track_ends.py** — predict(54–60). Importuri: collections, json, numpy, phonolab.context, phonolab.dataset, phonolab.measurement, phonolab.tracking, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D/run_events.py** — corp la nivel de modul. Importuri: phonolab.context, phonolab.stage_d, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D/run_stage_d.py** — corp la nivel de modul. Importuri: json, phonolab.context, phonolab.stage_d, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D3/bias_probe.py** — corp la nivel de modul. Importuri: collections, json, numpy, phonolab.cancellation, phonolab.stage_d, scipy.stats, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D3/d1_compare.py** — corp la nivel de modul. Importuri: collections, csv, json, numpy, phonolab.cancellation, phonolab.context, phonolab.contrasts, phonolab.decompose, phonolab.inference, phonolab.stage_d, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D3/run_stage_d3.py** — corp la nivel de modul. Importuri: json, phonolab.context, phonolab.stage_d, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D4/compare_d3_d4.py** — _open(10–18), _json(21–23), _features(26–28), _per_family(31–41), _summary(44–68), _labels(71–74). Importuri: collections, csv, gzip, io, json, phonolab.uncertainty, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D4/run_events_d4.py** — corp la nivel de modul. Importuri: phonolab.context, phonolab.stage_d, resource, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D4/run_stage_d4.py** — corp la nivel de modul. Importuri: json, phonolab.context, phonolab.stage_d, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D5/bench_one.py** — timed(17–21), stream(30–35). Importuri: json, numpy, phonolab.causal, phonolab.events, phonolab.measurement, phonolab.tracking, resource, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D5/compare_d1_d5.py** — _open(12–18), _json(21–23), _fam(26–30), per_family(33–40), summary(43–69), labels(72–75). Importuri: collections, csv, gzip, io, json, phonolab.uncertainty, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/etapa-D5/run_stage_d5.py** — corp la nivel de modul. Importuri: json, phonolab.context, phonolab.stage_d, sys, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/bench_checks.py** — corp la nivel de modul. Importuri: argparse, json, phonolab, phonolab.ast, phonolab.end_to_end, sys, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/diag.py** — specimens(8–23), prepared(25–31), terms_at(43–45). Importuri: numpy, phonolab.ast, phonolab.end_to_end, sys, test_end_to_end, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/drift.py** — corp la nivel de modul. Importuri: torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/fp.py** — row(4–7). Importuri: numpy, phonolab.validation. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/helpers.py** — specimens(5–20). Importuri: numpy, sys, test_end_to_end. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/paired.py** — corp la nivel de modul. Importuri: json, numpy, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/summarize.py** — corp la nivel de modul. Importuri: glob, json, numpy, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.1/twoclass.py** — corp la nivel de modul. Importuri: hashlib, json, numpy, phonolab, phonolab.end_to_end, pickle, sys, test_end_to_end, torch. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py** — corp la nivel de modul. Importuri: json, pathlib, phonolab, phonolab.state, sys, tempfile. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm.py** — corp la nivel de modul. Importuri: phonolab.ast, phonolab.end_to_end, sys, test_end_to_end. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/return_shapes.py** — shapes(5–20), own_returns(22–33). Importuri: ast, pathlib, sys. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py** — corp la nivel de modul. Importuri: fake_cuda, json, pathlib, phonolab, phonolab.state, sys, tempfile, traceback. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/before_after.py** — corp la nivel de modul. Importuri: json, numpy, pathlib, phonolab, phonolab.end_to_end, phonolab.state, sys, tempfile, test_end_to_end, time. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/precision_probe.py** — corp la nivel de modul. Importuri: json, numpy, phonolab.end_to_end, sys, test_end_to_end. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py** — ro(7–8), case(11–16). Importuri: numpy, phonolab.end_to_end, phonolab.fourier, phonolab.invariance, phonolab.optimize, phonolab.recognize, sys, test_end_to_end, test_export, traceback, warnings. Importatori nominali: niciunul identificat.
* **docs/rezultate-2.1/remediere-2.6.2/timing.py** — corp la nivel de modul. Importuri: json, pathlib, phonolab, phonolab.end_to_end, statistics, sys, test_end_to_end, time. Importatori nominali: niciunul identificat.
* **phonolab/__init__.py** — corp la nivel de modul. Importuri: niciunul. Importatori nominali: bench/objective_audit.py, docs/rezultate-2.1/etapa-1/repro.py, docs/rezultate-2.1/etapa-1/stepcost.py, docs/rezultate-2.1/etapa-1/timing.py, docs/rezultate-2.1/etapa-2/classic_worst_pair.py, docs/rezultate-2.1/etapa-2/profile_step.py, docs/rezultate-2.1/etapa-5/engine_bench.py, docs/rezultate-2.1/etapa-6/stft_bench.py, docs/rezultate-2.1/etapa-C2/before_after.py, docs/rezultate-2.1/etapa-C2/bench_c2.py, docs/rezultate-2.1/etapa-C3/repro_c3.py, docs/rezultate-2.1/remediere-2.6.1/bench_checks.py, docs/rezultate-2.1/remediere-2.6.1/twoclass.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py, docs/rezultate-2.1/remediere-2.6.2/before_after.py, docs/rezultate-2.1/remediere-2.6.2/timing.py, phonolab/causal.py, phonolab/cli.py, phonolab/dataset_audit.py, phonolab/doctor.py, phonolab/failures.py, phonolab/jointbench.py, phonolab/measure_run.py, phonolab/measurement.py, phonolab/negatives.py, phonolab/optimize.py, phonolab/research.py, phonolab/speakers.py, phonolab/state.py, phonolab/tracking.py, tests/test_hardware_remediation.py, tests/test_incremental.py, tests/test_maxwell.py, tests/test_pipeline.py, tests/test_pipeline_overlap.py, tests/test_research_audit.py, tests/test_stage_c.py, tests/test_stage_c2.py, tests/test_stage_c3.py, tests/test_stage_c5.py, tests/test_stage_c_context.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py, tests/test_symbolic.py.
* **phonolab/__main__.py** — corp la nivel de modul. Importuri: .cli. Importatori nominali: niciunul identificat.
* **phonolab/ast.py** — FormulaError(19–20), Node(24–91), Node.__post_init__(30–38), Node._identity(40–48), Node.__eq__(50–51), Node.__hash__(53–54), Node.to_dict(56–69), Node.from_dict(72–78), Node.inputs(80–83), Node.__str__(85–91), leaf(94–97), constant(100–109), parameter(112–115), Spec(119–136), Spec.__post_init__(128–136), operator_descriptor(161–177), _index(180–184), _require(187–189), operation_spec(192–282), infer(285–342), infer.inspect(298–334), _broadcast_logical(345–352), _apply(355–460), evaluate(463–561), evaluate.walk(508–549), value_and_grad(564–630), value_and_grad.walk(590–614), _tangent(633–742), evaluate_many(745–892), evaluate_many.visit(769–786), evaluate_many.kernel(819–838), evaluate_many.execute(840–862). Importuri: .failures, __future__, collections, contextlib, dataclasses, math, numbers, numpy, typing. Importatori nominali: bench/decision_audit.py, bench/objective_audit.py, bench/optimizer_benchmark.py, docs/rezultate-2.1/etapa-1/repro.py, docs/rezultate-2.1/etapa-1/stepcost.py, docs/rezultate-2.1/etapa-1/timing.py, docs/rezultate-2.1/etapa-2/classic_worst_pair.py, docs/rezultate-2.1/etapa-2/profile_step.py, docs/rezultate-2.1/remediere-2.6.1/bench_checks.py, docs/rezultate-2.1/remediere-2.6.1/diag.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm.py, phonolab/cli.py, phonolab/config.py, phonolab/distill.py, phonolab/doctor.py, phonolab/end_to_end.py, phonolab/enumerate.py, phonolab/experiments.py, phonolab/export.py, phonolab/features.py, phonolab/jointbench.py, phonolab/optimize.py, phonolab/provenance.py, phonolab/recognize.py, phonolab/research.py, phonolab/simplify.py, phonolab/tuning.py, tests/test_distill.py, tests/test_end_to_end.py, tests/test_export.py, tests/test_gradient_audit.py, tests/test_optimize.py, tests/test_research_audit.py, tests/test_simplify.py, tests/test_symbolic.py.
* **phonolab/audio_fingerprint.py** — fingerprint(46–67), frames_for(70–72), _popcount(75–80), FingerprintSet(84–121), FingerprintSet.build(92–97), FingerprintSet.record(99–101), FingerprintSet.__len__(103–104), FingerprintSet.save(106–107), FingerprintSet.load(110–112), FingerprintSet.verifiable(114–121), FingerprintIndex(124–180), FingerprintIndex.__init__(127–133), FingerprintIndex.matches(135–166), FingerprintIndex._verify(168–180). Importuri: __future__, dataclasses, math, numpy, scipy.signal. Importatori nominali: phonolab/dataset_audit.py.
* **phonolab/augment.py** — Augmentation(50–166), Augmentation.audio_records(60–61), Augmentation.labels(64–67), Augmentation.phoneme(70–71), Augmentation.speaker(74–75), Augmentation.speakers(78–79), Augmentation.source(82–83), Augmentation.sources(86–87), Augmentation.source_aliases(90–91), Augmentation.origin_ids(94–95), Augmentation.group(98–99), Augmentation.condition(102–108), Augmentation.emotion(111–112), Augmentation.split(115–116), Augmentation.synthetic(119–120), Augmentation.origin(123–124), Augmentation.origin_evidence(127–128), Augmentation.background(131–132), Augmentation.provider(135–136), Augmentation.language(139–140), Augmentation.sample_rate(143–144), Augmentation.file_hash(147–148), Augmentation.pcm_hash(151–153), Augmentation.source_client_id(156–157), Augmentation.metadata(160–163), Augmentation.load(165–166), _expansions(169–191), _validate_recipe(194–211), _json_digest(214–217), _Partners(220–261), _Partners.__init__(225–232), _Partners._key(235–237), _Partners.select(239–261), plan_augmentations(264–309), generate_augmentations(312–317), read_example(320–321), _rms(324–326), _db(329–330), _channels(333–337), _noise(340–360), _stretch(363–388), _mix(391–403), _render(406–476). Importuri: .dataset, __future__, bisect, collections, dataclasses, hashlib, itertools, json, math, numpy, pathlib, scipy, typing, warnings. Importatori nominali: phonolab/research.py, tests/test_dataset.py.
* **phonolab/benchcorpus.py** — CorpusSpec(27–48), CorpusSpec.__post_init__(42–48), Utterance(52–60), _envelopes(63–79), _amplitude(82–85), _voice(88–110), _apply_condition(113–123), generate(126–169), write_dataset(172–200). Importuri: __future__, csv, dataclasses, numpy, pathlib, scipy.io. Importatori nominali: tests/test_integrity.py.
* **phonolab/cancellation.py** — split_units(44–50), evaluate(57–70), cancelled_inputs(73–82), _unit_effects(85–98), fit_lambda(101–104), fit_lambda_se(107–133), median_se(136–157), _shares(160–163), rank_normal(166–174), _both(177–182), fit_coefficients(185–199), discover(202–286), discover.judge(213–216), testable_on_held_out(289–297), select(300–323), search(326–341), confirm(344–460), validation_independence(470–480), reliability_split(483–519). Importuri: .decompose, .grammar, .inference, __future__, collections, hashlib, math, numpy, scipy.stats. Importatori nominali: docs/rezultate-2.1/etapa-D3/bias_probe.py, docs/rezultate-2.1/etapa-D3/d1_compare.py, phonolab/contrasts.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, tests/test_stage_d.py, tests/test_stage_d2.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/causal.py** — _PairMoments(74–193), _PairMoments.__init__(79–85), _PairMoments._grow(90–97), _PairMoments._slot(99–114), _PairMoments.update(116–155), _PairMoments.confirm(157–163), _PairMoments.entry(165–179), _PairMoments.release(181–189), _PairMoments.active(192–193), _TrackState(198–235), _TrackState.__init__(201–232), _TrackState.column_set(234–235), _ResolutionState(238–825), _ResolutionState.__init__(239–282), _ResolutionState.ingest(285–349), _ResolutionState._history(351–356), _ResolutionState._emit_region(358–363), _ResolutionState._line_fit_later(365–372), _ResolutionState._line_fit_later.compute(367–371), _ResolutionState._residual_frame_start(375–380), _ResolutionState.available_sample(382–393), _ResolutionState.ready(395–404), _ResolutionState._nearest_long(406–417), _ResolutionState._cross_evidence(419–436), _ResolutionState.finalize(438–474), _ResolutionState._add_point(476–547), _ResolutionState._inflection(549–569), _ResolutionState._phase(571–578), _ResolutionState._resolve_phase(580–591), _ResolutionState._envelope_crossing(594–598), _ResolutionState._try_onset(600–627), _ResolutionState._track_done(629–632), _ResolutionState._done_sample(634–640), _ResolutionState._offset_rows(642–646), _ResolutionState._complete(648–701), _ResolutionState._emit_relation(703–720), _ResolutionState._emit_points(722–735), _ResolutionState.advance(738–763), _ResolutionState._trim(765–816), _ResolutionState.retained(818–825), CausalEngine(830–911), CausalEngine.__init__(833–846), CausalEngine._empty(849–850), CausalEngine._emit(852–856), CausalEngine.ingest(858–871), CausalEngine.advance(873–880), CausalEngine.finish(882–885), CausalEngine.drain(887–889), CausalEngine.retained(891–892), CausalEngine.unresolved(895–896), CausalEngine.ambiguous(899–900), CausalEngine.cross_resolution(902–904), CausalEngine.describe(906–911), assemble(914–952), _track_dict(955–980), describe_causal(985–993), StreamAnalyzer(998–1120), StreamAnalyzer.__init__(1011–1026), StreamAnalyzer._start(1028–1038), StreamAnalyzer.push(1040–1075), StreamAnalyzer.restart(1077–1084), StreamAnalyzer.finish(1086–1087), StreamAnalyzer.drain(1089–1093), StreamAnalyzer.describe(1095–1097), StreamAnalyzer.all_peaks(1099–1102), StreamAnalyzer.tracks(1104–1105), StreamAnalyzer.analysis_view(1107–1115), StreamAnalyzer.retained(1117–1120), StreamFrames(1123–1162), StreamFrames.__init__(1128–1155), StreamFrames.bin_hz(1158–1159), StreamFrames.peaks(1161–1162), _walk(1167–1195), compare_descriptions(1198–1203), available_before(1206–1234). Importuri: .fourier, .measurement, .tracking, .{crossres}, __future__, bisect, collections, math, numpy. Importatori nominali: docs/rezultate-2.1/etapa-C2/bench_c2.py, docs/rezultate-2.1/etapa-C5/streamdiff.py, docs/rezultate-2.1/etapa-D5/bench_one.py, phonolab/measure_audit.py, phonolab/tracking.py, tests/test_stage_c2.py, tests/test_stage_c5.py, tests/test_stage_c_fixes.py.
* **phonolab/cli.py** — _non_negative(23–27), _positive(30–34), _csv(37–38), _operators(41–48), _mapping(51–57), _augmentation(60–61), _hardware(64–66), _add_hardware(69–75), _add_run(78–81), _add_discovery(84–99), _add_source(102–104), parser(107–476), _config(479–498), _print(501–502), utf8_streams(505–524), _verify(527–558), _spectrum(561–576), _stream(579–619), main(622–964). Importuri: .ast, .config, .context, .coverage, .dataset, .dataset_audit, .doctor, .experiments, .export, .fourier, .hardware, .measure_audit, .measure_run, .measurement, .negatives, .pipeline, .recognize, .research, .speakers, .stage_d, .stage_d_audit, .state, .surface_audit, .textmap, .tuning, .{__version__}, .{jointbench}, argparse, dataclasses, json, numpy, pathlib, sounddevice, sys. Importatori nominali: docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py, docs/rezultate-2.1/remediere-2.6.2/before_after.py, phonolab/__main__.py, phonolab/doctor.py, tests/test_hardware_remediation.py, tests/test_incremental.py, tests/test_pipeline.py, tests/test_pipeline_overlap.py, tests/test_research_audit.py, tests/test_stage_b.py, tests/test_stage_c.py, tests/test_stage_c2.py, tests/test_stage_c_context.py, tests/test_stage_d.py.
* **phonolab/config.py** — window_order(16–42), number_grid(45–52), ResearchConfig(56–203), ResearchConfig.__post_init__(100–130), ResearchConfig.to_dict(132–139), ResearchConfig.to_dict.arrays(133–138), ResearchConfig.from_saved(142–164), ResearchConfig.dataset_options(166–168), ResearchConfig.domain_inputs(170–203). Importuri: .ast, .features, dataclasses, decimal, itertools, unicodedata. Importatori nominali: phonolab/cli.py, phonolab/experiments.py, phonolab/research.py.
* **phonolab/context.py** — ContextError(57–58), ContextLeakError(61–62), Segment(66–123), Segment.segment_id(95–96), Segment.speaker_unit(99–100), Segment.source_record_id(103–104), Segment.duration_s(107–108), Segment.start_s(111–112), Segment.end_s(115–116), Segment.metadata(118–123), ContextCorpus(127–139), ContextCorpus.by_source(135–139), check_inputs(142–148), FeatureView(151–167), FeatureView.__init__(154–157), FeatureView.__getitem__(159–161), FeatureView.__iter__(163–164), FeatureView.__len__(166–167), _mono(170–176), pcm_identity(179–192), samples_sha256(195–196), _read_table(199–203), _base_symbol(206–209), _locate(212–227), _identity_confidence(230–238), load_context(241–355), load_context.exclude(272–278), admissibility(358–369), measurement_key(374–382), _measure_source(385–406), measure_producer(413–418), MeasureCache(421–471), MeasureCache.__init__(427–438), MeasureCache.verify_producer(440–445), MeasureCache.close(447–448), MeasureCache.get(450–457), MeasureCache.put(459–468), MeasureCache.count(470–471), ContextTable(475–516), ContextTable.column(490–492), ContextTable.support_column(494–495), ContextTable.rows(497–500), ContextTable.save(502–507), ContextTable.load(510–516), measure_context(519–615), measure_context.save(562–567), verify_provenance(626–707), _base(712–714), compare_modes(717–749), _rank_correlation(752–756), _refuse_test(759–761), _benjamini_hochberg(764–771), _holm(774–780), _one_way_p(783–795), _demean(805–812), _cluster_sums(815–818), _residual_lag1(821–828), neighbour_effect(831–1023), neighbour_effect.robust(942–947), neighbour_effect.wald(949–951), neighbour_effect.effect(984–993), _cluster_field(1026–1048), context_dependence(1051–1178), context_dependence.centre(1095–1100), context_dependence.summarise(1143–1154), jsonable(1181–1195), explore_parameters(1198–1218). Importuri: .dataset, .measurement, .provenance, .speakers, .surfaces, .tracking, __future__, collections, concurrent.futures, csv, dataclasses, hashlib, json, math, numpy, pathlib, scipy.stats, sqlite3, typing, unicodedata. Importatori nominali: docs/rezultate-2.1/etapa-C2/analyze_c2.py, docs/rezultate-2.1/etapa-C2/analyze_c2b.py, docs/rezultate-2.1/etapa-C2/before_after.py, docs/rezultate-2.1/etapa-C2/run_ctx.py, docs/rezultate-2.1/etapa-C3/analyze_c3.py, docs/rezultate-2.1/etapa-C3/repro_c3.py, docs/rezultate-2.1/etapa-C3/run_ctx.py, docs/rezultate-2.1/etapa-C3/sens_c3.py, docs/rezultate-2.1/etapa-C3/sim_report_c3.py, docs/rezultate-2.1/etapa-C5/amplitude.py, docs/rezultate-2.1/etapa-C5/fragment.py, docs/rezultate-2.1/etapa-C5/track_ends.py, docs/rezultate-2.1/etapa-D/run_events.py, docs/rezultate-2.1/etapa-D/run_stage_d.py, docs/rezultate-2.1/etapa-D3/d1_compare.py, docs/rezultate-2.1/etapa-D3/run_stage_d3.py, docs/rezultate-2.1/etapa-D4/run_events_d4.py, docs/rezultate-2.1/etapa-D4/run_stage_d4.py, docs/rezultate-2.1/etapa-D5/run_stage_d5.py, phonolab/cli.py, phonolab/decompose.py, phonolab/stage_d.py, phonolab/surface_audit.py, tests/test_stage_c2.py, tests/test_stage_c3.py, tests/test_stage_c_context.py, tests/test_stage_d5.py.
* **phonolab/contrasts.py** — _bh_mask(49–61), cell_means(64–84), contrasts(87–124), analyze_contrasts(127–225), analyze_contrasts.find(180–184), _auc(228–235), _histograms(238–250), exclusivity(253–384), exclusivity.share(314–319), exclusivity.rest_share(321–323), exclusivity.label_units_of(352–353), rare_label_evidence(387–416), _sensitive(419–420), complementary_cover(423–443), _common_pair_tests(446–479), verify_cover(482–562), paths(565–667), paths.phase_class(589–590), paths.acoustic_of(592–597). Importuri: .cancellation, .decompose, .grammar, .surfaces, __future__, collections, math, numpy, scipy.stats, warnings. Importatori nominali: docs/rezultate-2.1/etapa-D3/d1_compare.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/corpus_links.py** — CorpusLinkError(57–58), Tier(64–67), TextGrid(71–74), _decode_text(77–85), parse_textgrid(91–129), parse_textgrid.take(105–110), _choose_tiers(132–152), _find(157–164), _stem(167–170), _recordings(173–182), _textgrids(185–192), _state_associations(197–259), _state_associations.kinds(207–220), _state_associations.shallow_strings(222–229), _state_associations.note(231–239), _state_associations.walk(241–256), _read_table(264–274), _detect_columns(277–349), _detect_columns.fraction(282–284), _detect_columns.segment_of(286–292), recover_corpus_links(354–644), recover_corpus_links.grid_tier(393–395), _time_unit(647–685). Importuri: .dataset, .speakers, __future__, collections, csv, dataclasses, json, numpy, pathlib, re, typing. Importatori nominali: phonolab/speakers.py, tests/test_stage_b_fixes.py.
* **phonolab/coverage.py** — CoverageRule(41–48), window_s(51–56), states_with_exclusion(59–68), family_key(71–77), coverage_tables(80–120), _bin(123–129), _rates(132–144), selection_effects(147–167), selection_summary(170–178). Importuri: .events, .surfaces, __future__, collections, dataclasses, math, numpy, re, scipy.stats. Importatori nominali: phonolab/cli.py, phonolab/stage_d.py.
* **phonolab/crossres.py** — pack(97–102), unpack(105–106), combined(109–119), flag_of(122–128), tolerance(131–135), sinusoid_frame(138–145), line_fit(148–168), LobeResidual(171–268), LobeResidual.__init__(177–192), LobeResidual._reserve(194–202), LobeResidual.add_frame(204–230), LobeResidual.segment(232–244), LobeResidual.peaks_near(246–255), LobeResidual.trim(257–268), resolution_bins(272–286), LongFrame(289–378), LongFrame.__init__(297–322), LongFrame.single(325–328), LongFrame.stationary(330–337), LongFrame._interval_stationary(339–378), residual_spectra(381–386), stationary_lines(389–422), _symmetric(425–444), classify(447–480), _residual_status(483–536), crossing(539–541). Importuri: .measurement, __future__, bisect, functools, numpy. Importatori nominali: phonolab/causal.py, phonolab/events.py, phonolab/tracking.py, tests/test_stage_c5.py.
* **phonolab/dataset.py** — Audio(46–81), Audio.channels(69–70), Audio.frames(73–74), Audio.normalized(76–81), Issue(85–89), DatasetError(92–95), DatasetError.__init__(93–95), Record(99–162), Record.file(128–129), Record.labels(132–135), Record.synthetic(138–139), Record.language(142–143), Record.provider(146–147), Record.speakers(150–151), Record.sources(154–155), Record.origin_ids(158–159), Record.load(161–162), Dataset(166–192), Dataset.by_split(172–174), Dataset.labels(177–178), Dataset.speakers(181–182), Dataset.speaker_units(185–187), Dataset.provenance_counts(190–192), _nfc(195–196), _label_map(199–221), _token(224–225), _provider(228–232), _common_voice(235–241), _declaration(244–256), _background(259–263), _declared_unit(266–273), _declared_origin(276–287), _origin(290–305), normalize_split(308–312), _wav_format(315–343), pcm_full_scale(349–355), pcm_from_full_scale(358–362), read_audio(365–393), resample_audio(396–414), pcm_digest(417–426), _read_table(429–447), _file_name(450–456), _source_key(459–470), _metadata_issue(473–491), _Groups(494–518), _Groups.__init__(497–499), _Groups.root(501–505), _Groups.connect(507–512), _Groups.components(514–518), split_labels(521–531), _read_root(534–612), _split_capacities(615–623), _assign_splits(626–717), _assign_splits.priority(695–701), load_dataset(720–758), load_dataset.file_order(744–748), make_synthetic_dataset(761–815). Importuri: __future__, collections, csv, dataclasses, hashlib, json, math, numpy, pathlib, random, re, scipy.io, scipy.signal, struct, typing, unicodedata. Importatori nominali: docs/rezultate-2.1/etapa-C5/amplitude.py, docs/rezultate-2.1/etapa-C5/fragment.py, docs/rezultate-2.1/etapa-C5/track_ends.py, phonolab/augment.py, phonolab/cli.py, phonolab/context.py, phonolab/corpus_links.py, phonolab/dataset_audit.py, phonolab/experiments.py, phonolab/fourier.py, phonolab/measure_run.py, phonolab/negatives.py, phonolab/recognize.py, phonolab/research.py, phonolab/speakers.py, phonolab/stage_d.py, tests/test_dataset.py, tests/test_integrity.py, tests/test_pipeline.py, tests/test_stage_b.py, tests/test_stage_b_fixes.py, tests/test_stage_c.py, tests/test_stage_c_fixes.py.
* **phonolab/dataset_audit.py** — zero_error_bound(60–62), _db(65–66), _quality(69–101), _quantiles(104–109), _robust_outliers(112–123), _person(126–127), _stats(130–134), _load_previous(137–147), _source_refs(150–157), audit_dataset(160–255), _identity(258–274), _leakage(277–294), _leakage.spanning(278–284), _labels(297–314), _quality_per_label(317–323), _conditions(326–337), _negatives(340–357), _independence(360–379), _state(382–383), _content_leakage(386–402), _previous_use(405–473), _markdown(476–501), _previous_markdown(504–514). Importuri: .audio_fingerprint, .dataset, .speakers, .{STRATEGY_STAGE, __version__}, __future__, collections, csv, json, math, numpy, pathlib, typing. Importatori nominali: bench/speakers_benchmark.py, phonolab/cli.py, tests/test_stage_b.py, tests/test_stage_b_fixes.py.
* **phonolab/decompose.py** — Design(52–76), Design.__post_init__(65–69), Design.subset(71–73), Design.__len__(75–76), _dummies(79–89), _inverse(95–105), _demean(108–115), _orthonormal(118–122), _basis(125–135), _Models(138–151), _Models.__init__(141–143), _Models.__contains__(145–146), _Models.__missing__(148–151), Projector(154–220), Projector.__init__(157–200), Projector.__init__.stack(171–173), Projector.__init__.absorbed(175–176), Projector.__init__.plain(178–179), Projector.group_count(202–206), Projector.rank(208–210), Projector.rss(212–220), _shares(223–307), _components(310–344), _cached_projector(347–354), decompose(357–438), classify(441–476). Importuri: .context, __future__, collections, dataclasses, hashlib, math, numpy. Importatori nominali: docs/rezultate-2.1/etapa-D3/d1_compare.py, phonolab/cancellation.py, phonolab/contrasts.py, phonolab/inference.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, tests/test_stage_d.py, tests/test_stage_d3.py.
* **phonolab/distill.py** — _scores(20–26), _weights(29–39), _logits(42–44), _projection(47–51), DistillationResult(55–161), DistillationResult.__post_init__(64–78), DistillationResult.expression(81–82), DistillationResult.dependencies(85–86), DistillationResult.predict_logits(88–108), DistillationResult.predict_scores(110–111), DistillationResult.fidelity(113–119), DistillationResult.to_decision_rule(121–129), DistillationResult.to_dict(131–143), DistillationResult.from_dict(146–161), _fidelity(164–184), _normalize(187–197), _fit_sparse(200–239), distill_teacher(242–396), distill_teacher.candidates(306–319). Importuri: .ast, .enumerate, .recognize, __future__, dataclasses, itertools, numpy, scipy.special, typing. Importatori nominali: phonolab/experiments.py, tests/test_distill.py.
* **phonolab/doctor.py** — _check(44–54), _relative(57–59), _frames(62–63), _torch_rfft(66–91), _matmul_throughput(94–117), _bandwidth(120–140), _row_store(143–163), _specimens(166–184), _joint(187–201), _joint_parity(204–220), _joint_profile(223–228), _research_end_to_end(240–312), _fft_pipeline(315–341), _incremental_fourier(344–376), _cupy_checks(379–420), _cupy_checks.fft_check(394–404), _cupy_checks.kernel_check(406–412), _cupy_checks.pipeline_check(414–416), run(423–505). Importuri: .ast, .end_to_end, .fourier, .hardware, .incremental, .state, .{__version__}, .{cli}, __future__, contextlib, cupy, io, json, numpy, pathlib, platform, scipy, tempfile, time, torch, traceback. Importatori nominali: docs/rezultate-2.1/remediere-2.6.2/before_after.py, docs/rezultate-2.1/remediere-2.6.2/timing.py, phonolab/cli.py, tests/test_incremental.py, tests/test_maxwell.py, tests/test_pipeline_overlap.py, tests/test_research_audit.py.
* **phonolab/end_to_end.py** — JointConfig(64–219), JointConfig.__post_init__(150–208), JointConfig.rows_per_update(211–212), JointConfig.to_dict(214–219), _TorchArray(222–291), _TorchArray.__init__(230–236), _TorchArray.asarray(238–247), _TorchArray.linspace(249–250), _TorchArray.concatenate(252–253), _TorchArray.stack(255–256), _TorchArray.norm(258–259), _TorchArray.clip(261–262), _TorchArray.take_along_axis(264–265), _TorchArray.matmul(267–269), _TorchArray.einsum(271–275), _TorchArray.maximum(277–278), _TorchArray.diagonal(280–281), _TorchArray.trace(283–284), _TorchArray.imag(286–287), _TorchArray.__getattr__(289–291), _matmul(294–295), _stats(298–315), _axis_warp(318–329), _linear_sample(332–341), _cubic_sample(344–367), _law(370–403), JointTransform(410–438), JointTransform.apply(413–420), JointTransform.to_dict(422–423), JointTransform.from_dict(426–438), JointFit(442–446), tapered_pcm_frames(449–470), _torch_evaluate(473–494), _torch_evaluate.evaluate(476–492), _torch_model_features(497–501), smooth_worst(508–514), _torch_devices(533–581), _apply_hardware_profile(584–599), _pair_indices(602–609), _select_rows(612–633), _nested_variance(640–667), tied_extreme(670–687), _class_geometry(690–698), _representation_terms(701–744), _decision_worst_pair(747–768), _RowStore(775–876), _RowStore.__init__(784–805), _RowStore._dtype(807–810), _RowStore._to_tensor(812–830), _RowStore.fetch(832–872), _RowStore._pin(875–876), SpillPool(879–941), SpillPool.__init__(889–895), SpillPool.append(897–917), SpillPool.result(919–928), SpillPool.report(930–931), SpillPool.close(933–941), _host(944–945), _record_batches(948–996), _group_of(1003–1011), _block_of(1014–1015), _Member(1018–1144), _Member.__init__(1019–1078), _Member._new(1080–1088), _Member.shard_features(1091–1093), _Member.shard_features_with_spectra(1095–1097), _Member._shard(1099–1110), _Member.logits(1112–1117), _Member.snapshot(1119–1123), _Member.restore(1125–1130), _Member.all_parameters(1132–1138), _Member.clamp(1140–1144), _data_identity(1151–1161), _Engine(1164–1634), _Engine.__init__(1167–1349), _Engine.__init__.encode(1225–1229), _Engine.__init__.balanced(1282–1287), _Engine._tensors(1351–1359), _Engine.build_store(1361–1365), _Engine.share_inputs(1368–1379), _Engine.fetch_inputs(1381–1399), _Engine._fetch_inputs(1401–1413), _Engine.features(1415–1417), _Engine.features_with_pcm(1419–1429), _Engine.features_with_spectra(1431–1434), _Engine._evaluate_features(1436–1457), _Engine.terms(1460–1542), _Engine.total(1544–1548), _Engine.chunks(1550–1564), _Engine.batch_objective(1566–1625), _Engine.evaluate(1627–1630), _Engine.all_features(1632–1634), _optimizer(1641–1671), _schedule(1674–1681), _save_checkpoint(1684–1689), _load_checkpoint(1692–1693), _is_oom(1696–1698), _compare_directional(1708–1754), _gradient_checks(1757–1858), _gradient_checks.objective(1767–1769), _gradient_checks.at(1798–1804), _gradient_checks.along(1816–1824), _gradient_checks.perturbed(1837–1853), _gradient_checks.perturbed.patched(1842–1846), _verify_gradients(1861–1896), gradient_verification_summary(1899–1916), representation_report(1919–1972), pair_changes(1975–1995), _invariance(1998–2021), _representation(2024–2054), fit_joint(2061–2074), _EveryFormulaFailed(2077–2082), _EveryFormulaFailed.__init__(2080–2082), fit_joint_many(2085–2155), _prepare(2158–2230), _prepare.isolate(2175–2178), _initialize_member(2233–2272), _set_precision(2275–2279), _precision_probe(2282–2317), _prepare_rest(2320–2426), _plan(2429–2473), _probe_learning_rate(2476–2539), _probe_learning_rate.trial(2494–2507), _probe_learning_rate.best(2509–2512), _coverage(2542–2576), _coverage.summary(2549–2554), _train(2579–2798), _train.fail(2583–2589), _accumulate_average(2801–2812), _restart(2815–2836), _update(2839–2945), _update.accumulate(2852–2869), _update.closure(2872–2875), _payload(2948–2964), _finish(2967–3001), _thin(3004–3009), _decision_is_constant(3012–3019), _convex_decision(3022–3057), _convergence(3060–3092), engine_default_plateau(3095–3096), _finish_evaluation(3099–3212). Importuri: .ast, .failures, .fourier, .hardware, .invariance, .optimize, .pipeline, __future__, dataclasses, hashlib, math, numpy, pathlib, shutil, tempfile, time, torch, typing. Importatori nominali: bench/decision_audit.py, bench/objective_audit.py, bench/optimizer_benchmark.py, docs/rezultate-2.1/etapa-1/repro.py, docs/rezultate-2.1/etapa-1/stepcost.py, docs/rezultate-2.1/etapa-1/timing.py, docs/rezultate-2.1/etapa-2/classic_worst_pair.py, docs/rezultate-2.1/etapa-2/profile_step.py, docs/rezultate-2.1/remediere-2.6.1/bench_checks.py, docs/rezultate-2.1/remediere-2.6.1/diag.py, docs/rezultate-2.1/remediere-2.6.1/twoclass.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py, docs/rezultate-2.1/remediere-2.6.2/before_after.py, docs/rezultate-2.1/remediere-2.6.2/precision_probe.py, docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py, docs/rezultate-2.1/remediere-2.6.2/timing.py, phonolab/doctor.py, phonolab/jointbench.py, phonolab/recognize.py, phonolab/research.py, tests/test_end_to_end.py, tests/test_gradient_audit.py, tests/test_hardware_remediation.py, tests/test_maxwell.py, tests/test_optimizer_audit.py, tests/test_research_audit.py.
* **phonolab/enumerate.py** — _Key(20–25), _Rule(29–33), _Group(37–50), _Group.append(45–50), _pair_rank(53–54), _pair_unrank(57–64), FormulaSpace(67–254), FormulaSpace.__init__(74–145), FormulaSpace._group(147–151), FormulaSpace._add(153–178), FormulaSpace.unrank(180–184), FormulaSpace._unrank_group(186–200), FormulaSpace.rank(202–208), FormulaSpace._rank_group(210–232), FormulaSpace.iter(234–238), FormulaSpace.__iter__(240–241), FormulaSpace.coverage(243–254). Importuri: .ast, __future__, bisect, dataclasses, math, numbers, typing. Importatori nominali: phonolab/distill.py, phonolab/research.py, tests/test_simplify.py, tests/test_symbolic.py.
* **phonolab/events.py** — _piece_scatter(209–225), _thirds(228–233), _independent(236–243), _directions(246–269), _wrap(272–273), _phase_residuals(276–282), _sd_points(285–288), _band_index(291–295), _components(300–383), _split(386–389), _common(392–394), _crossings(397–416), _clusters(419–435), _bands(438–469), _empty_entry(472–480), segment_events(483–537), measure_events(540–556), parse_feature(561–594), _detrended(597–598), _corr(601–604), _order3(607–622), _events_of(625–638), pair_relations(641–714), _common_all(717–723), _worst_sd(726–730), group_series(733–805), group_relations(808–960), group_candidates(963–1016), relation_trajectories(1019–1050), _spans_overlap(1067–1069), _required_window(1072–1077), entry_window(1080–1082), _window_shape(1085–1094), _long_window_prediction(1097–1148), _trajectory_test(1151–1171), _verdict(1174–1178), _coherent_test(1181–1243), _group_check(1246–1326), _group_state(1329–1333), _interpretations(1336–1356), _match(1359–1521), _match.root(1459–1463), _power_mean(1524–1527), _doubtful(1530–1537), selections(1540–1563), _trajectory_table(1572–1577), entry_dynamics(1580–1600), _edge_bounds(1603–1617), segment_features(1620–1851), segment_features.relation(1660–1665), segment_features.emit(1784–1787), segment_features.verification(1789–1792), implied_absent(1854–1861), aggregated_unit(1874–1880), feature_units(1883–1907), _group_base(1910–1912), _alt_base(1915–1917), events_key(1922–1929), _pack(1932–1944), _unpack(1947–1954), GroupLedger(1957–2032), GroupLedger.__init__(1969–1976), GroupLedger._op(1978–1981), GroupLedger._set_op(1983–1986), GroupLedger.plan(1988–1998), GroupLedger.begin(2000–2001), GroupLedger.finish(2003–2006), GroupLedger.cursor(2008–2011), GroupLedger.set_cursor(2013–2018), GroupLedger.get(2020–2023), GroupLedger.put(2025–2029), GroupLedger.close(2031–2032), events_producer(2040–2046), EventCache(2049–2084), EventCache.__init__(2056–2064), EventCache.verify_producer(2066–2070), EventCache.get(2072–2074), EventCache.put(2076–2078), EventCache.count(2080–2081), EventCache.close(2083–2084). Importuri: .crossres, .harmonics, .measurement, .provenance, .surfaces, .tracking, .trajectory, __future__, hashlib, io, itertools, json, math, numpy, pathlib, re, sqlite3, typing. Importatori nominali: docs/rezultate-2.1/etapa-C5/rho_f.py, docs/rezultate-2.1/etapa-D5/bench_one.py, phonolab/coverage.py, phonolab/grammar.py, phonolab/harmonics.py, phonolab/phase_audit.py, phonolab/resolution_study.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, phonolab/trajectory.py, phonolab/uncertainty.py, tests/test_stage_d.py, tests/test_stage_d2.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/experiments.py** — ablate(27–63), _outer_group(66–71), nested(74–124), extract_student(127–213), extract_student.inputs_and_scores(145–167), extract_student.scalar_proposals(171–182). Importuri: .ast, .config, .dataset, .distill, .export, .protocol, .recognize, .research, .state, .validation, dataclasses, itertools, numpy, pathlib, time. Importatori nominali: phonolab/cli.py.
* **phonolab/export.py** — ExportError(27–28), _json(31–32), _atomic_write(35–45), load_model(48–67), _python(70–93), _double(96–100), _c_initializer(103–109), _array(112–113), _artifact_string(116–117), _c_background(120–121), _c_scale(124–127), _c_target(130–131), _c_string(134–135), _native_shape(240–241), _concat_components(244–247), _CCompiler(250–565), _CCompiler.__init__(251–269), _CCompiler.kind(271–275), _CCompiler.emit(277–285), _CCompiler.hop(287–290), _CCompiler.bin(292–305), _CCompiler.coefficient(307–334), _CCompiler.source(336–374), _CCompiler.node(376–391), _CCompiler.operation(394–432), _CCompiler.render(434–565), _kernel(568–576), _affine(579–606), _integer_literal(609–610), _fixed(613–830), export_model(833–861). Importuri: .ast, .features, .fourier, .recognize, __future__, dataclasses, fractions, hashlib, json, math, numpy, os, pathlib, tempfile, typing, zlib. Importatori nominali: phonolab/cli.py, phonolab/experiments.py, tests/test_export.py, tests/test_hardware_remediation.py, tests/test_pipeline.py.
* **phonolab/failures.py** — Rejection(28–29), InsufficientData(32–33), is_mathematical(40–41), _frames(44–45), fingerprint(48–54), software_error_report(57–71), record_failure(74–95), SystematicSoftwareError(98–106), SystematicSoftwareError.__init__(101–106), SoftwareErrorMonitor(109–138), SoftwareErrorMonitor.__init__(112–117), SoftwareErrorMonitor.add(119–121), SoftwareErrorMonitor.total(123–124), SoftwareErrorMonitor.systematic(126–130), SoftwareErrorMonitor.check(132–135), SoftwareErrorMonitor.to_dict(137–138). Importuri: .{__version__}, __future__, collections, numpy, pathlib, traceback. Importatori nominali: phonolab/ast.py, phonolab/end_to_end.py, phonolab/optimize.py, phonolab/research.py, tests/test_research_audit.py.
* **phonolab/features.py** — FeatureSpec(31–103), FeatureSpec.__post_init__(43–55), FeatureSpec.to_dict(57–58), FeatureSpec.from_dict(61–62), FeatureSpec.shape(64–67), FeatureSpec.hop(69–70), FeatureSpec.ancestor_count(73–75), FeatureSpec.window_ends(77–80), FeatureSpec.oldest_sample(82–86), FeatureSpec.memory_samples(88–92), FeatureSpec.type_spec(94–97), FeatureSpec.name(100–103), analysis_anchors(106–118), decision_anchors(121–122), history_valid(125–134), SourceValidity(138–143), FeatureValidity(147–149), FeatureExtractor(152–389), FeatureExtractor.__init__(153–158), FeatureExtractor.validity(160–181), FeatureExtractor.inputs_with_validity(183–189), FeatureExtractor.inputs(191–207), FeatureExtractor._device_audio(209–220), FeatureExtractor._inputs(222–296), FeatureExtractor._inputs.select(273–287), FeatureExtractor._bin(299–300), FeatureExtractor._needs_frame_scale(303–304), FeatureExtractor._frame_scale(307–311), FeatureExtractor._property(314–389), FeatureExtractor._property.wrap(328–329), FeatureExtractor._property.difference(331–332), FeatureExtractor._property.estimate(338–340), FeatureExtractor._property.detected(349–350), required_history(392–393), alignment_axes(396–401), apply_alignment(404–411). Importuri: .ast, .fourier, .optimize, builtins, collections, contextlib, dataclasses, numpy. Importatori nominali: phonolab/config.py, phonolab/export.py, phonolab/jointbench.py, phonolab/recognize.py, phonolab/research.py, phonolab/tuning.py, tests/test_distill.py, tests/test_end_to_end.py, tests/test_export.py, tests/test_features.py, tests/test_research_audit.py.
* **phonolab/fourier.py** — window_sizes(36–60), WindowSpec(64–92), WindowSpec.__post_init__(70–80), WindowSpec.offset(83–88), WindowSpec.overlap(91–92), _segment(107–113), gather_frames(116–150), _calibrated_decision(153–186), _calibrated_decision.direct(167–170), _calibrated_decision.incremental(172–173), _window(190–193), window_values(196–197), _samples_2d(200–207), _frequencies(210–213), SpectralAxes(217–242), SpectralAxes.available_at(225–227), SpectralAxes.time_seconds(230–231), SpectralAxes.bin_for_frequency(233–242), FFTRecord(246–262), FFTRecord.frequencies(253–254), FFTRecord.ifft(256–258), FFTRecord.full_spectrum(260–262), forward_fft(265–271), SpectralTensor(275–455), SpectralTensor.array_module(285–290), SpectralTensor.to_host(292–298), SpectralTensor.starts(301–302), SpectralTensor.positions(305–306), SpectralTensor.anchors(309–310), SpectralTensor.frequencies(313–314), SpectralTensor.spec(317–318), SpectralTensor.metadata(321–340), SpectralTensor.full_spectrum(342–346), SpectralTensor.istft(348–350), SpectralTensor._time(353–354), SpectralTensor._time_delta(357–358), SpectralTensor._amplitude(361–362), SpectralTensor._phase_delta(365–370), SpectralTensor._derivative(372–376), SpectralTensor.property(378–386), SpectralTensor._property(388–455), inverse_stft_blocks(458–496), _sample_digest(499–506), SpectralEngine(509–998), SpectralEngine.__init__(512–553), SpectralEngine.clear_cache(555–557), SpectralEngine._frame_count(560–564), SpectralEngine.axes(566–569), SpectralEngine._axes(572–578), SpectralEngine.stft(580–582), SpectralEngine.reference(584–585), SpectralEngine.rows(587–594), SpectralEngine.block(596–604), SpectralEngine.iter_blocks(606–623), SpectralEngine.dual(625–646), SpectralEngine._dual_specs(649–655), SpectralEngine.iter_dual_blocks(657–694), SpectralEngine._indices(697–704), SpectralEngine._output_row_bytes(706–707), SpectralEngine._check_output(709–713), SpectralEngine.at(715–736), SpectralEngine.to_device(738–755), SpectralEngine._at(757–801), SpectralEngine._upload_metadata(803–809), SpectralEngine._compute(811–820), SpectralEngine._incremental_kernel(822–826), SpectralEngine._compute_incremental(828–876), SpectralEngine._incremental_pays(878–882), SpectralEngine._compute_direct(884–966), SpectralEngine._compute_direct.build(912–923), SpectralEngine._compute_direct.compute(925–929), SpectralEngine._compute_direct.commit(931–941), SpectralEngine._compute_direct.finish(954–957), SpectralEngine._save(968–998), reconstruction_metrics(1001–1034), reconstruction_report(1037–1064). Importuri: .dataset, .hardware, .incremental, .pipeline, __future__, collections, contextlib, cupy, dataclasses, functools, hashlib, itertools, math, numpy, scipy, time, typing. Importatori nominali: bench/measure_benchmark.py, docs/rezultate-2.1/etapa-4/fft_pipe.py, docs/rezultate-2.1/etapa-5/engine_bench.py, docs/rezultate-2.1/etapa-6/stft_bench.py, docs/rezultate-2.1/etapa-C2/before_after.py, docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py, phonolab/causal.py, phonolab/cli.py, phonolab/doctor.py, phonolab/end_to_end.py, phonolab/export.py, phonolab/features.py, phonolab/measure_audit.py, phonolab/measure_run.py, phonolab/measurement.py, phonolab/recognize.py, phonolab/research.py, phonolab/tracking.py, phonolab/tuning.py, tests/test_features.py, tests/test_fourier.py, tests/test_fusion.py, tests/test_incremental.py, tests/test_integrity.py, tests/test_pipeline_overlap.py, tests/test_stage_c.py, tests/test_stage_c_context.py.
* **phonolab/grammar.py** — scale_of(122–124), se_name(127–146), _rel(151–152), generate(155–297), inventory(300–342), _evidence_like(361–363), chain_events(366–398), canonical_chain(401–405), chain_relation(408–420), ChainSpace(423–462), ChainSpace.__init__(430–433), ChainSpace.seed_nodes(435–437), ChainSpace.size(439–444), ChainSpace.candidate(446–459), ChainSpace.relation(461–462), _order_rows(465–475), _evaluate_chain(478–561), _evaluate_chain.order(518–519), _members(566–585), _member_label(588–589), lazy_families(592–651), lazy_families.across(613–623), lazy_families.across.stream(614–622), lazy_families.within(625–643), lazy_families.within.stream(628–642), lazy_coverage(654–668), _typed(671–696), dependence_group(701–707), Columns(710–739), Columns.__init__(717–720), Columns.__reduce__(722–723), Columns.update(725–727), Columns.subset(729–733), Columns.put(735–739), columns_window(742–743), column_states(746–755), relation_states(765–776), CoefficientsMissing(784–785), coefficient_arguments(788–796), evaluate_fitted(799–804), _check_coefficients(807–819), _check_coefficients.same(809–813), _exact_zero(834–851), _window_pair(855–872), _coefficient_correlation(876–884), _components_of(887–894), input_correlation(897–943), input_correlation.freq(923–927), _se_column(946–956), evaluate(959–1161), evaluate.combine(995–1002), stability(1164–1247), stability.reliability(1227–1231), acoustic_class(1254–1266), extreme_audit(1269–1300), ambiguity(1303–1315), fingerprint(1318–1327). Importuri: .events, .measurement, .surfaces, .trajectory, __future__, collections, functools, hashlib, itertools, math, numpy. Importatori nominali: phonolab/cancellation.py, phonolab/contrasts.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, phonolab/uncertainty.py, tests/test_stage_d2.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/hardware.py** — toolkit_supports(35–48), arch_list_supports(51–69), cuda_profile(72–109), torch_support(112–124), _cuda(127–146), _cpu_memory(149–160), default_memory_limit(163–165), _gpu_details(168–194), _nvidia_smi(197–210), inventory(213–231), retry_batches(234–262), FFTBackend(265–410), FFTBackend.__init__(268–309), FFTBackend.name(312–313), FFTBackend.overlap(315–336), FFTBackend.array_module(338–339), FFTBackend.resolve_device(341–349), FFTBackend.context(351–353), FFTBackend.oom_types(356–359), FFTBackend.release(361–366), FFTBackend.bounded_rows(368–375), FFTBackend.rfft_resident(377–387), FFTBackend._forward_gpu(389–399), FFTBackend.rfft(401–410), _RoundRobin(413–433), _RoundRobin.__init__(416–419), _RoundRobin.launch(421–424), _RoundRobin.finish(427–429), _RoundRobin.drain(431–433), benchmark(436–517). Importuri: .pipeline, __future__, concurrent.futures, contextlib, cupy, numpy, os, platform, psutil, scipy, subprocess, time, typing. Importatori nominali: phonolab/cli.py, phonolab/doctor.py, phonolab/end_to_end.py, phonolab/fourier.py, phonolab/research.py, phonolab/tuning.py, tests/test_fourier.py, tests/test_maxwell.py, tests/test_pipeline_overlap.py.
* **phonolab/harmonics.py** — component_matrix(79–96), _null_p(99–101), _ratios(104–111), _shuffle(114–130), _simple_fraction(133–142), _tail(145–152), sieve_members(155–193), sieve_score(196–198), sieve(201–205), harmonic_analysis(208–391), _z_bonferroni(413–418), _effective(421–452), _refine(455–473), _phase_locking(476–490), _rayleigh_p(493–498), subinterval_table(501–569), _median(572–574), _tilt(577–592), series_amplitudes(595–645), _segment_subintervals(648–664), _sieve_state(667–675), _measurable(678–689), _walk(692–725), periodicity_subintervals(728–944), periodicity_subintervals.decide(799–808), periodicity_coevolution(947–980), _bh(983–990), aperiodic_recurrence(993–1040), intonation(1043–1072), co_evolution(1075–1120). Importuri: .events, __future__, collections, itertools, math, numpy, re, scipy.stats. Importatori nominali: phonolab/events.py, phonolab/stage_d.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/incremental.py** — Kernel(52–69), Kernel.taps(60–61), Kernel.half_width(64–65), Kernel.identity(68–69), window_kernel(72–75), _window_kernel(79–104), _full(107–111), apply_kernel(114–151), _real_dtype(154–155), _tables(159–175), _block_spectra(178–192), incremental_run(195–326), width_of(329–331), _block_groups(334–341), uniform_runs(344–358). Importuri: __future__, dataclasses, functools, numpy. Importatori nominali: phonolab/doctor.py, phonolab/fourier.py, tests/test_incremental.py.
* **phonolab/inference.py** — rank_normal(47–49), _eligible(52–54), _point(57–65), variance_profile(68–106), _p_greater(109–114), _ci(117–119), paired_unit_bootstrap(122–279), paired_unit_bootstrap.replicate(167–182), paired_unit_bootstrap.test(215–224), _se(282–289), _interval(292–297), _marginal_rule(300–306), reduction_type(309–328), bh(331–339), _unit_means(344–359), lambda_audit(362–475), lambda_audit.estimate(390–410). Importuri: .decompose, __future__, collections, math, numpy, scipy.stats. Importatori nominali: docs/rezultate-2.1/etapa-D3/d1_compare.py, phonolab/cancellation.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, tests/test_stage_d3.py.
* **phonolab/invariance.py** — _matrix(34–39), _loso_accuracy(42–47), _loso_codes(50–82), _within_fraction(85–93), invariance_report(96–176). Importuri: __future__, numpy. Importatori nominali: docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py, phonolab/end_to_end.py, phonolab/research.py, tests/test_invariance.py.
* **phonolab/jointbench.py** — _corpus(38–46), _parse_mapping(49–56), build(59–92), score(95–144), arguments(147–168), main(171–173), run(176–245). Importuri: __future__, argparse, importlib.util, json, numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, phonolab.features, sys, time, torch. Importatori nominali: docs/rezultate-2.1/etapa-1/repro.py, docs/rezultate-2.1/etapa-1/stepcost.py, docs/rezultate-2.1/etapa-2/classic_worst_pair.py, docs/rezultate-2.1/etapa-2/profile_step.py, docs/rezultate-2.1/remediere-2.6.1/bench_checks.py, phonolab/cli.py.
* **phonolab/measure_audit.py** — _time(22–23), _interior(26–27), _clean(30–33), _stats(36–41), _best_track(44–55), _margin(58–59), case_constant(64–91), case_chirps(94–117), case_curvature(120–160), case_amplitude(163–192), case_onsets(195–216), case_crossing(219–246), case_noise_and_transients(249–299), case_near_zero(302–331), case_phase(334–364), case_multiresolution(367–389), case_regions(392–422), case_harmonics(425–460), case_reconstruction(463–467), _causal_signal(470–476), _stream(479–498), case_streaming(501–553), case_truncation(556–565), case_surfaces(568–613), case_surfaces.measured(588–590), run_audit(626–644), _max(649–653), checks(656–758), checks.check(660–663), _cell(761–768), markdown(771–783), _jsonable(786–797), write_audit(800–811). Importuri: .causal, .fourier, .measurement, .surfaces, .tracking, __future__, dataclasses, json, math, numpy, pathlib, scipy.signal, time. Importatori nominali: bench/measure_benchmark.py, phonolab/cli.py, tests/test_stage_c.py.
* **phonolab/measure_run.py** — MeasureResumeError(48–49), _encode(52–68), _decode(71–80), compact(90–109), regenerate(112–137), pack(140–147), unpack(150–154), _connect(157–167), record_metadata(178–189), _metadata_hash(192–195), _check_meta(198–209), summary_of(212–225), measure_dataset(228–341), partition_integrity(344–361), stored_metadata(364–370), load_measurement(373–383), stored_config(386–392). Importuri: .dataset, .fourier, .measurement, .tracking, .{__version__}, __future__, collections, hashlib, io, json, numpy, pathlib, sqlite3, time. Importatori nominali: bench/measure_benchmark.py, phonolab/cli.py, tests/test_stage_c.py, tests/test_stage_c_fixes.py.
* **phonolab/measurement.py** — flag_names(154–155), cause_names(175–176), chi2_1_quantile(189–200), sample_statistics(203–218), frame_reduce(221–237), frame_format(256–300), window_leakage(304–314), _taper_spectra(318–324), collinear_distance(327–375), collinear_distance.evaluate(344–353), MeasureConfig(379–458), MeasureConfig.__post_init__(405–424), MeasureConfig.to_dict(426–427), MeasureConfig.parameter_roles(429–434), MeasureConfig.from_dict(437–441), MeasureConfig.key(443–448), MeasureConfig.specs(450–458), _dirichlet(466–477), cosine_window_response(480–493), window_response(496–525), _cosine_tapers(528–537), Peaks(541–583), Peaks.empty(564–566), Peaks.concatenate(569–572), Peaks.__len__(574–575), Peaks.take(577–578), Peaks.amplitude_db(581–583), Resolution(586–976), Resolution.__init__(589–642), Resolution.bin_hz(646–647), Resolution.power(650–651), Resolution._valid(654–655), Resolution.frequency(658–663), Resolution.frequency_lag(666–671), Resolution.time_shift(674–681), Resolution.centre_offset(684–686), Resolution.window_energy(689–691), Resolution.quantile_factor(694–696), Resolution._floors(699–716), Resolution.floor(719–723), Resolution.format_floor(726–730), Resolution.precision_floor(733–735), Resolution.artifact_floor(738–741), Resolution.dither_condition_observed(744–747), Resolution.dithered(750–752), Resolution.format_interpretation(755–759), Resolution.noise_variance(762–764), Resolution.snr_db(767–769), Resolution.window_transform(771–773), Resolution._reliability(776–812), Resolution.flags(815–817), Resolution.causes(820–823), Resolution.peaks(826–833), Resolution._peak_rows(835–901), Resolution._interference_d2(903–972), Resolution._interference_d2.pq(933–940), Resolution.istft(975–976), Analysis(980–1007), Analysis.common_anchors(993–998), Analysis.aligned(1000–1004), Analysis.resolution(1006–1007), analyze(1010–1024), interior_anchors(1027–1036), analyze_interior(1039–1062), reconstruction_error(1065–1070), amplitude_dbfs(1073–1074). Importuri: .fourier, .{__version__}, __future__, dataclasses, functools, hashlib, json, math, numpy, time. Importatori nominali: bench/measure_benchmark.py, docs/rezultate-2.1/etapa-C2/before_after.py, docs/rezultate-2.1/etapa-C2/bench_c2.py, docs/rezultate-2.1/etapa-C2/run_ctx.py, docs/rezultate-2.1/etapa-C3/repro_c3.py, docs/rezultate-2.1/etapa-C3/run_ctx.py, docs/rezultate-2.1/etapa-C5/amplitude.py, docs/rezultate-2.1/etapa-C5/amplitude_syn.py, docs/rezultate-2.1/etapa-C5/collin.py, docs/rezultate-2.1/etapa-C5/fragment.py, docs/rezultate-2.1/etapa-C5/resolutions.py, docs/rezultate-2.1/etapa-C5/rho_f.py, docs/rezultate-2.1/etapa-C5/streamdiff.py, docs/rezultate-2.1/etapa-C5/track_ends.py, docs/rezultate-2.1/etapa-D5/bench_one.py, phonolab/causal.py, phonolab/cli.py, phonolab/context.py, phonolab/crossres.py, phonolab/events.py, phonolab/grammar.py, phonolab/measure_audit.py, phonolab/measure_run.py, phonolab/phase_audit.py, phonolab/resolution_study.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, phonolab/surface_audit.py, phonolab/surfaces.py, phonolab/tracking.py, phonolab/trajectory.py, phonolab/uncertainty.py, tests/test_stage_c.py, tests/test_stage_c2.py, tests/test_stage_c3.py, tests/test_stage_c5.py, tests/test_stage_c5b.py, tests/test_stage_c_context.py, tests/test_stage_c_fixes.py, tests/test_stage_d.py, tests/test_stage_d2.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/negatives.py** — NegativeImportError(72–73), Item(77–86), _Plan(90–98), _Plan.skip(95–98), _token(101–103), _read_csv(106–108), _accepted(111–116), _esc50(121–142), _license_name(149–154), _fsd50k(157–194), _musan_vocals(197–207), _musan(210–238), _folder(241–267), _hash_role(272–276), _assign_roles(279–305), _chunks(308–316), _write_audio(319–341), _atomic_rows(344–352), import_negatives(361–463), _check_update(470–542), _report(545–570). Importuri: .dataset, .{STRATEGY_STAGE, __version__}, __future__, collections, csv, dataclasses, hashlib, json, numpy, os, pathlib, re, scipy.io, shutil, tempfile, typing, unicodedata. Importatori nominali: phonolab/cli.py, tests/test_stage_b.py, tests/test_stage_b_fixes.py.
* **phonolab/optimize.py** — OptimizationResult(17–37), OptimizationResult.to_dict(27–37), finite_difference(40–52), optimize_coefficients(55–170), optimize_coefficients.evaluate(101–119), optimize_coefficients.record(121–127), optimize_coefficients.function(159–161), _matrix(173–192), resolve_decision(199–222), decision_logits(225–238), FormulaModel(242–332), FormulaModel.__post_init__(255–279), FormulaModel.classes(282–283), FormulaModel.logits(285–287), FormulaModel.predict_scores(289–290), FormulaModel.decisions(292–303), FormulaModel.predict(305–308), FormulaModel.predict_multilabel(310–311), FormulaModel.to_dict(313–326), FormulaModel.from_dict(329–332), ConstantFeatures(335–336), _targets(339–349), _weighted_samples(352–363), _group_contrasts(366–391), _worst_pair_setup(398–410), _worst_pair(413–445), classifier_objective(460–525), classifier_objective.evaluate(490–523), _random_pattern_fit(528–543), fit_model(546–621), _marginals(624–633), _axis(636–641), _quantiles(644–651), AlignmentLaw(655–775), AlignmentLaw.__post_init__(672–682), AlignmentLaw.coordinates(684–697), AlignmentLaw.compensate(699–728), AlignmentLaw.transform(730–765), AlignmentLaw.to_dict(767–771), AlignmentLaw.from_dict(774–775), fit_alignment(778–839), fit_alignment.fit_reference(818–831), fit_alignment.fit_reference.loss(822–827), _node_paths(842–845), _replace(848–854), _node_key(857–860), _canonical(863–871), Evolution(874–1004), Evolution.__init__(882–892), Evolution.observe(894–912), Evolution._choice(914–915), Evolution._parent(917–920), Evolution.propose(922–984), Evolution.propose.generate(933–938), Evolution.propose.mutate(940–959), Evolution.to_dict(986–992), Evolution.from_dict(995–1004), FormulaParameterFit(1008–1011), fit_formula_parameters(1014–1130), fit_formula_parameters.objective_on_logits(1066–1088), fit_formula_parameters.value_at(1099–1124). Importuri: .ast, .failures, .{ast}, __future__, dataclasses, json, numpy, scipy.optimize, scipy.special, typing. Importatori nominali: bench/convex_reference.py, docs/rezultate-2.1/etapa-2/classic_worst_pair.py, docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py, phonolab/end_to_end.py, phonolab/features.py, phonolab/research.py, tests/test_export.py, tests/test_optimize.py, tests/test_optimizer_audit.py, tests/test_pipeline.py, tests/test_research_audit.py.
* **phonolab/phase_audit.py** — _source(82–113), _noise(116–117), _transforms(120–151), _components(154–161), _phase_values(164–179), _with_differences(194–212), _match(215–225), _change(228–235), _tolerance(238–240), _compare(243–268), _next_resolution(271–273), phase_sensitivity(276–358), _class_of(373–386), phase_profiles(389–430), phase_rank(433–436), compensation(439–463), recording_sensitive_properties(466–472). Importuri: .events, .measurement, __future__, collections, math, numpy, re, scipy.signal. Importatori nominali: phonolab/stage_d.py, phonolab/stage_d_audit.py, phonolab/uncertainty.py, tests/test_stage_d3.py, tests/test_stage_d4.py.
* **phonolab/pipeline.py** — mode(44–46), set_mode(49–53), Prefetcher(56–86), Prefetcher.__init__(63–66), Prefetcher.__iter__(68–86), pipelined_batches(89–127), ThreadOverlap(130–158), ThreadOverlap.__init__(133–136), ThreadOverlap._pool(138–143), ThreadOverlap.launch(145–146), ThreadOverlap.finish(149–150), ThreadOverlap.drain(153–158), event_done(161–175), async_download(178–197), pinned_empty(200–204), _as_memory_error(207–212), StreamedRFFT(215–285), StreamedRFFT.__init__(218–224), StreamedRFFT._buffer(226–230), StreamedRFFT.launch(232–272), StreamedRFFT.finish(274–278), StreamedRFFT.drain(280–285). Importuri: __future__, collections, concurrent.futures, numpy, os, threading, weakref. Importatori nominali: docs/rezultate-2.1/remediere-2.6.2/before_after.py, phonolab/cli.py, phonolab/end_to_end.py, phonolab/fourier.py, phonolab/hardware.py, phonolab/research.py, tests/test_pipeline_overlap.py.
* **phonolab/profiles.py** — _modes(36–50), RobustProfile(54–116), RobustProfile.update(62–67), RobustProfile.merge(69–73), RobustProfile.observations(76–77), RobustProfile.summary(79–107), RobustProfile.to_json(109–111), RobustProfile.from_json(114–116), ProfileStore(119–222), ProfileStore.__init__(125–128), ProfileStore._cell(130–132), ProfileStore.add(134–139), ProfileStore.merge(141–149), ProfileStore.units(151–152), ProfileStore.labels(154–155), ProfileStore.unit_profile(157–161), ProfileStore.label_profile(163–168), ProfileStore.coverage_matrix(170–178), ProfileStore.shared_and_specific(180–205), ProfileStore.save(207–211), ProfileStore.load(214–222), recurrent_frequencies(225–286). Importuri: .surfaces, __future__, collections, dataclasses, json, math, numpy. Importatori nominali: phonolab/stage_d.py, phonolab/stage_d_audit.py, tests/test_stage_d.py.
* **phonolab/protocol.py** — observed_classes(9–10), disjoint_components(13–37), disjoint_components.root(19–23), _stable(40–42), split_development(45–74), summarize_masks(77–85), select_valid(88–94). Importuri: collections, cupy, hashlib, numpy. Importatori nominali: phonolab/experiments.py, phonolab/research.py.
* **phonolab/provenance.py** — ProducerChanged(35–36), valid_fingerprint(44–46), compare_fingerprint(49–58), module_closure(61–77), _definitions(80–90), reached(93–109), producer_fingerprint(112–126), check_producer(129–167). Importuri: __future__, ast, hashlib, pathlib, re, typing. Importatori nominali: phonolab/context.py, phonolab/events.py, phonolab/stage_d.py.
* **phonolab/rare.py** — exact_sign_floor(51–56), sign_p(63–71), _hodges_lehmann(74–76), bh(79–90), LabelUnits(93–115), LabelUnits.__init__(97–115), as_states(118–127), _state_counts(130–132), contrast(135–186), units_with_presence(189–200), rare_labels(203–208), label_presence(211–229), select_candidates(232–252), replication(255–267). Importuri: .surfaces, __future__, collections, math, numpy, scipy.stats. Importatori nominali: phonolab/stage_d.py.
* **phonolab/recognize.py** — _matrix(29–34), DecisionRule(38–217), DecisionRule.__post_init__(55–93), DecisionRule.from_dict(96–106), DecisionRule.to_dict(108–118), DecisionRule.predict_scores(120–141), DecisionRule.decide_codes(143–199), DecisionRule.decide_status(201–211), DecisionRule.decide(213–214), DecisionRule.predict(216–217), RecognizerModel(221–421), RecognizerModel.__post_init__(240–279), RecognizerModel.from_dict(282–293), RecognizerModel.to_dict(295–304), RecognizerModel.pcm_input(306–315), RecognizerModel.validate_rate(317–321), RecognizerModel.hop(323–325), RecognizerModel.flow_hop(327–328), RecognizerModel.history_samples(330–332), RecognizerModel.history_valid(334–339), RecognizerModel.make_extractor(341–343), RecognizerModel.anchors(345–346), RecognizerModel.predict_scores(348–382), RecognizerModel.predict_scores.score_rows(368–379), RecognizerModel.score_inputs(384–400), RecognizerModel.predict(402–404), RecognizerModel.predict_status(406–411), RecognizerModel.decide_status(413–416), RecognizerModel.decide_codes(418–421), _StreamFourier(424–462), _StreamFourier.__init__(427–432), _StreamFourier._bytes(435–436), _StreamFourier.clear_cache(438–441), _StreamFourier.at(443–462), StreamingRecognizer(465–596), StreamingRecognizer.__init__(468–500), StreamingRecognizer._operation_budget(502–520), StreamingRecognizer.push(522–575), StreamingRecognizer.metrics(577–596). Importuri: .ast, .dataset, .end_to_end, .features, .fourier, __future__, collections, dataclasses, math, numpy, scipy.special, time, typing. Importatori nominali: bench/decision_audit.py, docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py, phonolab/cli.py, phonolab/distill.py, phonolab/experiments.py, phonolab/export.py, phonolab/research.py, tests/test_distill.py, tests/test_export.py, tests/test_fusion.py, tests/test_pipeline.py.
* **phonolab/research.py** — InsufficientEvidence(38–39), dataset_rows(42–55), speaker_analysis(58–66), observation(69–73), prediction(76–90), evaluate_model(93–95), _records(98–113), InputBlock(117–125), InputBlock.mask(124–125), _params(127–130), _known_classes(133–137), Experiment(140–811), Experiment.__init__(141–170), Experiment._anchors(172–178), Experiment._load(180–181), Experiment._loaded(183–193), Experiment._record_inputs(195–240), Experiment._record_inputs.extract(216–237), Experiment.inputs(242–245), Experiment._inputs_audio(247–265), Experiment._evaluate_many(267–285), Experiment.output(288–295), Experiment._fit(297–315), Experiment.model(317–325), Experiment.fit_alignments(327–352), Experiment.fit_parameters(354–384), Experiment._convex_iterations(386–389), Experiment._joint_model(391–395), Experiment._joint_models(397–504), Experiment._control_inputs(506–528), Experiment.controls(530–546), Experiment._score_values(548–549), Experiment._finish(551–589), Experiment.evaluate_group(591–723), Experiment.invariance(725–746), Experiment._gated(748–754), Experiment._evaluate_joint_group(756–790), Experiment.predict(792–811), Experiment.predict.score(797–809), _optimization_status(820–845), _weakest_pair(848–861), _classification(864–891), _space(894–896), _domain(899–905), _cursor_order(908–911), _nodes(914–915), _candidate(918–921), _formula_progress(924–959), _emit_progress(962–977), _training_identity(980–985), _inherit(988–1035), _inherit.converted(1012–1029), _replay_selected(1041–1055), _chain(1058–1060), _replay(1063–1106), _replay.structures(1085–1095), _replay_rows(1109–1115), discover(1118–1337), discover.process(1270–1283), _selected(1340–1344), _development_matches(1347–1351), _overlap(1354–1363), _overlap.collect(1355–1362), independent_test(1366–1445), calibrate(1448–1531), calibrate.statistic(1468–1474), calibrate.fit_predict(1490–1507). Importuri: .ast, .augment, .config, .dataset, .end_to_end, .enumerate, .failures, .features, .fourier, .hardware, .invariance, .optimize, .pipeline, .protocol, .recognize, .simplify, .state, .tuning, .validation, .{ALGORITHM_REVISION, __version__}, collections, contextlib, dataclasses, hashlib, json, math, numpy, pathlib, psutil, time. Importatori nominali: phonolab/cli.py, phonolab/experiments.py, tests/test_optimizer_audit.py, tests/test_pipeline.py, tests/test_research_audit.py, tests/test_stage_b.py.
* **phonolab/resolution_study.py** — _correlation(47–50), n_eff_span(58–67), minimum_span(71–85), analytic_limits(88–113), _burst(116–123), empirical_coverage(126–191), empirical_coverage.located(138–146), _run_comparison(194–205), coverage_by_duration(208–262). Importuri: .events, .measurement, .trajectory, __future__, collections, functools, math, numpy, re. Importatori nominali: phonolab/stage_d.py, tests/test_stage_d4.py.
* **phonolab/simplify.py** — _is_const(34–36), _Typer(39–51), _Typer.__init__(40–43), _Typer.kind(45–48), _Typer.real(50–51), _nonnegative(54–62), _exact_step(65–109), _algebraic_step(112–127), _rewrite(130–137), simplify(140–158), _probe_inputs(161–171), fingerprint(174–187), verify_equivalence(190–223). Importuri: .ast, __future__, hashlib, numpy, typing. Importatori nominali: phonolab/research.py, tests/test_simplify.py.
* **phonolab/speakers.py** — SpeakerLinkError(73–74), _nfc(77–78), clip_stem(81–89), _words(92–95), Clip(99–105), CommonVoiceIndex(109–118), CommonVoiceIndex.by_client(114–118), read_common_voice(121–166), _read_rows(169–173), _prefix_stem(176–185), _mono(190–192), _resample(195–199), available_decoders(202–204), decode_clip(207–229), best_alignment(232–244), _ClipCache(247–265), _ClipCache.__init__(250–252), _ClipCache.get(254–265), _clip_files(268–279), _Link(285–296), link_speakers(299–414), _match(417–482), _stats(485–489), _report(492–556), _proposed_details(559–588), _write_csv(591–599), _backup(602–609), _apply(612–631), _markdown(634–658), _corpus_markdown(661–675). Importuri: .corpus_links, .dataset, .{STRATEGY_STAGE, __version__}, __future__, collections, csv, dataclasses, hashlib, importlib.util, json, math, numpy, os, pathlib, re, scipy.signal, shutil, soundfile, statistics, subprocess, tempfile, typing, unicodedata. Importatori nominali: bench/speakers_benchmark.py, phonolab/cli.py, phonolab/context.py, phonolab/corpus_links.py, phonolab/dataset_audit.py, tests/test_stage_b.py, tests/test_stage_b_fixes.py.
* **phonolab/stage_d.py** — StageDError(84–85), is_evidence(88–91), _refuse(94–96), _usage(99–113), _events_source(118–134), EventSet(137–287), EventSet.__init__(146–160), EventSet.shape(163–164), EventSet._build(166–170), EventSet.raw(172–177), EventSet._certain_counts(179–189), EventSet.column(191–206), EventSet.present_counts(208–211), EventSet.present_groups(213–218), EventSet.dense(220–226), EventSet.save(228–248), EventSet.load(251–269), EventSet.from_dense(272–278), EventSet.from_rows(281–287), EventBuilder(290–322), EventBuilder.__init__(293–296), EventBuilder.add(298–311), EventBuilder.finish(313–322), _dataset_digest(325–332), dataset_identity(335–348), collect_events(351–446), collect_events.save(395–400), eventset_provenance(458–532), design_for(537–579), _init(587–588), _slim(591–600), _decompose_chunk(603–625), _blas_libraries(633–645), limit_blas_threads(648–673), _worker_init(676–679), _parallel(682–708), _chunks(711–712), _bh(715–721), decompose_features(724–759), decompose_features.rows_key(736–739), unit_profiles(764–797), recurrent_summary(800–826), label_deviations(829–873), family_of(878–883), mode_comparison(886–918), _label_share(921–922), family_summary(925–945), presence_exclusivity(948–989), _discover_chunk(994–998), _effects_chunk(1001–1008), _priority(1011–1026), relation_schedule(1029–1064), _chain_search(1072–1183), _chain_search.admit(1111–1126), _lazy_search(1186–1257), _LazyColumns(1260–1282), _LazyColumns.__init__(1264–1267), _LazyColumns.__contains__(1269–1270), _LazyColumns.__missing__(1272–1279), _LazyColumns.get(1281–1282), property_acoustics(1285–1301), _rare_coefficients(1304–1318), _rare_relations(1321–1412), _rare_relations.score(1340–1369), _rare_relations.evaluate_all(1371–1377), _rare_relations.eager_stream(1382–1386), _rare_history(1415–1446), _rare_path(1449–1593), selection_history(1600–1641), cancellation(1644–1942), cancellation.evaluate_all(1706–1725), _digest_json(1947–1948), _digest_value(1951–1978), value_digest(1981–1984), eventset_digest(1987–2008), context_digest(2011–2022), code_fingerprint(2042–2051), Checkpoint(2054–2147), Checkpoint.__init__(2072–2088), Checkpoint._manifest_path(2090–2091), Checkpoint._write_manifest(2093–2096), Checkpoint.code(2098–2102), Checkpoint._path(2104–2106), Checkpoint.load(2108–2118), Checkpoint.save(2120–2139), Checkpoint.ledger(2141–2147), RelationLedger(2150–2345), RelationLedger.__init__(2169–2192), RelationLedger.search_id(2194–2199), RelationLedger.record_history(2201–2226), RelationLedger._legacy(2228–2240), RelationLedger.history(2242–2254), RelationLedger.state(2256–2258), RelationLedger.set_state(2260–2263), RelationLedger.plan(2265–2292), RelationLedger.begin(2294–2300), RelationLedger.finish(2302–2308), RelationLedger.target(2310–2312), RelationLedger.frontier(2314–2317), RelationLedger.save_frontier(2319–2324), RelationLedger.evaluated(2326–2330), RelationLedger.add(2332–2339), RelationLedger.count(2341–2342), RelationLedger.close(2344–2345), _columns(2357–2363), analyze(2366–2826), analyze.phase(2410–2413), analyze.cached(2431–2448), _write_csv(2831–2835), _feature_rows(2838–2853), _feature_rows.share(2843–2844), write_report(2863–3021). Importuri: .cancellation, .context, .contrasts, .coverage, .dataset, .decompose, .events, .grammar, .harmonics, .inference, .measurement, .phase_audit, .profiles, .provenance, .rare, .resolution_study, .surfaces, .tracking, .uncertainty, __future__, collections, concurrent.futures, csv, ctypes, glob, hashlib, heapq, itertools, json, math, multiprocessing, numpy, os, pathlib, pickle, psutil, re, resource, scipy.stats, site, sqlite3, threadpoolctl, time, typing, zlib. Importatori nominali: docs/rezultate-2.1/etapa-D/run_events.py, docs/rezultate-2.1/etapa-D/run_stage_d.py, docs/rezultate-2.1/etapa-D3/bias_probe.py, docs/rezultate-2.1/etapa-D3/d1_compare.py, docs/rezultate-2.1/etapa-D3/run_stage_d3.py, docs/rezultate-2.1/etapa-D4/run_events_d4.py, docs/rezultate-2.1/etapa-D4/run_stage_d4.py, docs/rezultate-2.1/etapa-D5/run_stage_d5.py, phonolab/cli.py, tests/test_stage_d.py, tests/test_stage_d2.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/stage_d_audit.py** — synthetic_design(25–48), speaker_corpus(51–69), _check(72–73), run_audit(76–186), run_audit.err(80–81), ranked_corpus(192–203), _confirmed(206–211), uncertainty_calibration(214–245), d2_checks(248–303), write_audit(306–312), fixed_effect_design(321–330), fixed_effect_field(333–345), paired_rejections(348–368), d3_checks(371–457). Importuri: .cancellation, .contrasts, .decompose, .events, .grammar, .inference, .measurement, .phase_audit, .profiles, .uncertainty, __future__, json, math, numpy, pathlib, time. Importatori nominali: phonolab/cli.py, tests/test_stage_d3.py, tests/test_stage_d4.py.
* **phonolab/state.py** — json_text(14–15), digest(18–19), write_json(22–30), stats_delta(41–59), Journal(62–388), Journal.__init__(63–86), Journal.close(88–89), Journal.__enter__(91–92), Journal.__exit__(94–95), Journal.get(97–99), Journal._set(101–105), Journal.initialize(107–127), Journal.seen(129–132), Journal.commit(134–154), Journal.release_inconclusive(156–158), Journal.release_software_errors(160–198), Journal.software_error_history(200–206), Journal.best(208–225), Journal.ranked(227–234), Journal.update_assessment(236–240), Journal.trials(242–244), Journal.summary(246–282), Journal.append_reports(286–312), Journal.write_reports(314–388). Importuri: .{ALGORITHM_REVISION, __version__}, contextlib, csv, hashlib, json, os, pathlib, sqlite3, time. Importatori nominali: docs/rezultate-2.1/etapa-6/compare.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py, docs/rezultate-2.1/remediere-2.6.2/before_after.py, phonolab/cli.py, phonolab/doctor.py, phonolab/experiments.py, phonolab/research.py, tests/test_optimizer_audit.py, tests/test_pipeline.py, tests/test_pipeline_overlap.py, tests/test_research_audit.py.
* **phonolab/surface_audit.py** — _time(32–33), _row(36–44), _get(47–49), _time_domain_energy(52–57), family_energy(60–85), family_shape(88–131), family_temporal(134–223), family_surface(226–246), family_structures(249–326), family_limits(329–357), run(364–371), markdown(374–391), markdown.cell(375–380), write_audit(394–404). Importuri: .context, .measurement, .surfaces, .tracking, __future__, json, math, numpy, pathlib. Importatori nominali: phonolab/cli.py, tests/test_stage_c2.py.
* **phonolab/surfaces.py** — Measured(121–135), Measured.as_dict(129–131), Measured.get(133–135), IntervalMeasures(139–155), IntervalMeasures.get(150–152), IntervalMeasures.supported(154–155), bin_weights(160–166), energy_spectrum(169–173), floor_energy(176–183), leakage_kernel(187–197), band_leakage(200–207), frame_centres(212–215), frame_centre_samples(218–220), select_frames(223–238), _consecutive(241–244), _moments(249–257), _wasserstein_rows(260–265), _masked_slopes(268–277), spectral_shape(280–339), temporal_derivatives(342–404), _is_clean_peak(409–411), _is_confirmed_point(414–418), surface_descriptors(421–617), surface_descriptors.put(437–442), unresolved_coverage(620–640), match_frames(645–659), cross_resolution(662–776), cross_resolution.put(672–675), _label(781–782), interval_descriptors(785–843), measure_interval(846–869), catalogue(872–897). Importuri: .measurement, .tracking, __future__, dataclasses, functools, numpy. Importatori nominali: docs/rezultate-2.1/etapa-C2/analyze_c2.py, docs/rezultate-2.1/etapa-C2/before_after.py, docs/rezultate-2.1/etapa-C2/bench_c2.py, docs/rezultate-2.1/etapa-C3/analyze_c3.py, docs/rezultate-2.1/etapa-C3/repro_c3.py, phonolab/context.py, phonolab/contrasts.py, phonolab/coverage.py, phonolab/events.py, phonolab/grammar.py, phonolab/measure_audit.py, phonolab/profiles.py, phonolab/rare.py, phonolab/stage_d.py, phonolab/surface_audit.py, phonolab/uncertainty.py, tests/test_stage_c2.py, tests/test_stage_c3.py, tests/test_stage_c_context.py, tests/test_stage_d.py, tests/test_stage_d2.py, tests/test_stage_d3.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/textmap.py** — _relaxed(23–39), parse_mapping(42–52). Importuri: __future__, json, pathlib, re. Importatori nominali: phonolab/cli.py, tests/test_pipeline.py, tests/test_stage_c_context.py.
* **phonolab/tracking.py** — local_valid(43–47), confirmed_mask(50–58), Track(64–149), Track.append(82–95), Track.arrays(97–103), Track.clean_points(105–109), Track.end(112–114), Track.trim(116–126), Track.predict(128–149), Tracker(152–284), Tracker.__init__(164–176), Tracker._gate(178–182), Tracker.step(184–260), Tracker.rejection_summary(264–267), Tracker.run(269–284), make_tracker(287–290), track_resolution(293–296), local_fit(301–343), causal_fit_point(349–375), fit_half_width(378–381), _segments(384–389), _crossing(392–399), trajectory_fits(402–441), phase_deviation(444–476), descriptors(479–558), relations(561–599), _summary(602–605), event_order(608–618), FrameStore(623–682), FrameStore.__init__(630–642), FrameStore.end(645–646), FrameStore.append(648–666), FrameStore.drop_before(668–674), FrameStore.row(676–677), FrameStore.values(679–682), store_from_resolution(685–694), transient_at(697–748), transients(751–760), region_frame(763–805), regions(808–817), RegionLinker(820–875), RegionLinker.__init__(828–831), RegionLinker.step(833–870), RegionLinker.finish(872–875), region_summary(878–897), region_tracks(900–910), evidence_mask(915–922), centre_shift(925–929), lobe_residual(932–951), model_parameters(954–960), long_frames(963–1000), _history_of(1003–1006), _line_fit_later(1009–1015), _line_fit_later.compute(1011–1014), mark_unresolved(1018–1027), cross_resolution_evidence(1030–1107), bisect_left_int(1110–1113), _nearest(1116–1125), describe(1128–1168), __getattr__(1173–1178), latency_report(1181–1266). Importuri: .causal, .crossres, .fourier, .measurement, .{causal}, .{crossres}, __future__, bisect, dataclasses, math, numpy, scipy.optimize. Importatori nominali: bench/measure_benchmark.py, docs/rezultate-2.1/etapa-C2/before_after.py, docs/rezultate-2.1/etapa-C2/bench_c2.py, docs/rezultate-2.1/etapa-C5/fragment.py, docs/rezultate-2.1/etapa-C5/resolutions.py, docs/rezultate-2.1/etapa-C5/streamdiff.py, docs/rezultate-2.1/etapa-C5/track_ends.py, docs/rezultate-2.1/etapa-D5/bench_one.py, phonolab/causal.py, phonolab/context.py, phonolab/events.py, phonolab/measure_audit.py, phonolab/measure_run.py, phonolab/stage_d.py, phonolab/surface_audit.py, phonolab/surfaces.py, tests/test_stage_c.py, tests/test_stage_c2.py, tests/test_stage_c5.py, tests/test_stage_c5b.py, tests/test_stage_c_context.py, tests/test_stage_c_fixes.py.
* **phonolab/trajectory.py** — _autocorrelations(113–126), pair_noise_correlation(129–145), correlation_family(148–155), worst_quadratic(158–160), noise_correlation(163–171), stride_points(174–181), _design(184–213), _jackknife(216–241), gls_fits(244–298), gls(301–308), chi2_limit(312–316), f_limit(320–324), _stable_derivative(327–337), _polynomial_degree(340–354), derivatives(357–379), mean_se(382–408), bartlett(411–438), bartlett.acf(427–430), _runs(441–448), piece_ids(451–456), window_correlation(459–468), _sub(471–474), step_sd(477–484), divided_second(487–509), _prepared(512–525), shape_events(528–606), _inflections(609–628), shape_unit(643–660), _decided_steps(674–698), _decided_runs(701–750), shape_event_list(753–793), indexed_shape_features(796–805), pieces(808–816), measurable_segments(819–860), measurable_segments.visit(838–855), most_informative(863–870), indexed_segment_features(873–890), interruptions(893–902), phase_steps(905–921), phase_properties(924–964), _segment_summary(993–1009), component_dynamics(1012–1057), pair_series(1077–1100), pair_series.worst(1092–1093), relation_trajectory(1103–1132), _steps(1135–1138), pair_dynamics(1141–1216). Importuri: .events, .measurement, __future__, functools, math, numpy, re, scipy.linalg, scipy.stats. Importatori nominali: docs/rezultate-2.1/etapa-C5/rho_f.py, phonolab/events.py, phonolab/grammar.py, phonolab/resolution_study.py, phonolab/uncertainty.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/tuning.py** — tune_pipeline(13–74), tune_pipeline.measure(42–54). Importuri: .ast, .features, .fourier, .hardware, numpy, time. Importatori nominali: phonolab/cli.py, phonolab/research.py, tests/test_pipeline.py.
* **phonolab/uncertainty.py** — family(51–68), status_of(71–86), justification(119–123), inventory(126–146), _signal(149–152), _stable_rows(155–170), _verdict(173–181), _verdict_each(184–211), _summarise(214–235), perturbation_sensitivity(238–344). Importuri: .events, .grammar, .measurement, .phase_audit, .surfaces, .trajectory, __future__, collections, math, numpy, re, scipy.stats. Importatori nominali: docs/rezultate-2.1/etapa-D4/compare_d3_d4.py, docs/rezultate-2.1/etapa-D5/compare_d1_d5.py, phonolab/stage_d.py, phonolab/stage_d_audit.py, tests/test_stage_d4.py, tests/test_stage_d5.py.
* **phonolab/validation.py** — Observation(15–59), Observation.__post_init__(28–42), Observation.provenance_sources(45–46), Observation.provenance_speakers(49–50), Observation.origins(53–54), Observation.speaker_key(57–59), Prediction(63–73), _Counts(77–88), _validate_vocabulary(91–97), _check_observations(100–102), _threshold_array(105–116), _count(119–172), _ratio(175–176), _mean(179–181), _sequential_sum(184–188), _summary_totals(191–235), _summary(238–302), _group_summary(305–320), _stability(323–330), _scope_metrics(333–348), _background_groups(354–368), _direction_tally(371–399), _direction(402–424), _comparisons(427–464), _group_extremes(467–475), _label_stability(478–490), _select_target(493–494), _abstained_mask(497–500), _eligibility_summary(503–507), evaluate(510–642), evaluate_target(645–646), _calibration_rows(649–677), _fit_threshold(680–701), calibrate_decision(704–749), baseline_controls(752–822), baseline_controls.report(774–777), AcceptanceCriteria(826–872), AcceptanceCriteria.__post_init__(853–872), false_positive_count(886–906), _performance_checks(909–937), _performance_checks.at_least(914–915), _strict_checks(940–986), _report_overlap(989–998), _evidence_scope(1001–1007), classify(1010–1106), leave_one_out(1109–1171), adjust_p_values(1174–1190), _permutation_blocks(1193–1231), calibrate_permutations(1234–1311), calibrate_permutations.statistic(1260–1264), decision_diagnostics(1314–1404), decision_diagnostics.argmax(1376–1383), decision_diagnostics.rates(1385–1388), decision_diagnostics.quantiles(1390–1395). Importuri: __future__, collections, collections.abc, dataclasses, math, numpy, typing. Importatori nominali: bench/decision_audit.py, docs/rezultate-2.1/remediere-2.6.1/fp.py, phonolab/experiments.py, phonolab/research.py, tests/test_fusion.py, tests/test_gradient_audit.py, tests/test_optimizer_audit.py, tests/test_validation.py.
* **tests/fake_cuda.py** — OutOfMemoryError(30–31), Stream(34–61), Stream.__init__(35–38), Stream.enqueue(40–42), Stream.run_until(44–47), Stream.synchronize(49–50), Stream.__enter__(52–55), Stream.__exit__(57–58), Stream.wait_event(60–61), current_stream(68–72), Event(75–91), Event.__init__(78–79), Event.record(81–83), Event.done(86–87), Event.synchronize(89–91), TorchEvent(94–100), TorchEvent.query(99–100), ndarray(103–120), ndarray.__init__(104–106), ndarray.set(108–109), ndarray.get(111–120), legacy_ndarray(123–127), legacy_ndarray.get(126–127), make(130–176), make.empty(136–137), make.rfft(139–153), make.rfft.run(149–150), make.alloc_pinned_memory(155–157), DeviceArray(183–222), DeviceArray.__array_finalize__(196–197), DeviceArray.device(200–201), DeviceArray.__array_function__(203–206), DeviceArray.__array_ufunc__(208–212), DeviceArray.get(214–219), DeviceArray.set(221–222), _plain(225–234), _device(237–244), make_device(247–288), make_device.asarray(253–257), make_device.asnumpy(259–263), make_device.rfft(265–267), make_device.factory(278–285), make_device.factory.wrapped(283–284). Importuri: collections, contextlib, numpy, scipy, threading, types. Importatori nominali: tests/test_pipeline_overlap.py, tests/test_research_audit.py.
* **tests/test_dataset.py** — _dataset(17–33), _native_24(36–43), test_native_samples_and_explicit_downsampling(46–68), test_mono_container_formats(72–94), test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts(97–112), test_cross_root_source_links_and_portable_manifest(115–130), test_missing_source_provenance_uses_audio_instead_of_local_filename(133–140), test_client_identity_and_automatic_split_grouping(143–156), test_variants_keep_sources_and_realize_known_perturbations(159–186), test_synthetic_fixture_contains_expected_ratio_and_all_classes(189–200), test_duration_and_pitch_perturbations_are_independent(203–213), test_provenance_requires_declaration_or_original_common_voice_metadata(216–235), test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings(238–261), test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected(264–269), test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes(279–287), test_adding_a_disjoint_root_expands_labels_without_changing_original_examples(290–298), test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate(301–317). Importuri: csv, hashlib, json, numpy, pathlib, phonolab.augment, phonolab.dataset, pytest, scipy.io, shutil, unicodedata, wave. Importatori nominali: niciunul identificat.
* **tests/test_distill.py** — test_recovers_weak_three_way_interaction_by_finite_search(13–35), test_recovers_weak_three_way_interaction_by_finite_search.example(18–22), test_frozen_symbolic_student_serialization_and_native_inference(38–73), test_frozen_symbolic_student_serialization_and_native_inference.example(49–55), test_train_only_selection_control_and_budget(76–107), test_phase_trajectory_cross_resolution_distillation(110–139), test_phase_trajectory_cross_resolution_distillation.data(120–127), test_discovers_weak_nonlinear_four_component_law_from_waveforms(142–194), test_discovers_weak_nonlinear_four_component_law_from_waveforms.examples(157–173). Importuri: itertools, numpy, phonolab.ast, phonolab.distill, phonolab.features, phonolab.recognize, pytest, scipy.special. Importatori nominali: niciunul identificat.
* **tests/test_end_to_end.py** — one_torch_thread(15–19), specimens(22–48), formula(51–53), fit(56–61), test_joint_gradient_follows_exact_fourier_ast_and_shared_law(64–79), test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers(82–97), test_sampling_and_unsupported_ast_are_reported(100–110), test_direct_tapered_pcm_matches_each_causal_fourier_position(113–123), test_joint_cuda_matches_cpu_on_a_small_float64_fit(127–135), test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial(138–151), test_all_rows_are_visited_with_record_preserving_batches(154–177), test_checkpoint_resume_is_exact(180–193), test_checkpoints_written_before_new_options_existed_still_resume(196–212), test_optimizer_comparison_population_and_many_formulas(215–229), test_cubic_interpolation_is_exact_on_grid_and_c1_in_position(232–243), test_float32_precision_is_verified_against_float64(246–252), test_representation_report_detects_separation_and_speaker_leakage(255–264), test_spill_pool_streams_large_inputs_to_memory_mapped_rows(267–285), _prepared(288–296), _non_trivial_state(299–304), _objective_and_gradient(307–311), test_micro_batch_accumulation_is_exact_for_every_term_and_gradient(314–333), test_previous_per_micro_batch_averaging_is_detected_as_wrong(336–353), test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective(356–380), test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective.shifted(369–377), test_training_trajectory_does_not_depend_on_the_micro_batch_size(383–396), test_monitor_evaluation_is_exact_for_any_chunk_size(399–409), _group_formulas(416–419), _fit_many(422–427), test_group_fit_equals_separate_fits_and_shares_inputs(430–449), test_group_fit_without_cache_is_identical(452–461), test_group_fit_isolates_a_formula_outside_its_domain(464–474), test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair(477–501), test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume(504–517). Importuri: json, numpy, phonolab.ast, phonolab.end_to_end, phonolab.features, pytest. Importatori nominali: tests/test_hardware_remediation.py, tests/test_optimizer_audit.py, tests/test_research_audit.py.
* **tests/test_export.py** — _rule(19–26), _model(29–38), test_stream_positions_causality_and_chunk_invariance(41–59), test_round_trip(63–76), _compile(79–87), test_compiled_scores_equal_python(91–128), test_fixed_point_certification_and_integer_evaluation(131–165), test_fixed_point_folds_the_full_scale_input_convention(168–190), test_native_scope_is_checked(193–196), test_stream_reuses_causal_rows_and_retries_smaller_blocks(199–217), test_stream_reuses_causal_rows_and_retries_smaller_blocks.bounded(204–207), test_aligned_causal_terms_survive_export(220–238), test_cli_stream_pcm16(241–254), test_history_unknown_and_ambiguity_have_distinct_statuses(257–269), test_startup_windows_are_not_transformed_and_domain_error_abstains(272–284), test_artifact_policy_requires_explicit_experiment_or_independent_validation(287–299), test_joint_law_roundtrip_and_explicit_native_rejection(302–315), test_native_projection_of_multiple_scalar_terms(318–349), test_native_phase_trajectory_wrap_and_mixed_types(352–367). Importuri: ctypes, dataclasses, json, numpy, pathlib, phonolab.ast, phonolab.export, phonolab.features, phonolab.optimize, phonolab.recognize, pytest, runpy, scipy.special, shutil, subprocess, sys. Importatori nominali: tests/test_hardware_remediation.py.
* **tests/test_features.py** — FeatureTests(10–121), FeatureTests.setUp(11–13), FeatureTests.test_validity_counts_real_samples_per_required_window(15–32), FeatureTests.test_per_sample_grid_and_nominal_grid_need_no_transforms(34–44), FeatureTests.test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally(46–61), FeatureTests.test_adaptive_activity_views_retain_original_coefficients(63–84), FeatureTests.test_activity_events_report_trailing_and_total_duration_separately(86–96), FeatureTests.test_resident_device_matches_cpu_without_host_fft_download(98–121). Importuri: numpy, phonolab.features, phonolab.fourier, unittest, unittest.mock. Importatori nominali: niciunul identificat.
* **tests/test_fourier.py** — FourierTests(18–192), FourierTests.setUp(19–21), FourierTests.test_fft_inverse_and_complete_conjugate_spectrum(23–29), FourierTests.test_stft_all_windows_preserve_native_multichannel_audio(31–41), FourierTests.test_inverse_reports_noninvertible_window_grid(43–46), FourierTests.test_pcm_recovery_and_precision_are_experimentally_checked(48–57), FourierTests.test_dual_reuses_raw_complex_rows_and_respects_hop(59–69), FourierTests.test_cache_invalidates_for_audio_window_and_origin(71–81), FourierTests.test_causal_frame_never_reads_future_samples(83–93), FourierTests.test_observed_frequency_and_raw_phase_are_retained(95–105), FourierTests.test_rectangular_incremental_and_direct_match(107–118), FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles(120–130), FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap(132–140), FourierTests.test_physical_frequency_lookup_changes_bin_across_resolutions(142–148), FourierTests.test_oom_retry_preserves_every_row_once(150–166), FourierTests.test_oom_retry_preserves_every_row_once.compute(153–156), FourierTests.test_window_search_visits_every_length_and_resumes(168–174), FourierTests.test_cpu_automatic_benchmark_reports_measured_batch_rate(176–181), FourierTests.test_cuda_matches_cpu_when_hardware_is_available(183–192). Importuri: numpy, phonolab.fourier, phonolab.hardware, unittest, unittest.mock. Importatori nominali: niciunul identificat.
* **tests/test_fusion.py** — _reference_decide_status(9–44), _rule(47–51), _scores(54–61), test_fused_decision_kernel_equals_the_row_rule(65–78), test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes(81–90), _reference_totals(93–140), test_fused_summary_accumulation_is_bit_identical(144–166), _reference_frames(169–177), test_fused_frame_builder_is_bit_identical(181–203). Importuri: collections, numpy, phonolab.fourier, phonolab.recognize, phonolab.validation, pytest. Importatori nominali: niciunul identificat.
* **tests/test_gradient_audit.py** — one_torch_thread(15–19), specimens(25–48), formula(51–52), prepared(59–64), test_tied_extreme_is_exact_and_shares_the_subgradient_between_ties(67–95), test_tied_extreme_subgradient_does_not_depend_on_class_order(98–109), test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes(112–122), test_directional_comparison_separates_kinks_from_wrong_gradients(125–146), test_verification_restores_every_coefficient_bit_for_bit(149–159), test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training(162–183), test_false_positive_is_never_accepted_even_with_full_sensitivity(186–214), test_false_positive_is_never_accepted_even_with_full_sensitivity.row(191–194), test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average(217–230), test_pair_aggregation_option_lies_between_mean_and_worst_pair(233–247), test_gradient_verification_never_changes_the_trained_coefficients(250–260). Importuri: numpy, phonolab.ast, phonolab.end_to_end, phonolab.validation, pytest. Importatori nominali: niciunul identificat.
* **tests/test_hardware_remediation.py** — _data(27–28), test_precision_probe_is_not_vacuous_at_the_zero_decision(35–41), test_auto_precision_rejects_float32_when_only_the_features_disagree(44–51), test_explicit_float32_is_kept_but_a_failed_probe_is_reported(54–58), test_auto_precision_is_verified_again_at_the_selected_coefficients(61–88), test_auto_precision_is_verified_again_at_the_selected_coefficients.probe(66–71), test_auto_precision_is_verified_again_at_the_selected_coefficients.spy(77–81), test_auto_precision_keeps_training_bit_identical_when_float32_passes(91–98), _store(105–108), test_device_copies_of_read_only_arrays_never_alias_and_never_warn(112–131), test_joint_fit_accepts_read_only_inputs_everywhere(134–144), test_utf8_streams_reconfigure_a_windows_code_page(151–163), test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console(166–180). Importuri: io, json, numpy, os, pathlib, phonolab, phonolab.end_to_end, phonolab.export, pytest, subprocess, sys, test_end_to_end, test_export, warnings. Importatori nominali: niciunul identificat.
* **tests/test_incremental.py** — _rfft(12–13), _direct(16–17), test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise(25–35), test_incremental_run_matches_direct_fft_for_every_window_hop_and_length(39–63), test_failed_checks_fall_back_to_direct_transforms(66–74), test_corrupted_recurrence_is_detected_and_repaired(77–94), test_corrupted_recurrence_is_detected_and_repaired.corrupted(81–85), test_uniform_runs_partition_sorted_positions(97–103), test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers(107–131), test_auto_policy_measures_once_and_never_uses_a_slower_path(134–157), test_short_runs_and_cuda_requests_keep_the_direct_fft(160–171), test_doctor_reports_incremental_fourier_on_the_cpu(174–181), test_spectrum_command_accepts_the_incremental_algorithm(184–199). Importuri: numpy, phonolab, phonolab.fourier, phonolab.incremental, pytest, scipy, scipy.io. Importatori nominali: niciunul identificat.
* **tests/test_integrity.py** — test_integer_pcm_scaling_is_exactly_invertible(17–23), test_wav_fft_and_stft_reconstruct_the_original_samples(27–48), test_verify_command_reports_exact_integer_recovery_in_full_scale(51–59), test_overlapping_phonemes_are_two_labels_not_a_combined_class(62–73), test_new_class_extends_the_vocabulary_without_code_changes(76–82). Importuri: json, numpy, phonolab.benchcorpus, phonolab.dataset, phonolab.fourier, pytest, scipy.io, subprocess, sys. Importatori nominali: niciunul identificat.
* **tests/test_invariance.py** — _corpus(6–19), test_an_invariant_relation_is_verified_without_a_classifier(22–29), test_speaker_identity_is_not_mistaken_for_a_phonetic_invariant(32–37), test_labels_unrelated_to_the_outputs_fail_the_recording_permutation_test(40–45), test_multi_label_and_nonfinite_rows_are_excluded_and_complex_outputs_are_split(48–55), test_constant_outputs_and_a_single_speaker_are_reported_not_verified(58–61). Importuri: numpy, phonolab.invariance. Importatori nominali: niciunul identificat.
* **tests/test_maxwell.py** — test_m1000m_profile_follows_the_maxwell_capabilities(28–43), test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected(46–59), _fake_torch_cuda(62–70), test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly(73–81), test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile(84–98), _fake_cupy(101–109), test_cupy_built_for_cuda_13_is_not_used_on_maxwell(112–122), _Event(125–136), _Event.__init__(126–127), _Event.record(129–130), _Event.query(132–133), _Event.synchronize(135–136), _Stream(139–141), _Stream.wait_stream(140–141), _fake_cuda_namespace(144–150), _fake_cuda_namespace.stream(146–147), _TorchProxy(153–158), _TorchProxy.__init__(154–155), _TorchProxy.__getattr__(157–158), _staging_run(161–187), test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied(190–194), test_the_staging_check_detects_the_previous_unsynchronized_reuse(197–203), test_the_staging_check_detects_the_previous_unsynchronized_reuse.NoWait(198–200), test_the_staging_check_detects_the_previous_unsynchronized_reuse.NoWait.synchronize(199–200), test_doctor_without_cuda_records_no_verdict(206–213), test_doctor_checks_run_end_to_end_with_a_simulated_device(216–241), test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent(220–230), test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.__init__(221–223), test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.record(225–227), test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.elapsed_time(229–230). Importuri: contextlib, numpy, phonolab, phonolab.doctor, phonolab.end_to_end, phonolab.hardware, pytest, sys, time, types. Importatori nominali: niciunul identificat.
* **tests/test_optimize.py** — test_model_gradient_matches_finite_differences_with_groups(21–41), test_bounded_projected_and_derivative_free_optimization(44–53), test_bounded_projected_and_derivative_free_optimization.loss(45–46), test_bounded_projected_and_derivative_free_optimization.gradient(48–49), test_decision_rule_accepts_complex_tensors_and_rejects_constant_features(56–69), test_alignment_changes_coordinates_without_rewriting_spectrum(72–90), test_evolution_resume_preserves_rng_and_weak_parents(93–108), test_formula_ast_parameters_learn_from_multichannel_relationship(111–124), test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair(127–150). Importuri: json, numpy, phonolab.ast, phonolab.optimize, pytest. Importatori nominali: niciunul identificat.
* **tests/test_optimizer_audit.py** — one_torch_thread(22–26), _state(29–32), test_restart_decay_is_applied_once(35–53), test_nonfinite_rollback_halves_the_rate_once(56–67), test_complex_outputs_get_a_quadratic_decision_by_default(70–79), test_random_phase_classes_need_the_quadratic_decision(82–90), test_no_restart_and_no_stop_before_the_epoch_gate(93–106), test_adaptive_budget_learning_rate_and_coverage_are_recorded(109–128), test_a_constant_decision_is_never_reported_as_converged(131–147), test_legacy_checkpoints_resume_only_under_their_own_schedule(150–165), test_many_classes_learn_a_useful_decision(169–175), test_non_informative_data_does_not_produce_a_useful_decision(178–182), test_optimization_status_keeps_failures_apart_from_rejections(185–202), test_decision_diagnostics_separate_argmax_from_the_strict_rule(205–221), test_decision_diagnostics_separate_argmax_from_the_strict_rule.item(208–212), test_journal_refuses_another_algorithm_revision(224–232), test_reports_are_appended_during_the_run(235–251). Importuri: csv, json, numpy, optimizer_benchmark, pathlib, phonolab.end_to_end, phonolab.optimize, phonolab.research, phonolab.state, phonolab.validation, pytest, sys, test_end_to_end. Importatori nominali: niciunul identificat.
* **tests/test_pipeline.py** — test_cli_research_checkpoint_and_independent_stream(15–153), test_cli_research_checkpoint_and_independent_stream.run(21–24), test_cli_research_checkpoint_and_independent_stream.checked_inputs(36–38), test_cli_research_checkpoint_and_independent_stream.checked_predict(40–42), test_cli_research_checkpoint_and_independent_stream.replace_one_sample(133–137), test_replay_fits_new_unicode_inventory(156–178), test_gradient_and_recognizer_sizes_from_classes(182–197), test_long_formula_on_short_clips_cannot_learn_padding(200–215), test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial(218–245), test_pipeline_autotuner_returns_measured_bounds(248–255), test_joint_research_fits_formulas_of_one_terminal_set_together(258–285), _noise_corpus(288–300), test_invariance_is_verified_before_the_classifier_and_can_gate_formulas(303–325), test_command_line_mappings_survive_powershell_quote_stripping(328–341). Importuri: json, numpy, pathlib, phonolab, phonolab.dataset, phonolab.export, phonolab.optimize, phonolab.recognize, phonolab.research, phonolab.state, phonolab.textmap, phonolab.tuning, pytest, scipy.io. Importatori nominali: niciunul identificat.
* **tests/test_pipeline_overlap.py** — test_prefetcher_keeps_order_works_ahead_and_raises_in_place(25–42), test_prefetcher_keeps_order_works_ahead_and_raises_in_place.work(28–33), test_prefetcher_closed_early_stops_producing(45–58), test_prefetcher_closed_early_stops_producing.work(49–52), test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop(61–81), test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop.compute(62–65), _samples(84–86), _engine(89–91), test_cuda_streamed_fft_equals_the_sequential_and_cpu_results(95–109), test_cuda_streamed_fft_is_correct_only_because_it_waits(112–129), test_cuda_streamed_fft_is_correct_only_because_it_waits.Lazy(114–120), test_cuda_streamed_fft_is_correct_only_because_it_waits.Lazy.synchronize(115–116), test_cuda_streamed_fft_is_correct_only_because_it_waits.Lazy.done(119–120), test_two_devices_alternate_batches_with_identical_results(132–141), test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row(144–152), test_a_slot_is_rewritten_only_after_its_copy_completed(155–169), test_event_completion_is_read_through_both_event_apis(172–184), test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download(187–205), test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download.Broken(199–201), test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download.Broken.get(200–201), test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged(208–216), test_research_results_do_not_depend_on_the_pipeline(220–253), test_doctor_measures_the_pipeline_on_a_simulated_device(256–262). Importuri: fake_cuda, json, numpy, pathlib, phonolab, phonolab.fourier, phonolab.hardware, phonolab.pipeline, phonolab.state, pytest, sys, threading, time. Importatori nominali: niciunul identificat.
* **tests/test_research_audit.py** — one_torch_thread(40–44), _data(47–48), _spectral_only(51–56), _assert_verified(59–64), test_fit_joint_verifies_gradients_without_time_frames(71–74), test_fit_joint_many_verifies_gradients_without_time_frames(77–84), test_a_defect_in_one_formula_is_isolated_from_the_group(87–108), test_a_defect_in_one_formula_is_isolated_from_the_group.selective(93–96), test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks(111–122), test_feature_methods_have_one_return_shape_each(125–150), test_feature_methods_have_one_return_shape_each.spy(130–135), test_inputs_with_validity_always_returns_a_pair(153–165), test_stats_delta_accepts_counters_that_appear_during_the_run(172–180), test_journal_accumulates_new_counters_and_keeps_maxima(183–191), _corpus(194–199), _joint(206–209), _counting_launches(212–222), _counting_launches.evaluate_group(216–220), _discover(225–227), test_counters_appearing_mid_research_are_journaled_and_resumed(230–254), _raise_bug(261–262), test_record_failure_separates_defects_from_rejections(265–299), _break_joint_gradient_checks(302–308), _break_joint_gradient_checks.broken(304–306), test_joint_research_without_pcm_frames_verifies_gradients_on_cpu(311–326), test_systematic_defect_stops_the_research_and_retry_reevaluates(329–377), test_replay_filter_reevaluates_only_formulas_failed_by_a_defect(380–410), test_replay_filter_reevaluates_only_formulas_failed_by_a_defect.model(386–390), test_research_on_the_simulated_cuda_device_has_no_software_errors(418–452), test_doctor_checks_the_complete_research_path_on_the_simulated_device(455–466), test_doctor_research_check_fails_on_a_software_error(469–476). Importuri: fake_cuda, json, numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, phonolab.failures, phonolab.features, phonolab.optimize, phonolab.state, pytest, sys, test_end_to_end. Importatori nominali: niciunul identificat.
* **tests/test_simplify.py** — n(10–11), test_exact_rules_are_bit_identical(27–31), test_algebraic_rules_are_reported_but_not_exact(34–39), test_non_identities_are_not_rewritten_and_are_detected(42–45), test_fingerprint_separates_different_formulas_and_matches_equivalent_ones(48–52), test_every_exact_simplification_of_the_grammar_stays_in_the_grammar(55–65). Importuri: phonolab.ast, phonolab.enumerate, phonolab.simplify, pytest. Importatori nominali: niciunul identificat.
* **tests/test_stage_b.py** — _pcm(23–24), _write_table(27–32), _segment(35–38), common_voice(42–77), test_common_voice_tables_index_clip_stems_and_report_contradictions(80–90), test_textual_evidence_links_segments_without_inventing_identities(93–103), test_audio_matching_links_the_remaining_segments_uniquely(106–112), test_identical_candidate_clips_are_an_ambiguous_match_not_a_choice(115–119), test_conflicting_evidence_and_existing_client_ids_are_conflicts(122–128), test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons(131–145), test_unlinked_segments_can_be_declared_source_recordings(148–156), test_best_alignment_finds_the_offset_and_rejects_unrelated_audio(159–164), test_compressed_clips_are_decoded_at_their_native_rate_and_matched(168–180), _wav(185–187), esc50(191–200), test_esc50_requires_the_licence_and_keeps_groups_inside_one_role(203–215), test_human_vocal_sounds_are_an_explicit_separate_group(218–223), test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences(226–254), test_musan_imports_noise_and_vocal_free_music_only(257–270), test_own_recordings_chunking_resampling_and_incremental_update(273–292), test_dataset_audit_reports_units_negatives_bounds_and_previous_use(297–315), test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers(318–331), test_declared_split_conflicts_are_reported_by_the_audit(334–347), test_speaker_unit_declarations_and_weakest_alias(350–362), test_cli_stage_b_commands(365–375), test_research_journal_records_what_speaker_means(378–392). Importuri: csv, json, math, numpy, phonolab.cli, phonolab.dataset, phonolab.dataset_audit, phonolab.negatives, phonolab.research, phonolab.speakers, pytest, scipy.io, scipy.signal, shutil, subprocess. Importatori nominali: niciunul identificat.
* **tests/test_stage_b_fixes.py** — _pcm(19–20), _table(23–28), _down(31–33), cv(37–49), _corpus(52–60), test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin(65–76), test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link(79–89), test_short_segments_are_not_linked_by_audio_alone(92–103), test_contradictory_evidence_inside_one_speaker_group(106–122), _textgrid_long(127–139), _textgrid_long.tier(128–134), _textgrid_short(142–148), test_textgrid_long_short_and_utf16_formats(151–160), built(164–202), test_corpus_metadata_links_speakerN_segments_to_their_clips(205–221), test_speaker_values_are_not_clip_names_without_metadata(224–233), test_corpus_metadata_contradictions_and_suspect_labels(236–252), _noise(260–262), _roles(265–267), esc(271–278), test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move(281–300), test_update_refuses_changed_import_parameters(306–315), test_update_of_an_earlier_manifest_is_verified_from_the_rows(318–331), test_update_refuses_edited_splits_dropped_files_and_declared_role_changes(334–360), _voice(368–373), _speech_corpus(376–386), used(390–397), _levels(400–401), test_fully_identified_new_corpus_is_independent(404–408), test_unknown_persons_or_sources_make_independence_unverified(411–416), test_converted_audio_and_overlapping_cuts_are_not_independent(419–441), test_same_source_recording_in_another_format_is_not_independent(444–448), test_short_records_and_earlier_fingerprint_files_are_unverified(451–463), test_mp3_conversion_of_used_audio_is_found(467–482), test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage(485–492). Importuri: csv, json, math, numpy, phonolab.corpus_links, phonolab.dataset, phonolab.dataset_audit, phonolab.negatives, phonolab.speakers, pytest, scipy.io, scipy.signal, shutil, subprocess. Importatori nominali: niciunul identificat.
* **tests/test_stage_c.py** — results(26–33), results.get(29–32), test_config_and_grid(36–46), test_original_complex_stft_is_kept(49–62), test_reconstruction(65–68), test_constant_frequencies(71–86), test_no_invented_points_when_unresolvable(89–98), test_linear_chirps(101–112), test_nonlinear_trajectories(115–128), test_amplitude_functions(131–145), test_appearance_and_disappearance(148–160), test_crossing_keeps_identity(163–171), test_transients_and_noise(174–191), test_near_zero_amplitude(194–203), test_phase_change(206–216), test_same_structure_at_every_resolution(219–226), test_harmonic_complex(229–241), test_distributed_regions(244–253), test_streaming_equals_offline(256–269), test_causal_prefix(272–277), test_edge_frames_are_flagged(280–282), test_flags_and_peaks(285–302), test_local_fit_derivatives(305–313), test_relations_and_event_order(316–328), test_latency_report(331–340), test_deterministic_regeneration(343–351), test_measure_dataset_resume_and_regeneration(354–386), test_measure_cli(389–399). Importuri: __future__, math, numpy, phonolab, phonolab.cli, phonolab.dataset, phonolab.fourier, phonolab.measure_run, phonolab.measurement, phonolab.tracking, pytest, sqlite3. Importatori nominali: niciunul identificat.
* **tests/test_stage_c2.py** — _tone(21–24), _interior(29–33), _exterior(36–56), _variants(64–71), test_internal_values_and_states_do_not_depend_on_the_exterior(75–89), test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive(92–102), test_internal_dependency_interval_is_inside_the_segment_and_catalogued(105–129), test_record_analysis_cannot_produce_internal_descriptors(132–135), test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution(141–161), test_region_floor_is_compared_in_raw_power_units(164–185), test_spectral_gradient_uses_only_bins_above_the_floor(188–203), test_temporal_derivatives_never_span_a_gap(208–223), test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps(226–247), test_track_slope_is_not_fitted_across_an_interruption(250–259), test_cross_resolution_relations_compare_the_same_physical_times(264–290), test_peak_persistence_counts_only_times_both_resolutions_measure(293–298), test_causal_resolutions_are_matched_by_window_centre(301–311), test_low_amplitude_and_unresolved_components_never_become_absent(316–326), test_mixture_check_needs_every_longer_resolution(329–350), test_absent_requires_every_frame_measurable_and_nothing_flagged(353–375), _corpus(380–383), _rewrite_transcript(386–392), _refuse_measuring(395–403), _refuse_measuring.fail(398–400), test_metadata_change_reuses_the_acoustics(406–425), test_changed_audio_with_the_same_name_is_remeasured(428–451), test_interval_change_recomputes_only_that_interval(454–477), test_metadata_fields_roundtrip_and_excluded_rows(480–511), test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size(519–549), test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future(552–575), test_lost_block_restart_equals_a_fresh_stream(578–597), test_numeric_audit_of_every_descriptor_family_passes(602–609), test_surface_audit_command_writes_strict_json_and_markdown(612–624), test_surface_audit_command_writes_strict_json_and_markdown.refuse(619–620). Importuri: __future__, json, numpy, phonolab, phonolab.causal, phonolab.cli, phonolab.measurement, phonolab.surface_audit, phonolab.surfaces, phonolab.tracking, pytest, scipy.io, test_stage_c_context. Importatori nominali: niciunul identificat.
* **tests/test_stage_c3.py** — _ar1(27–33), _user_design(36–44), _rejections(47–56), test_autocorrelated_null_with_time_ordered_labels_is_calibrated(60–78), test_autocorrelated_null_with_time_ordered_labels_is_calibrated.generate(67–72), test_position_covariate_keeps_the_null_calibrated_and_gives_power(81–91), test_unbalanced_groups_ordered_in_time_are_calibrated(94–109), test_unbalanced_groups_ordered_in_time_are_calibrated.generate(97–106), test_session_dependence_needs_the_session_as_cluster(112–132), test_session_dependence_needs_the_session_as_cluster.generate(117–127), test_duration_confound_is_adjusted_and_flagged(135–158), test_duration_confound_is_adjusted_and_flagged.generate(138–148), test_heavy_tails_and_heteroscedastic_recordings_are_calibrated(161–173), test_heavy_tails_and_heteroscedastic_recordings_are_calibrated.generate(164–170), test_effect_interval_covers_the_true_within_recording_share(177–200), test_bias_correction_removes_the_null_effect_of_many_small_recordings(203–215), test_insufficient_when_independent_units_are_too_few_or_groups_unseen(218–231), _stat_table(234–249), test_pseudo_replication_and_a_real_effect_through_context_dependence(252–263), test_cluster_unit_is_the_coarsest_nesting_identity(266–271), sine16(277–281), _track(284–289), _surface(292–295), test_scattered_clean_points_are_not_a_long_track(298–317), test_a_run_of_consecutive_clean_points_is_a_long_track(320–338), test_no_track_candidate_is_evidenced_absence(341–347), sine_16_64(353–358), _cross(361–364), test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero(367–379), test_confirmed_absence_and_partial_coverage(382–392), test_flagged_candidates_are_excluded_frames_not_zeros(395–411), test_track_count_change_needs_complete_evidence_on_both_sides(414–425), test_descriptor_catalogue_lists_the_new_descriptors(428–437), test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect(440–455). Importuri: __future__, dataclasses, numpy, phonolab, phonolab.context, phonolab.measurement, phonolab.surfaces, pytest. Importatori nominali: niciunul identificat.
* **tests/test_stage_c5.py** — _t(23–24), _tone(27–28), _chirp(31–34), _gated(37–39), single_components(42–54), mixtures(57–62), _counts(65–79), test_status_packing_and_precedence(84–93), test_two_component_resolution_is_the_minus_6_db_width(97–109), test_single_component_is_never_a_mixture(115–122), test_vibrato_is_one_component_at_every_resolution(125–130), test_simultaneous_components_are_detected_where_a_longer_window_resolves_them(136–143), test_physical_limit_a_window_that_does_not_resolve_says_nothing(146–155), test_harmonic_complex_off_harmonic_points_are_never_clean(158–167), _evidence(172–182), test_each_point_counts_one_frame_per_longer_resolution(185–199), test_a_nearly_identical_resolution_adds_no_mixture_claim(202–207), test_local_measurements_do_not_depend_on_other_resolutions(212–225), _mixture_and_components(230–234), test_causal_engine_applies_the_offline_rule(237–248), test_stream_equals_offline_causal_with_flags_and_statuses(251–274), test_available_sample_covers_the_residual(277–290), test_latency_report_separates_local_measurement_from_confirmation(293–309). Importuri: __future__, numpy, phonolab, phonolab.causal, phonolab.measurement, phonolab.tracking, pytest. Importatori nominali: niciunul identificat.
* **tests/test_stage_c5b.py** — _points(20–33), test_half_millisecond_window_measures_nothing(37–40), test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed(43–48), test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution(53–62), test_chirp_instantaneous_frequency_is_measured_at_the_reassigned_time(66–70), test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence(73–83), test_stft_reconstruction_is_exact_at_every_resolution(87–91). Importuri: __future__, numpy, phonolab.measurement, phonolab.tracking, pytest. Importatori nominali: niciunul identificat.
* **tests/test_stage_c_context.py** — _tones(19–22), _state(25–27), test_parameter_roles_cover_every_field_and_reliability_only_tightens(32–42), test_resolutions_up_to_240_ms_and_very_short(45–58), test_new_cosine_windows_measure_a_tone(62–70), test_closed_form_window_response_equals_direct_sum(74–85), _measure(90–95), test_energy_is_parseval_normalised_and_stable_across_resolutions(98–108), test_record_analysis_is_refused_for_internal_descriptors(111–114), test_unmeasurable_is_not_absent(117–148), test_gradients_and_displacement_follow_a_chirp(151–164), test_causal_cross_resolution_alignment_by_physical_time(167–186), test_transient_states(189–199), _corpus(207–250), test_load_context_verifies_every_position(253–258), test_load_context_searches_moved_and_excludes_altered_segments(261–267), test_source_in_two_partitions_is_refused(270–276), test_measure_context_modes_cache_and_test_guard(279–305), _table(308–322), test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs(325–341), test_forbidden_inputs_are_refused(344–352), test_parameter_exploration_uses_train_only(355–368), test_context_cli(371–395), test_mapping_file_with_bom(398–403). Importuri: __future__, json, numpy, phonolab, phonolab.cli, phonolab.context, phonolab.fourier, phonolab.measurement, phonolab.surfaces, phonolab.textmap, phonolab.tracking, pytest, scipy.io. Importatori nominali: tests/test_stage_c2.py.
* **tests/test_stage_c_fixes.py** — _signal(19–27), _run_stream(30–41), test_describe_follows_the_alignment(46–59), test_causal_cross_resolution_alignment_uses_window_centres(62–72), test_stationary_tone_is_not_nonstationary_in_causal_mode(75–88), test_causal_descriptors_regenerate_exactly(91–113), test_prefix_on_every_quantity(116–132), test_bounded_stream_equals_offline_and_full_history(137–147), test_long_stream_memory_is_bounded(150–166), test_lost_block_restarts_without_interpolation(169–200), test_explicit_restart_and_discontinuity(203–219), _rewrite(224–249), test_resume_updates_metadata_without_recomputing(252–273), test_resume_follows_partition_changes_and_removes_stale_rows(276–297), test_identical_audio_reuses_the_computation_and_is_reported(300–328), test_partition_integrity_flags_stored_leaks(331–343), test_declared_latency_covers_measured_availability(346–362). Importuri: __future__, csv, numpy, phonolab.causal, phonolab.dataset, phonolab.measure_run, phonolab.measurement, phonolab.tracking, pytest, shutil, sqlite3. Importatori nominali: niciunul identificat.
* **tests/test_stage_d.py** — _design(19–45), _true_share(48–49), test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error(54–72), test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared(75–91), test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode(94–125), test_speaker_by_phoneme_interaction_is_estimated_from_replicated_cells(128–138), test_effects_not_separable_with_insufficient_data_are_reported_not_guessed(141–152), test_systematically_missing_measurements_are_reported_as_coverage_bias(155–162), test_apparently_distinctive_property_driven_by_duration_or_context(165–175), _speaker_corpus(180–197), test_known_cancellation_relations_are_recovered_on_held_out_units(200–213), test_power_relation_exponent_is_estimated_on_discovery_units(216–223), test_constant_formula_is_never_a_result(226–238), test_held_out_units_never_influence_discovery(241–251), test_relations_respect_units_and_missing_states(254–266), test_profiles_incremental_equal_batch_and_three_states(271–298), test_shared_and_specific_properties_within_one_unit(301–311), test_evidence_indicators_are_not_candidate_properties(316–321), _eventset(324–337), test_orchestrator_refuses_validation_and_test(340–343), test_orchestrator_end_to_end_on_synthetic_events(346–371), test_signal_level_events_recover_speaker_scaled_components(376–394), test_stage_d_audit_command_passes(397–407), test_outlier_driven_relation_is_not_a_candidate(410–434). Importuri: json, math, numpy, phonolab.cancellation, phonolab.cli, phonolab.decompose, phonolab.events, phonolab.measurement, phonolab.profiles, phonolab.stage_d, phonolab.surfaces, pytest. Importatori nominali: tests/test_stage_d2.py, tests/test_stage_d4.py.
* **tests/test_stage_d2.py** — _ranked_corpus(29–41), _logratio_search(44–49), test_invariant_between_high_rank_components_is_found_without_a_rank_limit(52–58), test_invariant_between_very_distant_frequencies(61–65), _chirp(68–72), _components(75–77), test_same_median_different_trajectories_are_separated_by_shape_features(80–88), test_event_order_is_the_only_distinctive_property(91–116), test_spectral_shape_without_peaks_is_seen_by_the_band_family(119–135), test_cross_resolution_correspondence_is_physical_not_by_rank(138–158), test_cross_resolution_correspondence_is_physical_not_by_rank.row(139–142), test_relative_phase_is_distinctive_and_time_shift_invariant(161–179), test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation(182–196), test_only_a_combination_of_two_properties_is_distinctive(199–212), _presence_set(215–230), test_property_specific_to_a_single_rare_class_is_kept(233–245), test_relation_distinctive_only_through_an_extreme_value_is_flagged(248–265), test_apparent_stability_from_very_low_coverage_is_not_reported_as_stable(268–276), test_crossing_components_lose_their_certain_rank_but_stay_measured(279–290), test_no_demonstrable_invariant_gives_no_confirmed_relation(293–302), test_per_point_uncertainty_calibration_is_conservative(307–328), test_grammar_respects_units_scales_and_has_no_fixed_span(331–350), test_affinely_equivalent_expressions_have_one_fingerprint(353–358), test_reliability_marks_relations_drowned_in_measurement_noise(361–371), test_every_component_is_measured_without_a_rank_cap(374–380), test_pair_relations_use_common_frames_only(383–391), test_selection_never_looks_at_held_out_values(394–411), test_implied_absent_needs_complete_certain_evidence(414–421). Importuri: math, numpy, phonolab.cancellation, phonolab.events, phonolab.grammar, phonolab.measurement, phonolab.stage_d, phonolab.surfaces, pytest, test_stage_d. Importatori nominali: niciunul identificat.
* **tests/test_stage_d3.py** — _rejections(26–40), test_paired_bootstrap_keeps_its_level_under_the_null(44–47), test_paired_bootstrap_detects_a_real_reduction(50–51), test_min_statistic_is_tested_against_every_input_and_ambiguity_is_reported(54–66), _reduction(69–75), test_artificial_reductions_are_told_apart_from_a_true_removal(78–98), test_missing_interval_is_never_replaced_by_a_point_estimate(101–108), test_a_failed_input_is_never_dropped_to_let_a_relation_pass(111–123), test_residual_inflation_is_not_a_discovery_candidate(126–149), test_coverage_denominator_is_the_subset_population(152–161), test_lambda_audit_shows_attenuation_and_recovers_the_coefficient(164–179), test_reference_of_the_logarithm_changes_no_share(182–190), test_dependent_inputs_use_the_worst_case_propagation(193–212), _contrast_corpus(215–230), test_contrasts_find_hard_pairs_groups_and_complementary_properties(233–244), test_recording_sensitive_properties_are_not_used_by_the_cover(247–249), test_harmonic_structure_is_found_without_imposing_periodicity(252–277), test_phase_properties_moved_by_polarity_are_recording_sensitive(280–287), test_checkpoint_resumes_only_identical_analyses(290–295), test_every_family_keeps_a_floor_of_the_budget(298–313), test_relations_untestable_on_held_out_get_no_slot(316–331), test_relations_untestable_on_held_out_get_no_slot.item(321–323), _harmonic_field(334–353), test_harmonic_sieve_null_does_not_saturate_with_wide_windows(356–372), test_native_path_lists_identical_features_once_with_their_held_out_class(375–389), test_native_path_lists_identical_features_once_with_their_held_out_class.res(378–380), _blas_probe(392–398), test_parallel_workers_use_one_blas_thread_and_give_identical_results(402–434), test_parallel_workers_use_one_blas_thread_and_give_identical_results.no_fork(418–421), test_stage_d_measures_memory_without_the_posix_resource_module(437–446). Importuri: __future__, math, multiprocessing, numpy, os, phonolab, phonolab.cancellation, phonolab.contrasts, phonolab.decompose, phonolab.grammar, phonolab.harmonics, phonolab.inference, phonolab.phase_audit, phonolab.stage_d, phonolab.stage_d_audit, phonolab.surfaces, pytest, sys. Importatori nominali: tests/test_stage_d4.py.
* **tests/test_stage_d4.py** — _events(22–23), _tone(26–30), test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain(35–58), test_gls_slope_standard_errors_are_calibrated_on_the_real_chain(62–83), test_effective_information_never_counts_overlapping_windows_as_independent(86–100), test_a_trajectory_no_low_polynomial_describes_has_no_local_derivative(103–116), test_same_aggregates_different_evolution_are_distinguished(121–134), test_frequency_glide_derivatives_and_located_extremes(137–145), test_interruptions_of_a_component_are_measured(148–155), test_approach_and_separation_of_two_components(160–168), test_co_rising_components_and_ratio_of_frequency_slopes(171–177), test_relations_of_three_components_spacing_ratio(180–190), test_bartlett_effective_size_refuses_correlating_smooth_noise(193–201), test_event_order_is_tri_state_with_censoring(206–214), test_onsets_censored_by_the_interval_are_not_ordered(217–226), test_many_to_one_correspondence_is_kept_as_a_group(231–264), test_many_to_one_correspondence_is_kept_as_a_group.row(236–240), test_many_to_one_correspondence_is_kept_as_a_group.entry(242–247), test_one_to_one_correspondence_carries_uncertainty_and_reliability(267–273), test_group_delay_of_a_stationary_component_is_near_zero_and_stored(278–286), test_phase_jump_is_located(289–295), test_component_table_slopes_are_the_gls_values(298–306), _ledger_columns(311–322), test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests(325–342), test_a_phase_computed_by_another_algorithm_revision_is_not_reused(345–356), test_digests_cover_labels_metadata_and_aggregated_values(359–383), test_digests_cover_labels_metadata_and_aggregated_values.Table(375–379), test_relation_ledger_continues_a_larger_budget_without_repeating(386–408), test_an_interrupted_search_resumes_from_inside(411–439), test_an_interrupted_search_resumes_from_inside.failing(423–427), phase_audit(443–446), test_phase_audit_covers_every_phase_property_and_transform(449–460), test_phase_audit_gain_never_moves_a_phase_property(463–465), test_relative_phase_depends_on_polarity_not_on_the_time_origin(468–476), test_phase_audit_tolerance_includes_the_measurement_spread(479–484), _harmonic_series_field(487–526), test_harmonic_series_amplitudes_and_intonation_are_measured(529–538), test_appearance_of_periodicity_and_recurrent_aperiodic_band(541–555), test_co_evolution_uses_the_instantaneous_ratio(558–572), test_uncertainty_inventory_classifies_every_family(575–591), test_verdict_of_a_predicted_standard_error(594–600), test_propagated_standard_errors_are_never_anti_conservative_under_noise(603–613), test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds(616–630), test_mixed_event_chains_require_the_same_middle_event(633–650), test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product(653–664), test_no_slope_is_measured_below_its_physical_limit(667–675), test_coverage_by_duration_reports_the_physically_unmeasurable_share(678–703), test_exclusivity_overlap_rival_class_measurability_and_rare_labels(706–732), _confirmed_eventset(735–764), test_confirmed_speaker_full_flow_on_known_identities(767–789), test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se(792–811). Importuri: __future__, json, math, numpy, phonolab, phonolab.cancellation, phonolab.contrasts, phonolab.events, phonolab.grammar, phonolab.harmonics, phonolab.measurement, phonolab.phase_audit, phonolab.resolution_study, phonolab.stage_d, phonolab.stage_d_audit, phonolab.surfaces, phonolab.uncertainty, pytest, test_stage_d, test_stage_d3. Importatori nominali: tests/test_stage_d5.py.
* **tests/test_stage_d5.py** — _features(18–19), _complex(22–25), test_every_extremum_inflection_and_interval_is_listed_with_its_time(30–50), test_no_event_is_claimed_within_the_noise(53–59), test_indexed_events_reach_the_segment_features_with_units(62–70), test_pieces_split_where_no_window_covers_the_interval(75–78), test_no_derivative_spans_an_unmeasured_interval(81–94), test_every_level_ordered_pair_and_every_triplet_is_generated(99–104), test_chains_extend_beyond_any_rank_distance(107–114), test_chain_states_are_distinct_and_incomplete_chains_are_counted(117–130), _cols(135–136), test_missing_standard_error_is_unknown_not_zero(139–151), test_each_denominator_is_checked_against_its_own_uncertainty(154–170), test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors(175–189), _row(194–202), test_group_correspondence_is_validated_physically(205–227), test_only_valid_groups_give_group_relations(230–237), _table(242–260), test_aggregated_table_is_reused_only_with_verified_provenance(263–280), test_inputs_on_shared_samples_carry_their_correlation(285–304), test_grammar_inventory_lists_what_no_relation_uses(307–319), test_statistical_and_acoustic_reliability_are_reported_apart(322–335), test_rare_label_gets_an_exploratory_within_unit_path(338–351), test_periodicity_state_is_compared_across_resolutions(354–361), test_phase_fingerprint_covers_transitively_imported_modules(366–385), test_context_digest_covers_the_provenance(388–400), test_context_digest_covers_the_provenance.Table(391–396), test_ledger_cursor_persists_and_continues_without_abandoning_families(403–435), test_intervals_exist_only_where_a_step_decides_them(438–453). Importuri: __future__, numpy, pathlib, phonolab, phonolab.cancellation, phonolab.context, phonolab.contrasts, phonolab.events, phonolab.grammar, phonolab.harmonics, phonolab.measurement, phonolab.stage_d, phonolab.surfaces, phonolab.uncertainty, shutil, test_stage_d4. Importatori nominali: niciunul identificat.
* **tests/test_symbolic.py** — test_complex_matrix_tensor_dag_and_serialization(8–31), test_literal_dynamic_domains_budgets_and_future(34–49), test_batch_axis_preserved_for_mixed_logical_axes(52–67), test_typed_rank_unrank_resume_and_explicit_equivalence(70–93), test_implicit_many_component_search(96–102), test_forward_mode_matches_finite_differences(105–122), test_indexed_operator_json_resume_and_default_index_alias(125–138), test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks(141–167), test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks.memory_limited(154–158), test_matrix_spectral_operations_and_temporal_relations(170–190). Importuri: json, numpy, phonolab, phonolab.ast, phonolab.enumerate, pytest. Importatori nominali: niciunul identificat.
* **tests/test_validation.py** — _row(26–30), test_balances_speakers_recordings_and_windows(33–46), test_multilabel_silence_abstention_and_synthetic_separation(49–61), test_explicit_decisions_and_input_errors(64–74), test_acceptance_needs_nonconstant_model_and_independent_natural_evidence(77–109), test_acceptance_detects_train_validation_gap_and_numeric_failure(112–119), test_leave_one_out_protects_every_source_of_a_mixture(122–144), test_leave_one_out_protects_every_source_of_a_mixture.fit(133–137), test_permutations_reproducible_preserve_origin_linkage_and_correct_family(147–167), test_permutations_reproducible_preserve_origin_linkage_and_correct_family.score(155–158), test_reports_impossible_independent_split_and_nonexchangeable_labels(170–177), test_reports_folds_missing_positive_and_negative_controls(180–186), _strict_rows(192–203), test_strict_all_ordered_unicode_pairs_and_backgrounds(206–222), test_warmup_and_ambiguity_have_distinct_coverage_and_fn(225–241), test_target_scope_still_tests_every_other_phoneme_and_background(244–254), test_background_false_positives_and_tts_provenance(257–272), test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train(275–295), test_abstention_negative_is_not_a_false_alarm_or_correct_rejection(298–306), test_unknown_is_scored_against_permuted_reference_without_leaking_original_label(309–318), test_permutations_keep_negative_augmentations_unlabeled(321–334), test_permutations_keep_negative_augmentations_unlabeled.metric(328–330). Importuri: dataclasses, json, numpy, phonolab.validation, pytest. Importatori nominali: niciunul identificat.

### Texte normative și istoric citite în revizia e10e192

Documentele nu au simboluri, dependențe de execuție sau apelanți. Textul promptului definește o obligație. Rapoartele de implementare și cifrele istorice sunt tratate ca declarații de verificat. Corespondența cu simbolurile, neajunsurile și verificările experimentale se află în AUDIT_CERINTE_34.md.

| Cale | Linii | Interval citit | Obiect |
|---|---:|---|---|
|docs/STADIU-CERINTE-34.md|263|1–263|Contractul D, evoluția D3–D11, delimitări 14 și 18|
|docs/pasi/PAS-1.md|116|1–116|INTERFERENCE, prag și fragmentare|
|docs/pasi/PAS-2.md|77|1–77|staționaritate, ambiguitate, streaming|
|docs/pasi/PAS-3.md|80|1–80|traiectorii și grile|
|docs/pasi/PAS-4.md|101|1–101|grupuri, corespondențe|
|docs/pasi/PAS-5.md|114|1–114|gramatică, lanțuri, progres|
|docs/pasi/PAS-6.md|185|1–185|covarianță, coeficienți, stabilitate|
|docs/pasi/PAS-7.md|153|1–153|periodicitate, fază, clase rare|
|docs/pasi/PAS-8.md|175|1–175|proveniență, checkpoint, verdict|
|docs/pasi/PAS-9.md|397|1–397|unsprezece corecții și consumatori|

### phonolab/__init__.py

Interval inspectat integral 1–10 (10 linii). Versiunea pachetului, revizia optimizatorului și eticheta strategiei sunt constante diferite. Intră în proveniență și în CLI.

Simboluri și linii de definiție: modul fără definiții. Dependențe: niciuna. Importatori statici (inclusiv apelanți de test și reproductibilitate): punct de intrare / acces dinamic.

### phonolab/__main__.py

Interval inspectat integral 1–3 (3 linii). Lansează cli.main prin python -m phonolab. Vezi observația despre Windows spawn din contextul căii efective.

Simboluri și linii de definiție: modul fără definiții. Dependențe: .cli. Importatori statici (inclusiv apelanți de test și reproductibilitate): punct de intrare / acces dinamic.

### phonolab/hardware.py

Interval inspectat integral 1–517 (517 linii). Selecția SM 5.0, cubin/PTX, restrângerea loturilor, axe FFT și sincronizarea. EXPERIMENTAL_VALIDATION_REQUIRED pentru versiunea de driver, cuFFT și capacitatea de lansare reale.

Simboluri și linii de definiție: toolkit_supports@35, arch_list_supports@51, cuda_profile@72, torch_support@112, _cuda@127, _cpu_memory@149, default_memory_limit@163, _gpu_details@168, _nvidia_smi@197, inventory@213, retry_batches@234, FFTBackend@265, FFTBackend.__init__@268, FFTBackend.name@312, FFTBackend.overlap@315, FFTBackend.array_module@338, FFTBackend.resolve_device@341, FFTBackend.context@351, FFTBackend.oom_types@356, FFTBackend.release@361, FFTBackend.bounded_rows@368, FFTBackend.rfft_resident@377, FFTBackend._forward_gpu@389, FFTBackend.rfft@401, _RoundRobin@413, _RoundRobin.__init__@416, _RoundRobin.launch@421, _RoundRobin.finish@427, _RoundRobin.drain@431, benchmark@436. Dependențe: .pipeline, __future__, concurrent.futures, contextlib, cupy, numpy, os, platform, psutil, scipy, subprocess, time, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/cli, phonolab/doctor, phonolab/end_to_end, phonolab/fourier, phonolab/research, phonolab/tuning, tests/test_fourier, tests/test_maxwell, tests/test_pipeline_overlap.

### phonolab/config.py

Interval inspectat integral 1–203 (203 linii). Domeniul AST finit al motorului anterior, inclusiv grila de binuri, frecvențele fizice, istoricul și restaurarea configurației. Implicat în EN-02.

Simboluri și linii de definiție: window_order@16, number_grid@45, ResearchConfig@56, ResearchConfig.__post_init__@100, ResearchConfig.to_dict@132, ResearchConfig.to_dict.arrays@133, ResearchConfig.from_saved@142, ResearchConfig.dataset_options@166, ResearchConfig.domain_inputs@170. Dependențe: .ast, .features, dataclasses, decimal, itertools, unicodedata. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/cli, phonolab/experiments, phonolab/research.

### phonolab/cli.py

Interval inspectat integral 1–964 (964 linii). Fluxurile CLI pentru toate comenzile, separarea TRAIN/VAL/TEST în comenzile declarate, colectare și acceptare a tabelelor D, configurarea căutării, export, streaming. Limitările C/D urmează funcțiile apelate. EN-01.

Simboluri și linii de definiție: _non_negative@23, _positive@30, _csv@37, _operators@41, _mapping@51, _augmentation@60, _hardware@64, _add_hardware@69, _add_run@78, _add_discovery@84, _add_source@102, parser@107, _config@479, _print@501, utf8_streams@505, _verify@527, _spectrum@561, _stream@579, main@622. Dependențe: .__version__, .ast, .config, .context, .coverage, .dataset, .dataset_audit, .doctor, .experiments, .export, .fourier, .hardware, .jointbench, .measure_audit, .measure_run, .measurement, .negatives, .pipeline, .recognize, .research, .speakers, .stage_d, .stage_d_audit, .state, .surface_audit, .textmap, .tuning, argparse, dataclasses, json, numpy, pathlib, sounddevice, sys. Importatori statici (inclusiv apelanți de test și reproductibilitate): docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research, docs/rezultate-2.1/remediere-2.6.2/before_after, phonolab/__main__, phonolab/doctor, tests/test_hardware_remediation, tests/test_incremental, tests/test_pipeline, tests/test_pipeline_overlap, tests/test_research_audit, tests/test_stage_b, tests/test_stage_c, tests/test_stage_c2, tests/test_stage_c_context, tests/test_stage_d.

### phonolab/failures.py

Interval inspectat integral 1–138 (138 linii). Separarea respingerilor matematice de excepțiile software și reluarea din jurnal. Amprenta unei erori folosește tip și locație.

Simboluri și linii de definiție: Rejection@28, InsufficientData@32, is_mathematical@40, _frames@44, fingerprint@48, software_error_report@57, record_failure@74, SystematicSoftwareError@98, SystematicSoftwareError.__init__@101, SoftwareErrorMonitor@109, SoftwareErrorMonitor.__init__@112, SoftwareErrorMonitor.add@119, SoftwareErrorMonitor.total@123, SoftwareErrorMonitor.systematic@126, SoftwareErrorMonitor.check@132, SoftwareErrorMonitor.to_dict@137. Dependențe: .__version__, __future__, collections, numpy, pathlib, traceback. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/ast, phonolab/end_to_end, phonolab/optimize, phonolab/research, tests/test_research_audit.

### phonolab/tuning.py

Interval inspectat integral 1–74 (74 linii). Cronometrare loturi pe GPU/CPU. Timpii per subetapă CUDA necesită evenimente sau sincronizare pentru atribuire. Validarea pe SM 5.0 este experimentală.

Simboluri și linii de definiție: tune_pipeline@13, tune_pipeline.measure@42. Dependențe: .ast, .features, .fourier, .hardware, numpy, time. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/cli, phonolab/research, tests/test_pipeline.

### phonolab/pipeline.py

Interval inspectat integral 1–285 (285 linii). Planificarea loturilor, două sloturi DMA per dispozitiv, așteptare și retry OOM. EN-03. Necesită verificare cu stream asincron real.

Simboluri și linii de definiție: mode@44, set_mode@49, Prefetcher@56, Prefetcher.__init__@63, Prefetcher.__iter__@68, pipelined_batches@89, ThreadOverlap@130, ThreadOverlap.__init__@133, ThreadOverlap._pool@138, ThreadOverlap.launch@145, ThreadOverlap.finish@149, ThreadOverlap.drain@153, event_done@161, async_download@178, pinned_empty@200, _as_memory_error@207, StreamedRFFT@215, StreamedRFFT.__init__@218, StreamedRFFT._buffer@226, StreamedRFFT.launch@232, StreamedRFFT.finish@274, StreamedRFFT.drain@280. Dependențe: __future__, collections, concurrent.futures, numpy, os, threading, weakref. Importatori statici (inclusiv apelanți de test și reproductibilitate): docs/rezultate-2.1/remediere-2.6.2/before_after, phonolab/cli, phonolab/end_to_end, phonolab/fourier, phonolab/hardware, phonolab/research, tests/test_pipeline_overlap.

### phonolab/features.py

Interval inspectat integral 1–411 (411 linii). Observabile cauzale ale motorului clasic, fază în radiani, derivare în secunde, alegere bin fizic și propagarea măștii istoricului. EN-02.

Simboluri și linii de definiție: FeatureSpec@31, FeatureSpec.__post_init__@43, FeatureSpec.to_dict@57, FeatureSpec.from_dict@61, FeatureSpec.shape@64, FeatureSpec.hop@69, FeatureSpec.ancestor_count@73, FeatureSpec.window_ends@77, FeatureSpec.oldest_sample@82, FeatureSpec.memory_samples@88, FeatureSpec.type_spec@94, FeatureSpec.name@100, analysis_anchors@106, decision_anchors@121, history_valid@125, SourceValidity@138, FeatureValidity@147, FeatureExtractor@152, FeatureExtractor.__init__@153, FeatureExtractor.validity@160, FeatureExtractor.inputs_with_validity@183, FeatureExtractor.inputs@191, FeatureExtractor._device_audio@209, FeatureExtractor._inputs@222, FeatureExtractor._inputs.select@273, FeatureExtractor._bin@299, FeatureExtractor._needs_frame_scale@303, FeatureExtractor._frame_scale@307, FeatureExtractor._property@314, FeatureExtractor._property.wrap@328, FeatureExtractor._property.difference@331, FeatureExtractor._property.estimate@338, FeatureExtractor._property.detected@349, required_history@392, alignment_axes@396, apply_alignment@404. Dependențe: .ast, .fourier, .optimize, builtins, collections, contextlib, dataclasses, numpy. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/config, phonolab/export, phonolab/jointbench, phonolab/recognize, phonolab/research, phonolab/tuning, tests/test_distill, tests/test_end_to_end, tests/test_export, tests/test_features, tests/test_research_audit.

### phonolab/incremental.py

Interval inspectat integral 1–358 (358 linii). DFT recurentă, reducere modulo N, simetrie Hermite și verificare a capetelor de bloc. EN-04. Eroarea interioară necesită comparație experimentală cu FFT directă.

Simboluri și linii de definiție: Kernel@52, Kernel.taps@60, Kernel.half_width@64, Kernel.identity@68, window_kernel@72, _window_kernel@79, _full@107, apply_kernel@114, _real_dtype@154, _tables@159, _block_spectra@178, incremental_run@195, width_of@329, _block_groups@334, uniform_runs@344. Dependențe: __future__, dataclasses, functools, numpy. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/doctor, phonolab/fourier, tests/test_incremental.

### `tests/test_stage_d4.py` — 811 linii

Citit 1–811. Urmărite estimările GLS pe serii, ordinea cenzurată, suportul sintetic al armonicelor, amprentele, limita fizică de acoperire și confirmarea pe vorbitori. Cerințe: 2–13,16,19,21–33. Apelanți: pytest, test_stage_d5 pentru _ledger_columns. Dependențe: __future__, json, math, numpy, phonolab, phonolab.cancellation, phonolab.contrasts, phonolab.events, phonolab.grammar, phonolab.harmonics, phonolab.measurement, phonolab.phase_audit, phonolab.resolution_study, phonolab.stage_d, phonolab.stage_d_audit, phonolab.surfaces, phonolab.uncertainty, pytest, test_stage_d, test_stage_d3. Funcții/clase (inclusiv locale): _events(22–23), _tone(26–30), test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain(35–58), test_gls_slope_standard_errors_are_calibrated_on_the_real_chain(62–83), test_effective_information_never_counts_overlapping_windows_as_independent(86–100), test_a_trajectory_no_low_polynomial_describes_has_no_local_derivative(103–116), test_same_aggregates_different_evolution_are_distinguished(121–134), test_frequency_glide_derivatives_and_located_extremes(137–145), test_interruptions_of_a_component_are_measured(148–155), test_approach_and_separation_of_two_components(160–168), test_co_rising_components_and_ratio_of_frequency_slopes(171–177), test_relations_of_three_components_spacing_ratio(180–190), test_bartlett_effective_size_refuses_correlating_smooth_noise(193–201), test_event_order_is_tri_state_with_censoring(206–214), test_onsets_censored_by_the_interval_are_not_ordered(217–226), test_many_to_one_correspondence_is_kept_as_a_group(231–264), test_one_to_one_correspondence_carries_uncertainty_and_reliability(267–273), test_group_delay_of_a_stationary_component_is_near_zero_and_stored(278–286), test_phase_jump_is_located(289–295), test_component_table_slopes_are_the_gls_values(298–306), _ledger_columns(311–322), test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests(325–342), test_a_phase_computed_by_another_algorithm_revision_is_not_reused(345–356), test_digests_cover_labels_metadata_and_aggregated_values(359–383), test_relation_ledger_continues_a_larger_budget_without_repeating(386–408), test_an_interrupted_search_resumes_from_inside(411–439), phase_audit(443–446), test_phase_audit_covers_every_phase_property_and_transform(449–460), test_phase_audit_gain_never_moves_a_phase_property(463–465), test_relative_phase_depends_on_polarity_not_on_the_time_origin(468–476), test_phase_audit_tolerance_includes_the_measurement_spread(479–484), _harmonic_series_field(487–526), test_harmonic_series_amplitudes_and_intonation_are_measured(529–538), test_appearance_of_periodicity_and_recurrent_aperiodic_band(541–555), test_co_evolution_uses_the_instantaneous_ratio(558–572), test_uncertainty_inventory_classifies_every_family(575–591), test_verdict_of_a_predicted_standard_error(594–600), test_propagated_standard_errors_are_never_anti_conservative_under_noise(603–613), test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds(616–630), test_mixed_event_chains_require_the_same_middle_event(633–650), test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product(653–664), test_no_slope_is_measured_below_its_physical_limit(667–675), test_coverage_by_duration_reports_the_physically_unmeasurable_share(678–703), test_exclusivity_overlap_rival_class_measurability_and_rare_labels(706–732), _confirmed_eventset(735–764), test_confirmed_speaker_full_flow_on_known_identities(767–789), test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se(792–811), row(236–240), entry(242–247), Table(375–379), failing(423–427). Constatări: TS-02. Limită / verificare experimentală: întreruperea implică numai _discover_chunk, nu frontierele tranzacționale individuale.

### `tests/test_stage_d5.py` — 453 linii

Citit 1–453. Comparate oracolele de forma traiectoriei, perechi, grupuri, lanțuri, proveniență și corelația intrărilor cu contractul D11. Cerințe: 1–4,7,10,11,13,16,19,24–27,29,33. Apelanți: pytest. Dependențe: __future__, numpy, pathlib, phonolab, phonolab.cancellation, phonolab.context, phonolab.contrasts, phonolab.events, phonolab.grammar, phonolab.harmonics, phonolab.measurement, phonolab.stage_d, phonolab.surfaces, phonolab.uncertainty, shutil, test_stage_d4. Funcții/clase (inclusiv locale): _features(18–19), _complex(22–25), test_every_extremum_inflection_and_interval_is_listed_with_its_time(30–50), test_no_event_is_claimed_within_the_noise(53–59), test_indexed_events_reach_the_segment_features_with_units(62–70), test_pieces_split_where_no_window_covers_the_interval(75–78), test_no_derivative_spans_an_unmeasured_interval(81–94), test_every_level_ordered_pair_and_every_triplet_is_generated(99–104), test_chains_extend_beyond_any_rank_distance(107–114), test_chain_states_are_distinct_and_incomplete_chains_are_counted(117–130), _cols(135–136), test_missing_standard_error_is_unknown_not_zero(139–151), test_each_denominator_is_checked_against_its_own_uncertainty(154–170), test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors(175–189), _row(194–202), test_group_correspondence_is_validated_physically(205–227), test_only_valid_groups_give_group_relations(230–237), _table(242–260), test_aggregated_table_is_reused_only_with_verified_provenance(263–280), test_inputs_on_shared_samples_carry_their_correlation(285–304), test_grammar_inventory_lists_what_no_relation_uses(307–319), test_statistical_and_acoustic_reliability_are_reported_apart(322–335), test_rare_label_gets_an_exploratory_within_unit_path(338–351), test_periodicity_state_is_compared_across_resolutions(354–361), test_phase_fingerprint_covers_transitively_imported_modules(366–385), test_context_digest_covers_the_provenance(388–400), test_ledger_cursor_persists_and_continues_without_abandoning_families(403–435), test_intervals_exist_only_where_a_step_decides_them(438–453), Table(391–396). Constatări: TS-01. Limită / verificare experimentală: suite nerulate, nicio validare a unei reluări după un kill între două commit-uri.

### `phonolab/stage_d.py` — 3028 linii

Citit 1–3028. De la citirea PCM, cache și tabela rară la split, selecție, trei căi și export. Secțiuni citite 1–430, 431–830, 831–1240, 1241–1640, 1641–2050, 2051–2450, 2451–2770 și 2771–3028. De măsurat costul real al frontierei, comportarea spawn și revenirea după întrerupere. Cerințe: 1–13,15–17,19–33. Apelanți: CLI stage-d, stage_d_audit și teste D. Dependențe: .cancellation, .context, .contrasts, .coverage, .dataset, .decompose, .events, .grammar, .harmonics, .inference, .measurement, .phase_audit, .profiles, .provenance, .rare, .resolution_study, .surfaces, .tracking, .uncertainty, __future__, collections, concurrent.futures, csv, ctypes, glob, hashlib, heapq, itertools, json, math, multiprocessing, numpy, os, pathlib, pickle, psutil, re, resource, scipy.stats, site, sqlite3, threadpoolctl, time, typing, zlib. Funcții/clase verificate: StageDError(84–85), is_evidence(88–91), _refuse(94–96), _usage(99–113), _events_source(118–134), EventSet(137–287), __init__(146–160), shape(163–164), _build(166–170), raw(172–177), _certain_counts(179–189), column(191–206), present_counts(208–211), present_groups(213–218), dense(220–226), save(228–248), load(251–269), from_dense(272–278), from_rows(281–287), EventBuilder(290–322), __init__(293–296), add(298–311), finish(313–322), _dataset_digest(325–332), dataset_identity(335–348), collect_events(351–446), save(395–400), eventset_provenance(458–532), design_for(537–579), _init(587–588), _slim(591–600), _decompose_chunk(603–625), _blas_libraries(633–645), limit_blas_threads(648–673), _worker_init(676–679), _parallel(682–708), _chunks(711–712), _bh(715–721), decompose_features(724–759), rows_key(736–739), unit_profiles(764–797), recurrent_summary(800–826), label_deviations(829–873), family_of(878–883), mode_comparison(886–918), _label_share(921–922), family_summary(925–945), presence_exclusivity(948–989), _discover_chunk(994–998), _effects_chunk(1001–1008), _priority(1011–1026), relation_schedule(1029–1064), _chain_search(1072–1183), admit(1111–1126), _lazy_search(1186–1257), _LazyColumns(1260–1282), __init__(1264–1267), __contains__(1269–1270), __missing__(1272–1279), get(1281–1282), property_acoustics(1285–1301), _rare_coefficients(1304–1318), _rare_relations(1321–1412), score(1340–1369), evaluate_all(1371–1377), eager_stream(1382–1386), _rare_history(1415–1446), _rare_path(1449–1593), selection_history(1600–1641), cancellation(1644–1942), evaluate_all(1706–1725), _digest_json(1947–1948), _digest_value(1951–1978), value_digest(1981–1984), eventset_digest(1987–2008), context_digest(2011–2022), code_fingerprint(2042–2051), Checkpoint(2054–2147), __init__(2072–2088), _manifest_path(2090–2091), _write_manifest(2093–2096), code(2098–2102), _path(2104–2106), load(2108–2118), save(2120–2139), ledger(2141–2147), RelationLedger(2150–2345), __init__(2169–2192), search_id(2194–2199), record_history(2201–2226), _legacy(2228–2240), history(2242–2254), state(2256–2258), set_state(2260–2263), plan(2265–2292), begin(2294–2300), finish(2302–2308), target(2310–2312), frontier(2314–2317), save_frontier(2319–2324), evaluated(2326–2330), add(2332–2339), count(2341–2342), close(2344–2345), _columns(2357–2363), analyze(2366–2826), phase(2410–2413), cached(2431–2448), _write_csv(2831–2835), _feature_rows(2838–2853), share(2843–2844), write_report(2863–3021). Constatări: DSR-03–10, DSR-11, DSR-14–16, DSR-18–22

### `phonolab/rare.py` — 271 linii

Citit 1–271. Compararea medianelor și prezenței în aceeași unitate, separarea estimării descriptive, test exact, corecție pentru teste multiple și replicare. Calibrarea la suport eterogen cere simulare. Cerințe: 13,16,24,27,33. Apelanți: stage_d._rare_path și _rare_relations. Dependențe: .surfaces, __future__, collections, math, numpy, scipy.stats. Funcții/clase verificate: exact_sign_floor(51–56), sign_p(63–71), _hodges_lehmann(74–76), bh(79–90), LabelUnits(93–115), __init__(97–115), as_states(118–127), _state_counts(130–132), contrast(135–186), units_with_presence(189–200), rare_labels(203–208), label_presence(211–229), select_candidates(232–252), replication(255–267). Constatări: DSR-04, DSR-07, DSR-16

### `phonolab/grammar.py` — 1334 linii

Citit 1–1334. Inspecție de la sistemul de tipuri și generatoare la toate derivatele, normalizarea, regulile de stare și fingerprint. De calibrat corelațiile și clasificările prin perturbații cunoscute. Cerințe: 1,3–6,9–11,16,23,25–27,32,33. Apelanți: cancellation, stage_d, uncertainty, audituri și teste D. Dependențe: .events, .measurement, .surfaces, .trajectory, __future__, collections, functools, hashlib, itertools, math, numpy. Funcții/clase verificate: scale_of(122–124), se_name(127–146), _rel(151–152), generate(155–297), inventory(300–342), _evidence_like(361–363), chain_events(366–398), canonical_chain(401–405), chain_relation(408–420), ChainSpace(423–462), __init__(430–433), seed_nodes(435–437), size(439–444), candidate(446–459), relation(461–462), _order_rows(465–475), _evaluate_chain(478–561), order(518–519), _members(566–585), _member_label(588–589), lazy_families(592–651), across(613–623), stream(614–622), within(625–643), stream(628–642), lazy_coverage(654–668), _typed(671–696), dependence_group(701–707), Columns(710–739), __init__(717–720), __reduce__(722–723), update(725–727), subset(729–733), put(735–739), columns_window(742–743), column_states(746–755), relation_states(765–776), CoefficientsMissing(784–785), coefficient_arguments(788–796), evaluate_fitted(799–804), _check_coefficients(807–819), same(809–813), _exact_zero(834–851), _window_pair(855–872), _coefficient_correlation(876–884), _components_of(887–894), input_correlation(897–943), freq(923–927), _se_column(946–956), evaluate(959–1161), combine(995–1002), stability(1164–1247), reliability(1227–1231), acoustic_class(1254–1266), extreme_audit(1269–1300), ambiguity(1303–1315), fingerprint(1318–1327). Constatări: DSR-01, DSR-07–08, DSR-12–15, DSR-17–19

### `phonolab/cancellation.py` — 524 linii

Citit 1–524. Split determinist, ajustare discovery, comparație pe aceleași rânduri brut/rang, criterii IUT/BH și trei axe de verdict. Calibrarea intervalelor și puterea la puține unități cer experiment. Cerințe: 10–13,15,21–26,31–33. Apelanți: stage_d, stage_d_audit, uncertainty și teste D. Dependențe: .decompose, .grammar, .inference, __future__, collections, hashlib, math, numpy, scipy.stats. Funcții/clase verificate: split_units(44–50), evaluate(57–70), cancelled_inputs(73–82), _unit_effects(85–98), fit_lambda(101–104), fit_lambda_se(107–133), median_se(136–157), _shares(160–163), rank_normal(166–174), _both(177–182), fit_coefficients(185–199), discover(202–286), judge(213–216), testable_on_held_out(289–297), select(300–323), search(326–341), confirm(344–460), validation_independence(470–480), reliability_split(483–519). Constatări: DSR-02, DSR-08, DSR-11–15, DSR-17

### `phonolab/provenance.py` — 171 linii

Citit 1–171. Compararea SHA, închiderea importurilor, graful local AST și tranzițiile între înregistrările SQLite. Metadatele nu autentifică în sine nici binarele bibliotecilor, nici conținutul numeric al tabelelor. Cerințe: 6,16,31,33. Apelanți: context.MeasureCache, events.EventCache, stage_d.Checkpoint. Dependențe: __future__, ast, hashlib, pathlib, re, typing. Funcții/clase verificate: ProducerChanged(35–36), valid_fingerprint(44–46), compare_fingerprint(49–58), module_closure(61–77), _definitions(80–90), reached(93–109), producer_fingerprint(112–126), check_producer(129–167). Constatări: DSR-09, DSR-20

### `phonolab/enumerate.py` — 254 linii

Citit 1–254. Verificate grupurile după tip/formă, numărarea regulilor, cheile comutative și bijecția rank/unrank prin indexarea triunghiulară. Domeniu finit explicit al formulelor istorice. Costul memoriei la adâncimi mari și acoperirea efectivă cer măsurare. Cerințe: motor simbolic anterior C/D; delimitare R10/18. Apelanți: research și distill. Dependențe: .ast, __future__, bisect, dataclasses, math, numbers, typing. Funcții/clase verificate: _Key(20–25), _Rule(29–33), _Group(37–50), append(45–50), _pair_rank(53–54), _pair_unrank(57–64), FormulaSpace(67–254), __init__(74–145), _group(147–151), _add(153–178), unrank(180–184), _unrank_group(186–200), rank(202–208), _rank_group(210–232), iter(234–238), __iter__(240–241), coverage(243–254). Constatări: Niciun defect demonstrat în bijecție pe argumente admise.

**phonolab/contrasts.py**, 670 linii, citite 1–670. D13/24/28. Verificate sensul contrastului, regula BH pe familii, masca unităților comune, lanțul AUC–OVL–export. ST-03/05/08. Experimental: calibrarea pe date discrete și eterogene.

Simboluri inspectate: _bh_mask L49, cell_means L64, contrasts L87, analyze_contrasts L127, _auc L228, _histograms L238, exclusivity L253, rare_label_evidence L387, _sensitive L419, complementary_cover L423, _common_pair_tests L446, verify_cover L482, paths L565, find L180, label_units_of L352, phase_class L589, acoustic_of L592, share L314, rest_share L321. Dependențe directe (inclusiv locale în funcții): __future__, cancellation, collections, decompose, grammar, math, numpy, scipy, surfaces, warnings. Consumatori direcți din pachet identificați prin import: stage_d, stage_d_audit.


**phonolab/coverage.py**, 182 linii, citite 1–182. D27. Am urmărit codurile celor patru stări până la tabele pe proprietate și familie, rata condițională și regulile de eligibilitate. Experimental: prevalența selecției pe durată.

Simboluri inspectate: CoverageRule L41, window_s L51, states_with_exclusion L59, family_key L71, coverage_tables L80, _bin L123, _rates L132, selection_effects L147, selection_summary L170. Dependențe directe (inclusiv locale în funcții): __future__, collections, dataclasses, events, math, numpy, re, scipy, surfaces. Consumatori direcți din pachet identificați prin import: cli, stage_d.


**phonolab/decompose.py**, 479 linii, citite 1–479. D12/21/22/23. Baze după absorbție, diferențe de rang, componente imbricate, bootstrap și clasificare. ST-04. Experimental: acoperirea CI pentru designuri imbricate dezechilibrate.

Simboluri inspectate: Design L52, _dummies L79, _inverse L95, _demean L108, _orthonormal L118, _basis L125, _Models L138, Projector L154, _shares L223, _components L310, _cached_projector L347, decompose L357, classify L441, __post_init__ L65, subset L71, __len__ L75, __init__ L141, __contains__ L145, __missing__ L148, __init__ L157, group_count L202, rank L208, rss L212, stack L171, absorbed L175, plain L178. Dependențe directe (inclusiv locale în funcții): __future__, collections, context, dataclasses, hashlib, math, numpy. Consumatori direcți din pachet identificați prin import: cancellation, contrasts, inference, stage_d, stage_d_audit.


**phonolab/inference.py**, 478 linii, citite 1–478. D21–26/32. Verificate desenul pereche, jackknife, φ, IUT, BH, descompunerea pe ranguri și EIV. ST-01/02/07. Experimental: nivel efectiv la pragurile de trunchiere ale omega².

Simboluri inspectate: rank_normal L47, _eligible L52, _point L57, variance_profile L68, _p_greater L109, _ci L117, paired_unit_bootstrap L122, _se L282, _interval L292, _marginal_rule L300, reduction_type L309, bh L331, _unit_means L344, lambda_audit L362, replicate L167, estimate L390, test L215. Dependențe directe (inclusiv locale în funcții): __future__, collections, decompose, math, numpy, scipy. Consumatori direcți din pachet identificați prin import: cancellation, stage_d, stage_d_audit.


**phonolab/profiles.py**, 289 linii, citite 1–289. D13/17/27/29. Verificate actualizarea, contorii pe stări, cuantilele, fuziunea, serializarea și recurența. Bootstrapul medianei se referă la rândurile profilului, cu independență de verificat experimental.

Simboluri inspectate: _modes L36, RobustProfile L54, ProfileStore L119, recurrent_frequencies L225, update L62, merge L69, observations L76, summary L79, to_json L109, from_json L114, __init__ L125, _cell L130, add L134, merge L141, units L151, labels L154, unit_profile L157, label_profile L163, coverage_matrix L170, shared_and_specific L180, save L207, load L214. Dependențe directe (inclusiv locale în funcții): __future__, collections, dataclasses, json, math, numpy, surfaces. Consumatori direcți din pachet identificați prin import: stage_d, stage_d_audit.


**phonolab/audio_fingerprint.py**, 180 linii, citite 1–180. B, D15/31. Am urmărit conversia, STFT, voturile, selecția de 50 de alinieri și verificarea BER. ST-06. Necesită măsurarea sensibilității la codecuri și suprapuneri.

Simboluri inspectate: fingerprint L46, frames_for L70, _popcount L75, FingerprintSet L84, FingerprintIndex L124, build L92, record L99, __len__ L103, save L106, load L110, verifiable L114, __init__ L127, matches L135, _verify L168. Dependențe directe (inclusiv locale în funcții): __future__, dataclasses, math, numpy, scipy. Consumatori direcți din pachet identificați prin import: dataset_audit.


**phonolab/protocol.py**, 94 linii, citite 1–94. A/B, D15/31. Verificate uniunile tranzitive după sursă, persoană, origine, alegerea deterministă a componentelor și măștile GPU/CPU. Algoritmul de selecție este greedy. Validitatea identităților reale cere proveniență.

Simboluri inspectate: observed_classes L9, disjoint_components L13, _stable L40, split_development L45, summarize_masks L77, select_valid L88, root L19. Dependențe directe (inclusiv locale în funcții): collections, cupy, hashlib, numpy. Consumatori direcți din pachet identificați prin import: experiments, research.


**phonolab/textmap.py**, 52 linii, citite 1–52. CLI A–D. Verificate parserul JSON, varianta fără ghilimele, fișierele cu BOM și verificarea tipului dict. Transportul argumentelor în PowerShell cere test în shell-ul real.

Simboluri inspectate: _relaxed L23, parse_mapping L42. Dependențe directe (inclusiv locale în funcții): __future__, json, pathlib, re. Consumatori direcți din pachet identificați prin import: cli.


**phonolab/harmonics.py**, 1125 linii, citite 1–1125. D3/7–9/11/26/27/29/30. Urmărite sita, nulul permutat, benzile, ordinea, intersecția de cadre, clasificarea și traversarea UNKNOWN, statisticile pe unități. ST-09/10/11. Experimental: calibrarea nulului și separarea rezoluției.

Simboluri inspectate: component_matrix L79, _null_p L99, _ratios L104, _shuffle L114, _simple_fraction L133, _tail L145, sieve_members L155, sieve_score L196, sieve L201, harmonic_analysis L208, _z_bonferroni L413, _effective L421, _refine L455, _phase_locking L476, _rayleigh_p L493, subinterval_table L501, _median L572, _tilt L577, series_amplitudes L595, _segment_subintervals L648, _sieve_state L667, _measurable L678, _walk L692, periodicity_subintervals L728, periodicity_coevolution L947, _bh L983, aperiodic_recurrence L993, intonation L1043, co_evolution L1075, decide L799. Dependențe directe (inclusiv locale în funcții): __future__, collections, events, itertools, math, numpy, re, scipy. Consumatori direcți din pachet identificați prin import: events, stage_d.


**phonolab/phase_audit.py**, 477 linii, citite 1–477. D9/24/30. Urmărite generarea, transformările, potrivirea, pragurile, clasificarea și prioritatea compensării. ST-12. Experimental: calibrarea conservatoare pe perturbații și canale reale.

Simboluri inspectate: _source L82, _noise L116, _transforms L120, _components L154, _phase_values L164, _with_differences L194, _match L215, _change L228, _tolerance L238, _compare L243, _next_resolution L271, phase_sensitivity L276, _class_of L373, phase_profiles L389, phase_rank L433, compensation L439, recording_sensitive_properties L466. Dependențe directe (inclusiv locale în funcții): __future__, collections, events, math, measurement, numpy, re, scipy. Consumatori direcți din pachet identificați prin import: stage_d, stage_d_audit, uncertainty.


**phonolab/stage_d_audit.py**, 457 linii, citite 1–457. D19/21/23/25/30/32. Citite exclusiv ca sursă designurile sintetice, criteriile de recuperare, putere, rată de respingere, perturbare și export. ST-13. Rezultatul rulării rămâne necunoscut.

Simboluri inspectate: synthetic_design L25, speaker_corpus L51, _check L72, run_audit L76, ranked_corpus L192, _confirmed L206, uncertainty_calibration L214, d2_checks L248, write_audit L306, fixed_effect_design L321, fixed_effect_field L333, paired_rejections L348, d3_checks L371, err L80. Dependențe directe (inclusiv locale în funcții): __future__, cancellation, contrasts, decompose, events, grammar, inference, json, math, measurement, numpy, pathlib, phase_audit, profiles, time, uncertainty. Consumatori direcți din pachet identificați prin import: cli.
|docs/REMEDIERE-C5-D5.md|724|1–724|Punctele C1–8, D9–25, rezultate istorice și limitări|
|docs/ETAPA-D.md|1188|1–1188|Protocolul, unitățile, scopul D, evoluția D1–D4 și delimitările E–J|

### `tests/test_stage_d2.py` — 421 linii

Citit 1–421. Chirpuri, absențe, ranguri, relații și loturi sintetice rezervate comparate cu valorile așteptate pentru acoperire, semn și unități. Cerințe: 1–13,15,19. Apelanți: pytest și suitele D. Dependențe: math, numpy, phonolab.cancellation, phonolab.events, phonolab.grammar, phonolab.measurement, phonolab.stage_d, phonolab.surfaces, pytest, test_stage_d. Funcții/clase (inclusiv locale): _ranked_corpus(29–41), _logratio_search(44–49), test_invariant_between_high_rank_components_is_found_without_a_rank_limit(52–58), test_invariant_between_very_distant_frequencies(61–65), _chirp(68–72), _components(75–77), test_same_median_different_trajectories_are_separated_by_shape_features(80–88), test_event_order_is_the_only_distinctive_property(91–116), test_spectral_shape_without_peaks_is_seen_by_the_band_family(119–135), test_cross_resolution_correspondence_is_physical_not_by_rank(138–158), test_relative_phase_is_distinctive_and_time_shift_invariant(161–179), test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation(182–196), test_only_a_combination_of_two_properties_is_distinctive(199–212), _presence_set(215–230), test_property_specific_to_a_single_rare_class_is_kept(233–245), test_relation_distinctive_only_through_an_extreme_value_is_flagged(248–265), test_apparent_stability_from_very_low_coverage_is_not_reported_as_stable(268–276), test_crossing_components_lose_their_certain_rank_but_stay_measured(279–290), test_no_demonstrable_invariant_gives_no_confirmed_relation(293–302), test_per_point_uncertainty_calibration_is_conservative(307–328), test_grammar_respects_units_scales_and_has_no_fixed_span(331–350), test_affinely_equivalent_expressions_have_one_fingerprint(353–358), test_reliability_marks_relations_drowned_in_measurement_noise(361–371), test_every_component_is_measured_without_a_rank_cap(374–380), test_pair_relations_use_common_frames_only(383–391), test_selection_never_looks_at_held_out_values(394–411), test_implied_absent_needs_complete_certain_evidence(414–421), row(139–142). Constatări: TS-02. Limită / verificare experimentală: testul singularității presupune o fereastră implicită.

### `tests/test_stage_d3.py` — 446 linii

Citit 1–446. Citite ipotezele nulă și alternativă, IUT, cazurile scale/residual, rang, lambda, perechi și spawn/fork. Cerințe: 15,19,21–34. Apelanți: pytest și ajutoare importate de D4. Dependențe: __future__, math, multiprocessing, numpy, os, phonolab, phonolab.cancellation, phonolab.contrasts, phonolab.decompose, phonolab.grammar, phonolab.harmonics, phonolab.inference, phonolab.phase_audit, phonolab.stage_d, phonolab.stage_d_audit, phonolab.surfaces, pytest, sys. Funcții/clase (inclusiv locale): _rejections(26–40), test_paired_bootstrap_keeps_its_level_under_the_null(44–47), test_paired_bootstrap_detects_a_real_reduction(50–51), test_min_statistic_is_tested_against_every_input_and_ambiguity_is_reported(54–66), _reduction(69–75), test_artificial_reductions_are_told_apart_from_a_true_removal(78–98), test_missing_interval_is_never_replaced_by_a_point_estimate(101–108), test_a_failed_input_is_never_dropped_to_let_a_relation_pass(111–123), test_residual_inflation_is_not_a_discovery_candidate(126–149), test_coverage_denominator_is_the_subset_population(152–161), test_lambda_audit_shows_attenuation_and_recovers_the_coefficient(164–179), test_reference_of_the_logarithm_changes_no_share(182–190), test_dependent_inputs_use_the_worst_case_propagation(193–212), _contrast_corpus(215–230), test_contrasts_find_hard_pairs_groups_and_complementary_properties(233–244), test_recording_sensitive_properties_are_not_used_by_the_cover(247–249), test_harmonic_structure_is_found_without_imposing_periodicity(252–277), test_phase_properties_moved_by_polarity_are_recording_sensitive(280–287), test_checkpoint_resumes_only_identical_analyses(290–295), test_every_family_keeps_a_floor_of_the_budget(298–313), test_relations_untestable_on_held_out_get_no_slot(316–331), _harmonic_field(334–353), test_harmonic_sieve_null_does_not_saturate_with_wide_windows(356–372), test_native_path_lists_identical_features_once_with_their_held_out_class(375–389), _blas_probe(392–398), test_parallel_workers_use_one_blas_thread_and_give_identical_results(402–434), test_stage_d_measures_memory_without_the_posix_resource_module(437–446), item(321–323), res(378–380), no_fork(418–421). Constatări: TS-01 (același dicționar fără window). Limită / verificare experimentală: simularea Linux a fallback-ului nu demonstrează execuția Windows reală.

### `tests/test_stage_d.py` — 434 linii

Citit 1–434. Urmărite designul, alterarea held-out, profilele, efectele înregistrării, exportul și cazul raportului dominat de outlier. Cerințe: 10–13,15,19,21–25,27,31. Apelanți: pytest, suitele D2/D4. Dependențe: json, math, numpy, phonolab.cancellation, phonolab.cli, phonolab.decompose, phonolab.events, phonolab.measurement, phonolab.profiles, phonolab.stage_d, phonolab.surfaces, pytest. Funcții/clase (inclusiv locale): _design(19–45), _true_share(48–49), test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error(54–72), test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared(75–91), test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode(94–125), test_speaker_by_phoneme_interaction_is_estimated_from_replicated_cells(128–138), test_effects_not_separable_with_insufficient_data_are_reported_not_guessed(141–152), test_systematically_missing_measurements_are_reported_as_coverage_bias(155–162), test_apparently_distinctive_property_driven_by_duration_or_context(165–175), _speaker_corpus(180–197), test_known_cancellation_relations_are_recovered_on_held_out_units(200–213), test_power_relation_exponent_is_estimated_on_discovery_units(216–223), test_constant_formula_is_never_a_result(226–238), test_held_out_units_never_influence_discovery(241–251), test_relations_respect_units_and_missing_states(254–266), test_profiles_incremental_equal_batch_and_three_states(271–298), test_shared_and_specific_properties_within_one_unit(301–311), test_evidence_indicators_are_not_candidate_properties(316–321), _eventset(324–337), test_orchestrator_refuses_validation_and_test(340–343), test_orchestrator_end_to_end_on_synthetic_events(346–371), test_signal_level_events_recover_speaker_scaled_components(376–394), test_stage_d_audit_command_passes(397–407), test_outlier_driven_relation_is_not_a_candidate(410–434). Constatări: —. Limită / verificare experimentală: probele pe EventSet sintetic nu probează garda de proveniență a CLI cu date reale.

**phonolab/measurement.py** · citit 1–1074/1074. Resolution/Analysis/MeasureConfig/Peaks, transformele ferestrei, formatul, pragurile, testul coliniarității, analiza întregului segment și strict internă. Intrări prin context, surfaces, causal și events, depinde de SpectralEngine. R2/8/9/11/17/26. AC-01–04. Calibrarea ratei false INTERFERENCE cu zgomot colorat, format și distribuție necunoscută cere experiment.

**phonolab/context.py** · citit 1–1224/1224. Segment, ContextCorpus, FeatureView, MeasureCache, ContextTable și toate ajutoarele de localizare, identitate, calcul paralel, join, comparație, inferență pe clustere, bootstrap și export. dataset→load_context→measure_context→measure_interval→stage_d.analyze. R6/8/12/15/16/27/31/32. AC-12–14, ipotezele 6/9. Ratele inferenței pe corpus real depind de independența unităților.

**phonolab/events.py** · citit 1–2093/2093. Întregul traseu measure_events→segment_events→_components/_bands/_clusters→entry_dynamics→pair_relations/group_series/group_relations/_match→segment_features→stage_d. Incluse utilitarele de unități/evenimente, căutarea ipotezelor și interpretărilor, pack/unpack, GroupLedger/EventCache. Depinde de tracking, surfaces, measurement, trajectory, harmonics și provenance. R1–11/16/17/26–30/33. AC-05–11/15, ipotezele 5/9. KAPPA, independența statistică multirezoluție și transferul de la sintetice la vorbire necesită experiment.

### `bench/convex_reference.py` — 19 linii

Citit 1–19. Urmează fit convex și F1 macro pe spectre complexe/modul. Cerințe: etapele optimizatorului, R19. Apelanți: invocare directă. Dependențe: numpy, optimizer_benchmark, pathlib, phonolab.optimize, sys, time. Funcții/clase (inclusiv locale): niciuna. Constatări: —. Limită / verificare experimentală: F1 la nivel de cadre.

### `bench/decision_audit.py` — 118 linii

Citit 1–118. Scoruri medii pe înregistrare, reguli strictă și calibrată, calibrare și held-out sintetice distincte. Cerințe: decizie/calibrare, R19. Apelanți: invocare directă. Dependențe: __future__, dataclasses, json, numpy, optimizer_benchmark, pathlib, phonolab.ast, phonolab.end_to_end, phonolab.recognize, phonolab.validation, sys, time. Funcții/clase (inclusiv locale): predictions(36–57), audit(60–110), brief(87–94). Constatări: —. Limită / verificare experimentală: transferul pe vorbitori reali.

### `bench/joint_benchmark.py` — 16 linii

Citit 1–16. Încarcă prin importlib jointbench din checkout-ul curent și deleagă argumentele. Cerințe: optimizator, R19. Apelanți: invocare directă. Dependențe: importlib.util, pathlib, sys. Funcții/clase (inclusiv locale): niciuna. Constatări: —. Limită / verificare experimentală: performanțe pe configurația țintă.

### `bench/measure_benchmark.py` — 119 linii

Citit 1–119. Stimulus armonic cu zgomot, două durate, alege minimul analizei plus descriere, memorie Python separată. Cerințe: C, R8, R19. Apelanți: invocare directă. Dependențe: __future__, argparse, json, numpy, pathlib, phonolab.fourier, phonolab.measure_audit, phonolab.measure_run, phonolab.measurement, phonolab.tracking, sys, time, tracemalloc. Funcții/clase (inclusiv locale): speech_like(34–47), timing(50–91), main(94–115). Constatări: —. Limită / verificare experimentală: măsurarea memoriei native și a latenței reale.

### `bench/objective_audit.py` — 83 linii

Citit 1–83. Compară gradientul fiecărui termen la inițializare și după antrenare prin norma/cosinus pe parametri. Cerințe: optimizator, R19. Apelanți: invocare directă. Dependențe: dataclasses, json, numpy, optimizer_benchmark, pathlib, phonolab, phonolab.ast, sys. Funcții/clase (inclusiv locale): gradients(23–55), main(58–78). Constatări: —. Limită / verificare experimentală: numai un minibatch.

### `bench/optimizer_benchmark.py` — 124 linii

Citit 1–124. Separare deterministă a surselor RNG de prototipuri și perturbări, ponderi per înregistrare, diagnostic argmax. Cerințe: optimizator, R19. Apelanți: decision_audit, objective_audit, convex_reference și invocare directă. Dependențe: __future__, json, numpy, pathlib, phonolab.ast, phonolab.end_to_end, sys, time. Funcții/clase (inclusiv locale): make(30–64), features(70–72), macro_f1(75–82), run(85–111). Constatări: —. Limită / verificare experimentală: ID-urile sintetice nu identifică global splitul.

### `bench/speakers_benchmark.py` — 79 linii

Citit 1–79. Construiește surse PCM, decupează și reeșantionează, ascunde probele textuale la o fracțiune de segmente, măsoară asocierea și scurgerile. Cerințe: B, R12, R19. Apelanți: invocare directă. Dependențe: csv, json, numpy, pathlib, phonolab.dataset_audit, phonolab.speakers, scipy.io, scipy.signal, sys, time. Funcții/clase (inclusiv locale): build(26–56). Constatări: —. Limită / verificare experimentală: date sintetice, nu demonstrează identitate vocală fizică.

### phonolab/augment.py

Interval inspectat integral 1–476 (476 linii). Construiește variante în interiorul partiției, amprente SHA și variante fizice. EN-09 la inferența statistică asupra variantelor. Fidelitatea acustică, în special la întindere/pitch, necesită măsurare.

Simboluri și linii de definiție: Augmentation@50, Augmentation.audio_records@60, Augmentation.labels@64, Augmentation.phoneme@70, Augmentation.speaker@74, Augmentation.speakers@78, Augmentation.source@82, Augmentation.sources@86, Augmentation.source_aliases@90, Augmentation.origin_ids@94, Augmentation.group@98, Augmentation.condition@102, Augmentation.emotion@111, Augmentation.split@115, Augmentation.synthetic@119, Augmentation.origin@123, Augmentation.origin_evidence@127, Augmentation.background@131, Augmentation.provider@135, Augmentation.language@139, Augmentation.sample_rate@143, Augmentation.file_hash@147, Augmentation.pcm_hash@151, Augmentation.source_client_id@156, Augmentation.metadata@160, Augmentation.load@165, _expansions@169, _validate_recipe@194, _json_digest@214, _Partners@220, _Partners.__init__@225, _Partners._key@235, _Partners.select@239, plan_augmentations@264, generate_augmentations@312, read_example@320, _rms@324, _db@329, _channels@333, _noise@340, _stretch@363, _mix@391, _render@406. Dependențe: .dataset, __future__, bisect, collections, dataclasses, hashlib, itertools, json, math, numpy, pathlib, scipy, typing, warnings. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/research, tests/test_dataset.

### phonolab/benchcorpus.py

Interval inspectat integral 1–200 (200 linii). Generatorul de anvelope și voce sintetică, partiționare per vorbitor și export PCM/IEEE. EN-05.

Simboluri și linii de definiție: CorpusSpec@27, CorpusSpec.__post_init__@42, Utterance@52, _envelopes@63, _amplitude@82, _voice@88, _apply_condition@113, generate@126, write_dataset@172. Dependențe: __future__, csv, dataclasses, numpy, pathlib, scipy.io. Importatori statici (inclusiv apelanți de test și reproductibilitate): tests/test_integrity.

### phonolab/invariance.py

Interval inspectat integral 1–176 (176 linii). Inferența LOSO în motorul clasic, statisticile pe ferestre, rarefierea prin înregistrări și nulul permutat. EN-09. Calibrarea la dependență și confuzie trebuie verificată ulterior.

Simboluri și linii de definiție: _matrix@34, _loso_accuracy@42, _loso_codes@50, _within_fraction@85, invariance_report@96. Dependențe: __future__, numpy. Importatori statici (inclusiv apelanți de test și reproductibilitate): docs/rezultate-2.1/remediere-2.6.2/readonly_probe, phonolab/end_to_end, phonolab/research, tests/test_invariance.

### phonolab/state.py

Interval inspectat integral 1–388 (388 linii). Baza SQLite pentru cercetarea clasică, tranzacția cursor+rezultate, exporturi derivate, arhiva reluărilor. EN-10 la importul rezultatelor în alt jurnal.

Simboluri și linii de definiție: json_text@14, digest@18, write_json@22, stats_delta@41, Journal@62, Journal.__init__@63, Journal.close@88, Journal.__enter__@91, Journal.__exit__@94, Journal.get@97, Journal._set@101, Journal.initialize@107, Journal.seen@129, Journal.commit@134, Journal.release_inconclusive@156, Journal.release_software_errors@160, Journal.software_error_history@200, Journal.best@208, Journal.ranked@227, Journal.update_assessment@236, Journal.trials@242, Journal.summary@246, Journal.append_reports@286, Journal.write_reports@314. Dependențe: .ALGORITHM_REVISION,__version__, contextlib, csv, hashlib, json, os, pathlib, sqlite3, time. Importatori statici (inclusiv apelanți de test și reproductibilitate): docs/rezultate-2.1/etapa-6/compare, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research, docs/rezultate-2.1/remediere-2.6.2/before_after, phonolab/cli, phonolab/doctor, phonolab/experiments, phonolab/research, tests/test_optimizer_audit, tests/test_pipeline, tests/test_pipeline_overlap, tests/test_research_audit.

### phonolab/experiments.py

Interval inspectat integral 1–213 (213 linii). CLI ablate, nested și distill. Verificarea urmărește selecția interioară, componentele disjuncte și modelul student, inclusiv bugetul de memorie.

Simboluri și linii de definiție: ablate@27, _outer_group@66, nested@74, extract_student@127, extract_student.inputs_and_scores@145, extract_student.scalar_proposals@171. Dependențe: .ast, .config, .dataset, .distill, .export, .protocol, .recognize, .research, .state, .validation, dataclasses, itertools, numpy, pathlib, time. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/cli.

### phonolab/simplify.py

Interval inspectat integral 1–223 (223 linii). Reguli de rescriere AST recursive, inferență de tip, probe și comparații. EN-06.

Simboluri și linii de definiție: _is_const@34, _Typer@39, _Typer.__init__@40, _Typer.kind@45, _Typer.real@50, _nonnegative@54, _exact_step@65, _algebraic_step@112, _rewrite@130, simplify@140, _probe_inputs@161, fingerprint@174, verify_equivalence@190. Dependențe: .ast, __future__, hashlib, numpy, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/research, tests/test_simplify.

### phonolab/ast.py

Interval inspectat integral 1–892 (892 linii). Includere tipuri/forme, promovare între real și complex, forme cu axă de batch, DAG, jacobieni și singularități. EN-06, EN-07, EN-08. Precizia GPU și valorile extreme necesită referință ulterioară.

Simboluri și linii de definiție: FormulaError@19, Node@24, Node.__post_init__@30, Node._identity@40, Node.__eq__@50, Node.__hash__@53, Node.to_dict@56, Node.from_dict@72, Node.inputs@80, Node.__str__@85, leaf@94, constant@100, parameter@112, Spec@119, Spec.__post_init__@128, operator_descriptor@161, _index@180, _require@187, operation_spec@192, infer@285, infer.inspect@298, _broadcast_logical@345, _apply@355, evaluate@463, evaluate.walk@508, value_and_grad@564, value_and_grad.walk@590, _tangent@633, evaluate_many@745, evaluate_many.visit@769, evaluate_many.kernel@819, evaluate_many.execute@840. Dependențe: .failures, __future__, collections, contextlib, dataclasses, math, numbers, numpy, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): bench/decision_audit, bench/objective_audit, bench/optimizer_benchmark, docs/rezultate-2.1/etapa-1/repro, docs/rezultate-2.1/etapa-1/stepcost, docs/rezultate-2.1/etapa-1/timing, docs/rezultate-2.1/etapa-2/classic_worst_pair, docs/rezultate-2.1/etapa-2/profile_step, docs/rezultate-2.1/remediere-2.6.1/bench_checks, docs/rezultate-2.1/remediere-2.6.1/diag, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/return_shapes, phonolab/cli, phonolab/config, phonolab/distill, phonolab/doctor, phonolab/end_to_end, phonolab/enumerate, phonolab/experiments, phonolab/export, phonolab/features, phonolab/jointbench, phonolab/optimize, phonolab/provenance, phonolab/recognize, phonolab/research, phonolab/simplify, phonolab/tuning, tests/test_distill, tests/test_end_to_end, tests/test_export, tests/test_gradient_audit, tests/test_optimize, tests/test_research_audit, tests/test_simplify, tests/test_symbolic.

### phonolab/research.py

Interval inspectat integral 1–1531 (1531 linii). Căile discover/resume/test/calibrate, clasificarea după separarea seturilor, contracție loturi, constante și măști, identitate și tranzacții, echivalențe, resurse CPU/GPU. EN-06, EN-08, EN-09, EN-10.

Simboluri și linii de definiție: InsufficientEvidence@38, dataset_rows@42, speaker_analysis@58, observation@69, prediction@76, evaluate_model@93, _records@98, InputBlock@117, InputBlock.mask@124, _params@127, _known_classes@133, Experiment@140, Experiment.__init__@141, Experiment._anchors@172, Experiment._load@180, Experiment._loaded@183, Experiment._record_inputs@195, Experiment._record_inputs.extract@216, Experiment.inputs@242, Experiment._inputs_audio@247, Experiment._evaluate_many@267, Experiment.output@288, Experiment._fit@297, Experiment.model@317, Experiment.fit_alignments@327, Experiment.fit_parameters@354, Experiment._convex_iterations@386, Experiment._joint_model@391, Experiment._joint_models@397, Experiment._control_inputs@506, Experiment.controls@530, Experiment._score_values@548, Experiment._finish@551, Experiment.evaluate_group@591, Experiment.invariance@725, Experiment._gated@748, Experiment._evaluate_joint_group@756, Experiment.predict@792, Experiment.predict.score@797, _optimization_status@820, _weakest_pair@848, _classification@864, _space@894, _domain@899, _cursor_order@908, _nodes@914, _candidate@918, _formula_progress@924, _emit_progress@962, _training_identity@980, _inherit@988, _inherit.converted@1012, _replay_selected@1041, _chain@1058, _replay@1063, _replay.structures@1085, _replay_rows@1109, discover@1118, discover.process@1270, _selected@1340, _development_matches@1347, _overlap@1354, _overlap.collect@1355, independent_test@1366, calibrate@1448, calibrate.statistic@1468, calibrate.fit_predict@1490. Dependențe: .ALGORITHM_REVISION,__version__, .ast, .augment, .config, .dataset, .end_to_end, .enumerate, .failures, .features, .fourier, .hardware, .invariance, .optimize, .pipeline, .protocol, .recognize, .simplify, .state, .tuning, .validation, collections, contextlib, dataclasses, hashlib, json, math, numpy, pathlib, psutil, time. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/cli, phonolab/experiments, tests/test_optimizer_audit, tests/test_pipeline, tests/test_research_audit, tests/test_stage_b.

### phonolab/recognize.py

Interval inspectat integral 1–596 (596 linii). Decizii multiclasă/multietichetă, spectru și istoric cauzal pe chunk, UNKNOWN, AMBIGUOUS și blocuri OOM. Ramura predict_scores izolează matematic rândurile nereușite, spre deosebire de EN-08. Cost efectiv și latențe necesită măsurare.

Simboluri și linii de definiție: _matrix@29, DecisionRule@38, DecisionRule.__post_init__@55, DecisionRule.from_dict@96, DecisionRule.to_dict@108, DecisionRule.predict_scores@120, DecisionRule.decide_codes@143, DecisionRule.decide_status@201, DecisionRule.decide@213, DecisionRule.predict@216, RecognizerModel@221, RecognizerModel.__post_init__@240, RecognizerModel.from_dict@282, RecognizerModel.to_dict@295, RecognizerModel.pcm_input@306, RecognizerModel.validate_rate@317, RecognizerModel.hop@323, RecognizerModel.flow_hop@327, RecognizerModel.history_samples@330, RecognizerModel.history_valid@334, RecognizerModel.make_extractor@341, RecognizerModel.anchors@345, RecognizerModel.predict_scores@348, RecognizerModel.predict_scores.score_rows@368, RecognizerModel.score_inputs@384, RecognizerModel.predict@402, RecognizerModel.predict_status@406, RecognizerModel.decide_status@413, RecognizerModel.decide_codes@418, _StreamFourier@424, _StreamFourier.__init__@427, _StreamFourier._bytes@435, _StreamFourier.clear_cache@438, _StreamFourier.at@443, StreamingRecognizer@465, StreamingRecognizer.__init__@468, StreamingRecognizer._operation_budget@502, StreamingRecognizer.push@522, StreamingRecognizer.metrics@577. Dependențe: .ast, .dataset, .end_to_end, .features, .fourier, __future__, collections, dataclasses, math, numpy, scipy.special, time, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): bench/decision_audit, docs/rezultate-2.1/remediere-2.6.2/readonly_probe, phonolab/cli, phonolab/distill, phonolab/experiments, phonolab/export, phonolab/research, tests/test_distill, tests/test_export, tests/test_fusion, tests/test_pipeline.

### phonolab/distill.py

Interval inspectat integral 1–396 (396 linii). Regresie rară a logitului, praguri portate, estimări pe train, măsurare ulterioară fidelitate. EN-11.

Simboluri și linii de definiție: _scores@20, _weights@29, _logits@42, _projection@47, DistillationResult@55, DistillationResult.__post_init__@64, DistillationResult.expression@81, DistillationResult.dependencies@85, DistillationResult.predict_logits@88, DistillationResult.predict_scores@110, DistillationResult.fidelity@113, DistillationResult.to_decision_rule@121, DistillationResult.to_dict@131, DistillationResult.from_dict@146, _fidelity@164, _normalize@187, _fit_sparse@200, distill_teacher@242, distill_teacher.candidates@306. Dependențe: .ast, .enumerate, .recognize, __future__, dataclasses, itertools, numpy, scipy.special, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/experiments, tests/test_distill.

## Scripturi de reproducere și configurații

La fiecare cale de mai jos s-au urmărit corpul modulului și toate definițiile din indexul structural. Intrarea obișnuită este lansarea scriptului de cercetător. Scripturile sunt auxiliare istorice și depind de revizia indicată în argumentele lor. Niciunul nu validează empiric C8/D11 în acest audit. Loturile de fișiere externe, comportamentul GPU, timpii și ratele de eroare raportate necesită măsurare separată. Cerințe transversale R16/19/20/34, pentru C2–D5 și cerințele numerice/statistice ale fiecărei operații. Constatările AR precizează funcția și liniile afectate.

| Cale | Interval citit | Operație urmărită |
|---|---|---|
| docs/rezultate-2.1/etapa-1/repro.py | 1–38 | pierdere și gradient după un pas la trei micro-loturi |
| docs/rezultate-2.1/etapa-1/stepcost.py | 1–47 | VJP comun versus media obiectivelor pe micro-lot |
| docs/rezultate-2.1/etapa-1/timing.py | 1–41 | diferența timpilor la 23 și 3 pași |
| docs/rezultate-2.1/etapa-2/classic_worst_pair.py | 1–50 | scor pe partiții al aceleiași reprezentări cu penalizare worst-pair variabilă |
| docs/rezultate-2.1/etapa-2/profile_step.py | 1–43 | profilarea operațiilor CPU și a ultimului membru |
| docs/rezultate-2.1/etapa-2/wp_summary.py | 1–19 | agregarea seed × formulă, inclusiv per-formulă |
| docs/rezultate-2.1/etapa-3/checkpoint_compat.py | 1–31 | două versiuni și trei procese pentru scriere, rulare continuă și reluare |
| docs/rezultate-2.1/etapa-4/fft_pipe.py | 1–13 | FFT la ancore identice, pipeline on/off |
| docs/rezultate-2.1/etapa-4/inv_bench.py | 1–15 | egalitatea JSON pentru rapoarte de invarianță generate cu două revizii |
| docs/rezultate-2.1/etapa-4/research_time.sh | 1–13 | descoperire classic/joint cronometrată în shell |
| docs/rezultate-2.1/etapa-5/engine_bench.py | 1–33 | matrice dimensiune × hop × fereastră, eroare raportată la maximul referinței |
| docs/rezultate-2.1/etapa-6/compare.py | 1–28 | compararea jurnalelor după eliminarea câmpurilor volatile |
| docs/rezultate-2.1/etapa-6/gather_torch.py | 1–28 | echivalența gather forward și gradient |
| docs/rezultate-2.1/etapa-6/inv_edge.py | 1–16 | invarianță pe date cu ranguri legate și confundare |
| docs/rezultate-2.1/etapa-6/kernel_bench.py | 1–89 | comparație decizie, rezumat, invarianță și FFT prin două arbori de surse |
| docs/rezultate-2.1/etapa-6/run.sh | 1–15 | lansare descoperire cu preseturi și măsurarea duratei |
| docs/rezultate-2.1/etapa-6/stft_bench.py | 1–22 | mediana FFT și digestul ultimului rezultat |
| docs/rezultate-2.1/etapa-C2/analyze_c2.py | 1–120 | aliniere tabele vechi/noi, stări, ranguri și dependență de vecin |
| docs/rezultate-2.1/etapa-C2/analyze_c2b.py | 1–74 | tranziții PAU, CI și comparație cu F naiv |
| docs/rezultate-2.1/etapa-C2/before_after.py | 1–86 | energie, gol temporal, persistență, pseudoreplicare pe două API-uri |
| docs/rezultate-2.1/etapa-C2/bench_c2.py | 1–52 | timp CPU pentru cele trei moduri și streaming |
| docs/rezultate-2.1/etapa-C2/run_ctx.py | 1–10 | colectare paralelă context, salvare tabel |
| docs/rezultate-2.1/etapa-C3/analyze_c3.py | 1–145 | comparație tabele C5/C6, verdict per descriptor și export CSV |
| docs/rezultate-2.1/etapa-C3/repro_c3.py | 1–69 | nul AR(1), fragmente sintetice, schimbare biți de ambiguitate |
| docs/rezultate-2.1/etapa-C3/run_ctx.py | 1–10 | colectare context în procese worker |
| docs/rezultate-2.1/etapa-C3/sens_c3.py | 1–23 | sensibilitate la unitatea independentă și durată |
| docs/rezultate-2.1/etapa-C3/sim_report_c3.py | 1–74 | simulări de putere, nul grupat/heteroscedastic și acoperire CI |
| docs/rezultate-2.1/etapa-C5/amplitude.py | 1–84 | variație amplitudine și grilă, vârfuri raportate agregat |
| docs/rezultate-2.1/etapa-C5/amplitude_syn.py | 1–37 | distingere vârfuri la frecvența adevărată și false |
| docs/rezultate-2.1/etapa-C5/collin.py | 1–26 | fracția INTERFERENCE condiționată pe vârfuri la ton unic |
| docs/rezultate-2.1/etapa-C5/fragment.py | 1–139 | fragmentare pe fonem, durate și motive la capete |
| docs/rezultate-2.1/etapa-C5/resolutions.py | 1–62 | eroare IF, acoperire și reconstrucție pe rezoluții multiple |
| docs/rezultate-2.1/etapa-C5/rho_f.py | 1–48 | calibrare SE pe 16 realizări pentru pantă și curbură |
| docs/rezultate-2.1/etapa-C5/signals.py | 1–53 | generator de tonuri, chirp, vibrație, bătăi și salt de fază |
| docs/rezultate-2.1/etapa-C5/streamdiff.py | 1–29 | diferențe între descrierile offline și streaming |
| docs/rezultate-2.1/etapa-C5/track_ends.py | 1–144 | diagnoza primului cadru lipsă după previziunea traiectoriei |
| docs/rezultate-2.1/etapa-D/run_events.py | 1–11 | colectare evenimente prin cache și pool |
| docs/rezultate-2.1/etapa-D/run_stage_d.py | 1–12 | analiză EventSet și tabel C apoi export |
| docs/rezultate-2.1/etapa-D3/bias_probe.py | 1–47 | asociere acoperire/durată pe unități reținute |
| docs/rezultate-2.1/etapa-D3/d1_compare.py | 1–129 | reanaliză 40 relații, coeficienți power și proprietăți LABEL |
| docs/rezultate-2.1/etapa-D3/run_stage_d3.py | 1–13 | apel analiză cu bugete și checkpoint |
| docs/rezultate-2.1/etapa-D4/compare_d3_d4.py | 1–105 | compară rezumatele, familiile și exclusivitatea per etichetă |
| docs/rezultate-2.1/etapa-D4/run_events_d4.py | 1–12 | colectare cu plafon de surse și memorie POSIX |
| docs/rezultate-2.1/etapa-D4/run_stage_d4.py | 1–13 | căutare și export cu bugetele D4 |
| docs/rezultate-2.1/etapa-D5/bench_one.py | 1–56 | cost măsurare, streaming, latență și extragere evenimente |
| docs/rezultate-2.1/etapa-D5/compare_d1_d5.py | 1–95 | raport comparativ D1–D5 incluzând familii dispărute |
| docs/rezultate-2.1/etapa-D5/run_stage_d5.py | 1–13 | căutare cu buget adițional și export |
| docs/rezultate-2.1/remediere-2.6.1/bench.sh | 1–4 | lansator istoric joint cu mediu explicit |
| docs/rezultate-2.1/remediere-2.6.1/bench_checks.py | 1–28 | inspecția diferențelor finite și a ponderilor pe bloc |
| docs/rezultate-2.1/remediere-2.6.1/diag.py | 1–67 | probe gradient pe coordonate și per termen |
| docs/rezultate-2.1/remediere-2.6.1/drift.py | 1–5 | eroarea restaurării prin plus/minus h |
| docs/rezultate-2.1/remediere-2.6.1/fp.py | 1–20 | clasificare strictă în prezența unui fals pozitiv |
| docs/rezultate-2.1/remediere-2.6.1/helpers.py | 1–21 | specimene PCM plus FFT și identități de sursă |
| docs/rezultate-2.1/remediere-2.6.1/paired.py | 1–9 | diferențe între scoruri pereche și eroare standard |
| docs/rezultate-2.1/remediere-2.6.1/summarize.py | 1–29 | rezumat câștig Fisher și clase slabe |
| docs/rezultate-2.1/remediere-2.6.1/twoclass.py | 1–10 | serializare parametri cu/fără control gradient |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py | 1–38 | jurnale classic/joint prin CLI pentru CPU |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm.py | 1–12 | probează fit_joint când nu există PCM direct |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/return_shapes.py | 1–55 | scanare structurală a retururilor fără funcții incluse |
| docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py | 1–33 | backend CuPy simulat, cu Torch redirecționat pe CPU |
| docs/rezultate-2.1/remediere-2.6.2/before_after.py | 1–38 | compară jurnale și precizie, cu timpi |
| docs/rezultate-2.1/remediere-2.6.2/precision_probe.py | 1–18 | decizia preciziei adaptive pe șase configurații |
| docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py | 1–52 | intrări NumPy read-only către FFT/optimizator/stream |
| docs/rezultate-2.1/remediere-2.6.2/timing.py | 1–23 | mediane de timp CPU la două precizii |
| .gitignore | 1–5 | reguli de excludere Git |
| pyproject.toml | 1–22 | setuptools → phonolab.cli:main, Python ≥3.10, NumPy/SciPy/psutil, Torch opțional și calea tests/ |
| requirements.txt | 1–4 | intervale de versiune CPU și pytest |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/README.md | 1–10 | originea rezultatelor istorice ale optimizatorului |
| docs/rezultate-2.1/remediere-2.6.2/optimizator/comparatie-vechi-nou.md | 1–60 | condițiile, selecția și interpretarea comparației pe date sintetice |

### `tests/test_stage_c5.py` — 309 linii

Citit 1–309. Cazuri de glisare, modulație, amestec, numărare, independența măsurii locale și latență streaming. Cerințe: 7,8,19. Apelanți: pytest. Dependențe: __future__, numpy, phonolab, phonolab.causal, phonolab.measurement, phonolab.tracking, pytest. Funcții/clase (inclusiv locale): _t(23–24), _tone(27–28), _chirp(31–34), _gated(37–39), single_components(42–54), mixtures(57–62), _counts(65–79), test_status_packing_and_precedence(84–93), test_two_component_resolution_is_the_minus_6_db_width(97–109), test_single_component_is_never_a_mixture(115–122), test_vibrato_is_one_component_at_every_resolution(125–130), test_simultaneous_components_are_detected_where_a_longer_window_resolves_them(136–143), test_physical_limit_a_window_that_does_not_resolve_says_nothing(146–155), test_harmonic_complex_off_harmonic_points_are_never_clean(158–167), _evidence(172–182), test_each_point_counts_one_frame_per_longer_resolution(185–199), test_a_nearly_identical_resolution_adds_no_mixture_claim(202–207), test_local_measurements_do_not_depend_on_other_resolutions(212–225), _mixture_and_components(230–234), test_causal_engine_applies_the_offline_rule(237–248), test_stream_equals_offline_causal_with_flags_and_statuses(251–274), test_available_sample_covers_the_residual(277–290), test_latency_report_separates_local_measurement_from_confirmation(293–309). Constatări: TS-04. Limită / verificare experimentală: proporțiile pentru amestec admit numitor zero.

### `tests/test_stage_c5b.py` — 91 linii

Citit 1–91. Analizate dimensiunile, granițele lobului, eroarea în frecvență la timpul reasignat și reconstrucția. Cerințe: 7–9,17,19. Apelanți: pytest. Dependențe: __future__, numpy, phonolab.measurement, phonolab.tracking, pytest. Funcții/clase (inclusiv locale): _points(20–33), test_half_millisecond_window_measures_nothing(37–40), test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed(43–48), test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution(53–62), test_chirp_instantaneous_frequency_is_measured_at_the_reassigned_time(66–70), test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence(73–83), test_stft_reconstruction_is_exact_at_every_resolution(87–91). Constatări: —. Limită / verificare experimentală: rată fixă de 16 kHz.

### `tests/test_stage_c.py` — 399 linii

Citit 1–399. Verifică erorile pe sintetice, regenerarea SQLite și CLI. Cerințe: 2–9,16–19. Apelanți: pytest. Dependențe: __future__, math, numpy, phonolab, phonolab.cli, phonolab.dataset, phonolab.fourier, phonolab.measure_run, phonolab.measurement, phonolab.tracking, pytest, sqlite3. Funcții/clase (inclusiv locale): results(26–33), test_config_and_grid(36–46), test_original_complex_stft_is_kept(49–62), test_reconstruction(65–68), test_constant_frequencies(71–86), test_no_invented_points_when_unresolvable(89–98), test_linear_chirps(101–112), test_nonlinear_trajectories(115–128), test_amplitude_functions(131–145), test_appearance_and_disappearance(148–160), test_crossing_keeps_identity(163–171), test_transients_and_noise(174–191), test_near_zero_amplitude(194–203), test_phase_change(206–216), test_same_structure_at_every_resolution(219–226), test_harmonic_complex(229–241), test_distributed_regions(244–253), test_streaming_equals_offline(256–269), test_causal_prefix(272–277), test_edge_frames_are_flagged(280–282), test_flags_and_peaks(285–302), test_local_fit_derivatives(305–313), test_relations_and_event_order(316–328), test_latency_report(331–340), test_deterministic_regeneration(343–351), test_measure_dataset_resume_and_regeneration(354–386), test_measure_cli(389–399), get(29–32). Constatări: TS-03. Limită / verificare experimentală: nu probează pragul adaptiv necesar.

### `tests/test_stage_c2.py` — 624 linii

Citit 1–624. Probe de unități Parseval cu DC și Nyquist, goluri, selecția temporală, independență internă, cache și streaming. Cerințe: 2,3,6–8,16,19,27. Apelanți: pytest. Dependențe: __future__, json, numpy, phonolab, phonolab.causal, phonolab.cli, phonolab.measurement, phonolab.surface_audit, phonolab.surfaces, phonolab.tracking, pytest, scipy.io, test_stage_c_context. Funcții/clase (inclusiv locale): _tone(21–24), _interior(29–33), _exterior(36–56), _variants(64–71), test_internal_values_and_states_do_not_depend_on_the_exterior(75–89), test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive(92–102), test_internal_dependency_interval_is_inside_the_segment_and_catalogued(105–129), test_record_analysis_cannot_produce_internal_descriptors(132–135), test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution(141–161), test_region_floor_is_compared_in_raw_power_units(164–185), test_spectral_gradient_uses_only_bins_above_the_floor(188–203), test_temporal_derivatives_never_span_a_gap(208–223), test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps(226–247), test_track_slope_is_not_fitted_across_an_interruption(250–259), test_cross_resolution_relations_compare_the_same_physical_times(264–290), test_peak_persistence_counts_only_times_both_resolutions_measure(293–298), test_causal_resolutions_are_matched_by_window_centre(301–311), test_low_amplitude_and_unresolved_components_never_become_absent(316–326), test_mixture_check_needs_every_longer_resolution(329–350), test_absent_requires_every_frame_measurable_and_nothing_flagged(353–375), _corpus(380–383), _rewrite_transcript(386–392), _refuse_measuring(395–403), test_metadata_change_reuses_the_acoustics(406–425), test_changed_audio_with_the_same_name_is_remeasured(428–451), test_interval_change_recomputes_only_that_interval(454–477), test_metadata_fields_roundtrip_and_excluded_rows(480–511), test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size(519–549), test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future(552–575), test_lost_block_restart_equals_a_fresh_stream(578–597), test_numeric_audit_of_every_descriptor_family_passes(602–609), test_surface_audit_command_writes_strict_json_and_markdown(612–624), fail(398–400), refuse(619–620). Constatări: TS-03. Limită / verificare experimentală: oracolul bazat pe absolute_floor precedă noua schemă.

### `tests/test_stage_c3.py` — 455 linii

Citit 1–455. Citite ipotezele simulărilor AR, eterogenității, bootstrap-ului pe sesiuni și măsurabilității fracțiunilor. Cerințe: 2,7,12,19,21,27. Apelanți: pytest. Dependențe: __future__, dataclasses, numpy, phonolab, phonolab.context, phonolab.measurement, phonolab.surfaces, pytest. Funcții/clase (inclusiv locale): _ar1(27–33), _user_design(36–44), _rejections(47–56), test_autocorrelated_null_with_time_ordered_labels_is_calibrated(60–78), test_position_covariate_keeps_the_null_calibrated_and_gives_power(81–91), test_unbalanced_groups_ordered_in_time_are_calibrated(94–109), test_session_dependence_needs_the_session_as_cluster(112–132), test_duration_confound_is_adjusted_and_flagged(135–158), test_heavy_tails_and_heteroscedastic_recordings_are_calibrated(161–173), test_effect_interval_covers_the_true_within_recording_share(177–200), test_bias_correction_removes_the_null_effect_of_many_small_recordings(203–215), test_insufficient_when_independent_units_are_too_few_or_groups_unseen(218–231), _stat_table(234–249), test_pseudo_replication_and_a_real_effect_through_context_dependence(252–263), test_cluster_unit_is_the_coarsest_nesting_identity(266–271), sine16(277–281), _track(284–289), _surface(292–295), test_scattered_clean_points_are_not_a_long_track(298–317), test_a_run_of_consecutive_clean_points_is_a_long_track(320–338), test_no_track_candidate_is_evidenced_absence(341–347), sine_16_64(353–358), _cross(361–364), test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero(367–379), test_confirmed_absence_and_partial_coverage(382–392), test_flagged_candidates_are_excluded_frames_not_zeros(395–411), test_track_count_change_needs_complete_evidence_on_both_sides(414–425), test_descriptor_catalogue_lists_the_new_descriptors(428–437), test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect(440–455), generate(67–72), generate(97–106), generate(117–127), generate(138–148), generate(164–170). Constatări: TS-03. Limită / verificare experimentală: calibrarea presupune scenariile sintetice și independența clusterelor.

### `tests/test_stage_c_context.py` — 403 linii

Citit 1–403. Verificate metadatele sintetice, decupajul, garda TEST și explorarea configurațiilor. Cerințe: 6–8,15–16,19,27,31. Apelanți: pytest, test_stage_c2. Dependențe: __future__, json, numpy, phonolab, phonolab.cli, phonolab.context, phonolab.fourier, phonolab.measurement, phonolab.surfaces, phonolab.textmap, phonolab.tracking, pytest, scipy.io. Funcții/clase (inclusiv locale): _tones(19–22), _state(25–27), test_parameter_roles_cover_every_field_and_reliability_only_tightens(32–42), test_resolutions_up_to_240_ms_and_very_short(45–58), test_new_cosine_windows_measure_a_tone(62–70), test_closed_form_window_response_equals_direct_sum(74–85), _measure(90–95), test_energy_is_parseval_normalised_and_stable_across_resolutions(98–108), test_record_analysis_is_refused_for_internal_descriptors(111–114), test_unmeasurable_is_not_absent(117–148), test_gradients_and_displacement_follow_a_chirp(151–164), test_causal_cross_resolution_alignment_by_physical_time(167–186), test_transient_states(189–199), _corpus(207–250), test_load_context_verifies_every_position(253–258), test_load_context_searches_moved_and_excludes_altered_segments(261–267), test_source_in_two_partitions_is_refused(270–276), test_measure_context_modes_cache_and_test_guard(279–305), _table(308–322), test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs(325–341), test_forbidden_inputs_are_refused(344–352), test_parameter_exploration_uses_train_only(355–368), test_context_cli(371–395), test_mapping_file_with_bom(398–403). Constatări: TS-03. Limită / verificare experimentală: necesită verificare pe configurațiile efective.

### `tests/test_stage_c_fixes.py` — 362 linii

Citit 1–362. Citite compararea prefixului, golurile, memorie mărginită, reluare la schimbarea metadatelor și partiției. Cerințe: 2,7,16,17,19,31. Apelanți: pytest. Dependențe: __future__, csv, numpy, phonolab.causal, phonolab.dataset, phonolab.measure_run, phonolab.measurement, phonolab.tracking, pytest, shutil, sqlite3. Funcții/clase (inclusiv locale): _signal(19–27), _run_stream(30–41), test_describe_follows_the_alignment(46–59), test_causal_cross_resolution_alignment_uses_window_centres(62–72), test_stationary_tone_is_not_nonstationary_in_causal_mode(75–88), test_causal_descriptors_regenerate_exactly(91–113), test_prefix_on_every_quantity(116–132), test_bounded_stream_equals_offline_and_full_history(137–147), test_long_stream_memory_is_bounded(150–166), test_lost_block_restarts_without_interpolation(169–200), test_explicit_restart_and_discontinuity(203–219), _rewrite(224–249), test_resume_updates_metadata_without_recomputing(252–273), test_resume_follows_partition_changes_and_removes_stale_rows(276–297), test_identical_audio_reuses_the_computation_and_is_reported(300–328), test_partition_integrity_flags_stored_leaks(331–343), test_declared_latency_covers_measured_availability(346–362). Constatări: —. Limită / verificare experimentală: număr de elemente reținute ca aproximare a memoriei.

### `tests/fake_cuda.py` — 288 linii

Citit 1–288. Simulator CuPy cu operații amânate vs DeviceArray cu execuție imediată. Cerințe: A, R19. Apelanți: pytest / unittest, test_pipeline_overlap, test_research_audit. Dependențe: collections, contextlib, numpy, scipy, threading, types. Funcții/clase (inclusiv locale): OutOfMemoryError(30–31), Stream(34–61), current_stream(68–72), Event(75–91), TorchEvent(94–100), ndarray(103–120), legacy_ndarray(123–127), make(130–176), DeviceArray(183–222), _plain(225–234), _device(237–244), make_device(247–288), __init__(35–38), enqueue(40–42), run_until(44–47), synchronize(49–50), __enter__(52–55), __exit__(57–58), wait_event(60–61), __init__(78–79), record(81–83), done(86–87), synchronize(89–91), query(99–100), __init__(104–106), set(108–109), get(111–120), get(126–127), empty(136–137), rfft(139–153), alloc_pinned_memory(155–157), __array_finalize__(196–197), device(200–201), __array_function__(203–206), __array_ufunc__(208–212), get(214–219), set(221–222), asarray(253–257), asnumpy(259–263), rfft(265–267), factory(278–285), run(149–150), wrapped(283–284). Constatări: —. Limită / verificare experimentală: nu reproduce driverul, NVRTC, memoria fizică sau toate conversiile interzise.

### `tests/test_maxwell.py` — 241 linii

Citit 1–241. Urmărite arhitecturile cubin/PTX, versiuni toolkit, profile și staging cu control negativ. Cerințe: A, R19. Apelanți: pytest / unittest. Dependențe: contextlib, numpy, phonolab, phonolab.doctor, phonolab.end_to_end, phonolab.hardware, pytest, sys, time, types. Funcții/clase (inclusiv locale): test_m1000m_profile_follows_the_maxwell_capabilities(28–43), test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected(46–59), _fake_torch_cuda(62–70), test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly(73–81), test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile(84–98), _fake_cupy(101–109), test_cupy_built_for_cuda_13_is_not_used_on_maxwell(112–122), _Event(125–136), _Stream(139–141), _fake_cuda_namespace(144–150), _TorchProxy(153–158), _staging_run(161–187), test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied(190–194), test_the_staging_check_detects_the_previous_unsynchronized_reuse(197–203), test_doctor_without_cuda_records_no_verdict(206–213), test_doctor_checks_run_end_to_end_with_a_simulated_device(216–241), __init__(126–127), record(129–130), query(132–133), synchronize(135–136), wait_stream(140–141), stream(146–147), __init__(154–155), __getattr__(157–158), NoWait(198–200), TimedEvent(220–230), synchronize(199–200), __init__(221–223), record(225–227), elapsed_time(229–230). Constatări: —. Limită / verificare experimentală: necesită Maxwell real.

### `tests/test_hardware_remediation.py` — 180 linii

Citit 1–180. Cazuri de selecție și reverificare precizie, aliasing și consolă cp1252. Cerințe: A, R19. Apelanți: pytest / unittest. Dependențe: io, json, numpy, os, pathlib, phonolab, phonolab.end_to_end, phonolab.export, pytest, subprocess, sys, test_end_to_end, test_export, warnings. Funcții/clase (inclusiv locale): _data(27–28), test_precision_probe_is_not_vacuous_at_the_zero_decision(35–41), test_auto_precision_rejects_float32_when_only_the_features_disagree(44–51), test_explicit_float32_is_kept_but_a_failed_probe_is_reported(54–58), test_auto_precision_is_verified_again_at_the_selected_coefficients(61–88), test_auto_precision_keeps_training_bit_identical_when_float32_passes(91–98), _store(105–108), test_device_copies_of_read_only_arrays_never_alias_and_never_warn(112–131), test_joint_fit_accepts_read_only_inputs_everywhere(134–144), test_utf8_streams_reconfigure_a_windows_code_page(151–163), test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console(166–180), probe(66–71), spy(77–81). Constatări: —. Limită / verificare experimentală: proba finală de non-mutare compară sursa cu ea însăși, separat de verificarea pointerului.

### `tests/test_fourier.py` — 196 linii

Citit 1–196. FFT inversă, spectru conjugat par/impar, NOLA, PCM, cache, tiling și retry pentru OOM. Cerințe: 8,17,19. Apelanți: pytest / unittest. Dependențe: numpy, phonolab.fourier, phonolab.hardware, unittest, unittest.mock. Funcții/clase (inclusiv locale): FourierTests(18–192), setUp(19–21), test_fft_inverse_and_complete_conjugate_spectrum(23–29), test_stft_all_windows_preserve_native_multichannel_audio(31–41), test_inverse_reports_noninvertible_window_grid(43–46), test_pcm_recovery_and_precision_are_experimentally_checked(48–57), test_dual_reuses_raw_complex_rows_and_respects_hop(59–69), test_cache_invalidates_for_audio_window_and_origin(71–81), test_causal_frame_never_reads_future_samples(83–93), test_observed_frequency_and_raw_phase_are_retained(95–105), test_rectangular_incremental_and_direct_match(107–118), test_memory_limit_partitions_full_spectrum_into_reusable_tiles(120–130), test_partitioned_dual_matches_full_grids_without_recomputing_overlap(132–140), test_physical_frequency_lookup_changes_bin_across_resolutions(142–148), test_oom_retry_preserves_every_row_once(150–166), test_window_search_visits_every_length_and_resumes(168–174), test_cpu_automatic_benchmark_reports_measured_batch_rate(176–181), test_cuda_matches_cpu_when_hardware_is_available(183–192), compute(153–156). Constatări: —. Limită / verificare experimentală: CuPy real condiționat.

### `tests/test_features.py` — 125 linii

Citit 1–125. Ferestre cauzale, istoric, mască și egalitatea scorurilor normalizate după scalare. Cerințe: 8,9,17,19. Apelanți: pytest / unittest. Dependențe: numpy, phonolab.features, phonolab.fourier, unittest, unittest.mock. Funcții/clase (inclusiv locale): FeatureTests(10–121), setUp(11–13), test_validity_counts_real_samples_per_required_window(15–32), test_per_sample_grid_and_nominal_grid_need_no_transforms(34–44), test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally(46–61), test_adaptive_activity_views_retain_original_coefficients(63–84), test_activity_events_report_trailing_and_total_duration_separately(86–96), test_resident_device_matches_cpu_without_host_fft_download(98–121). Constatări: —. Limită / verificare experimentală: paritatea pe GPU depinde de dispozitiv.

### `tests/test_pipeline_overlap.py` — 262 linii

Citit 1–262. Simulează evenimente, transfer asincron și refolosirea sloturilor; verifică ordinea commit și fallback. Cerințe: A,16,19. Apelanți: pytest / unittest. Dependențe: fake_cuda, json, numpy, pathlib, phonolab, phonolab.fourier, phonolab.hardware, phonolab.pipeline, phonolab.state, pytest, sys, threading, time. Funcții/clase (inclusiv locale): test_prefetcher_keeps_order_works_ahead_and_raises_in_place(25–42), test_prefetcher_closed_early_stops_producing(45–58), test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop(61–81), _samples(84–86), _engine(89–91), test_cuda_streamed_fft_equals_the_sequential_and_cpu_results(95–109), test_cuda_streamed_fft_is_correct_only_because_it_waits(112–129), test_two_devices_alternate_batches_with_identical_results(132–141), test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row(144–152), test_a_slot_is_rewritten_only_after_its_copy_completed(155–169), test_event_completion_is_read_through_both_event_apis(172–184), test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download(187–205), test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged(208–216), test_research_results_do_not_depend_on_the_pipeline(220–253), test_doctor_measures_the_pipeline_on_a_simulated_device(256–262), work(28–33), work(49–52), compute(62–65), Lazy(114–120), Broken(199–201), synchronize(115–116), done(119–120), get(200–201). Constatări: —. Limită / verificare experimentală: temporizări prefetch dependente de planificator.

### `tests/test_fusion.py` — 203 linii

Citit 1–203. Referințe scalare pentru decizie, totaluri și cadre; paritate bit-cu-bit. Cerințe: 17,19. Apelanți: pytest / unittest. Dependențe: collections, numpy, phonolab.fourier, phonolab.recognize, phonolab.validation, pytest. Funcții/clase (inclusiv locale): _reference_decide_status(9–44), _rule(47–51), _scores(54–61), test_fused_decision_kernel_equals_the_row_rule(65–78), test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes(81–90), _reference_totals(93–140), test_fused_summary_accumulation_is_bit_identical(144–166), _reference_frames(169–177), test_fused_frame_builder_is_bit_identical(181–203). Constatări: —. Limită / verificare experimentală: aceeași eroare în algoritmul de referință nu este exclusă de paritate.

### `tests/test_dataset.py` — 317 linii

Citit 1–317. PCM 24/16/32, inventar IPA, duplicate, împărțire, exemple de augmentare. Cerințe: 12,14,15,17,19,31. Apelanți: pytest / unittest. Dependențe: csv, hashlib, json, numpy, pathlib, phonolab.augment, phonolab.dataset, pytest, scipy.io, shutil, unicodedata, wave. Funcții/clase (inclusiv locale): _dataset(17–33), _native_24(36–43), test_native_samples_and_explicit_downsampling(46–68), test_mono_container_formats(72–94), test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts(97–112), test_cross_root_source_links_and_portable_manifest(115–130), test_missing_source_provenance_uses_audio_instead_of_local_filename(133–140), test_client_identity_and_automatic_split_grouping(143–156), test_variants_keep_sources_and_realize_known_perturbations(159–186), test_synthetic_fixture_contains_expected_ratio_and_all_classes(189–200), test_duration_and_pitch_perturbations_are_independent(203–213), test_provenance_requires_declaration_or_original_common_voice_metadata(216–235), test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings(238–261), test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected(264–269), test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes(279–287), test_adding_a_disjoint_root_expands_labels_without_changing_original_examples(290–298), test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate(301–317). Constatări: —. Limită / verificare experimentală: proveniența este testată prin metadate declarate.

### `tests/test_stage_b.py` — 392 linii

Citit 1–392. Potriviri CV pe text/audio, importuri ESC/FSD/MUSAN și cazuri de roluri conflicting, comenzi CLI. Cerințe: 12,14,15,19,31. Apelanți: pytest / unittest. Dependențe: csv, json, math, numpy, phonolab.cli, phonolab.dataset, phonolab.dataset_audit, phonolab.negatives, phonolab.research, phonolab.speakers, pytest, scipy.io, scipy.signal, shutil, subprocess. Funcții/clase (inclusiv locale): _pcm(23–24), _write_table(27–32), _segment(35–38), common_voice(42–77), test_common_voice_tables_index_clip_stems_and_report_contradictions(80–90), test_textual_evidence_links_segments_without_inventing_identities(93–103), test_audio_matching_links_the_remaining_segments_uniquely(106–112), test_identical_candidate_clips_are_an_ambiguous_match_not_a_choice(115–119), test_conflicting_evidence_and_existing_client_ids_are_conflicts(122–128), test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons(131–145), test_unlinked_segments_can_be_declared_source_recordings(148–156), test_best_alignment_finds_the_offset_and_rejects_unrelated_audio(159–164), test_compressed_clips_are_decoded_at_their_native_rate_and_matched(168–180), _wav(185–187), esc50(191–200), test_esc50_requires_the_licence_and_keeps_groups_inside_one_role(203–215), test_human_vocal_sounds_are_an_explicit_separate_group(218–223), test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences(226–254), test_musan_imports_noise_and_vocal_free_music_only(257–270), test_own_recordings_chunking_resampling_and_incremental_update(273–292), test_dataset_audit_reports_units_negatives_bounds_and_previous_use(297–315), test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers(318–331), test_declared_split_conflicts_are_reported_by_the_audit(334–347), test_speaker_unit_declarations_and_weakest_alias(350–362), test_cli_stage_b_commands(365–375), test_research_journal_records_what_speaker_means(378–392). Constatări: —. Limită / verificare experimentală: asocierea pe corpus real și decodificarea MP3 sunt empirice.

### `tests/test_stage_b_fixes.py` — 492 linii

Citit 1–492. Grile TextGrid, clipuri concurente, actualizări de negative, istoric de amprente și recunoașterea decupajelor suprapuse. Cerințe: 12,14–16,19,31. Apelanți: pytest / unittest. Dependențe: csv, json, math, numpy, phonolab.corpus_links, phonolab.dataset, phonolab.dataset_audit, phonolab.negatives, phonolab.speakers, pytest, scipy.io, scipy.signal, shutil, subprocess. Funcții/clase (inclusiv locale): _pcm(19–20), _table(23–28), _down(31–33), cv(37–49), _corpus(52–60), test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin(65–76), test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link(79–89), test_short_segments_are_not_linked_by_audio_alone(92–103), test_contradictory_evidence_inside_one_speaker_group(106–122), _textgrid_long(127–139), _textgrid_short(142–148), test_textgrid_long_short_and_utf16_formats(151–160), built(164–202), test_corpus_metadata_links_speakerN_segments_to_their_clips(205–221), test_speaker_values_are_not_clip_names_without_metadata(224–233), test_corpus_metadata_contradictions_and_suspect_labels(236–252), _noise(260–262), _roles(265–267), esc(271–278), test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move(281–300), test_update_refuses_changed_import_parameters(306–315), test_update_of_an_earlier_manifest_is_verified_from_the_rows(318–331), test_update_refuses_edited_splits_dropped_files_and_declared_role_changes(334–360), _voice(368–373), _speech_corpus(376–386), used(390–397), _levels(400–401), test_fully_identified_new_corpus_is_independent(404–408), test_unknown_persons_or_sources_make_independence_unverified(411–416), test_converted_audio_and_overlapping_cuts_are_not_independent(419–441), test_same_source_recording_in_another_format_is_not_independent(444–448), test_short_records_and_earlier_fingerprint_files_are_unverified(451–463), test_mp3_conversion_of_used_audio_is_found(467–482), test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage(485–492), tier(128–134). Constatări: —. Limită / verificare experimentală: numai cazuri sintetice și transformările specificate.

**phonolab/fourier.py** · citit 1–1064/1064. WindowSpec, SpectralAxes și motorul spectral, FFT pe blocuri, fereastra duală, RFFT, inversa prin suprapunere și metricile. Apelanți din measurement, causal și motoarele de proprietăți. Dependențe SciPy FFT/signal, hardware, incremental și pipeline. R8/9/17. AC-19–20. Precizia GPU reală necesită experiment.

**phonolab/crossres.py** · citit 1–541/541. Toate funcțiile de împachetare, lobe reziduale, clasificare de linii/staționaritate, LobeResidual/LongFrame. tracking și causal→crossres→measurement. R7/8/9/29. AC-16/18. La rezoluție finită o pereche de sinusoide și o componentă cu modulație pot descrie exact aceleași eșantioane. Calibrarea criteriilor pe zgomot necesită experiment.

**phonolab/tracking.py** · citit 1–1266/1266. Track/Tracker, OLS, fit cauzal, inflexiuni și fază, relații, FrameStore, transient_at, RegionLinker, lanțul de reziduuri, evidență, describe și latențe. measurement/crossres/causal→tracking→surfaces/events. R1–4/7–9/17/30. AC-08/16/18/22. Evaluarea identității la traversări reale rămâne experimentală.

**phonolab/surfaces.py** · citit 1–904/904. Measured/IntervalMeasures, selecție de cadre, ponderi Parseval, nuclee de scurgere, Hessiană, diferențe finite, momente, W1, stări, potrivirea cadrelor, proveniența suportului și catalog. measurement/tracking→surfaces→context/events. R5–8/17/27. AC-16. Compararea înregistrărilor cu configurații diferite se verifică separat la îmbinare.

**phonolab/causal.py** · citit 1–1234/1234. _PairMoments, _TrackState, _ResolutionState, CausalEngine, StreamAnalyzer, StreamFrames și assemble, describe_causal, available_before, comparație recursivă. tracking.describe→causal→measurement/crossres/fourier. R2–4/7/8/9/17. AC-16–18/21–24. Memorie/latente pe dispozitive fizice și egalitate empirică cer experiment.

### phonolab/doctor.py

Interval inspectat integral 1–505 (505 linii). Trasee torch, CuPy, CUDA NVRTC, DMA, CPU și FFT incrementală, verdict și excepții. EN-01. Inventarul statically verifică praguri SM și versiunile; paritatea hardware cere rulare separată.

Simboluri și linii de definiție: _check@44, _relative@57, _frames@62, _torch_rfft@66, _matmul_throughput@94, _bandwidth@120, _row_store@143, _specimens@166, _joint@187, _joint_parity@204, _joint_profile@223, _research_end_to_end@240, _fft_pipeline@315, _incremental_fourier@344, _cupy_checks@379, _cupy_checks.fft_check@394, _cupy_checks.kernel_check@406, _cupy_checks.pipeline_check@414, run@423. Dependențe: .__version__, .ast, .cli, .end_to_end, .fourier, .hardware, .incremental, .state, __future__, contextlib, cupy, io, json, numpy, pathlib, platform, scipy, tempfile, time, torch, traceback. Importatori statici (inclusiv apelanți de test și reproductibilitate): docs/rezultate-2.1/remediere-2.6.2/before_after, docs/rezultate-2.1/remediere-2.6.2/timing, phonolab/cli, tests/test_incremental, tests/test_maxwell, tests/test_pipeline_overlap, tests/test_research_audit.

### phonolab/jointbench.py

Interval inspectat integral 1–249 (249 linii). Construcția sintetică, grile, scoruri per clasă, probe de separare și înregistrarea excepțiilor. EN-05 la concatenarea unei partiții goale. Timpii și comparația GPU rămân experimentale.

Simboluri și linii de definiție: _corpus@38, _parse_mapping@49, build@59, score@95, arguments@147, main@171, run@176. Dependențe: __future__, argparse, importlib.util, json, numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, phonolab.features, sys, time, torch. Importatori statici (inclusiv apelanți de test și reproductibilitate): docs/rezultate-2.1/etapa-1/repro, docs/rezultate-2.1/etapa-1/stepcost, docs/rezultate-2.1/etapa-2/classic_worst_pair, docs/rezultate-2.1/etapa-2/profile_step, docs/rezultate-2.1/remediere-2.6.1/bench_checks, phonolab/cli.

### phonolab/export.py

Interval inspectat integral 1–861 (861 linii). Citirea JSON/zlib, verificări hash și limite, generatoare native C99/C++ și fixed-point, scalare PCM, fază, decizie și gărzi numerice. Corpul C generat este inclus în interval. EN-13. Portarea pe compilatorul/ABI Windows și paritatea numerică a nucleelor trebuie validate separat.

Simboluri și linii de definiție: ExportError@27, _json@31, _atomic_write@35, load_model@48, _python@70, _double@96, _c_initializer@103, _array@112, _artifact_string@116, _c_background@120, _c_scale@124, _c_target@130, _c_string@134, _native_shape@240, _concat_components@244, _CCompiler@250, _CCompiler.__init__@251, _CCompiler.kind@271, _CCompiler.emit@277, _CCompiler.hop@287, _CCompiler.bin@292, _CCompiler.coefficient@307, _CCompiler.source@336, _CCompiler.node@376, _CCompiler.operation@394, _CCompiler.render@434, _kernel@568, _affine@579, _integer_literal@609, _fixed@613, export_model@833. Dependențe: .ast, .features, .fourier, .recognize, __future__, dataclasses, fractions, hashlib, json, math, numpy, os, pathlib, tempfile, typing, zlib. Importatori statici (inclusiv apelanți de test și reproductibilitate): phonolab/cli, phonolab/experiments, tests/test_export, tests/test_hardware_remediation, tests/test_pipeline.

### phonolab/optimize.py

Interval inspectat integral 1–1130 (1130 linii). Obiective și gradienți, clasificator convex și coeficienți AST, spline/axe, evoluție și stare RNG. EN-07, EN-12, EN-14. Convergența reală și efectul condiționării necesită validare experimentală.

Simboluri și linii de definiție: OptimizationResult@17, OptimizationResult.to_dict@27, finite_difference@40, optimize_coefficients@55, optimize_coefficients.evaluate@101, optimize_coefficients.record@121, optimize_coefficients.function@159, _matrix@173, resolve_decision@199, decision_logits@225, FormulaModel@242, FormulaModel.__post_init__@255, FormulaModel.classes@282, FormulaModel.logits@285, FormulaModel.predict_scores@289, FormulaModel.decisions@292, FormulaModel.predict@305, FormulaModel.predict_multilabel@310, FormulaModel.to_dict@313, FormulaModel.from_dict@329, ConstantFeatures@335, _targets@339, _weighted_samples@352, _group_contrasts@366, _worst_pair_setup@398, _worst_pair@413, classifier_objective@460, classifier_objective.evaluate@490, _random_pattern_fit@528, fit_model@546, _marginals@624, _axis@636, _quantiles@644, AlignmentLaw@655, AlignmentLaw.__post_init__@672, AlignmentLaw.coordinates@684, AlignmentLaw.compensate@699, AlignmentLaw.transform@730, AlignmentLaw.to_dict@767, AlignmentLaw.from_dict@774, fit_alignment@778, fit_alignment.fit_reference@818, fit_alignment.fit_reference.loss@822, _node_paths@842, _replace@848, _node_key@857, _canonical@863, Evolution@874, Evolution.__init__@882, Evolution.observe@894, Evolution._choice@914, Evolution._parent@917, Evolution.propose@922, Evolution.propose.generate@933, Evolution.propose.mutate@940, Evolution.to_dict@986, Evolution.from_dict@995, FormulaParameterFit@1008, fit_formula_parameters@1014, fit_formula_parameters.objective_on_logits@1066, fit_formula_parameters.value_at@1099. Dependențe: .ast, .failures, __future__, dataclasses, json, numpy, scipy.optimize, scipy.special, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): bench/convex_reference, docs/rezultate-2.1/etapa-2/classic_worst_pair, docs/rezultate-2.1/remediere-2.6.2/readonly_probe, phonolab/end_to_end, phonolab/features, phonolab/optimize, phonolab/research, phonolab/tracking, tests/test_export, tests/test_optimize, tests/test_optimizer_audit, tests/test_pipeline, tests/test_research_audit.

### `tests/test_simplify.py` — 65 linii

Citit 1–65. Identități conjugate, nerealitate, semn și rangul în enumerare. Cerințe: 10,19. Apelanți: pytest / unittest. Dependențe: phonolab.ast, phonolab.enumerate, phonolab.simplify, pytest. Funcții/clase (inclusiv locale): n(10–11), test_exact_rules_are_bit_identical(27–31), test_algebraic_rules_are_reported_but_not_exact(34–39), test_non_identities_are_not_rewritten_and_are_detected(42–45), test_fingerprint_separates_different_formulas_and_matches_equivalent_ones(48–52), test_every_exact_simplification_of_the_grammar_stays_in_the_grammar(55–65). Constatări: —. Limită / verificare experimentală: echivalența numerică pe eșantion finit este distinctă de identitatea algebrică.

### `tests/test_invariance.py` — 61 linii

Citit 1–61. Vorbitor dominant, permutări pe înregistrare, rânduri nefinite și fenomene cu etichetă unică. Cerințe: 12,19,23. Apelanți: pytest / unittest. Dependențe: numpy, phonolab.invariance. Funcții/clase (inclusiv locale): _corpus(6–19), test_an_invariant_relation_is_verified_without_a_classifier(22–29), test_speaker_identity_is_not_mistaken_for_a_phonetic_invariant(32–37), test_labels_unrelated_to_the_outputs_fail_the_recording_permutation_test(40–45), test_multi_label_and_nonfinite_rows_are_excluded_and_complex_outputs_are_split(48–55), test_constant_outputs_and_a_single_speaker_are_reported_not_verified(58–61). Constatări: —. Limită / verificare experimentală: familii de simulări limitate.

### `tests/test_integrity.py` — 82 linii

Citit 1–82. Regenerare PCM semnat și unsigned, rotunjire, multietichetă și dynamic vocabulary. Cerințe: 8,17,19. Apelanți: pytest / unittest. Dependențe: json, numpy, phonolab.benchcorpus, phonolab.dataset, phonolab.fourier, pytest, scipy.io, subprocess, sys. Funcții/clase (inclusiv locale): test_integer_pcm_scaling_is_exactly_invertible(17–23), test_wav_fft_and_stft_reconstruct_the_original_samples(27–48), test_verify_command_reports_exact_integer_recovery_in_full_scale(51–59), test_overlapping_phonemes_are_two_labels_not_a_combined_class(62–73), test_new_class_extends_the_vocabulary_without_code_changes(76–82). Constatări: —. Limită / verificare experimentală: exemple discretizate.

### `tests/test_symbolic.py` — 190 linii

Citit 1–190. Operatori matriciali, forme/axe, domenii, echivalență comutativă, rank-unrank și diferențe finite. Cerințe: 10,11,16,19. Apelanți: pytest / unittest. Dependențe: json, numpy, phonolab, phonolab.ast, phonolab.enumerate, pytest. Funcții/clase (inclusiv locale): test_complex_matrix_tensor_dag_and_serialization(8–31), test_literal_dynamic_domains_budgets_and_future(34–49), test_batch_axis_preserved_for_mixed_logical_axes(52–67), test_typed_rank_unrank_resume_and_explicit_equivalence(70–93), test_implicit_many_component_search(96–102), test_forward_mode_matches_finite_differences(105–122), test_indexed_operator_json_resume_and_default_index_alias(125–138), test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks(141–167), test_matrix_spectral_operations_and_temporal_relations(170–190), memory_limited(154–158). Constatări: —. Limită / verificare experimentală: gramatică AST generică distinctă de cea D.

### `tests/test_incremental.py` — 199 linii

Citit 1–199. Verifică rotația, kerneluri și limite de eroare, politica de fallback și CLI. Cerințe: 8,17,19. Apelanți: pytest / unittest. Dependențe: numpy, phonolab, phonolab.fourier, phonolab.incremental, pytest, scipy, scipy.io. Funcții/clase (inclusiv locale): _rfft(12–13), _direct(16–17), test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise(25–35), test_incremental_run_matches_direct_fft_for_every_window_hop_and_length(39–63), test_failed_checks_fall_back_to_direct_transforms(66–74), test_corrupted_recurrence_is_detected_and_repaired(77–94), test_uniform_runs_partition_sorted_positions(97–103), test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers(107–131), test_auto_policy_measures_once_and_never_uses_a_slower_path(134–157), test_short_runs_and_cuda_requests_keep_the_direct_fft(160–171), test_doctor_reports_incremental_fourier_on_the_cpu(174–181), test_spectrum_command_accepts_the_incremental_algorithm(184–199), corrupted(81–85). Constatări: —. Limită / verificare experimentală: nu probează accelerarea pe SM50.

### `tests/test_gradient_audit.py` — 260 linii

Citit 1–260. Verificate subgradienții în puncte de egalitate, ponderile/clasele absente și restaurarea coeficienților. Cerințe: optimizator, R19. Apelanți: pytest / unittest. Dependențe: numpy, phonolab.ast, phonolab.end_to_end, phonolab.validation, pytest. Funcții/clase (inclusiv locale): one_torch_thread(15–19), specimens(25–48), formula(51–52), prepared(59–64), test_tied_extreme_is_exact_and_shares_the_subgradient_between_ties(67–95), test_tied_extreme_subgradient_does_not_depend_on_class_order(98–109), test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes(112–122), test_directional_comparison_separates_kinks_from_wrong_gradients(125–146), test_verification_restores_every_coefficient_bit_for_bit(149–159), test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training(162–183), test_false_positive_is_never_accepted_even_with_full_sensitivity(186–214), test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average(217–230), test_pair_aggregation_option_lies_between_mean_and_worst_pair(233–247), test_gradient_verification_never_changes_the_trained_coefficients(250–260), row(191–194). Constatări: TS-05. Limită / verificare experimentală: referința folosește santinela implementării.

### `tests/test_optimize.py` — 150 linii

Citit 1–150. Diferențe finite, limite, transformări, restaurare RNG și termenul worst-pair. Cerințe: 10–12,16,19. Apelanți: pytest / unittest. Dependențe: json, numpy, phonolab.ast, phonolab.optimize, pytest. Funcții/clase (inclusiv locale): test_model_gradient_matches_finite_differences_with_groups(21–41), test_bounded_projected_and_derivative_free_optimization(44–53), test_decision_rule_accepts_complex_tensors_and_rejects_constant_features(56–69), test_alignment_changes_coordinates_without_rewriting_spectrum(72–90), test_evolution_resume_preserves_rng_and_weak_parents(93–108), test_formula_ast_parameters_learn_from_multichannel_relationship(111–124), test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair(127–150), loss(45–46), gradient(48–49). Constatări: —. Limită / verificare experimentală: acoperire pentru valori finite moderate.

### `tests/test_optimizer_audit.py` — 251 linii

Citit 1–251. Rată de învățare după restart, extrapolare raportată, punct de oprire, refuzul reviziei și rapoarte incrementale. Cerințe: 16,19. Apelanți: pytest / unittest. Dependențe: csv, json, numpy, optimizer_benchmark, pathlib, phonolab.end_to_end, phonolab.optimize, phonolab.research, phonolab.state, phonolab.validation, pytest, sys, test_end_to_end. Funcții/clase (inclusiv locale): one_torch_thread(22–26), _state(29–32), test_restart_decay_is_applied_once(35–53), test_nonfinite_rollback_halves_the_rate_once(56–67), test_complex_outputs_get_a_quadratic_decision_by_default(70–79), test_random_phase_classes_need_the_quadratic_decision(82–90), test_no_restart_and_no_stop_before_the_epoch_gate(93–106), test_adaptive_budget_learning_rate_and_coverage_are_recorded(109–128), test_a_constant_decision_is_never_reported_as_converged(131–147), test_legacy_checkpoints_resume_only_under_their_own_schedule(150–165), test_many_classes_learn_a_useful_decision(169–175), test_non_informative_data_does_not_produce_a_useful_decision(178–182), test_optimization_status_keeps_failures_apart_from_rejections(185–202), test_decision_diagnostics_separate_argmax_from_the_strict_rule(205–221), test_journal_refuses_another_algorithm_revision(224–232), test_reports_are_appended_during_the_run(235–251), item(208–212). Constatări: —. Limită / verificare experimentală: calibrarea pe date sintetice depinde de seed și de backend.

### phonolab/end_to_end.py

Interval inspectat integral 1–3212 (3212 linii). Intervale citite succesiv 1–505, 506–1030, 1031–1540, 1541–2040, 2041–2515, 2516–2900, 2901–3212. Fluxul pornește din Experiment._joint_models sau fit_joint, construiește datele, membrii și regulile spectrale, apoi _prepare → _train → _finish. Reguli Fourier în PyTorch, grafic invers, GPU, fișiere memmap, checkpoint/reluare, probe de gradient, alegerea stării, separarea și exportul. EN-12 și EN-15–EN-27. Testarea dependențelor CUDA și a erorilor numerice reale necesită experiment.

Simboluri și linii de definiție: JointConfig@64, JointConfig.__post_init__@150, JointConfig.rows_per_update@211, JointConfig.to_dict@214, _TorchArray@222, _TorchArray.__init__@230, _TorchArray.asarray@238, _TorchArray.linspace@249, _TorchArray.concatenate@252, _TorchArray.stack@255, _TorchArray.norm@258, _TorchArray.clip@261, _TorchArray.take_along_axis@264, _TorchArray.matmul@267, _TorchArray.einsum@271, _TorchArray.maximum@277, _TorchArray.diagonal@280, _TorchArray.trace@283, _TorchArray.imag@286, _TorchArray.__getattr__@289, _matmul@294, _stats@298, _axis_warp@318, _linear_sample@332, _cubic_sample@344, _law@370, JointTransform@410, JointTransform.apply@413, JointTransform.to_dict@422, JointTransform.from_dict@426, JointFit@442, tapered_pcm_frames@449, _torch_evaluate@473, _torch_evaluate.evaluate@476, _torch_model_features@497, smooth_worst@508, _torch_devices@533, _apply_hardware_profile@584, _pair_indices@602, _select_rows@612, _nested_variance@640, tied_extreme@670, _class_geometry@690, _representation_terms@701, _decision_worst_pair@747, _RowStore@775, _RowStore.__init__@784, _RowStore._dtype@807, _RowStore._to_tensor@812, _RowStore.fetch@832, _RowStore._pin@875, SpillPool@879, SpillPool.__init__@889, SpillPool.append@897, SpillPool.result@919, SpillPool.report@930, SpillPool.close@933, _host@944, _record_batches@948, _group_of@1003, _block_of@1014, _Member@1018, _Member.__init__@1019, _Member._new@1080, _Member.shard_features@1091, _Member.shard_features_with_spectra@1095, _Member._shard@1099, _Member.logits@1112, _Member.snapshot@1119, _Member.restore@1125, _Member.all_parameters@1132, _Member.clamp@1140, _data_identity@1151, _Engine@1164, _Engine.__init__@1167, _Engine.__init__.encode@1225, _Engine.__init__.balanced@1282, _Engine._tensors@1351, _Engine.build_store@1361, _Engine.share_inputs@1368, _Engine.fetch_inputs@1381, _Engine._fetch_inputs@1401, _Engine.features@1415, _Engine.features_with_pcm@1419, _Engine.features_with_spectra@1431, _Engine._evaluate_features@1436, _Engine.terms@1460, _Engine.total@1544, _Engine.chunks@1550, _Engine.batch_objective@1566, _Engine.evaluate@1627, _Engine.all_features@1632, _optimizer@1641, _schedule@1674, _save_checkpoint@1684, _load_checkpoint@1692, _is_oom@1696, _compare_directional@1708, _gradient_checks@1757, _gradient_checks.objective@1767, _gradient_checks.at@1798, _gradient_checks.along@1816, _gradient_checks.perturbed@1837, _gradient_checks.perturbed.patched@1842, _verify_gradients@1861, gradient_verification_summary@1899, representation_report@1919, pair_changes@1975, _invariance@1998, _representation@2024, fit_joint@2061, _EveryFormulaFailed@2077, _EveryFormulaFailed.__init__@2080, fit_joint_many@2085, _prepare@2158, _prepare.isolate@2175, _initialize_member@2233, _set_precision@2275, _precision_probe@2282, _prepare_rest@2320, _plan@2429, _probe_learning_rate@2476, _probe_learning_rate.trial@2494, _probe_learning_rate.best@2509, _coverage@2542, _coverage.summary@2549, _train@2579, _train.fail@2583, _accumulate_average@2801, _restart@2815, _update@2839, _update.accumulate@2852, _update.closure@2872, _payload@2948, _finish@2967, _thin@3004, _decision_is_constant@3012, _convex_decision@3022, _convergence@3060, engine_default_plateau@3095, _finish_evaluation@3099. Dependențe: .ast, .failures, .fourier, .hardware, .invariance, .optimize, .pipeline, __future__, dataclasses, hashlib, math, numpy, pathlib, shutil, tempfile, time, torch, typing. Importatori statici (inclusiv apelanți de test și reproductibilitate): bench/decision_audit, bench/objective_audit, bench/optimizer_benchmark, docs/rezultate-2.1/etapa-1/repro, docs/rezultate-2.1/etapa-1/stepcost, docs/rezultate-2.1/etapa-1/timing, docs/rezultate-2.1/etapa-2/classic_worst_pair, docs/rezultate-2.1/etapa-2/profile_step, docs/rezultate-2.1/remediere-2.6.1/bench_checks, docs/rezultate-2.1/remediere-2.6.1/diag, docs/rezultate-2.1/remediere-2.6.1/twoclass, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm, docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research, docs/rezultate-2.1/remediere-2.6.2/before_after, docs/rezultate-2.1/remediere-2.6.2/precision_probe, docs/rezultate-2.1/remediere-2.6.2/readonly_probe, docs/rezultate-2.1/remediere-2.6.2/timing, phonolab/doctor, phonolab/jointbench, phonolab/recognize, phonolab/research, tests/test_end_to_end, tests/test_gradient_audit, tests/test_hardware_remediation, tests/test_maxwell, tests/test_optimizer_audit, tests/test_research_audit.

**phonolab/validation.py**, 1404 linii, citite 1–1404. A, evaluarea existentă și D15/31 ca interfață de protocol. Urmărite scorurile pe ferestre și înregistrări, abținerile, ponderile, calibrările, acceptarea, grupurile, exactitatea corecțiilor, permutarea și controalele. ST-21. Rata empirică a erorilor după selecție și distribuția marjelor cer experimente.

Simboluri inspectate: Observation L15, Prediction L63, _Counts L77, _validate_vocabulary L91, _check_observations L100, _threshold_array L105, _count L119, _ratio L175, _mean L179, _sequential_sum L184, _summary_totals L191, _summary L238, _group_summary L305, _stability L323, _scope_metrics L333, _background_groups L354, _direction_tally L371, _direction L402, _comparisons L427, _group_extremes L467, _label_stability L478, _select_target L493, _abstained_mask L497, _eligibility_summary L503, evaluate L510, evaluate_target L645, _calibration_rows L649, _fit_threshold L680, calibrate_decision L704, baseline_controls L752, AcceptanceCriteria L826, false_positive_count L886, _performance_checks L909, _strict_checks L940, _report_overlap L989, _evidence_scope L1001, classify L1010, leave_one_out L1109, adjust_p_values L1174, _permutation_blocks L1193, calibrate_permutations L1234, decision_diagnostics L1314, __post_init__ L28, provenance_sources L45, provenance_speakers L49, origins L53, speaker_key L57, report L774, __post_init__ L853, at_least L914, statistic L1260, argmax L1376, rates L1385, quantiles L1390. Dependențe directe (inclusiv locale în funcții): __future__, collections, dataclasses, math, numpy, typing. Consumatori direcți din pachet identificați prin import: experiments, research.


**phonolab/dataset.py**, 815 linii, citite 1–815. B/D12/15/17/31. Inspectate normalizarea NFC, aliasurile, formatul WAV și PCM24, hashurile, gruparea tranzitivă, împărțirea și serializarea. ST-16. Identitatea fiziologică nu poate fi dedusă numai din aliasuri.

Simboluri inspectate: Audio L46, Issue L85, DatasetError L92, Record L99, Dataset L166, _nfc L195, _label_map L199, _token L224, _provider L228, _common_voice L235, _declaration L244, _background L259, _declared_unit L266, _declared_origin L276, _origin L290, normalize_split L308, _wav_format L315, pcm_full_scale L349, pcm_from_full_scale L358, read_audio L365, resample_audio L396, pcm_digest L417, _read_table L429, _file_name L450, _source_key L459, _metadata_issue L473, _Groups L494, split_labels L521, _read_root L534, _split_capacities L615, _assign_splits L626, load_dataset L720, make_synthetic_dataset L761, channels L69, frames L73, normalized L76, __init__ L93, file L128, labels L132, synthetic L138, language L142, provider L146, speakers L150, sources L154, origin_ids L158, load L161, by_split L172, labels L177, speakers L181, speaker_units L185, provenance_counts L190, __init__ L497, root L501, connect L507, components L514, file_order L744, priority L695. Dependențe directe (inclusiv locale în funcții): __future__, collections, csv, dataclasses, hashlib, json, math, numpy, pathlib, random, re, scipy, struct, typing, unicodedata. Consumatori direcți din pachet identificați prin import: augment, cli, context, corpus_links, dataset_audit, experiments, fourier, measure_run, negatives, recognize, research, speakers, stage_d.


**phonolab/dataset_audit.py**, 514 linii, citite 1–514. B/D15/31. Urmărite unitatea statistică, calitatea, scurgerile, verificarea per nivel și exportul. ST-06/16/17. Sensibilitatea la conversii și fals-pozitivele amprentelor necesită corpus etalon.

Simboluri inspectate: zero_error_bound L60, _db L65, _quality L69, _quantiles L104, _robust_outliers L112, _person L126, _stats L130, _load_previous L137, _source_refs L150, audit_dataset L160, _identity L258, _leakage L277, _labels L297, _quality_per_label L317, _conditions L326, _negatives L340, _independence L360, _state L382, _content_leakage L386, _previous_use L405, _markdown L476, _previous_markdown L504, spanning L278. Dependențe directe (inclusiv locale în funcții): STRATEGY_STAGE, __future__, __version__, audio_fingerprint, collections, csv, dataset, json, math, numpy, pathlib, speakers, typing. Consumatori direcți din pachet identificați prin import: cli.


**phonolab/speakers.py**, 675 linii, citite 1–675. B/D12/31. Verificate metadatele Common Voice, filtrarea candidaților, corelația FFT, pragul de unicitate, conflictele, planul și aplicarea în TXT/CSV. ST-20. Decodoarele externe și identificarea reală cer validare.

Simboluri inspectate: SpeakerLinkError L73, _nfc L77, clip_stem L81, _words L92, Clip L99, CommonVoiceIndex L109, read_common_voice L121, _read_rows L169, _prefix_stem L176, _mono L190, _resample L195, available_decoders L202, decode_clip L207, best_alignment L232, _ClipCache L247, _clip_files L268, _Link L285, link_speakers L299, _match L417, _stats L485, _report L492, _proposed_details L559, _write_csv L591, _backup L602, _apply L612, _markdown L634, _corpus_markdown L661, by_client L114, __init__ L250, get L254. Dependențe directe (inclusiv locale în funcții): STRATEGY_STAGE, __future__, __version__, collections, corpus_links, csv, dataclasses, dataset, hashlib, importlib, json, math, numpy, os, pathlib, re, scipy, shutil, soundfile, statistics, subprocess, tempfile, typing, unicodedata. Consumatori direcți din pachet identificați prin import: cli, context, corpus_links, dataset_audit.


**phonolab/corpus_links.py**, 685 linii, citite 1–685. B. Verificate parserul TextGrid, schema CSV, unitățile, identificatorii, competiția surselor de dovezi, alinierea și scrierea rezultatului. ST-19/22. Unicitatea atribuirii reale din metadate slabe rămâne experimentală.

Simboluri inspectate: CorpusLinkError L57, Tier L64, TextGrid L71, _decode_text L77, parse_textgrid L91, _choose_tiers L132, _find L157, _stem L167, _recordings L173, _textgrids L185, _state_associations L197, _read_table L264, _detect_columns L277, recover_corpus_links L354, _time_unit L647, take L105, kinds L207, shallow_strings L222, note L231, walk L241, fraction L282, segment_of L286, grid_tier L393. Dependențe directe (inclusiv locale în funcții): __future__, collections, csv, dataclasses, dataset, json, numpy, pathlib, re, speakers, typing. Consumatori direcți din pachet identificați prin import: speakers.


**phonolab/negatives.py**, 570 linii, citite 1–570. B și D14 (utilizarea în H/I). Verificate cele patru surse, licențele, grupurile, split-urile, conversia WAV, chunking, reluarea și exportul. ST-18/24. Validarea practică a licenței și a absenței vocii necesită documentul sursă și ascultare.

Simboluri inspectate: NegativeImportError L72, Item L77, _Plan L90, _token L101, _read_csv L106, _accepted L111, _esc50 L121, _license_name L149, _fsd50k L157, _musan_vocals L197, _musan L210, _folder L241, _hash_role L272, _assign_roles L279, _chunks L308, _write_audio L319, _atomic_rows L344, import_negatives L361, _check_update L470, _report L545, skip L95. Dependențe directe (inclusiv locale în funcții): STRATEGY_STAGE, __future__, __version__, collections, csv, dataclasses, dataset, hashlib, json, numpy, os, pathlib, re, scipy, shutil, tempfile, typing, unicodedata. Consumatori direcți din pachet identificați prin import: cli.

| `docs/ARHITECTURA-INVARIANTI.md` | 842 | 1–230, 231–490, 491–741, 742–842 | Contractul fizic și statistic, expresii, stabilitate, complementaritate, separarea corpusului și enumerarea originală 1–34. |
| `docs/ARHITECTURA.md` | 58 | 1–58 | Arhitectura CPU/referință, strat de backend și delimitarea etapelor. |
| `docs/CORPUS.md` | 107 | 1–107 | Manifest, proveniență și separarea pe vorbitori. |
| `docs/ETAPA-B.md` | 248 | 1–248 | Identitate, negative și auditul datasetului.                     |
| `docs/REMEDIERE-B.md` | 126 | 1–126 | Identitate ambiguă, negative, independență și metadate B.     |
| `docs/ETAPA-C.md` | 207 | 1–207 | Infrastructură spectrală și temporală, traiectorii.                |
| `docs/RULARE.md` | 76 | 1–76 | Interfețe și căile de execuție declarate. |

### `tests/test_research_audit.py` — 476 linii

Citit 1–476. Urmărite apelurile fit_joint/fit_joint_many fără PCM, izolarea excepțiilor, jurnalizarea contoarelor, reluarea selectivă și doctor pe dispozitiv simulat. Cerințe: R16, R19, R31. Apelanți: pytest / unittest. Dependențe: fake_cuda, json, numpy, pathlib, phonolab, phonolab.ast, phonolab.end_to_end, phonolab.failures, phonolab.features, phonolab.optimize, phonolab.state, pytest, sys, test_end_to_end. Funcții/clase (inclusiv locale): one_torch_thread(40–44), _data(47–48), _spectral_only(51–56), _assert_verified(59–64), test_fit_joint_verifies_gradients_without_time_frames(71–74), test_fit_joint_many_verifies_gradients_without_time_frames(77–84), test_a_defect_in_one_formula_is_isolated_from_the_group(87–108), test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks(111–122), test_feature_methods_have_one_return_shape_each(125–150), test_inputs_with_validity_always_returns_a_pair(153–165), test_stats_delta_accepts_counters_that_appear_during_the_run(172–180), test_journal_accumulates_new_counters_and_keeps_maxima(183–191), _corpus(194–199), _joint(206–209), _counting_launches(212–222), _discover(225–227), test_counters_appearing_mid_research_are_journaled_and_resumed(230–254), _raise_bug(261–262), test_record_failure_separates_defects_from_rejections(265–299), _break_joint_gradient_checks(302–308), test_joint_research_without_pcm_frames_verifies_gradients_on_cpu(311–326), test_systematic_defect_stops_the_research_and_retry_reevaluates(329–377), test_replay_filter_reevaluates_only_formulas_failed_by_a_defect(380–410), test_research_on_the_simulated_cuda_device_has_no_software_errors(418–452), test_doctor_checks_the_complete_research_path_on_the_simulated_device(455–466), test_doctor_research_check_fails_on_a_software_error(469–476), selective(93–96), spy(130–135), evaluate_group(216–220), broken(304–306), model(386–390). Constatări: —. Limită / verificare experimentală: Erorile CUDA reale, lipsa de memorie pe Maxwell și reluarea după pierderea alimentării cer platforme dedicate.

### `tests/test_pipeline.py` — 341 linii

Citit 1–341. Urmărite apelurile CLI discover/replay, fluxul cauzal independent, inventarul Unicode, separarea surselor și poarta de invarianță pe corpuri sintetice. Cerințe: R15–R19, R31. Apelanți: pytest / unittest. Dependențe: json, numpy, pathlib, phonolab, phonolab.dataset, phonolab.export, phonolab.optimize, phonolab.recognize, phonolab.research, phonolab.state, phonolab.textmap, phonolab.tuning, pytest, scipy.io. Funcții/clase (inclusiv locale): test_cli_research_checkpoint_and_independent_stream(15–153), test_replay_fits_new_unicode_inventory(156–178), test_gradient_and_recognizer_sizes_from_classes(182–197), test_long_formula_on_short_clips_cannot_learn_padding(200–215), test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial(218–245), test_pipeline_autotuner_returns_measured_bounds(248–255), test_joint_research_fits_formulas_of_one_terminal_set_together(258–285), _noise_corpus(288–300), test_invariance_is_verified_before_the_classifier_and_can_gate_formulas(303–325), test_command_line_mappings_survive_powershell_quote_stripping(328–341), run(21–24), checked_inputs(36–38), checked_predict(40–42), replace_one_sample(133–137). Constatări: —. Limită / verificare experimentală: Timpii reali de autotuning, echivalența proceselor Windows și reprezentativitatea stimulilor necesită validare experimentală.

### `tests/test_validation.py` — 334 linii

Citit 1–334. Verificate ponderarea unităților, abstinența, referințele multietichetă, permutările, sursele mixte, cazurile nemăsurabile și calibrarea pe subset distinct. Cerințe: R12–R15, R19, R21, R27–R28, R31. Apelanți: pytest / unittest. Dependențe: dataclasses, json, numpy, phonolab.validation, pytest. Funcții/clase (inclusiv locale): _row(26–30), test_balances_speakers_recordings_and_windows(33–46), test_multilabel_silence_abstention_and_synthetic_separation(49–61), test_explicit_decisions_and_input_errors(64–74), test_acceptance_needs_nonconstant_model_and_independent_natural_evidence(77–109), test_acceptance_detects_train_validation_gap_and_numeric_failure(112–119), test_leave_one_out_protects_every_source_of_a_mixture(122–144), test_permutations_reproducible_preserve_origin_linkage_and_correct_family(147–167), test_reports_impossible_independent_split_and_nonexchangeable_labels(170–177), test_reports_folds_missing_positive_and_negative_controls(180–186), _strict_rows(192–203), test_strict_all_ordered_unicode_pairs_and_backgrounds(206–222), test_warmup_and_ambiguity_have_distinct_coverage_and_fn(225–241), test_target_scope_still_tests_every_other_phoneme_and_background(244–254), test_background_false_positives_and_tts_provenance(257–272), test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train(275–295), test_abstention_negative_is_not_a_false_alarm_or_correct_rejection(298–306), test_unknown_is_scored_against_permuted_reference_without_leaking_original_label(309–318), test_permutations_keep_negative_augmentations_unlabeled(321–334), fit(133–137), score(155–158), metric(328–330). Constatări: —. Limită / verificare experimentală: Demonstrațiile sintetice nu măsoară calibrarea pe vorbitori independenți din populația țintă.

### `tests/test_export.py` — 367 linii

Citit 1–367. Urmărite fluxul JSON/binar/Python/nativ, C/ctypes, cuantizarea, convențiile de unități, regulile de stare și limitele de export. Fixtura _model este importată și din test_hardware_remediation.py. Cerințe: R15, R17–R19. Apelanți: pytest / unittest. Dependențe: ctypes, dataclasses, json, numpy, pathlib, phonolab.ast, phonolab.export, phonolab.features, phonolab.optimize, phonolab.recognize, pytest, runpy, scipy.special, shutil, subprocess, sys. Funcții/clase (inclusiv locale): _rule(19–26), _model(29–38), test_stream_positions_causality_and_chunk_invariance(41–59), test_round_trip(63–76), _compile(79–87), test_compiled_scores_equal_python(91–128), test_fixed_point_certification_and_integer_evaluation(131–165), test_fixed_point_folds_the_full_scale_input_convention(168–190), test_native_scope_is_checked(193–196), test_stream_reuses_causal_rows_and_retries_smaller_blocks(199–217), test_aligned_causal_terms_survive_export(220–238), test_cli_stream_pcm16(241–254), test_history_unknown_and_ambiguity_have_distinct_statuses(257–269), test_startup_windows_are_not_transformed_and_domain_error_abstains(272–284), test_artifact_policy_requires_explicit_experiment_or_independent_validation(287–299), test_joint_law_roundtrip_and_explicit_native_rejection(302–315), test_native_projection_of_multiple_scalar_terms(318–349), test_native_phase_trajectory_wrap_and_mixed_types(352–367), bounded(204–207). Constatări: —. Limită / verificare experimentală: Compilatoarele, arhitecturile și performanța în virgulă fixă necesită probă reală. Metadatele de validare din fixturi sunt valori construite.

### `tests/test_distill.py` — 194 linii

Citit 1–194. Urmărite selecția simbolică pe TRAIN sintetic, bugetul, interacțiunile cu trei/patru factori și distilarea traiectoriilor de fază. Citire statică a stimulilor și aserțiunilor. Cerințe: R10, R15, R18–R19, R31. Apelanți: pytest / unittest. Dependențe: itertools, numpy, phonolab.ast, phonolab.distill, phonolab.features, phonolab.recognize, pytest, scipy.special. Funcții/clase (inclusiv locale): test_recovers_weak_three_way_interaction_by_finite_search(13–35), test_frozen_symbolic_student_serialization_and_native_inference(38–73), test_train_only_selection_control_and_budget(76–107), test_phase_trajectory_cross_resolution_distillation(110–139), test_discovers_weak_nonlinear_four_component_law_from_waveforms(142–194), example(18–22), example(49–55), data(120–127), examples(157–173). Constatări: —. Limită / verificare experimentală: Capacitatea de recuperare în zgomot din afara distribuției sintetice rămâne experimentală.

### `tests/test_end_to_end.py` — 517 linii

Citit 1–517. Urmărite grafurile Fourier/AST, gradientul, micro-loturile și echivalența antrenării grupate, checkpoint/reluare, precizie, reprezentare și cache. Funcțiile auxiliare sunt importate din test_research_audit.py, test_hardware_remediation.py și test_optimizer_audit.py. Cerințe: R10, R12, R15–R19, R31. Apelanți: pytest / unittest. Dependențe: json, numpy, phonolab.ast, phonolab.end_to_end, phonolab.features, pytest. Funcții/clase (inclusiv locale): one_torch_thread(15–19), specimens(22–48), formula(51–53), fit(56–61), test_joint_gradient_follows_exact_fourier_ast_and_shared_law(64–79), test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers(82–97), test_sampling_and_unsupported_ast_are_reported(100–110), test_direct_tapered_pcm_matches_each_causal_fourier_position(113–123), test_joint_cuda_matches_cpu_on_a_small_float64_fit(127–135), test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial(138–151), test_all_rows_are_visited_with_record_preserving_batches(154–177), test_checkpoint_resume_is_exact(180–193), test_checkpoints_written_before_new_options_existed_still_resume(196–212), test_optimizer_comparison_population_and_many_formulas(215–229), test_cubic_interpolation_is_exact_on_grid_and_c1_in_position(232–243), test_float32_precision_is_verified_against_float64(246–252), test_representation_report_detects_separation_and_speaker_leakage(255–264), test_spill_pool_streams_large_inputs_to_memory_mapped_rows(267–285), _prepared(288–296), _non_trivial_state(299–304), _objective_and_gradient(307–311), test_micro_batch_accumulation_is_exact_for_every_term_and_gradient(314–333), test_previous_per_micro_batch_averaging_is_detected_as_wrong(336–353), test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective(356–380), test_training_trajectory_does_not_depend_on_the_micro_batch_size(383–396), test_monitor_evaluation_is_exact_for_any_chunk_size(399–409), _group_formulas(416–419), _fit_many(422–427), test_group_fit_equals_separate_fits_and_shares_inputs(430–449), test_group_fit_without_cache_is_identical(452–461), test_group_fit_isolates_a_formula_outside_its_domain(464–474), test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair(477–501), test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume(504–517), shifted(369–377). Constatări: TS-05. Limită / verificare experimentală: Echivalența numerică pe Maxwell și costul memoriei mapate depind de implementarea backendului. Valorile extreme ale logiturilor la marginea măștii lipsesc (TS-05).

Completare pentru `bench/decision_audit.py:85,98–103` — TS-06, trei chei pierdute la exportul diagnosticelor de reprezentare. Pentru `phonolab/end_to_end.py:1919–1972` s-a verificat separat corespondența producător–consumator (TS-06).

## Documentația motorului anterior și interfețele verificate

Aceste documente descriu contracte ori rezultate istorice. Intervalele includ tabelele, limitările și exemplele shell. Operațiile din exemple au fost urmărite textual. Valorile de performanță și precizia raportată în alte revizii nu au fost reproduse.

| Cale | Interval | Contract, implementare și limită |
|---|---|---|
| docs/ETAPA-1.md | 1–130 | Gradient prin două treceri pe micro-loturi, monitor/EMA din lot întreg, OOM, comparații pe CPU. `end_to_end._Engine.batch_objective`. |
| docs/ETAPA-2.md | 1–166 | `fit_joint_many`, partajare RFFT, izolare per formulă, worst-pair, invarianță LOSO și starea Polyak. Vezi INT-03 și EN-09. |
| docs/ETAPA-3.md | 1–155 | CC 5.0, runtime/CuPy și imagini Torch, sloturi pinned, opțiuni legacy, doctor. Versiunea reală a driverului și capabilitățile hardware rămân experimentale. |
| docs/ETAPA-4.md | 1–162 | Ordinea lansărilor și a colectării, propagare excepții, reluare OOM, prefetch, sincronizare. Vezi EN-03 și limita simulatorului. |
| docs/ETAPA-5.md | 1–159 | Rotire modulo N, recurența ancorată, convoluție în frecvență a ferestrei, toleranță relativă și fallback; selectarea pe măsurătoare se judecă separat de identitatea algebrică. |
| docs/ETAPA-6.md | 1–157 | Fuziuni CPU ale deciziei, acumulării și gather, conservarea tipurilor și a zeroului semnat. CUDA personalizată este o etapă diferită. |
| docs/OPTIMIZARE.md | 1–108 | Graful RFFT, legea timp × frecvență complexă, parametri cu rang scăzut, obiectiv, ablație și distilare. Vezi `end_to_end`, `optimize`, `distill`, `experiments` și EN-11/14. |
| docs/REMEDIERE-2.1.md | 1–137 | Normalizare full scale, multilabel, checkpoint optimizator, echivalențe, Fourier de referință și export fix. Vezi EN-06/13. |
| docs/REMEDIERE-2.6.1.md | 1–161 | Subgradienți la egalitate, praguri de acceptare, separare perechi, păstrarea stării după verificare. Vezi INT-04 și AR-05. |

| `README.md` | 321 | 1–321 | Interfețe istorice și curente, protocoale declarate, instrucțiuni OS/CUDA, riscul contextului documentar depășit. |
| `docs/AUDIT.md` | 427 | 1–202, 202–309, 310–427 | Numere istorice și defecte declarate. Ele reprezintă afirmații ale autorului, fără reverificare experimentală la acest commit. |
| `docs/LIMITARI.md` | 154 | 1–39, 39–93, 94–154 | Suport fizic, praguri statistice, cerințe de hardware, etape și sursele independente. |
| `docs/MATEMATICA.md` | 141 | 1–81, 81–99, 100–141 | Transformate directe și incrementale, domeniul AST, optimizare și protocol de validare. |
| `docs/REMEDIERE-C.md` | 377 | 1–200, 201–377 | Cele șapte familii de obligații C și limitele lor istorice. |
| `docs/REMEDIERE-C2.md` | 369 | 1–190, 191–369 | Cele 12 obligații C2, reguli temporale, praguri și pseudo-replicare. |
| `docs/REMEDIERE-C3.md` | 329 | 1–176, 177–329 | Bootstrap pe clustere, eligibilitate și persistență, conservarea stărilor și export. |

### docs/REMEDIERE-2.6.2.md

410 linii inspectate, 1–410. Document istoric. §§0–4 descriu API-urile CuPy/PyTorch, evenimente, D2H pinned, sondă de precizie, conversie read-only și UTF-8. Trasee în `pipeline.py` (`event_done`, `async_download`, `StreamedRFFT`), `end_to_end.py` (`_RowStore`, `_precision_probe`, `_finish`), `cli.py` (`utf8_streams`, `main`), `doctor.py`. §§5–7 descriu limitele dispozitivului, cercetarea fără PCM, clasificarea erorilor, contoare dinamice și reluare (`research.py`, `state.py`, `failures.py`). Corecțiile de interfață sunt prezente. Limitări importante la excepție asincronă, probe pe mai mulți membri și validarea CUDA sunt EN-01, EN-03, EN-22 și EN-26. Timpii simulatorului și rapoartele arhivate sunt rezultate istorice. Comenzile PowerShell și niciun exemplu de antrenare nu au fost executate.

### docs/REMEDIERE-2.6.2-OPTIMIZATOR.md

392 linii inspectate, 1–392. Document istoric. §§0–5 disting familia afină/pătratică, diagnosticele de scor, calibrarea și conflictele între componentele obiectivului. §§6–10 specifică buget, poarta de epoci, sondă LR, platou, acoperire per formulă, checkpoint compatibil și raportare în timp real. §§11–13 conțin exemple CPU, limite de generalizare, lipsa măsurării pe M1000M și comenzi. Traseu în `optimize.resolve_decision`, `research._joint_models`, `end_to_end._plan/_probe_learning_rate/_train/_finish_evaluation`, `state.Journal`, `cli.main`. EN-10, EN-14–EN-25 și EN-27 explică diferențe între cerințe și căile executabile. Performanța pe date reale și curbele comparative cer validare experimentală. Stage 7 CUDA rămâne în afara etapelor aprobate.

## Trasee transversale D verificate static pentru revizia de referință

| Ipoteză | Traseu și punct de verificare | Delimitarea rezultatului |
|---|---|---|
| 1 | grammar.generate 288–297 / lazy_families 625–646 → cancellation.fit_coefficients 185–199 → grammar.evaluate 1047–1094 → stability 1195–1246 → cancellation.select 312–323 | Termenul de ordin 2 dispare chiar pentru centre cunoscute exact. Calibrarea la erori audio reale rămâne experimentală. |
| 2 | stage_d.cancellation 1706–1727 → cancellation.discover 219–242 → fit_lambda_se 121–133; în calea rară, stage_d 1304–1318,1347–1357 | Starea False supraviețuiește ca metadată în discovery; gardă explicită există pe calea rară. |
| 3 | stage_d._chain_search 1133–1166 / _lazy_search 1215–1246 → evaluate_all 1706–1725 → RelationLedger 2256–2263,2314–2339 | Ținta cererii este stabilă în plan, dar numărul noilor evaluări după restart poate depăși ținta. Eager identifică relațiile cunoscute la 1696–1703. |
| 4 | rare.contrast 135–186 → select_candidates 232–252 → stage_d 1394–1412,1541–1561 → write_report 2922–2923,2958–2961 | Cache-ul poate conține mai mult decât rare.json; fără checkpoint rezultatele omise nu sunt recuperabile din export. |
| 5 | cli 875–916,923–937 → collect_events 351–389,411–431 → events.segment_features 1685–1723 / group_candidates 978–1016 | După generare, indicatorii grupurilor deja examinate se pot refolosi. Creșterea explicită a bugetului generează și prefixul deja parcurs. |
| 6 | cli 922–934 → stage_d 2612–2655,2694–2705 → context.verify_provenance 644–706 | Cheia fiecărei măsurări se verifică separat. Recitirea aceleiași surse și a aceluiași interval nu stabilește compatibilitatea ferestrelor. |
| 7 | stage_d 1504–1525,1569–1577 → _rare_relations 1379–1396 → _lazy_search 1194–1216 / _chain_search 1088–1108 → grammar 435–459,613–643 | Un pool schimbat pentru aceeași etichetă păstrează vechii cursori. Verificarea numelui etichetei în registru funcționează, dar nu corectează ordinea nouă. |
| 8 | grammar.chain_relation 408–420 → cancellation.confirm 363–372 → stage_d 1792–1804 → grammar._evaluate_chain 487 | Scorul inițial folosește definiția completă. Reevaluarea pentru unitățile extreme este primul acces care cere câmpul pierdut. |
| 9 | events.EventCache 2066–2081 și context.MeasureCache 440–445,470–471 → provenance.check_producer 140–165 → cli 878–887,923–933 → stage_d 2391–2397,2614–2632 | O amprentă schimbată este refuzată indiferent de opțiune. Contorul global și politica diferită pentru C sunt probleme distincte de validitatea SHA. |
| 10 | stage_d.eventset_digest 1987–2007 → Checkpoint 2072–2088,2141–2147 → RelationLedger.history 2242–2254 → selection_history 1600–1641 | Funcționează traversarea reviziilor din același SQLite, dar nu și între doi identificatori de material care produc fișiere diferite. |

**Separarea statistică a selecției de grupuri.** `events.py:963–1016,1685–1723` ordonează fiecare segment după mărimea grupului, numărul cadrelor comune și ID-ul membrilor. Funcția primește cadrele segmentului și bugete, fără etichete și fără frecvențele altor segmente. `stage_d.py:411–429` compune apoi coloanele. Eligibilitatea, prioritățile, ajustarea λ și selecția standard citesc măștile discovery la 2468–2499, 2564–2584, 2590–2607, 2697–2729 și `cancellation.py:210–226`. Generarea acustică înaintea splitului, în sine, nu demonstrează selecție pe held-out. Catalogul de nume și tabelele descriptive la `stage_d.py:2477–2486,2659–2669` văd ambele părți. DSR-15 delimitează amestecul de diagnostice, DSR-23 duplicatele fizice și DSR-27 starea bugetară între corpusuri.

**Schimbarea datasetului și cache-ul.** `stage_d.py:325–348,375–385,458–532` și `cli.py:881–917` verifică digestul surselor selectate și al metadatelor segmentelor cu chei reproductibile. Schimbarea unei etichete ori a PCM în datasetul cerut invalidează în mod normal EventSet-ul. Cheile acustice pot refolosi aceeași măsurătoare pentru altă etichetă; metadatele sunt reconstruite la colectare. Fără argumentul dataset, CLI raportează explicit NOT_CHECKED. Digestul dataset sortează metadatele, astfel că permutarea numai a metadatelor complete în NPZ păstrează digestul de proveniență și cheile fiecărui segment, însă rupe asocierea cu rândul de valori (DSR-25). Noul digest al analizei schimbă checkpoint-ul numeric; acesta nu demonstrează integritatea asocierii.

**Acces la partiții.** Calea CLI `cli.py:879` apelează `context.load_context`. Aceasta încarcă datasetul și localizează înregistrările la `context.py:261,280–318`, înainte de filtrul TRAIN de la `stage_d.py:371–372`; `dataset.py:582–600` decodează PCM pentru identitate și grupare. Într-un corpus mixt, încărcătorul poate deci citi și verifica identitatea altor partiții. Nu am identificat în acest traseu o ajustare a coeficienților pe valorile acelor partiții. În acest audit s-a citit exclusiv sursa programului. Sunt necesare verificări ulterioare de I/O prin instrumentare separată de verificarea selecției statistice.

**Limitele verificării de integrare.** Rezultatele de mai sus provin din fluxul operațiilor, cardinalități și contraexemple matematice, fără execuții. Ratele efective de contaminare, efectele perechilor de segmente apropiate dar diferite, comportamentul exact al sistemului de fișiere la întreruperea alimentării și memoria disponibilă sub multiprocessing pe Windows rămân de măsurat. În CLI cu încărcătorul standard și fără duplicate cunoscute, splitul este determinist și disjunct după ID. Apelurile API cu alte ipoteze despre input au constatări delimitate explicit (DSR-32 și DSR-33).


#### Documente Markdown cu rezultate istorice

Aceste fișiere sunt instantanee versionate fără funcții sau clase. Liniile identice dintre ediții au fost verificate prin comparație textuală completă, cele schimbate au fost citite individual. Rezultatele arhivate documentează intenția autorilor și domeniul semnalelor folosite. Ele nu certifică performanța commitului auditat sau atingerea cerințelor. Experimentele și datele aferente nu au fost accesate în această verificare.

| Cale | Total | Inspectat | Rol și limite |
|---|---:|---|---|
| `docs/rezultate-2.1/etapa-B/exemplu-dataset-audit.md` | 34 | 1–34 | Formatul raportului de integritate a corpusului B, al neconcordanțelor și al provenienței. |
| `docs/rezultate-2.1/etapa-B/exemplu-speakers-report.md` | 16 | 1–16 | Formatul raportului B privind identitatea și acoperirea vorbitorilor. |
| `docs/rezultate-2.1/etapa-C/measure-audit.md` | 133 | 1–133 | Configurație, linii despre amplitudine, fază, derivată, reconstrucție și domeniul cazurilor sintetice. |
| `docs/rezultate-2.1/etapa-C2/measure-audit.md` | 133 | 1–133 | Comparație integrală cu documentul C, inclusiv diferențele de configurație, metrici și timpi. |
| `docs/rezultate-2.1/etapa-C2/surface-audit.md` | 217 | 1–217 | Energie Parseval și fizică, forme spectrale, derivate, structuri și limite pe semnale sintetice. |
| `docs/rezultate-2.1/etapa-C3/measure-audit.md` | 133 | 1–133 | Comparație integrală cu documentul C și consemnarea valorilor specifice generației C3. |
| `docs/rezultate-2.1/etapa-C3/surface-audit.md` | 231 | 1–231 | Comparație integrală cu C2, extinsă cu persistența și continuitatea traiectoriilor, inclusiv chirpuri care se intersectează. |
| `docs/rezultate-2.1/etapa-D5/measure-audit/measure-audit.md` | 133 | 1–133 | Comparație integrală cu documentul C, inclusiv limitele noi aplicate cazului cu salt de fază. |
| `docs/rezultate-2.1/etapa-D5/surface-audit/surface-audit.md` | 233 | 1–233 | Comparație integrală cu C3, inclusiv diferența dintre estimarea locală, derivata analitică și selectarea punctelor de FM. |
| `docs/rezultate-2.1/joint-benchmark/summary.md` | 19 | 1–19 | Structura rezumatului istoric pentru combinațiile de parametri și costul de calcul. |

La `phonolab/contrasts.py`, comparația explicită a cazurilor degenerative între `contrasts` și `_common_pair_tests` a identificat ST-27. Urmărirea câmpurilor `path_acoustics` din `stage_d.py` în `contrasts.paths` a identificat ST-28.

**phonolab/trajectory.py** · citit 1–1225/1225. Citite 1–440, 441–872, 873–1225. Familii de covarianțe, `_design`, jackknife, `gls_fits/gls/derivatives`, Bartlett, localizarea evenimentelor, `measurable_segments`, `component_dynamics`, `pair_series`, fază și exportul relațiilor. Folosește NumPy/SciPy și formule/constante din measurement/events. Apeluri din events, resolution_study și uncertainty în lanțul stage_d. R2/3/4/8/9/11/26. AC-11/25–32. Calibrarea puterii și distribuției după selecția gradului și segmentului cere experiment.

**phonolab/uncertainty.py** · citit 1–347/347. Citite 1–184, 185–347. `family/status_of/justification/inventory`, generarea semnalului, stabilitatea realizărilor, verdictele χ², sumarizare și `perturbation_sensitivity`. stage_d→uncertainty→events/grammar/measurement/surfaces/phase_audit/trajectory/SciPy. R8/11/19/26/27. AC-33/34. Realizările independente cu zgomot aditiv măsoară o distribuție condiționată pe componentă detectată; generalizarea la vorbire și acoperirea reală cer experiment.

**phonolab/measure_run.py** · citit 1–392/392. Citite 1–197, 198–392. `MeasureResumeError`, encode/decode, compact/regenerate, pack/unpack, SQLite, metadate/hash, verificarea configurației, `measure_dataset`, `partition_integrity`, `stored_metadata/load_measurement/stored_config`. CLI `measure`→dataset/fourier/measurement/tracking. R7/15/16/17/31. AC-35–37. Persistența și redeschiderea SQLite pe Windows/Linux, egalitatea bit cu bit și întreruperile la scriere cer experiment.

**phonolab/resolution_study.py** · citit 1–265/265. Citite 1–125, 126–265. `_correlation`, `n_eff_span`, `minimum_span`, `analytic_limits`, `_burst`, `empirical_coverage`, `_run_comparison`, `coverage_by_duration`. stage_d→resolution_study→trajectory/measurement/events. R2/8/11/19/27. AC-33. Informația minimă raportată este o limită a modelului GLS implementat; sensibilitatea datelor reale și interpolarea pe durate trebuie măsurate.

**phonolab/surface_audit.py** · citit 1–407/407. Citite 1–210, 211–407. `family_energy/shape/temporal/surface/structures/limits`, _row/_get, adevăr temporal, run/markdown/write_audit. CLI/bench→surface_audit→surfaces/measurement. R5/6/8/11/19. AC-38. Toate semnalele și pragurile au fost citite ca definiții ale controalelor. Nicio măsurare nu a fost executată.

**phonolab/measure_audit.py** · citit 1–811/811. Citite 1–405, 406–811, inclusiv 1–102 și 700–811 reverificate separat. `_time/_interior/_clean/_stats/_best_track/_margin`, toate cele 16 familii case_*, streamingul cu istorii complete/limitate, cazurile Parseval, fază, armonice, zgomot și regiuni, `run_audit/checks/markdown/write_audit`. CLI/bench→measure_audit→measurement/tracking/causal/surfaces/fourier și SciPy. R2/3/6–9/11/17/19/29/30. AC-38/39. Aceste verificări definesc comparațiile numerice; rezultatele lor nu s-au validat prin execuție.

Legături suplimentare din verificarea cap-coadă a motorului istoric. `phonolab/research.py` implementează apelurile și verdictul din EN-15, EN-17, EN-18, EN-26 și EN-31–EN-34. `phonolab/end_to_end.py` conține suplimentar EN-28 și ramura întreruptă din EN-32. `phonolab/recognize.py` și `phonolab/cli.py` sunt implicate în EN-29–EN-30. În `phonolab/end_to_end.py:46–48,1173–1179` motorul comun importă și apelează același `_targets` din `optimize.py`. Prin urmare limitarea CLI cu o singură țintă EN-12 se extinde și asupra modului comun. Simbolul complet pentru bucla de rezultate din EN-17 este `Experiment._evaluate_joint_group`, definit în `research.py:756`. Contabilitatea lotului este de 25 de module Python cu 14.011 linii și două documente istorice cu 802 linii. Inventarul întregului proiect trebuie numărat prin reuniunea căilor, deoarece modulele sunt menționate și în alte trasee.

## Anexă de apeluri pentru cele 62 de module Python

Index invers al definițiilor la commitul de referință. Intrări de text: 62 module ale pachetului, 36 fișiere din `tests/` și 7 din `bench/`. CLI-ul este inclus în pachet. Punctul extern de intrare `pyproject.toml:15–16` pornește `phonolab.cli:main`. `phonolab/__main__.py:1–3` îl importă și îl apelează pentru `python -m phonolab`. Argumentul `command` selectează ramura în `cli.main:630–951`. Scripturile de documentare și proiectele consumatorilor externi sunt în afara acestui index.

În fiecare rând, `A` marchează o expresie de apel cu țintă rezolvată prin definiție, alias de import, constructor ori tip declarat. `C` indică un callback verificat și la consumator. În D, `stage_d.py:742,1669,1719` aleg funcția, iar `:698,701,708` o aplică în proces sau serial. `I` indică import nominal. `R` indică o referință ca valoare (poate fi argument callback, decorator, asignare, element de tabel sau verificare de tip). `P` marchează constructorul explicit, `__post_init__` de dataclass, accesul la o proprietate ori protocolul `with` pentru un receptor determinat. Exemplul `t/test_x:test_y:41,50` înseamnă `tests/test_x.py`, funcția `test_y`, liniile 41 și 50. `p/` înseamnă `phonolab/`, `b/` înseamnă `bench/`. `:module` înseamnă corpul fișierului. Un apel poate fi condițional sau prezent doar într-o probă. `—` înseamnă fără referințe rezolvate în acest perimetru.

Sunt incluse funcțiile imbricate și metodele definite în sursă. Transferurile între procese, recipiente cu funcții, fixturile și monkeypatch, metodele cu receptor fără tip, colecțiile eterogene, instanțele primite din biblioteci și dispatch-ul implicit prin operatori necesită urmărire separată. Un apel nerezolvat nu dovedește cod mort. Coincidența numelui metodei nu justifică atribuirea unui apel unei anumite clase. Secțiunea de după tabele păstrează asemenea situri fără atribuire.

### Apelanți — `phonolab/__init__.py`

Fișier fără definiții proprii de clase sau funcții.

### Apelanți — `phonolab/__main__.py`

Fișier fără definiții proprii de clase sau funcții.

### Apelanți — `phonolab/ast.py`

- `FormulaError@19` — A `p/ast:Node.__post_init__:33,37 p/ast:Node.from_dict:76 p/ast:Spec.__post_init__:134,136 p/ast:_apply:460 p/ast:_index:183 p/ast:_require:189 p/ast:_tangent:647,742 p/ast:constant:102,106,108 p/ast:evaluate:480,488,497,502,504,556,560 p/ast:evaluate_many:805,814 p/ast:evaluate_many.execute:848,855 p/ast:infer.inspect:330 p/ast:leaf:96 p/ast:operation_spec:195,197,209,239,254 p/ast:operator_descriptor:167,170,176 p/ast:parameter:114 p/ast:value_and_grad:628 p/distill:DistillationResult.predict_logits:104,107 p/distill:distill_teacher:335 p/end_to_end:_Member.__init__:1032 p/end_to_end:_finish_evaluation:3133 p/end_to_end:_initialize_member:2239 p/end_to_end:_train:2644 p/optimize:Evolution.propose:984 p/optimize:_matrix:185,191 p/recognize:DecisionRule.predict_scores:140 p/research:Experiment.output:294 p/simplify:simplify:157 t/test_research_audit:test_record_failure_separates_defects_from_rejections:267` · R `p/ast:evaluate_many:791,808 p/ast:evaluate_many.execute:846 p/ast:evaluate_many.visit:784 p/distill:DistillationResult.predict_logits:100 p/distill:distill_teacher:336,343,392 p/end_to_end:_prepare:2162 p/end_to_end:_train:2581 p/end_to_end:fit_joint_many:2148 p/enumerate:FormulaSpace._add:164 p/enumerate:FormulaSpace.rank:207 p/optimize:Evolution.propose:979 p/optimize:fit_formula_parameters:1094 p/optimize:fit_formula_parameters.value_at:1109 p/recognize:RecognizerModel.predict_scores.score_rows:372 p/research:Experiment._evaluate_many:281 p/research:Experiment.evaluate_group:664 p/research:discover:1236 p/simplify:fingerprint:179 p/tuning:tune_pipeline.measure:49 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:108 t/test_research_audit:test_record_failure_separates_defects_from_rejections:274 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:162 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:137 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:36,38,40,42,44,46` · I `p/distill:module:11 p/end_to_end:module:46 p/enumerate:module:16 p/optimize:module:12 p/optimize:Evolution.propose:924 p/recognize:module:14 p/research:module:16 p/simplify:module:31 p/tuning:module:7 t/test_end_to_end:module:6 t/test_research_audit:module:31 t/test_symbolic:module:4`
- `Node@24` — A `b/optimizer_benchmark:module:67 p/ast:constant:109 p/ast:leaf:97 p/ast:parameter:115 p/distill:_projection:51 p/doctor:_joint:192 p/enumerate:FormulaSpace._unrank_group:194,200 p/experiments:extract_student.scalar_proposals:176,180,182 p/optimize:Evolution.propose.generate:938 p/optimize:Evolution.propose.mutate:951,956 p/optimize:_canonical:871 p/simplify:_algebraic_step:118,120,124,126 p/simplify:_exact_step:76,80,106,108 p/simplify:_rewrite:132 p/tuning:tune_pipeline:29,30 t/test_distill:test_phase_trajectory_cross_resolution_distillation:113,114 t/test_end_to_end:_group_formulas:418,419 t/test_end_to_end:formula:53 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:466 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:218 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:107 t/test_export:_model:33,37 t/test_export:test_aligned_causal_terms_survive_export:226 t/test_export:test_fixed_point_certification_and_integer_evaluation:134 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:170 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:306 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:355 t/test_export:test_native_projection_of_multiple_scalar_terms:322 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274 t/test_gradient_audit:formula:52 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:115 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:91 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:78 t/test_simplify:n:11 t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:60,65 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:10,11,12,24,25,27 t/test_symbolic:test_forward_mode_matches_finite_differences:108,109,110,111,112 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:147,148,149,150 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:135 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:37,39,43,47,48 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:183,185,186,188 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:82,83` · R `p/ast:Node.__eq__:51 p/ast:Node.__post_init__:32 p/enumerate:FormulaSpace.__init__:105 p/export:_CCompiler.__init__:263` · I `b/optimizer_benchmark:module:26 p/distill:module:11 p/doctor:_joint:188 p/end_to_end:module:46 p/enumerate:module:16 p/experiments:module:10 p/export:module:18 p/jointbench:run:183 p/optimize:Evolution.from_dict:996 p/optimize:Evolution.propose:924 p/optimize:_canonical:864 p/recognize:module:14 p/research:module:16 p/simplify:module:31 p/tuning:module:7 t/test_distill:module:7 t/test_end_to_end:module:6 t/test_export:module:13 t/test_gradient_audit:module:6 t/test_optimize:module:6 t/test_research_audit:module:26 t/test_simplify:module:3 t/test_symbolic:module:4`
- `Node.__post_init__@30` — P `b/optimizer_benchmark:module:67 p/ast:constant:109 p/ast:leaf:97 p/ast:parameter:115 p/distill:_projection:51 p/doctor:_joint:192 p/enumerate:FormulaSpace._unrank_group:194,200 p/experiments:extract_student.scalar_proposals:176,180,182 p/optimize:Evolution.propose.generate:938 p/optimize:Evolution.propose.mutate:951,956 p/optimize:_canonical:871 p/simplify:_algebraic_step:118,120,124,126 p/simplify:_exact_step:76,80,106,108 p/simplify:_rewrite:132 p/tuning:tune_pipeline:29,30 t/test_distill:test_phase_trajectory_cross_resolution_distillation:113,114 t/test_end_to_end:_group_formulas:418,419 t/test_end_to_end:formula:53 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:466 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:218 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:107 t/test_export:_model:33,37 t/test_export:test_aligned_causal_terms_survive_export:226 t/test_export:test_fixed_point_certification_and_integer_evaluation:134 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:170 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:306 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:355 t/test_export:test_native_projection_of_multiple_scalar_terms:322 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274 t/test_gradient_audit:formula:52 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:115 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:91 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:78 t/test_simplify:n:11 t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:60,65 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:10,11,12,24,25,27 t/test_symbolic:test_forward_mode_matches_finite_differences:108,109,110,111,112 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:147,148,149,150 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:135 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:37,39,43,47,48 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:183,185,186,188 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:82,83`
- `Node._identity@40` — A `p/ast:Node.__eq__:51 p/ast:Node.__post_init__:38`
- `Node.__eq__@50` — —
- `Node.__hash__@53` — —
- `Node.to_dict@56` — A `p/recognize:RecognizerModel.to_dict:297 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:16`
- `Node.from_dict@72` — A `p/ast:Node.from_dict:78 p/distill:DistillationResult.from_dict:149 p/jointbench:run:206,213 p/optimize:Evolution.from_dict:1002,1003 p/recognize:RecognizerModel.from_dict:286 p/research:_inherit.converted:1018 p/research:_replay.structures:1090 p/research:_replay_rows:1112 p/research:discover:1175,1176 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:16`
- `Node.inputs@80` — A `p/ast:evaluate:486 p/ast:value_and_grad:585 p/recognize:RecognizerModel.__post_init__:243 t/test_distill:test_phase_trajectory_cross_resolution_distillation:135 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:18`
- `Node.__str__@85` — —
- `leaf@94` — A `b/optimizer_benchmark:module:67 p/config:ResearchConfig.domain_inputs:200 p/distill:distill_teacher:287 p/doctor:_joint:192 p/experiments:extract_student.scalar_proposals:174 p/optimize:Evolution.propose:926 p/tuning:tune_pipeline:29 t/test_distill:test_phase_trajectory_cross_resolution_distillation:112 t/test_end_to_end:_group_formulas:418,419 t/test_end_to_end:formula:53 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:466 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:218 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:107 t/test_export:_model:33,37 t/test_export:test_aligned_causal_terms_survive_export:226 t/test_export:test_fixed_point_certification_and_integer_evaluation:134 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:170 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:306 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:355 t/test_export:test_native_projection_of_multiple_scalar_terms:322 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274 t/test_gradient_audit:formula:52 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:95 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:115 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:91 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:78 t/test_simplify:module:15,16,17,18,19,20,21,22,23,24,25 t/test_simplify:test_algebraic_rules_are_reported_but_not_exact:35,38 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:57 t/test_simplify:test_fingerprint_separates_different_formulas_and_matches_equivalent_ones:49,50,51 t/test_simplify:test_non_identities_are_not_rewritten_and_are_detected:43,45 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:9 t/test_symbolic:test_forward_mode_matches_finite_differences:106 t/test_symbolic:test_implicit_many_component_search:97 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:128 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:35,47 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:171` · R `t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:53 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:144 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:71` · I `b/optimizer_benchmark:module:26 p/config:module:8 p/distill:module:11 p/doctor:_joint:188 p/experiments:module:10 p/optimize:Evolution.propose:924 p/tuning:module:7 t/test_distill:module:7 t/test_end_to_end:module:6 t/test_export:module:13 t/test_gradient_audit:module:6 t/test_optimize:module:6 t/test_research_audit:module:26 t/test_simplify:module:3 t/test_symbolic:module:4`
- `constant@100` — A `p/ast:evaluate.walk:523 p/ast:infer.inspect:313 p/config:ResearchConfig.domain_inputs:201 p/tuning:tune_pipeline:30 t/test_distill:test_train_only_selection_control_and_budget:97 t/test_export:test_fixed_point_certification_and_integer_evaluation:134 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:170 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:355 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274 t/test_symbolic:test_forward_mode_matches_finite_differences:109 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:161 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:37,49 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:72` · I `p/config:module:8 p/tuning:module:7 t/test_distill:module:7 t/test_export:module:13 t/test_symbolic:module:4`
- `parameter@112` — A `p/ast:evaluate.walk:519 p/ast:infer.inspect:309 p/config:ResearchConfig.domain_inputs:202 p/doctor:_joint:192 t/test_end_to_end:formula:53 t/test_export:_model:33 t/test_gradient_audit:formula:52 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:115 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:91 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:78 t/test_symbolic:test_forward_mode_matches_finite_differences:107` · I `p/config:module:8 p/doctor:_joint:188 t/test_end_to_end:module:6 t/test_export:module:13 t/test_gradient_audit:module:6 t/test_optimize:module:6 t/test_research_audit:module:26 t/test_symbolic:module:4`
- `Spec@119` — A `b/decision_audit:audit:71 b/objective_audit:main:64 b/optimizer_benchmark:run:89 p/ast:evaluate.walk:515,529 p/ast:infer:342 p/ast:infer.inspect:311,315 p/ast:operation_spec:274 p/ast:value_and_grad.walk:595,600 p/doctor:_joint:196 p/end_to_end:_torch_evaluate.evaluate:485 p/enumerate:FormulaSpace.__init__:100 p/enumerate:FormulaSpace._add:162 p/enumerate:FormulaSpace._rank_group:217 p/features:FeatureSpec.type_spec:96 p/jointbench:run:187 p/tuning:tune_pipeline:28 t/test_distill:test_phase_trajectory_cross_resolution_distillation:116,117 t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:16 t/test_distill:test_train_only_selection_control_and_budget:78 t/test_end_to_end:_fit_many:425 t/test_end_to_end:_prepared:293 t/test_end_to_end:fit:59 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:96 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:220 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:109 t/test_gradient_audit:module:55 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:97 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:118 t/test_research_audit:_spectral_only:55 t/test_research_audit:test_feature_methods_have_one_return_shape_each:142 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:116 t/test_simplify:module:7 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:56 t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:54 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:15 t/test_symbolic:test_forward_mode_matches_finite_differences:113 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:145 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:129 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:41,43,45,47,48 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:175 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:73` · I `b/decision_audit:module:30 b/objective_audit:module:20 b/optimizer_benchmark:module:26 p/distill:module:11 p/doctor:_joint:188 p/end_to_end:module:46 p/enumerate:module:16 p/features:module:10 p/jointbench:run:183 p/simplify:module:31 p/tuning:module:7 t/test_distill:module:7 t/test_end_to_end:module:6 t/test_gradient_audit:module:6 t/test_optimize:module:6 t/test_research_audit:module:26 t/test_simplify:module:3 t/test_symbolic:module:4`
- `Spec.__post_init__@128` — P `b/decision_audit:audit:71 b/objective_audit:main:64 b/optimizer_benchmark:run:89 p/ast:evaluate.walk:515,529 p/ast:infer:342 p/ast:infer.inspect:311,315 p/ast:operation_spec:274 p/ast:value_and_grad.walk:595,600 p/doctor:_joint:196 p/end_to_end:_torch_evaluate.evaluate:485 p/enumerate:FormulaSpace.__init__:100 p/enumerate:FormulaSpace._add:162 p/enumerate:FormulaSpace._rank_group:217 p/features:FeatureSpec.type_spec:96 p/jointbench:run:187 p/tuning:tune_pipeline:28 t/test_distill:test_phase_trajectory_cross_resolution_distillation:116,117 t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:16 t/test_distill:test_train_only_selection_control_and_budget:78 t/test_end_to_end:_fit_many:425 t/test_end_to_end:_prepared:293 t/test_end_to_end:fit:59 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:96 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:220 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:109 t/test_gradient_audit:module:55 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:97 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:118 t/test_research_audit:_spectral_only:55 t/test_research_audit:test_feature_methods_have_one_return_shape_each:142 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:116 t/test_simplify:module:7 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:56 t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:54 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:15 t/test_symbolic:test_forward_mode_matches_finite_differences:113 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:145 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:129 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:41,43,45,47,48 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:175 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:73`
- `operator_descriptor@161` — R `p/enumerate:FormulaSpace.__init__:88` · I `p/enumerate:module:16`
- `_index@180` — A `p/ast:_apply:386,389,391,415,417 p/ast:_tangent:682 p/ast:operation_spec:213,232`
- `_require@187` — A `p/ast:evaluate:492 p/ast:evaluate.walk:512,516,520,527,528,544 p/ast:infer:339,340,341 p/ast:infer.inspect:302,304,310,320,321,331 p/ast:operation_spec:201,211,218,227,241,245,249,250,258,259,263,266 p/ast:value_and_grad:629`
- `operation_spec@192` — A `p/ast:evaluate.walk:537 p/ast:evaluate_many.visit:777 p/ast:infer.inspect:319 p/ast:value_and_grad.walk:606 p/end_to_end:_torch_evaluate.evaluate:489 p/enumerate:FormulaSpace._add:162 p/enumerate:FormulaSpace._rank_group:217` · I `p/end_to_end:module:46 p/enumerate:module:16`
- `infer@285` — A `p/ast:evaluate_many.visit:780 p/distill:distill_teacher:333 p/end_to_end:_Member.__init__:1030 p/enumerate:FormulaSpace.__init__:109 p/export:_CCompiler.kind:272 p/optimize:Evolution.propose:978 p/recognize:RecognizerModel.__post_init__:276 p/recognize:StreamingRecognizer._operation_budget:505 p/research:Experiment.evaluate_group:611 p/simplify:_Typer.kind:47 p/simplify:simplify:148,155 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:19,24,26 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:37,41,43,45,47,48 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:81` · I `p/distill:module:11 p/end_to_end:module:46 p/enumerate:module:16 p/export:module:18 p/optimize:Evolution.propose:924 p/recognize:module:14 p/research:module:16 p/simplify:module:31 t/test_symbolic:module:4`
- `infer.inspect@298` — A `p/ast:infer:336` · R `p/ast:infer.inspect:318`
- `_broadcast_logical@345` — A `p/ast:_apply:360 p/ast:_tangent:692,693`
- `_apply@355` — A `p/ast:_tangent:650,729,731 p/ast:evaluate.walk:538 p/ast:evaluate_many.kernel:823,830 p/ast:infer.inspect:326 p/end_to_end:_torch_evaluate.evaluate:490 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks.memory_limited:158` · R `t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:151` · I `p/end_to_end:module:46`
- `evaluate@463` — A `b/optimizer_benchmark:features:72 p/ast:evaluate_many:799 p/ast:value_and_grad:581 p/jointbench:score:99 p/optimize:fit_formula_parameters:1052,1128 p/optimize:fit_formula_parameters.value_at:1107 p/recognize:RecognizerModel.score_inputs:397 p/research:Experiment.output:289 p/simplify:fingerprint:178 p/simplify:verify_equivalence:205,206 t/test_distill:test_phase_trajectory_cross_resolution_distillation:136,137 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:95 t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:61,65 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:21,29 t/test_symbolic:test_forward_mode_matches_finite_differences:117,120,121 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:166 t/test_symbolic:test_literal_dynamic_domains_budgets_and_future:39 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:184,185,186,188` · I `b/optimizer_benchmark:module:26 p/jointbench:score:96 p/recognize:module:14 p/research:module:16 p/simplify:module:31 t/test_distill:module:7 t/test_end_to_end:module:6 t/test_symbolic:module:4`
- `evaluate.walk@508` — A `p/ast:evaluate:554 p/ast:evaluate.walk:535`
- `value_and_grad@564` — A `p/optimize:fit_formula_parameters:1093 p/optimize:fit_formula_parameters.value_at:1105 t/test_symbolic:test_forward_mode_matches_finite_differences:116` · I `t/test_symbolic:module:4`
- `value_and_grad.walk@590` — A `p/ast:value_and_grad:619 p/ast:value_and_grad.walk:604`
- `_tangent@633` — A `p/ast:value_and_grad.walk:609`
- `evaluate_many@745` — A `p/distill:DistillationResult.predict_logits:98 p/distill:distill_teacher:340 p/research:Experiment._evaluate_many:274,280,285 p/tuning:tune_pipeline.measure:47 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:161` · I `p/distill:module:11 p/research:module:16 p/tuning:module:7`
- `evaluate_many.visit@769` — A `p/ast:evaluate_many:790 p/ast:evaluate_many.visit:776`
- `evaluate_many.kernel@819` — A `p/ast:evaluate_many.execute:842`
- `evaluate_many.execute@840` — A `p/ast:evaluate_many:884 p/ast:evaluate_many.execute:861,862`

### Apelanți — `phonolab/audio_fingerprint.py`

- `fingerprint@46` — A `p/dataset_audit:_quality:73` · I `p/dataset_audit:module:41`
- `frames_for@70` — A `p/dataset_audit:audit_dataset:239` · I `p/dataset_audit:module:41`
- `_popcount@75` — A `p/audio_fingerprint:FingerprintIndex._verify:178`
- `FingerprintSet@84` — I `p/dataset_audit:module:41`
- `FingerprintSet.build@92` — A `p/dataset_audit:audit_dataset:237`
- `FingerprintSet.record@99` — A `p/audio_fingerprint:FingerprintIndex._verify:169`
- `FingerprintSet.__len__@103` — —
- `FingerprintSet.save@106` — A `p/dataset_audit:audit_dataset:238`
- `FingerprintSet.load@110` — A `p/dataset_audit:_load_previous:145`
- `FingerprintSet.verifiable@114` — —
- `FingerprintIndex@124` — A `p/dataset_audit:_content_leakage:388 p/dataset_audit:_previous_use:424` · I `p/dataset_audit:module:41`
- `FingerprintIndex.__init__@127` — P `p/dataset_audit:_content_leakage:388 p/dataset_audit:_previous_use:424`
- `FingerprintIndex.matches@135` — A `p/dataset_audit:_content_leakage:393`
- `FingerprintIndex._verify@168` — A `p/audio_fingerprint:FingerprintIndex.matches:161`

### Apelanți — `phonolab/augment.py`

- `Augmentation@50` — A `p/augment:plan_augmentations:306`
- `Augmentation.audio_records@60` — P `p/augment:Augmentation.labels:67 p/augment:Augmentation.metadata:162 p/augment:Augmentation.origin_ids:95 p/augment:Augmentation.source_aliases:91 p/augment:Augmentation.sources:87 p/augment:Augmentation.speakers:79`
- `Augmentation.labels@64` — P `p/augment:Augmentation.background:132 p/augment:Augmentation.phoneme:71`
- `Augmentation.phoneme@70` — —
- `Augmentation.speaker@74` — —
- `Augmentation.speakers@78` — —
- `Augmentation.source@82` — —
- `Augmentation.sources@86` — —
- `Augmentation.source_aliases@90` — —
- `Augmentation.origin_ids@94` — P `p/augment:Augmentation.metadata:162`
- `Augmentation.group@98` — —
- `Augmentation.condition@102` — —
- `Augmentation.emotion@111` — —
- `Augmentation.split@115` — —
- `Augmentation.synthetic@119` — —
- `Augmentation.origin@123` — —
- `Augmentation.origin_evidence@127` — —
- `Augmentation.background@131` — P `p/augment:Augmentation.metadata:163`
- `Augmentation.provider@135` — —
- `Augmentation.language@139` — —
- `Augmentation.sample_rate@143` — —
- `Augmentation.file_hash@147` — —
- `Augmentation.pcm_hash@151` — —
- `Augmentation.source_client_id@156` — —
- `Augmentation.metadata@160` — —
- `Augmentation.load@165` — —
- `_expansions@169` — A `p/augment:plan_augmentations:278`
- `_validate_recipe@194` — A `p/augment:_expansions:190`
- `_json_digest@214` — A `p/augment:plan_augmentations:299,304`
- `_Partners@220` — A `p/augment:plan_augmentations:297`
- `_Partners.__init__@225` — P `p/augment:plan_augmentations:297`
- `_Partners._key@235` — A `p/augment:_Partners.__init__:231 p/augment:_Partners.select:245`
- `_Partners.select@239` — —
- `plan_augmentations@264` — A `p/augment:generate_augmentations:316 p/research:_records:101,105 t/test_dataset:test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings:259 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:304 t/test_dataset:test_duration_and_pitch_perturbations_are_independent:206 t/test_dataset:test_variants_keep_sources_and_realize_known_perturbations:165,166,167` · I `p/research:module:19 t/test_dataset:module:13`
- `generate_augmentations@312` — —
- `read_example@320` — —
- `_rms@324` — A `p/augment:_mix:399 p/augment:_noise:354,357 p/augment:_render:461`
- `_db@329` — A `p/augment:_mix:400 p/augment:_noise:359,360 p/augment:_render:414`
- `_channels@333` — A `p/augment:_mix:395 p/augment:_noise:343`
- `_noise@340` — A `p/augment:_render:416`
- `_stretch@363` — A `p/augment:_render:440,443`
- `_mix@391` — A `p/augment:_render:445`
- `_render@406` — A `p/augment:Augmentation.load:166`

### Apelanți — `phonolab/benchcorpus.py`

- `CorpusSpec@27` — A `p/benchcorpus:generate:128 p/benchcorpus:write_dataset:176 t/test_integrity:test_new_class_extends_the_vocabulary_without_code_changes:77,79 t/test_integrity:test_overlapping_phonemes_are_two_labels_not_a_combined_class:63` · I `t/test_integrity:module:11`
- `CorpusSpec.__post_init__@42` — P `p/benchcorpus:generate:128 p/benchcorpus:write_dataset:176 t/test_integrity:test_new_class_extends_the_vocabulary_without_code_changes:77,79 t/test_integrity:test_overlapping_phonemes_are_two_labels_not_a_combined_class:63`
- `Utterance@52` — A `p/benchcorpus:generate:152,163`
- `_envelopes@63` — A `p/benchcorpus:generate:131`
- `_amplitude@82` — A `p/benchcorpus:_voice:96,106`
- `_voice@88` — A `p/benchcorpus:generate:150,157,159`
- `_apply_condition@113` — A `p/benchcorpus:generate:151`
- `generate@126` — A `p/benchcorpus:write_dataset:177`
- `write_dataset@172` — A `t/test_integrity:test_new_class_extends_the_vocabulary_without_code_changes:77,79 t/test_integrity:test_overlapping_phonemes_are_two_labels_not_a_combined_class:65` · I `t/test_integrity:module:11`

### Apelanți — `phonolab/cancellation.py`

- `split_units@44` — A `p/stage_d:analyze:2469 p/stage_d:cancellation:1663 p/stage_d_audit:_confirmed:208 p/stage_d_audit:d2_checks:269 p/stage_d_audit:run_audit:129,143 t/test_stage_d:test_held_out_units_never_influence_discovery:243,245 t/test_stage_d:test_known_cancellation_relations_are_recovered_on_held_out_units:203 t/test_stage_d:test_power_relation_exponent_is_estimated_on_discovery_units:219 t/test_stage_d2:_logratio_search:46 t/test_stage_d2:test_no_demonstrable_invariant_gives_no_confirmed_relation:299 t/test_stage_d2:test_property_specific_to_a_single_rare_class_is_kept:241 t/test_stage_d2:test_selection_never_looks_at_held_out_values:397 t/test_stage_d2:test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation:192 t/test_stage_d3:test_a_failed_input_is_never_dropped_to_let_a_relation_pass:118 t/test_stage_d3:test_every_family_keeps_a_floor_of_the_budget:306 t/test_stage_d3:test_residual_inflation_is_not_a_discovery_candidate:138 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:416 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:391 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:410` · I `p/stage_d:module:49 p/stage_d_audit:module:18 t/test_stage_d:module:10 t/test_stage_d2:module:15 t/test_stage_d3:module:10 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:413 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:387 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:406`
- `evaluate@57` — A `p/cancellation:discover:222 t/test_stage_d:test_relations_respect_units_and_missing_states:265 t/test_stage_d2:test_grammar_respects_units_scales_and_has_no_fixed_span:349 t/test_stage_d2:test_relation_distinctive_only_through_an_extreme_value_is_flagged:261 t/test_stage_d2:test_reliability_marks_relations_drowned_in_measurement_noise:369` · I `t/test_stage_d:module:10 t/test_stage_d2:module:15`
- `cancelled_inputs@73` — A `p/cancellation:confirm:365 p/cancellation:discover:246`
- `_unit_effects@85` — A `p/cancellation:fit_lambda_se:121,122 p/stage_d:_effects_chunk:1007 p/stage_d:cancellation:1799` · I `p/stage_d:module:49`
- `fit_lambda@101` — A `p/stage_d_audit:d2_checks:270 p/stage_d_audit:run_audit:144 t/test_stage_d:test_power_relation_exponent_is_estimated_on_discovery_units:220 t/test_stage_d2:test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation:193` · I `p/stage_d_audit:module:18 t/test_stage_d:module:10 t/test_stage_d2:module:15`
- `fit_lambda_se@107` — A `p/cancellation:fit_coefficients:189 p/cancellation:fit_lambda:104`
- `median_se@136` — A `p/cancellation:fit_coefficients:197`
- `_shares@160` — A `p/cancellation:_both:180,181`
- `rank_normal@166` — A `p/cancellation:_both:181 p/stage_d:_decompose_chunk:619 t/test_stage_d:test_outlier_driven_relation_is_not_a_candidate:433` · I `p/stage_d:module:49 t/test_stage_d:test_outlier_driven_relation_is_not_a_candidate:413`
- `_both@177` — A `p/cancellation:discover:245,247`
- `fit_coefficients@185` — A `p/cancellation:discover:220 p/stage_d:_rare_coefficients:1313` · I `p/stage_d:_rare_coefficients:1309`
- `discover@202` — A `p/cancellation:search:332 p/stage_d:_discover_chunk:996 p/stage_d_audit:run_audit:152 t/test_stage_d:test_constant_formula_is_never_a_result:232,236 t/test_stage_d:test_held_out_units_never_influence_discovery:246,249 t/test_stage_d:test_outlier_driven_relation_is_not_a_candidate:429 t/test_stage_d:test_power_relation_exponent_is_estimated_on_discovery_units:222 t/test_stage_d2:test_only_a_combination_of_two_properties_is_distinctive:208 t/test_stage_d2:test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation:194 t/test_stage_d3:test_a_failed_input_is_never_dropped_to_let_a_relation_pass:119 t/test_stage_d3:test_residual_inflation_is_not_a_discovery_candidate:139` · I `p/stage_d:module:49 p/stage_d_audit:module:18 t/test_stage_d:module:10 t/test_stage_d2:module:15 t/test_stage_d3:module:10`
- `discover.judge@213` — A `p/cancellation:discover:260,261`
- `testable_on_held_out@289` — A `p/cancellation:select:310 t/test_stage_d3:test_relations_untestable_on_held_out_get_no_slot:326,327` · I `t/test_stage_d3:test_relations_untestable_on_held_out_get_no_slot:319`
- `select@300` — A `p/cancellation:search:334 p/stage_d:cancellation:1791 t/test_stage_d3:test_relations_untestable_on_held_out_get_no_slot:328,331` · I `p/stage_d:module:49 t/test_stage_d3:test_relations_untestable_on_held_out_get_no_slot:319`
- `search@326` — A `p/stage_d_audit:_confirmed:209 p/stage_d_audit:run_audit:130 t/test_stage_d:test_known_cancellation_relations_are_recovered_on_held_out_units:204 t/test_stage_d2:_logratio_search:47 t/test_stage_d2:test_no_demonstrable_invariant_gives_no_confirmed_relation:300` · I `p/stage_d_audit:module:18 t/test_stage_d:module:10 t/test_stage_d2:module:15`
- `confirm@344` — A `p/cancellation:search:335 p/stage_d:cancellation:1792 t/test_stage_d3:test_a_failed_input_is_never_dropped_to_let_a_relation_pass:121 t/test_stage_d3:test_residual_inflation_is_not_a_discovery_candidate:146` · I `p/stage_d:module:49 t/test_stage_d3:module:10`
- `validation_independence@470` — A `p/cancellation:confirm:446 p/cancellation:reliability_split:517 p/contrasts:paths:587` · I `p/contrasts:paths:581`
- `reliability_split@483` — A `p/cancellation:confirm:443 t/test_stage_d5:test_statistical_and_acoustic_reliability_are_reported_apart:327,331,333,335` · I `t/test_stage_d5:test_statistical_and_acoustic_reliability_are_reported_apart:323`

### Apelanți — `phonolab/causal.py`

- `_PairMoments@74` — A `p/causal:_ResolutionState.__init__:279`
- `_PairMoments.__init__@79` — P `p/causal:_ResolutionState.__init__:279`
- `_PairMoments._grow@90` — A `p/causal:_PairMoments.__init__:85 p/causal:_PairMoments._slot:103`
- `_PairMoments._slot@99` — A `p/causal:_PairMoments.update:122`
- `_PairMoments.update@116` — A `p/causal:_ResolutionState.ingest:341`
- `_PairMoments.confirm@157` — A `p/causal:_ResolutionState.finalize:473`
- `_PairMoments.entry@165` — A `p/causal:_ResolutionState._emit_relation:705`
- `_PairMoments.release@181` — A `p/causal:_ResolutionState._emit_relation:706`
- `_PairMoments.active@192` — P `p/causal:_ResolutionState.retained:822`
- `_TrackState@198` — A `p/causal:_ResolutionState.ingest:326` · R `p/causal:_ResolutionState.__init__:275`
- `_TrackState.__init__@201` — P `p/causal:_ResolutionState.ingest:326`
- `_TrackState.column_set@234` — A `p/causal:_ResolutionState._add_point:508,509,510,511,512,513,514 p/causal:_ResolutionState._phase:574`
- `_ResolutionState@238` — A `p/causal:CausalEngine.__init__:844`
- `_ResolutionState.__init__@239` — P `p/causal:CausalEngine.__init__:844`
- `_ResolutionState.ingest@285` — —
- `_ResolutionState._history@351` — A `p/causal:_ResolutionState.ingest:316`
- `_ResolutionState._emit_region@358` — A `p/causal:_ResolutionState.advance:762 p/causal:_ResolutionState.ingest:349`
- `_ResolutionState._line_fit_later@365` — A `p/causal:_ResolutionState.ingest:310`
- `_ResolutionState._line_fit_later.compute@367` — R `p/causal:_ResolutionState._line_fit_later:372`
- `_ResolutionState._residual_frame_start@375` — A `p/causal:_ResolutionState.available_sample:390 p/causal:_ResolutionState.ready:402`
- `_ResolutionState.available_sample@382` — A `p/causal:_ResolutionState.finalize:441`
- `_ResolutionState.ready@395` — —
- `_ResolutionState._nearest_long@406` — A `p/causal:_ResolutionState._cross_evidence:422`
- `_ResolutionState._cross_evidence@419` — A `p/causal:_ResolutionState.finalize:450`
- `_ResolutionState.finalize@438` — —
- `_ResolutionState._add_point@476` — A `p/causal:_ResolutionState.ingest:337`
- `_ResolutionState._inflection@549` — A `p/causal:_ResolutionState._add_point:515`
- `_ResolutionState._phase@571` — A `p/causal:_ResolutionState._add_point:532 p/causal:_ResolutionState._resolve_phase:588`
- `_ResolutionState._resolve_phase@580` — A `p/causal:_ResolutionState._add_point:535 p/causal:_ResolutionState._complete:658`
- `_ResolutionState._envelope_crossing@594` — A `p/causal:_ResolutionState._complete:665 p/causal:_ResolutionState._try_onset:611`
- `_ResolutionState._try_onset@600` — A `p/causal:_ResolutionState._complete:655 p/causal:_ResolutionState.advance:743`
- `_ResolutionState._track_done@629` — A `p/causal:_ResolutionState._try_onset:617 p/causal:_ResolutionState.advance:744`
- `_ResolutionState._done_sample@634` — A `p/causal:_ResolutionState._complete:654 p/causal:_ResolutionState._try_onset:620`
- `_ResolutionState._offset_rows@642` — A `p/causal:_ResolutionState._complete:660`
- `_ResolutionState._complete@648` — A `p/causal:_ResolutionState.advance:745`
- `_ResolutionState._emit_relation@703` — A `p/causal:_ResolutionState._complete:698`
- `_ResolutionState._emit_points@722` — A `p/causal:_ResolutionState._complete:674 p/causal:_ResolutionState.advance:751`
- `_ResolutionState.advance@738` — —
- `_ResolutionState._trim@765` — A `p/causal:_ResolutionState.advance:763`
- `_ResolutionState.retained@818` — —
- `CausalEngine@830` — A `p/causal:StreamAnalyzer._start:1034 p/causal:describe_causal:987`
- `CausalEngine.__init__@833` — P `p/causal:StreamAnalyzer._start:1034 p/causal:describe_causal:987`
- `CausalEngine._empty@849` — A `p/causal:CausalEngine.__init__:845,846`
- `CausalEngine._emit@852` — —
- `CausalEngine.ingest@858` — A `p/causal:StreamAnalyzer.push:1061 p/causal:describe_causal:990`
- `CausalEngine.advance@873` — A `p/causal:CausalEngine.finish:885 p/causal:StreamAnalyzer.push:1068`
- `CausalEngine.finish@882` — A `p/causal:StreamAnalyzer.finish:1087 p/causal:StreamAnalyzer.restart:1082 p/causal:describe_causal:992`
- `CausalEngine.drain@887` — A `p/causal:StreamAnalyzer.drain:1091 p/causal:StreamAnalyzer.restart:1083`
- `CausalEngine.retained@891` — A `p/causal:StreamAnalyzer.retained:1119 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:274`
- `CausalEngine.unresolved@895` — P `p/causal:assemble:917`
- `CausalEngine.ambiguous@899` — P `p/causal:assemble:917`
- `CausalEngine.cross_resolution@902` — A `p/causal:assemble:918`
- `CausalEngine.describe@906` — A `p/causal:StreamAnalyzer.describe:1097 p/causal:describe_causal:993 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:183`
- `assemble@914` — A `p/causal:CausalEngine.describe:911 p/measure_audit:_stream:497 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:266 t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:142 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:210` · I `p/measure_audit:_stream:480 t/test_stage_c5:module:14 t/test_stage_c_fixes:module:10`
- `_track_dict@955` — A `p/causal:assemble:937`
- `describe_causal@985` — A `p/tracking:describe:1141 t/test_stage_c5:test_causal_engine_applies_the_offline_rule:242` · I `p/tracking:describe:1139 t/test_stage_c5:module:14`
- `StreamAnalyzer@998` — A `p/measure_audit:_stream:483 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:583,587 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:531 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:562 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:256 t/test_stage_c_fixes:_run_stream:32 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:211 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:153 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:174` · I `p/measure_audit:_stream:480 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:579 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:520 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:553 t/test_stage_c5:module:14 t/test_stage_c_fixes:module:10`
- `StreamAnalyzer.__init__@1011` — P `p/measure_audit:_stream:483 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:583,587 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:531 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:562 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:256 t/test_stage_c_fixes:_run_stream:32 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:211 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:153 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:174`
- `StreamAnalyzer._start@1028` — A `p/causal:StreamAnalyzer.__init__:1026 p/causal:StreamAnalyzer.restart:1084`
- `StreamAnalyzer.push@1040` — A `p/measure_audit:_stream:487 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:584,585,588 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:533 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:564 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:261 t/test_stage_c_fixes:_run_stream:36 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:212,214 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:156 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:177,178,180,200`
- `StreamAnalyzer.restart@1077` — A `p/causal:StreamAnalyzer.push:1045 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:213`
- `StreamAnalyzer.finish@1086` — A `p/measure_audit:_stream:494 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:586,589 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:534 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:565 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:264 t/test_stage_c_fixes:_run_stream:39 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:215 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:161 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:181`
- `StreamAnalyzer.drain@1089` — A `p/measure_audit:_stream:491,496 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:263,265 t/test_stage_c_fixes:_run_stream:38,40 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:157,162`
- `StreamAnalyzer.describe@1095` — A `p/measure_audit:_stream:498 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:590,591,596 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:535 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:566 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:266 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:216 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:184`
- `StreamAnalyzer.all_peaks@1099` — A `t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:196`
- `StreamAnalyzer.tracks@1104` — —
- `StreamAnalyzer.analysis_view@1107` — A `t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:590,591,596 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:535 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:566`
- `StreamAnalyzer.retained@1117` — A `p/measure_audit:_stream:493 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:158`
- `StreamFrames@1123` — A `p/causal:StreamAnalyzer.analysis_view:1113`
- `StreamFrames.__init__@1128` — P `p/causal:StreamAnalyzer.analysis_view:1113`
- `StreamFrames.bin_hz@1158` — —
- `StreamFrames.peaks@1161` — —
- `_walk@1167` — A `p/causal:_walk:1172,1179 p/causal:compare_descriptions:1201`
- `compare_descriptions@1198` — A `p/measure_audit:case_streaming:522,547 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:267 t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:143 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:210 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:186 t/test_stage_c_fixes:test_prefix_on_every_quantity:123,131,132` · I `p/measure_audit:case_streaming:508 t/test_stage_c5:module:14 t/test_stage_c_fixes:module:10`
- `available_before@1206` — A `p/measure_audit:case_streaming:545,546 t/test_stage_c_fixes:test_prefix_on_every_quantity:121,122` · I `p/measure_audit:case_streaming:508 t/test_stage_c_fixes:module:10`

### Apelanți — `phonolab/cli.py`

- `_non_negative@23` — R `p/cli:_add_discovery:86`
- `_positive@30` — R `p/cli:_add_discovery:88,94 p/cli:_add_hardware:71,72,73 p/cli:parser:116,117,121,128,129,138,145,146,148,149,189,204,205,211,212,218,220,226,238,239,240,248,249,274,275,276,287,320,332,346,348,366,367,375,379,381,387,396,397,409,410,412,413,414,445,446,447,463,464,465,466,471,472,473`
- `_csv@37` — A `p/cli:_config:480,484,485,486 p/cli:_operators:43 p/cli:main:784,792,954`
- `_operators@41` — A `p/cli:_config:487`
- `_mapping@51` — A `p/cli:_augmentation:61` · R `p/cli:parser:124,154,156,157,172,343,352,362,394,407`
- `_augmentation@60` — R `p/cli:parser:155`
- `_hardware@64` — A `p/cli:_spectrum:564 p/cli:_verify:541 p/cli:main:655,661,665,673,680,689,704,707`
- `_add_hardware@69` — A `p/cli:_add_run:81 p/cli:parser:217,236,245`
- `_add_run@78` — A `p/cli:_add_discovery:85 p/cli:parser:181,187,201,208,256,266`
- `_add_discovery@84` — A `p/cli:parser:113,169,196`
- `_add_source@102` — A `p/cli:parser:114,170,182,188,197,202,209,259,326,340`
- `parser@107` — A `p/cli:main:624`
- `_config@479` — A `p/cli:main:636`
- `_print@501` — A `p/cli:_spectrum:576 p/cli:_stream:589,609,618,619 p/cli:_verify:558 p/cli:main:650,656,662,668,674,681,690,700,710,715,754,758,778,789,797,812,819,826,840,858,868,941,947,957,960 t/test_hardware_remediation:test_utf8_streams_reconfigure_a_windows_code_page:160`
- `utf8_streams@505` — A `p/cli:main:623 t/test_hardware_remediation:test_utf8_streams_reconfigure_a_windows_code_page:159,163`
- `_verify@527` — A `p/cli:main:721`
- `_spectrum@561` — A `p/cli:main:723`
- `_stream@579` — A `p/cli:main:760`
- `main@622` — A `p/__main__:module:3 p/doctor:_research_end_to_end:262,272 t/test_incremental:test_spectrum_command_accepts_the_incremental_algorithm:195 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream.run:23 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:307,315 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:261,267 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:202,204 t/test_pipeline:test_replay_fits_new_unicode_inventory:162,164,167 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:238 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:226,238 t/test_research_audit:_corpus:197 t/test_research_audit:_discover:227 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:400,409 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:430 t/test_stage_b:test_cli_stage_b_commands:366,368,371 t/test_stage_c:test_measure_cli:394,397 t/test_stage_c2:test_surface_audit_command_writes_strict_json_and_markdown:615 t/test_stage_c_context:test_context_cli:378,383,394 t/test_stage_d:test_stage_d_audit_command_passes:401` · I `p/__main__:module:1 t/test_stage_b:module:14 t/test_stage_c:test_measure_cli:390 t/test_stage_c2:test_surface_audit_command_writes_strict_json_and_markdown:613 t/test_stage_c_context:test_context_cli:374 t/test_stage_d:test_stage_d_audit_command_passes:398`

### Apelanți — `phonolab/config.py`

- `window_order@16` — A `p/cli:_config:481` · I `p/cli:module:13`
- `number_grid@45` — A `p/cli:_config:482` · I `p/cli:module:13`
- `ResearchConfig@56` — A `p/cli:_config:483` · I `p/cli:module:13 p/experiments:module:11 p/research:module:20`
- `ResearchConfig.__post_init__@100` — P `p/cli:_config:483`
- `ResearchConfig.to_dict@132` — —
- `ResearchConfig.to_dict.arrays@133` — A `p/config:ResearchConfig.to_dict:139 p/config:ResearchConfig.to_dict.arrays:135,137`
- `ResearchConfig.from_saved@142` — A `p/cli:main:641,739 p/experiments:ablate:30 p/experiments:extract_student:131 p/experiments:nested:77 p/research:calibrate:1454 p/research:discover:1136 p/research:independent_test:1375`
- `ResearchConfig.dataset_options@166` — —
- `ResearchConfig.domain_inputs@170` — —

### Apelanți — `phonolab/context.py`

- `ContextError@57` — A `p/context:_cluster_field:1045,1047 p/context:_measure_source:395 p/context:_refuse_test:761 p/context:check_inputs:148 p/context:load_context:251,255,259 p/context:measure_context:531,534,548,590` · R `p/context:module:61 p/stage_d:module:84 t/test_stage_c2:test_changed_audio_with_the_same_name_is_remeasured:442 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:508 t/test_stage_c_context:test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs:337 t/test_stage_c_context:test_forbidden_inputs_are_refused:349,351 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:301 t/test_stage_c_context:test_parameter_exploration_uses_train_only:367` · I `p/stage_d:module:57 t/test_stage_c_context:test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs:326 t/test_stage_c_context:test_forbidden_inputs_are_refused:345 t/test_stage_c_context:test_parameter_exploration_uses_train_only:356`
- `ContextLeakError@61` — A `p/context:load_context:342` · R `t/test_stage_c_context:test_source_in_two_partitions_is_refused:276` · I `t/test_stage_c_context:test_source_in_two_partitions_is_refused:271`
- `Segment@66` — A `p/context:load_context:327`
- `Segment.segment_id@95` — P `p/context:Segment.metadata:121`
- `Segment.speaker_unit@99` — —
- `Segment.source_record_id@103` — —
- `Segment.duration_s@107` — P `p/context:Segment.metadata:122`
- `Segment.start_s@111` — —
- `Segment.end_s@115` — —
- `Segment.metadata@118` — —
- `ContextCorpus@127` — A `p/context:load_context:355` · I `p/stage_d:module:57`
- `ContextCorpus.by_source@135` — A `p/context:measure_context:537 p/stage_d:collect_events:371 p/stage_d:dataset_identity:339`
- `check_inputs@142` — A `p/context:FeatureView.__init__:155 p/context:measure_context:609 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:507,509 t/test_stage_c_context:test_forbidden_inputs_are_refused:347,350` · I `t/test_stage_c_context:test_forbidden_inputs_are_refused:345`
- `FeatureView@151` — A `p/context:context_dependence:1087 t/test_stage_c_context:test_forbidden_inputs_are_refused:352` · I `t/test_stage_c_context:test_forbidden_inputs_are_refused:345`
- `FeatureView.__init__@154` — P `p/context:context_dependence:1087 t/test_stage_c_context:test_forbidden_inputs_are_refused:352`
- `FeatureView.__getitem__@159` — —
- `FeatureView.__iter__@163` — —
- `FeatureView.__len__@166` — —
- `_mono@170` — A `p/context:_measure_source:396 p/context:load_context:287,312 p/stage_d:_events_source:127` · I `p/stage_d:module:57`
- `pcm_identity@179` — A `p/context:_measure_source:394 p/context:load_context:288,318 p/context:measure_context:543 p/stage_d:_events_source:125 p/stage_d:collect_events:376 p/stage_d:dataset_identity:344` · I `p/stage_d:module:57`
- `samples_sha256@195` — —
- `_read_table@199` — A `p/context:load_context:252`
- `_base_symbol@206` — A `p/context:load_context:301`
- `_locate@212` — A `p/context:load_context:312`
- `_identity_confidence@230` — A `p/context:load_context:333`
- `load_context@241` — A `p/cli:main:834,864,879 t/test_stage_c2:test_changed_audio_with_the_same_name_is_remeasured:433,444 t/test_stage_c2:test_interval_change_recomputes_only_that_interval:459,474 t/test_stage_c2:test_metadata_change_reuses_the_acoustics:413,420 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:484 t/test_stage_c_context:test_load_context_searches_moved_and_excludes_altered_segments:264 t/test_stage_c_context:test_load_context_verifies_every_position:256 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:282 t/test_stage_c_context:test_parameter_exploration_uses_train_only:358 t/test_stage_c_context:test_source_in_two_partitions_is_refused:274` · I `p/cli:main:831,861,870 t/test_stage_c_context:test_load_context_searches_moved_and_excludes_altered_segments:262 t/test_stage_c_context:test_load_context_verifies_every_position:254 t/test_stage_c_context:test_parameter_exploration_uses_train_only:356 t/test_stage_c_context:test_source_in_two_partitions_is_refused:271`
- `load_context.exclude@272` — A `p/context:load_context:284,294,310,314`
- `admissibility@358` — A `p/cli:main:842` · I `p/cli:main:831`
- `measurement_key@374` — A `p/context:measure_context:550 p/context:verify_provenance:690 t/test_stage_d5:_table:251` · I `t/test_stage_d5:_table:243`
- `_measure_source@385` — A `p/context:measure_context:575` · C `p/context:measure_context:571` · R `p/context:measure_context:571`
- `measure_producer@413` — A `p/context:MeasureCache.verify_producer:444 p/context:verify_provenance:657`
- `MeasureCache@421` — A `p/context:measure_context:535`
- `MeasureCache.__init__@427` — P `p/context:measure_context:535`
- `MeasureCache.verify_producer@440` — A `p/context:measure_context:536`
- `MeasureCache.close@447` — A `p/context:measure_context:597`
- `MeasureCache.get@450` — A `p/context:measure_context:552,581`
- `MeasureCache.put@459` — A `p/context:measure_context.save:564`
- `MeasureCache.count@470` — A `p/context:MeasureCache.verify_producer:444`
- `ContextTable@475` — A `p/context:measure_context:614 t/test_stage_c3:_stat_table:249 t/test_stage_c_context:_table:322 t/test_stage_d5:_table:256` · I `p/cli:main:844,870 p/stage_d:module:57 t/test_stage_c3:module:18 t/test_stage_c_context:_table:309 t/test_stage_d5:_table:243`
- `ContextTable.column@490` — A `p/context:context_dependence:1084 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:289,291,293`
- `ContextTable.support_column@494` — —
- `ContextTable.rows@497` — A `p/context:compare_modes:722,723 p/context:context_dependence:1081 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:500`
- `ContextTable.save@502` — A `t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:502 t/test_stage_d5:_table:259`
- `ContextTable.load@510` — A `p/cli:main:845,922 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:503 t/test_stage_d5:_table:260`
- `measure_context@519` — A `p/cli:main:835 p/context:explore_parameters:1207 t/test_stage_c2:test_changed_audio_with_the_same_name_is_remeasured:435,443,444 t/test_stage_c2:test_interval_change_recomputes_only_that_interval:461,474 t/test_stage_c2:test_metadata_change_reuses_the_acoustics:415,420 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:486 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:285,299,302` · I `p/cli:main:831`
- `measure_context.save@562` — A `p/context:measure_context:572,575`
- `verify_provenance@626` — A `p/stage_d:analyze:2618 t/test_stage_d5:test_aggregated_table_is_reused_only_with_verified_provenance:268,271,275,278,280` · I `p/stage_d:analyze:2616 t/test_stage_d5:test_aggregated_table_is_reused_only_with_verified_provenance:264`
- `_base@712` — A `p/context:compare_modes:727`
- `compare_modes@717` — A `p/cli:main:848 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:510 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:303` · I `p/cli:main:844`
- `_rank_correlation@752` — A `p/context:compare_modes:746`
- `_refuse_test@759` — A `p/context:compare_modes:721 p/context:context_dependence:1076 p/context:explore_parameters:1204`
- `_benjamini_hochberg@764` — A `p/context:context_dependence:1128,1141`
- `_holm@774` — A `p/context:context_dependence:1128`
- `_one_way_p@783` — A `p/context:context_dependence:1123 t/test_stage_c3:test_autocorrelated_null_with_time_ordered_labels_is_calibrated.generate:71` · I `t/test_stage_c3:test_autocorrelated_null_with_time_ordered_labels_is_calibrated.generate:70`
- `_demean@805` — A `p/context:neighbour_effect:908,912,917`
- `_cluster_sums@815` — A `p/context:neighbour_effect:930,931,932,933,970,971`
- `_residual_lag1@821` — A `p/context:neighbour_effect:963`
- `neighbour_effect@831` — A `p/context:context_dependence:1117 p/decompose:decompose:432 t/test_stage_c3:_rejections:51 t/test_stage_c3:test_bias_correction_removes_the_null_effect_of_many_small_recordings:210 t/test_stage_c3:test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect:452 t/test_stage_c3:test_duration_confound_is_adjusted_and_flagged:157 t/test_stage_c3:test_effect_interval_covers_the_true_within_recording_share:194 t/test_stage_c3:test_insufficient_when_independent_units_are_too_few_or_groups_unseen:221,227,231 t/test_stage_c3:test_position_covariate_keeps_the_null_calibrated_and_gives_power:86,89` · I `p/decompose:module:43 t/test_stage_c3:module:18`
- `neighbour_effect.robust@942` — A `p/context:neighbour_effect:955,979,1009`
- `neighbour_effect.wald@949` — A `p/context:neighbour_effect:959,979`
- `neighbour_effect.effect@984` — A `p/context:neighbour_effect:997,1015`
- `_cluster_field@1026` — A `p/context:context_dependence:1091`
- `context_dependence@1051` — A `p/cli:main:849 t/test_stage_c3:test_cluster_unit_is_the_coarsest_nesting_identity:269 t/test_stage_c3:test_pseudo_replication_and_a_real_effect_through_context_dependence:254,260 t/test_stage_c_context:test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs:329,338,341` · I `p/cli:main:844 t/test_stage_c3:module:18 t/test_stage_c_context:test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs:326`
- `context_dependence.centre@1095` — A `p/context:context_dependence:1102`
- `context_dependence.summarise@1143` — A `p/context:context_dependence:1156,1158,1160,1162`
- `jsonable@1181` — A `p/cli:main:848 p/context:jsonable:1184,1186,1194 p/stage_d:write_report:2970 p/surface_audit:write_audit:402` · I `p/cli:main:844 p/stage_d:write_report:2865 p/surface_audit:write_audit:401`
- `explore_parameters@1198` — A `p/cli:main:864 t/test_stage_c_context:test_parameter_exploration_uses_train_only:362,368` · I `p/cli:main:861 t/test_stage_c_context:test_parameter_exploration_uses_train_only:356`

### Apelanți — `phonolab/contrasts.py`

- `_bh_mask@49` — A `p/contrasts:analyze_contrasts:150,166 p/contrasts:verify_cover:513,536`
- `cell_means@64` — A `p/contrasts:_common_pair_tests:458 p/contrasts:contrasts:90 p/contrasts:exclusivity:297`
- `contrasts@87` — A `p/contrasts:analyze_contrasts:141,199 p/contrasts:verify_cover:507`
- `analyze_contrasts@127` — A `p/stage_d:analyze:2776 p/stage_d_audit:d3_checks:429 t/test_stage_d3:test_contrasts_find_hard_pairs_groups_and_complementary_properties:236,239` · I `p/stage_d:module:51 p/stage_d_audit:d3_checks:373 t/test_stage_d3:module:11`
- `analyze_contrasts.find@180` — A `p/contrasts:analyze_contrasts:188,191`
- `_auc@228` — A `p/contrasts:exclusivity:332,366`
- `_histograms@238` — A `p/contrasts:exclusivity:309,334`
- `exclusivity@253` — A `p/contrasts:analyze_contrasts:208 t/test_stage_d4:test_exclusivity_overlap_rival_class_measurability_and_rare_labels:721` · I `t/test_stage_d4:test_exclusivity_overlap_rival_class_measurability_and_rare_labels:707`
- `exclusivity.share@314` — A `p/contrasts:exclusivity:326,342,344`
- `exclusivity.rest_share@321` — A `p/contrasts:exclusivity:327,344`
- `exclusivity.label_units_of@352` — A `p/contrasts:exclusivity:370`
- `rare_label_evidence@387` — A `p/contrasts:exclusivity:371 t/test_stage_d5:test_rare_label_gets_an_exploratory_within_unit_path:346,351` · I `t/test_stage_d5:test_rare_label_gets_an_exploratory_within_unit_path:339`
- `_sensitive@419` — A `p/contrasts:analyze_contrasts:173 p/contrasts:complementary_cover:427 p/contrasts:exclusivity:348 p/contrasts:paths:611`
- `complementary_cover@423` — A `p/contrasts:analyze_contrasts:207 t/test_stage_d3:test_recording_sensitive_properties_are_not_used_by_the_cover:248` · I `t/test_stage_d3:module:11`
- `_common_pair_tests@446` — A `p/contrasts:verify_cover:533`
- `verify_cover@482` — A `p/stage_d:analyze:2785` · I `p/stage_d:module:51`
- `paths@565` — A `p/stage_d:analyze:2798 t/test_stage_d3:test_native_path_lists_identical_features_once_with_their_held_out_class:385` · I `p/stage_d:module:51 t/test_stage_d3:test_native_path_lists_identical_features_once_with_their_held_out_class:376`
- `paths.phase_class@589` — A `p/contrasts:paths:615,642`
- `paths.acoustic_of@592` — A `p/contrasts:paths:616,643`

### Apelanți — `phonolab/corpus_links.py`

- `CorpusLinkError@57` — A `p/corpus_links:_detect_columns:304 p/corpus_links:parse_textgrid:113 p/corpus_links:parse_textgrid.take:108 p/corpus_links:recover_corpus_links:365,367,403` · R `p/corpus_links:recover_corpus_links:388`
- `Tier@64` — A `p/corpus_links:parse_textgrid:120`
- `TextGrid@71` — A `p/corpus_links:parse_textgrid:102,129`
- `_decode_text@77` — A `p/corpus_links:parse_textgrid:93`
- `parse_textgrid@91` — A `p/corpus_links:recover_corpus_links:387 t/test_stage_b_fixes:test_textgrid_long_short_and_utf16_formats:158` · I `t/test_stage_b_fixes:module:13`
- `parse_textgrid.take@105` — A `p/corpus_links:parse_textgrid:112,114,117,118,119,123,124,126,127`
- `_choose_tiers@132` — A `p/corpus_links:recover_corpus_links:390`
- `_find@157` — A `p/corpus_links:recover_corpus_links:373,374`
- `_stem@167` — A `p/corpus_links:_detect_columns:296 p/corpus_links:_recordings:179 p/corpus_links:_state_associations.kinds:209 p/corpus_links:_time_unit:660,670 p/corpus_links:recover_corpus_links:494`
- `_recordings@173` — A `p/corpus_links:recover_corpus_links:375`
- `_textgrids@185` — A `p/corpus_links:recover_corpus_links:376`
- `_state_associations@197` — A `p/corpus_links:recover_corpus_links:404`
- `_state_associations.kinds@207` — A `p/corpus_links:_state_associations.walk:244,247,249`
- `_state_associations.shallow_strings@222` — A `p/corpus_links:_state_associations.walk:243,249`
- `_state_associations.note@231` — A `p/corpus_links:_state_associations.walk:245,250,252`
- `_state_associations.walk@241` — A `p/corpus_links:_state_associations:258 p/corpus_links:_state_associations.walk:253,256`
- `_read_table@264` — A `p/corpus_links:recover_corpus_links:465`
- `_detect_columns@277` — A `p/corpus_links:recover_corpus_links:473`
- `_detect_columns.fraction@282` — A `p/corpus_links:_detect_columns:308,313`
- `_detect_columns.segment_of@286` — A `p/corpus_links:_detect_columns:333` · R `p/corpus_links:_detect_columns:295,349`
- `recover_corpus_links@354` — A `p/speakers:link_speakers:351` · I `p/speakers:link_speakers:349`
- `recover_corpus_links.grid_tier@393` — A `p/corpus_links:recover_corpus_links:429,562,615`
- `_time_unit@647` — A `p/corpus_links:recover_corpus_links:485`

### Apelanți — `phonolab/coverage.py`

- `CoverageRule@41` — A `p/cli:main:934 p/coverage:module:81 p/stage_d:analyze:2427,2523` · I `p/cli:main:872 p/stage_d:module:52`
- `window_s@51` — A `p/coverage:states_with_exclusion:64`
- `states_with_exclusion@59` — A `p/coverage:coverage_tables:99`
- `family_key@71` — A `p/coverage:coverage_tables:100`
- `coverage_tables@80` — A `p/stage_d:analyze:2524` · I `p/stage_d:module:52`
- `_bin@123` — A `p/coverage:coverage_tables:87`
- `_rates@132` — A `p/coverage:coverage_tables:114,116`
- `selection_effects@147` — A `p/coverage:coverage_tables:119`
- `selection_summary@170` — A `p/stage_d:analyze:2527` · I `p/stage_d:module:52`

### Apelanți — `phonolab/crossres.py`

- `pack@97` — A `p/causal:_ResolutionState.finalize:451 p/tracking:cross_resolution_evidence:1097 t/test_stage_c5:test_status_packing_and_precedence:86`
- `unpack@105` — A `t/test_stage_c5:test_status_packing_and_precedence:86`
- `combined@109` — A `p/causal:_ResolutionState.finalize:452 p/tracking:cross_resolution_evidence:1098 t/test_stage_c5:test_status_packing_and_precedence:87,88,89`
- `flag_of@122` — A `p/causal:_ResolutionState.finalize:454 p/tracking:cross_resolution_evidence:1100 t/test_stage_c5:test_status_packing_and_precedence:90,91,93`
- `tolerance@131` — A `p/crossres:_residual_status:488 p/crossres:line_fit:166`
- `sinusoid_frame@138` — A `p/crossres:LobeResidual.add_frame:223 p/crossres:line_fit:161`
- `line_fit@148` — A `p/causal:_ResolutionState._line_fit_later.compute:369` · R `p/tracking:long_frames:993` · I `p/tracking:long_frames:967`
- `LobeResidual@171` — A `p/causal:_ResolutionState.__init__:265 p/tracking:lobe_residual:938` · I `p/tracking:lobe_residual:934`
- `LobeResidual.__init__@177` — P `p/causal:_ResolutionState.__init__:265 p/tracking:lobe_residual:938`
- `LobeResidual._reserve@194` — A `p/crossres:LobeResidual.add_frame:215`
- `LobeResidual.add_frame@204` — A `p/tracking:lobe_residual:949`
- `LobeResidual.segment@232` — A `p/crossres:residual_spectra:384,385`
- `LobeResidual.peaks_near@246` — A `p/crossres:classify:465`
- `LobeResidual.trim@257` — —
- `resolution_bins@272` — A `p/causal:_ResolutionState.ingest:318 p/events:_group_check:1290 p/tracking:long_frames:988 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:151 t/test_stage_c5:test_two_component_resolution_is_the_minus_6_db_width:101` · I `p/events:_group_check:1288 p/tracking:long_frames:967`
- `LongFrame@289` — A `p/causal:_ResolutionState.ingest:312 p/tracking:long_frames:994` · R `p/causal:_ResolutionState.__init__:268` · I `p/tracking:long_frames:967`
- `LongFrame.__init__@297` — P `p/causal:_ResolutionState.ingest:312 p/tracking:long_frames:994`
- `LongFrame.single@325` — P `p/crossres:stationary_lines:410`
- `LongFrame.stationary@330` — A `p/crossres:stationary_lines:407`
- `LongFrame._interval_stationary@339` — A `p/crossres:LongFrame.stationary:335`
- `residual_spectra@381` — A `p/crossres:classify:460`
- `stationary_lines@389` — A `p/crossres:classify:472`
- `_symmetric@425` — A `p/crossres:_residual_status:532 p/crossres:stationary_lines:421`
- `classify@447` — A `p/causal:_ResolutionState._cross_evidence:426 p/tracking:cross_resolution_evidence:1066`
- `_residual_status@483` — A `p/crossres:classify:468`
- `crossing@539` — A `p/causal:_ResolutionState._cross_evidence:429 p/tracking:cross_resolution_evidence:1089`

### Apelanți — `phonolab/dataset.py`

- `Audio@46` — A `p/augment:_render:475 p/dataset:read_audio:393` · I `p/augment:module:19`
- `Audio.channels@69` — P `p/cli:_spectrum:574 p/cli:_stream:586 p/dataset:_read_root:601 p/dataset:pcm_digest:419 t/test_dataset:test_native_samples_and_explicit_downsampling:53`
- `Audio.frames@73` — P `p/augment:_render:476 p/cli:_spectrum:574,576 p/cli:_stream:587 p/dataset:_read_root:601 p/dataset:pcm_digest:419,421 p/dataset:resample_audio:412 p/negatives:import_negatives:426`
- `Audio.normalized@76` — A `p/augment:_mix:394 p/augment:_noise:342 p/augment:_render:408 p/dataset:pcm_digest:420 t/test_dataset:test_native_samples_and_explicit_downsampling:58,61`
- `Issue@85` — A `p/dataset:_assign_splits:647,652,677,712,716 p/dataset:_declared_unit:271 p/dataset:_metadata_issue:490 p/dataset:_origin:297 p/dataset:_read_root:590,609,611`
- `DatasetError@92` — A `p/dataset:_assign_splits:681 p/dataset:_declaration:251,253 p/dataset:_file_name:453,455 p/dataset:_label_map:201,205,209,216 p/dataset:_read_root:544,555,558,561,567,579,587 p/dataset:_read_table:437,443,447 p/dataset:load_dataset:730,732,741,743 p/dataset:normalize_split:311 p/dataset:split_labels:530` · R `p/cli:main:958 t/test_dataset:test_cross_root_source_links_and_portable_manifest:119 t/test_dataset:test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts:102 t/test_dataset:test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected:266,268 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:136 t/test_stage_b:test_declared_split_conflicts_are_reported_by_the_audit:344 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:327` · I `p/cli:module:14 t/test_dataset:module:14 t/test_stage_b:module:15 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:305`
- `DatasetError.__init__@93` — P `p/dataset:_assign_splits:681 p/dataset:_declaration:251,253 p/dataset:_file_name:453,455 p/dataset:_label_map:201,205,209,216 p/dataset:_read_root:544,555,558,561,567,579,587 p/dataset:_read_table:437,443,447 p/dataset:load_dataset:730,732,741,743 p/dataset:normalize_split:311 p/dataset:split_labels:530`
- `Record@99` — A `p/dataset:_read_root:596` · I `p/augment:module:19`
- `Record.file@128` — —
- `Record.labels@132` — P `p/augment:_Partners._key:236`
- `Record.synthetic@138` — —
- `Record.language@142` — P `p/augment:Augmentation.language:140`
- `Record.provider@146` — P `p/augment:Augmentation.provider:136`
- `Record.speakers@150` — —
- `Record.sources@154` — —
- `Record.origin_ids@158` — —
- `Record.load@161` — A `p/augment:_mix:394 p/augment:_render:407`
- `Dataset@166` — A `p/dataset:load_dataset:758` · I `p/augment:module:19 p/dataset_audit:module:42`
- `Dataset.by_split@172` — A `p/augment:plan_augmentations:271 p/research:independent_test:1383 t/test_dataset:test_client_identity_and_automatic_split_grouping:149,153 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:305 t/test_dataset:test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes:287 t/test_dataset:test_synthetic_fixture_contains_expected_ratio_and_all_classes:194,195 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:28,146`
- `Dataset.labels@177` — P `p/cli:main:743 p/dataset_audit:audit_dataset:221 p/research:discover:1162 t/test_dataset:test_adding_a_disjoint_root_expands_labels_without_changing_original_examples:296 t/test_dataset:test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings:249 t/test_dataset:test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes:284 t/test_dataset:test_synthetic_fixture_contains_expected_ratio_and_all_classes:192 t/test_integrity:test_new_class_extends_the_vocabulary_without_code_changes:82 t/test_integrity:test_overlapping_phonemes_are_two_labels_not_a_combined_class:67,70,73 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:120`
- `Dataset.speakers@181` — P `p/research:discover:1317 t/test_dataset:test_adding_a_disjoint_root_expands_labels_without_changing_original_examples:298 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:140`
- `Dataset.speaker_units@185` — P `p/context:load_context:352 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:140 t/test_stage_b:test_speaker_unit_declarations_and_weakest_alias:359`
- `Dataset.provenance_counts@190` — P `t/test_dataset:test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes:285 t/test_dataset:test_provenance_requires_declaration_or_original_common_voice_metadata:230`
- `_nfc@195` — A `p/dataset:_declaration:256 p/dataset:_label_map:204,206 p/dataset:_read_table:433,444 p/dataset:make_synthetic_dataset:771,773 p/dataset:normalize_split:309 p/dataset:split_labels:528`
- `_label_map@199` — A `p/dataset:load_dataset:733`
- `_token@224` — A `p/dataset:_background:262 p/dataset:_common_voice:236 p/dataset:_declared_origin:277,283,284 p/dataset:_declared_unit:267`
- `_provider@228` — A `p/dataset:Record.provider:147 p/dataset:_origin:301 p/dataset:_read_root:570 p/dataset:_source_key:467`
- `_common_voice@235` — A `p/dataset:_declared_origin:278 p/dataset:_origin:301 p/dataset:_provider:231 p/dataset:_read_root:570`
- `_declaration@244` — A `p/dataset:_read_root:538`
- `_background@259` — A `p/dataset:_read_root:565`
- `_declared_unit@266` — A `p/dataset:_read_root:605`
- `_declared_origin@276` — A `p/dataset:_origin:295`
- `_origin@290` — A `p/dataset:_read_root:595`
- `normalize_split@308` — A `p/dataset:Dataset.by_split:173 p/dataset:_read_root:575,599` · R `p/augment:plan_augmentations:272` · I `p/augment:module:19`
- `_wav_format@315` — A `p/dataset:read_audio:369`
- `pcm_full_scale@349` — A `p/cli:_verify:538 p/dataset:read_audio:387 p/recognize:RecognizerModel.pcm_input:315 t/test_integrity:test_integer_pcm_scaling_is_exactly_invertible:21` · I `p/cli:_verify:535 p/recognize:RecognizerModel.pcm_input:313 t/test_integrity:module:12`
- `pcm_from_full_scale@358` — A `p/fourier:reconstruction_metrics:1022 t/test_integrity:test_integer_pcm_scaling_is_exactly_invertible:23` · I `p/fourier:reconstruction_metrics:1020 t/test_integrity:module:12`
- `read_audio@365` — A `p/augment:_noise:342 p/augment:plan_augmentations:285 p/cli:_spectrum:562 p/cli:_stream:583 p/cli:_verify:530 p/context:_measure_source:393 p/context:load_context:286,308 p/context:measure_context:542 p/corpus_links:_time_unit:663 p/corpus_links:recover_corpus_links:469,514 p/dataset:Record.load:162 p/dataset:_read_root:585 p/negatives:_check_update:501 p/negatives:_write_audio:325 p/negatives:import_negatives:422 p/speakers:_match:422 p/speakers:decode_clip:213 p/stage_d:_events_source:124 p/stage_d:collect_events:376 p/stage_d:dataset_identity:344 t/test_dataset:test_mono_container_formats:80,88 t/test_dataset:test_native_samples_and_explicit_downsampling:50,59,68 t/test_integrity:test_wav_fft_and_stft_reconstruct_the_original_samples:36 t/test_stage_b:test_own_recordings_chunking_resampling_and_incremental_update:281,283,292 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:475` · I `p/augment:module:19 p/cli:module:14 p/context:module:40 p/corpus_links:module:48 p/negatives:module:47 p/speakers:module:59 p/stage_d:module:58 t/test_dataset:module:14 t/test_integrity:module:12 t/test_stage_b:module:15 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:470`
- `resample_audio@396` — A `p/augment:_mix:394 p/augment:_noise:342 p/cli:_stream:583 p/cli:_verify:530 p/negatives:_write_audio:336 p/research:Experiment._load:181 t/test_dataset:test_native_samples_and_explicit_downsampling:62,66` · I `p/augment:module:19 p/cli:module:14 p/negatives:module:47 p/research:module:21 t/test_dataset:module:14`
- `pcm_digest@417` — A `p/augment:plan_augmentations:285 p/dataset:_read_root:594` · I `p/augment:module:19`
- `_read_table@429` — A `p/dataset:_read_root:539,547`
- `_file_name@450` — A `p/dataset:_read_root:542,552`
- `_source_key@459` — A `p/dataset:_assign_splits:633 p/dataset:_origin:302 p/dataset:_read_root:593`
- `_metadata_issue@473` — A `p/dataset:_read_root:580`
- `_Groups@494` — A `p/dataset:_assign_splits:627`
- `_Groups.__init__@497` — P `p/dataset:_assign_splits:627`
- `_Groups.root@501` — A `p/dataset:_Groups.components:517 p/dataset:_Groups.connect:511`
- `_Groups.connect@507` — —
- `_Groups.components@514` — —
- `split_labels@521` — A `p/dataset:_read_root:591`
- `_read_root@534` — A `p/dataset:load_dataset:738`
- `_split_capacities@615` — A `p/dataset:_assign_splits:684`
- `_assign_splits@626` — A `p/dataset:load_dataset:751`
- `_assign_splits.priority@695` — R `p/dataset:_assign_splits:703`
- `load_dataset@720` — A `p/cli:main:741 p/context:load_context:261 p/dataset_audit:audit_dataset:167 p/experiments:extract_student:133 p/experiments:nested:79 p/measure_run:measure_dataset:235 p/research:calibrate:1455 p/research:discover:1138 p/research:independent_test:1377 t/test_dataset:test_adding_a_disjoint_root_expands_labels_without_changing_original_examples:293,294 t/test_dataset:test_client_identity_and_automatic_split_grouping:147,148 t/test_dataset:test_cross_root_source_links_and_portable_manifest:120,121,130 t/test_dataset:test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts:103,107 t/test_dataset:test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings:248 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:303 t/test_dataset:test_duration_and_pitch_perturbations_are_independent:204 t/test_dataset:test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes:282 t/test_dataset:test_missing_source_provenance_uses_audio_instead_of_local_filename:136,137 t/test_dataset:test_provenance_requires_declaration_or_original_common_voice_metadata:228 t/test_dataset:test_synthetic_fixture_contains_expected_ratio_and_all_classes:191 t/test_dataset:test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected:267,269 t/test_dataset:test_variants_keep_sources_and_realize_known_perturbations:160 t/test_integrity:test_new_class_extends_the_vocabulary_without_code_changes:77,79 t/test_integrity:test_overlapping_phonemes_are_two_labels_not_a_combined_class:66,72 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:27 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:235,237 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:137,139 t/test_stage_b:test_declared_split_conflicts_are_reported_by_the_audit:345 t/test_stage_b:test_esc50_requires_the_licence_and_keeps_groups_inside_one_role:212 t/test_stage_b:test_research_journal_records_what_speaker_means:382,390 t/test_stage_b:test_speaker_unit_declarations_and_weakest_alias:359,361 t/test_stage_b:test_unlinked_segments_can_be_declared_source_recordings:152 t/test_stage_c:test_measure_dataset_resume_and_regeneration:367 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:98` · I `p/cli:module:14 p/context:module:40 p/dataset_audit:module:42 p/experiments:module:12 p/measure_run:module:40 p/research:module:21 t/test_dataset:module:14 t/test_integrity:module:12 t/test_pipeline:module:9 t/test_stage_b:module:15 t/test_stage_c:test_measure_dataset_resume_and_regeneration:355 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:92`
- `load_dataset.file_order@744` — R `p/dataset:load_dataset:750`
- `make_synthetic_dataset@761` — A `p/cli:main:955 t/test_dataset:test_adding_a_disjoint_root_expands_labels_without_changing_original_examples:291,292 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:302 t/test_dataset:test_duration_and_pitch_perturbations_are_independent:204 t/test_dataset:test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes:281 t/test_dataset:test_synthetic_fixture_contains_expected_ratio_and_all_classes:191 t/test_dataset:test_variants_keep_sources_and_realize_known_perturbations:160 t/test_stage_b:test_dataset_audit_reports_units_negatives_bounds_and_previous_use:298,313 t/test_stage_b:test_research_journal_records_what_speaker_means:381 t/test_stage_c:test_measure_cli:393 t/test_stage_c:test_measure_dataset_resume_and_regeneration:358 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:95 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:308 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:280 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:256` · I `p/cli:module:14 t/test_dataset:module:14 t/test_stage_b:module:15 t/test_stage_c:test_measure_cli:391 t/test_stage_c:test_measure_dataset_resume_and_regeneration:355 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:92 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:305 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:277 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:253`

### Apelanți — `phonolab/dataset_audit.py`

- `zero_error_bound@60` — A `p/dataset_audit:_independence:370,374,376 t/test_stage_b:test_dataset_audit_reports_units_negatives_bounds_and_previous_use:307,308` · I `t/test_stage_b:module:16`
- `_db@65` — A `p/dataset_audit:_quality:86,87,98`
- `_quality@69` — A `p/dataset_audit:audit_dataset:177`
- `_quantiles@104` — A `p/dataset_audit:_quality_per_label:321 p/dataset_audit:audit_dataset:227`
- `_robust_outliers@112` — A `p/dataset_audit:audit_dataset:185`
- `_person@126` — A `p/dataset_audit:_conditions:329 p/dataset_audit:_identity:264,265 p/dataset_audit:_independence:369 p/dataset_audit:_labels:306,307 p/dataset_audit:_previous_use:454,455 p/dataset_audit:audit_dataset:242,244` · R `p/dataset_audit:_leakage:286`
- `_stats@130` — A `p/dataset_audit:_labels:308`
- `_load_previous@137` — A `p/dataset_audit:audit_dataset:249`
- `_source_refs@150` — A `p/dataset_audit:_previous_use:443 p/dataset_audit:audit_dataset:244`
- `audit_dataset@160` — A `b/speakers_benchmark:module:70 p/cli:main:793 t/test_stage_b:test_dataset_audit_reports_units_negatives_bounds_and_previous_use:300,311,314 t/test_stage_b:test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers:327 t/test_stage_b:test_declared_split_conflicts_are_reported_by_the_audit:346 t/test_stage_b_fixes:test_converted_audio_and_overlapping_cuts_are_not_independent:434 t/test_stage_b_fixes:test_fully_identified_new_corpus_is_independent:406 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:481 t/test_stage_b_fixes:test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage:490 t/test_stage_b_fixes:test_same_source_recording_in_another_format_is_not_independent:446 t/test_stage_b_fixes:test_short_records_and_earlier_fingerprint_files_are_unverified:453,461 t/test_stage_b_fixes:test_unknown_persons_or_sources_make_independence_unverified:413 t/test_stage_b_fixes:used:396` · I `b/speakers_benchmark:module:22 p/cli:main:791 t/test_stage_b:module:16 t/test_stage_b_fixes:module:365`
- `_identity@258` — A `p/dataset_audit:audit_dataset:224`
- `_leakage@277` — A `p/dataset_audit:audit_dataset:225`
- `_leakage.spanning@278` — A `p/dataset_audit:_leakage:286,287,288`
- `_labels@297` — A `p/dataset_audit:audit_dataset:226`
- `_quality_per_label@317` — A `p/dataset_audit:audit_dataset:229`
- `_conditions@326` — A `p/dataset_audit:audit_dataset:232`
- `_negatives@340` — A `p/dataset_audit:audit_dataset:233`
- `_independence@360` — A `p/dataset_audit:audit_dataset:234`
- `_state@382` — A `p/dataset_audit:_previous_use:418,434,447,461`
- `_content_leakage@386` — A `p/dataset_audit:audit_dataset:248`
- `_previous_use@405` — A `p/dataset_audit:audit_dataset:249`
- `_markdown@476` — A `p/dataset_audit:audit_dataset:254`
- `_previous_markdown@504` — A `p/dataset_audit:_markdown:500`

### Apelanți — `phonolab/decompose.py`

- `Design@52` — A `p/decompose:Design.subset:72 p/stage_d:design_for:573 p/stage_d_audit:d3_checks:409,424 p/stage_d_audit:fixed_effect_design:329 p/stage_d_audit:synthetic_design:46 t/test_stage_d:_design:43 t/test_stage_d:test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode:111 t/test_stage_d3:_contrast_corpus:222 t/test_stage_d3:test_lambda_audit_shows_attenuation_and_recovers_the_coefficient:170` · I `p/cancellation:module:41 p/inference:module:39 p/stage_d:module:59 p/stage_d_audit:module:19 t/test_stage_d:module:11 t/test_stage_d3:module:12`
- `Design.__post_init__@65` — P `p/decompose:Design.subset:72 p/stage_d:design_for:573 p/stage_d_audit:d3_checks:409,424 p/stage_d_audit:fixed_effect_design:329 p/stage_d_audit:synthetic_design:46 t/test_stage_d:_design:43 t/test_stage_d:test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode:111 t/test_stage_d3:_contrast_corpus:222 t/test_stage_d3:test_lambda_audit_shows_attenuation_and_recovers_the_coefficient:170`
- `Design.subset@71` — A `p/decompose:_cached_projector:351 p/decompose:decompose:392,405 p/inference:lambda_audit:381,418,436,442,451 p/inference:paired_unit_bootstrap:138,190,199 p/stage_d:design_for:579`
- `Design.__len__@75` — —
- `_dummies@79` — A `p/decompose:Projector.__init__:162,163,165`
- `_inverse@95` — A `p/decompose:_demean:109`
- `_demean@108` — A `p/decompose:Projector.__init__.absorbed:176 p/decompose:Projector.rss:217`
- `_orthonormal@118` — A `p/decompose:_basis:134,135`
- `_basis@125` — A `p/decompose:Projector.__init__.absorbed:176 p/decompose:Projector.__init__.plain:179`
- `_Models@138` — A `p/decompose:Projector.__init__:198`
- `_Models.__init__@141` — P `p/decompose:Projector.__init__:198`
- `_Models.__contains__@145` — —
- `_Models.__missing__@148` — —
- `Projector@154` — A `p/decompose:_cached_projector:351 p/decompose:decompose:409 p/inference:paired_unit_bootstrap:150 p/inference:paired_unit_bootstrap.replicate:170` · I `p/inference:module:39`
- `Projector.__init__@157` — P `p/decompose:_cached_projector:351 p/decompose:decompose:409 p/inference:paired_unit_bootstrap:150 p/inference:paired_unit_bootstrap.replicate:170`
- `Projector.__init__.stack@171` — A `p/decompose:Projector.__init__.absorbed:176 p/decompose:Projector.__init__.plain:179`
- `Projector.__init__.absorbed@175` — A `p/decompose:Projector.__init__:184,186,189,194,196`
- `Projector.__init__.plain@178` — A `p/decompose:Projector.__init__:190,192,197`
- `Projector.group_count@202` — A `p/decompose:Projector.rank:210`
- `Projector.rank@208` — A `p/decompose:_shares:229,246,249,254,260,266,280,281,282,291,292,293,297`
- `Projector.rss@212` — A `p/decompose:_shares:228,244,245,255,261,267,279,290,299,300`
- `_shares@223` — A `p/decompose:decompose:394,409 p/inference:paired_unit_bootstrap:153 p/inference:paired_unit_bootstrap.replicate:173` · I `p/inference:module:39`
- `_components@310` — A `p/decompose:_shares:276`
- `_cached_projector@347` — A `p/decompose:decompose:391`
- `decompose@357` — A `p/cancellation:_both:180,181 p/cancellation:confirm:374 p/stage_d:_decompose_chunk:614,619 p/stage_d_audit:run_audit:90,101,110,117,122,157,160,166 t/test_stage_d:test_apparently_distinctive_property_driven_by_duration_or_context:168,174 t/test_stage_d:test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode:100,107,113 t/test_stage_d:test_effects_not_separable_with_insufficient_data_are_reported_not_guessed:143,148 t/test_stage_d:test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared:79 t/test_stage_d:test_speaker_by_phoneme_interaction_is_estimated_from_replicated_cells:133,137 t/test_stage_d:test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error:64 t/test_stage_d:test_systematically_missing_measurements_are_reported_as_coverage_bias:160 t/test_stage_d3:test_coverage_denominator_is_the_subset_population:157,160` · I `p/cancellation:module:41 p/stage_d:module:59 p/stage_d_audit:module:19 t/test_stage_d:module:11 t/test_stage_d3:module:12`
- `classify@441` — A `p/stage_d:decompose_features:753 p/stage_d_audit:run_audit:97,119,162,163 t/test_stage_d:test_apparently_distinctive_property_driven_by_duration_or_context:170 t/test_stage_d:test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode:115 t/test_stage_d:test_effects_not_separable_with_insufficient_data_are_reported_not_guessed:144,150 t/test_stage_d:test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared:80 t/test_stage_d:test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error:66 t/test_stage_d3:test_missing_interval_is_never_replaced_by_a_point_estimate:104,106,108` · I `p/stage_d:module:59 p/stage_d_audit:module:19 t/test_stage_d:module:11 t/test_stage_d3:module:12`

### Apelanți — `phonolab/distill.py`

- `_scores@20` — A `p/distill:DistillationResult.fidelity:115 p/distill:distill_teacher:274,275`
- `_weights@29` — A `p/distill:DistillationResult.fidelity:119 p/distill:distill_teacher:278,279`
- `_logits@42` — A `p/distill:_fidelity:178 p/distill:distill_teacher:281`
- `_projection@47` — A `p/distill:DistillationResult.expression:82 p/distill:_projection:51`
- `DistillationResult@55` — A `p/distill:distill_teacher:385` · I `t/test_distill:module:8`
- `DistillationResult.__post_init__@64` — P `p/distill:distill_teacher:385`
- `DistillationResult.expression@81` — P `p/distill:DistillationResult.to_dict:135 p/experiments:extract_student:196,201 t/test_distill:test_phase_trajectory_cross_resolution_distillation:136 t/test_distill:test_train_only_selection_control_and_budget:102`
- `DistillationResult.dependencies@85` — P `p/distill:DistillationResult.predict_logits:91 p/distill:DistillationResult.to_dict:136 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:193 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:72 t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:32`
- `DistillationResult.predict_logits@88` — A `p/distill:DistillationResult.fidelity:118 p/distill:DistillationResult.predict_scores:111 p/distill:distill_teacher:391`
- `DistillationResult.predict_scores@110` — —
- `DistillationResult.fidelity@113` — A `t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:35`
- `DistillationResult.to_decision_rule@121` — A `p/experiments:extract_student:197 t/test_distill:test_train_only_selection_control_and_budget:107`
- `DistillationResult.to_dict@131` — A `p/experiments:extract_student:191 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:62`
- `DistillationResult.from_dict@146` — A `t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:62`
- `_fidelity@164` — A `p/distill:DistillationResult.fidelity:119 p/distill:distill_teacher:395`
- `_normalize@187` — A `p/distill:distill_teacher:346`
- `_fit_sparse@200` — A `p/distill:distill_teacher:356`
- `distill_teacher@242` — A `p/experiments:extract_student:184 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:187 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:59 t/test_distill:test_phase_trajectory_cross_resolution_distillation:131 t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:28 t/test_distill:test_train_only_selection_control_and_budget:84,85,89,91,95,101` · I `p/experiments:module:13 t/test_distill:module:8`
- `distill_teacher.candidates@306` — A `p/distill:distill_teacher:321`

### Apelanți — `phonolab/doctor.py`

- `_check@44` — A `p/doctor:_cupy_checks:418,419,420 p/doctor:run:469,470,471,472,474,475,476`
- `_relative@57` — A `p/doctor:_cupy_checks.fft_check:400 p/doctor:_cupy_checks.kernel_check:411 p/doctor:_joint_parity:213 p/doctor:_matmul_throughput:113 p/doctor:_torch_rfft:75`
- `_frames@62` — A `p/doctor:_cupy_checks.fft_check:396 p/doctor:_torch_rfft:67`
- `_torch_rfft@66` — A `p/doctor:run:469 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:236`
- `_matmul_throughput@94` — A `p/doctor:run:470 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:238`
- `_bandwidth@120` — A `p/doctor:run:471`
- `_row_store@143` — A `p/doctor:run:472`
- `_specimens@166` — A `p/doctor:_joint:191`
- `_joint@187` — A `p/doctor:_joint_parity:205,211 p/doctor:_joint_profile:224`
- `_joint_parity@204` — A `p/doctor:run:474 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:240`
- `_joint_profile@223` — A `p/doctor:run:475`
- `_research_end_to_end@240` — A `p/doctor:run:476 t/test_research_audit:test_doctor_checks_the_complete_research_path_on_the_simulated_device:461 t/test_research_audit:test_doctor_research_check_fails_on_a_software_error:473`
- `_fft_pipeline@315` — A `p/doctor:_cupy_checks.pipeline_check:416 p/doctor:run:491 t/test_pipeline_overlap:test_doctor_measures_the_pipeline_on_a_simulated_device:260`
- `_incremental_fourier@344` — A `p/doctor:run:495 t/test_incremental:test_doctor_reports_incremental_fourier_on_the_cpu:177`
- `_cupy_checks@379` — A `p/doctor:run:484`
- `_cupy_checks.fft_check@394` — R `p/doctor:_cupy_checks:418`
- `_cupy_checks.kernel_check@406` — R `p/doctor:_cupy_checks:419`
- `_cupy_checks.pipeline_check@414` — R `p/doctor:_cupy_checks:420`
- `run@423` — A `p/cli:main:713 t/test_maxwell:test_doctor_without_cuda_records_no_verdict:211` · I `p/cli:main:712 t/test_maxwell:test_doctor_without_cuda_records_no_verdict:209`

### Apelanți — `phonolab/end_to_end.py`

- `JointConfig@64` — A `b/decision_audit:audit:73 b/objective_audit:main:62 b/optimizer_benchmark:module:123 p/doctor:_joint:193 p/end_to_end:_prepare:2163 p/end_to_end:_train:2619,2620 p/jointbench:run:208,222 p/research:Experiment._joint_models:484 t/test_end_to_end:_prepared:295 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:86 t/test_end_to_end:test_checkpoint_resume_is_exact:183,185,186,193 t/test_end_to_end:test_checkpoints_written_before_new_options_existed_still_resume:200,202,208,212 t/test_end_to_end:test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial:140 t/test_end_to_end:test_float32_precision_is_verified_against_float64:248 t/test_end_to_end:test_group_fit_equals_separate_fits_and_shares_inputs:433 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:468 t/test_end_to_end:test_group_fit_without_cache_is_identical:456,457 t/test_end_to_end:test_joint_cuda_matches_cpu_on_a_small_float64_fit:129 t/test_end_to_end:test_joint_gradient_follows_exact_fourier_ast_and_shared_law:67 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:222 t/test_end_to_end:test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume:507,512,513,517 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:102 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:280,282 t/test_end_to_end:test_training_trajectory_does_not_depend_on_the_micro_batch_size:386,387 t/test_gradient_audit:prepared:63 t/test_gradient_audit:test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training:167 t/test_gradient_audit:test_gradient_verification_never_changes_the_trained_coefficients:257 t/test_gradient_audit:test_pair_aggregation_option_lies_between_mean_and_worst_pair:246,247 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:84 t/test_hardware_remediation:test_auto_precision_keeps_training_bit_identical_when_float32_passes:93,94 t/test_hardware_remediation:test_auto_precision_rejects_float32_when_only_the_features_disagree:46 t/test_hardware_remediation:test_explicit_float32_is_kept_but_a_failed_probe_is_reported:55 t/test_hardware_remediation:test_joint_fit_accepts_read_only_inputs_everywhere:143 t/test_hardware_remediation:test_precision_probe_is_not_vacuous_at_the_zero_decision:37 t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:91,94,95,98 t/test_optimizer_audit:test_a_constant_decision_is_never_reported_as_converged:134,141 t/test_optimizer_audit:test_adaptive_budget_learning_rate_and_coverage_are_recorded:111,112 t/test_optimizer_audit:test_complex_outputs_get_a_quadratic_decision_by_default:71 t/test_optimizer_audit:test_legacy_checkpoints_resume_only_under_their_own_schedule:155,162,165 t/test_optimizer_audit:test_many_classes_learn_a_useful_decision:172 t/test_optimizer_audit:test_no_restart_and_no_stop_before_the_epoch_gate:95,103 t/test_optimizer_audit:test_non_informative_data_does_not_produce_a_useful_decision:181 t/test_optimizer_audit:test_random_phase_classes_need_the_quadratic_decision:87,88 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:99 t/test_research_audit:test_feature_methods_have_one_return_shape_each:139 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:80 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:72 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:113` · I `b/decision_audit:module:31 b/optimizer_benchmark:module:27 p/doctor:_joint:189 p/jointbench:run:184 p/research:Experiment._joint_models:405 t/test_end_to_end:module:7 t/test_gradient_audit:module:10 t/test_hardware_remediation:module:22 t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:85 t/test_optimizer_audit:module:11 t/test_research_audit:module:27`
- `JointConfig.__post_init__@150` — P `b/decision_audit:audit:73 b/objective_audit:main:62 b/optimizer_benchmark:module:123 p/doctor:_joint:193 p/end_to_end:_prepare:2163 p/end_to_end:_train:2619,2620 p/jointbench:run:208,222 p/research:Experiment._joint_models:484 t/test_end_to_end:_prepared:295 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:86 t/test_end_to_end:test_checkpoint_resume_is_exact:183,185,186,193 t/test_end_to_end:test_checkpoints_written_before_new_options_existed_still_resume:200,202,208,212 t/test_end_to_end:test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial:140 t/test_end_to_end:test_float32_precision_is_verified_against_float64:248 t/test_end_to_end:test_group_fit_equals_separate_fits_and_shares_inputs:433 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:468 t/test_end_to_end:test_group_fit_without_cache_is_identical:456,457 t/test_end_to_end:test_joint_cuda_matches_cpu_on_a_small_float64_fit:129 t/test_end_to_end:test_joint_gradient_follows_exact_fourier_ast_and_shared_law:67 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:222 t/test_end_to_end:test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume:507,512,513,517 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:102 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:280,282 t/test_end_to_end:test_training_trajectory_does_not_depend_on_the_micro_batch_size:386,387 t/test_gradient_audit:prepared:63 t/test_gradient_audit:test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training:167 t/test_gradient_audit:test_gradient_verification_never_changes_the_trained_coefficients:257 t/test_gradient_audit:test_pair_aggregation_option_lies_between_mean_and_worst_pair:246,247 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:84 t/test_hardware_remediation:test_auto_precision_keeps_training_bit_identical_when_float32_passes:93,94 t/test_hardware_remediation:test_auto_precision_rejects_float32_when_only_the_features_disagree:46 t/test_hardware_remediation:test_explicit_float32_is_kept_but_a_failed_probe_is_reported:55 t/test_hardware_remediation:test_joint_fit_accepts_read_only_inputs_everywhere:143 t/test_hardware_remediation:test_precision_probe_is_not_vacuous_at_the_zero_decision:37 t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:91,94,95,98 t/test_optimizer_audit:test_a_constant_decision_is_never_reported_as_converged:134,141 t/test_optimizer_audit:test_adaptive_budget_learning_rate_and_coverage_are_recorded:111,112 t/test_optimizer_audit:test_complex_outputs_get_a_quadratic_decision_by_default:71 t/test_optimizer_audit:test_legacy_checkpoints_resume_only_under_their_own_schedule:155,162,165 t/test_optimizer_audit:test_many_classes_learn_a_useful_decision:172 t/test_optimizer_audit:test_no_restart_and_no_stop_before_the_epoch_gate:95,103 t/test_optimizer_audit:test_non_informative_data_does_not_produce_a_useful_decision:181 t/test_optimizer_audit:test_random_phase_classes_need_the_quadratic_decision:87,88 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:99 t/test_research_audit:test_feature_methods_have_one_return_shape_each:139 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:80 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:72 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:113`
- `JointConfig.rows_per_update@211` — —
- `JointConfig.to_dict@214` — A `p/end_to_end:_train:2619,2620`
- `_TorchArray@222` — A `p/end_to_end:_Engine._evaluate_features:1444 p/end_to_end:_representation:2044 t/test_end_to_end:test_cubic_interpolation_is_exact_on_grid_and_c1_in_position:233` · I `t/test_end_to_end:module:7`
- `_TorchArray.__init__@230` — P `p/end_to_end:_Engine._evaluate_features:1444 p/end_to_end:_representation:2044 t/test_end_to_end:test_cubic_interpolation_is_exact_on_grid_and_c1_in_position:233`
- `_TorchArray.asarray@238` — A `p/end_to_end:_TorchArray.maximum:278`
- `_TorchArray.linspace@249` — —
- `_TorchArray.concatenate@252` — —
- `_TorchArray.stack@255` — —
- `_TorchArray.norm@258` — —
- `_TorchArray.clip@261` — —
- `_TorchArray.take_along_axis@264` — —
- `_TorchArray.matmul@267` — —
- `_TorchArray.einsum@271` — —
- `_TorchArray.maximum@277` — —
- `_TorchArray.diagonal@280` — A `p/end_to_end:_TorchArray.trace:284`
- `_TorchArray.trace@283` — —
- `_TorchArray.imag@286` — —
- `_TorchArray.__getattr__@289` — —
- `_matmul@294` — A `p/end_to_end:_axis_warp:323,324 p/end_to_end:_law:390,393,399,400`
- `_stats@298` — A `p/end_to_end:_law:375`
- `_axis_warp@318` — A `p/end_to_end:_law:377,380`
- `_linear_sample@332` — R `p/end_to_end:_law:371`
- `_cubic_sample@344` — A `t/test_end_to_end:test_cubic_interpolation_is_exact_on_grid_and_c1_in_position:236,241,242` · R `p/end_to_end:_law:371` · I `t/test_end_to_end:module:7`
- `_law@370` — A `p/end_to_end:JointTransform.apply:418 p/end_to_end:_Member._shard:1106`
- `JointTransform@410` — A `p/end_to_end:_finish_evaluation:3212` · I `p/recognize:RecognizerModel.score_inputs:392 t/test_end_to_end:module:7`
- `JointTransform.apply@413` — —
- `JointTransform.to_dict@422` — —
- `JointTransform.from_dict@426` — A `p/recognize:RecognizerModel.score_inputs:394 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:92`
- `JointFit@442` — A `p/end_to_end:_finish_evaluation:3212`
- `tapered_pcm_frames@449` — A `p/jointbench:build:77 p/research:Experiment._joint_models:458 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:120` · I `p/jointbench:build:72 p/research:Experiment._joint_models:405 t/test_end_to_end:module:7`
- `_torch_evaluate@473` — A `p/end_to_end:_Member._shard:1108`
- `_torch_evaluate.evaluate@476` — A `p/end_to_end:_torch_evaluate:494 p/end_to_end:_torch_evaluate.evaluate:487`
- `_torch_model_features@497` — A `p/end_to_end:_Member._shard:1109`
- `smooth_worst@508` — A `p/end_to_end:_decision_worst_pair:768 p/end_to_end:_representation_terms:726,727 t/test_end_to_end:test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair:481,483` · I `t/test_end_to_end:test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair:478`
- `_torch_devices@533` — A `p/end_to_end:_prepare:2164 t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:88 t/test_maxwell:test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly:77,81 t/test_research_audit:test_doctor_checks_the_complete_research_path_on_the_simulated_device:460 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:428` · R `t/test_research_audit:test_doctor_checks_the_complete_research_path_on_the_simulated_device:459 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:427` · I `t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:85 t/test_maxwell:test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly:74`
- `_apply_hardware_profile@584` — A `p/end_to_end:_prepare:2165 t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:91,94,95,98` · I `t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:85`
- `_pair_indices@602` — A `p/end_to_end:_Engine.__init__:1295`
- `_select_rows@612` — A `p/end_to_end:_Engine.__init__:1213`
- `_nested_variance@640` — A `p/end_to_end:_Engine.terms:1487,1489,1491`
- `tied_extreme@670` — A `p/end_to_end:_Engine.terms:1481,1482 t/test_gradient_audit:test_tied_extreme_is_exact_and_shares_the_subgradient_between_ties:73,93 t/test_gradient_audit:test_tied_extreme_subgradient_does_not_depend_on_class_order:102,104` · I `t/test_gradient_audit:module:10`
- `_class_geometry@690` — A `p/end_to_end:_representation_terms:714`
- `_representation_terms@701` — A `p/end_to_end:_Engine.terms:1532 t/test_gradient_audit:test_pair_aggregation_option_lies_between_mean_and_worst_pair:242,243` · I `t/test_gradient_audit:test_pair_aggregation_option_lies_between_mean_and_worst_pair:234`
- `_decision_worst_pair@747` — A `p/end_to_end:_Engine.terms:1538 t/test_end_to_end:test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair:490` · I `t/test_end_to_end:test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair:478`
- `_RowStore@775` — A `p/doctor:_row_store:151 p/end_to_end:_Engine.build_store:1365 t/test_maxwell:_staging_run:174` · R `t/test_hardware_remediation:_store:106` · I `p/doctor:_row_store:145 t/test_maxwell:_staging_run:168`
- `_RowStore.__init__@784` — P `p/doctor:_row_store:151 p/end_to_end:_Engine.build_store:1365 t/test_maxwell:_staging_run:174`
- `_RowStore._dtype@807` — A `p/end_to_end:_RowStore._to_tensor:814,816 p/end_to_end:_RowStore.fetch:839,841`
- `_RowStore._to_tensor@812` — A `p/end_to_end:_RowStore.__init__:799`
- `_RowStore.fetch@832` — A `p/doctor:_row_store:155 t/test_maxwell:_staging_run:179`
- `_RowStore._pin@875` — A `p/end_to_end:_RowStore.fetch:859`
- `SpillPool@879` — A `p/research:Experiment._joint_models:444 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:272` · I `p/research:Experiment._joint_models:405 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:268`
- `SpillPool.__init__@889` — P `p/research:Experiment._joint_models:444 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:272`
- `SpillPool.append@897` — A `p/research:Experiment._joint_models:452,458 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:274,275`
- `SpillPool.result@919` — A `p/research:Experiment._joint_models:471 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:276`
- `SpillPool.report@930` — A `p/research:Experiment._joint_models:486 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:277`
- `SpillPool.close@933` — A `p/research:Experiment._joint_models:489 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:285`
- `_host@944` — A `p/end_to_end:SpillPool.append:910,915`
- `_record_batches@948` — A `b/objective_audit:main:71 p/end_to_end:_Engine.__init__:1265 p/end_to_end:_plan:2437 p/end_to_end:_probe_learning_rate:2490 p/end_to_end:_train:2670,2700 t/test_end_to_end:test_all_rows_are_visited_with_record_preserving_batches:161,168` · I `t/test_end_to_end:test_all_rows_are_visited_with_record_preserving_batches:155`
- `_group_of@1003` — A `p/end_to_end:_Member.clamp:1143 p/end_to_end:_optimizer:1652 p/end_to_end:_update:2890,2902`
- `_block_of@1014` — A `p/end_to_end:_gradient_checks:1779,1789 p/end_to_end:_update:2903`
- `_Member@1018` — A `p/end_to_end:_prepare:2185`
- `_Member.__init__@1019` — P `p/end_to_end:_prepare:2185`
- `_Member._new@1080` — A `p/end_to_end:_Member.__init__:1054,1059,1060,1061,1063,1066,1067,1069`
- `_Member.shard_features@1091` — —
- `_Member.shard_features_with_spectra@1095` — —
- `_Member._shard@1099` — A `p/end_to_end:_Member.shard_features:1093 p/end_to_end:_Member.shard_features_with_spectra:1097`
- `_Member.logits@1112` — —
- `_Member.snapshot@1119` — —
- `_Member.restore@1125` — —
- `_Member.all_parameters@1132` — A `p/end_to_end:_Member.restore:1127 p/end_to_end:_Member.snapshot:1120`
- `_Member.clamp@1140` — —
- `_data_identity@1151` — A `p/end_to_end:_Engine.__init__:1347`
- `_Engine@1164` — A `p/end_to_end:_prepare:2167`
- `_Engine.__init__@1167` — P `p/end_to_end:_prepare:2167`
- `_Engine.__init__.encode@1225` — A `p/end_to_end:_Engine.__init__:1231,1232`
- `_Engine.__init__.balanced@1282` — A `p/end_to_end:_Engine.__init__:1289`
- `_Engine._tensors@1351` — A `p/end_to_end:_Engine.__init__:1349`
- `_Engine.build_store@1361` — A `p/end_to_end:_prepare:2193`
- `_Engine.share_inputs@1368` — A `p/end_to_end:_prepare:2216,2225`
- `_Engine.fetch_inputs@1381` — A `p/end_to_end:_Engine._evaluate_features:1445`
- `_Engine._fetch_inputs@1401` — A `p/end_to_end:_Engine.fetch_inputs:1384,1391`
- `_Engine.features@1415` — A `p/end_to_end:_Engine.all_features:1634 p/end_to_end:_Engine.batch_objective:1594,1600,1607,1620`
- `_Engine.features_with_pcm@1419` — —
- `_Engine.features_with_spectra@1431` — —
- `_Engine._evaluate_features@1436` — A `p/end_to_end:_Engine.features:1417 p/end_to_end:_Engine.features_with_pcm:1428 p/end_to_end:_Engine.features_with_spectra:1433`
- `_Engine.terms@1460` — A `p/end_to_end:_Engine.batch_objective:1595,1601,1610,1614`
- `_Engine.total@1544` — A `p/end_to_end:_Engine.batch_objective:1596,1602,1611,1615`
- `_Engine.chunks@1550` — A `p/end_to_end:_Engine.all_features:1634 p/end_to_end:_Engine.batch_objective:1591 p/end_to_end:_prepare:2199`
- `_Engine.batch_objective@1566` — A `p/end_to_end:_Engine.evaluate:1629`
- `_Engine.evaluate@1627` — —
- `_Engine.all_features@1632` — —
- `_optimizer@1641` — A `p/end_to_end:_probe_learning_rate.trial:2497 p/end_to_end:_restart:2832 p/end_to_end:_train:2646,2667,2692 t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:63 t/test_optimizer_audit:test_restart_decay_is_applied_once:43` · I `t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:57 t/test_optimizer_audit:test_restart_decay_is_applied_once:36`
- `_schedule@1674` — A `p/end_to_end:_train:2678,2710`
- `_save_checkpoint@1684` — A `p/end_to_end:_train:2786,2789`
- `_load_checkpoint@1692` — A `p/end_to_end:_train:2613`
- `_is_oom@1696` — A `p/end_to_end:_prepare_rest:2373 p/end_to_end:_update.accumulate:2859`
- `_compare_directional@1708` — A `p/end_to_end:_gradient_checks:1806,1826,1855 t/test_gradient_audit:test_directional_comparison_separates_kinks_from_wrong_gradients:127,129,133,137,142,145` · I `t/test_gradient_audit:module:10`
- `_gradient_checks@1757` — A `p/end_to_end:_verify_gradients:1885 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group.selective:96 t/test_research_audit:test_feature_methods_have_one_return_shape_each.spy:135` · R `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:90 t/test_research_audit:test_feature_methods_have_one_return_shape_each:128`
- `_gradient_checks.objective@1767` — A `p/end_to_end:_gradient_checks.along:1821 p/end_to_end:_gradient_checks.at:1802 p/end_to_end:_gradient_checks.perturbed:1851`
- `_gradient_checks.at@1798` — R `p/end_to_end:_gradient_checks:1806`
- `_gradient_checks.along@1816` — R `p/end_to_end:_gradient_checks:1826`
- `_gradient_checks.perturbed@1837` — R `p/end_to_end:_gradient_checks:1855`
- `_gradient_checks.perturbed.patched@1842` — R `p/end_to_end:_gradient_checks.perturbed:1848`
- `_verify_gradients@1861` — A `p/end_to_end:_finish_evaluation:3142,3144 p/end_to_end:_prepare_rest:2396,2398 t/test_gradient_audit:test_verification_restores_every_coefficient_bit_for_bit:156` · I `t/test_gradient_audit:module:10`
- `gradient_verification_summary@1899` — A `p/end_to_end:_finish_evaluation:3148`
- `representation_report@1919` — A `p/end_to_end:_representation:2051,2053 t/test_end_to_end:test_representation_report_detects_separation_and_speaker_leakage:261 t/test_gradient_audit:test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average:223,224` · I `t/test_end_to_end:module:7 t/test_gradient_audit:test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average:218`
- `pair_changes@1975` — A `p/end_to_end:_finish_evaluation:3124 t/test_gradient_audit:test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average:226` · I `t/test_gradient_audit:test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average:218`
- `_invariance@1998` — A `p/end_to_end:_finish_evaluation:3137`
- `_representation@2024` — A `p/end_to_end:_finish_evaluation:3106,3122`
- `fit_joint@2061` — A `b/decision_audit:audit:70 b/optimizer_benchmark:run:88 p/doctor:_joint:195 p/jointbench:run:221 t/test_end_to_end:fit:58 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:109 t/test_gradient_audit:test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training:165 t/test_gradient_audit:test_gradient_verification_never_changes_the_trained_coefficients:255 t/test_research_audit:test_feature_methods_have_one_return_shape_each:142 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:115` · R `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:108 t/test_research_audit:test_feature_methods_have_one_return_shape_each:140 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:72 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:119` · I `b/decision_audit:module:31 b/optimizer_benchmark:module:27 p/doctor:_joint:189 p/jointbench:run:184 t/test_end_to_end:module:7 t/test_gradient_audit:module:10 t/test_research_audit:module:27`
- `_EveryFormulaFailed@2077` — A `p/end_to_end:_prepare:2190,2228 p/end_to_end:_prepare_rest:2405` · R `p/end_to_end:fit_joint_many:2113`
- `_EveryFormulaFailed.__init__@2080` — P `p/end_to_end:_prepare:2190,2228 p/end_to_end:_prepare_rest:2405`
- `fit_joint_many@2085` — A `p/end_to_end:fit_joint:2071 p/jointbench:run:207 p/research:Experiment._joint_models:478 t/test_end_to_end:_fit_many:424 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:219` · R `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:100,104 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:79` · I `p/jointbench:run:203 p/research:Experiment._joint_models:405 t/test_end_to_end:module:7 t/test_research_audit:module:27`
- `_prepare@2158` — A `b/objective_audit:main:63 p/end_to_end:fit_joint_many:2108 t/test_end_to_end:_prepared:292 t/test_gradient_audit:prepared:61` · I `t/test_end_to_end:_prepared:289 t/test_gradient_audit:module:10`
- `_prepare.isolate@2175` — A `p/end_to_end:_prepare:2187,2222` · R `p/end_to_end:_prepare:2230`
- `_initialize_member@2233` — A `p/end_to_end:_prepare:2220`
- `_set_precision@2275` — A `p/end_to_end:_finish:2989,3001 p/end_to_end:_precision_probe:2295,2298 p/end_to_end:_prepare_rest:2332`
- `_precision_probe@2282` — A `p/end_to_end:_finish:2985 p/end_to_end:_prepare_rest:2327 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients.probe:67` · R `t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:63`
- `_prepare_rest@2320` — A `p/end_to_end:_prepare:2229`
- `_plan@2429` — A `p/end_to_end:_train:2590`
- `_probe_learning_rate@2476` — A `p/end_to_end:_train:2655`
- `_probe_learning_rate.trial@2494` — A `p/end_to_end:_probe_learning_rate:2515,2526,2528`
- `_probe_learning_rate.best@2509` — A `p/end_to_end:_probe_learning_rate:2521,2532`
- `_coverage@2542` — A `p/end_to_end:_train:2798`
- `_coverage.summary@2549` — A `p/end_to_end:_coverage:2556`
- `_train@2579` — A `b/objective_audit:main:75 p/end_to_end:fit_joint_many:2122`
- `_train.fail@2583` — A `p/end_to_end:_train:2658,2722,2746`
- `_accumulate_average@2801` — A `p/end_to_end:_train:2720`
- `_restart@2815` — A `p/end_to_end:_train:2763,2781 t/test_optimizer_audit:test_restart_decay_is_applied_once:44,45` · I `t/test_optimizer_audit:test_restart_decay_is_applied_once:36`
- `_update@2839` — A `p/end_to_end:_probe_learning_rate.trial:2503 p/end_to_end:_train:2677,2717 t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:65 t/test_optimizer_audit:test_restart_decay_is_applied_once:48` · I `t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:57 t/test_optimizer_audit:test_restart_decay_is_applied_once:36`
- `_update.accumulate@2852` — A `p/end_to_end:_update:2883 p/end_to_end:_update.closure:2874`
- `_update.closure@2872` — R `p/end_to_end:_update:2877`
- `_payload@2948` — A `p/end_to_end:_train:2786,2789`
- `_finish@2967` — A `p/end_to_end:fit_joint_many:2142`
- `_thin@3004` — A `p/end_to_end:_finish_evaluation:3157`
- `_decision_is_constant@3012` — A `p/end_to_end:_convergence:3071 p/end_to_end:_finish_evaluation:3118`
- `_convex_decision@3022` — A `p/end_to_end:_finish_evaluation:3113,3119`
- `_convergence@3060` — A `p/end_to_end:_finish_evaluation:3169`
- `engine_default_plateau@3095` — A `p/end_to_end:_convergence:3073`
- `_finish_evaluation@3099` — A `p/end_to_end:_finish:2997 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients.spy:79` · R `t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:75`

### Apelanți — `phonolab/enumerate.py`

- `_Key@20` — A `p/enumerate:FormulaSpace.__init__:113 p/enumerate:FormulaSpace._add:169 p/enumerate:FormulaSpace._rank_group:218` · R `p/enumerate:FormulaSpace.__init__:104,105,106,137`
- `_Rule@29` — A `p/enumerate:FormulaSpace.__init__:119 p/enumerate:FormulaSpace._add:178 p/enumerate:FormulaSpace._rank_group:225`
- `_Group@37` — A `p/enumerate:FormulaSpace._group:149` · R `p/enumerate:FormulaSpace.__init__:104`
- `_Group.append@45` — A `p/enumerate:FormulaSpace._add:178`
- `_pair_rank@53` — A `p/enumerate:FormulaSpace._rank_group:231 p/enumerate:_pair_unrank:62,64`
- `_pair_unrank@57` — A `p/enumerate:FormulaSpace._unrank_group:197`
- `FormulaSpace@67` — A `p/distill:distill_teacher:286 p/research:_space:895 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:57 t/test_symbolic:test_implicit_many_component_search:98 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:131,132,138 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:74,76,85` · I `p/distill:module:12 p/research:module:22 t/test_simplify:module:4 t/test_symbolic:module:5`
- `FormulaSpace.__init__@74` — P `p/distill:distill_teacher:286 p/research:_space:895 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:57 t/test_symbolic:test_implicit_many_component_search:98 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:131,132,138 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:74,76,85`
- `FormulaSpace._group@147` — A `p/enumerate:FormulaSpace.__init__:114 p/enumerate:FormulaSpace._add:178`
- `FormulaSpace._add@153` — A `p/enumerate:FormulaSpace.__init__:124,134`
- `FormulaSpace.unrank@180` — A `p/enumerate:FormulaSpace.iter:238 t/test_symbolic:test_implicit_many_component_search:101`
- `FormulaSpace._unrank_group@186` — A `p/enumerate:FormulaSpace._unrank_group:194,200 p/enumerate:FormulaSpace.unrank:184`
- `FormulaSpace.rank@202` — A `p/distill:distill_teacher.candidates:311 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:64 t/test_symbolic:test_implicit_many_component_search:101 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:135 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:79,82,83`
- `FormulaSpace._rank_group@210` — A `p/enumerate:FormulaSpace._rank_group:213 p/enumerate:FormulaSpace.rank:205`
- `FormulaSpace.iter@234` — A `p/enumerate:FormulaSpace.__iter__:241 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:75,77`
- `FormulaSpace.__iter__@240` — —
- `FormulaSpace.coverage@243` — A `t/test_symbolic:test_implicit_many_component_search:102 t/test_symbolic:test_typed_rank_unrank_resume_and_explicit_equivalence:84,86`

### Apelanți — `phonolab/events.py`

- `_piece_scatter@209` — A `p/events:_components:346`
- `_thirds@228` — A `p/events:_components:366`
- `_independent@236` — A `p/events:_bands:454 p/events:_components:336 p/harmonics:_effective:441 p/harmonics:_phase_locking:486 p/harmonics:subinterval_table:547` · I `p/harmonics:_effective:429 p/harmonics:_phase_locking:481 p/harmonics:subinterval_table:521`
- `_directions@246` — A `p/events:_components:355,356`
- `_wrap@272` — A `p/events:_coherent_test:1235 p/events:_long_window_prediction:1143 p/events:_phase_residuals:282 p/events:_trajectory_test:1169`
- `_phase_residuals@276` — A `p/events:_components:357 p/events:group_relations:884 p/events:pair_relations:693,694 p/harmonics:_effective:449 p/trajectory:phase_properties:944` · I `p/harmonics:_effective:429 p/trajectory:phase_properties:939`
- `_sd_points@285` — A `p/events:_coherent_test:1200,1201 p/events:_components:335 p/events:_crossings:407,408 p/events:_long_window_prediction:1111,1112 p/events:group_series:758 p/events:pair_relations:680,681 p/harmonics:_effective:440 p/trajectory:component_dynamics:1029 p/trajectory:pair_dynamics:1160,1161 p/trajectory:pair_series:1086,1087` · I `p/harmonics:_effective:429 p/trajectory:component_dynamics:1021 p/trajectory:pair_dynamics:1154 p/trajectory:pair_series:1084`
- `_band_index@291` — A `p/events:_components:360`
- `_components@300` — A `p/events:segment_events:509`
- `_split@386` — A `p/events:_crossings:400 p/events:entry_dynamics:1585`
- `_common@392` — A `p/events:_crossings:403 p/events:pair_relations:665 p/events:relation_trajectories:1033`
- `_crossings@397` — A `p/events:_components:382`
- `_clusters@419` — A `p/events:segment_events:512`
- `_bands@438` — A `p/events:segment_events:507`
- `_empty_entry@472` — A `p/events:segment_events:500`
- `segment_events@483` — A `p/events:measure_events:548,551,556`
- `measure_events@540` — A `p/phase_audit:phase_sensitivity:289 p/resolution_study:empirical_coverage:153,169,173 p/stage_d:_events_source:133 p/stage_d_audit:d2_checks:283 p/uncertainty:perturbation_sensitivity:254 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:388 t/test_stage_d2:_components:76 t/test_stage_d2:test_cross_resolution_correspondence_is_physical_not_by_rank:156 t/test_stage_d2:test_crossing_components_lose_their_certain_rank_but_stay_measured:283 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:110 t/test_stage_d2:test_every_component_is_measured_without_a_rank_cap:377 t/test_stage_d2:test_relative_phase_is_distinctive_and_time_shift_invariant:170,178 t/test_stage_d2:test_spectral_shape_without_peaks_is_seen_by_the_band_family:129 t/test_stage_d4:_events:23 t/test_stage_d5:_features:19` · I `p/phase_audit:module:55 p/resolution_study:empirical_coverage:130 p/stage_d:module:60 p/stage_d_audit:d2_checks:251 p/uncertainty:module:41 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:377 t/test_stage_d2:module:16 t/test_stage_d4:module:13 t/test_stage_d5:module:11`
- `parse_feature@561` — A `p/coverage:family_key:73 p/coverage:states_with_exclusion:63 p/coverage:window_s:53 p/events:feature_units:1885 p/events:implied_absent:1857 p/events:parse_feature:566 p/grammar:_members:573 p/grammar:_typed:679 p/grammar:ambiguity:1307 p/grammar:chain_events:375 p/grammar:dependence_group:704 p/grammar:generate:159 p/grammar:input_correlation:910 p/grammar:inventory:326 p/grammar:se_name:130 p/stage_d:EventSet.column:200 p/stage_d:analyze:2507,2508,2674,2675,2685 p/stage_d:family_of:880 p/uncertainty:family:54 p/uncertainty:status_of:73 t/test_stage_d2:test_grammar_respects_units_scales_and_has_no_fixed_span:336 t/test_stage_d4:test_many_to_one_correspondence_is_kept_as_a_group:259 t/test_stage_d4:test_relations_of_three_components_spacing_ratio:187` · I `p/coverage:module:31 p/grammar:module:69 p/stage_d:module:60 p/stage_d:EventSet.column:193 p/uncertainty:module:41 t/test_stage_d2:module:16 t/test_stage_d4:module:13`
- `_detrended@597` — A `p/events:group_relations:880,881,948,953 p/events:pair_relations:682,685`
- `_corr@601` — —
- `_order3@607` — A `p/events:group_relations:846 p/events:pair_relations:653 t/test_stage_d4:test_event_order_is_tri_state_with_censoring:208,209,210,211,212,214` · I `t/test_stage_d4:module:13`
- `_events_of@625` — A `p/events:group_relations:839 p/events:pair_relations:651`
- `pair_relations@641` — A `p/events:segment_features.relation:1662 t/test_stage_d2:test_pair_relations_use_common_frames_only:389` · I `t/test_stage_d2:module:16`
- `_common_all@717` — A `p/events:_group_check:1295 p/events:group_series:750`
- `_worst_sd@726` — A `p/events:group_series:776,780,795,804`
- `group_series@733` — A `p/events:group_relations:864 p/events:relation_trajectories:1043`
- `group_relations@808` — A `p/events:segment_features:1710`
- `group_candidates@963` — A `p/events:relation_trajectories:1040 p/events:segment_features:1701`
- `relation_trajectories@1019` — —
- `_spans_overlap@1067` — A `p/events:_group_check:1295,1307`
- `_required_window@1072` — A `p/events:_coherent_test:1199,1213 p/events:entry_window:1082`
- `entry_window@1080` — A `p/events:entry_dynamics:1588 p/events:relation_trajectories:1031 p/events:segment_features:1646,1776,1778 p/stage_d:analyze:2562` · I `p/stage_d:module:60`
- `_window_shape@1085` — A `p/events:_long_window_prediction:1120`
- `_long_window_prediction@1097` — A `p/events:_trajectory_test:1156`
- `_trajectory_test@1151` — A `p/events:_group_check:1273 p/events:_match:1411`
- `_verdict@1174` — A `p/events:_group_check:1275,1302,1304 p/events:_match:1413`
- `_coherent_test@1181` — A `p/events:_group_check:1297`
- `_group_check@1246` — A `p/events:_group_state:1332 p/events:_match:1444`
- `_group_state@1329` — A `t/test_stage_d5:test_group_correspondence_is_validated_physically:212,214,216,219,222,225,227` · I `t/test_stage_d5:test_group_correspondence_is_validated_physically:206`
- `_interpretations@1336` — A `p/events:_match:1473`
- `_match@1359` — A `p/events:segment_features:1775 t/test_stage_d2:test_cross_resolution_correspondence_is_physical_not_by_rank:146,152 t/test_stage_d5:test_only_valid_groups_give_group_relations:235` · I `t/test_stage_d2:module:16 t/test_stage_d5:test_only_valid_groups_give_group_relations:231`
- `_match.root@1459` — A `p/events:_match:1466,1469`
- `_power_mean@1524` — A `p/events:segment_features:1808,1815,1839`
- `_doubtful@1530` — A `p/events:segment_features:1649`
- `selections@1540` — A `p/events:segment_features:1650`
- `_trajectory_table@1572` — A `p/events:entry_dynamics:1585`
- `entry_dynamics@1580` — A `p/events:relation_trajectories:1028 p/events:segment_features:1633 p/resolution_study:empirical_coverage.located:139 t/test_stage_d4:test_component_table_slopes_are_the_gls_values:301 t/test_stage_d4:test_gls_slope_standard_errors_are_calibrated_on_the_real_chain:71 t/test_stage_d4:test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds:621` · I `p/resolution_study:empirical_coverage:130 t/test_stage_d4:module:13`
- `_edge_bounds@1603` — A `p/events:entry_dynamics:1596`
- `segment_features@1620` — A `p/phase_audit:phase_sensitivity:289 p/stage_d:collect_events:418 p/stage_d_audit:d2_checks:283 p/uncertainty:perturbation_sensitivity:254 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:388 t/test_stage_d2:test_cross_resolution_correspondence_is_physical_not_by_rank:156 t/test_stage_d2:test_crossing_components_lose_their_certain_rank_but_stay_measured:287 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:110 t/test_stage_d2:test_every_component_is_measured_without_a_rank_cap:377 t/test_stage_d2:test_relative_phase_is_distinctive_and_time_shift_invariant:170,178 t/test_stage_d2:test_spectral_shape_without_peaks_is_seen_by_the_band_family:129 t/test_stage_d4:test_approach_and_separation_of_two_components:164 t/test_stage_d4:test_co_rising_components_and_ratio_of_frequency_slopes:174 t/test_stage_d4:test_frequency_glide_derivatives_and_located_extremes:140 t/test_stage_d4:test_group_delay_of_a_stationary_component_is_near_zero_and_stored:284 t/test_stage_d4:test_interruptions_of_a_component_are_measured:151 t/test_stage_d4:test_many_to_one_correspondence_is_kept_as_a_group:252,262 t/test_stage_d4:test_one_to_one_correspondence_carries_uncertainty_and_reliability:270 t/test_stage_d4:test_onsets_censored_by_the_interval_are_not_ordered:220,224 t/test_stage_d4:test_phase_jump_is_located:293 t/test_stage_d4:test_relations_of_three_components_spacing_ratio:183 t/test_stage_d4:test_same_aggregates_different_evolution_are_distinguished:128 t/test_stage_d5:_features:19` · I `p/phase_audit:module:55 p/stage_d:module:60 p/stage_d_audit:d2_checks:251 p/uncertainty:module:41 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:377 t/test_stage_d2:module:16 t/test_stage_d4:module:13 t/test_stage_d5:module:11`
- `segment_features.relation@1660` — A `p/events:segment_features:1681,1740`
- `segment_features.emit@1784` — A `p/events:segment_features:1798,1809,1816,1828,1850`
- `segment_features.verification@1789` — A `p/events:segment_features:1805,1812,1818`
- `implied_absent@1854` — —
- `aggregated_unit@1874` — A `p/events:feature_units:1888`
- `feature_units@1883` — A `p/grammar:_members:577 p/grammar:evaluate:1018,1056 p/grammar:generate:276 p/grammar:lazy_coverage:662,666 p/grammar:lazy_families.within.stream:633 p/grammar:scale_of:123 p/uncertainty:status_of:84 t/test_stage_d5:test_indexed_events_reach_the_segment_features_with_units:70` · I `p/grammar:module:69 p/uncertainty:module:41 t/test_stage_d5:module:11`
- `_group_base@1910` — A `p/events:feature_units:1895 p/grammar:se_name:138` · I `p/grammar:module:69`
- `_alt_base@1915` — A `p/events:feature_units:1897 p/grammar:se_name:138` · I `p/grammar:module:69`
- `events_key@1922` — A `p/stage_d:collect_events:384 p/stage_d:eventset_provenance:518` · I `p/stage_d:module:60`
- `_pack@1932` — A `p/events:EventCache.put:2078`
- `_unpack@1947` — A `p/events:EventCache.get:2074`
- `GroupLedger@1957` — A `p/stage_d:collect_events:366` · I `p/stage_d:module:60`
- `GroupLedger.__init__@1969` — P `p/stage_d:collect_events:366`
- `GroupLedger._op@1978` — A `p/events:GroupLedger.finish:2004 p/events:GroupLedger.plan:1992`
- `GroupLedger._set_op@1983` — A `p/events:GroupLedger.begin:2001 p/events:GroupLedger.finish:2006`
- `GroupLedger.plan@1988` — A `p/stage_d:collect_events:368`
- `GroupLedger.begin@2000` — A `p/stage_d:collect_events:369`
- `GroupLedger.finish@2003` — A `p/stage_d:collect_events:431`
- `GroupLedger.cursor@2008` — A `p/events:GroupLedger.set_cursor:2015 p/events:segment_features:1699,1700`
- `GroupLedger.set_cursor@2013` — A `p/events:segment_features:1722,1723`
- `GroupLedger.get@2020` — A `p/events:segment_features:1708`
- `GroupLedger.put@2025` — A `p/events:segment_features:1715`
- `GroupLedger.close@2031` — A `p/stage_d:collect_events:432`
- `events_producer@2040` — A `p/events:EventCache.verify_producer:2069 p/stage_d:eventset_provenance:484` · I `p/stage_d:module:60`
- `EventCache@2049` — A `p/stage_d:collect_events:361` · I `p/stage_d:module:60`
- `EventCache.__init__@2056` — P `p/stage_d:collect_events:361`
- `EventCache.verify_producer@2066` — A `p/stage_d:collect_events:363`
- `EventCache.get@2072` — A `p/stage_d:collect_events:386,416`
- `EventCache.put@2076` — A `p/stage_d:collect_events.save:397`
- `EventCache.count@2080` — A `p/events:EventCache.verify_producer:2069`
- `EventCache.close@2083` — A `p/stage_d:collect_events:430`

### Apelanți — `phonolab/experiments.py`

- `ablate@27` — A `p/cli:main:671` · I `p/cli:main:670`
- `_outer_group@66` — A `p/experiments:nested:89`
- `nested@74` — A `p/cli:main:679` · I `p/cli:main:678`
- `extract_student@127` — A `p/cli:main:687` · I `p/cli:main:686`
- `extract_student.inputs_and_scores@145` — A `p/experiments:extract_student:169,170`
- `extract_student.scalar_proposals@171` — A `p/experiments:extract_student:187`

### Apelanți — `phonolab/export.py`

- `ExportError@27` — A `p/export:_CCompiler.__init__:253,255,259 p/export:_CCompiler.bin:296 p/export:_CCompiler.kind:274 p/export:_CCompiler.operation:432 p/export:_CCompiler.render:444,456 p/export:_CCompiler.source:339,341,357,374 p/export:_affine:606 p/export:_double:99 p/export:_fixed:619,621,623,638,644,652,669,675,695 p/export:export_model:844,850,859 p/export:load_model:53,61,63,67` · R `t/test_export:test_aligned_causal_terms_survive_export:237 t/test_export:test_artifact_policy_requires_explicit_experiment_or_independent_validation:290,297 t/test_export:test_fixed_point_certification_and_integer_evaluation:162,164 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:314 t/test_export:test_native_scope_is_checked:194 t/test_export:test_round_trip:75` · I `t/test_export:module:14`
- `_json@31` — A `p/export:_python:76 p/export:export_model:848`
- `_atomic_write@35` — A `p/export:export_model:860`
- `load_model@48` — A `p/cli:_stream:580 t/test_export:test_aligned_causal_terms_survive_export:229 t/test_export:test_artifact_policy_requires_explicit_experiment_or_independent_validation:293,299 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:309 t/test_export:test_round_trip:67,76 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:112` · I `p/cli:module:15 t/test_export:module:14 t/test_pipeline:module:10`
- `_python@70` — A `p/export:export_model:853`
- `_double@96` — A `p/export:_CCompiler.bin:297,304 p/export:_CCompiler.node:383,386 p/export:_CCompiler.render:459,466,469,471,473,475,505,537,538,549 p/export:_array:113 p/export:_fixed:698,757,758`
- `_c_initializer@103` — A `p/export:_array:113 p/export:_c_background:121 p/export:_fixed:682,684,702`
- `_array@112` — A `p/export:_CCompiler.coefficient:317,325,326 p/export:_CCompiler.render:496`
- `_artifact_string@116` — A `p/export:_CCompiler.render:498 p/export:_fixed:752`
- `_c_background@120` — A `p/export:_CCompiler.render:497 p/export:_fixed:750`
- `_c_scale@124` — A `p/export:_CCompiler.render:481`
- `_c_target@130` — A `p/export:_CCompiler.render:494 p/export:_fixed:741`
- `_c_string@134` — A `p/export:_CCompiler.render:462 p/export:_artifact_string:117 p/export:_fixed:687`
- `_native_shape@240` — A `p/export:_CCompiler.__init__:258 p/export:_fixed:618`
- `_concat_components@244` — A `p/export:_CCompiler.__init__:256 p/export:_concat_components:246 p/export:_fixed:616`
- `_CCompiler@250` — A `p/export:export_model:855`
- `_CCompiler.__init__@251` — P `p/export:export_model:855`
- `_CCompiler.kind@271` — A `p/export:_CCompiler.node:379`
- `_CCompiler.emit@277` — A `p/export:_CCompiler.bin:304 p/export:_CCompiler.coefficient:331 p/export:_CCompiler.node:384,386,389 p/export:_CCompiler.source:346,354,367,370,372`
- `_CCompiler.hop@287` — A `p/export:_CCompiler.coefficient:330 p/export:_CCompiler.render:450 p/export:_CCompiler.source:360`
- `_CCompiler.bin@292` — A `p/export:_CCompiler.source:342`
- `_CCompiler.coefficient@307` — A `p/export:_CCompiler.source:347,358,368`
- `_CCompiler.source@336` — A `p/export:_CCompiler.node:381`
- `_CCompiler.node@376` — A `p/export:_CCompiler.node:388 p/export:_CCompiler.render:435`
- `_CCompiler.operation@394` — A `p/export:_CCompiler.node:389`
- `_CCompiler.render@434` — A `p/export:export_model:855`
- `_kernel@568` — A `p/export:_CCompiler.coefficient:324 p/export:_fixed:645`
- `_affine@579` — A `p/export:_affine:594,597,598 p/export:_fixed:628`
- `_integer_literal@609` — A `p/export:_fixed:688,702`
- `_fixed@613` — A `p/export:export_model:857`
- `export_model@833` — A `p/cli:main:752 p/experiments:extract_student:210 t/test_export:_compile:83 t/test_export:test_aligned_causal_terms_survive_export:229,238 t/test_export:test_artifact_policy_requires_explicit_experiment_or_independent_validation:291,293,298 t/test_export:test_cli_stream_pcm16:246 t/test_export:test_fixed_point_certification_and_integer_evaluation:163,165 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:309,315 t/test_export:test_native_scope_is_checked:195 t/test_export:test_round_trip:66 t/test_hardware_remediation:test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console:172` · I `p/cli:module:15 p/experiments:module:14 t/test_export:module:14 t/test_hardware_remediation:test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console:169`

### Apelanți — `phonolab/failures.py`

- `Rejection@28` — R `p/ast:module:19 p/failures:module:32,36 p/optimize:module:335 t/test_research_audit:test_record_failure_separates_defects_from_rejections:274` · I `p/ast:module:13 p/optimize:module:13 t/test_research_audit:module:28`
- `InsufficientData@32` — A `p/end_to_end:_select_rows:632 p/optimize:_targets:343,348 t/test_research_audit:test_record_failure_separates_defects_from_rejections:268` · R `p/failures:record_failure:85 p/research:module:38` · I `p/end_to_end:module:49 p/optimize:module:13 p/research:module:17 t/test_research_audit:module:28`
- `is_mathematical@40` — A `p/failures:record_failure:84 p/research:Experiment.evaluate_group:669 p/research:Experiment.predict.score:804` · I `p/research:module:17`
- `_frames@44` — A `p/failures:fingerprint:50`
- `fingerprint@48` — A `p/failures:software_error_report:65 t/test_research_audit:test_record_failure_separates_defects_from_rejections:296` · I `t/test_research_audit:module:28`
- `software_error_report@57` — A `p/failures:record_failure:89`
- `record_failure@74` — A `p/research:Experiment._evaluate_joint_group:768,790 p/research:Experiment.evaluate_group:629,693,723 t/test_research_audit:test_record_failure_separates_defects_from_rejections:271,280,287,295` · I `p/research:module:17 t/test_research_audit:module:28`
- `SystematicSoftwareError@98` — A `p/failures:SoftwareErrorMonitor.check:135 p/research:discover:1314` · R `t/test_research_audit:test_record_failure_separates_defects_from_rejections:298` · I `p/research:module:17 t/test_research_audit:module:28`
- `SystematicSoftwareError.__init__@101` — P `p/failures:SoftwareErrorMonitor.check:135 p/research:discover:1314`
- `SoftwareErrorMonitor@109` — A `p/research:Experiment.__init__:145 t/test_research_audit:test_record_failure_separates_defects_from_rejections:266` · I `p/research:module:17 t/test_research_audit:module:28`
- `SoftwareErrorMonitor.__init__@112` — P `p/research:Experiment.__init__:145 t/test_research_audit:test_record_failure_separates_defects_from_rejections:266`
- `SoftwareErrorMonitor.add@119` — A `p/failures:record_failure:94`
- `SoftwareErrorMonitor.total@123` — A `p/failures:SoftwareErrorMonitor.to_dict:138 t/test_research_audit:test_record_failure_separates_defects_from_rejections:288`
- `SoftwareErrorMonitor.systematic@126` — A `p/failures:SoftwareErrorMonitor.check:133 p/research:discover:1305 t/test_research_audit:test_record_failure_separates_defects_from_rejections:288,297`
- `SoftwareErrorMonitor.check@132` — A `t/test_research_audit:test_record_failure_separates_defects_from_rejections:299`
- `SoftwareErrorMonitor.to_dict@137` — A `p/research:discover:1328`

### Apelanți — `phonolab/features.py`

- `FeatureSpec@31` — A `p/config:ResearchConfig.domain_inputs:178,187,196 p/jointbench:build:67 p/tuning:tune_pipeline:25,26 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:150 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:44 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:117 t/test_export:_model:31,32,35,36 t/test_export:test_aligned_causal_terms_survive_export:223 t/test_export:test_fixed_point_certification_and_integer_evaluation:132,133 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:169 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:303 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:353,354 t/test_export:test_native_projection_of_multiple_scalar_terms:319,320 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:273 t/test_features:FeatureTests.test_activity_events_report_trailing_and_total_duration_separately:90 t/test_features:FeatureTests.test_adaptive_activity_views_retain_original_coefficients:67,68,69,70,71,72 t/test_features:FeatureTests.test_per_sample_grid_and_nominal_grid_need_no_transforms:40 t/test_features:FeatureTests.test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally:50,51 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:106,107,108 t/test_features:FeatureTests.test_validity_counts_real_samples_per_required_window:17,18 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:158` · I `p/config:module:9 p/export:module:19 p/jointbench:build:62 p/recognize:module:15 p/tuning:module:8 t/test_distill:module:9 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:114 t/test_export:module:15 t/test_features:module:6 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:154`
- `FeatureSpec.__post_init__@43` — P `p/config:ResearchConfig.domain_inputs:178,187,196 p/jointbench:build:67 p/tuning:tune_pipeline:25,26 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:150 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:44 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:117 t/test_export:_model:31,32,35,36 t/test_export:test_aligned_causal_terms_survive_export:223 t/test_export:test_fixed_point_certification_and_integer_evaluation:132,133 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:169 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:303 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:353,354 t/test_export:test_native_projection_of_multiple_scalar_terms:319,320 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:273 t/test_features:FeatureTests.test_activity_events_report_trailing_and_total_duration_separately:90 t/test_features:FeatureTests.test_adaptive_activity_views_retain_original_coefficients:67,68,69,70,71,72 t/test_features:FeatureTests.test_per_sample_grid_and_nominal_grid_need_no_transforms:40 t/test_features:FeatureTests.test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally:50,51 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:106,107,108 t/test_features:FeatureTests.test_validity_counts_real_samples_per_required_window:17,18 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:158`
- `FeatureSpec.to_dict@57` — —
- `FeatureSpec.from_dict@61` — A `p/recognize:RecognizerModel.from_dict:287`
- `FeatureSpec.shape@64` — A `p/features:FeatureSpec.type_spec:96`
- `FeatureSpec.hop@69` — A `p/features:FeatureSpec.memory_samples:91 p/features:FeatureSpec.oldest_sample:85 p/features:FeatureSpec.window_ends:78`
- `FeatureSpec.ancestor_count@73` — R `p/features:FeatureSpec.memory_samples:89,92 p/features:FeatureSpec.oldest_sample:83,86 p/features:FeatureSpec.window_ends:80`
- `FeatureSpec.window_ends@77` — —
- `FeatureSpec.oldest_sample@82` — —
- `FeatureSpec.memory_samples@88` — A `p/features:FeatureSpec.type_spec:97`
- `FeatureSpec.type_spec@94` — —
- `FeatureSpec.name@100` — —
- `analysis_anchors@106` — A `p/features:decision_anchors:122 t/test_features:FeatureTests.test_per_sample_grid_and_nominal_grid_need_no_transforms:36,38` · I `t/test_features:module:6`
- `decision_anchors@121` — A `t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference.example:51` · I `t/test_distill:module:9`
- `history_valid@125` — A `p/recognize:RecognizerModel.history_valid:338 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference.example:52 t/test_features:FeatureTests.test_validity_counts_real_samples_per_required_window:27` · I `p/recognize:RecognizerModel.history_valid:335 t/test_distill:module:9 t/test_features:module:6`
- `SourceValidity@138` — A `p/features:FeatureExtractor.validity:179`
- `FeatureValidity@147` — A `p/features:FeatureExtractor.validity:181`
- `FeatureExtractor@152` — A `p/jointbench:build:68 p/recognize:RecognizerModel.make_extractor:342 p/recognize:StreamingRecognizer.__init__:488 p/research:Experiment.__init__:170 p/tuning:tune_pipeline:22 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:155 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:47 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:121 t/test_features:FeatureTests.setUp:13 t/test_features:FeatureTests.test_activity_events_report_trailing_and_total_duration_separately:87 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:112 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:156` · I `p/jointbench:build:62 p/recognize:module:15 p/research:module:23 p/tuning:module:8 t/test_distill:module:9 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:114 t/test_features:module:6 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:154`
- `FeatureExtractor.__init__@153` — P `p/jointbench:build:68 p/recognize:RecognizerModel.make_extractor:342 p/recognize:StreamingRecognizer.__init__:488 p/research:Experiment.__init__:170 p/tuning:tune_pipeline:22 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:155 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:47 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:121 t/test_features:FeatureTests.setUp:13 t/test_features:FeatureTests.test_activity_events_report_trailing_and_total_duration_separately:87 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:112 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:156`
- `FeatureExtractor.validity@160` — A `p/features:FeatureExtractor.inputs_with_validity:188 p/research:Experiment._control_inputs:524 p/research:Experiment._joint_models:456 p/research:Experiment._record_inputs.extract:219 t/test_features:FeatureTests.test_validity_counts_real_samples_per_required_window:21,30`
- `FeatureExtractor.inputs_with_validity@183` — A `t/test_features:FeatureTests.test_per_sample_grid_and_nominal_grid_need_no_transforms:41 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:161`
- `FeatureExtractor.inputs@191` — A `p/features:FeatureExtractor.inputs_with_validity:186 p/jointbench:build:76 p/recognize:RecognizerModel.predict_scores:366 p/research:Experiment._record_inputs.extract:222 p/tuning:tune_pipeline.measure:44 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms.examples:168 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference.example:53 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:121 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks.bounded:207 t/test_features:FeatureTests.test_activity_events_report_trailing_and_total_duration_separately:92 t/test_features:FeatureTests.test_adaptive_activity_views_retain_original_coefficients:75,81 t/test_features:FeatureTests.test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally:53,59 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:112,114 t/test_research_audit:test_inputs_with_validity_always_returns_a_pair:160` · R `t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:202`
- `FeatureExtractor._device_audio@209` — A `p/features:FeatureExtractor.inputs:205`
- `FeatureExtractor._inputs@222` — A `p/features:FeatureExtractor.inputs:206`
- `FeatureExtractor._inputs.select@273` — A `p/features:FeatureExtractor._inputs:290,292`
- `FeatureExtractor._bin@299` — A `p/features:FeatureExtractor._inputs:240 p/features:FeatureExtractor._inputs.select:283`
- `FeatureExtractor._needs_frame_scale@303` — A `p/features:FeatureExtractor._inputs:269`
- `FeatureExtractor._frame_scale@307` — A `p/features:FeatureExtractor._inputs:270`
- `FeatureExtractor._property@314` — A `p/features:FeatureExtractor._inputs:293`
- `FeatureExtractor._property.wrap@328` — A `p/features:FeatureExtractor._property.difference:332 p/features:FeatureExtractor._property.estimate:340`
- `FeatureExtractor._property.difference@331` — A `p/features:FeatureExtractor._property:334,345`
- `FeatureExtractor._property.estimate@338` — A `p/features:FeatureExtractor._property:342,346`
- `FeatureExtractor._property.detected@349` — A `p/features:FeatureExtractor._property:352,359`
- `required_history@392` — A `p/recognize:RecognizerModel.history_samples:332 t/test_features:FeatureTests.test_validity_counts_real_samples_per_required_window:29` · I `p/recognize:module:15 t/test_features:module:6`
- `alignment_axes@396` — A `p/features:apply_alignment:409 p/research:Experiment.fit_alignments:349` · I `p/research:module:23`
- `apply_alignment@404` — A `p/recognize:RecognizerModel.score_inputs:389 p/research:Experiment._record_inputs.extract:225` · I `p/recognize:module:15 p/research:module:23`

### Apelanți — `phonolab/fourier.py`

- `window_sizes@36` — A `t/test_fourier:FourierTests.test_window_search_visits_every_length_and_resumes:171,173` · I `t/test_fourier:module:6`
- `WindowSpec@64` — A `p/cli:_spectrum:563 p/cli:_verify:548 p/doctor:_fft_pipeline:320 p/doctor:_incremental_fourier:354 p/end_to_end:tapered_pcm_frames:465 p/export:_CCompiler.coefficient:316 p/export:_kernel:569 p/features:FeatureExtractor._inputs:257 p/fourier:SpectralEngine._dual_specs:655 p/fourier:SpectralEngine.reference:585 p/fourier:reconstruction_report:1052 p/measure_audit:case_surfaces:579 p/measurement:MeasureConfig.specs:457 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:113 t/test_fourier:FourierTests.test_cache_invalidates_for_audio_window_and_origin:72,80 t/test_fourier:FourierTests.test_causal_frame_never_reads_future_samples:84 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:189 t/test_fourier:FourierTests.test_inverse_reports_noninvertible_window_grid:44 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:122 t/test_fourier:FourierTests.test_observed_frequency_and_raw_phase_are_retained:98 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:163,164 t/test_fourier:FourierTests.test_physical_frequency_lookup_changes_bin_across_resolutions:143,144 t/test_fourier:FourierTests.test_rectangular_incremental_and_direct_match:113 t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:34 t/test_fusion:test_fused_frame_builder_is_bit_identical:192,202 t/test_incremental:test_auto_policy_measures_once_and_never_uses_a_slower_path:137 t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:89 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:112,126 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:69 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:49 t/test_incremental:test_short_runs_and_cuda_requests_keep_the_direct_fft:163 t/test_incremental:test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise:27,32 t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:209 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:96 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:124 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:188 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:145 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:133 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:79` · I `p/cli:module:16 p/doctor:_fft_pipeline:317 p/doctor:_incremental_fourier:346 p/end_to_end:tapered_pcm_frames:451 p/export:module:20 p/features:module:11 p/measure_audit:case_surfaces:571 p/measurement:module:106 t/test_features:module:7 t/test_fourier:module:6 t/test_fusion:test_fused_frame_builder_is_bit_identical:182 t/test_incremental:module:8 t/test_pipeline_overlap:module:20 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:75`
- `WindowSpec.__post_init__@70` — P `p/cli:_spectrum:563 p/cli:_verify:548 p/doctor:_fft_pipeline:320 p/doctor:_incremental_fourier:354 p/end_to_end:tapered_pcm_frames:465 p/export:_CCompiler.coefficient:316 p/export:_kernel:569 p/features:FeatureExtractor._inputs:257 p/fourier:SpectralEngine._dual_specs:655 p/fourier:SpectralEngine.reference:585 p/fourier:reconstruction_report:1052 p/measure_audit:case_surfaces:579 p/measurement:MeasureConfig.specs:457 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:113 t/test_fourier:FourierTests.test_cache_invalidates_for_audio_window_and_origin:72,80 t/test_fourier:FourierTests.test_causal_frame_never_reads_future_samples:84 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:189 t/test_fourier:FourierTests.test_inverse_reports_noninvertible_window_grid:44 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:122 t/test_fourier:FourierTests.test_observed_frequency_and_raw_phase_are_retained:98 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:163,164 t/test_fourier:FourierTests.test_physical_frequency_lookup_changes_bin_across_resolutions:143,144 t/test_fourier:FourierTests.test_rectangular_incremental_and_direct_match:113 t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:34 t/test_fusion:test_fused_frame_builder_is_bit_identical:192,202 t/test_incremental:test_auto_policy_measures_once_and_never_uses_a_slower_path:137 t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:89 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:112,126 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:69 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:49 t/test_incremental:test_short_runs_and_cuda_requests_keep_the_direct_fft:163 t/test_incremental:test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise:27,32 t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:209 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:96 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:124 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:188 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:145 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:133 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:79`
- `WindowSpec.offset@83` — P `p/cli:_spectrum:571 p/fourier:SpectralEngine._axes:576 p/measurement:Resolution.__init__:616 p/measurement:interior_anchors:1031,1032`
- `WindowSpec.overlap@91` — P `p/fourier:SpectralTensor.metadata:332`
- `_segment@107` — A `p/fourier:SpectralEngine._compute_incremental:856`
- `gather_frames@116` — A `p/fourier:SpectralEngine._compute_direct.build:914 p/measurement:Resolution.__init__:626 t/test_fusion:test_fused_frame_builder_is_bit_identical:197,203` · I `p/measurement:module:106 t/test_fusion:test_fused_frame_builder_is_bit_identical:182`
- `_calibrated_decision@153` — A `p/fourier:SpectralEngine._incremental_pays:880`
- `_calibrated_decision.direct@167` — A `p/fourier:_calibrated_decision:177` · R `p/fourier:_calibrated_decision:179`
- `_calibrated_decision.incremental@172` — A `p/fourier:_calibrated_decision:177` · R `p/fourier:_calibrated_decision:179`
- `_window@190` — A `p/fourier:window_values:197`
- `window_values@196` — A `p/causal:StreamFrames.__init__:1146 p/causal:_ResolutionState.__init__:246,262 p/cli:_spectrum:573 p/doctor:_incremental_fourier:356 p/end_to_end:tapered_pcm_frames:465 p/export:_CCompiler.coefficient:316 p/export:_kernel:569 p/fourier:SpectralEngine._compute_direct:889 p/fourier:SpectralEngine._compute_incremental:838 p/fourier:SpectralEngine._incremental_kernel:826 p/fourier:inverse_stft_blocks:473 p/measure_audit:case_surfaces:579 p/measurement:Resolution.__init__:617 p/tracking:cross_resolution_evidence:1040 p/tracking:lobe_residual:938 p/tracking:long_frames:986 t/test_fusion:test_fused_frame_builder_is_bit_identical:192,202 t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:89 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:69 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:49 t/test_incremental:test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise:27,32 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:79` · I `p/causal:module:59 p/cli:module:16 p/doctor:_incremental_fourier:348 p/end_to_end:tapered_pcm_frames:451 p/export:module:20 p/measure_audit:case_surfaces:571 p/measurement:module:106 p/tracking:cross_resolution_evidence:1032 p/tracking:lobe_residual:935 p/tracking:long_frames:968 t/test_fusion:test_fused_frame_builder_is_bit_identical:182 t/test_incremental:module:8 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:75`
- `_samples_2d@200` — A `p/fourier:SpectralEngine._at:759,762 p/fourier:SpectralEngine.axes:567 p/fourier:SpectralEngine.block:599 p/fourier:SpectralEngine.dual:637 p/fourier:SpectralEngine.iter_blocks:615 p/fourier:SpectralEngine.iter_dual_blocks:671 p/fourier:SpectralEngine.rows:590 p/fourier:SpectralEngine.stft:581 p/fourier:forward_fft:266`
- `_frequencies@210` — A `p/fourier:FFTRecord.frequencies:254 p/fourier:SpectralEngine._axes:578`
- `SpectralAxes@217` — A `p/fourier:SpectralEngine._axes:578`
- `SpectralAxes.available_at@225` — P `t/test_fourier:FourierTests.test_causal_frame_never_reads_future_samples:93`
- `SpectralAxes.time_seconds@230` — P `p/fourier:SpectralTensor._time:354`
- `SpectralAxes.bin_for_frequency@233` — A `t/test_fourier:FourierTests.test_physical_frequency_lookup_changes_bin_across_resolutions:145,146,148`
- `FFTRecord@246` — A `p/fourier:forward_fft:271`
- `FFTRecord.frequencies@253` — —
- `FFTRecord.ifft@256` — A `p/fourier:reconstruction_report:1059 t/test_fourier:FourierTests.test_fft_inverse_and_complete_conjugate_spectrum:29`
- `FFTRecord.full_spectrum@260` — A `t/test_fourier:FourierTests.test_fft_inverse_and_complete_conjugate_spectrum:28`
- `forward_fft@265` — A `p/cli:_spectrum:567 p/fourier:reconstruction_report:1056 t/test_fourier:FourierTests.test_fft_inverse_and_complete_conjugate_spectrum:27` · I `p/cli:module:16 t/test_fourier:module:6`
- `SpectralTensor@275` — A `p/fourier:SpectralEngine._at:777,801 p/fourier:SpectralTensor.to_host:298`
- `SpectralTensor.array_module@285` — P `p/fourier:SpectralTensor._derivative:373 p/fourier:SpectralTensor._phase_delta:366 p/fourier:SpectralTensor.full_spectrum:344,345 p/fourier:SpectralTensor.property:384,385,386 p/fourier:SpectralTensor.to_host:293,294`
- `SpectralTensor.to_host@292` — —
- `SpectralTensor.starts@301` — P `p/fourier:SpectralTensor.metadata:336 t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:36`
- `SpectralTensor.positions@305` — —
- `SpectralTensor.anchors@309` — P `p/cli:_spectrum:570,571 p/fourier:SpectralTensor.metadata:337`
- `SpectralTensor.frequencies@313` — P `p/cli:_spectrum:571 p/fourier:SpectralTensor._property:400,419 p/fourier:SpectralTensor.metadata:338 t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:38`
- `SpectralTensor.spec@317` — —
- `SpectralTensor.metadata@321` — P `t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:37`
- `SpectralTensor.full_spectrum@342` — A `t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:40`
- `SpectralTensor.istft@348` — A `p/cli:_spectrum:566 p/measurement:Resolution.istft:976 t/test_fourier:FourierTests.test_inverse_reports_noninvertible_window_grid:46 t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:39`
- `SpectralTensor._time@353` — R `p/fourier:SpectralTensor._property:402,445,454 p/fourier:SpectralTensor._time_delta:358`
- `SpectralTensor._time_delta@357` — R `p/fourier:SpectralTensor._derivative:375 p/fourier:SpectralTensor._property:420,424`
- `SpectralTensor._amplitude@361` — R `p/fourier:SpectralTensor._property:396,404,408,423,430`
- `SpectralTensor._phase_delta@365` — R `p/fourier:SpectralTensor._property:406,420`
- `SpectralTensor._derivative@372` — A `p/fourier:SpectralTensor._property:408,410`
- `SpectralTensor.property@378` — A `t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:118 t/test_fourier:FourierTests.test_observed_frequency_and_raw_phase_are_retained:100,101,102,105` · R `p/fourier:SpectralTensor:284,300,304,308,312,316,320`
- `SpectralTensor._property@388` — A `p/fourier:SpectralTensor.property:386`
- `inverse_stft_blocks@458` — A `p/fourier:SpectralTensor.istft:350 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:129` · I `t/test_fourier:module:6`
- `_sample_digest@499` — A `p/fourier:SpectralEngine._at:759 p/fourier:SpectralEngine.dual:642 p/fourier:SpectralEngine.iter_blocks:617 p/fourier:SpectralEngine.iter_dual_blocks:675`
- `SpectralEngine@509` — A `b/measure_benchmark:timing:52 p/causal:StreamAnalyzer.__init__:1019 p/cli:_spectrum:564 p/cli:_verify:549,554 p/doctor:_fft_pipeline:324 p/doctor:_incremental_fourier:359 p/features:FeatureExtractor.__init__:156 p/fourier:reconstruction_report:1055 p/measure_run:measure_dataset:240 p/measurement:analyze:1016 p/measurement:analyze_interior:1051 p/recognize:RecognizerModel.make_extractor:342 p/research:Experiment.__init__:166 p/tuning:tune_pipeline:16 t/test_features:FeatureTests.setUp:12 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:100 t/test_fourier:FourierTests.setUp:20 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:190,191 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:121,126 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:164 t/test_fourier:FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap:134 t/test_fourier:FourierTests.test_rectangular_incremental_and_direct_match:111,112 t/test_incremental:test_auto_policy_measures_once_and_never_uses_a_slower_path:138,142,150,155 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:113,114,127,128 t/test_incremental:test_short_runs_and_cuda_requests_keep_the_direct_fft:165,167,171 t/test_pipeline_overlap:_engine:91 t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:211,212 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:98,103 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:128 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:190 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:150 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:140 t/test_stage_c:test_original_complex_stft_is_kept:52` · R `p/recognize:module:424` · I `b/measure_benchmark:module:25 p/causal:module:59 p/cli:module:16 p/doctor:_fft_pipeline:317 p/doctor:_incremental_fourier:346 p/features:module:11 p/measure_run:module:41 p/measurement:module:106 p/recognize:module:16 p/research:module:24 p/tuning:module:9 t/test_features:module:7 t/test_fourier:module:6 t/test_incremental:module:8 t/test_pipeline_overlap:module:20 t/test_stage_c:module:16`
- `SpectralEngine.__init__@512` — P `b/measure_benchmark:timing:52 p/causal:StreamAnalyzer.__init__:1019 p/cli:_spectrum:564 p/cli:_verify:549,554 p/doctor:_fft_pipeline:324 p/doctor:_incremental_fourier:359 p/features:FeatureExtractor.__init__:156 p/fourier:reconstruction_report:1055 p/measure_run:measure_dataset:240 p/measurement:analyze:1016 p/measurement:analyze_interior:1051 p/recognize:RecognizerModel.make_extractor:342 p/research:Experiment.__init__:166 p/tuning:tune_pipeline:16 t/test_features:FeatureTests.setUp:12 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:100 t/test_fourier:FourierTests.setUp:20 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:190,191 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:121,126 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:164 t/test_fourier:FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap:134 t/test_fourier:FourierTests.test_rectangular_incremental_and_direct_match:111,112 t/test_incremental:test_auto_policy_measures_once_and_never_uses_a_slower_path:138,142,150,155 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:113,114,127,128 t/test_incremental:test_short_runs_and_cuda_requests_keep_the_direct_fft:165,167,171 t/test_pipeline_overlap:_engine:91 t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:211,212 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:98,103 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:128 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:190 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:150 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:140 t/test_stage_c:test_original_complex_stft_is_kept:52`
- `SpectralEngine.clear_cache@555` — A `b/measure_benchmark:timing:55,73 p/measure_run:measure_dataset:306`
- `SpectralEngine._frame_count@560` — A `p/fourier:SpectralEngine.axes:568 p/fourier:SpectralEngine.block:600 p/fourier:SpectralEngine.dual:639,640 p/fourier:SpectralEngine.iter_blocks:616 p/fourier:SpectralEngine.iter_dual_blocks:673,674 p/fourier:SpectralEngine.rows:592 p/fourier:SpectralEngine.stft:582`
- `SpectralEngine.axes@566` — A `t/test_fourier:FourierTests.test_physical_frequency_lookup_changes_bin_across_resolutions:143,144`
- `SpectralEngine._axes@572` — A `p/fourier:SpectralEngine._at:763 p/fourier:SpectralEngine.axes:569`
- `SpectralEngine.stft@580` — A `p/cli:_spectrum:565 p/doctor:_incremental_fourier:361 p/fourier:SpectralEngine.dual:643 p/fourier:SpectralEngine.reference:585 p/fourier:reconstruction_report:1057 p/measurement:Resolution.__init__:607 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:190,191 t/test_fourier:FourierTests.test_inverse_reports_noninvertible_window_grid:44 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:124,126 t/test_fourier:FourierTests.test_observed_frequency_and_raw_phase_are_retained:98 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:163,164 t/test_fourier:FourierTests.test_rectangular_incremental_and_direct_match:114,115 t/test_fourier:FourierTests.test_stft_all_windows_preserve_native_multichannel_audio:34 t/test_incremental:test_auto_policy_measures_once_and_never_uses_a_slower_path:138,143,151,156 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:113,115 t/test_stage_c:test_original_complex_stft_is_kept:55`
- `SpectralEngine.reference@584` — A `p/fourier:reconstruction_report:1057`
- `SpectralEngine.rows@587` — A `t/test_fourier:FourierTests.test_dual_reuses_raw_complex_rows_and_respects_hop:66`
- `SpectralEngine.block@596` — A `p/fourier:SpectralEngine.iter_blocks:623 p/fourier:SpectralEngine.stft:582`
- `SpectralEngine.iter_blocks@606` — A `t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:125,129`
- `SpectralEngine.dual@625` — A `t/test_fourier:FourierTests.test_dual_reuses_raw_complex_rows_and_respects_hop:60 t/test_fourier:FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap:133`
- `SpectralEngine._dual_specs@649` — A `p/fourier:SpectralEngine.dual:638 p/fourier:SpectralEngine.iter_dual_blocks:672`
- `SpectralEngine.iter_dual_blocks@657` — A `t/test_fourier:FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap:135`
- `SpectralEngine._indices@697` — A `p/fourier:SpectralEngine._at:763 p/fourier:SpectralEngine.rows:591`
- `SpectralEngine._output_row_bytes@706` — A `p/fourier:SpectralEngine._check_output:710 p/fourier:SpectralEngine.iter_blocks:621 p/fourier:SpectralEngine.iter_dual_blocks:679`
- `SpectralEngine._check_output@709` — A `p/fourier:SpectralEngine._at:765 p/fourier:SpectralEngine.block:602 p/fourier:SpectralEngine.dual:641 p/fourier:SpectralEngine.iter_dual_blocks:690`
- `SpectralEngine.at@715` — A `p/cli:_verify:553,554 p/doctor:_fft_pipeline:326 p/fourier:SpectralEngine.block:604 p/fourier:SpectralEngine.dual:645 p/fourier:SpectralEngine.iter_dual_blocks:691,692 p/fourier:SpectralEngine.rows:594 p/measurement:Resolution.__init__:609 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:113 t/test_fourier:FourierTests.test_cache_invalidates_for_audio_window_and_origin:73,76,78,80 t/test_fourier:FourierTests.test_causal_frame_never_reads_future_samples:86,89,90 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:127,129 t/test_incremental:test_short_runs_and_cuda_requests_keep_the_direct_fft:166,167 t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:211,213 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:98,104 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:128 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:190 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:150 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:140`
- `SpectralEngine.to_device@738` — A `p/fourier:SpectralEngine._at:761 p/research:Experiment._record_inputs:212 p/tuning:tune_pipeline:40`
- `SpectralEngine._at@757` — A `p/fourier:SpectralEngine.at:733,736`
- `SpectralEngine._upload_metadata@803` — A `p/fourier:SpectralEngine._at:789 p/fourier:SpectralEngine._compute_direct:889 p/fourier:SpectralEngine._compute_direct.build:917 p/fourier:SpectralEngine._compute_direct.commit:932`
- `SpectralEngine._compute@811` — A `p/fourier:SpectralEngine._at:794`
- `SpectralEngine._incremental_kernel@822` — A `p/fourier:SpectralEngine._compute:815`
- `SpectralEngine._compute_incremental@828` — A `p/fourier:SpectralEngine._compute:817`
- `SpectralEngine._incremental_pays@878` — A `p/fourier:SpectralEngine._compute_incremental:847`
- `SpectralEngine._compute_direct@884` — A `p/fourier:SpectralEngine._compute:820`
- `SpectralEngine._compute_direct.build@912` — A `p/fourier:SpectralEngine._compute_direct.compute:926` · R `p/fourier:SpectralEngine._compute_direct:960`
- `SpectralEngine._compute_direct.compute@925` — R `p/fourier:SpectralEngine._compute_direct:950`
- `SpectralEngine._compute_direct.commit@931` — R `p/fourier:SpectralEngine._compute_direct:950,961`
- `SpectralEngine._compute_direct.finish@954` — R `p/fourier:SpectralEngine._compute_direct:961`
- `SpectralEngine._save@968` — A `p/fourier:SpectralEngine._at:800`
- `reconstruction_metrics@1001` — A `p/fourier:reconstruction_report:1059,1060`
- `reconstruction_report@1037` — A `p/cli:_verify:542 t/test_fourier:FourierTests.test_pcm_recovery_and_precision_are_experimentally_checked:50 t/test_integrity:test_wav_fft_and_stft_reconstruct_the_original_samples:39` · I `p/cli:module:16 t/test_fourier:module:6 t/test_integrity:module:13`

### Apelanți — `phonolab/grammar.py`

- `scale_of@122` — A `p/grammar:_typed:673`
- `se_name@127` — A `p/grammar:_se_column:949 p/grammar:inventory:316 p/stage_d:analyze:2682 p/uncertainty:perturbation_sensitivity:283 p/uncertainty:status_of:79` · I `p/stage_d:module:62 p/uncertainty:module:42`
- `_rel@151` — A `p/grammar:chain_relation:418 p/grammar:generate:178,179,180,181,182,184,189,191,195,197,201,202,218,224,228,230,232,237,243,248,253,271,281,283,287,295 p/grammar:lazy_families.across.stream:619 p/grammar:lazy_families.within.stream:640`
- `generate@155` — A `p/grammar:inventory:307 p/stage_d:_rare_relations.eager_stream:1385 p/stage_d:cancellation:1665 p/uncertainty:perturbation_sensitivity:300 t/test_stage_d2:_logratio_search:45 t/test_stage_d2:test_grammar_respects_units_scales_and_has_no_fixed_span:334,344 t/test_stage_d2:test_no_demonstrable_invariant_gives_no_confirmed_relation:300 t/test_stage_d2:test_only_a_combination_of_two_properties_is_distinctive:206 t/test_stage_d2:test_relation_distinctive_only_through_an_extreme_value_is_flagged:260 t/test_stage_d2:test_reliability_marks_relations_drowned_in_measurement_noise:368 t/test_stage_d2:test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation:190 t/test_stage_d4:test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se:800 t/test_stage_d4:test_mixed_event_chains_require_the_same_middle_event:638 t/test_stage_d5:test_chain_states_are_distinct_and_incomplete_chains_are_counted:122 t/test_stage_d5:test_chains_extend_beyond_any_rank_distance:112 t/test_stage_d5:test_each_denominator_is_checked_against_its_own_uncertainty:161 t/test_stage_d5:test_inputs_on_shared_samples_carry_their_correlation:302 t/test_stage_d5:test_missing_standard_error_is_unknown_not_zero:144` · I `p/cancellation:module:53 p/stage_d:module:62 p/uncertainty:module:42 t/test_stage_d2:module:18 t/test_stage_d4:test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se:796 t/test_stage_d4:test_mixed_event_chains_require_the_same_middle_event:634 t/test_stage_d5:test_chain_states_are_distinct_and_incomplete_chains_are_counted:118 t/test_stage_d5:test_chains_extend_beyond_any_rank_distance:108 t/test_stage_d5:test_each_denominator_is_checked_against_its_own_uncertainty:157 t/test_stage_d5:test_inputs_on_shared_samples_carry_their_correlation:286 t/test_stage_d5:test_missing_standard_error_is_unknown_not_zero:140`
- `inventory@300` — A `p/stage_d:cancellation:1919 t/test_stage_d5:test_grammar_inventory_lists_what_no_relation_uses:313` · I `p/stage_d:module:65 t/test_stage_d5:test_grammar_inventory_lists_what_no_relation_uses:308`
- `_evidence_like@361` — A `p/grammar:_members:575`
- `chain_events@366` — A `p/grammar:ChainSpace.__init__:431 p/grammar:inventory:322`
- `canonical_chain@401` — A `p/grammar:ChainSpace.candidate:455,459`
- `chain_relation@408` — A `p/grammar:ChainSpace.relation:462`
- `ChainSpace@423` — A `p/stage_d:_rare_relations:1389 p/stage_d:cancellation:1736` · I `p/stage_d:module:62`
- `ChainSpace.__init__@430` — P `p/stage_d:_rare_relations:1389 p/stage_d:cancellation:1736`
- `ChainSpace.seed_nodes@435` — A `p/stage_d:_chain_search:1092`
- `ChainSpace.size@439` — A `p/stage_d:_chain_search:1136 p/stage_d:_chain_search.admit:1122`
- `ChainSpace.candidate@446` — A `p/stage_d:_chain_search:1139`
- `ChainSpace.relation@461` — A `p/stage_d:_chain_search:1139`
- `_order_rows@465` — A `p/grammar:_evaluate_chain.order:519`
- `_evaluate_chain@478` — A `p/grammar:evaluate:973`
- `_evaluate_chain.order@518` — A `p/grammar:_evaluate_chain:522,530`
- `_members@566` — A `p/grammar:lazy_coverage:656 p/grammar:lazy_families:605`
- `_member_label@588` — A `p/grammar:lazy_families.across.stream:619`
- `lazy_families@592` — A `p/grammar:inventory:342 p/stage_d:_rare_relations:1379 p/stage_d:cancellation:1742` · I `p/stage_d:module:62`
- `lazy_families.across@613` — A `p/grammar:lazy_families:647`
- `lazy_families.across.stream@614` — R `p/grammar:lazy_families.across:623`
- `lazy_families.within@625` — A `p/grammar:lazy_families:649,650`
- `lazy_families.within.stream@628` — R `p/grammar:lazy_families.within:643`
- `lazy_coverage@654` — A `p/grammar:inventory:321`
- `_typed@671` — A `p/grammar:generate:297 p/grammar:lazy_families.across.stream:621 p/grammar:lazy_families.within.stream:641`
- `dependence_group@701` — A `p/grammar:evaluate:990`
- `Columns@710` — A `p/grammar:Columns.subset:732 p/stage_d:_columns:2359 p/stage_d:analyze:2635 p/uncertainty:perturbation_sensitivity:260` · R `p/grammar:Columns.__reduce__:723 p/stage_d:module:1260` · I `p/stage_d:module:62 p/uncertainty:module:42`
- `Columns.__init__@717` — P `p/grammar:Columns.subset:732 p/stage_d:_columns:2359 p/stage_d:analyze:2635 p/uncertainty:perturbation_sensitivity:260`
- `Columns.__reduce__@722` — —
- `Columns.update@725` — —
- `Columns.subset@729` — —
- `Columns.put@735` — A `p/stage_d:_columns:2362`
- `columns_window@742` — A `p/grammar:input_correlation:912`
- `column_states@746` — A `p/contrasts:exclusivity:293 p/grammar:relation_states:770 p/stage_d:_rare_path:1532,1547 p/stage_d:analyze:2702,2773,2795` · I `p/contrasts:exclusivity:286 p/stage_d:module:62`
- `relation_states@765` — A `p/grammar:evaluate:975,1145`
- `CoefficientsMissing@784` — A `p/grammar:_check_coefficients:818 p/grammar:coefficient_arguments:794`
- `coefficient_arguments@788` — A `p/grammar:evaluate_fitted:804`
- `evaluate_fitted@799` — A `p/cancellation:confirm:364 p/stage_d:_rare_relations:1401 p/stage_d:_rare_relations.score:1357 p/stage_d:cancellation:1798 p/uncertainty:perturbation_sensitivity:320` · I `p/cancellation:module:53 p/stage_d:module:62 p/uncertainty:module:42`
- `_check_coefficients@807` — A `p/grammar:evaluate:971`
- `_check_coefficients.same@809` — A `p/grammar:_check_coefficients:817`
- `_exact_zero@834` — A `p/grammar:evaluate:1126`
- `_window_pair@855` — A `p/grammar:_coefficient_correlation:880`
- `_coefficient_correlation@876` — A `p/grammar:input_correlation:938,939`
- `_components_of@887` — A `p/grammar:input_correlation:911`
- `input_correlation@897` — A `p/grammar:evaluate:1084 p/grammar:evaluate.combine:1001 t/test_stage_d5:test_inputs_on_shared_samples_carry_their_correlation:293,298,301` · I `t/test_stage_d5:test_inputs_on_shared_samples_carry_their_correlation:286`
- `input_correlation.freq@923` — A `p/grammar:input_correlation:932`
- `_se_column@946` — A `p/grammar:_evaluate_chain:499 p/grammar:evaluate:979 p/stage_d:property_acoustics:1296` · I `p/stage_d:module:62`
- `evaluate@959` — A `p/cancellation:evaluate:70 p/grammar:evaluate_fitted:803 p/stage_d_audit:d2_checks:293,301 p/uncertainty:perturbation_sensitivity:322 t/test_stage_d3:test_dependent_inputs_use_the_worst_case_propagation:201,202,210 t/test_stage_d3:test_reference_of_the_logarithm_changes_no_share:188 t/test_stage_d4:test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se:809 t/test_stage_d4:test_mixed_event_chains_require_the_same_middle_event:647 t/test_stage_d5:test_chain_states_are_distinct_and_incomplete_chains_are_counted:127 t/test_stage_d5:test_each_denominator_is_checked_against_its_own_uncertainty:165,169 t/test_stage_d5:test_inputs_on_shared_samples_carry_their_correlation:303 t/test_stage_d5:test_missing_standard_error_is_unknown_not_zero:146` · I `p/cancellation:module:53 p/stage_d_audit:d2_checks:252 p/uncertainty:module:42 t/test_stage_d3:module:13 t/test_stage_d4:test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se:796 t/test_stage_d4:test_mixed_event_chains_require_the_same_middle_event:634 t/test_stage_d5:test_chain_states_are_distinct_and_incomplete_chains_are_counted:118 t/test_stage_d5:test_each_denominator_is_checked_against_its_own_uncertainty:157 t/test_stage_d5:test_inputs_on_shared_samples_carry_their_correlation:286 t/test_stage_d5:test_missing_standard_error_is_unknown_not_zero:140`
- `evaluate.combine@995` — A `p/grammar:evaluate:1026,1035`
- `stability@1164` — A `p/cancellation:confirm:368 p/cancellation:discover:234 p/stage_d:_rare_relations.score:1365 p/stage_d:property_acoustics:1300 p/stage_d_audit:d2_checks:294 t/test_stage_d2:test_reliability_marks_relations_drowned_in_measurement_noise:370` · I `p/cancellation:module:53 p/stage_d:module:64 p/stage_d:_rare_relations:1335 p/stage_d_audit:d2_checks:252 t/test_stage_d2:module:18`
- `stability.reliability@1227` — A `p/grammar:stability:1234`
- `acoustic_class@1254` — A `p/cancellation:discover:237 p/cancellation:reliability_split:495 p/contrasts:paths.acoustic_of:594 p/stage_d:_rare_relations.score:1366` · I `p/cancellation:module:53 p/contrasts:paths:582 p/stage_d:_rare_relations:1335`
- `extreme_audit@1269` — A `p/cancellation:discover:275 t/test_stage_d2:test_relation_distinctive_only_through_an_extreme_value_is_flagged:263` · I `p/cancellation:module:53 t/test_stage_d2:module:18`
- `ambiguity@1303` — A `p/cancellation:discover:275` · I `p/cancellation:module:53`
- `fingerprint@1318` — A `p/cancellation:discover:238 t/test_stage_d2:test_affinely_equivalent_expressions_have_one_fingerprint:357,358` · I `p/cancellation:module:53 t/test_stage_d2:module:18`

### Apelanți — `phonolab/hardware.py`

- `toolkit_supports@35` — A `p/doctor:_cupy_checks:387 p/hardware:FFTBackend.__init__:302 p/hardware:_cuda:138 p/hardware:cuda_profile:80 t/test_maxwell:test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected:55,56,58,59` · I `p/doctor:module:39 t/test_maxwell:module:18`
- `arch_list_supports@51` — A `p/doctor:run:448 p/hardware:cuda_profile:81 p/hardware:torch_support:116 t/test_maxwell:test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected:47,48,50,51,52,53,54` · I `p/doctor:module:39 t/test_maxwell:module:18`
- `cuda_profile@72` — A `p/doctor:run:452 p/end_to_end:_torch_devices:577 p/hardware:_gpu_details:183 t/test_maxwell:test_m1000m_profile_follows_the_maxwell_capabilities:29,39,40,42` · I `p/doctor:module:39 p/end_to_end:_torch_devices:545 t/test_maxwell:module:18`
- `torch_support@112` — A `p/end_to_end:_torch_devices:550,573` · I `p/end_to_end:_torch_devices:545`
- `_cuda@127` — A `p/hardware:FFTBackend.__init__:287 p/hardware:inventory:214`
- `_cpu_memory@149` — A `p/end_to_end:_Engine.__init__:1346 p/hardware:default_memory_limit:165 p/hardware:inventory:222` · I `p/end_to_end:_Engine.__init__:1345`
- `default_memory_limit@163` — A `p/fourier:SpectralEngine.__init__:528 p/hardware:benchmark:449 p/research:Experiment.__init__:153 p/tuning:tune_pipeline:15` · I `p/fourier:module:18 p/research:module:25 p/tuning:module:10`
- `_gpu_details@168` — A `p/hardware:FFTBackend.__init__:309 p/hardware:inventory:230 t/test_maxwell:test_cupy_built_for_cuda_13_is_not_used_on_maxwell:121`
- `_nvidia_smi@197` — A `p/hardware:inventory:230`
- `inventory@213` — A `p/cli:main:703 p/doctor:run:427 p/hardware:benchmark:506` · I `p/cli:module:17 p/doctor:module:39`
- `retry_batches@234` — A `p/fourier:SpectralEngine._compute_direct:949 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:158 t/test_pipeline_overlap:test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop:68` · I `p/fourier:module:18 t/test_fourier:module:15 t/test_pipeline_overlap:module:21`
- `FFTBackend@265` — A `p/doctor:_cupy_checks.fft_check:395 p/fourier:SpectralEngine.__init__:537 p/hardware:benchmark:452 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:185 t/test_maxwell:test_cupy_built_for_cuda_13_is_not_used_on_maxwell:114,117,120` · I `p/doctor:_cupy_checks:380 p/fourier:module:18 t/test_fourier:module:15 t/test_maxwell:module:18`
- `FFTBackend.__init__@268` — P `p/doctor:_cupy_checks.fft_check:395 p/fourier:SpectralEngine.__init__:537 p/hardware:benchmark:452 t/test_fourier:FourierTests.test_cuda_matches_cpu_when_hardware_is_available:185 t/test_maxwell:test_cupy_built_for_cuda_13_is_not_used_on_maxwell:114,117,120`
- `FFTBackend.name@312` — P `b/measure_benchmark:timing:80 p/cli:_verify:550 p/fourier:SpectralEngine._incremental_kernel:824 p/hardware:benchmark:507 p/measure_run:measure_dataset:331 p/research:discover:1182,1318 p/tuning:tune_pipeline:68,71 t/test_maxwell:test_cupy_built_for_cuda_13_is_not_used_on_maxwell:115`
- `FFTBackend.overlap@315` — A `p/fourier:SpectralEngine._compute_direct:898 t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:215`
- `FFTBackend.array_module@338` — A `p/fourier:SpectralEngine.at:729 p/fourier:SpectralEngine.to_device:740 p/hardware:benchmark:484 p/research:Experiment._inputs_audio:261 p/tuning:tune_pipeline:21 t/test_features:FeatureTests.test_resident_device_matches_cpu_without_host_fft_download:110`
- `FFTBackend.resolve_device@341` — A `p/fourier:SpectralEngine.at:734 p/fourier:SpectralEngine.to_device:743 p/hardware:FFTBackend.bounded_rows:372 p/hardware:FFTBackend.context:352`
- `FFTBackend.context@351` — A `p/fourier:SpectralEngine.at:735 p/fourier:SpectralEngine.to_device:744 p/hardware:benchmark:483 p/research:Experiment._inputs_audio:262 p/research:Experiment._joint_models:470 p/tuning:tune_pipeline:39`
- `FFTBackend.oom_types@356` — P `p/fourier:SpectralEngine._compute_direct:950,961 p/fourier:SpectralEngine._save:987 p/hardware:benchmark:499 p/research:Experiment._evaluate_many:282 p/research:Experiment._record_inputs:213 p/research:Experiment._record_inputs.extract:232 p/tuning:tune_pipeline:58`
- `FFTBackend.release@361` — A `p/hardware:benchmark:500 p/research:Experiment._evaluate_many:283 p/research:Experiment._record_inputs:214 p/tuning:tune_pipeline:59` · R `p/fourier:SpectralEngine._compute_direct:951,962`
- `FFTBackend.bounded_rows@368` — A `p/fourier:SpectralEngine._compute_direct:910 p/hardware:benchmark:456,482`
- `FFTBackend.rfft_resident@377` — A `p/fourier:SpectralEngine._compute_direct.compute:928 p/hardware:FFTBackend._forward_gpu:393 p/hardware:benchmark:486,491`
- `FFTBackend._forward_gpu@389` — A `p/hardware:FFTBackend.rfft:406` · R `p/hardware:FFTBackend.rfft:409`
- `FFTBackend.rfft@401` — A `p/doctor:_cupy_checks.fft_check:400 p/fourier:SpectralEngine._compute_direct.compute:929 p/hardware:FFTBackend.overlap:334 p/hardware:benchmark:464,468 p/measurement:Resolution.__init__:636 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:162` · R `p/fourier:SpectralEngine._compute_incremental:861 p/fourier:SpectralEngine._incremental_pays:880 t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:161`
- `_RoundRobin@413` — A `p/hardware:FFTBackend.overlap:328`
- `_RoundRobin.__init__@416` — P `p/hardware:FFTBackend.overlap:328`
- `_RoundRobin.launch@421` — —
- `_RoundRobin.finish@427` — —
- `_RoundRobin.drain@431` — —
- `benchmark@436` — A `p/cli:main:703 p/research:Experiment.__init__:154 t/test_fourier:FourierTests.test_cpu_automatic_benchmark_reports_measured_batch_rate:177` · I `p/cli:module:17 p/research:module:25 t/test_fourier:module:15`

### Apelanți — `phonolab/harmonics.py`

- `component_matrix@79` — A `p/harmonics:harmonic_analysis:227,353`
- `_null_p@99` — A `p/harmonics:harmonic_analysis:275 p/harmonics:periodicity_subintervals.decide:808`
- `_ratios@104` — A `p/harmonics:harmonic_analysis:236,240`
- `_shuffle@114` — A `p/harmonics:harmonic_analysis:239`
- `_simple_fraction@133` — A `p/harmonics:harmonic_analysis:256`
- `_tail@145` — A `p/harmonics:sieve_members:184`
- `sieve_members@155` — A `p/harmonics:_sieve_state:670 p/harmonics:harmonic_analysis:271 p/harmonics:sieve_score:198 p/harmonics:subinterval_table:557`
- `sieve_score@196` — A `p/harmonics:harmonic_analysis:245 p/harmonics:sieve:204`
- `sieve@201` — A `t/test_stage_d3:test_harmonic_sieve_null_does_not_saturate_with_wide_windows:371 t/test_stage_d3:test_harmonic_structure_is_found_without_imposing_periodicity:276` · I `t/test_stage_d3:module:14`
- `harmonic_analysis@208` — A `p/stage_d:analyze:2818 t/test_stage_d3:_harmonic_field:352 t/test_stage_d3:test_harmonic_structure_is_found_without_imposing_periodicity:270 t/test_stage_d4:_harmonic_series_field:525` · I `p/stage_d:module:53 t/test_stage_d3:module:14 t/test_stage_d4:_harmonic_series_field:491`
- `_z_bonferroni@413` — A `p/harmonics:_refine:470 p/harmonics:_walk:709 p/harmonics:periodicity_subintervals:850,857,861`
- `_effective@421` — A `p/harmonics:_refine:466,467 p/harmonics:subinterval_table:549`
- `_refine@455` — A `p/harmonics:_refine:473 p/harmonics:subinterval_table:533`
- `_phase_locking@476` — A `p/harmonics:subinterval_table:563`
- `_rayleigh_p@493` — A `p/harmonics:periodicity_subintervals:838`
- `subinterval_table@501` — A `p/events:segment_features:1638` · I `p/events:segment_features:1636`
- `_median@572` — A `p/harmonics:co_evolution:1111,1113,1118 p/harmonics:intonation:1070 p/harmonics:periodicity_subintervals:934,935 p/harmonics:series_amplitudes:640`
- `_tilt@577` — A `p/harmonics:periodicity_subintervals:830`
- `series_amplitudes@595` — A `p/harmonics:harmonic_analysis:367`
- `_segment_subintervals@648` — A `p/harmonics:periodicity_subintervals:755`
- `_sieve_state@667` — A `p/harmonics:periodicity_subintervals:789,819,828`
- `_measurable@678` — A `p/harmonics:periodicity_subintervals:769`
- `_walk@692` — A `p/harmonics:periodicity_subintervals:840,869`
- `periodicity_subintervals@728` — A `p/harmonics:harmonic_analysis:363`
- `periodicity_subintervals.decide@799` — A `p/harmonics:periodicity_subintervals:820,868`
- `periodicity_coevolution@947` — A `p/harmonics:harmonic_analysis:390 t/test_stage_d5:test_periodicity_state_is_compared_across_resolutions:359` · I `t/test_stage_d5:test_periodicity_state_is_compared_across_resolutions:355`
- `_bh@983` — A `p/harmonics:aperiodic_recurrence:1031`
- `aperiodic_recurrence@993` — A `p/harmonics:harmonic_analysis:369`
- `intonation@1043` — A `p/harmonics:harmonic_analysis:370`
- `co_evolution@1075` — A `p/harmonics:harmonic_analysis:382 t/test_stage_d4:test_co_evolution_uses_the_instantaneous_ratio:567,571` · I `t/test_stage_d4:test_co_evolution_uses_the_instantaneous_ratio:559`

### Apelanți — `phonolab/incremental.py`

- `Kernel@52` — A `p/incremental:_window_kernel:84,104 p/incremental:incremental_run:208` · I `p/fourier:module:19`
- `Kernel.taps@60` — P `t/test_incremental:test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise:28`
- `Kernel.half_width@64` — —
- `Kernel.identity@68` — P `p/incremental:apply_kernel:116`
- `window_kernel@72` — A `p/doctor:_incremental_fourier:356 p/fourier:SpectralEngine._incremental_kernel:826 t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:91 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:70 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:50 t/test_incremental:test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise:27` · I `p/doctor:_incremental_fourier:347 p/fourier:module:19 t/test_incremental:module:9`
- `_window_kernel@79` — A `p/incremental:window_kernel:75`
- `_full@107` — A `p/incremental:apply_kernel:139,147`
- `apply_kernel@114` — A `p/incremental:incremental_run:217,259,308,313`
- `_real_dtype@154` — A `p/incremental:_tables:169 p/incremental:incremental_run:214`
- `_tables@159` — A `p/incremental:_block_spectra:180 p/incremental:incremental_run:224,280`
- `_block_spectra@178` — A `p/incremental:incremental_run:246,293`
- `incremental_run@195` — A `p/fourier:SpectralEngine._compute_incremental:860 p/fourier:_calibrated_decision.incremental:173 t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:91 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:70 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:54` · I `p/fourier:module:19 t/test_incremental:module:9`
- `width_of@329` — A `p/incremental:incremental_run:271,319`
- `_block_groups@334` — A `p/incremental:incremental_run:227,282`
- `uniform_runs@344` — A `p/fourier:SpectralEngine._compute_incremental:842 t/test_incremental:test_uniform_runs_partition_sorted_positions:99,103` · I `p/fourier:module:19 t/test_incremental:module:9`

### Apelanți — `phonolab/inference.py`

- `rank_normal@47` — A `p/inference:paired_unit_bootstrap:149`
- `_eligible@52` — A `p/inference:lambda_audit:380 p/inference:paired_unit_bootstrap:136`
- `_point@57` — A `p/inference:paired_unit_bootstrap:154 p/inference:paired_unit_bootstrap.replicate:173`
- `variance_profile@68` — A `p/inference:paired_unit_bootstrap:156`
- `_p_greater@109` — A `p/inference:paired_unit_bootstrap.test:220,224`
- `_ci@117` — A `p/inference:lambda_audit:427 p/inference:paired_unit_bootstrap:269 p/inference:paired_unit_bootstrap.test:220,224`
- `paired_unit_bootstrap@122` — A `p/cancellation:confirm:371 p/stage_d_audit:d3_checks:399 p/stage_d_audit:paired_rejections:364 t/test_stage_d3:_reduction:70 t/test_stage_d3:_rejections:38 t/test_stage_d3:test_min_statistic_is_tested_against_every_input_and_ambiguity_is_reported:60` · I `p/cancellation:confirm:358 p/stage_d_audit:d3_checks:374 p/stage_d_audit:paired_rejections:351 t/test_stage_d3:module:15`
- `paired_unit_bootstrap.replicate@167` — A `p/inference:paired_unit_bootstrap:193,199`
- `paired_unit_bootstrap.test@215` — A `p/inference:paired_unit_bootstrap:229,230,231,233,248,254`
- `_se@282` — A `p/inference:_interval:293 p/inference:paired_unit_bootstrap.test:217`
- `_interval@292` — A `p/inference:paired_unit_bootstrap:236,262,264`
- `_marginal_rule@300` — A `p/inference:paired_unit_bootstrap:278`
- `reduction_type@309` — A `p/cancellation:confirm:420 p/stage_d_audit:d3_checks:401 t/test_stage_d3:_reduction:73` · I `p/cancellation:confirm:358 p/stage_d_audit:d3_checks:374 t/test_stage_d3:module:15`
- `bh@331` — A `p/cancellation:confirm:405,408` · I `p/cancellation:confirm:358`
- `_unit_means@344` — A `p/inference:lambda_audit:454,455 p/inference:lambda_audit.estimate:391,392`
- `lambda_audit@362` — A `p/stage_d:cancellation:1817 p/stage_d_audit:d3_checks:414 t/test_stage_d3:test_lambda_audit_shows_attenuation_and_recovers_the_coefficient:175` · I `p/stage_d:cancellation:1807 p/stage_d_audit:d3_checks:374 t/test_stage_d3:module:15`
- `lambda_audit.estimate@390` — A `p/inference:lambda_audit:412,421,436,442,451`

### Apelanți — `phonolab/invariance.py`

- `_matrix@34` — A `p/invariance:invariance_report:104`
- `_loso_accuracy@42` — —
- `_loso_codes@50` — A `p/invariance:_loso_accuracy:47 p/invariance:invariance_report:146,157`
- `_within_fraction@85` — A `p/invariance:invariance_report:167,173`
- `invariance_report@96` — A `p/end_to_end:_invariance:2021 p/research:Experiment.invariance:745 t/test_invariance:test_an_invariant_relation_is_verified_without_a_classifier:24 t/test_invariance:test_constant_outputs_and_a_single_speaker_are_reported_not_verified:60,61 t/test_invariance:test_labels_unrelated_to_the_outputs_fail_the_recording_permutation_test:43 t/test_invariance:test_multi_label_and_nonfinite_rows_are_excluded_and_complex_outputs_are_split:54 t/test_invariance:test_speaker_identity_is_not_mistaken_for_a_phonetic_invariant:35` · I `p/end_to_end:_invariance:2000 p/research:Experiment.invariance:727 t/test_invariance:module:3`

### Apelanți — `phonolab/jointbench.py`

- `_corpus@38` — A `p/jointbench:build:60`
- `_parse_mapping@49` — A `p/jointbench:run:194,198`
- `build@59` — A `p/jointbench:run:186`
- `score@95` — A `p/jointbench:run:238`
- `arguments@147` — A `p/cli:main:695 p/jointbench:main:172`
- `main@171` — A `p/jointbench:module:249`
- `run@176` — A `p/cli:main:699 p/jointbench:main:173`

### Apelanți — `phonolab/measure_audit.py`

- `_time@22` — A `p/measure_audit:_causal_signal:472 p/measure_audit:case_amplitude:164 p/measure_audit:case_chirps:95 p/measure_audit:case_constant:65 p/measure_audit:case_crossing:220 p/measure_audit:case_curvature:121 p/measure_audit:case_harmonics:427 p/measure_audit:case_multiresolution:369 p/measure_audit:case_near_zero:303 p/measure_audit:case_noise_and_transients:251 p/measure_audit:case_onsets:196 p/measure_audit:case_phase:335 p/measure_audit:case_regions:396 p/measure_audit:case_surfaces:583 p/measure_audit:case_truncation:557 p/measure_audit:run_audit:633`
- `_interior@26` — A `p/measure_audit:_best_track:49 p/measure_audit:case_amplitude:186 p/measure_audit:case_chirps:110 p/measure_audit:case_constant:81,88 p/measure_audit:case_curvature:147 p/measure_audit:case_harmonics:439,443,444 p/measure_audit:case_noise_and_transients:284,288`
- `_clean@30` — A `p/measure_audit:_best_track:48 p/measure_audit:case_constant:80 p/measure_audit:case_crossing:230 p/measure_audit:case_harmonics:442 p/measure_audit:case_multiresolution:379,380 p/measure_audit:case_near_zero:313 p/measure_audit:case_noise_and_transients:283`
- `_stats@36` — A `p/measure_audit:case_amplitude:189,190 p/measure_audit:case_chirps:113,114,115 p/measure_audit:case_constant:85,86,87 p/measure_audit:case_crossing:244 p/measure_audit:case_curvature:153,154,155,158 p/measure_audit:case_harmonics:458,459 p/measure_audit:case_near_zero:315,316 p/measure_audit:case_noise_and_transients:287`
- `_best_track@44` — A `p/measure_audit:case_amplitude:181 p/measure_audit:case_chirps:105 p/measure_audit:case_constant:76 p/measure_audit:case_curvature:142 p/measure_audit:case_multiresolution:376,377 p/measure_audit:case_near_zero:312 p/measure_audit:case_noise_and_transients:282 p/measure_audit:case_onsets:205`
- `_margin@58` — A `p/measure_audit:case_amplitude:173 p/measure_audit:case_chirps:102 p/measure_audit:case_constant:73 p/measure_audit:case_curvature:139 p/measure_audit:case_harmonics:434,437,444 p/measure_audit:case_near_zero:312 p/measure_audit:case_noise_and_transients:281`
- `case_constant@64` — R `p/measure_audit:module:617`
- `case_chirps@94` — R `p/measure_audit:module:617`
- `case_curvature@120` — R `p/measure_audit:module:617`
- `case_amplitude@163` — R `p/measure_audit:module:618`
- `case_onsets@195` — R `p/measure_audit:module:618`
- `case_crossing@219` — R `p/measure_audit:module:618`
- `case_noise_and_transients@249` — R `p/measure_audit:module:619`
- `case_near_zero@302` — R `p/measure_audit:module:619`
- `case_phase@334` — R `p/measure_audit:module:620`
- `case_multiresolution@367` — R `p/measure_audit:module:620`
- `case_regions@392` — R `p/measure_audit:module:620`
- `case_harmonics@425` — R `p/measure_audit:module:620`
- `case_reconstruction@463` — R `p/measure_audit:module:621`
- `_causal_signal@470` — A `p/measure_audit:case_streaming:511,544`
- `_stream@479` — A `p/measure_audit:case_streaming:521`
- `case_streaming@501` — R `p/measure_audit:module:621`
- `case_truncation@556` — R `p/measure_audit:module:621`
- `case_surfaces@568` — R `p/measure_audit:module:622`
- `case_surfaces.measured@588` — A `p/measure_audit:case_surfaces:592,595,600,601,602`
- `run_audit@626` — A `p/measure_audit:write_audit:804`
- `_max@649` — A `p/measure_audit:checks:673,674,675,680,682,683,687,690,694,697`
- `checks@656` — A `p/measure_audit:write_audit:805`
- `checks.check@660` — A `p/measure_audit:checks:667,673,674,675,680,682,683,686,689,690,694,696,703,704,707,711,712,715,716,722,726,727,731,733,734,735,739,740,742,744,746,749,750,751,752,753,757`
- `_cell@761` — A `p/measure_audit:markdown:777`
- `markdown@771` — A `p/measure_audit:write_audit:810`
- `_jsonable@786` — A `b/measure_benchmark:main:108,110,113 p/measure_audit:_jsonable:788,790 p/measure_audit:write_audit:809` · I `b/measure_benchmark:module:26`
- `write_audit@800` — A `b/measure_benchmark:main:102 p/cli:main:817` · I `b/measure_benchmark:module:26 p/cli:main:815`

### Apelanți — `phonolab/measure_run.py`

- `MeasureResumeError@48` — A `p/measure_run:_check_meta:205 p/measure_run:measure_dataset:250` · R `t/test_stage_c:test_measure_dataset_resume_and_regeneration:364,385` · I `t/test_stage_c:test_measure_dataset_resume_and_regeneration:356`
- `_encode@52` — A `p/measure_run:_encode:58,60 p/measure_run:pack:143`
- `_decode@71` — A `p/measure_run:_decode:77,79 p/measure_run:unpack:154`
- `compact@90` — A `b/measure_benchmark:timing:70 p/measure_run:measure_dataset:302` · I `b/measure_benchmark:module:27`
- `regenerate@112` — A `p/measure_run:load_measurement:383`
- `pack@140` — A `b/measure_benchmark:timing:70 p/measure_run:measure_dataset:302` · I `b/measure_benchmark:module:27`
- `unpack@150` — A `p/measure_run:load_measurement:382`
- `_connect@157` — A `p/measure_run:measure_dataset:241`
- `record_metadata@178` — A `p/measure_run:measure_dataset:259,276`
- `_metadata_hash@192` — A `p/measure_run:measure_dataset:260,286,303`
- `_check_meta@198` — A `p/measure_run:measure_dataset:245`
- `summary_of@212` — A `p/measure_run:measure_dataset:297`
- `measure_dataset@228` — A `p/cli:main:809 t/test_stage_c:test_measure_dataset_resume_and_regeneration:360,362,365,386 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:96 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:321,328 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:283,290 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:258,264` · I `p/cli:main:806 t/test_stage_c:test_measure_dataset_resume_and_regeneration:356 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:93 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:306 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:278 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:254`
- `partition_integrity@344` — A `p/measure_run:measure_dataset:314 t/test_stage_c_fixes:test_partition_integrity_flags_stored_leaks:340` · I `t/test_stage_c_fixes:test_partition_integrity_flags_stored_leaks:332`
- `stored_metadata@364` — A `t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:268` · I `t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:254`
- `load_measurement@373` — A `t/test_stage_c:test_measure_dataset_resume_and_regeneration:370 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:101` · I `t/test_stage_c:test_measure_dataset_resume_and_regeneration:356 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:93`
- `stored_config@386` — A `p/measure_run:load_measurement:383`

### Apelanți — `phonolab/measurement.py`

- `flag_names@154` — A `t/test_stage_c:test_flags_and_peaks:302` · I `t/test_stage_c:module:17`
- `cause_names@175` — —
- `chi2_1_quantile@189` — A `p/measurement:Resolution._peak_rows:860`
- `sample_statistics@203` — A `p/measurement:frame_format:274`
- `frame_reduce@221` — A `p/measurement:frame_format:275,276,277,295`
- `frame_format@256` — A `p/measurement:Resolution.__init__:642`
- `window_leakage@304` — A `p/measurement:Resolution._interference_d2:959`
- `_taper_spectra@318` — A `p/measurement:Resolution._interference_d2:921`
- `collinear_distance@327` — A `p/measurement:Resolution._interference_d2:969`
- `collinear_distance.evaluate@344` — A `p/measurement:collinear_distance:359,363,370`
- `MeasureConfig@379` — A `b/measure_benchmark:main:101,105,111 p/causal:StreamAnalyzer.__init__:1013 p/context:measure_context:529 p/measure_audit:case_surfaces:586,595,598 p/measure_audit:run_audit:627 p/measure_run:measure_dataset:232 p/measurement:analyze:1015 p/measurement:analyze_interior:1050 p/phase_audit:phase_sensitivity:281 p/resolution_study:empirical_coverage:152,169,173 p/stage_d:collect_events:357 p/stage_d_audit:d2_checks:283 p/stage_d_audit:uncertainty_calibration:222 p/surface_audit:family_energy:67 p/surface_audit:family_limits:335,354 p/surface_audit:family_shape:95 p/surface_audit:family_structures:253,315 p/surface_audit:family_temporal:139 p/uncertainty:perturbation_sensitivity:245 t/test_stage_c:module:21 t/test_stage_c:test_config_and_grid:40,41,44,46 t/test_stage_c:test_latency_report:337 t/test_stage_c:test_measure_dataset_resume_and_regeneration:365 t/test_stage_c2:test_absent_requires_every_frame_measurable_and_nothing_flagged:355 t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:303 t/test_stage_c2:test_changed_audio_with_the_same_name_is_remeasured:432 t/test_stage_c2:test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive:95 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:271 t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:108,117,120,126 t/test_stage_c2:test_internal_values_and_states_do_not_depend_on_the_exterior:81 t/test_stage_c2:test_interval_change_recomputes_only_that_interval:458 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:582 t/test_stage_c2:test_low_amplitude_and_unresolved_components_never_become_absent:319,324 t/test_stage_c2:test_metadata_change_reuses_the_acoustics:412 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:486 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:340,343,347 t/test_stage_c2:test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution:146 t/test_stage_c2:test_peak_persistence_counts_only_times_both_resolutions_measure:297 t/test_stage_c2:test_record_analysis_cannot_produce_internal_descriptors:133 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:168 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:192,196 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:526 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:559 t/test_stage_c2:test_temporal_derivatives_never_span_a_gap:213,218 t/test_stage_c2:test_track_slope_is_not_fitted_across_an_interruption:256 t/test_stage_c3:sine16:279 t/test_stage_c3:sine_16_64:355 t/test_stage_c5:module:20 t/test_stage_c5:test_a_nearly_identical_resolution_adds_no_mixture_claim:206 t/test_stage_c5:test_available_sample_covers_the_residual:280 t/test_stage_c5:test_causal_engine_applies_the_offline_rule:240 t/test_stage_c5:test_each_point_counts_one_frame_per_longer_resolution:189 t/test_stage_c5:test_harmonic_complex_off_harmonic_points_are_never_clean:161 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:299 t/test_stage_c5:test_local_measurements_do_not_depend_on_other_resolutions:216 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:152 t/test_stage_c5:test_simultaneous_components_are_detected_where_a_longer_window_resolves_them:138 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:252 t/test_stage_c5:test_vibrato_is_one_component_at_every_resolution:127 t/test_stage_c5b:_points:21 t/test_stage_c5b:test_stft_reconstruction_is_exact_at_every_resolution:89 t/test_stage_c_context:_measure:94 t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:173 t/test_stage_c_context:test_gradients_and_displacement_follow_a_chirp:154 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:283 t/test_stage_c_context:test_new_cosine_windows_measure_a_tone:64 t/test_stage_c_context:test_parameter_exploration_uses_train_only:359,360 t/test_stage_c_context:test_parameter_roles_cover_every_field_and_reliability_only_tightens:36,40,41 t/test_stage_c_context:test_record_analysis_is_refused_for_internal_descriptors:112 t/test_stage_c_context:test_resolutions_up_to_240_ms_and_very_short:46,49,51 t/test_stage_c_context:test_transient_states:192 t/test_stage_c_fixes:module:15,16 t/test_stage_c_fixes:test_causal_cross_resolution_alignment_uses_window_centres:71 t/test_stage_c_fixes:test_describe_follows_the_alignment:59 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:321,328 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:282 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:381 t/test_stage_d2:_components:76 t/test_stage_d2:test_cross_resolution_correspondence_is_physical_not_by_rank:156 t/test_stage_d2:test_crossing_components_lose_their_certain_rank_but_stay_measured:283 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:110 t/test_stage_d2:test_every_component_is_measured_without_a_rank_cap:377 t/test_stage_d2:test_per_point_uncertainty_calibration_is_conservative:308 t/test_stage_d2:test_relative_phase_is_distinctive_and_time_shift_invariant:170,178 t/test_stage_d2:test_spectral_shape_without_peaks_is_seen_by_the_band_family:129 t/test_stage_d4:_events:23 t/test_stage_d5:_features:19 t/test_stage_d5:_table:247` · I `b/measure_benchmark:module:28 p/causal:module:60 p/cli:main:807,816,832,862,871 p/context:module:41 p/events:module:88 p/measure_audit:module:16 p/measure_run:module:42 p/phase_audit:module:56 p/resolution_study:module:39 p/stage_d:module:66 p/stage_d_audit:d2_checks:253 p/stage_d_audit:uncertainty_calibration:218 p/surface_audit:module:24 p/tracking:module:35 p/uncertainty:module:43 t/test_stage_c:module:17 t/test_stage_c2:module:12 t/test_stage_c3:module:19 t/test_stage_c5:module:15 t/test_stage_c5b:module:10 t/test_stage_c_context:module:10 t/test_stage_c_fixes:module:11 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:378 t/test_stage_d2:module:19 t/test_stage_d4:module:15 t/test_stage_d5:module:12`
- `MeasureConfig.__post_init__@405` — P `b/measure_benchmark:main:101,105,111 p/causal:StreamAnalyzer.__init__:1013 p/context:measure_context:529 p/measure_audit:case_surfaces:586,595,598 p/measure_audit:run_audit:627 p/measure_run:measure_dataset:232 p/measurement:analyze:1015 p/measurement:analyze_interior:1050 p/phase_audit:phase_sensitivity:281 p/resolution_study:empirical_coverage:152,169,173 p/stage_d:collect_events:357 p/stage_d_audit:d2_checks:283 p/stage_d_audit:uncertainty_calibration:222 p/surface_audit:family_energy:67 p/surface_audit:family_limits:335,354 p/surface_audit:family_shape:95 p/surface_audit:family_structures:253,315 p/surface_audit:family_temporal:139 p/uncertainty:perturbation_sensitivity:245 t/test_stage_c:module:21 t/test_stage_c:test_config_and_grid:40,41,44,46 t/test_stage_c:test_latency_report:337 t/test_stage_c:test_measure_dataset_resume_and_regeneration:365 t/test_stage_c2:test_absent_requires_every_frame_measurable_and_nothing_flagged:355 t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:303 t/test_stage_c2:test_changed_audio_with_the_same_name_is_remeasured:432 t/test_stage_c2:test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive:95 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:271 t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:108,117,120,126 t/test_stage_c2:test_internal_values_and_states_do_not_depend_on_the_exterior:81 t/test_stage_c2:test_interval_change_recomputes_only_that_interval:458 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:582 t/test_stage_c2:test_low_amplitude_and_unresolved_components_never_become_absent:319,324 t/test_stage_c2:test_metadata_change_reuses_the_acoustics:412 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:486 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:340,343,347 t/test_stage_c2:test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution:146 t/test_stage_c2:test_peak_persistence_counts_only_times_both_resolutions_measure:297 t/test_stage_c2:test_record_analysis_cannot_produce_internal_descriptors:133 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:168 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:192,196 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:526 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:559 t/test_stage_c2:test_temporal_derivatives_never_span_a_gap:213,218 t/test_stage_c2:test_track_slope_is_not_fitted_across_an_interruption:256 t/test_stage_c3:sine16:279 t/test_stage_c3:sine_16_64:355 t/test_stage_c5:module:20 t/test_stage_c5:test_a_nearly_identical_resolution_adds_no_mixture_claim:206 t/test_stage_c5:test_available_sample_covers_the_residual:280 t/test_stage_c5:test_causal_engine_applies_the_offline_rule:240 t/test_stage_c5:test_each_point_counts_one_frame_per_longer_resolution:189 t/test_stage_c5:test_harmonic_complex_off_harmonic_points_are_never_clean:161 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:299 t/test_stage_c5:test_local_measurements_do_not_depend_on_other_resolutions:216 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:152 t/test_stage_c5:test_simultaneous_components_are_detected_where_a_longer_window_resolves_them:138 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:252 t/test_stage_c5:test_vibrato_is_one_component_at_every_resolution:127 t/test_stage_c5b:_points:21 t/test_stage_c5b:test_stft_reconstruction_is_exact_at_every_resolution:89 t/test_stage_c_context:_measure:94 t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:173 t/test_stage_c_context:test_gradients_and_displacement_follow_a_chirp:154 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:283 t/test_stage_c_context:test_new_cosine_windows_measure_a_tone:64 t/test_stage_c_context:test_parameter_exploration_uses_train_only:359,360 t/test_stage_c_context:test_parameter_roles_cover_every_field_and_reliability_only_tightens:36,40,41 t/test_stage_c_context:test_record_analysis_is_refused_for_internal_descriptors:112 t/test_stage_c_context:test_resolutions_up_to_240_ms_and_very_short:46,49,51 t/test_stage_c_context:test_transient_states:192 t/test_stage_c_fixes:module:15,16 t/test_stage_c_fixes:test_causal_cross_resolution_alignment_uses_window_centres:71 t/test_stage_c_fixes:test_describe_follows_the_alignment:59 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:321,328 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:282 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:381 t/test_stage_d2:_components:76 t/test_stage_d2:test_cross_resolution_correspondence_is_physical_not_by_rank:156 t/test_stage_d2:test_crossing_components_lose_their_certain_rank_but_stay_measured:283 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:110 t/test_stage_d2:test_every_component_is_measured_without_a_rank_cap:377 t/test_stage_d2:test_per_point_uncertainty_calibration_is_conservative:308 t/test_stage_d2:test_relative_phase_is_distinctive_and_time_shift_invariant:170,178 t/test_stage_d2:test_spectral_shape_without_peaks_is_seen_by_the_band_family:129 t/test_stage_d4:_events:23 t/test_stage_d5:_features:19 t/test_stage_d5:_table:247`
- `MeasureConfig.to_dict@426` — A `b/measure_benchmark:main:107 p/context:measurement_key:377 p/events:events_key:1923 p/measure_run:_check_meta:199 p/measurement:MeasureConfig.key:446 p/measurement:MeasureConfig.parameter_roles:431 t/test_stage_c:test_config_and_grid:42 t/test_stage_d5:_table:254`
- `MeasureConfig.parameter_roles@429` — A `t/test_stage_c_context:test_parameter_roles_cover_every_field_and_reliability_only_tightens:41`
- `MeasureConfig.from_dict@437` — A `p/cli:main:808,817,833,863,876 p/context:_measure_source:392 p/context:verify_provenance:661 p/measure_run:stored_config:392 p/stage_d:_events_source:123 p/stage_d:eventset_provenance:491 t/test_stage_c:test_config_and_grid:42`
- `MeasureConfig.key@443` — A `b/measure_benchmark:main:107 p/context:measurement_key:377 p/events:events_key:1923 p/measure_run:_check_meta:199 p/stage_d:eventset_provenance:492 t/test_stage_c:test_config_and_grid:40,41`
- `MeasureConfig.specs@450` — A `p/causal:CausalEngine.__init__:838 p/context:admissibility:362 p/surface_audit:family_structures:280 p/tracking:latency_report:1190 t/test_stage_c:test_config_and_grid:37 t/test_stage_c:test_original_complex_stft_is_kept:54 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:302 t/test_stage_c_context:test_resolutions_up_to_240_ms_and_very_short:47,49 t/test_stage_c_fixes:test_causal_cross_resolution_alignment_uses_window_centres:67,71 t/test_stage_c_fixes:test_declared_latency_covers_measured_availability:354`
- `_dirichlet@466` — A `p/measurement:cosine_window_response:488,491,492`
- `cosine_window_response@480` — A `p/crossres:resolution_bins:279,282 p/events:_coherent_test:1199,1213 p/events:_group_check:1315,1316 p/measurement:window_leakage:311,312,313 p/measurement:window_response:512 p/surfaces:leakage_kernel:194,196 t/test_stage_c5:test_two_component_resolution_is_the_minus_6_db_width:105,106` · I `p/crossres:module:84 p/events:_coherent_test:1193 p/events:_group_check:1312 p/surfaces:module:52 t/test_stage_c5:module:15`
- `window_response@496` — A `p/causal:_ResolutionState._envelope_crossing:595 p/measure_audit:case_surfaces:581,582 p/measurement:Resolution.window_transform:773 p/measurement:window_response:515 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:83,84` · I `p/causal:module:60 p/measure_audit:case_surfaces:572 t/test_stage_c_context:module:10`
- `_cosine_tapers@528` — A `p/measurement:Resolution.__init__:616 p/measurement:_taper_spectra:321`
- `Peaks@541` — A `p/measurement:Peaks.take:578 p/measurement:Resolution._peak_rows:898` · R `p/causal:StreamAnalyzer._start:1036 p/causal:_ResolutionState.__init__:282` · I `p/causal:module:60 p/measure_audit:module:16 p/tracking:module:35`
- `Peaks.empty@564` — A `p/causal:StreamAnalyzer.push:1054 p/causal:StreamFrames.__init__:1154 p/measurement:Peaks.concatenate:571 p/measurement:Resolution._peak_rows:837`
- `Peaks.concatenate@569` — A `p/causal:StreamAnalyzer.all_peaks:1102 p/causal:StreamFrames.__init__:1154`
- `Peaks.__len__@574` — —
- `Peaks.take@577` — A `p/causal:_ResolutionState.ingest:302,309 p/tracking:Tracker.step:196 p/tracking:lobe_residual:942 p/tracking:long_frames:972`
- `Peaks.amplitude_db@581` — —
- `Resolution@586` — A `p/causal:StreamAnalyzer.push:1057 p/measurement:analyze:1022 p/measurement:analyze_interior:1058` · I `p/causal:module:60 p/surfaces:module:52 p/tracking:module:35`
- `Resolution.__init__@589` — P `p/causal:StreamAnalyzer.push:1057 p/measurement:analyze:1022 p/measurement:analyze_interior:1058`
- `Resolution.bin_hz@646` — P `p/measurement:Resolution._interference_d2:942 p/measurement:Resolution._peak_rows:842 p/measurement:Resolution._reliability:790,791,799 p/surfaces:cross_resolution:740 p/surfaces:surface_descriptors:461,468,474 p/tracking:descriptors:538,554 p/tracking:long_frames:983,988,997 p/tracking:regions:814 p/tracking:track_resolution:294`
- `Resolution.power@650` — R `p/causal:StreamAnalyzer.push:1061,1065 p/measurement:Resolution._floors:702 p/measurement:Resolution._interference_d2:953 p/measurement:Resolution._reliability:780,783,784 p/measurement:Resolution._valid:655 p/measurement:Resolution.peaks:828,830,831 p/measurement:Resolution.snr_db:769 p/surfaces:energy_spectrum:173 p/surfaces:surface_descriptors:450,473,477 p/tracking:regions:811,812,813 p/tracking:store_from_resolution:690`
- `Resolution._valid@654` — R `p/measurement:Resolution._reliability:785,788 p/measurement:Resolution.frequency:663 p/measurement:Resolution.frequency_lag:671 p/measurement:Resolution.time_shift:681`
- `Resolution.frequency@658` — R `p/measurement:Resolution._interference_d2:967 p/measurement:Resolution._peak_rows:838,846 p/measurement:Resolution._reliability:790,791,794,801`
- `Resolution.frequency_lag@666` — R `p/measurement:Resolution._peak_rows:900 p/measurement:Resolution._reliability:791`
- `Resolution.time_shift@674` — R `p/causal:StreamAnalyzer.push:1061 p/measurement:Resolution._interference_d2:966 p/measurement:Resolution._peak_rows:845,871,899 p/measurement:Resolution._reliability:792 p/tracking:store_from_resolution:690`
- `Resolution.centre_offset@684` — P `p/measurement:Resolution._reliability:792`
- `Resolution.window_energy@689` — P `p/measurement:Resolution._floors:701 p/measurement:Resolution._interference_d2:950,964 p/measurement:Resolution.noise_variance:764`
- `Resolution.quantile_factor@694` — P `p/measurement:Resolution._floors:701 p/measurement:Resolution.noise_variance:764`
- `Resolution._floors@699` — R `p/measurement:Resolution.artifact_floor:741 p/measurement:Resolution.dither_condition_observed:747 p/measurement:Resolution.floor:723 p/measurement:Resolution.format_floor:730 p/measurement:Resolution.precision_floor:735`
- `Resolution.floor@719` — P `p/causal:StreamAnalyzer.push:1062 p/measurement:Resolution.noise_variance:764 p/measurement:Resolution.snr_db:769 p/tracking:long_frames:982`
- `Resolution.format_floor@726` — P `p/measurement:Resolution._reliability:782`
- `Resolution.precision_floor@733` — —
- `Resolution.artifact_floor@738` — P `p/causal:StreamAnalyzer.push:1062 p/measurement:Resolution._interference_d2:963 p/measurement:Resolution._reliability:784 p/measurement:Resolution.peaks:831 p/surfaces:floor_energy:179 p/surfaces:surface_descriptors:453,475 p/tracking:regions:815 p/tracking:store_from_resolution:690`
- `Resolution.dither_condition_observed@744` — P `p/measurement:Resolution.dithered:752 p/measurement:Resolution.format_interpretation:759`
- `Resolution.dithered@750` — —
- `Resolution.format_interpretation@755` — —
- `Resolution.noise_variance@762` — P `p/measurement:Resolution._interference_d2:964`
- `Resolution.snr_db@767` — R `p/measurement:Resolution._peak_rows:900 p/measurement:Resolution._reliability:781 p/measurement:Resolution.peaks:831`
- `Resolution.window_transform@771` — A `p/measurement:Resolution._interference_d2:961,962 p/measurement:Resolution._peak_rows:884,894 p/tracking:descriptors:541`
- `Resolution._reliability@776` — R `p/measurement:Resolution.causes:823 p/measurement:Resolution.flags:817`
- `Resolution.flags@815` — P `p/measurement:Resolution._peak_rows:839`
- `Resolution.causes@820` — P `p/measurement:Resolution._peak_rows:863`
- `Resolution.peaks@826` — A `p/causal:StreamAnalyzer.push:1059 p/surfaces:cross_resolution:730,731 p/surfaces:surface_descriptors:495 p/tracking:track_resolution:296`
- `Resolution._peak_rows@835` — A `p/measurement:Resolution.peaks:833`
- `Resolution._interference_d2@903` — A `p/measurement:Resolution._peak_rows:858`
- `Resolution._interference_d2.pq@933` — A `p/measurement:Resolution._interference_d2:943,945,947`
- `Resolution.istft@975` — —
- `Analysis@980` — A `p/causal:StreamAnalyzer.analysis_view:1114 p/measurement:analyze:1024 p/measurement:analyze_interior:1061` · I `p/causal:module:60 p/surfaces:module:52 p/tracking:module:35`
- `Analysis.common_anchors@993` — P `p/measure_audit:case_multiresolution:373,385 p/measurement:Analysis.aligned:1003 t/test_stage_c:test_original_complex_stft_is_kept:59,60,62`
- `Analysis.aligned@1000` — A `t/test_stage_c:test_original_complex_stft_is_kept:62`
- `Analysis.resolution@1006` — —
- `analyze@1010` — A `b/measure_benchmark:timing:57,65,74,77 p/context:_measure_source:402 p/events:measure_events:550,553 p/measure_audit:case_amplitude:169 p/measure_audit:case_chirps:98 p/measure_audit:case_constant:68 p/measure_audit:case_crossing:224 p/measure_audit:case_curvature:128 p/measure_audit:case_harmonics:430 p/measure_audit:case_multiresolution:371 p/measure_audit:case_near_zero:307,320 p/measure_audit:case_noise_and_transients:259,277,292 p/measure_audit:case_onsets:199 p/measure_audit:case_phase:338 p/measure_audit:case_reconstruction:466 p/measure_audit:case_regions:406 p/measure_audit:case_streaming:512,546 p/measure_audit:case_surfaces:598 p/measure_audit:case_truncation:558 p/measure_audit:run_audit:636 p/measure_run:measure_dataset:293 p/stage_d:_events_source:131 p/stage_d_audit:uncertainty_calibration:231 p/surface_audit:family_structures:315 p/surfaces:measure_interval:860,865 t/test_stage_c:test_deterministic_regeneration:346 t/test_stage_c:test_flags_and_peaks:288,300 t/test_stage_c:test_measure_dataset_resume_and_regeneration:369 t/test_stage_c:test_no_invented_points_when_unresolvable:92 t/test_stage_c:test_original_complex_stft_is_kept:53 t/test_stage_c:test_relations_and_event_order:320 t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:303 t/test_stage_c2:test_record_analysis_cannot_produce_internal_descriptors:133 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:527 t/test_stage_c3:sine16:279 t/test_stage_c3:sine_16_64:354 t/test_stage_c5:_evidence:175 t/test_stage_c5:test_a_nearly_identical_resolution_adds_no_mixture_claim:206 t/test_stage_c5:test_available_sample_covers_the_residual:281 t/test_stage_c5:test_harmonic_complex_off_harmonic_points_are_never_clean:161 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:301 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:152,154 t/test_stage_c5:test_simultaneous_components_are_detected_where_a_longer_window_resolves_them:140 t/test_stage_c5:test_single_component_is_never_a_mixture:119 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:254 t/test_stage_c5:test_vibrato_is_one_component_at_every_resolution:127 t/test_stage_c5b:_points:21 t/test_stage_c5b:test_stft_reconstruction_is_exact_at_every_resolution:89 t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:173 t/test_stage_c_context:test_new_cosine_windows_measure_a_tone:64 t/test_stage_c_context:test_record_analysis_is_refused_for_internal_descriptors:112 t/test_stage_c_context:test_resolutions_up_to_240_ms_and_very_short:53 t/test_stage_c_context:test_transient_states:192 t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:139 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:100 t/test_stage_c_fixes:test_declared_latency_covers_measured_availability:351 t/test_stage_c_fixes:test_describe_follows_the_alignment:48,57,59 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:208,217 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:185,187 t/test_stage_c_fixes:test_prefix_on_every_quantity:121,122,129,130 t/test_stage_c_fixes:test_stationary_tone_is_not_nonstationary_in_causal_mode:78 t/test_stage_d2:test_per_point_uncertainty_calibration_is_conservative:316` · I `b/measure_benchmark:module:28 p/context:module:41 p/events:measure_events:543 p/measure_audit:module:16 p/measure_run:module:42 p/stage_d:module:66 p/stage_d_audit:uncertainty_calibration:218 p/surface_audit:family_structures:312 p/surfaces:measure_interval:853 t/test_stage_c:module:17 t/test_stage_c2:module:12 t/test_stage_c3:module:19 t/test_stage_c5:module:15 t/test_stage_c5b:module:10 t/test_stage_c_context:module:10 t/test_stage_c_fixes:module:11 t/test_stage_d2:module:19`
- `interior_anchors@1027` — A `p/measurement:analyze_interior:1059`
- `analyze_interior@1039` — A `p/events:measure_events:547 p/surface_audit:family_energy:69 p/surface_audit:family_shape:97 p/surface_audit:family_temporal:149,191 p/surfaces:measure_interval:857 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:273 t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:126 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:347 t/test_stage_c2:test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution:147,157 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:169,173 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:196` · I `p/events:measure_events:543 p/surface_audit:module:24 p/surfaces:measure_interval:853 t/test_stage_c2:module:12`
- `reconstruction_error@1065` — A `p/measure_audit:case_reconstruction:467 t/test_stage_c5b:test_stft_reconstruction_is_exact_at_every_resolution:89` · I `p/measure_audit:module:16 t/test_stage_c5b:module:10`
- `amplitude_dbfs@1073` — —

### Apelanți — `phonolab/negatives.py`

- `NegativeImportError@72` — A `p/negatives:_assign_roles:291 p/negatives:_check_update:538 p/negatives:_esc50:123,127 p/negatives:_folder:255,261 p/negatives:_fsd50k:160,169 p/negatives:_musan:212 p/negatives:import_negatives:369,372,374,377,381,403,406,452` · R `t/test_stage_b:test_esc50_requires_the_licence_and_keeps_groups_inside_one_role:204 t/test_stage_b:test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences:246 t/test_stage_b:test_musan_imports_noise_and_vocal_free_music_only:265 t/test_stage_b:test_own_recordings_chunking_resampling_and_incremental_update:277,287 t/test_stage_b_fixes:test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move:298 t/test_stage_b_fixes:test_update_of_an_earlier_manifest_is_verified_from_the_rows:326,328 t/test_stage_b_fixes:test_update_refuses_changed_import_parameters:312 t/test_stage_b_fixes:test_update_refuses_edited_splits_dropped_files_and_declared_role_changes:345,349,355` · I `t/test_stage_b:module:17 t/test_stage_b_fixes:module:257`
- `Item@77` — A `p/negatives:_esc50:140 p/negatives:_folder:256,267 p/negatives:_fsd50k:191 p/negatives:_musan:236`
- `_Plan@90` — A `p/negatives:import_negatives:382`
- `_Plan.skip@95` — A `p/negatives:_esc50:131,135 p/negatives:_folder:248,251,265 p/negatives:_fsd50k:175,178,182,187 p/negatives:_musan:222,231,234 p/negatives:import_negatives:419,424`
- `_token@101` — A `p/negatives:import_negatives:433,436,438`
- `_read_csv@106` — A `p/negatives:_esc50:128 p/negatives:_folder:244 p/negatives:_fsd50k:171`
- `_accepted@111` — A `p/negatives:import_negatives:378`
- `_esc50@121` — A `p/negatives:import_negatives:384`
- `_license_name@149` — A `p/negatives:_fsd50k:185`
- `_fsd50k@157` — A `p/negatives:import_negatives:386`
- `_musan_vocals@197` — A `p/negatives:_musan:226`
- `_musan@210` — A `p/negatives:import_negatives:388`
- `_folder@241` — A `p/negatives:import_negatives:390`
- `_hash_role@272` — A `p/negatives:_assign_roles:304`
- `_assign_roles@279` — A `p/negatives:import_negatives:412`
- `_chunks@308` — A `p/negatives:import_negatives:428`
- `_write_audio@319` — A `p/negatives:import_negatives:434`
- `_atomic_rows@344` — A `p/negatives:import_negatives:453,454`
- `import_negatives@361` — A `p/cli:main:781 t/test_stage_b:test_dataset_audit_reports_units_negatives_bounds_and_previous_use:299 t/test_stage_b:test_esc50_requires_the_licence_and_keeps_groups_inside_one_role:205,206 t/test_stage_b:test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences:247,248 t/test_stage_b:test_human_vocal_sounds_are_an_explicit_separate_group:219 t/test_stage_b:test_musan_imports_noise_and_vocal_free_music_only:266,267 t/test_stage_b:test_own_recordings_chunking_resampling_and_incremental_update:278,279,288,289,291 t/test_stage_b_fixes:test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move:283,286,292,299 t/test_stage_b_fixes:test_update_of_an_earlier_manifest_is_verified_from_the_rows:322,327,329,330 t/test_stage_b_fixes:test_update_refuses_changed_import_parameters:310,313,314 t/test_stage_b_fixes:test_update_refuses_edited_splits_dropped_files_and_declared_role_changes:341,346,350,356,358` · I `p/cli:main:780 t/test_stage_b:module:17 t/test_stage_b_fixes:module:257`
- `_check_update@470` — A `p/negatives:import_negatives:411`
- `_report@545` — A `p/negatives:import_negatives:455`

### Apelanți — `phonolab/optimize.py`

- `OptimizationResult@17` — A `p/optimize:_random_pattern_fit:543 p/optimize:optimize_coefficients:170`
- `OptimizationResult.to_dict@27` — A `p/optimize:fit_alignment.fit_reference:831 p/research:Experiment.fit_parameters:384`
- `finite_difference@40` — A `t/test_optimize:test_model_gradient_matches_finite_differences_with_groups:37 t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:139` · I `t/test_optimize:module:7 t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:128`
- `optimize_coefficients@55` — A `p/optimize:fit_alignment.fit_reference:829 p/optimize:fit_formula_parameters:1126 p/optimize:fit_model:601,604 t/test_optimize:test_bounded_projected_and_derivative_free_optimization:52 t/test_optimize:test_model_gradient_matches_finite_differences_with_groups:39` · I `t/test_optimize:module:7`
- `optimize_coefficients.evaluate@101` — A `p/optimize:optimize_coefficients:135,144,168 p/optimize:optimize_coefficients.function:160 p/optimize:optimize_coefficients.record:122`
- `optimize_coefficients.record@121` — A `p/optimize:optimize_coefficients:129,151` · R `p/optimize:optimize_coefficients:164`
- `optimize_coefficients.function@159` — R `p/optimize:optimize_coefficients:163`
- `_matrix@173` — A `p/optimize:FormulaModel.logits:286 p/optimize:fit_formula_parameters.value_at:1108 p/optimize:fit_model:571`
- `resolve_decision@199` — A `p/end_to_end:_Member.__init__:1034 p/optimize:fit_model:572 t/test_optimizer_audit:test_complex_outputs_get_a_quadratic_decision_by_default:72,73,74,75` · I `p/end_to_end:module:47 t/test_optimizer_audit:module:12`
- `decision_logits@225` — A `p/optimize:FormulaModel.logits:287`
- `FormulaModel@242` — A `p/end_to_end:_finish_evaluation:3208 p/optimize:fit_model:620` · I `p/end_to_end:module:47 t/test_optimize:module:7`
- `FormulaModel.__post_init__@255` — P `p/end_to_end:_finish_evaluation:3208 p/optimize:fit_model:620`
- `FormulaModel.classes@282` — —
- `FormulaModel.logits@285` — A `b/convex_reference:module:17 p/optimize:FormulaModel.predict_scores:290 p/optimize:fit_formula_parameters.value_at:1111`
- `FormulaModel.predict_scores@289` — A `p/optimize:FormulaModel.decisions:293 t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:67`
- `FormulaModel.decisions@292` — A `p/optimize:FormulaModel.predict:306`
- `FormulaModel.predict@305` — A `p/optimize:FormulaModel.predict_multilabel:311 t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:64 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:124`
- `FormulaModel.predict_multilabel@310` — A `t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:65`
- `FormulaModel.to_dict@313` — A `t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:66 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:193`
- `FormulaModel.from_dict@329` — A `t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:66`
- `ConstantFeatures@335` — A `p/end_to_end:_Engine.__init__:1183 p/end_to_end:_Member.__init__:1027 p/end_to_end:_finish_evaluation:3135 p/end_to_end:_initialize_member:2248 p/optimize:fit_model:584 p/research:Experiment._joint_models:411 p/research:Experiment.evaluate_group:606 p/research:Experiment.fit_alignments:348 p/research:Experiment.fit_parameters:376 t/test_research_audit:test_record_failure_separates_defects_from_rejections:267` · R `p/end_to_end:_prepare:2162 p/end_to_end:_train:2581 p/end_to_end:fit_joint_many:2148 t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:68 t/test_research_audit:test_record_failure_separates_defects_from_rejections:274` · I `p/end_to_end:module:47 p/research:module:27 t/test_optimize:module:7 t/test_research_audit:module:30`
- `_targets@339` — A `p/end_to_end:_Engine.__init__:1178 p/optimize:fit_formula_parameters:1057 p/optimize:fit_model:573` · I `p/end_to_end:module:47`
- `_weighted_samples@352` — A `p/end_to_end:_Engine.__init__:1219 p/optimize:fit_alignment:801 p/optimize:fit_formula_parameters:1058 p/optimize:fit_model:576` · I `p/end_to_end:module:47`
- `_group_contrasts@366` — A `p/optimize:classifier_objective:484 p/optimize:fit_formula_parameters.objective_on_logits:1080,1086`
- `_worst_pair_setup@398` — A `p/optimize:classifier_objective:488 t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:144` · I `t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:128`
- `_worst_pair@413` — A `p/optimize:classifier_objective.evaluate:502 t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:145` · I `t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:128`
- `classifier_objective@460` — A `p/optimize:fit_model:593 t/test_optimize:test_model_gradient_matches_finite_differences_with_groups:31 t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:136,149` · I `t/test_optimize:module:7 t/test_optimize:test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair:128`
- `classifier_objective.evaluate@490` — R `p/optimize:classifier_objective:525`
- `_random_pattern_fit@528` — A `p/optimize:fit_model:599`
- `fit_model@546` — A `b/convex_reference:module:14 p/end_to_end:_convex_decision:3029 p/end_to_end:_initialize_member:2255 p/optimize:fit_formula_parameters:1056,1129 p/research:Experiment._fit:311 t/test_optimize:test_decision_rule_accepts_complex_tensors_and_rejects_constant_features:63,69 t/test_optimizer_audit:test_complex_outputs_get_a_quadratic_decision_by_default:78 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:190` · I `b/convex_reference:module:8 p/end_to_end:module:47 p/research:module:27 t/test_optimize:module:7 t/test_optimizer_audit:module:12 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:183`
- `_marginals@624` — A `p/optimize:AlignmentLaw.coordinates:685 p/optimize:fit_alignment:811`
- `_axis@636` — A `p/optimize:AlignmentLaw.compensate:702 p/optimize:AlignmentLaw.coordinates:686,687 p/optimize:AlignmentLaw.transform:754,755 p/optimize:fit_alignment:812,813`
- `_quantiles@644` — A `p/optimize:AlignmentLaw.coordinates:689,690 p/optimize:fit_alignment:814,815`
- `AlignmentLaw@655` — A `p/optimize:fit_alignment:839 t/test_export:test_aligned_causal_terms_survive_export:224` · I `p/features:apply_alignment:405 t/test_export:test_aligned_causal_terms_survive_export:221 t/test_optimize:module:7`
- `AlignmentLaw.__post_init__@672` — P `p/optimize:fit_alignment:839 t/test_export:test_aligned_causal_terms_survive_export:224`
- `AlignmentLaw.coordinates@684` — A `p/optimize:AlignmentLaw.compensate:701`
- `AlignmentLaw.compensate@699` — A `p/optimize:AlignmentLaw.transform:758 t/test_optimize:test_alignment_changes_coordinates_without_rewriting_spectrum:80,86,90`
- `AlignmentLaw.transform@730` — —
- `AlignmentLaw.to_dict@767` — A `p/research:Experiment.fit_alignments:352 t/test_export:test_aligned_causal_terms_survive_export:228 t/test_optimize:test_alignment_changes_coordinates_without_rewriting_spectrum:89`
- `AlignmentLaw.from_dict@774` — A `p/features:apply_alignment:410 t/test_optimize:test_alignment_changes_coordinates_without_rewriting_spectrum:89`
- `fit_alignment@778` — A `p/research:Experiment.fit_alignments:350 t/test_optimize:test_alignment_changes_coordinates_without_rewriting_spectrum:79` · I `p/research:module:27 t/test_optimize:module:7`
- `fit_alignment.fit_reference@818` — A `p/optimize:fit_alignment:833,834`
- `fit_alignment.fit_reference.loss@822` — R `p/optimize:fit_alignment.fit_reference:829`
- `_node_paths@842` — A `p/end_to_end:_Member.__init__:1029,1074 p/optimize:Evolution.propose:967 p/optimize:Evolution.propose.mutate:941,948 p/optimize:_node_paths:845 p/optimize:fit_formula_parameters:1042` · I `p/end_to_end:module:47`
- `_replace@848` — A `p/optimize:Evolution.propose.mutate:959 p/optimize:_replace:853`
- `_node_key@857` — A `p/optimize:Evolution.observe:911` · R `p/optimize:_canonical:870`
- `_canonical@863` — A `p/optimize:Evolution.observe:895 p/optimize:Evolution.propose:966 p/optimize:_canonical:868`
- `Evolution@874` — A `p/research:discover:1186 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:94` · I `p/research:module:27 t/test_optimize:module:7`
- `Evolution.__init__@882` — P `p/research:discover:1186 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:94`
- `Evolution.observe@894` — A `t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:100,106`
- `Evolution._choice@914` — A `p/optimize:Evolution._parent:919,920 p/optimize:Evolution.propose.generate:935,936 p/optimize:Evolution.propose.mutate:941,948,950,953,954,958`
- `Evolution._parent@917` — A `p/optimize:Evolution.propose:963 p/optimize:Evolution.propose.mutate:948`
- `Evolution.propose@922` — A `t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:99,104`
- `Evolution.propose.generate@933` — A `p/optimize:Evolution.propose:965 p/optimize:Evolution.propose.generate:937 p/optimize:Evolution.propose.mutate:946`
- `Evolution.propose.mutate@940` — A `p/optimize:Evolution.propose:963`
- `Evolution.to_dict@986` — A `t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:101,108`
- `Evolution.from_dict@995` — A `p/research:discover:1186 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:101`
- `FormulaParameterFit@1008` — A `p/optimize:fit_formula_parameters:1130`
- `fit_formula_parameters@1014` — A `p/research:Experiment.fit_parameters:378 t/test_optimize:test_formula_ast_parameters_learn_from_multichannel_relationship:116` · I `p/research:module:27 t/test_optimize:module:7`
- `fit_formula_parameters.objective_on_logits@1066` — A `p/optimize:fit_formula_parameters.value_at:1123`
- `fit_formula_parameters.value_at@1099` — R `p/optimize:fit_formula_parameters:1126`

### Apelanți — `phonolab/phase_audit.py`

- `_source@82` — A `p/phase_audit:_transforms:123,131,149,150 p/uncertainty:_signal:152` · I `p/uncertainty:_signal:150`
- `_noise@116` — A `p/phase_audit:_transforms:125,129,148`
- `_transforms@120` — A `p/phase_audit:phase_sensitivity:288`
- `_components@154` — A `p/phase_audit:phase_sensitivity:290`
- `_phase_values@164` — A `p/phase_audit:phase_sensitivity:290`
- `_with_differences@194` — A `p/phase_audit:phase_sensitivity:290`
- `_match@215` — A `p/phase_audit:_compare:252`
- `_change@228` — A `p/phase_audit:_compare:267 t/test_stage_d4:test_phase_audit_tolerance_includes_the_measurement_spread:482,483` · I `t/test_stage_d4:test_phase_audit_tolerance_includes_the_measurement_spread:480`
- `_tolerance@238` — A `p/phase_audit:phase_sensitivity:311 t/test_stage_d4:test_phase_audit_tolerance_includes_the_measurement_spread:483,484` · I `t/test_stage_d4:test_phase_audit_tolerance_includes_the_measurement_spread:480`
- `_compare@243` — A `p/phase_audit:phase_sensitivity:295,297,299`
- `_next_resolution@271` — A `p/phase_audit:_compare:249`
- `phase_sensitivity@276` — A `p/stage_d_audit:d3_checks:433 t/test_stage_d3:test_phase_properties_moved_by_polarity_are_recording_sensitive:283 t/test_stage_d4:phase_audit:446` · R `p/stage_d:analyze:2532` · I `p/stage_d:module:54 p/stage_d_audit:d3_checks:375 t/test_stage_d3:test_phase_properties_moved_by_polarity_are_recording_sensitive:281 t/test_stage_d4:phase_audit:444`
- `_class_of@373` — A `p/phase_audit:compensation:461 p/phase_audit:phase_profiles:405`
- `phase_profiles@389` — A `p/stage_d:analyze:2540` · I `p/stage_d:module:54`
- `phase_rank@433` — A `p/stage_d:analyze:2594,2596 p/stage_d:cancellation:1774` · I `p/stage_d:module:54`
- `compensation@439` — A `p/stage_d:cancellation:1780` · I `p/stage_d:module:54`
- `recording_sensitive_properties@466` — A `p/stage_d:analyze:2533 t/test_stage_d3:test_phase_properties_moved_by_polarity_are_recording_sensitive:287 t/test_stage_d4:test_relative_phase_depends_on_polarity_not_on_the_time_origin:476` · I `p/stage_d:module:54 t/test_stage_d3:test_phase_properties_moved_by_polarity_are_recording_sensitive:281 t/test_stage_d4:test_relative_phase_depends_on_polarity_not_on_the_time_origin:469`

### Apelanți — `phonolab/pipeline.py`

- `mode@44` — A `p/fourier:SpectralEngine.__init__:537 p/research:Experiment.__init__:152 p/research:Experiment._loaded:187` · I `p/fourier:SpectralEngine.__init__:536 p/research:module:26`
- `set_mode@49` — A `p/cli:main:628 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:248` · I `p/cli:main:627`
- `Prefetcher@56` — A `p/research:Experiment._loaded:191 t/test_pipeline_overlap:test_prefetcher_closed_early_stops_producing:54 t/test_pipeline_overlap:test_prefetcher_keeps_order_works_ahead_and_raises_in_place:35` · I `p/research:module:26 t/test_pipeline_overlap:module:22`
- `Prefetcher.__init__@63` — P `p/research:Experiment._loaded:191 t/test_pipeline_overlap:test_prefetcher_closed_early_stops_producing:54 t/test_pipeline_overlap:test_prefetcher_keeps_order_works_ahead_and_raises_in_place:35`
- `Prefetcher.__iter__@68` — —
- `pipelined_batches@89` — A `p/fourier:SpectralEngine._compute_direct:959 t/test_pipeline_overlap:test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop:70,78,81` · I `p/fourier:module:20 t/test_pipeline_overlap:module:22`
- `ThreadOverlap@130` — A `p/hardware:FFTBackend.overlap:334` · I `p/hardware:FFTBackend.overlap:326`
- `ThreadOverlap.__init__@133` — P `p/hardware:FFTBackend.overlap:334`
- `ThreadOverlap._pool@138` — A `p/pipeline:ThreadOverlap.launch:146`
- `ThreadOverlap.launch@145` — —
- `ThreadOverlap.finish@149` — —
- `ThreadOverlap.drain@153` — —
- `event_done@161` — A `p/end_to_end:_RowStore.fetch:853 p/pipeline:StreamedRFFT.launch:242 t/test_pipeline_overlap:test_a_slot_is_rewritten_only_after_its_copy_completed:162 t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:180,182,184` · I `p/end_to_end:module:50 t/test_pipeline_overlap:module:22`
- `async_download@178` — A `p/pipeline:StreamedRFFT.launch:258 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:205` · I `t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:204`
- `pinned_empty@200` — A `p/pipeline:StreamedRFFT._buffer:229`
- `_as_memory_error@207` — A `p/pipeline:StreamedRFFT.launch:262`
- `StreamedRFFT@215` — A `p/hardware:FFTBackend.overlap:328 t/test_pipeline_overlap:test_a_slot_is_rewritten_only_after_its_copy_completed:157 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:197` · I `p/hardware:FFTBackend.overlap:326 t/test_pipeline_overlap:module:22`
- `StreamedRFFT.__init__@218` — P `p/hardware:FFTBackend.overlap:328 t/test_pipeline_overlap:test_a_slot_is_rewritten_only_after_its_copy_completed:157 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:197`
- `StreamedRFFT._buffer@226` — A `p/pipeline:StreamedRFFT.launch:248,250`
- `StreamedRFFT.launch@232` — A `t/test_pipeline_overlap:test_a_slot_is_rewritten_only_after_its_copy_completed:159,163,164`
- `StreamedRFFT.finish@274` — A `t/test_pipeline_overlap:test_a_slot_is_rewritten_only_after_its_copy_completed:168,169`
- `StreamedRFFT.drain@280` — —

### Apelanți — `phonolab/profiles.py`

- `_modes@36` — A `p/profiles:RobustProfile.summary:94`
- `RobustProfile@54` — A `p/profiles:ProfileStore.label_profile:164 p/profiles:ProfileStore.merge:145 p/profiles:ProfileStore.unit_profile:158 p/profiles:RobustProfile.merge:70 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:287,293` · R `p/profiles:ProfileStore.__init__:126` · I `t/test_stage_d:module:12`
- `RobustProfile.update@62` — A `p/profiles:ProfileStore.add:139 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:289,295`
- `RobustProfile.merge@69` — —
- `RobustProfile.observations@76` — P `p/profiles:RobustProfile.summary:81,84`
- `RobustProfile.summary@79` — A `p/stage_d:unit_profiles:791 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:283,290,296`
- `RobustProfile.to_json@109` — —
- `RobustProfile.from_json@114` — A `p/profiles:ProfileStore.load:220`
- `ProfileStore@119` — A `p/profiles:ProfileStore.merge:142 p/stage_d:unit_profiles:770 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:275,276 t/test_stage_d:test_shared_and_specific_properties_within_one_unit:302` · I `p/stage_d:module:67 t/test_stage_d:module:12`
- `ProfileStore.__init__@125` — P `p/profiles:ProfileStore.merge:142 p/stage_d:unit_profiles:770 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:275,276 t/test_stage_d:test_shared_and_specific_properties_within_one_unit:302`
- `ProfileStore._cell@130` — A `p/profiles:ProfileStore.add:139`
- `ProfileStore.add@134` — A `p/stage_d:unit_profiles:772 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:279,286 t/test_stage_d:test_shared_and_specific_properties_within_one_unit:306`
- `ProfileStore.merge@141` — —
- `ProfileStore.units@151` — A `t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:282`
- `ProfileStore.labels@154` — —
- `ProfileStore.unit_profile@157` — A `p/stage_d:unit_profiles:791 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:283`
- `ProfileStore.label_profile@163` — —
- `ProfileStore.coverage_matrix@170` — A `t/test_stage_d:test_shared_and_specific_properties_within_one_unit:311`
- `ProfileStore.shared_and_specific@180` — A `p/stage_d:unit_profiles:776 t/test_stage_d:test_shared_and_specific_properties_within_one_unit:308,309`
- `ProfileStore.save@207` — —
- `ProfileStore.load@214` — —
- `recurrent_frequencies@225` — A `p/stage_d:recurrent_summary:813 p/stage_d_audit:run_audit:173 t/test_stage_d:test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared:87` · I `p/stage_d:module:67 p/stage_d_audit:module:20 t/test_stage_d:module:12`

### Apelanți — `phonolab/protocol.py`

- `observed_classes@9` — A `p/experiments:extract_student:138 p/experiments:nested:84,98 p/protocol:split_development:50 p/research:_known_classes:134 p/research:discover:1147` · I `p/experiments:module:15 p/research:module:28`
- `disjoint_components@13` — A `p/experiments:nested:85 p/protocol:split_development:48` · I `p/experiments:module:15`
- `disjoint_components.root@19` — A `p/protocol:disjoint_components:33,36`
- `_stable@40` — A `p/protocol:split_development:48`
- `split_development@45` — A `p/experiments:extract_student:138 p/experiments:nested:94,95 p/research:calibrate:1459 p/research:discover:1146` · I `p/experiments:module:15 p/research:module:28`
- `summarize_masks@77` — A `p/research:Experiment.controls:545` · I `p/research:module:28`
- `select_valid@88` — A `p/research:Experiment._inputs_audio:259 p/research:Experiment.evaluate_group:656` · I `p/research:module:28`

### Apelanți — `phonolab/provenance.py`

- `ProducerChanged@35` — A `p/provenance:check_producer:161`
- `valid_fingerprint@44` — A `p/context:verify_provenance:667 p/provenance:check_producer:138 p/provenance:compare_fingerprint:52,56 p/stage_d:eventset_provenance:497` · I `p/context:verify_provenance:663 p/stage_d:module:68`
- `compare_fingerprint@49` — A `p/context:verify_provenance:657 p/provenance:check_producer:154,159 p/stage_d:eventset_provenance:484` · I `p/context:verify_provenance:655 p/stage_d:module:68`
- `module_closure@61` — A `p/provenance:producer_fingerprint:116 p/stage_d:code_fingerprint:2048` · I `p/stage_d:module:68`
- `_definitions@80` — A `p/provenance:producer_fingerprint:121 p/provenance:reached:97`
- `reached@93` — A `p/provenance:producer_fingerprint:122`
- `producer_fingerprint@112` — A `p/context:measure_producer:418 p/events:events_producer:2046` · I `p/context:measure_producer:416 p/events:events_producer:2044`
- `check_producer@129` — A `p/context:MeasureCache.verify_producer:444 p/events:EventCache.verify_producer:2069` · I `p/context:MeasureCache.verify_producer:441 p/events:EventCache.verify_producer:2067`

### Apelanți — `phonolab/rare.py`

- `exact_sign_floor@51` — A `p/rare:module:60`
- `sign_p@63` — A `p/rare:contrast:175`
- `_hodges_lehmann@74` — A `p/rare:contrast:176`
- `bh@79` — A `p/rare:select_candidates:239`
- `LabelUnits@93` — A `p/stage_d:_rare_path:1490,1491` · I `p/stage_d:module:69`
- `LabelUnits.__init__@97` — P `p/stage_d:_rare_path:1490,1491`
- `as_states@118` — A `p/rare:contrast:139`
- `_state_counts@130` — A `p/rare:contrast:166,167`
- `contrast@135` — A `p/stage_d:_rare_path:1532,1547 p/stage_d:_rare_relations:1402 p/stage_d:_rare_relations.score:1362` · I `p/stage_d:module:69`
- `units_with_presence@189` — A `p/stage_d:_rare_path:1504` · I `p/stage_d:module:69`
- `rare_labels@203` — A `p/stage_d:_rare_path:1470` · I `p/stage_d:module:69`
- `label_presence@211` — A `p/stage_d:_rare_path:1472` · I `p/stage_d:module:69`
- `select_candidates@232` — A `p/stage_d:_rare_path:1541 p/stage_d:_rare_relations:1396` · I `p/stage_d:module:69`
- `replication@255` — A `p/stage_d:_rare_path:1547 p/stage_d:_rare_relations:1402` · I `p/stage_d:module:69`

### Apelanți — `phonolab/recognize.py`

- `_matrix@29` — A `p/recognize:DecisionRule.__post_init__:66,72,84,85`
- `DecisionRule@38` — A `p/distill:DistillationResult.to_decision_rule:128 t/test_export:_rule:22 t/test_export:test_history_unknown_and_ambiguity_have_distinct_statuses:258 t/test_fusion:_rule:49` · R `p/recognize:RecognizerModel.__post_init__:260` · I `b/decision_audit:module:32 p/distill:module:13 t/test_export:module:16 t/test_fusion:module:6 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:184`
- `DecisionRule.__post_init__@55` — P `p/distill:DistillationResult.to_decision_rule:128 t/test_export:_rule:22 t/test_export:test_history_unknown_and_ambiguity_have_distinct_statuses:258 t/test_fusion:_rule:49`
- `DecisionRule.from_dict@96` — A `b/decision_audit:audit:75 p/recognize:RecognizerModel.__post_init__:261 p/recognize:RecognizerModel.from_dict:288 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:193`
- `DecisionRule.to_dict@108` — A `p/recognize:RecognizerModel.__post_init__:261 p/recognize:RecognizerModel.to_dict:299`
- `DecisionRule.predict_scores@120` — A `p/recognize:DecisionRule.predict:217 p/recognize:RecognizerModel.score_inputs:400 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:194`
- `DecisionRule.decide_codes@143` — A `p/recognize:DecisionRule.decide_status:206 p/recognize:RecognizerModel.decide_codes:420`
- `DecisionRule.decide_status@201` — A `p/recognize:DecisionRule.decide:214 p/recognize:RecognizerModel.decide_status:415 t/test_export:test_history_unknown_and_ambiguity_have_distinct_statuses:264,268,269 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:197`
- `DecisionRule.decide@213` — A `p/recognize:DecisionRule.predict:217`
- `DecisionRule.predict@216` — —
- `RecognizerModel@221` — A `p/research:Experiment._joint_models:498 p/research:Experiment.model:319 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:63 t/test_export:_model:34,38 t/test_export:test_aligned_causal_terms_survive_export:227 t/test_export:test_fixed_point_certification_and_integer_evaluation:136 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:172 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:306 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:356 t/test_export:test_native_projection_of_multiple_scalar_terms:322 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274` · I `p/cli:module:18 p/experiments:module:16 p/export:module:21 p/research:module:29 t/test_distill:module:10 t/test_export:module:16`
- `RecognizerModel.__post_init__@240` — P `p/research:Experiment._joint_models:498 p/research:Experiment.model:319 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:63 t/test_export:_model:34,38 t/test_export:test_aligned_causal_terms_survive_export:227 t/test_export:test_fixed_point_certification_and_integer_evaluation:136 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:172 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:306 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:356 t/test_export:test_native_projection_of_multiple_scalar_terms:322 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274`
- `RecognizerModel.from_dict@282` — A `p/cli:main:750 p/experiments:nested:113 p/export:load_model:65 p/research:_selected:1344 p/research:calibrate:1463 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:67`
- `RecognizerModel.to_dict@295` — A `p/export:_json:32 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:67`
- `RecognizerModel.pcm_input@306` — A `t/test_export:test_fixed_point_folds_the_full_scale_input_convention:188`
- `RecognizerModel.validate_rate@317` — A `p/recognize:RecognizerModel.history_samples:331 p/recognize:RecognizerModel.history_valid:337 p/recognize:RecognizerModel.hop:324 p/recognize:RecognizerModel.predict_scores:352 p/recognize:StreamingRecognizer.__init__:473`
- `RecognizerModel.hop@323` — A `p/recognize:RecognizerModel.anchors:346 p/recognize:StreamingRecognizer.__init__:478`
- `RecognizerModel.flow_hop@327` — A `p/recognize:StreamingRecognizer._operation_budget:510`
- `RecognizerModel.history_samples@330` — A `p/recognize:StreamingRecognizer.__init__:486 t/test_export:test_fixed_point_certification_and_integer_evaluation:150`
- `RecognizerModel.history_valid@334` — A `p/recognize:RecognizerModel.predict_scores:362 p/recognize:RecognizerModel.predict_status:411 p/recognize:StreamingRecognizer.push:558 t/test_export:test_fixed_point_certification_and_integer_evaluation:148 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:183 t/test_export:test_native_projection_of_multiple_scalar_terms:326`
- `RecognizerModel.make_extractor@341` — A `p/recognize:RecognizerModel.predict_scores:365`
- `RecognizerModel.anchors@345` — A `p/recognize:RecognizerModel.predict_scores:356 p/recognize:RecognizerModel.predict_status:409 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:122`
- `RecognizerModel.predict_scores@348` — A `p/recognize:RecognizerModel.predict_status:410 p/recognize:StreamingRecognizer.push:545 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:68 t/test_export:test_aligned_causal_terms_survive_export:233 t/test_export:test_fixed_point_certification_and_integer_evaluation:153 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:188 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:310,312 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:363 t/test_export:test_native_projection_of_multiple_scalar_terms:325 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:115`
- `RecognizerModel.predict_scores.score_rows@368` — A `p/recognize:RecognizerModel.predict_scores:381 p/recognize:RecognizerModel.predict_scores.score_rows:378,379`
- `RecognizerModel.score_inputs@384` — A `p/recognize:RecognizerModel.predict_scores.score_rows:371`
- `RecognizerModel.predict@402` — —
- `RecognizerModel.predict_status@406` — A `p/recognize:RecognizerModel.predict:404`
- `RecognizerModel.decide_status@413` — A `p/recognize:RecognizerModel.predict_status:411 p/recognize:StreamingRecognizer.push:559 t/test_export:test_fixed_point_certification_and_integer_evaluation:159`
- `RecognizerModel.decide_codes@418` — —
- `_StreamFourier@424` — A `p/recognize:StreamingRecognizer.__init__:488`
- `_StreamFourier.__init__@427` — P `p/recognize:StreamingRecognizer.__init__:488`
- `_StreamFourier._bytes@435` — A `p/recognize:_StreamFourier.at:453,454,460`
- `_StreamFourier.clear_cache@438` — —
- `_StreamFourier.at@443` — —
- `StreamingRecognizer@465` — A `p/cli:_stream:586,595 t/test_export:test_aligned_causal_terms_survive_export:234 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:276 t/test_export:test_stream_positions_causality_and_chunk_invariance:45 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:201` · I `p/cli:module:18 t/test_export:module:16`
- `StreamingRecognizer.__init__@468` — P `p/cli:_stream:586,595 t/test_export:test_aligned_causal_terms_survive_export:234 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:276 t/test_export:test_stream_positions_causality_and_chunk_invariance:45 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:201`
- `StreamingRecognizer._operation_budget@502` — A `p/recognize:StreamingRecognizer.__init__:500`
- `StreamingRecognizer.push@522` — A `p/cli:_stream:588,608,617 t/test_export:test_aligned_causal_terms_survive_export:235 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:277,281 t/test_export:test_stream_positions_causality_and_chunk_invariance:48 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:211`
- `StreamingRecognizer.metrics@577` — A `p/cli:_stream:619 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:280,284 t/test_export:test_stream_positions_causality_and_chunk_invariance:56 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:215`

### Apelanți — `phonolab/research.py`

- `InsufficientEvidence@38` — A `p/research:Experiment._fit:310 p/research:Experiment._joint_models:468 p/research:Experiment.evaluate_group:608,610`
- `dataset_rows@42` — A `p/research:_development_matches:1348 p/research:discover:1150 p/research:independent_test:1391`
- `speaker_analysis@58` — A `p/research:discover:1158 t/test_stage_b:test_research_journal_records_what_speaker_means:382,390` · I `t/test_stage_b:test_research_journal_records_what_speaker_means:379`
- `observation@69` — A `p/research:Experiment.controls:538,539 p/research:calibrate:1510 p/research:prediction:87`
- `prediction@76` — A `p/research:Experiment._score_values:549 p/research:Experiment.predict:811`
- `evaluate_model@93` — A `p/experiments:extract_student:192,207 p/experiments:nested:114 p/research:Experiment._finish:568,569 p/research:calibrate.statistic:1471 p/research:independent_test:1408` · I `p/experiments:module:17`
- `_records@98` — A `p/experiments:extract_student:136 p/experiments:nested:82 p/research:_development_matches:1349 p/research:calibrate:1457 p/research:discover:1139 p/research:independent_test:1384` · I `p/experiments:module:17`
- `InputBlock@117` — A `p/research:Experiment._record_inputs.extract:230`
- `InputBlock.mask@124` — —
- `_params@127` — A `p/research:Experiment.fit_parameters:355 p/research:_params:130`
- `_known_classes@133` — A `p/research:Experiment.evaluate_group:592 p/research:calibrate:1459 p/research:discover:1143`
- `Experiment@140` — A `p/experiments:extract_student:143 p/experiments:nested:102 p/research:calibrate:1464 p/research:discover:1179 p/research:independent_test:1405,1409` · R `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:44,45 t/test_research_audit:_counting_launches:222 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:392` · I `p/experiments:module:17 t/test_pipeline:module:11`
- `Experiment.__init__@141` — P `p/experiments:extract_student:143 p/experiments:nested:102 p/research:calibrate:1464 p/research:discover:1179 p/research:independent_test:1405,1409`
- `Experiment._anchors@172` — A `p/research:Experiment._control_inputs:523 p/research:Experiment._joint_models:455 p/research:Experiment._record_inputs:198 p/research:Experiment.predict:794`
- `Experiment._load@180` — A `p/research:Experiment._loaded:189,191 p/research:Experiment._record_inputs:197`
- `Experiment._loaded@183` — A `p/research:Experiment._inputs_audio:249 p/research:Experiment.evaluate_group:640 p/research:Experiment.predict:793`
- `Experiment._record_inputs@195` — A `p/research:Experiment._inputs_audio:250 p/research:Experiment.evaluate_group:644 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream.checked_inputs:38` · R `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:33`
- `Experiment._record_inputs.extract@216` — A `p/research:Experiment._record_inputs:240 p/research:Experiment._record_inputs.extract:236,237`
- `Experiment.inputs@242` — A `p/experiments:extract_student.inputs_and_scores:151 p/research:Experiment.fit_alignments:338 p/research:Experiment.fit_parameters:363 p/research:calibrate.fit_predict:1504`
- `Experiment._inputs_audio@247` — A `p/research:Experiment._joint_models:446 p/research:Experiment.inputs:243`
- `Experiment._evaluate_many@267` — A `p/research:Experiment._evaluate_many:270 p/research:Experiment.evaluate_group:659`
- `Experiment.output@288` — A `p/research:Experiment.evaluate_group:663 p/research:calibrate.fit_predict:1502`
- `Experiment._fit@297` — A `p/research:Experiment.model:318`
- `Experiment.model@317` — A `p/research:Experiment.evaluate_group:706 p/research:calibrate.fit_predict:1505 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect.model:390` · R `t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:383`
- `Experiment.fit_alignments@327` — A `p/research:Experiment.evaluate_group:621 p/research:calibrate.fit_predict:1494`
- `Experiment.fit_parameters@354` — A `p/research:Experiment.evaluate_group:622 p/research:calibrate.fit_predict:1495`
- `Experiment._convex_iterations@386` — A `p/research:Experiment._fit:314 p/research:Experiment.fit_parameters:381,382`
- `Experiment._joint_model@391` — A `p/research:calibrate.fit_predict:1498`
- `Experiment._joint_models@397` — A `p/research:Experiment._evaluate_joint_group:762 p/research:Experiment._joint_model:392`
- `Experiment._control_inputs@506` — A `p/research:Experiment.controls:533,534`
- `Experiment.controls@530` — A `p/research:Experiment._finish:565`
- `Experiment._score_values@548` — A `p/research:Experiment._finish:556,566,567`
- `Experiment._finish@551` — A `p/research:Experiment._evaluate_joint_group:784 p/research:Experiment.evaluate_group:716`
- `Experiment.evaluate_group@591` — A `p/experiments:nested:107 p/research:discover.process:1273 t/test_research_audit:_counting_launches.evaluate_group:220` · R `t/test_research_audit:_counting_launches:214`
- `Experiment.invariance@725` — A `p/research:Experiment.evaluate_group:701`
- `Experiment._gated@748` — A `p/research:Experiment._evaluate_joint_group:779 p/research:Experiment.evaluate_group:703`
- `Experiment._evaluate_joint_group@756` — A `p/research:Experiment.evaluate_group:631`
- `Experiment.predict@792` — A `p/experiments:extract_student:192,207 p/experiments:nested:114 p/research:Experiment._evaluate_joint_group:782 p/research:calibrate:1465 p/research:calibrate.fit_predict:1500,1507 p/research:independent_test:1406,1410 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream.checked_predict:42` · R `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:34`
- `Experiment.predict.score@797` — A `p/research:Experiment.predict:810 p/research:Experiment.predict.score:809`
- `_optimization_status@820` — A `p/research:Experiment._finish:586 t/test_optimizer_audit:test_optimization_status_keeps_failures_apart_from_rejections:189,193,197` · I `t/test_optimizer_audit:test_optimization_status_keeps_failures_apart_from_rejections:186`
- `_weakest_pair@848` — A `p/research:Experiment._finish:583`
- `_classification@864` — A `p/research:Experiment._finish:585 p/research:_inherit.converted:1026 p/research:calibrate:1526 p/research:independent_test:1429`
- `_space@894` — A `p/experiments:nested:87 p/research:discover:1153` · I `p/experiments:module:17`
- `_domain@899` — A `p/research:discover:1155`
- `_cursor_order@908` — A `p/research:discover:1292,1302`
- `_nodes@914` — A `p/research:_candidate:921 p/research:_nodes:915`
- `_candidate@918` — A `p/experiments:nested:106 p/research:_replay_rows:1113 p/research:discover:1176,1231,1244` · I `p/experiments:module:17`
- `_formula_progress@924` — A `p/research:_emit_progress:971`
- `_emit_progress@962` — A `p/research:discover:1316`
- `_training_identity@980` — A `p/research:_development_matches:1349 p/research:discover:1151`
- `_inherit@988` — A `p/research:discover:1166`
- `_inherit.converted@1012` — A `p/research:_inherit:1033`
- `_replay_selected@1041` — A `p/research:_replay.structures:1088 t/test_optimizer_audit:test_optimization_status_keeps_failures_apart_from_rejections:199,200,201` · I `t/test_optimizer_audit:test_optimization_status_keeps_failures_apart_from_rejections:186`
- `_chain@1058` — A `p/research:discover:1175`
- `_replay@1063` — A `p/research:discover:1167`
- `_replay.structures@1085` — A `p/research:_replay:1097`
- `_replay_rows@1109` — A `p/research:_replay:1106`
- `discover@1118` — A `p/cli:main:648 p/experiments:ablate:43` · I `p/cli:module:19 p/experiments:module:17`
- `discover.process@1270` — A `p/research:discover:1284 p/research:discover.process:1282,1283`
- `_selected@1340` — A `p/experiments:extract_student:135 p/research:calibrate:1460 p/research:independent_test:1376` · I `p/experiments:module:17`
- `_development_matches@1347` — A `p/experiments:extract_student:134 p/experiments:nested:80 p/research:calibrate:1456 p/research:independent_test:1382` · I `p/experiments:module:17`
- `_overlap@1354` — A `p/research:independent_test:1392`
- `_overlap.collect@1355` — A `p/research:_overlap:1363`
- `independent_test@1366` — A `p/cli:main:660` · I `p/cli:module:19`
- `calibrate@1448` — A `p/cli:main:666` · I `p/cli:module:19`
- `calibrate.statistic@1468` — R `p/research:calibrate:1477`
- `calibrate.fit_predict@1490` — R `p/research:calibrate:1510`

### Apelanți — `phonolab/resolution_study.py`

- `_correlation@47` — A `p/resolution_study:n_eff_span:63`
- `n_eff_span@58` — A `p/resolution_study:minimum_span:82`
- `minimum_span@71` — A `p/resolution_study:analytic_limits:103,110 p/resolution_study:coverage_by_duration:222 p/resolution_study:empirical_coverage:162 t/test_stage_d4:test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product:657,659 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:683` · I `t/test_stage_d4:test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product:654 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:679`
- `analytic_limits@88` — A `p/stage_d:analyze:2556 t/test_stage_d4:test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product:660` · I `p/stage_d:module:56 t/test_stage_d4:test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product:654`
- `_burst@116` — A `p/resolution_study:empirical_coverage:135`
- `empirical_coverage@126` — A `p/stage_d:analyze:2557 t/test_stage_d4:test_no_slope_is_measured_below_its_physical_limit:670` · I `p/stage_d:module:56 t/test_stage_d4:test_no_slope_is_measured_below_its_physical_limit:668`
- `empirical_coverage.located@138` — A `p/resolution_study:empirical_coverage:155,171,175`
- `_run_comparison@194` — A `p/resolution_study:empirical_coverage:188`
- `coverage_by_duration@208` — A `p/stage_d:analyze:2560 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:693,702` · I `p/stage_d:module:56 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:679`

### Apelanți — `phonolab/simplify.py`

- `_is_const@34` — A `p/simplify:_exact_step:92,98,100,102`
- `_Typer@39` — A `p/simplify:simplify:147`
- `_Typer.__init__@40` — P `p/simplify:simplify:147`
- `_Typer.kind@45` — A `p/simplify:_Typer.real:51`
- `_Typer.real@50` — —
- `_nonnegative@54` — A `p/simplify:_exact_step:77`
- `_exact_step@65` — A `p/simplify:simplify:152` · R `p/simplify:simplify:149`
- `_algebraic_step@112` — A `p/simplify:simplify:152`
- `_rewrite@130` — A `p/simplify:_rewrite:132,137 p/simplify:simplify:149,152`
- `simplify@140` — A `p/research:discover:1245 t/test_simplify:test_algebraic_rules_are_reported_but_not_exact:36,37 t/test_simplify:test_every_exact_simplification_of_the_grammar_stays_in_the_grammar:60 t/test_simplify:test_exact_rules_are_bit_identical:28 t/test_simplify:test_non_identities_are_not_rewritten_and_are_detected:44` · I `p/research:module:30 t/test_simplify:module:5`
- `_probe_inputs@161` — A `p/simplify:fingerprint:178 p/simplify:verify_equivalence:198`
- `fingerprint@174` — A `t/test_simplify:test_fingerprint_separates_different_formulas_and_matches_equivalent_ones:49,50,51` · I `t/test_simplify:module:5`
- `verify_equivalence@190` — A `t/test_simplify:test_algebraic_rules_are_reported_but_not_exact:39 t/test_simplify:test_exact_rules_are_bit_identical:30 t/test_simplify:test_non_identities_are_not_rewritten_and_are_detected:45` · I `t/test_simplify:module:5`

### Apelanți — `phonolab/speakers.py`

- `SpeakerLinkError@73` — A `p/speakers:decode_clip:210,227,229 p/speakers:link_speakers:312,314,316,318,324 p/speakers:read_common_voice:124,132,135,142` · R `p/speakers:_match:449 t/test_stage_b:test_common_voice_tables_index_clip_stems_and_report_contradictions:88 t/test_stage_b:test_unlinked_segments_can_be_declared_source_recordings:155` · I `t/test_stage_b:module:18`
- `_nfc@77` — A `p/speakers:clip_stem:83 p/speakers:read_common_voice:143`
- `clip_stem@81` — A `p/corpus_links:_stem:170 p/dataset_audit:_source_refs:154 p/speakers:_clip_files:274 p/speakers:link_speakers:338,339,340,341,342 p/speakers:read_common_voice:149 t/test_stage_b:test_common_voice_tables_index_clip_stems_and_report_contradictions:84` · I `p/corpus_links:_stem:168 p/dataset_audit:_source_refs:152 t/test_stage_b:module:18`
- `_words@92` — A `p/corpus_links:recover_corpus_links:423,430 p/speakers:_match:435 p/speakers:link_speakers:330` · I `p/corpus_links:recover_corpus_links:361`
- `Clip@99` — A `p/speakers:read_common_voice:153,160`
- `CommonVoiceIndex@109` — A `p/speakers:read_common_voice:125`
- `CommonVoiceIndex.by_client@114` — —
- `read_common_voice@121` — A `p/speakers:link_speakers:327 t/test_stage_b:test_common_voice_tables_index_clip_stems_and_report_contradictions:81,86,90` · I `t/test_stage_b:module:18`
- `_read_rows@169` — A `p/speakers:link_speakers:322,325`
- `_prefix_stem@176` — A `p/speakers:link_speakers:342`
- `_mono@190` — A `p/corpus_links:_time_unit:667 p/corpus_links:recover_corpus_links:518 p/speakers:_match:427 p/speakers:decode_clip:214,219` · I `p/corpus_links:_time_unit:650 p/corpus_links:recover_corpus_links:361`
- `_resample@195` — A `p/corpus_links:_time_unit:669 p/corpus_links:recover_corpus_links:522 p/speakers:_ClipCache.get:260` · I `p/corpus_links:_time_unit:650 p/corpus_links:recover_corpus_links:520`
- `available_decoders@202` — A `p/speakers:_report:529 p/speakers:decode_clip:211`
- `decode_clip@207` — A `p/speakers:_ClipCache.get:259 t/test_stage_b:test_compressed_clips_are_decoded_at_their_native_rate_and_matched:173` · I `t/test_stage_b:module:18`
- `best_alignment@232` — A `p/context:_locate:223 p/corpus_links:_time_unit:675 p/corpus_links:recover_corpus_links:443,446,531,534,547 p/speakers:_match:448 t/test_stage_b:test_best_alignment_finds_the_offset_and_rejects_unrelated_audio:162,164` · I `p/context:_locate:221 p/corpus_links:_time_unit:650 p/corpus_links:recover_corpus_links:361 t/test_stage_b:module:18`
- `_ClipCache@247` — A `p/corpus_links:recover_corpus_links:421,422 p/speakers:link_speakers:329` · I `p/corpus_links:recover_corpus_links:361`
- `_ClipCache.__init__@250` — P `p/corpus_links:recover_corpus_links:421,422 p/speakers:link_speakers:329`
- `_ClipCache.get@254` — A `p/corpus_links:recover_corpus_links:435,441,526,547`
- `_clip_files@268` — A `p/corpus_links:recover_corpus_links:420 p/speakers:link_speakers:328` · I `p/corpus_links:recover_corpus_links:418`
- `_Link@285` — A `p/speakers:link_speakers:336`
- `link_speakers@299` — A `b/speakers_benchmark:module:67 p/cli:main:763 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:134,138 t/test_stage_b:test_audio_matching_links_the_remaining_segments_uniquely:107 t/test_stage_b:test_compressed_clips_are_decoded_at_their_native_rate_and_matched:179 t/test_stage_b:test_conflicting_evidence_and_existing_client_ids_are_conflicts:126 t/test_stage_b:test_identical_candidate_clips_are_an_ambiguous_match_not_a_choice:117 t/test_stage_b:test_textual_evidence_links_segments_without_inventing_identities:94 t/test_stage_b:test_unlinked_segments_can_be_declared_source_recordings:150,156 t/test_stage_b_fixes:test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin:72 t/test_stage_b_fixes:test_contradictory_evidence_inside_one_speaker_group:114 t/test_stage_b_fixes:test_corpus_metadata_contradictions_and_suspect_labels:245 t/test_stage_b_fixes:test_corpus_metadata_links_speakerN_segments_to_their_clips:206 t/test_stage_b_fixes:test_short_segments_are_not_linked_by_audio_alone:95,102 t/test_stage_b_fixes:test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link:85 t/test_stage_b_fixes:test_speaker_values_are_not_clip_names_without_metadata:227,231` · I `b/speakers_benchmark:module:23 p/cli:main:762 t/test_stage_b:module:18 t/test_stage_b_fixes:module:14`
- `_match@417` — A `p/speakers:link_speakers:374`
- `_stats@485` — A `p/speakers:_report:542,543,544,545`
- `_report@492` — A `p/speakers:link_speakers:392`
- `_proposed_details@559` — A `p/speakers:link_speakers:396`
- `_write_csv@591` — A `p/speakers:_apply:615 p/speakers:link_speakers:399,409`
- `_backup@602` — A `p/speakers:_apply:614,619`
- `_apply@612` — A `p/speakers:link_speakers:411`
- `_markdown@634` — A `p/speakers:link_speakers:413`
- `_corpus_markdown@661` — A `p/speakers:_markdown:655`

### Apelanți — `phonolab/stage_d.py`

- `StageDError@84` — A `p/stage_d:Checkpoint.__init__:2079,2086 p/stage_d:Checkpoint.load:2117 p/stage_d:EventSet.load:260 p/stage_d:_events_source:126 p/stage_d:_refuse:96 p/stage_d:analyze:2392,2396 p/stage_d:analyze.cached:2437 p/stage_d:collect_events:360,382 p/stage_d:design_for:540` · R `t/test_stage_d:test_orchestrator_refuses_validation_and_test:342 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:330,341` · I `t/test_stage_d:module:13 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:326`
- `is_evidence@88` — A `p/stage_d:analyze:2495,2496,2548,2634,2650 t/test_stage_d:test_evidence_indicators_are_not_candidate_properties:319,321` · I `t/test_stage_d:module:13`
- `_refuse@94` — A `p/stage_d:analyze:2451 p/stage_d:collect_events:356`
- `_usage@99` — A `p/stage_d:analyze.phase:2411 t/test_stage_d3:test_stage_d_measures_memory_without_the_posix_resource_module:443`
- `_events_source@118` — A `p/stage_d:collect_events:408` · C `p/stage_d:collect_events:404` · R `p/stage_d:collect_events:404`
- `EventSet@137` — A `p/stage_d:EventBuilder.finish:321 t/test_stage_d2:test_selection_never_looks_at_held_out_values:401` · I `p/cli:main:873 t/test_stage_d:module:13 t/test_stage_d2:module:20 t/test_stage_d3:module:16 t/test_stage_d4:_confirmed_eventset:738 t/test_stage_d4:_harmonic_series_field:492 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:680`
- `EventSet.__init__@146` — P `p/stage_d:EventBuilder.finish:321 t/test_stage_d2:test_selection_never_looks_at_held_out_values:401`
- `EventSet.shape@163` — —
- `EventSet._build@166` — A `p/stage_d:EventSet.raw:175`
- `EventSet.raw@172` — A `p/stage_d:EventSet._certain_counts:184 p/stage_d:EventSet.column:196`
- `EventSet._certain_counts@179` — A `p/stage_d:EventSet.column:202`
- `EventSet.column@191` — A `p/stage_d:EventSet.dense:225 p/stage_d:_columns:2361 p/stage_d:_rare_path:1478 p/stage_d:analyze:2809,2814 p/stage_d:presence_exclusivity:961 t/test_stage_d2:test_implied_absent_needs_complete_certain_evidence:420`
- `EventSet.present_counts@208` — A `p/stage_d:analyze:2494`
- `EventSet.present_groups@213` — A `p/stage_d:analyze:2493`
- `EventSet.dense@220` — A `p/stage_d:analyze:2661`
- `EventSet.save@228` — —
- `EventSet.load@251` — A `p/cli:main:882 t/test_stage_d:test_orchestrator_end_to_end_on_synthetic_events:350`
- `EventSet.from_dense@272` — A `t/test_stage_d:_eventset:337 t/test_stage_d4:_confirmed_eventset:764`
- `EventSet.from_rows@281` — A `t/test_stage_d2:_presence_set:230 t/test_stage_d2:test_implied_absent_needs_complete_certain_evidence:419 t/test_stage_d3:_harmonic_field:351 t/test_stage_d3:test_harmonic_structure_is_found_without_imposing_periodicity:269 t/test_stage_d4:_harmonic_series_field:524 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:692,701`
- `EventBuilder@290` — A `p/stage_d:EventSet.from_rows:284 p/stage_d:collect_events:409`
- `EventBuilder.__init__@293` — P `p/stage_d:EventSet.from_rows:284 p/stage_d:collect_events:409`
- `EventBuilder.add@298` — A `p/stage_d:EventSet.from_rows:286`
- `EventBuilder.finish@313` — A `p/stage_d:EventSet.from_rows:287`
- `_dataset_digest@325` — A `p/stage_d:collect_events:445 p/stage_d:dataset_identity:347 p/stage_d:eventset_provenance:526`
- `dataset_identity@335` — A `p/cli:main:898` · I `p/cli:main:873`
- `collect_events@351` — A `p/cli:main:911` · I `p/cli:main:873`
- `collect_events.save@395` — A `p/stage_d:collect_events:405,408`
- `eventset_provenance@458` — A `p/cli:main:886 p/stage_d:analyze:2393` · I `p/cli:main:873`
- `design_for@537` — A `p/stage_d:analyze:2452 t/test_stage_d:test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode:119,121,124 t/test_stage_d2:test_property_specific_to_a_single_rare_class_is_kept:240` · I `t/test_stage_d:module:13 t/test_stage_d2:test_property_specific_to_a_single_rare_class_is_kept:238`
- `_init@587` — A `p/stage_d:_parallel:686 p/stage_d:_worker_init:679 p/stage_d:cancellation:1667`
- `_slim@591` — A `p/stage_d:_decompose_chunk:615`
- `_decompose_chunk@603` — C `p/stage_d:_parallel:698,701,708` · R `p/stage_d:decompose_features:742`
- `_blas_libraries@633` — A `p/stage_d:limit_blas_threads:663`
- `limit_blas_threads@648` — A `p/stage_d:_worker_init:677 t/test_stage_d3:test_stage_d_measures_memory_without_the_posix_resource_module:446`
- `_worker_init@676` — C `p/stage_d:_parallel:697,699` · R `p/stage_d:_parallel:697,699`
- `_parallel@682` — A `p/stage_d:cancellation:1669 p/stage_d:cancellation.evaluate_all:1719 p/stage_d:decompose_features:742 t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:424`
- `_chunks@711` — A `p/stage_d:cancellation:1669 p/stage_d:cancellation.evaluate_all:1719 p/stage_d:decompose_features:742`
- `_bh@715` — A `p/stage_d:decompose_features:746 p/stage_d:label_deviations:869 p/stage_d:presence_exclusivity:985,988`
- `decompose_features@724` — A `p/stage_d:analyze:2567,2577,2602,2639,2645 t/test_stage_d2:test_apparent_stability_from_very_low_coverage_is_not_reported_as_stable:273 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:100 t/test_stage_d2:test_only_a_combination_of_two_properties_is_distinctive:209 t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:429,430` · I `t/test_stage_d2:module:20`
- `decompose_features.rows_key@736` — A `p/stage_d:decompose_features:741`
- `unit_profiles@764` — A `p/stage_d:analyze:2663`
- `recurrent_summary@800` — A `p/stage_d:analyze:2666`
- `label_deviations@829` — A `p/stage_d:analyze:2669`
- `family_of@878` — A `p/stage_d:analyze:2500,2506,2514 p/stage_d:family_summary:940 p/stage_d:write_report:2991`
- `mode_comparison@886` — A `p/stage_d:analyze:2656`
- `_label_share@921` — A `p/stage_d:analyze:2575,2594,2693,2705 p/stage_d:family_summary:929,933,934,935,942`
- `family_summary@925` — A `p/stage_d:analyze:2585,2586,2649 p/stage_d:write_report:2882,2885`
- `presence_exclusivity@948` — A `p/stage_d:analyze:2676 t/test_stage_d2:test_property_specific_to_a_single_rare_class_is_kept:243` · I `t/test_stage_d2:module:20`
- `_discover_chunk@994` — C `p/stage_d:_parallel:698,701,708` · R `p/stage_d:cancellation.evaluate_all:1719 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:421`
- `_effects_chunk@1001` — C `p/stage_d:_parallel:698,701,708` · R `p/stage_d:cancellation:1669`
- `_priority@1011` — A `p/stage_d:cancellation:1672`
- `relation_schedule@1029` — A `p/stage_d:cancellation:1675`
- `_chain_search@1072` — A `p/stage_d:_rare_relations:1390 p/stage_d:cancellation:1737`
- `_chain_search.admit@1111` — A `p/stage_d:_chain_search:1158`
- `_lazy_search@1186` — A `p/stage_d:_rare_relations:1392 p/stage_d:cancellation:1743`
- `_LazyColumns@1260` — A `p/stage_d:_rare_path:1474 p/stage_d:analyze:2791`
- `_LazyColumns.__init__@1264` — P `p/stage_d:_rare_path:1474 p/stage_d:analyze:2791`
- `_LazyColumns.__contains__@1269` — —
- `_LazyColumns.__missing__@1272` — —
- `_LazyColumns.get@1281` — —
- `property_acoustics@1285` — A `p/stage_d:analyze:2796`
- `_rare_coefficients@1304` — A `p/stage_d:_rare_relations.score:1348`
- `_rare_relations@1321` — A `p/stage_d:_rare_path:1569`
- `_rare_relations.score@1340` — A `p/stage_d:_rare_relations.evaluate_all:1372`
- `_rare_relations.evaluate_all@1371` — R `p/stage_d:_rare_relations:1390,1392`
- `_rare_relations.eager_stream@1382` — R `p/stage_d:_rare_relations:1388`
- `_rare_history@1415` — A `p/stage_d:_rare_path:1574`
- `_rare_path@1449` — A `p/stage_d:analyze:2755`
- `selection_history@1600` — A `p/stage_d:cancellation:1851`
- `cancellation@1644` — A `p/stage_d:analyze:2717 t/test_stage_d3:test_every_family_keeps_a_floor_of_the_budget:307 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:419,431,435 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:395,398,405 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:414,418,423` · I `t/test_stage_d3:module:16 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:388 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:407`
- `cancellation.evaluate_all@1706` — A `p/stage_d:cancellation:1727` · R `p/stage_d:cancellation:1737,1743`
- `_digest_json@1947` — A `p/stage_d:context_digest:2017,2020,2021 p/stage_d:eventset_digest:1993,1996,1998,2000,2005`
- `_digest_value@1951` — A `p/stage_d:_digest_value:1958,1959,1964,1969,1978 p/stage_d:value_digest:1983`
- `value_digest@1981` — A `p/stage_d:analyze.cached:2438,2442,2445`
- `eventset_digest@1987` — A `p/stage_d:analyze:2420 t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:364,370,373` · I `t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:360`
- `context_digest@2011` — A `p/stage_d:analyze:2422 t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:381,383 t/test_stage_d5:test_context_digest_covers_the_provenance:398,400` · I `t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:360 t/test_stage_d5:test_context_digest_covers_the_provenance:389`
- `code_fingerprint@2042` — A `p/stage_d:Checkpoint.code:2101 t/test_stage_d4:test_a_phase_computed_by_another_algorithm_revision_is_not_reused:353 t/test_stage_d5:test_phase_fingerprint_covers_transitively_imported_modules:378,381` · R `t/test_stage_d4:test_a_phase_computed_by_another_algorithm_revision_is_not_reused:351`
- `Checkpoint@2054` — A `p/stage_d:analyze:2420 t/test_stage_d3:test_checkpoint_resumes_only_identical_analyses:291,293,294,295 t/test_stage_d4:test_a_phase_computed_by_another_algorithm_revision_is_not_reused:348,354 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:331,332,334,342` · I `t/test_stage_d3:module:16 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:326`
- `Checkpoint.__init__@2072` — P `p/stage_d:analyze:2420 t/test_stage_d3:test_checkpoint_resumes_only_identical_analyses:291,293,294,295 t/test_stage_d4:test_a_phase_computed_by_another_algorithm_revision_is_not_reused:348,354 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:331,332,334,342`
- `Checkpoint._manifest_path@2090` — A `p/stage_d:Checkpoint.__init__:2082 p/stage_d:Checkpoint._write_manifest:2094,2096 p/stage_d:Checkpoint.save:2131`
- `Checkpoint._write_manifest@2093` — A `p/stage_d:Checkpoint.__init__:2088 p/stage_d:Checkpoint.save:2139`
- `Checkpoint.code@2098` — A `p/stage_d:Checkpoint._path:2106 p/stage_d:Checkpoint.ledger:2147 p/stage_d:Checkpoint.load:2115 p/stage_d:Checkpoint.save:2128,2136`
- `Checkpoint._path@2104` — A `p/stage_d:Checkpoint.load:2111,2113,2117 p/stage_d:Checkpoint.save:2125`
- `Checkpoint.load@2108` — A `p/stage_d:analyze.cached:2439 t/test_stage_d3:test_checkpoint_resumes_only_identical_analyses:293,294,295 t/test_stage_d4:test_a_phase_computed_by_another_algorithm_revision_is_not_reused:355,356 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:334`
- `Checkpoint.save@2120` — A `p/stage_d:analyze.cached:2447 t/test_stage_d3:test_checkpoint_resumes_only_identical_analyses:292 t/test_stage_d4:test_a_phase_computed_by_another_algorithm_revision_is_not_reused:349,350 t/test_stage_d4:test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests:333`
- `Checkpoint.ledger@2141` — A `p/stage_d:analyze:2707,2743,2757`
- `RelationLedger@2150` — A `p/stage_d:Checkpoint.ledger:2146 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:420 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:394 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:413` · I `t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:388 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:407`
- `RelationLedger.__init__@2169` — P `p/stage_d:Checkpoint.ledger:2146 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:420 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:394 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:413`
- `RelationLedger.search_id@2194` — A `p/stage_d:RelationLedger.record_history:2206 p/stage_d:cancellation:1844`
- `RelationLedger.record_history@2201` — A `p/stage_d:cancellation:1846,1847`
- `RelationLedger._legacy@2228` — A `p/stage_d:RelationLedger.history:2253 p/stage_d:RelationLedger.record_history:2213`
- `RelationLedger.history@2242` — A `p/stage_d:cancellation:1845`
- `RelationLedger.state@2256` — A `p/stage_d:RelationLedger.finish:2304 p/stage_d:RelationLedger.plan:2276,2277,2278,2281 p/stage_d:cancellation:1686,1687,1688 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:415,416,426`
- `RelationLedger.set_state@2260` — A `p/stage_d:RelationLedger.begin:2298 p/stage_d:RelationLedger.finish:2305 p/stage_d:cancellation:1901 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:433`
- `RelationLedger.plan@2265` — A `p/stage_d:RelationLedger.target:2312 p/stage_d:analyze:2712 p/stage_d:cancellation:1690`
- `RelationLedger.begin@2294` — A `p/stage_d:cancellation:1692`
- `RelationLedger.finish@2302` — A `p/stage_d:cancellation:1900`
- `RelationLedger.target@2310` — A `p/stage_d:analyze:2749,2750,2751 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:434`
- `RelationLedger.frontier@2314` — —
- `RelationLedger.save_frontier@2319` — —
- `RelationLedger.evaluated@2326` — A `p/stage_d:cancellation:1678`
- `RelationLedger.add@2332` — A `p/stage_d:cancellation.evaluate_all:1721`
- `RelationLedger.count@2341` — A `p/stage_d:cancellation:1882 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:432 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:396,397,401 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:422,426`
- `RelationLedger.close@2344` — A `p/stage_d:analyze:2732,2753 t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:439 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:408 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:435`
- `_columns@2357` — A `p/stage_d:analyze:2566,2692`
- `analyze@2366` — A `p/cli:main:923 t/test_stage_d:test_orchestrator_end_to_end_on_synthetic_events:353,370 t/test_stage_d:test_orchestrator_refuses_validation_and_test:343 t/test_stage_d2:test_selection_never_looks_at_held_out_values:396,403 t/test_stage_d4:test_confirmed_speaker_full_flow_on_known_identities:773` · I `p/cli:main:873 t/test_stage_d:module:13 t/test_stage_d2:module:20 t/test_stage_d4:test_confirmed_speaker_full_flow_on_known_identities:770`
- `analyze.phase@2410` — A `p/stage_d:analyze:2528,2542,2552,2563,2571,2588,2611,2655,2664,2667,2670,2677,2733,2764,2801,2821`
- `analyze.cached@2431` — A `p/stage_d:analyze:2524,2532,2550,2556,2567,2577,2602,2639,2645,2717,2755,2776,2785,2818`
- `_write_csv@2831` — A `p/stage_d:write_report:2975,2979,2984,2990,2997,3002,3008`
- `_feature_rows@2838` — A `p/stage_d:write_report:2975,2979`
- `_feature_rows.share@2843` — A `p/stage_d:_feature_rows:2849,2850`
- `write_report@2863` — A `p/cli:main:940 t/test_stage_d:test_orchestrator_end_to_end_on_synthetic_events:365 t/test_stage_d4:test_confirmed_speaker_full_flow_on_known_identities:789` · I `p/cli:main:873 t/test_stage_d:module:13 t/test_stage_d4:test_confirmed_speaker_full_flow_on_known_identities:770`

### Apelanți — `phonolab/stage_d_audit.py`

- `synthetic_design@25` — A `p/stage_d_audit:d2_checks:262 p/stage_d_audit:ranked_corpus:194 p/stage_d_audit:run_audit:84,104,115,146,156,159,164,169 p/stage_d_audit:speaker_corpus:53 t/test_stage_d3:_harmonic_field:336 t/test_stage_d3:test_a_failed_input_is_never_dropped_to_let_a_relation_pass:112 t/test_stage_d3:test_coverage_denominator_is_the_subset_population:153 t/test_stage_d3:test_every_family_keeps_a_floor_of_the_budget:299 t/test_stage_d3:test_harmonic_structure_is_found_without_imposing_periodicity:254 t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:410 t/test_stage_d3:test_residual_inflation_is_not_a_discovery_candidate:127 t/test_stage_d4:_harmonic_series_field:496 t/test_stage_d4:test_exclusivity_overlap_rival_class_measurability_and_rare_labels:710` · I `t/test_stage_d3:module:17 t/test_stage_d4:_harmonic_series_field:493 t/test_stage_d4:test_exclusivity_overlap_rival_class_measurability_and_rare_labels:708`
- `speaker_corpus@51` — A `p/stage_d_audit:run_audit:127,141`
- `_check@72` — A `p/stage_d_audit:d2_checks:257,259,261,272,275,285,295,302 p/stage_d_audit:d3_checks:384,386,404,416,430,434,438,442,445,447,453 p/stage_d_audit:run_audit:97,119,123,136,138,153,158,161,167,175`
- `run_audit@76` — A `p/stage_d_audit:write_audit:307`
- `run_audit.err@80` — A `p/stage_d_audit:run_audit:95,96,102,112,113,144`
- `ranked_corpus@192` — A `p/stage_d_audit:d2_checks:256,258,260`
- `_confirmed@206` — A `p/stage_d_audit:d2_checks:256,258,260`
- `uncertainty_calibration@214` — A `p/stage_d_audit:d2_checks:273`
- `d2_checks@248` — A `p/stage_d_audit:run_audit:178`
- `write_audit@306` — A `p/cli:main:945` · I `p/cli:main:944`
- `fixed_effect_design@321` — A `p/stage_d_audit:d3_checks:388 p/stage_d_audit:paired_rejections:356` · R `t/test_stage_d3:module:23` · I `t/test_stage_d3:module:17`
- `fixed_effect_field@333` — A `p/stage_d_audit:paired_rejections:359,361,363` · R `t/test_stage_d3:module:23` · I `t/test_stage_d3:module:17`
- `paired_rejections@348` — A `p/stage_d_audit:d3_checks:381`
- `d3_checks@371` — A `p/stage_d_audit:run_audit:179`

### Apelanți — `phonolab/state.py`

- `json_text@14` — A `p/cli:_print:502 p/cli:main:857,867 p/state:Journal._set:104 p/state:Journal.commit:143 p/state:Journal.update_assessment:240 p/state:Journal.write_reports:351,354 p/state:digest:19 p/state:write_json:27` · I `p/cli:module:20`
- `digest@18` — A `p/cli:main:734,737 p/experiments:extract_student:205 p/research:_candidate:920 p/research:_inherit.converted:1022 p/research:_training_identity:981 p/research:discover:1250 p/research:independent_test:1395,1441,1442` · I `p/cli:module:20 p/experiments:module:18 p/research:module:31`
- `write_json@22` — A `p/cli:_verify:557 p/cli:main:709 p/experiments:ablate:62 p/experiments:extract_student:212 p/experiments:nested:123 p/research:calibrate:1516 p/research:independent_test:1438 p/state:Journal.append_reports:311 p/state:Journal.write_reports:319,320,360` · I `p/cli:module:20 p/experiments:module:18 p/research:module:31`
- `stats_delta@41` — A `p/research:discover:1290 t/test_research_audit:test_stats_delta_accepts_counters_that_appear_during_the_run:176,180` · I `p/research:module:31 t/test_research_audit:module:32`
- `Journal@62` — A `p/cli:main:640,725,756 p/doctor:_research_end_to_end:276 p/experiments:ablate:29,39 p/experiments:extract_student:130 p/experiments:nested:76 p/research:_inherit:1001 p/research:_replay:1073 p/research:calibrate:1453 p/research:discover:1134 p/research:independent_test:1369 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:227 t/test_optimizer_audit:test_reports_are_appended_during_the_run:238 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:58,70,89,99,150 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:316 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:271 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:208 t/test_pipeline:test_replay_fits_new_unicode_inventory:169 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:241 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:240 t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:235,241,253 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:316 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:184 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:395,402 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:432 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:337,363` · I `p/cli:module:20 p/doctor:_research_end_to_end:254 p/experiments:module:18 p/research:module:31 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:225 t/test_optimizer_audit:test_reports_are_appended_during_the_run:236 t/test_pipeline:module:12 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:222 t/test_research_audit:module:32`
- `Journal.__init__@63` — P `p/cli:main:640,725,756 p/doctor:_research_end_to_end:276 p/experiments:ablate:29,39 p/experiments:extract_student:130 p/experiments:nested:76 p/research:_inherit:1001 p/research:_replay:1073 p/research:calibrate:1453 p/research:discover:1134 p/research:independent_test:1369 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:227 t/test_optimizer_audit:test_reports_are_appended_during_the_run:238 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:58,70,89,99,150 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:316 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:271 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:208 t/test_pipeline:test_replay_fits_new_unicode_inventory:169 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:241 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:240 t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:235,241,253 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:316 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:184 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:395,402 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:432 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:337,363`
- `Journal.close@88` — A `p/state:Journal.__exit__:95`
- `Journal.__enter__@91` — P `p/cli:main:640,725,756 p/doctor:_research_end_to_end:276 p/experiments:ablate:29,39 p/experiments:extract_student:130 p/experiments:nested:76 p/research:_inherit:1001 p/research:_replay:1073 p/research:calibrate:1453 p/research:discover:1134 p/research:independent_test:1369 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:227 t/test_optimizer_audit:test_reports_are_appended_during_the_run:238 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:58,70,89,99,150 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:316 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:271 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:208 t/test_pipeline:test_replay_fits_new_unicode_inventory:169 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:241 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:240 t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:235,241,253 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:316 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:184 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:395,402 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:432 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:337,363`
- `Journal.__exit__@94` — P `p/cli:main:640,725,756 p/doctor:_research_end_to_end:276 p/experiments:ablate:29,39 p/experiments:extract_student:130 p/experiments:nested:76 p/research:_inherit:1001 p/research:_replay:1073 p/research:calibrate:1453 p/research:discover:1134 p/research:independent_test:1369 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:227 t/test_optimizer_audit:test_reports_are_appended_during_the_run:238 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:58,70,89,99,150 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:316 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:271 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:208 t/test_pipeline:test_replay_fits_new_unicode_inventory:169 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:241 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:240 t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:235,241,253 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:316 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:184 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:395,402 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:432 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:337,363`
- `Journal.get@97` — A `p/state:Journal.commit:137,148 p/state:Journal.initialize:108,110,112,114,116 p/state:Journal.release_software_errors:185,188,190 p/state:Journal.summary:247,257,258,259,264,266,267,268,271,272,273,274,275,278,279,281 p/state:Journal.write_reports:320`
- `Journal._set@101` — A `p/state:Journal.commit:146,147,154 p/state:Journal.initialize:127 p/state:Journal.release_software_errors:187,190,191`
- `Journal.initialize@107` — —
- `Journal.seen@129` — —
- `Journal.commit@134` — —
- `Journal.release_inconclusive@156` — —
- `Journal.release_software_errors@160` — A `p/state:Journal.release_inconclusive:158`
- `Journal.software_error_history@200` — —
- `Journal.best@208` — A `p/state:Journal.update_assessment:237 p/state:Journal.write_reports:318`
- `Journal.ranked@227` — —
- `Journal.update_assessment@236` — —
- `Journal.trials@242` — A `p/state:Journal.write_reports:337`
- `Journal.summary@246` — A `p/state:Journal.append_reports:307 p/state:Journal.write_reports:317`
- `Journal.append_reports@286` — —
- `Journal.write_reports@314` — —

### Apelanți — `phonolab/surface_audit.py`

- `_time@32` — A `p/surface_audit:family_energy:63 p/surface_audit:family_limits:331 p/surface_audit:family_shape:90 p/surface_audit:family_structures:251 p/surface_audit:family_temporal:136`
- `_row@36` — A `p/surface_audit:family_energy:76,84 p/surface_audit:family_limits:338,341,349,352,356 p/surface_audit:family_shape:113,115,126,130 p/surface_audit:family_structures:257,259,264,266,268,275,285,287,291,293,295,297,299,306,320,326 p/surface_audit:family_surface:236,239,245 p/surface_audit:family_temporal:143,157,160,171,176,209,213,215,217,221`
- `_get@47` — A `p/surface_audit:family_limits:340,347 p/surface_audit:family_shape:112,121,129 p/surface_audit:family_structures:256,258,263,265,282,283,284,290,292,294,296,298,303,325 p/surface_audit:family_temporal:142,151,170,175,186`
- `_time_domain_energy@52` — A `p/surface_audit:family_energy:74 p/surface_audit:family_temporal:154`
- `family_energy@60` — R `p/surface_audit:module:360`
- `family_shape@88` — R `p/surface_audit:module:360`
- `family_temporal@134` — R `p/surface_audit:module:360`
- `family_surface@226` — R `p/surface_audit:module:361`
- `family_structures@249` — R `p/surface_audit:module:361`
- `family_limits@329` — R `p/surface_audit:module:361`
- `run@364` — A `p/surface_audit:write_audit:398 t/test_stage_c2:test_numeric_audit_of_every_descriptor_family_passes:605` · I `t/test_stage_c2:test_numeric_audit_of_every_descriptor_family_passes:603`
- `markdown@374` — A `p/surface_audit:write_audit:403`
- `markdown.cell@375` — A `p/surface_audit:markdown:387`
- `write_audit@394` — A `p/cli:main:825` · I `p/cli:main:824`

### Apelanți — `phonolab/surfaces.py`

- `Measured@121` — A `p/surfaces:cross_resolution:680,691,776 p/surfaces:surface_descriptors:447,456,617`
- `Measured.as_dict@129` — A `t/test_stage_c3:_cross:363 t/test_stage_c3:_surface:294`
- `Measured.get@133` — —
- `IntervalMeasures@139` — A `p/context:MeasureCache.get:455 p/surfaces:interval_descriptors:842` · I `p/context:module:42`
- `IntervalMeasures.get@150` — A `p/surface_audit:family_limits:337,355 p/surface_audit:family_structures:267,274,304 t/test_stage_c2:test_absent_requires_every_frame_measurable_and_nothing_flagged:367,369,373 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:281 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:597 t/test_stage_c2:test_low_amplitude_and_unresolved_components_never_become_absent:321,325,326 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:341,342,345 t/test_stage_c2:test_peak_persistence_counts_only_times_both_resolutions_measure:298 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:185 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:193 t/test_stage_c2:test_temporal_derivatives_never_span_a_gap:214,220,223 t/test_stage_c2:test_track_slope_is_not_fitted_across_an_interruption:257,259`
- `IntervalMeasures.supported@154` — A `p/surface_audit:family_shape:122 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:287 t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:111,113,114,115,116,118,119`
- `bin_weights@160` — A `p/surfaces:energy_spectrum:172`
- `energy_spectrum@169` — A `p/events:_bands:449 p/events:segment_events:502 p/surface_audit:family_energy:73 p/surfaces:cross_resolution:681 p/surfaces:interval_descriptors:816 p/surfaces:surface_descriptors:449 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:284 t/test_stage_c2:test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution:150,160 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:174 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:198` · I `p/events:module:90 p/surface_audit:module:25 t/test_stage_c2:module:13`
- `floor_energy@176` — A `p/events:_bands:457 p/events:segment_events:503 p/surfaces:cross_resolution:683 p/surfaces:interval_descriptors:825 p/surfaces:surface_descriptors:451 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:175` · I `p/events:module:90 t/test_stage_c2:module:13`
- `leakage_kernel@187` — A `p/surfaces:spectral_shape:320`
- `band_leakage@200` — A `p/surfaces:spectral_shape:335`
- `frame_centres@212` — A `p/events:segment_events:496,506 p/measure_audit:case_surfaces:599 p/surfaces:cross_resolution:687 p/surfaces:select_frames:229 p/surfaces:surface_descriptors:464 t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:178,186` · I `p/events:module:90 p/measure_audit:case_surfaces:573 t/test_stage_c_context:module:12`
- `frame_centre_samples@218` — A `p/surfaces:match_frames:650,651 p/surfaces:unresolved_coverage:631,634`
- `select_frames@223` — A `p/events:segment_events:490 p/surfaces:interval_descriptors:804 t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:305,306 t/test_stage_c3:sine_16_64:357,358 t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:185` · I `p/events:module:90 t/test_stage_c2:module:13 t/test_stage_c_context:module:12`
- `_consecutive@241` — A `p/surfaces:surface_descriptors:465`
- `_moments@249` — A `p/surfaces:spectral_shape:292`
- `_wasserstein_rows@260` — A `p/surfaces:temporal_derivatives:380`
- `_masked_slopes@268` — A `p/surfaces:cross_resolution:703`
- `spectral_shape@280` — A `p/surfaces:surface_descriptors:459`
- `temporal_derivatives@342` — A `p/surface_audit:family_surface:234,243 p/surfaces:surface_descriptors:466 t/test_stage_c2:test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps:235,245` · I `p/surface_audit:module:25 t/test_stage_c2:module:13`
- `_is_clean_peak@409` — A `p/surfaces:cross_resolution:733,741,771 p/surfaces:surface_descriptors:497`
- `_is_confirmed_point@414` — A `p/surfaces:cross_resolution:766,768 p/surfaces:surface_descriptors:533`
- `surface_descriptors@421` — A `p/surfaces:interval_descriptors:807 t/test_stage_c3:_surface:294 t/test_stage_c_context:test_transient_states:198` · I `t/test_stage_c_context:module:12`
- `surface_descriptors.put@437` — A `p/surfaces:surface_descriptors:454,463,469,479,480,482,484,492,499,505,508,510,518,558,563,565,567,568,569,570,571,573,574,576,579,582,585,589,591,594,596,601,602,604,605,611,614,616`
- `unresolved_coverage@620` — A `p/events:segment_events:504 p/surface_audit:family_temporal:192 p/surfaces:interval_descriptors:810 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:349,350` · I `p/events:module:90 p/surface_audit:family_temporal:189 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:333`
- `match_frames@645` — A `p/surfaces:cross_resolution:677 t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:307 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:286` · I `t/test_stage_c2:module:13`
- `cross_resolution@662` — A `p/surfaces:interval_descriptors:830 t/test_stage_c3:_cross:363`
- `cross_resolution.put@672` — A `p/surfaces:cross_resolution:693,696,706,711,714,727,753,754,755,756,757,759,775`
- `_label@781` — A `p/surfaces:interval_descriptors:811,834`
- `interval_descriptors@785` — A `p/surfaces:measure_interval:858,861,868 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:590,591,596 t/test_stage_c2:test_record_analysis_cannot_produce_internal_descriptors:135 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:537,538 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:569,570 t/test_stage_c_context:test_record_analysis_is_refused_for_internal_descriptors:114 t/test_stage_c_context:test_transient_states:194,196` · I `p/context:module:42 t/test_stage_c2:module:13 t/test_stage_c_context:module:12`
- `measure_interval@846` — A `p/context:_measure_source:404 p/measure_audit:case_surfaces.measured:589 p/surface_audit:family_limits:336,346,354 p/surface_audit:family_shape:96,119 p/surface_audit:family_structures:254,262,272,279,301,324 p/surface_audit:family_temporal:140,148,164,174,185 p/uncertainty:perturbation_sensitivity:255 t/test_stage_c2:test_absent_requires_every_frame_measurable_and_nothing_flagged:365 t/test_stage_c2:test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive:97,100 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:272 t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:108,117 t/test_stage_c2:test_internal_values_and_states_do_not_depend_on_the_exterior:82 t/test_stage_c2:test_low_amplitude_and_unresolved_components_never_become_absent:319,324 t/test_stage_c2:test_mixture_check_needs_every_longer_resolution:340,343 t/test_stage_c2:test_peak_persistence_counts_only_times_both_resolutions_measure:297 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:184 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:192 t/test_stage_c2:test_temporal_derivatives_never_span_a_gap:213,218 t/test_stage_c2:test_track_slope_is_not_fitted_across_an_interruption:256 t/test_stage_c_context:_measure:93` · I `p/context:module:42 p/measure_audit:case_surfaces:573 p/surface_audit:module:25 p/uncertainty:perturbation_sensitivity:242 t/test_stage_c2:module:13 t/test_stage_c_context:_measure:91`
- `catalogue@872` — A `t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:120` · I `t/test_stage_c2:module:13`

### Apelanți — `phonolab/textmap.py`

- `_relaxed@23` — A `p/textmap:parse_mapping:49`
- `parse_mapping@42` — A `p/cli:_mapping:55 t/test_pipeline:test_command_line_mappings_survive_powershell_quote_stripping:334,336,339,341 t/test_stage_c_context:test_mapping_file_with_bom:403` · I `p/cli:_mapping:52 t/test_pipeline:test_command_line_mappings_survive_powershell_quote_stripping:329 t/test_stage_c_context:test_mapping_file_with_bom:399`

### Apelanți — `phonolab/tracking.py`

- `local_valid@43` — A `p/causal:_ResolutionState._add_point:495 p/causal:_ResolutionState.finalize:463 p/causal:_ResolutionState.ingest:302,317 p/events:_components:317 p/surfaces:surface_descriptors:535 p/tracking:confirmed_mask:58 p/tracking:descriptors:486 p/tracking:lobe_residual:942 p/tracking:long_frames:999 p/tracking:phase_deviation:447 p/tracking:relations:569 p/tracking:trajectory_fits:411` · I `p/causal:module:61 p/events:module:89 p/surfaces:module:53`
- `confirmed_mask@50` — A `p/events:_components:318 p/measure_audit:_clean:32 p/measure_audit:case_amplitude:186 p/measure_audit:case_chirps:110 p/measure_audit:case_curvature:147 p/surface_audit:family_temporal:199 p/surfaces:_is_confirmed_point:418 p/tracking:descriptors:489 p/tracking:relations:573` · I `p/events:module:89 p/measure_audit:module:17 p/surface_audit:family_temporal:187 p/surfaces:module:53`
- `Track@64` — A `p/tracking:Tracker.step:240` · R `p/tracking:Tracker.__init__:166,167`
- `Track.append@82` — —
- `Track.arrays@97` — A `p/tracking:descriptors:485`
- `Track.clean_points@105` — A `p/tracking:Track.predict:131`
- `Track.end@112` — —
- `Track.trim@116` — —
- `Track.predict@128` — —
- `Tracker@152` — A `p/tracking:make_tracker:288`
- `Tracker.__init__@164` — P `p/tracking:make_tracker:288`
- `Tracker._gate@178` — A `p/tracking:Tracker.step:219`
- `Tracker.step@184` — A `p/causal:_ResolutionState.ingest:296 p/tracking:Tracker.run:279,283`
- `Tracker.rejection_summary@264` — —
- `Tracker.run@269` — A `p/tracking:track_resolution:296 t/test_stage_c5:_evidence:180`
- `make_tracker@287` — A `p/causal:_ResolutionState.__init__:259 p/tracking:describe:1149 p/tracking:track_resolution:294 t/test_stage_c5:_evidence:179` · I `p/causal:module:61 t/test_stage_c5:_evidence:173`
- `track_resolution@293` — —
- `local_fit@301` — A `p/tracking:trajectory_fits:435,436 t/test_stage_c:test_local_fit_derivatives:308,311,313` · I `t/test_stage_c:module:19`
- `causal_fit_point@349` — A `p/causal:_ResolutionState._add_point:506,507 p/tracking:trajectory_fits:432` · I `p/causal:module:61`
- `fit_half_width@378` — A `p/causal:_ResolutionState.__init__:250 p/tracking:latency_report:1194 p/tracking:trajectory_fits:417` · I `p/causal:module:61`
- `_segments@384` — A `p/tracking:descriptors:507 p/tracking:trajectory_fits:419`
- `_crossing@392` — A `p/causal:_ResolutionState._envelope_crossing:598 p/tracking:descriptors:543 p/tracking:region_summary:884,885` · I `p/causal:module:61`
- `trajectory_fits@402` — A `p/measure_run:regenerate:127 p/surface_audit:family_temporal:202 p/tracking:descriptors:495` · I `p/measure_run:module:43 p/surface_audit:family_temporal:187`
- `phase_deviation@444` — A `p/measure_run:regenerate:135 p/tracking:descriptors:554` · I `p/measure_run:module:43`
- `descriptors@479` — A `p/tracking:describe:1159`
- `relations@561` — A `p/tracking:describe:1165`
- `_summary@602` — A `p/tracking:relations:582,583,584,585`
- `event_order@608` — A `p/tracking:describe:1164`
- `FrameStore@623` — A `p/causal:_ResolutionState.__init__:257 p/tracking:store_from_resolution:688` · I `p/causal:module:61`
- `FrameStore.__init__@630` — P `p/causal:_ResolutionState.__init__:257 p/tracking:store_from_resolution:688`
- `FrameStore.end@645` — P `p/causal:_ResolutionState._complete:652 p/causal:_ResolutionState._done_sample:636 p/causal:_ResolutionState._emit_region:360 p/causal:_ResolutionState._offset_rows:646 p/causal:_ResolutionState._trim:768,775,804 p/causal:_ResolutionState._try_onset:606,613 p/causal:_ResolutionState.advance:752,761,762 p/causal:_ResolutionState.ingest:289,290 p/tracking:FrameStore.append:652,656,657 p/tracking:FrameStore.values:681 p/tracking:transient_at:708,718,734,737,743 p/tracking:transients:755`
- `FrameStore.append@648` — A `p/causal:_ResolutionState.ingest:292 p/tracking:store_from_resolution:692`
- `FrameStore.drop_before@668` — A `p/causal:_ResolutionState._trim:779`
- `FrameStore.row@676` — A `p/causal:_ResolutionState._complete:666 p/causal:_ResolutionState._done_sample:637 p/causal:_ResolutionState._emit_region:360 p/causal:_ResolutionState._envelope_crossing:596 p/causal:_ResolutionState._trim:805 p/causal:_ResolutionState._try_onset:614 p/causal:_ResolutionState.available_sample:385 p/causal:_ResolutionState.finalize:442 p/causal:_ResolutionState.ready:398 p/tracking:transient_at:710,716,719,720,723,739,748`
- `FrameStore.values@679` — A `p/causal:_ResolutionState._envelope_crossing:597 p/tracking:transient_at:713,734,741`
- `store_from_resolution@685` — A `p/tracking:transients:753`
- `transient_at@697` — A `p/causal:_ResolutionState.advance:753 p/tracking:transients:756` · I `p/causal:module:61`
- `transients@751` — A `p/tracking:describe:1166`
- `region_frame@763` — A `p/causal:_ResolutionState.ingest:344 p/surfaces:surface_descriptors:473 p/tracking:regions:813 t/test_stage_c2:test_region_floor_is_compared_in_raw_power_units:179,181` · I `p/causal:module:61 p/surfaces:module:53 t/test_stage_c2:module:16`
- `regions@808` — A `p/tracking:describe:1166`
- `RegionLinker@820` — A `p/causal:_ResolutionState.__init__:278 p/tracking:region_tracks:902` · I `p/causal:module:61`
- `RegionLinker.__init__@828` — P `p/causal:_ResolutionState.__init__:278 p/tracking:region_tracks:902`
- `RegionLinker.step@833` — A `p/causal:_ResolutionState.ingest:348 p/tracking:region_tracks:908`
- `RegionLinker.finish@872` — A `p/causal:_ResolutionState.advance:761 p/tracking:region_tracks:909`
- `region_summary@878` — A `p/causal:_ResolutionState._emit_region:359 p/tracking:region_tracks:910` · I `p/causal:module:61`
- `region_tracks@900` — A `p/tracking:describe:1166`
- `evidence_mask@915` — A `p/causal:_ResolutionState.ingest:309 p/tracking:long_frames:972` · I `p/causal:module:61`
- `centre_shift@925` — A `p/causal:_ResolutionState.__init__:245 p/tracking:cross_resolution_evidence:1045 p/tracking:lobe_residual:939 p/tracking:long_frames:971 t/test_stage_c_fixes:test_causal_cross_resolution_alignment_uses_window_centres:68,72` · I `p/causal:module:61 t/test_stage_c_fixes:test_causal_cross_resolution_alignment_uses_window_centres:65`
- `lobe_residual@932` — A `p/tracking:cross_resolution_evidence:1044`
- `model_parameters@954` — A `p/causal:_ResolutionState._line_fit_later.compute:368 p/causal:_ResolutionState.ingest:303 p/tracking:_line_fit_later.compute:1012 p/tracking:lobe_residual:948` · I `p/causal:module:61`
- `long_frames@963` — A `p/tracking:cross_resolution_evidence:1038`
- `_history_of@1003` — A `p/tracking:long_frames:998`
- `_line_fit_later@1009` — A `p/tracking:long_frames:992`
- `_line_fit_later.compute@1011` — R `p/tracking:_line_fit_later:1015`
- `mark_unresolved@1018` — —
- `cross_resolution_evidence@1030` — A `p/tracking:describe:1154 p/tracking:mark_unresolved:1027 t/test_stage_c5:_evidence:182` · I `t/test_stage_c5:_evidence:173`
- `bisect_left_int@1110` — A `p/tracking:cross_resolution_evidence:1091`
- `_nearest@1116` — A `p/tracking:cross_resolution_evidence:1062,1084`
- `describe@1128` — A `b/measure_benchmark:timing:60,66 p/context:_measure_source:403 p/events:measure_events:548,551,554 p/measure_audit:case_amplitude:170 p/measure_audit:case_chirps:99 p/measure_audit:case_constant:69 p/measure_audit:case_crossing:225 p/measure_audit:case_curvature:129 p/measure_audit:case_harmonics:431 p/measure_audit:case_multiresolution:372 p/measure_audit:case_near_zero:308,321 p/measure_audit:case_noise_and_transients:260,278,293 p/measure_audit:case_onsets:200 p/measure_audit:case_phase:339 p/measure_audit:case_regions:407 p/measure_audit:case_streaming:513,546 p/measure_audit:run_audit:639 p/measure_run:measure_dataset:294 p/stage_d:_events_source:132 p/surface_audit:family_structures:316 p/surface_audit:family_temporal:195 p/surfaces:measure_interval:858,861,866 t/test_stage_c:test_deterministic_regeneration:346 t/test_stage_c:test_flags_and_peaks:289 t/test_stage_c:test_measure_dataset_resume_and_regeneration:369 t/test_stage_c:test_no_invented_points_when_unresolvable:92 t/test_stage_c:test_relations_and_event_order:320 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:528 t/test_stage_c5:test_a_nearly_identical_resolution_adds_no_mixture_claim:206 t/test_stage_c5:test_available_sample_covers_the_residual:281 t/test_stage_c5:test_harmonic_complex_off_harmonic_points_are_never_clean:161 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:301 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:152,154 t/test_stage_c5:test_simultaneous_components_are_detected_where_a_longer_window_resolves_them:140 t/test_stage_c5:test_single_component_is_never_a_mixture:119 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:254 t/test_stage_c5:test_vibrato_is_one_component_at_every_resolution:127 t/test_stage_c5b:_points:23 t/test_stage_c_context:test_transient_states:193 t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:139 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:100 t/test_stage_c_fixes:test_declared_latency_covers_measured_availability:351 t/test_stage_c_fixes:test_describe_follows_the_alignment:48,57,59 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:208,217 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:185,187 t/test_stage_c_fixes:test_prefix_on_every_quantity:121,122,129,130` · I `b/measure_benchmark:module:29 p/context:_measure_source:389 p/events:measure_events:544 p/measure_audit:module:17 p/measure_run:module:43 p/stage_d:_events_source:120 p/surface_audit:family_structures:313 p/surface_audit:family_temporal:187 p/surfaces:measure_interval:854 t/test_stage_c:module:19 t/test_stage_c2:module:16 t/test_stage_c5:module:16 t/test_stage_c5b:module:11 t/test_stage_c_context:module:14 t/test_stage_c_fixes:module:12`
- `__getattr__@1173` — —
- `latency_report@1181` — A `b/measure_benchmark:main:110,111 p/measure_audit:run_audit:644 t/test_stage_c:test_latency_report:332,337 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:300 t/test_stage_c_fixes:test_declared_latency_covers_measured_availability:352` · I `b/measure_benchmark:module:29 p/measure_audit:module:17 t/test_stage_c:module:19 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:297 t/test_stage_c_fixes:test_declared_latency_covers_measured_availability:348`

### Apelanți — `phonolab/trajectory.py`

- `_autocorrelations@113` — A `p/trajectory:noise_correlation:167`
- `pair_noise_correlation@129` — A `p/events:group_series:764,765 p/trajectory:pair_series:1089,1090` · I `p/events:module:92`
- `correlation_family@148` — A `p/trajectory:_design:200 p/trajectory:mean_se:398 p/trajectory:window_correlation:468`
- `worst_quadratic@158` — A `p/trajectory:mean_se:398`
- `noise_correlation@163` — A `p/resolution_study:_correlation:50 p/trajectory:correlation_family:152,155 p/trajectory:mean_se:403 t/test_stage_d4:test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain:55,56,58` · I `p/resolution_study:module:40`
- `stride_points@174` — A `p/events:_coherent_test:1202 p/events:_trajectory_test:1161 p/resolution_study:n_eff_span:61 p/trajectory:_design:195 p/trajectory:component_dynamics:1031 p/trajectory:mean_se:400 p/trajectory:pair_dynamics:1168 p/trajectory:relation_trajectory:1119` · I `p/events:module:92 p/resolution_study:module:40`
- `_design@184` — A `p/events:group_relations:905 p/events:pair_relations:706 p/trajectory:gls_fits:252 t/test_stage_d4:test_effective_information_never_counts_overlapping_windows_as_independent:91` · I `p/events:module:92`
- `_jackknife@216` — A `p/trajectory:gls_fits:285`
- `gls_fits@244` — A `p/trajectory:derivatives:369 p/trajectory:gls:304 t/test_stage_d4:test_a_trajectory_no_low_polynomial_describes_has_no_local_derivative:111`
- `gls@301` — —
- `chi2_limit@312` — A `p/events:_verdict:1178 p/events:group_relations:941 p/trajectory:gls_fits:289` · I `p/events:module:92`
- `f_limit@320` — —
- `_stable_derivative@327` — A `p/trajectory:_polynomial_degree:349`
- `_polynomial_degree@340` — A `p/trajectory:derivatives:373`
- `derivatives@357` — A `p/events:group_relations:924 p/trajectory:measurable_segments.visit:839 t/test_stage_d4:test_a_trajectory_no_low_polynomial_describes_has_no_local_derivative:113 t/test_stage_d4:test_effective_information_never_counts_overlapping_windows_as_independent:93,97` · I `p/events:module:92`
- `mean_se@382` — A `p/trajectory:pair_dynamics:1173 p/trajectory:relation_trajectory:1120`
- `bartlett@411` — A `p/events:group_relations:890,892,895,954 p/events:pair_relations:684,687,700 p/trajectory:pair_dynamics:1207 p/trajectory:phase_properties:950 t/test_stage_d4:test_bartlett_effective_size_refuses_correlating_smooth_noise:198,200` · I `p/events:module:92`
- `bartlett.acf@427` — A `p/trajectory:bartlett:432`
- `_runs@441` — A `p/trajectory:_decided_steps:694 p/trajectory:shape_event_list:773 p/trajectory:shape_events:558,563,566,569`
- `piece_ids@451` — A `p/events:_components:344 p/events:group_relations:914 p/trajectory:component_dynamics:1032 p/trajectory:measurable_segments:834 p/trajectory:pair_dynamics:1169 p/trajectory:relation_trajectory:1118` · I `p/events:module:92`
- `window_correlation@459` — A `p/trajectory:_prepared:517`
- `_sub@471` — A `p/trajectory:shape_event_list:768 p/trajectory:shape_events:553`
- `step_sd@477` — A `p/trajectory:shape_event_list:770 p/trajectory:shape_events:555`
- `divided_second@487` — A `p/trajectory:_inflections:615`
- `_prepared@512` — A `p/trajectory:shape_event_list:764 p/trajectory:shape_events:545`
- `shape_events@528` — A `p/trajectory:component_dynamics:1043 p/trajectory:pair_dynamics:1184 p/trajectory:relation_trajectory:1127`
- `_inflections@609` — A `p/trajectory:shape_event_list:790 p/trajectory:shape_events:581`
- `shape_unit@643` — A `p/events:feature_units:1889 t/test_stage_d5:test_every_extremum_inflection_and_interval_is_listed_with_its_time:48,49,50` · I `p/events:module:92`
- `_decided_steps@674` — A `p/trajectory:_decided_runs:712 p/trajectory:shape_events:562`
- `_decided_runs@701` — A `p/trajectory:shape_event_list:771`
- `shape_event_list@753` — A `p/trajectory:component_dynamics:1047 p/trajectory:pair_dynamics:1188 p/trajectory:relation_trajectory:1130 t/test_stage_d5:test_every_extremum_inflection_and_interval_is_listed_with_its_time:33 t/test_stage_d5:test_intervals_exist_only_where_a_step_decides_them:442,448,452 t/test_stage_d5:test_no_event_is_claimed_within_the_noise:56`
- `indexed_shape_features@796` — A `p/trajectory:component_dynamics:1047 p/trajectory:pair_dynamics:1188 p/trajectory:relation_trajectory:1130 t/test_stage_d5:test_every_extremum_inflection_and_interval_is_listed_with_its_time:45`
- `pieces@808` — A `t/test_stage_d5:test_pieces_split_where_no_window_covers_the_interval:76,78`
- `measurable_segments@819` — A `p/trajectory:component_dynamics:1036 p/trajectory:pair_dynamics:1177 p/trajectory:relation_trajectory:1122`
- `measurable_segments.visit@838` — A `p/trajectory:measurable_segments:858 p/trajectory:measurable_segments.visit:845,846`
- `most_informative@863` — A `p/trajectory:_segment_summary:998 p/trajectory:component_dynamics:1040`
- `indexed_segment_features@873` — A `p/trajectory:component_dynamics:1042 p/trajectory:pair_dynamics:1182 p/trajectory:relation_trajectory:1126`
- `interruptions@893` — A `p/trajectory:component_dynamics:1054`
- `phase_steps@905` — A `p/trajectory:phase_properties:953`
- `phase_properties@924` — A `p/trajectory:component_dynamics:1055`
- `_segment_summary@993` — A `p/trajectory:component_dynamics:1038 p/trajectory:pair_dynamics:1180 p/trajectory:relation_trajectory:1124`
- `component_dynamics@1012` — A `p/events:entry_dynamics:1589` · I `p/events:module:92`
- `pair_series@1077` — A `p/events:relation_trajectories:1037 p/trajectory:pair_dynamics:1165` · I `p/events:module:92`
- `pair_series.worst@1092` — A `p/trajectory:pair_series:1096,1097,1098`
- `relation_trajectory@1103` — A `p/events:group_relations:873` · I `p/events:module:92`
- `_steps@1135` — A `p/trajectory:pair_dynamics:1200`
- `pair_dynamics@1141` — A `p/events:pair_relations:672` · I `p/events:module:92`

### Apelanți — `phonolab/tuning.py`

- `tune_pipeline@13` — A `p/cli:main:707 p/research:Experiment.__init__:160 t/test_pipeline:test_pipeline_autotuner_returns_measured_bounds:251` · I `p/cli:main:706 p/research:Experiment.__init__:158 t/test_pipeline:test_pipeline_autotuner_returns_measured_bounds:249`
- `tune_pipeline.measure@42` — A `p/tuning:tune_pipeline:56,57`

### Apelanți — `phonolab/uncertainty.py`

- `family@51` — A `p/uncertainty:inventory:132,134 p/uncertainty:perturbation_sensitivity:282,297`
- `status_of@71` — A `p/uncertainty:inventory:132 p/uncertainty:perturbation_sensitivity:277,300 t/test_stage_d4:test_uncertainty_inventory_classifies_every_family:582,583,584,585,586,587` · I `t/test_stage_d4:test_uncertainty_inventory_classifies_every_family:576`
- `justification@119` — A `p/uncertainty:inventory:146`
- `inventory@126` — A `p/stage_d:analyze:2546 t/test_stage_d4:test_uncertainty_inventory_classifies_every_family:588` · I `p/stage_d:module:55 t/test_stage_d4:test_uncertainty_inventory_classifies_every_family:576`
- `_signal@149` — A `p/uncertainty:perturbation_sensitivity:249`
- `_stable_rows@155` — A `p/uncertainty:perturbation_sensitivity:257`
- `_verdict@173` — A `t/test_stage_d4:test_verdict_of_a_predicted_standard_error:597,598,599,600 t/test_stage_d5:test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors:182,187` · I `t/test_stage_d4:test_verdict_of_a_predicted_standard_error:595 t/test_stage_d5:test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors:176`
- `_verdict_each@184` — A `p/uncertainty:perturbation_sensitivity:290,333 t/test_stage_d5:test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors:182,186,188,189` · I `t/test_stage_d5:test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors:176`
- `_summarise@214` — A `p/uncertainty:perturbation_sensitivity:340,343`
- `perturbation_sensitivity@238` — A `p/stage_d_audit:d3_checks:452 t/test_stage_d4:test_propagated_standard_errors_are_never_anti_conservative_under_noise:609` · R `p/stage_d:analyze:2550` · I `p/stage_d:module:55 p/stage_d_audit:d3_checks:450 t/test_stage_d4:test_propagated_standard_errors_are_never_anti_conservative_under_noise:607`

### Apelanți — `phonolab/validation.py`

- `Observation@15` — A `b/decision_audit:predictions:50 p/research:observation:70 t/test_fusion:test_fused_summary_accumulation_is_bit_identical:152 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity.row:192 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule.item:210 t/test_validation:_row:28 t/test_validation:test_multilabel_silence_abstention_and_synthetic_separation:52 t/test_validation:test_permutations_keep_negative_augmentations_unlabeled:323,324,325 t/test_validation:test_permutations_reproducible_preserve_origin_linkage_and_correct_family:149,150,151,152 t/test_validation:test_reports_folds_missing_positive_and_negative_controls:181 t/test_validation:test_reports_impossible_independent_split_and_nonexchangeable_labels:171` · I `b/decision_audit:module:33 p/research:module:32 t/test_fusion:test_fused_summary_accumulation_is_bit_identical:145 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:187 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule:206 t/test_validation:module:8`
- `Observation.__post_init__@28` — P `b/decision_audit:predictions:50 p/research:observation:70 t/test_fusion:test_fused_summary_accumulation_is_bit_identical:152 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity.row:192 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule.item:210 t/test_validation:_row:28 t/test_validation:test_multilabel_silence_abstention_and_synthetic_separation:52 t/test_validation:test_permutations_keep_negative_augmentations_unlabeled:323,324,325 t/test_validation:test_permutations_reproducible_preserve_origin_linkage_and_correct_family:149,150,151,152 t/test_validation:test_reports_folds_missing_positive_and_negative_controls:181 t/test_validation:test_reports_impossible_independent_split_and_nonexchangeable_labels:171`
- `Observation.provenance_sources@45` — —
- `Observation.provenance_speakers@49` — P `p/validation:Observation.speaker_key:58,59`
- `Observation.origins@53` — —
- `Observation.speaker_key@57` — —
- `Prediction@63` — A `b/decision_audit:predictions:51 p/research:prediction:87 p/validation:baseline_controls.report:775 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity.row:194 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule.item:210 t/test_validation:_row:30 t/test_validation:test_explicit_decisions_and_input_errors:66,72 t/test_validation:test_multilabel_silence_abstention_and_synthetic_separation:52` · I `b/decision_audit:module:33 p/research:module:32 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:187 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule:206 t/test_validation:module:8`
- `_Counts@77` — A `p/validation:_count:170`
- `_validate_vocabulary@91` — A `p/validation:baseline_controls:755 p/validation:calibrate_decision:707 p/validation:evaluate:520 p/validation:leave_one_out:1117`
- `_check_observations@100` — A `p/validation:baseline_controls:757,758 p/validation:calibrate_decision:709 p/validation:calibrate_permutations:1247 p/validation:evaluate:532 p/validation:leave_one_out:1116`
- `_threshold_array@105` — A `p/validation:evaluate:521`
- `_count@119` — A `p/validation:evaluate:548,563,566 t/test_fusion:test_fused_summary_accumulation_is_bit_identical:158` · I `t/test_fusion:test_fused_summary_accumulation_is_bit_identical:145`
- `_ratio@175` — A `p/validation:_direction:412,413 p/validation:_direction_tally:394,395,396 p/validation:_eligibility_summary:506 p/validation:_scope_metrics:347 p/validation:_summary:250,256,257,258,260,261,265,266,267,268,269,270,293,294,295,298 p/validation:calibrate_decision:741 p/validation:evaluate:579,626`
- `_mean@179` — A `p/validation:_eligibility_summary:507 p/validation:_stability:328 p/validation:_summary:270,296,297`
- `_sequential_sum@184` — A `p/validation:_summary_totals:214,220,221,224`
- `_summary_totals@191` — A `p/validation:_summary:239 t/test_fusion:test_fused_summary_accumulation_is_bit_identical:159` · I `t/test_fusion:test_fused_summary_accumulation_is_bit_identical:145`
- `_summary@238` — A `p/validation:_group_summary:314,316 p/validation:_scope_metrics:345,346 p/validation:evaluate:570,600`
- `_group_summary@305` — A `p/validation:evaluate:589,590,591,596,597`
- `_stability@323` — A `p/validation:evaluate:602,603,632,633`
- `_scope_metrics@333` — A `p/validation:evaluate:576,599`
- `_background_groups@354` — A `p/validation:_comparisons:435`
- `_direction_tally@371` — A `p/validation:_direction:403,404`
- `_direction@402` — A `p/validation:_comparisons:446,449,455,458`
- `_comparisons@427` — A `p/validation:evaluate:605,607`
- `_group_extremes@467` — A `p/validation:evaluate:636`
- `_label_stability@478` — A `p/validation:evaluate:638,639`
- `_select_target@493` — A `p/validation:evaluate:545`
- `_abstained_mask@497` — A `p/validation:evaluate:549,552`
- `_eligibility_summary@503` — A `p/validation:evaluate:578`
- `evaluate@510` — A `p/research:evaluate_model:94 p/validation:baseline_controls.report:775 p/validation:evaluate_target:646 p/validation:leave_one_out:1157,1168 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:198,204 t/test_validation:test_abstention_negative_is_not_a_false_alarm_or_correct_rejection:301 t/test_validation:test_acceptance_detects_train_validation_gap_and_numeric_failure:114,117 t/test_validation:test_acceptance_needs_nonconstant_model_and_independent_natural_evidence:89,90,95 t/test_validation:test_background_false_positives_and_tts_provenance:261,268,271 t/test_validation:test_balances_speakers_recordings_and_windows:39 t/test_validation:test_explicit_decisions_and_input_errors:67,68,70,72,74 t/test_validation:test_multilabel_silence_abstention_and_synthetic_separation:53 t/test_validation:test_strict_all_ordered_unicode_pairs_and_backgrounds:208,219 t/test_validation:test_unknown_is_scored_against_permuted_reference_without_leaking_original_label:312,316 t/test_validation:test_warmup_and_ambiguity_have_distinct_coverage_and_fn:227,237` · I `p/research:module:32 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:187 t/test_validation:module:8`
- `evaluate_target@645` — A `t/test_validation:test_target_scope_still_tests_every_other_phoneme_and_background:248` · I `t/test_validation:module:8`
- `_calibration_rows@649` — A `p/validation:calibrate_decision:714`
- `_fit_threshold@680` — A `p/validation:calibrate_decision:728`
- `calibrate_decision@704` — A `b/decision_audit:audit:79 p/research:Experiment._finish:556 t/test_validation:test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train:277,284,285` · I `b/decision_audit:module:33 p/research:Experiment._finish:552 t/test_validation:module:8`
- `baseline_controls@752` — A `p/research:Experiment.controls:538 t/test_validation:test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train:291` · I `p/research:Experiment.controls:531 t/test_validation:module:8`
- `baseline_controls.report@774` — A `p/validation:baseline_controls:785,786,787,788,790,821`
- `AcceptanceCriteria@826` — A `p/experiments:nested:88 p/research:_inherit:1007 p/research:calibrate:1526 p/research:discover:1185 p/research:independent_test:1429 p/validation:classify:1017 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:200,208,212 t/test_validation:test_acceptance_detects_train_validation_gap_and_numeric_failure:114,117 t/test_validation:test_acceptance_needs_nonconstant_model_and_independent_natural_evidence:78 t/test_validation:test_warmup_and_ambiguity_have_distinct_coverage_and_fn:233` · I `p/experiments:module:19 p/research:module:32 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:187 t/test_validation:module:8`
- `AcceptanceCriteria.__post_init__@853` — P `p/experiments:nested:88 p/research:_inherit:1007 p/research:calibrate:1526 p/research:discover:1185 p/research:independent_test:1429 p/validation:classify:1017 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:200,208,212 t/test_validation:test_acceptance_detects_train_validation_gap_and_numeric_failure:114,117 t/test_validation:test_acceptance_needs_nonconstant_model_and_independent_natural_evidence:78 t/test_validation:test_warmup_and_ambiguity_have_distinct_coverage_and_fn:233`
- `false_positive_count@886` — A `p/validation:_performance_checks:936 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:199,206` · I `t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:187`
- `_performance_checks@909` — A `p/validation:classify:1018,1041,1058`
- `_performance_checks.at_least@914` — A `p/validation:_performance_checks:918,919,920,922,923,924,925,926,927,929`
- `_strict_checks@940` — A `p/validation:classify:1021,1043`
- `_report_overlap@989` — A `p/validation:classify:1047`
- `_evidence_scope@1001` — A `p/validation:classify:1095,1096`
- `classify@1010` — A `p/research:_classification:867 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:200,208,212 t/test_validation:test_acceptance_detects_train_validation_gap_and_numeric_failure:114,117 t/test_validation:test_acceptance_needs_nonconstant_model_and_independent_natural_evidence:96,97,98,103,105,108 t/test_validation:test_background_false_positives_and_tts_provenance:263,271 t/test_validation:test_strict_all_ordered_unicode_pairs_and_backgrounds:216,220 t/test_validation:test_target_scope_still_tests_every_other_phoneme_and_background:254 t/test_validation:test_warmup_and_ambiguity_have_distinct_coverage_and_fn:234,235,241` · I `p/research:module:32 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:187 t/test_validation:module:8`
- `leave_one_out@1109` — A `p/research:calibrate:1510 t/test_validation:test_leave_one_out_protects_every_source_of_a_mixture:139 t/test_validation:test_reports_folds_missing_positive_and_negative_controls:182 t/test_validation:test_reports_impossible_independent_split_and_nonexchangeable_labels:172` · I `p/research:calibrate:1450 t/test_validation:module:8`
- `adjust_p_values@1174` — A `p/validation:calibrate_permutations:1303 t/test_validation:test_permutations_reproducible_preserve_origin_linkage_and_correct_family:165` · I `t/test_validation:module:8`
- `_permutation_blocks@1193` — A `p/validation:calibrate_permutations:1252`
- `calibrate_permutations@1234` — A `p/research:calibrate:1477 t/test_validation:test_permutations_keep_negative_augmentations_unlabeled:332 t/test_validation:test_permutations_reproducible_preserve_origin_linkage_and_correct_family:160,161,167 t/test_validation:test_reports_impossible_independent_split_and_nonexchangeable_labels:175` · I `p/research:calibrate:1450 t/test_validation:module:8`
- `calibrate_permutations.statistic@1260` — A `p/validation:calibrate_permutations:1266,1293`
- `decision_diagnostics@1314` — A `b/decision_audit:audit:78,84 p/research:Experiment._finish:572,573 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule:214` · I `b/decision_audit:module:33 p/research:Experiment._finish:563 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule:206`
- `decision_diagnostics.argmax@1376` — A `p/validation:decision_diagnostics:1399`
- `decision_diagnostics.rates@1385` — A `p/validation:decision_diagnostics:1400`
- `decision_diagnostics.quantiles@1390` — A `p/validation:decision_diagnostics:1402,1403,1404`

### Metode cu receptor nerezolvat

Pentru fiecare nume întâlnit și ca metodă în pachet apar aici expresiile de apel al căror receptor n-a putut fi legat de o declarație de clasă. Un nume poate desemna și un obiect extern (de exemplu `get`, `items`, `copy`). Aceste locații sunt piste pentru dispatch și nu sunt numărate ca apeluri certe ale metodelor pachetului.

- `__contains__` — `p/stage_d:_LazyColumns.__contains__:1270`
- `__init__` — `p/dataset:DatasetError.__init__:94 p/decompose:_Models.__init__:142 p/end_to_end:_EveryFormulaFailed.__init__:2081 p/failures:SystematicSoftwareError.__init__:103 p/grammar:Columns.__init__:718 p/recognize:_StreamFourier.__init__:429 p/stage_d:_LazyColumns.__init__:1265 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.__init__:222`
- `_emit` — `p/causal:_ResolutionState._complete:671,692 p/causal:_ResolutionState._emit_points:735 p/causal:_ResolutionState._emit_region:363 p/causal:_ResolutionState._emit_relation:720 p/causal:_ResolutionState._try_onset:625 p/causal:_ResolutionState.advance:758 p/causal:_ResolutionState.ingest:347`
- `_identity` — `p/ast:Node.__eq__:51`
- `_set` — `p/research:_inherit:1034,1035 p/research:_replay:1101 p/research:calibrate:1518 p/research:discover:1157,1182,1309,1328,1329 p/research:independent_test:1402,1440 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:230`
- `_to_tensor` — `t/test_hardware_remediation:test_device_copies_of_read_only_arrays_never_alias_and_never_warn:121,127`
- `_upload_metadata` — `p/features:FeatureExtractor._inputs:259 p/features:FeatureExtractor._inputs.select:281`
- `add` — `p/cancellation:discover:231 p/cancellation:split_units:49 p/causal:_PairMoments._slot:112,113 p/causal:_ResolutionState.ingest:323 p/config:window_order:36 p/context:_cluster_field:1038 p/context:load_context:337,338 p/corpus_links:_detect_columns:306,311 p/dataset:_declared_origin:280,282,284 p/dataset:_read_root:556 p/dataset_audit:_leakage.spanning:283 p/dataset_audit:_negatives:352 p/dataset_audit:_source_refs:156 p/decompose:Projector.__init__:193 p/decompose:decompose:407 p/distill:distill_teacher.candidates:316,318 p/end_to_end:_gradient_checks:1792 p/events:_interpretations:1350 p/events:_match:1436,1490,1492 p/export:_CCompiler.bin:297 p/export:_CCompiler.hop:289 p/grammar:lazy_coverage:665,667 p/incremental:apply_kernel:134 p/inference:paired_unit_bootstrap:192 p/measure_run:partition_integrity:349,352,354 p/negatives:_assign_roles:285 p/negatives:_check_update:501,513 p/negatives:_report:551,556 p/negatives:import_negatives:449 p/phase_audit:_match:223,224 p/phase_audit:phase_sensitivity:302 p/profiles:ProfileStore._cell:131 p/profiles:ProfileStore.add:137 p/profiles:ProfileStore.load:219 p/profiles:ProfileStore.merge:144 p/protocol:split_development:68 p/provenance:module_closure:69 p/provenance:reached:103 p/rare:rare_labels:207 p/recognize:StreamingRecognizer._operation_budget:514 p/research:_overlap.collect:1360 p/research:_records:111 p/research:discover:1252,1253,1261,1263 p/resolution_study:coverage_by_duration:217 p/speakers:_report:502,503,504,506,509 p/speakers:link_speakers:370 p/speakers:read_common_voice:148,157 p/stage_d:_chain_search:1097,1153 p/stage_d:_chain_search.admit:1124 p/stage_d:_lazy_search:1220 p/stage_d:_rare_path:1535,1539 p/stage_d:_rare_relations.evaluate_all:1374 p/stage_d:analyze:2684,2688 p/stage_d:collect_events:426 p/stage_d:relation_schedule:1048,1055 p/tracking:RegionLinker.step:861 p/tracking:Tracker.step:236,237,244 t/test_fusion:_reference_totals:132,134 t/test_research_audit:test_record_failure_separates_defects_from_rejections:296 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:143 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:280`
- `add_frame` — `p/causal:_ResolutionState.ingest:304`
- `advance` — `p/causal:CausalEngine.advance:880`
- `all_features` — `p/end_to_end:_convex_decision:3025 p/end_to_end:_finish_evaluation:3129 p/end_to_end:_initialize_member:2237 p/end_to_end:_invariance:2015`
- `all_peaks` — `p/measure_audit:case_streaming:529`
- `append` — `b/decision_audit:predictions:40,49,51 b/measure_benchmark:timing:62 b/objective_audit:gradients:41 b/optimizer_benchmark:macro_f1:81 b/optimizer_benchmark:make:55,56,57,58,59,60,61 b/speakers_benchmark:build:35,43,44 p/ast:evaluate.walk:546 p/ast:evaluate_many:877 p/ast:evaluate_many.visit:782 p/augment:_Partners.__init__:232 p/benchcorpus:_envelopes:78 p/benchcorpus:generate:152,163 p/cancellation:confirm:385,387,390,391,403,404 p/cancellation:discover:240,243,252,280 p/cancellation:fit_coefficients:195,197 p/causal:CausalEngine._emit:854,856 p/causal:StreamAnalyzer._start:1038 p/causal:StreamAnalyzer.push:1054,1064,1065,1067 p/causal:_PairMoments.release:183 p/causal:_ResolutionState._add_point:491,504,519,529,533,542,544 p/causal:_ResolutionState._cross_evidence:424,433 p/causal:_ResolutionState._inflection:556,558,568 p/causal:_ResolutionState._phase:576 p/causal:_ResolutionState._resolve_phase:590 p/causal:_ResolutionState._try_onset:614,616,620 p/causal:_ResolutionState.finalize:470 p/causal:_ResolutionState.ingest:294,311,312,328,338,339,340 p/causal:_walk:1170,1176,1183,1187,1190 p/causal:assemble:928,937,947 p/causal:available_before:1229 p/cli:_operators:47 p/cli:utf8_streams:523 p/config:window_order:35,38,40 p/context:ContextCorpus.by_source:138 p/context:_measure_source:405 p/context:admissibility:366 p/context:context_dependence:1124 p/context:explore_parameters:1213 p/context:load_context:270,304,327 p/context:load_context.exclude:274,275 p/context:measure_context:553,558,583,584,586,591,592,593,596,602,603,604,605 p/context:measure_context.save:565 p/context:neighbour_effect:914,915,1018 p/contrasts:_common_pair_tests:459 p/contrasts:analyze_contrasts:146,164,165,171,191,204 p/contrasts:complementary_cover:437 p/contrasts:contrasts:122 p/contrasts:exclusivity:328,338,366 p/contrasts:paths:604,627,630 p/contrasts:rare_label_evidence:404 p/contrasts:verify_cover:508,512,526,530 p/corpus_links:_detect_columns:339 p/corpus_links:_state_associations.kinds:211,213,215,217,219 p/corpus_links:_state_associations.note:237,239 p/corpus_links:parse_textgrid:98,100,124,127,128 p/corpus_links:recover_corpus_links:389,417,433,447,452,479,484,490,500,508,516,539,543,548,555,565,583,605,613,622,625 p/crossres:LobeResidual.add_frame:228,229 p/crossres:LongFrame._interval_stationary:369,370 p/dataset:_Groups.components:517 p/dataset:_assign_splits:638,643,647,652,677,712,716 p/dataset:_declared_unit:271 p/dataset:_metadata_issue:479,484,486,488 p/dataset:_origin:297 p/dataset:_read_root:581,590,596,609,611 p/dataset:_read_table:444 p/dataset:_source_key:465,469 p/dataset_audit:_content_leakage:396 p/dataset_audit:_load_previous:146 p/dataset_audit:_previous_markdown:512 p/dataset_audit:_previous_use:430,467 p/dataset_audit:audit_dataset:184,193,196,198,200,202,204,206,208 p/decompose:_components:323 p/decompose:decompose:418,421 p/distill:_fit_sparse:238 p/distill:distill_teacher:331,339,351,352,353 p/doctor:_cupy_checks:388 p/doctor:_fft_pipeline:328 p/doctor:_incremental_fourier:375 p/doctor:_row_store:156 p/doctor:_specimens:178,179,180,181,182 p/doctor:run:449 p/end_to_end:SpillPool.append:917 p/end_to_end:_Engine._evaluate_features:1446,1450,1453 p/end_to_end:_Engine.chunks:1558,1560,1563 p/end_to_end:_Engine.terms:1502 p/end_to_end:_compare_directional:1746 p/end_to_end:_gradient_checks:1807,1826,1855 p/end_to_end:_invariance:2008 p/end_to_end:_optimizer:1652 p/end_to_end:_pair_indices:606,607 p/end_to_end:_precision_probe:2305,2306,2309 p/end_to_end:_prepare:2185,2224 p/end_to_end:_prepare_rest:2371,2378 p/end_to_end:_probe_learning_rate.trial:2506 p/end_to_end:_record_batches:966,976,984,989,995 p/end_to_end:_representation:2039,2041,2045 p/end_to_end:_restart:2834 p/end_to_end:_torch_devices:577 p/end_to_end:_train:2595,2680,2748 p/end_to_end:_update:2902,2943 p/end_to_end:_update.accumulate:2869 p/end_to_end:fit_joint_many:2132,2137,2151,2154 p/end_to_end:representation_report:1942 p/enumerate:FormulaSpace.__init__:116,119,143 p/enumerate:FormulaSpace._group:150 p/enumerate:_Group.append:46,48 p/events:_clusters:433 p/events:_coherent_test:1218,1219 p/events:_components:364,370 p/events:_doubtful:1536 p/events:_independent:241 p/events:_interpretations:1353,1355 p/events:_long_window_prediction:1147 p/events:_match:1392,1402,1407,1419,1425,1426,1454,1469 p/events:_pack:1941 p/events:group_candidates:995 p/events:group_relations:890,892,895 p/events:segment_events:500,527,536 p/events:segment_features:1634,1656 p/events:selections:1561 p/experiments:ablate:46 p/experiments:extract_student.inputs_and_scores:162,163 p/experiments:nested:100,106,119 p/export:_CCompiler.coefficient:317,325,326 p/export:_CCompiler.emit:280,282,284 p/export:_CCompiler.render:451,457,459,460,476,477,478 p/export:_fixed:696,698,699,703,704,705,706 p/features:FeatureExtractor._inputs:247 p/fourier:SpectralEngine._compute_incremental:848,853 p/fourier:_calibrated_decision:182 p/grammar:_evaluate_chain:509,510,511,512,513 p/grammar:_window_pair:871 p/grammar:chain_events:395 p/grammar:chain_relation:414,415,417 p/grammar:evaluate:1057,1060,1061,1070 p/grammar:generate:184,189,191,195,197,218,224,228,230,232,237,243,248,253,271,278,281,283,287,295 p/hardware:_cuda:140 p/hardware:benchmark:469,494,498 p/hardware:cuda_profile:86,89,91,93,95,97 p/harmonics:_ratios:110 p/harmonics:_refine:469 p/harmonics:_segment_subintervals:658 p/harmonics:aperiodic_recurrence:1021,1022,1027 p/harmonics:co_evolution:1093 p/harmonics:harmonic_analysis:240,247,248,249,258,311,313 p/harmonics:intonation:1062 p/harmonics:periodicity_subintervals:763,768,791,796,821,822,832,837,839,869,881,892,893,895 p/harmonics:series_amplitudes:616,633 p/harmonics:subinterval_table:538,543,566 p/incremental:incremental_run:212 p/incremental:uniform_runs:351,356 p/inference:lambda_audit:421,436,462 p/inference:paired_unit_bootstrap:235 p/inference:variance_profile:93 p/invariance:invariance_report:141 p/jointbench:build:79,80 p/jointbench:score:110 p/measure_audit:case_crossing:238,239 p/measure_audit:case_harmonics:450,451 p/measure_audit:case_onsets:209 p/measure_audit:case_phase:355 p/measure_audit:checks.check:662 p/measure_audit:markdown:777 p/measure_run:_encode:55 p/measure_run:compact:100,101,104,107 p/measure_run:measure_dataset:255,288 p/measure_run:summary_of:216 p/measurement:MeasureConfig.specs:457 p/measurement:Resolution.__init__:634 p/measurement:Resolution._peak_rows:888 p/measurement:analyze:1022 p/measurement:analyze_interior:1058 p/negatives:_Plan.skip:98 p/negatives:_check_update:482,486,488,492,496,505,507,509,516,520,532,535 p/negatives:_esc50:140 p/negatives:_folder:256,267 p/negatives:_fsd50k:191 p/negatives:_musan:236 p/negatives:import_negatives:435,437,459 p/optimize:Evolution.observe:903,910 p/optimize:_random_pattern_fit:542 p/optimize:classifier_objective:486 p/optimize:fit_alignment:807,814,815,816 p/optimize:optimize_coefficients.record:123 p/pipeline:Prefetcher.__iter__:74,80 p/pipeline:pipelined_batches:111 p/profiles:RobustProfile.update:65,66,67 p/profiles:recurrent_frequencies:273,280 p/protocol:disjoint_components:36 p/protocol:split_development:64 p/provenance:module_closure:72,74 p/provenance:reached:108 p/rare:LabelUnits.__init__:115 p/rare:contrast:148,149,153,158,160 p/rare:select_candidates:251 p/recognize:StreamingRecognizer.push:563 p/research:Experiment._inputs_audio:259 p/research:Experiment._joint_models:494,503 p/research:Experiment.evaluate_group:619,651,653,679,688,715 p/research:Experiment.fit_alignments:341,342,343 p/research:Experiment.fit_parameters:369 p/research:Experiment.invariance:738 p/research:_records:102,112 p/research:_weakest_pair:856 p/research:discover:1254,1264 p/resolution_study:_run_comparison:201,203 p/resolution_study:analytic_limits:104 p/resolution_study:coverage_by_duration:230,234,236,252 p/resolution_study:empirical_coverage:157,163 p/speakers:CommonVoiceIndex.by_client:117 p/speakers:_match:430,438,441,453,467 p/speakers:_proposed_details:565 p/speakers:link_speakers:345,380 p/speakers:read_common_voice:155,163 p/stage_d:Checkpoint.save:2135 p/stage_d:EventBuilder.add:306,307,308,309 p/stage_d:RelationLedger._legacy:2237 p/stage_d:_chain_search:1146,1150 p/stage_d:_decompose_chunk:624 p/stage_d:_effects_chunk:1007 p/stage_d:_events_source:133 p/stage_d:_lazy_search:1231 p/stage_d:_rare_history:1437 p/stage_d:_rare_path:1479,1533,1549 p/stage_d:_rare_relations:1403 p/stage_d:analyze:2703,2745,2749,2774 p/stage_d:cancellation:1700,1702,1820,1896 p/stage_d:cancellation.evaluate_all:1716 p/stage_d:collect_events:387,392,423,429 p/stage_d:collect_events.save:398 p/stage_d:design_for:553 p/stage_d:family_summary:940 p/stage_d:mode_comparison:903,906,907 p/stage_d:relation_schedule:1047,1054 p/stage_d:selection_history:1611,1626 p/stage_d:unit_profiles:785,787 p/stage_d_audit:_check:73 p/stage_d_audit:d2_checks:271,284 p/stage_d_audit:d3_checks:382 p/stage_d_audit:run_audit.err:81 p/stage_d_audit:uncertainty_calibration:241 p/state:Journal.write_reports:343,345,347,349,356,371,378,381 p/surface_audit:_row:40 p/surface_audit:family_temporal:203,204,205 p/surface_audit:markdown:387 p/surfaces:catalogue:881,893 p/surfaces:cross_resolution:703,725,773 p/surfaces:interval_descriptors:805,813,814,836,837 p/surfaces:surface_descriptors:476,477,539,551 p/textmap:_relaxed:28,32,36,38 p/tracking:FrameStore.append:658,659,660,661,662,663,664,665,666 p/tracking:RegionLinker.step:841,843,860,862,864,867 p/tracking:Track.append:84,85,86,87,88,89,90,91,92,93,94 p/tracking:Tracker.step:235,242,243,245,259 p/tracking:cross_resolution_evidence:1072,1106 p/tracking:describe:1152,1162 p/tracking:descriptors:522 p/tracking:event_order:613,616 p/tracking:latency_report:1260 p/tracking:long_frames:994 p/tracking:phase_deviation:473 p/tracking:region_frame:794,796,797 p/tracking:region_tracks:906 p/tracking:relations:598 p/tracking:transients:759 p/trajectory:_autocorrelations:125 p/trajectory:_decided_runs:718,737,745,748 p/trajectory:_inflections:626 p/trajectory:_runs:446 p/trajectory:measurable_segments.visit:855 p/trajectory:shape_event_list:787 p/trajectory:shape_events:576,578 p/trajectory:stride_points:179 p/tuning:tune_pipeline:62 p/uncertainty:_stable_rows:165 p/uncertainty:_summarise:218 p/uncertainty:perturbation_sensitivity:254,256,265,293,297,334 p/validation:_calibration_rows:656,662,670,671,672 p/validation:_comparisons:434,436,444 p/validation:_direction_tally:390 p/validation:_eligibility_summary:506 p/validation:_group_summary:311 p/validation:_permutation_blocks:1210,1213,1230 p/validation:_strict_checks:956,961,966 p/validation:decision_diagnostics:1351,1354,1356 p/validation:evaluate:568,569 p/validation:leave_one_out:1138,1145,1155 t/fake_cuda:Stream.__enter__:54 t/fake_cuda:Stream.enqueue:41 t/fake_cuda:make.rfft:147 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms.examples:170 t/test_end_to_end:specimens:39,40,41,42,43,44 t/test_end_to_end:test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair:500 t/test_fusion:_reference_decide_status:42,43 t/test_fusion:test_fused_summary_accumulation_is_bit_identical:158 t/test_gradient_audit:specimens:39,40,41,42,43,44 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients.probe:68 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients.spy:78,80 t/test_invariance:_corpus:14 t/test_pipeline:_noise_corpus:298 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:19 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream.checked_inputs:37 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream.checked_predict:41 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:231 t/test_pipeline_overlap:test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop:72,73,78 t/test_pipeline_overlap:test_prefetcher_closed_early_stops_producing.work:51 t/test_pipeline_overlap:test_prefetcher_keeps_order_works_ahead_and_raises_in_place.work:29 t/test_research_audit:test_feature_methods_have_one_return_shape_each.spy:134 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect.model:387 t/test_stage_b:common_voice:72,73 t/test_stage_b:test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers:325 t/test_stage_b:test_declared_split_conflicts_are_reported_by_the_audit:340,341 t/test_stage_b:test_research_journal_records_what_speaker_means:388 t/test_stage_b:test_speaker_unit_declarations_and_weakest_alias:356 t/test_stage_b_fixes:_corpus:57 t/test_stage_b_fixes:_speech_corpus:382,383 t/test_stage_b_fixes:built:184,185,186,192 t/test_stage_c2:_refuse_measuring.fail:399 t/test_stage_c2:test_absent_requires_every_frame_measurable_and_nothing_flagged:362 t/test_stage_c2:test_cross_resolution_relations_compare_the_same_physical_times:280 t/test_stage_c2:test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future:566 t/test_stage_c3:_stat_table:243,244 t/test_stage_c3:test_bias_correction_removes_the_null_effect_of_many_small_recordings:212,213 t/test_stage_c3:test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect:451 t/test_stage_c3:test_duration_confound_is_adjusted_and_flagged.generate:143,144,145,146 t/test_stage_c3:test_effect_interval_covers_the_true_within_recording_share:191,192,193,198 t/test_stage_c3:test_heavy_tails_and_heteroscedastic_recordings_are_calibrated.generate:167,168,169 t/test_stage_c3:test_session_dependence_needs_the_session_as_cluster.generate:122,123,124,125 t/test_stage_c3:test_unbalanced_groups_ordered_in_time_are_calibrated.generate:101,102,103,104 t/test_stage_c5:_evidence:181 t/test_stage_c_context:_corpus:227,228,230,244,247 t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:178,179 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:159 t/test_stage_d:test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared:86 t/test_stage_d:test_signal_level_events_recover_speaker_scaled_components:392 t/test_stage_d2:_presence_set:226,227 t/test_stage_d3:_harmonic_field:349,350 t/test_stage_d3:test_harmonic_structure_is_found_without_imposing_periodicity:267,268 t/test_stage_d4:_harmonic_series_field:505,508,511,522,523 t/test_stage_d4:test_coverage_by_duration_reports_the_physically_unmeasurable_share:690,691 t/test_stage_d4:test_gls_slope_standard_errors_are_calibrated_on_the_real_chain:74,75 t/test_stage_d4:test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain:46,47 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks.memory_limited:155 t/test_validation:_strict_rows:199,201`
- `append_reports` — `p/research:discover:1302 t/test_optimizer_audit:test_reports_are_appended_during_the_run:243,245`
- `apply` — `b/optimizer_benchmark:features:71 p/doctor:_joint:200 p/jointbench:score:98 p/recognize:RecognizerModel.score_inputs:394 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:91,93 t/test_end_to_end:test_joint_cuda_matches_cpu_on_a_small_float64_fit:133,134`
- `array_module` — `p/features:FeatureExtractor.inputs:195`
- `arrays` — `t/test_stage_c5:test_local_measurements_do_not_depend_on_other_resolutions:222`
- `asarray` — `b/decision_audit:audit:82 b/objective_audit:gradients:25 b/optimizer_benchmark:make:62,64 p/ast:evaluate:489 p/ast:evaluate.walk:524 p/ast:infer.inspect:316 p/ast:value_and_grad:584 p/audio_fingerprint:FingerprintSet.build:93 p/audio_fingerprint:fingerprint:48 p/augment:_validate_recipe:203 p/benchcorpus:_amplitude:84 p/cancellation:discover:228 p/cancellation:median_se:142,149 p/causal:StreamAnalyzer.push:1046 p/causal:_PairMoments.update:122 p/causal:_ResolutionState._complete:691 p/causal:_ResolutionState._emit_points:731 p/causal:_ResolutionState._envelope_crossing:596 p/causal:_ResolutionState._inflection:562 p/causal:_ResolutionState.ingest:306,313,341 p/causal:_track_dict:956,957,958,959,960,961,962,963,964,965,966,967,970,971,972,973,974,975,976,977,978 p/causal:_walk:1185 p/context:ContextTable.rows:499 p/context:ContextTable.save:504,505,506,507 p/context:MeasureCache.put:466,467,468 p/context:_cluster_field:1043,1048 p/context:_mono:172 p/context:context_dependence:1087,1089,1090,1092,1102,1109,1127,1141 p/context:measure_context:614,615 p/context:neighbour_effect:865,866,867,868,884,911,963 p/context:pcm_identity:185 p/contrasts:analyze_contrasts:166 p/contrasts:verify_cover:513 p/corpus_links:_detect_columns:340,343 p/corpus_links:recover_corpus_links:628,629 p/coverage:coverage_tables:87,89 p/crossres:LobeResidual.__init__:180 p/crossres:LobeResidual.add_frame:216,225,229 p/crossres:LongFrame.__init__:300,303,305,306,319,320,322 p/crossres:LongFrame._interval_stationary:374,375 p/crossres:LongFrame.single:327 p/crossres:LongFrame.stationary:333 p/crossres:_residual_status:520 p/crossres:line_fit:155,159,160 p/crossres:sinusoid_frame:143,144,145 p/crossres:stationary_lines:416 p/dataset:pcm_from_full_scale:361 p/dataset:pcm_full_scale:351 p/dataset_audit:_quality:71 p/dataset_audit:_quantiles:105 p/dataset_audit:_robust_outliers:113 p/decompose:Design.__post_init__:67,68,69 p/decompose:decompose:371,372,373 p/distill:DistillationResult.__post_init__:67 p/distill:DistillationResult.from_dict:150,151 p/distill:DistillationResult.predict_logits:91,92 p/distill:_fidelity:168 p/distill:_scores:21 p/distill:_weights:32 p/distill:distill_teacher:346 p/doctor:_relative:58 p/doctor:_specimens:183 p/end_to_end:JointTransform.apply:417,418 p/end_to_end:_Engine.__init__:1187,1218,1269,1270,1296,1326 p/end_to_end:_Engine.__init__.encode:1228 p/end_to_end:_Engine._evaluate_features:1440 p/end_to_end:_Engine._tensors:1353 p/end_to_end:_Engine.batch_objective:1590 p/end_to_end:_Engine.chunks:1558,1563 p/end_to_end:_Engine.fetch_inputs:1385 p/end_to_end:_Member._new:1082 p/end_to_end:_RowStore.__init__:791 p/end_to_end:_RowStore._to_tensor:815 p/end_to_end:_RowStore.fetch:840 p/end_to_end:_TorchArray.asarray:243 p/end_to_end:_convex_decision:3029 p/end_to_end:_coverage:2572 p/end_to_end:_cubic_sample:360 p/end_to_end:_data_identity:1154 p/end_to_end:_gradient_checks:1834 p/end_to_end:_host:945 p/end_to_end:_initialize_member:2255 p/end_to_end:_invariance:2016 p/end_to_end:_linear_sample:337 p/end_to_end:_prepare:2207 p/end_to_end:_record_batches:962,972,989,993,995 p/end_to_end:_representation:2027 p/end_to_end:_select_rows:618 p/end_to_end:_stats:303,304 p/end_to_end:_torch_evaluate.evaluate:484 p/end_to_end:representation_report:1927,1928,1934,1935,1949,1968 p/end_to_end:tapered_pcm_frames:453,456 p/events:_bands:454,457 p/events:_clusters:421,424,425,426,435 p/events:_components:309,313,325,326,327,328,330,374 p/events:_directions:257 p/events:_doubtful:1537 p/events:_independent:243 p/events:_pack:1943 p/events:_sd_points:286 p/events:_trajectory_table:1574 p/events:_window_shape:1092 p/events:entry_dynamics:1584 p/events:measure_events:547,550 p/events:segment_events:514,519,522,528,534 p/events:segment_features:1641,1745,1755,1763 p/export:_fixed:630 p/features:FeatureExtractor._device_audio:211,216 p/features:FeatureExtractor._inputs:241,254 p/features:FeatureExtractor.inputs:199,202 p/features:FeatureExtractor.inputs_with_validity:188 p/features:FeatureExtractor.validity:162 p/features:history_valid:127 p/fourier:SpectralEngine._indices:698 p/fourier:SpectralEngine._upload_metadata:806,807 p/fourier:SpectralEngine.to_device:742,749,753 p/fourier:SpectralTensor._property:400,419 p/fourier:_calibrated_decision:164 p/fourier:_samples_2d:201 p/fourier:reconstruction_metrics:1009,1010,1016 p/grammar:Columns.put:737 p/grammar:_check_coefficients.same:812 p/grammar:_evaluate_chain:494,495,498,506 p/grammar:_exact_zero:839 p/grammar:_se_column:953,955 p/grammar:column_states:752,754 p/grammar:evaluate:977,1064,1069,1070 p/grammar:input_correlation.freq:927 p/grammar:relation_states:768 p/grammar:stability:1184,1195,1199,1243 p/hardware:FFTBackend._forward_gpu:392 p/hardware:benchmark:485 p/harmonics:_median:573 p/harmonics:_segment_subintervals:650 p/harmonics:aperiodic_recurrence:1031 p/harmonics:co_evolution:1087,1096,1099,1105 p/harmonics:harmonic_analysis:218,250,266,278,295 p/harmonics:periodicity_subintervals:765,775,788,797,899,903 p/harmonics:subinterval_table:552,553,569 p/inference:lambda_audit:377 p/inference:paired_unit_bootstrap:133 p/invariance:_loso_accuracy:46 p/invariance:_matrix:35 p/invariance:invariance_report:105,106,108,109,132,133,152,153 p/jointbench:score:101,120 p/measure_audit:_stats:37 p/measure_audit:case_curvature:158 p/measure_audit:case_phase:349 p/measure_audit:case_streaming:534 p/measure_run:measure_dataset:291 p/measure_run:regenerate:123 p/measurement:Analysis.common_anchors:998 p/measurement:Resolution.__init__:597,609,612,613,615 p/measurement:Resolution.window_energy:691 p/measurement:analyze_interior:1054 p/measurement:cosine_window_response:484 p/measurement:frame_reduce:224,225 p/measurement:reconstruction_error:1067 p/measurement:sample_statistics:206 p/measurement:window_response:504,505 p/negatives:_write_audio:328,333,339 p/optimize:AlignmentLaw.compensate:700,717 p/optimize:AlignmentLaw.coordinates:688 p/optimize:AlignmentLaw.transform:737 p/optimize:_axis:637 p/optimize:_group_contrasts:370,374,391 p/optimize:_marginals:625 p/optimize:_matrix:174 p/optimize:_targets:346 p/optimize:_weighted_samples:353,357 p/optimize:finite_difference:42 p/optimize:fit_alignment:835 p/optimize:fit_alignment.fit_reference:819 p/optimize:fit_formula_parameters:1045 p/optimize:fit_model:612 p/optimize:optimize_coefficients:70,75 p/optimize:optimize_coefficients.evaluate:115 p/pipeline:StreamedRFFT.launch:236 p/profiles:ProfileStore.shared_and_specific:187,196 p/profiles:RobustProfile.summary:85,100 p/profiles:_modes:49 p/profiles:recurrent_frequencies:245 p/protocol:select_valid:93,94 p/rare:LabelUnits.__init__:99,100 p/rare:as_states:121,122 p/rare:bh:81 p/rare:contrast:138,161 p/rare:label_presence:216,219,220,221 p/rare:select_candidates:238 p/rare:units_with_presence:193,196,197 p/recognize:DecisionRule.decide_codes:154,158 p/recognize:DecisionRule.predict_scores:121 p/recognize:RecognizerModel.pcm_input:308 p/recognize:RecognizerModel.predict_scores:358 p/recognize:StreamingRecognizer.push:525 p/research:Experiment._finish:558 p/research:Experiment.output:290 p/resolution_study:coverage_by_duration:243 p/simplify:fingerprint:178 p/simplify:verify_equivalence:205,206 p/speakers:_mono:191 p/stage_d:EventBuilder.add:309,310 p/stage_d:EventSet.__init__:150,151,152,153 p/stage_d:EventSet.from_dense:276 p/stage_d:EventSet.present_groups:216 p/stage_d:EventSet.save:234,235,236,241,242,243,245,246,247,248 p/stage_d:analyze:2514,2633 p/stage_d:cancellation:1801 p/stage_d:collect_events:423 p/stage_d:design_for:541,554,570,571,572 p/stage_d:eventset_digest:1998,2007 p/stage_d:label_deviations:858 p/stage_d:property_acoustics:1295 p/stage_d:recurrent_summary:805,806 p/surface_audit:family_temporal:197 p/surfaces:_is_clean_peak:411 p/surfaces:cross_resolution:700,719 p/surfaces:floor_energy:179,181 p/surfaces:interval_descriptors:843 p/surfaces:measure_interval:857,860 p/surfaces:surface_descriptors:444,453,516,538 p/surfaces:temporal_derivatives:353 p/tracking:FrameStore.values:682 p/tracking:Track.arrays:98,99,100,101,102,103 p/tracking:Track.clean_points:108,109 p/tracking:causal_fit_point:358,359 p/tracking:confirmed_mask:56,57 p/tracking:cross_resolution_evidence:1050,1057,1077 p/tracking:descriptors:487 p/tracking:evidence_mask:920 p/tracking:local_fit:307,308 p/tracking:local_valid:47 p/tracking:long_frames:977 p/tracking:region_summary:880,881 p/tracking:trajectory_fits:413,419 p/trajectory:_design:191 p/trajectory:_prepared:515,516,521 p/trajectory:bartlett:414,418 p/trajectory:component_dynamics:1023 p/trajectory:divided_second:492 p/trajectory:gls_fits:255 p/trajectory:interruptions:895 p/trajectory:mean_se:393 p/trajectory:measurable_segments:831,835 p/trajectory:noise_correlation:169 p/trajectory:phase_properties:942,943,944,948,952,959 p/trajectory:phase_steps:911,912 p/trajectory:piece_ids:453 p/trajectory:pieces:812,816 p/trajectory:relation_trajectory:1111 p/trajectory:shape_event_list:762 p/trajectory:shape_events:543 p/trajectory:stride_points:177,181 p/trajectory:window_correlation:464 p/uncertainty:_verdict_each:189 p/validation:_calibration_rows:656,658,660 p/validation:_count:125,128,137,147 p/validation:_select_target:494 p/validation:_summary_totals:207,208,209 p/validation:_threshold_array:111 p/validation:adjust_p_values:1177 p/validation:baseline_controls:763 p/validation:calibrate_decision:721,723 p/validation:calibrate_permutations.statistic:1261 p/validation:decision_diagnostics:1341,1360,1361,1367,1368 p/validation:decision_diagnostics.argmax:1379,1380 p/validation:decision_diagnostics.quantiles:1393 p/validation:evaluate:554,559,563,564 t/fake_cuda:DeviceArray.__array_ufunc__:210 t/fake_cuda:make:174 t/fake_cuda:make_device.asarray:257 t/fake_cuda:make_device.asnumpy:263 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:176 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms.examples:171 t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:14 t/test_end_to_end:specimens:45 t/test_export:test_aligned_causal_terms_survive_export:236 t/test_export:test_cli_stream_pcm16:253 t/test_export:test_history_unknown_and_ambiguity_have_distinct_statuses:260 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:357 t/test_export:test_stream_positions_causality_and_chunk_invariance:52 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:214 t/test_features:FeatureTests.test_activity_events_report_trailing_and_total_duration_separately:92 t/test_features:FeatureTests.test_validity_counts_real_samples_per_required_window:20 t/test_fusion:_reference_decide_status:11,12 t/test_gradient_audit:specimens:45 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity.row:194 t/test_hardware_remediation:test_device_copies_of_read_only_arrays_never_alias_and_never_warn:129,131 t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule.item:209,210 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:124 t/test_stage_c:test_measure_dataset_resume_and_regeneration:369 t/test_stage_c2:test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution:152 t/test_stage_c3:_stat_table:248 t/test_stage_c3:_track:285,286 t/test_stage_c3:test_confirmed_absence_and_partial_coverage:384,389 t/test_stage_c3:test_flagged_candidates_are_excluded_frames_not_zeros:397,409 t/test_stage_c3:test_track_count_change_needs_complete_evidence_on_both_sides:420 t/test_stage_c3:test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero:374 t/test_stage_c5:test_causal_engine_applies_the_offline_rule:248 t/test_stage_c_context:_table:314,315 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:288,294 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:100 t/test_stage_d:test_outlier_driven_relation_is_not_a_candidate:421 t/test_stage_d4:test_group_delay_of_a_stationary_component_is_near_zero_and_stored:282 t/test_stage_d4:test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain:43 t/test_stage_d5:_cols:136 t/test_validation:test_target_scope_still_tests_every_other_phoneme_and_background:246`
- `at` — `p/context:_cluster_sums:817 p/context:_demean:809 p/contrasts:_histograms:248 p/coverage:coverage_tables:113 p/decompose:_demean:114 p/features:FeatureExtractor._inputs:261 p/fourier:inverse_stft_blocks:488,489 p/optimize:_group_contrasts:388 p/optimize:_worst_pair:428,438,439 p/recognize:_StreamFourier.at:449 p/surfaces:surface_descriptors:543 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:127 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:193 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:149 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:139`
- `batch_objective` — `p/end_to_end:_update.accumulate:2856 t/test_end_to_end:_objective_and_gradient:310`
- `begin` — `p/stage_d:_chain_search:1104 p/stage_d:_lazy_search:1203 p/stage_d:_rare_path:1520`
- `best` — `p/cli:main:728 p/research:_selected:1341 p/research:calibrate:1521 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:215 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:245`
- `build_store` — `p/end_to_end:_set_precision:2279 p/end_to_end:_verify_gradients:1876,1894`
- `by_split` — `p/research:_records:99`
- `chunks` — `p/end_to_end:_convex_decision:3026 p/end_to_end:_finish:2984 p/end_to_end:_finish_evaluation:3141 p/end_to_end:_initialize_member:2240 p/end_to_end:_invariance:2014 p/end_to_end:_prepare_rest:2325 p/end_to_end:_representation:2037,2047 p/end_to_end:_update:2929 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:345 t/test_gradient_audit:test_verification_restores_every_coefficient_bit_for_bit:154`
- `clamp` — `p/end_to_end:_TorchArray.clip:262 p/end_to_end:_restart:2831 p/end_to_end:_update:2923`
- `clean_points` — `p/tracking:Tracker.step:253`
- `clear_cache` — `p/recognize:StreamingRecognizer.push:548,556 p/recognize:_StreamFourier.clear_cache:439`
- `clip` — `b/speakers_benchmark:build:33 p/augment:_render:436 p/benchcorpus:write_dataset:192 p/contrasts:_histograms:246 p/distill:_logits:44 p/end_to_end:_cubic_sample:358,361 p/end_to_end:_initialize_member:2269,2271 p/end_to_end:_linear_sample:336 p/end_to_end:_prepare_rest:2421 p/end_to_end:_probe_learning_rate:2488 p/fourier:SpectralEngine._compute_direct.build:919 p/harmonics:_bh:989 p/measure_audit:case_near_zero:319 p/measurement:Resolution._interference_d2:922,957,958 p/measurement:Resolution._peak_rows:843,877,883 p/optimize:AlignmentLaw.compensate:706 p/optimize:_random_pattern_fit:537 p/optimize:optimize_coefficients:80,136,142 p/surfaces:match_frames:654 p/surfaces:unresolved_coverage:637 p/tracking:_nearest:1121,1122 t/test_fusion:_reference_frames:173 t/test_stage_b:_pcm:24 t/test_stage_b_fixes:_pcm:20 t/test_stage_c5:_gated:39`
- `close` — `p/context:MeasureCache.close:448 p/end_to_end:SpillPool.close:938 p/end_to_end:SpillPool.result:926 p/events:EventCache.close:2084 p/events:GroupLedger.close:2032 p/measure_run:load_measurement:379 p/measure_run:measure_dataset:316 p/measure_run:stored_config:391 p/measure_run:stored_metadata:370 p/stage_d:RelationLedger.close:2345 p/stage_d:_rare_path:1580 p/state:Journal.close:89`
- `column` — `p/coverage:states_with_exclusion:61 p/harmonics:component_matrix:90,94 p/resolution_study:coverage_by_duration:226,227,233 p/stage_d:_LazyColumns.__missing__:1275 t/test_stage_d2:test_property_specific_to_a_single_rare_class_is_kept:235`
- `column_set` — `p/causal:_ResolutionState.finalize:460,461,462`
- `commit` — `p/measure_run:_check_meta:209 p/measure_run:measure_dataset:268,287,304 p/research:discover:1267,1292 t/test_optimizer_audit:test_reports_are_appended_during_the_run:242,244 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:186,187`
- `compensate` — `t/test_optimize:test_alignment_changes_coordinates_without_rewriting_spectrum:90`
- `components` — `p/dataset:_assign_splits:649,660,665`
- `concatenate` — `p/ast:_apply:383,387,458 p/audio_fingerprint:FingerprintSet.build:94,95,96 p/causal:CausalEngine.ingest:866 p/causal:StreamAnalyzer.push:1047 p/causal:assemble:936 p/context:measure_context:591,592,593 p/context:neighbour_effect:916,927 p/contrasts:_auc:234 p/contrasts:exclusivity:363 p/crossres:_residual_status:532 p/decompose:Projector.__init__.plain:179 p/decompose:Projector.__init__.stack:173 p/decompose:decompose:403 p/end_to_end:SpillPool.result:923 p/end_to_end:_Engine.batch_objective:1605 p/end_to_end:_axis_warp:329 p/end_to_end:_convex_decision:3026 p/end_to_end:_initialize_member:2240 p/end_to_end:_invariance:2014 p/end_to_end:_record_batches:993 p/end_to_end:_representation:2041,2045,2047,2051,2053 p/end_to_end:_torch_model_features:500 p/end_to_end:_update:2929 p/events:_components:379 p/events:_group_check:1271 p/experiments:extract_student.inputs_and_scores:167 p/features:FeatureExtractor._inputs:268 p/fourier:FFTRecord.full_spectrum:262 p/fourier:SpectralEngine._compute_incremental:876 p/fourier:SpectralTensor._property:435 p/hardware:FFTBackend.rfft:410 p/harmonics:_ratios:111 p/inference:lambda_audit:417 p/inference:paired_unit_bootstrap:189 p/invariance:_matrix:38 p/jointbench:build:88,89 p/measure_audit:case_crossing:244 p/measure_audit:case_harmonics:458,459 p/measure_audit:case_surfaces:601 p/measure_run:compact:105,106 p/measurement:Peaks.concatenate:572 p/measurement:Resolution.__init__:635 p/optimize:_matrix:188 p/optimize:classifier_objective.evaluate:523 p/optimize:fit_formula_parameters.value_at:1116 p/optimize:fit_model:592 p/rare:contrast:166,167 p/recognize:DecisionRule.predict_scores:127 p/recognize:StreamingRecognizer.push:539 p/research:Experiment._fit:311 p/research:Experiment._inputs_audio:263 p/research:Experiment.evaluate_group:686,687 p/research:Experiment.fit_parameters:377 p/research:Experiment.invariance:745 p/research:Experiment.predict.score:809 p/resolution_study:coverage_by_duration:241,242 p/simplify:fingerprint:185 p/speakers:best_alignment:239 p/stage_d:EventBuilder.finish:319 p/stage_d:EventSet.save:233,243 p/surface_audit:family_temporal:208 p/surfaces:interval_descriptors:842 p/surfaces:surface_descriptors:525,550,592 p/trajectory:piece_ids:456 p/validation:_calibration_rows:677 t/test_end_to_end:test_all_rows_are_visited_with_record_preserving_batches:162,169 t/test_fourier:FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles:125 t/test_fourier:FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap:137 t/test_incremental:test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers:125 t/test_incremental:test_uniform_runs_partition_sorted_positions:101 t/test_invariance:_corpus:19 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:189 t/test_stage_b:test_own_recordings_chunking_resampling_and_incremental_update:284 t/test_stage_c2:_variants:69 t/test_stage_c2:test_track_slope_is_not_fitted_across_an_interruption:255 t/test_stage_c3:_user_design:39 t/test_stage_c3:test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect:452 t/test_stage_c3:test_duration_confound_is_adjusted_and_flagged.generate:147,148 t/test_stage_c3:test_effect_interval_covers_the_true_within_recording_share:194 t/test_stage_c3:test_heavy_tails_and_heteroscedastic_recordings_are_calibrated.generate:170 t/test_stage_c3:test_session_dependence_needs_the_session_as_cluster.generate:126,127 t/test_stage_c3:test_unbalanced_groups_ordered_in_time_are_calibrated.generate:105,106 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:306 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:270 t/test_stage_c5b:_points:29,30,31 t/test_stage_c_context:_corpus:231 t/test_stage_c_context:test_closed_form_window_response_equals_direct_sum:80 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:294`
- `connect` — `p/context:MeasureCache.__init__:433 p/dataset:_assign_splits:631,632,634,635,637 p/events:EventCache.__init__:2062 p/events:GroupLedger.__init__:1970 p/measure_run:_connect:158 p/measure_run:load_measurement:375 p/measure_run:stored_config:387 p/measure_run:stored_metadata:366 p/stage_d:RelationLedger.__init__:2176 p/state:Journal.__init__:69 t/test_stage_c:test_measure_dataset_resume_and_regeneration:383 t/test_stage_c_fixes:test_partition_integrity_flags_stored_leaks:334 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:284,292 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:260,270`
- `context` — `p/features:FeatureExtractor.inputs:203`
- `count` — `p/events:parse_feature:583 p/tracking:describe:1161 t/test_optimizer_audit:test_reports_are_appended_during_the_run:247 t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:163,164`
- `dataset_options` — `p/cli:main:742 p/experiments:extract_student:133 p/experiments:nested:79 p/research:calibrate:1455 p/research:discover:1138 p/research:independent_test:1377`
- `decide_codes` — `b/decision_audit:predictions:45,46 p/research:prediction:82,83 t/test_fusion:test_fused_decision_kernel_equals_the_row_rule:77 t/test_fusion:test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes:86,88,90`
- `decide_status` — `t/test_export:test_compiled_scores_equal_python:124 t/test_fusion:test_fused_decision_kernel_equals_the_row_rule:76 t/test_fusion:test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes:84`
- `describe` — `t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:142,147`
- `diagonal` — `p/ast:_apply:402 p/end_to_end:_TorchArray.diagonal:281 p/tracking:causal_fit_point:371 p/tracking:local_fit:337 p/trajectory:step_sd:483 t/test_symbolic:test_matrix_spectral_operations_and_temporal_relations:179`
- `domain_inputs` — `p/experiments:nested:86 p/research:discover:1152`
- `drain` — `p/hardware:_RoundRobin.drain:433`
- `einsum` — `p/ast:_apply:450 p/context:neighbour_effect:954,977,978,1001,1007,1008,1010 p/context:neighbour_effect.robust:944,945 p/context:neighbour_effect.wald:951 p/distill:_fit_sparse:207 p/end_to_end:_TorchArray.einsum:275 p/events:_worst_sd:730 p/measurement:Resolution._interference_d2:968 p/optimize:fit_formula_parameters.objective_on_logits:1074,1087 p/optimize:fit_formula_parameters.value_at:1121 p/tracking:local_fit:326,327,333,334 p/trajectory:_jackknife:227 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:30`
- `empty` — `p/ast:value_and_grad:626 p/context:neighbour_effect:973 p/distill:_fit_sparse:205,209 p/distill:distill_teacher:298 p/doctor:_bandwidth:122,123,124 p/end_to_end:_RowStore._to_tensor:822 p/end_to_end:_RowStore.fetch:859 p/events:_components:376 p/features:FeatureExtractor._inputs:265 p/fourier:SpectralEngine._at:779 p/fourier:gather_frames:129 p/incremental:_block_spectra:188 p/incremental:apply_kernel:133 p/incremental:incremental_run:216,244 p/measurement:window_response:506 p/optimize:AlignmentLaw.transform:756 p/optimize:_group_contrasts:369 p/pipeline:StreamedRFFT.launch:255 p/recognize:StreamingRecognizer.__init__:492 p/recognize:StreamingRecognizer.push:573 p/research:Experiment.evaluate_group:651 p/research:Experiment.predict.score:799 p/research:calibrate.fit_predict:1503 p/stage_d:EventBuilder.finish:316 p/stage_d_audit:synthetic_design:41 p/surfaces:surface_descriptors:592 p/validation:_calibration_rows:676 p/validation:_count:123 p/validation:_summary_totals:225 t/fake_cuda:make.empty:137 t/fake_cuda:make.rfft:145 t/test_export:test_compiled_scores_equal_python:103,110 t/test_export:test_fixed_point_certification_and_integer_evaluation:147 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:364 t/test_export:test_native_projection_of_multiple_scalar_terms:336,346 t/test_fusion:test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes:84 t/test_stage_c3:_ar1:28 t/test_stage_d:_design:35,36`
- `evaluate` — `p/end_to_end:_convex_decision:3047 p/end_to_end:_finish_evaluation:3136 p/end_to_end:_prepare_rest:2412,2422 p/end_to_end:_probe_learning_rate.trial:2505 p/end_to_end:_train:2679,2732,2740 t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective.shifted:373 t/test_end_to_end:test_monitor_evaluation_is_exact_for_any_chunk_size:404,406`
- `evaluated` — `p/stage_d:_rare_path:1516 p/stage_d:_rare_relations:1337`
- `features` — `b/objective_audit:gradients:32 p/end_to_end:_gradient_checks.objective:1768 p/end_to_end:_precision_probe:2297,2299 p/end_to_end:_prepare_rest:2342,2363 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:346 t/test_gradient_audit:test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes:117 t/test_research_audit:_break_joint_gradient_checks.broken:305 t/test_research_audit:test_feature_methods_have_one_return_shape_each.spy:131`
- `features_with_pcm` — `p/end_to_end:_gradient_checks:1773 t/test_research_audit:test_feature_methods_have_one_return_shape_each.spy:132`
- `features_with_spectra` — `p/end_to_end:_representation:2038 t/test_research_audit:test_feature_methods_have_one_return_shape_each.spy:133`
- `fetch` — `p/end_to_end:_Engine._fetch_inputs:1406,1412 p/end_to_end:_gradient_checks:1835 p/end_to_end:_prepare:2201,2203`
- `fetch_inputs` — `p/end_to_end:_representation:2044`
- `finalize` — `p/causal:CausalEngine.advance:878 p/pipeline:ThreadOverlap._pool:142`
- `finish` — `p/fourier:SpectralEngine._compute_direct.finish:955 p/hardware:_RoundRobin.finish:429 p/stage_d:_chain_search:1166 p/stage_d:_lazy_search:1246 p/stage_d:_rare_path:1540 p/stage_d:collect_events:446`
- `floor` — `p/cancellation:median_se:154 p/end_to_end:_cubic_sample:358 p/end_to_end:_linear_sample:336 p/events:_long_window_prediction:1117 p/harmonics:aperiodic_recurrence:1003 p/resolution_study:n_eff_span:60`
- `frontier` — `p/stage_d:_chain_search:1088`
- `get` — `b/decision_audit:audit:100 b/decision_audit:audit.brief:94 b/objective_audit:gradients:34 b/optimizer_benchmark:run:109,110 p/ast:Node.from_dict:73,78 p/ast:_apply:380 p/ast:evaluate.walk:515 p/ast:evaluate_many:797 p/ast:operation_spec:194 p/ast:value_and_grad.walk:598 p/audio_fingerprint:FingerprintIndex.matches:157,163 p/augment:_Partners.select:245 p/augment:_expansions:172 p/augment:plan_augmentations:302 p/cancellation:_shares:161,163 p/cancellation:cancelled_inputs:76 p/cancellation:confirm:366,369,376,378,379,380,381,382,384,385,386,387,394,406,411,429,451,458 p/cancellation:discover:242 p/cancellation:evaluate:61,63,66,68 p/cancellation:reliability_split:492,493,494,495,496,497,498,499,500,501,502,503,504,505 p/cancellation:select:309,311,314,317,320 p/cancellation:testable_on_held_out:296,297 p/causal:_PairMoments._slot:100 p/causal:_PairMoments.confirm:161 p/causal:_PairMoments.release:185 p/causal:_ResolutionState._add_point:491 p/causal:_ResolutionState._complete:695,699 p/causal:_ResolutionState._cross_evidence:430 p/causal:_ResolutionState._emit_relation:708 p/causal:assemble:935 p/cli:main:641,714,715,716,717,718,726,727,729,734,736,737,739,740,741,744,745,775,776,802,804,889,891,893,895,899,917 p/config:ResearchConfig.from_saved:148,155,156,158 p/context:ContextTable.rows:500 p/context:_cluster_field:1030,1033,1040 p/context:context_dependence:1090,1092,1132,1140,1173 p/context:context_dependence.centre:1097,1098 p/context:context_dependence.summarise:1148,1151 p/context:load_context:281,284,292,298,299,327,346 p/context:load_context.exclude:276 p/context:measure_context:605,611,612 p/context:verify_provenance:649,657,660,662,667,672,675,678,682,694,704 p/contrasts:analyze_contrasts:172 p/contrasts:exclusivity:355,371,372 p/contrasts:paths:600,601,602,606,607,608,609,610,612,613,614,622,623,624,629,630,631,632,633,634,635,636,637,639,640,641,646,652,662,664,665 p/contrasts:paths.acoustic_of:593,594,595,596,597 p/contrasts:paths.phase_class:590 p/contrasts:verify_cover:497,509,510,517,518,530 p/corpus_links:_detect_columns:302,315,333 p/corpus_links:_detect_columns.fraction:283 p/corpus_links:_detect_columns.segment_of:292 p/corpus_links:_time_unit:660,670 p/corpus_links:recover_corpus_links:369,370,413,429,431,458,482,493,499,501,507,524,558,567,569,570,578,579,586,589,592,595,602,607,612,614,623,626,632,636 p/corpus_links:recover_corpus_links.grid_tier:394 p/coverage:selection_effects:154 p/coverage:window_s:54 p/dataset:Record.language:143 p/dataset:_background:261,262 p/dataset:_declared_origin:277,278,279,281,283 p/dataset:_declared_unit:267 p/dataset:_label_map:219 p/dataset:_metadata_issue:478,480 p/dataset:_origin:302 p/dataset:_provider:229,230 p/dataset:_read_root:562,568,570,573,574,577,589,592,598,599,600,605 p/dataset:_source_key:460,462,466 p/dataset:normalize_split:312 p/dataset:split_labels:531 p/dataset_audit:_conditions:334,336 p/dataset_audit:_load_previous:143,144 p/dataset_audit:_negatives:345,346,357 p/dataset_audit:_previous_markdown:505 p/dataset_audit:_previous_use:413,416,420,442,446,452,459 p/dataset_audit:_source_refs:154 p/dataset_audit:audit_dataset:237 p/decompose:_inverse:97 p/decompose:_shares:269,303 p/decompose:classify:449,452,453,455,456,457,459,463,464,465 p/decompose:decompose:379,413,416,417,420,436 p/distill:DistillationResult.from_dict:147,155,157,159 p/doctor:_fft_pipeline:330,331,334,335 p/doctor:_joint_parity:217 p/doctor:_joint_profile:225,226,227 p/doctor:_research_end_to_end:289,290,294 p/doctor:_row_store:163 p/doctor:run:499 p/end_to_end:JointTransform.apply:419 p/end_to_end:JointTransform.from_dict:427,434 p/end_to_end:_Engine.__init__:1326 p/end_to_end:_Engine.batch_objective:1623 p/end_to_end:_Engine.fetch_inputs:1387,1389,1392,1398 p/end_to_end:_Engine.total:1547 p/end_to_end:_RowStore.fetch:854 p/end_to_end:_TorchArray.__getattr__:291 p/end_to_end:_accumulate_average:2804 p/end_to_end:_apply_hardware_profile:593 p/end_to_end:_convergence:3062,3065,3073,3091 p/end_to_end:_coverage:2566 p/end_to_end:_data_identity:1154 p/end_to_end:_finish_evaluation:3109,3118,3126,3160,3167,3168,3190 p/end_to_end:_gradient_checks:1779 p/end_to_end:_host:945 p/end_to_end:_initialize_member:2272 p/end_to_end:_payload:2959,2960,2961,2962,2963 p/end_to_end:_train:2627,2636,2637,2638,2639,2642,2643,2735,2771 p/end_to_end:_update:2905,2942 p/end_to_end:fit_joint_many:2125,2126,2127,2135,2143,2145 p/end_to_end:pair_changes:1982 p/enumerate:FormulaSpace.__init__:117,123,130,131 p/events:_edge_bounds:1615,1616 p/events:_match:1404,1405,1447 p/events:_trajectory_table:1574 p/events:entry_dynamics:1586,1587,1592 p/events:entry_window:1082 p/events:feature_units:1893,1895,1897,1902,1905 p/events:implied_absent:1860 p/events:pair_relations:660,661 p/events:relation_trajectories:1030 p/events:segment_features:1639,1640,1644,1645,1648,1745,1768,1772,1778,1779 p/events:segment_features.verification:1790 p/experiments:ablate:30,31 p/experiments:extract_student:131,132,140 p/experiments:nested:77,78,112 p/export:_affine:601 p/export:export_model:840,842,843 p/failures:software_error_report:67,68,69 p/features:FeatureExtractor._inputs:252,291 p/features:FeatureExtractor._inputs.select:275 p/features:FeatureSpec.ancestor_count:75 p/fourier:SpectralEngine._at:771 p/fourier:WindowSpec.__post_init__:73 p/grammar:ChainSpace.size:441 p/grammar:_check_coefficients:816,818 p/grammar:_members:583 p/grammar:acoustic_class:1259 p/grammar:chain_events:380,390 p/grammar:coefficient_arguments:792,793,794,795,796 p/grammar:column_states:750 p/grammar:evaluate:983,985,1018,1056 p/grammar:extreme_audit:1290 p/grammar:generate:176,187,193,199,212,227,229,231,236,240,242,245,247,250,293 p/grammar:input_correlation.freq:924 p/grammar:lazy_coverage:659,664 p/grammar:lazy_families.within.stream:636 p/grammar:scale_of:124 p/grammar:se_name:139 p/grammar:stability:1181,1182,1195,1198,1213,1214,1242 p/hardware:_gpu_details:172,175,176,182,191,193 p/hardware:benchmark:503 p/hardware:cuda_profile:79,99 p/hardware:toolkit_supports:40 p/harmonics:_measurable:683 p/harmonics:harmonic_analysis:348,349,355,381 p/harmonics:periodicity_coevolution:957 p/harmonics:periodicity_subintervals:868,910,929,930,931,932 p/harmonics:subinterval_table:566,567,568 p/inference:_point:59,60,62 p/inference:lambda_audit:471,474 p/inference:paired_unit_bootstrap:274 p/inference:paired_unit_bootstrap.replicate:175 p/inference:reduction_type:313,314 p/inference:variance_profile:71,72,81,96,97,101,102,103 p/invariance:_loso_accuracy:45 p/jointbench:run:231,232 p/jointbench:score:142 p/measure_audit:_max:650,652 p/measure_audit:checks:723 p/measure_run:_check_meta:203 p/measure_run:compact:105 p/measure_run:measure_dataset:263,277 p/measure_run:partition_integrity:351,352,353 p/measure_run:summary_of:220,225 p/negatives:_assign_roles:298 p/negatives:_check_update:479,484,502,508,509,513,517,518 p/negatives:_esc50:129,137,138,139 p/negatives:_folder:245,246,253,256,257,258 p/negatives:_fsd50k:172,173,184,185,189,190 p/negatives:_musan:229 p/negatives:import_negatives:414,458 p/optimize:AlignmentLaw.transform:740 p/optimize:FormulaModel.from_dict:332 p/phase_audit:_compare:266 p/phase_audit:_phase_values:174 p/phase_audit:compensation:445,449,450,452,453,456,459 p/phase_audit:phase_profiles:400,401,402,403,404,405,406,407,408,413,414,415,416,417,418,419,420 p/phase_audit:phase_rank:435 p/phase_audit:phase_sensitivity:313,319,321,322,324,326,328,331,333,341,343 p/pipeline:module:41 p/pipeline:StreamedRFFT.launch:243,267,268,270 p/pipeline:async_download:186,188,196 p/profiles:ProfileStore.add:139 p/profiles:ProfileStore.coverage_matrix:175,177 p/profiles:ProfileStore.merge:145 p/profiles:ProfileStore.shared_and_specific:184,186,193,201 p/profiles:ProfileStore.unit_profile:159 p/profiles:RobustProfile.merge:72 p/profiles:RobustProfile.summary:80,82 p/profiles:RobustProfile.update:63 p/profiles:recurrent_frequencies:246 p/provenance:reached:101 p/recognize:DecisionRule.from_dict:100,101,102,103,104,105 p/recognize:RecognizerModel.__post_init__:258 p/recognize:RecognizerModel.from_dict:283,290,291,292 p/recognize:_StreamFourier.at:446 p/research:Experiment.__init__:156,163,164,165 p/research:Experiment._convex_iterations:388 p/research:Experiment._evaluate_joint_group:757,778 p/research:Experiment._finish:588 p/research:Experiment._gated:749,750 p/research:Experiment._joint_models:438 p/research:Experiment.controls:536 p/research:Experiment.evaluate_group:680 p/research:_classification:868,870,872,873,874,875,880 p/research:_development_matches:1350 p/research:_emit_progress:973,974,975,976 p/research:_formula_progress:926,927,928,929,930,931,933,934,935,936,938,939,940,941,943,944,945,946,947,948,949,950,951,952,953,954,955,956,957,958 p/research:_inherit:992,993,1003,1004,1005 p/research:_inherit.converted:1029 p/research:_optimization_status:831,832,833,836 p/research:_overlap.collect:1359,1361 p/research:_replay:1065 p/research:_replay_selected:1046,1050,1051,1052,1054 p/research:_weakest_pair:851,852,853,854 p/research:calibrate:1454,1455,1480,1512 p/research:calibrate.statistic:1472 p/research:discover:1136,1137,1186,1187,1288,1293,1295 p/research:independent_test:1370,1375,1377,1390,1400,1407,1418,1419,1427,1428,1430,1434,1435 p/resolution_study:_run_comparison:200 p/resolution_study:empirical_coverage:161,181 p/speakers:_corpus_markdown:662,664,665,666,667,668,669,670,671,672,673,674,675 p/speakers:_markdown:655 p/speakers:_match:434,435,436,448 p/speakers:_proposed_details:560,561,578,580,582,587 p/speakers:_report:504,505,515 p/speakers:link_speakers:326,335,336,338,355,357,378,403,404,405,406,407 p/speakers:read_common_voice:150,151,153,160 p/stage_d:Checkpoint.__init__:2085 p/stage_d:Checkpoint.code:2101 p/stage_d:Checkpoint.load:2115,2116 p/stage_d:Checkpoint.save:2133,2134 p/stage_d:EventBuilder.add:303 p/stage_d:EventSet.column:202 p/stage_d:RelationLedger.begin:2296,2297 p/stage_d:RelationLedger.history:2254 p/stage_d:RelationLedger.plan:2284,2286 p/stage_d:_LazyColumns.__init__:1265 p/stage_d:_chain_search:1094 p/stage_d:_chain_search.admit:1116,1120 p/stage_d:_columns:2359 p/stage_d:_decompose_chunk:616,621,623 p/stage_d:_feature_rows:2840,2841,2846,2847,2848,2849,2850,2851,2852,2853 p/stage_d:_feature_rows.share:2844 p/stage_d:_label_share:922 p/stage_d:_lazy_search:1206,1215,1222,1230,1233,1251,1252 p/stage_d:_parallel:690 p/stage_d:_priority:1016,1019 p/stage_d:_rare_coefficients:1315 p/stage_d:_rare_history:1422,1423,1425,1426,1427,1439,1440 p/stage_d:_rare_path:1551,1574,1586,1588,1589,1590,1591 p/stage_d:_rare_relations:1394,1395,1404,1406,1407,1411 p/stage_d:_rare_relations.score:1342,1349,1367,1368 p/stage_d:_slim:592,595,596,597 p/stage_d:analyze:2450,2461,2540,2561,2574,2575,2596,2606,2618,2622,2644,2693,2698,2704,2769,2772,2782,2786,2787,2789,2790,2798 p/stage_d:cancellation:1728,1755,1775,1815,1827,1828,1829,1830,1833,1859,1865,1869,1886,1891,1904,1911,1912 p/stage_d:decompose_features:744,745,757 p/stage_d:design_for:541,542,551,552,553,570,571,572,573,574,575,576,577 p/stage_d:eventset_provenance:480,488,497,510,531 p/stage_d:family_summary:927,942 p/stage_d:mode_comparison:904,907 p/stage_d:recurrent_summary:805,806 p/stage_d:selection_history:1615,1618,1626,1627,1628,1629,1630,1632 p/stage_d:unit_profiles:777,779,780,792 p/stage_d:write_report:2875,2879,2888,2890,2903,2907,2910,2913,2918,2919,2920,2923,2925,2939,2949,2950,2951,2954,2956,2957,2965,2984,2991,2992,3003,3004,3012,3013,3014,3015,3016,3017,3018,3019 p/stage_d_audit:d2_checks:296,303 p/stage_d_audit:d3_checks:454,455 p/stage_d_audit:run_audit:137,139 p/state:Journal.commit:143,149,151,153 p/state:Journal.release_software_errors:186 p/state:Journal.summary:248,270,271,275,277,278,281 p/state:Journal.write_reports:341,344,354 p/state:stats_delta:56 p/surface_audit:_get:48 p/surface_audit:_row:42 p/tracking:confirmed_mask:57 p/tracking:cross_resolution_evidence:1080 p/tracking:latency_report:1200 p/trajectory:_polynomial_degree:344 p/trajectory:_segment_summary:1004 p/trajectory:_stable_derivative:332,333 p/trajectory:derivatives:374 p/trajectory:indexed_segment_features:886,887 p/trajectory:shape_events:559 p/uncertainty:_summarise:220,221,228,231 p/uncertainty:perturbation_sensitivity:263,335,336 p/validation:_evidence_scope:1005 p/validation:_performance_checks:911,927,929 p/validation:_strict_checks:941,943,948,964,967,971,982 p/validation:calibrate_permutations:1251 p/validation:classify:1055,1057 p/validation:false_positive_count:894,897,898,899,903,905 t/fake_cuda:legacy_ndarray.get:127 t/fake_cuda:make:174 t/fake_cuda:make_device.asnumpy:262 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:350 t/test_optimizer_audit:test_no_restart_and_no_stop_before_the_epoch_gate:99 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:60,79,81,90,100,151,152 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:324 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:276 t/test_pipeline:test_replay_fits_new_unicode_inventory:170,171,172 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:242,243,244 t/test_research_audit:_counting_launches.evaluate_group:219 t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:236,242,244,254 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:189 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:404 t/test_stage_b:test_compressed_clips_are_decoded_at_their_native_rate_and_matched:180 t/test_stage_b:test_textual_evidence_links_segments_without_inventing_identities:102 t/test_stage_b_fixes:test_contradictory_evidence_inside_one_speaker_group:121 t/test_stage_c2:test_metadata_change_reuses_the_acoustics:416 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:489,496 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:543 t/test_stage_c_context:_corpus:246 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:288 t/test_stage_d:test_held_out_units_never_influence_discovery:251 t/test_stage_d:test_known_cancellation_relations_are_recovered_on_held_out_units:207 t/test_stage_d:test_orchestrator_end_to_end_on_synthetic_events:359 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:102,116 t/test_stage_d2:test_invariant_between_high_rank_components_is_found_without_a_rank_limit:56 t/test_stage_d2:test_invariant_between_very_distant_frequencies:64 t/test_stage_d2:test_no_demonstrable_invariant_gives_no_confirmed_relation:302 t/test_stage_d2:test_relation_distinctive_only_through_an_extreme_value_is_flagged:264 t/test_stage_d2:test_selection_never_looks_at_held_out_values:407 t/test_stage_d3:_blas_probe:397 t/test_stage_d3:test_every_family_keeps_a_floor_of_the_budget:312 t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:423,427 t/test_stage_d4:test_confirmed_speaker_full_flow_on_known_identities:785 t/test_stage_d4:test_propagated_standard_errors_are_never_anti_conservative_under_noise:612,613 t/test_stage_d5:test_grammar_inventory_lists_what_no_relation_uses:317,318`
- `group` — `p/corpus_links:parse_textgrid:97,98,99,100,101 p/coverage:window_s:55 p/grammar:chain_events:383,384,386 p/grammar:generate:210,211 p/grammar:inventory:331 p/grammar:se_name:144 p/harmonics:component_matrix:84 p/harmonics:harmonic_analysis:216,220 p/speakers:decode_clip:228 p/textmap:_relaxed:26`
- `history` — `p/stage_d:_rare_history:1431`
- `history_samples` — `t/test_export:test_compiled_scores_equal_python:108 t/test_export:test_stream_positions_causality_and_chunk_invariance:57`
- `history_valid` — `p/research:Experiment.predict:795 t/test_export:test_compiled_scores_equal_python:104`
- `hop` — `p/features:FeatureExtractor._inputs:237 p/features:alignment_axes:399`
- `imag` — `p/ast:_tangent:677,723,724 p/end_to_end:_stats:312`
- `ingest` — `p/causal:CausalEngine.ingest:869`
- `initialize` — `p/research:discover:1154 t/test_optimizer_audit:test_journal_refuses_another_algorithm_revision:228,232 t/test_optimizer_audit:test_reports_are_appended_during_the_run:239 t/test_research_audit:test_journal_accumulates_new_counters_and_keeps_maxima:185`
- `inputs` — `p/ast:Node.inputs:83 p/distill:DistillationResult.__post_init__:77 p/distill:DistillationResult.dependencies:86 p/distill:distill_teacher:334 p/end_to_end:_Engine.__init__:1181 p/end_to_end:_Member.__init__:1025 p/optimize:Evolution.propose:968 p/research:Experiment.evaluate_group:604,637,649,655 p/research:Experiment.model:322 p/research:Experiment.output:291`
- `istft` — `p/augment:_stretch:384 p/fourier:reconstruction_report:1060 p/measurement:reconstruction_error:1070`
- `key` — `p/cli:main:889 p/measure_audit:run_audit:641 p/measure_run:measure_dataset:285,301,333 p/stage_d:collect_events:440`
- `launch` — `p/fourier:SpectralEngine._compute_direct:960 p/hardware:_RoundRobin.launch:424`
- `linspace` — `p/augment:_render:423 p/benchcorpus:_envelopes:65 p/contrasts:_histograms:245 p/doctor:_cupy_checks.kernel_check:408,409 p/end_to_end:_TorchArray.linspace:250 p/end_to_end:_axis_warp:321 p/end_to_end:_stats:303,304 p/end_to_end:_thin:3008 p/optimize:fit_alignment:808 p/profiles:_modes:41 p/stage_d_audit:d3_checks:391 p/stage_d_audit:fixed_effect_field:338 p/surfaces:leakage_kernel:193 t/test_optimize:test_alignment_changes_coordinates_without_rewriting_spectrum:73,74 t/test_pipeline:test_gradient_and_recognizer_sizes_from_classes:187 t/test_stage_c:test_local_fit_derivatives:306 t/test_stage_d3:test_artificial_reductions_are_told_apart_from_a_true_removal:83`
- `load` — `p/audio_fingerprint:FingerprintSet.load:111 p/augment:generate_augmentations:317 p/augment:read_example:321 p/context:ContextTable.load:511 p/dataset_audit:_quality:70 p/end_to_end:_load_checkpoint:1693 p/events:_unpack:1948 p/measure_run:measure_dataset:290 p/measure_run:unpack:151 p/profiles:ProfileStore.load:216 p/research:Experiment._control_inputs:515 p/research:Experiment._load:181 p/stage_d:Checkpoint.load:2114 p/stage_d:EventSet.load:252 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:311 t/test_dataset:test_duration_and_pitch_perturbations_are_independent:207 t/test_dataset:test_synthetic_fixture_contains_expected_ratio_and_all_classes:197 t/test_dataset:test_variants_keep_sources_and_realize_known_perturbations:169,170,171,172,181,185 t/test_end_to_end:test_checkpoints_written_before_new_options_existed_still_resume:203 t/test_incremental:test_spectrum_command_accepts_the_incremental_algorithm:197 t/test_optimizer_audit:test_legacy_checkpoints_resume_only_under_their_own_schedule:156 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:114 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream.replace_one_sample:134 t/test_stage_c:test_measure_dataset_resume_and_regeneration:368 t/test_stage_c_fixes:test_causal_descriptors_regenerate_exactly:99`
- `logits` — `b/optimizer_benchmark:run:96 p/end_to_end:_Engine.terms:1470 p/end_to_end:_precision_probe:2297,2299 t/test_gradient_audit:test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes:118`
- `mask` — `p/research:Experiment._inputs_audio:255 p/research:Experiment.evaluate_group:649`
- `matches` — `p/dataset_audit:_previous_use:428`
- `matmul` — `p/ast:_apply:439 p/doctor:_matmul_throughput:101,107,114 p/end_to_end:_matmul:295`
- `maximum` — `b/optimizer_benchmark:run:103 p/ast:_apply:363 p/ast:_tangent:708 p/benchcorpus:_voice:96 p/causal:_PairMoments.update:140 p/context:neighbour_effect:921 p/contrasts:_common_pair_tests:477 p/contrasts:contrasts:103,108,109 p/crossres:tolerance:135 p/decompose:Projector.rss:220 p/distill:_fit_sparse:213 p/end_to_end:_TorchArray.maximum:278 p/end_to_end:_initialize_member:2245,2249 p/events:_clusters:425 p/events:_components:332 p/events:_sd_points:287 p/events:_window_shape:1094 p/features:FeatureExtractor._property:384,386 p/features:FeatureExtractor.validity:172 p/fourier:SpectralTensor._property:412,414,451 p/grammar:input_correlation:942 p/harmonics:co_evolution:1090 p/incremental:incremental_run:252,299 p/invariance:invariance_report:127 p/measure_audit:case_harmonics:451 p/measurement:Resolution._floors:713 p/measurement:Resolution._interference_d2:957 p/optimize:classifier_objective.evaluate:495 p/optimize:fit_formula_parameters.objective_on_logits:1068 p/profiles:recurrent_frequencies:261 p/simplify:verify_equivalence:217 p/speakers:best_alignment:240,242 p/surfaces:match_frames:655 p/surfaces:unresolved_coverage:638 p/tracking:FrameStore.append:657 p/tracking:causal_fit_point:371 p/tracking:local_fit:315,323,337 p/trajectory:divided_second:508,509 p/trajectory:gls_fits:287,288 p/trajectory:step_sd:484`
- `memory_samples` — `p/features:required_history:393 p/recognize:StreamingRecognizer._operation_budget:511`
- `merge` — `p/profiles:ProfileStore.label_profile:167 p/profiles:ProfileStore.merge:145 p/profiles:ProfileStore.unit_profile:160 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:281`
- `metadata` — `p/context:measure_context:594 p/stage_d:collect_events:427 p/stage_d:dataset_identity:346`
- `norm` — `b/objective_audit:gradients:50,52,53 p/ast:_apply:398 p/augment:_render:425 p/distill:_fit_sparse:230 p/distill:_normalize:194 p/fourier:reconstruction_metrics:1014,1015 p/optimize:optimize_coefficients:137,169 p/optimize:optimize_coefficients.record:126 p/speakers:best_alignment:235 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:22`
- `normalized` — `p/dataset_audit:_quality:71 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:311`
- `observe` — `p/research:discover:1288 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:107`
- `oldest_sample` — `p/features:FeatureExtractor._device_audio:217 p/features:history_valid:133`
- `overlap` — `t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:137`
- `pcm_input` — `p/cli:_stream:608,617`
- `peaks` — `p/causal:describe_causal:990 p/context:_measure_source:403 p/events:measure_events:554 p/events:segment_events:487 p/measure_audit:case_streaming:529 p/stage_d:_events_source:132 p/stage_d_audit:uncertainty_calibration:232 p/surfaces:interval_descriptors:801 p/surfaces:measure_interval:866 p/tracking:describe:1146 t/test_stage_c:test_flags_and_peaks:295,300 t/test_stage_c3:sine16:281 t/test_stage_c3:sine_16_64:358 t/test_stage_c5:_evidence:176 t/test_stage_c_context:test_new_cosine_windows_measure_a_tone:66 t/test_stage_c_context:test_resolutions_up_to_240_ms_and_very_short:55 t/test_stage_c_fixes:test_stationary_tone_is_not_nonstationary_in_causal_mode:80 t/test_stage_d2:test_per_point_uncertainty_calibration_is_conservative:317`
- `plan` — `p/stage_d:_chain_search:1102 p/stage_d:_lazy_search:1201 p/stage_d:_rare_path:1519`
- `power` — `p/ast:_tangent:714`
- `predict` — `p/tracking:Tracker.step:200,254 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:97`
- `predict_scores` — `b/decision_audit:predictions:37 p/jointbench:score:100 p/research:Experiment.evaluate_group:714 p/research:Experiment.predict.score:801 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:69 t/test_export:test_cli_stream_pcm16:253 t/test_export:test_compiled_scores_equal_python:113 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:311 t/test_export:test_round_trip:70 t/test_export:test_stream_positions_causality_and_chunk_invariance:51,55 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:213`
- `propose` — `p/research:discover:1223 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:105`
- `put` — `p/stage_d:analyze:2638,2702,2773`
- `rank` — `p/research:_inherit.converted:1018 p/research:_replay.structures:1092 p/research:discover:1226,1251`
- `ready` — `p/causal:CausalEngine.advance:877`
- `real` — `p/ast:_tangent:674,680,711,740 p/fourier:_calibrated_decision:163 p/incremental:_window_kernel:99 p/simplify:_algebraic_step:117 p/simplify:_exact_step:77,82 p/simplify:_nonnegative:58`
- `record` — `p/dataset_audit:_content_leakage:392 p/dataset_audit:_previous_use:427 p/doctor:_matmul_throughput:105,108 p/doctor:_torch_rfft:77,80 p/end_to_end:_RowStore.fetch:866 p/hardware:benchmark:490,492 p/pipeline:StreamedRFFT.launch:260 t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:179`
- `record_history` — `p/stage_d:_rare_history:1432`
- `rejection_summary` — `p/causal:assemble:951 p/tracking:describe:1167`
- `release_inconclusive` — `p/research:discover:1171`
- `release_software_errors` — `p/research:discover:1168`
- `restore` — `p/end_to_end:_convex_decision:3055 p/end_to_end:_finish:2983,2986 p/end_to_end:_finish_evaluation:3105,3107 p/end_to_end:_probe_learning_rate:2531 p/end_to_end:_probe_learning_rate.trial:2496 p/end_to_end:_restart:2818 p/end_to_end:_train:2630,2666,2684,2739,2744 p/end_to_end:_update:2916`
- `result` — `p/pipeline:Prefetcher.__iter__:78 p/pipeline:ThreadOverlap.drain:156 p/pipeline:ThreadOverlap.finish:150`
- `retained` — `p/causal:CausalEngine.retained:892`
- `rfft` — `b/optimizer_benchmark:make:55 p/audio_fingerprint:fingerprint:58 p/augment:_noise:350 p/benchcorpus:_voice:94 p/crossres:LobeResidual.add_frame:223 p/crossres:line_fit:160 p/crossres:residual_spectra:386 p/doctor:_cupy_checks.fft_check:397 p/doctor:_specimens:184 p/doctor:_torch_rfft:68,73,79,88 p/end_to_end:_Engine._fetch_inputs:1410 p/end_to_end:_gradient_checks.perturbed.patched:1845 p/end_to_end:_prepare:2202 p/fourier:forward_fft:269 p/hardware:FFTBackend.rfft:403 p/hardware:FFTBackend.rfft_resident:380,382 p/hardware:benchmark:470 p/pipeline:StreamedRFFT.launch:257 p/surface_audit:family_shape:104 t/fake_cuda:make.rfft.run:150 t/fake_cuda:make_device.rfft:267 t/test_dataset:test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate:314 t/test_dataset:test_duration_and_pitch_perturbations_are_independent:212 t/test_dataset:test_synthetic_fixture_contains_expected_ratio_and_all_classes:198 t/test_end_to_end:specimens:46 t/test_end_to_end:test_direct_tapered_pcm_matches_each_causal_fourier_position:122 t/test_gradient_audit:specimens:46 t/test_incremental:_rfft:13 t/test_stage_d2:test_spectral_shape_without_peaks_is_seen_by_the_band_family:123`
- `row` — `p/causal:_ResolutionState._trim:786`
- `run` — `p/hardware:_nvidia_smi:200 p/speakers:decode_clip:222 p/tracking:describe:1151 t/test_export:_compile:86 t/test_export:test_cli_stream_pcm16:250 t/test_hardware_remediation:test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console:177 t/test_integrity:test_verify_command_reports_exact_integer_recovery_in_full_scale:55 t/test_stage_b:test_compressed_clips_are_decoded_at_their_native_rate_and_matched:172 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:473,474`
- `save` — `p/cli:main:839,916 p/end_to_end:_save_checkpoint:1688 t/test_end_to_end:test_checkpoints_written_before_new_options_existed_still_resume:207 t/test_optimizer_audit:test_legacy_checkpoints_resume_only_under_their_own_schedule:160 t/test_stage_d:test_orchestrator_end_to_end_on_synthetic_events:349`
- `save_frontier` — `p/stage_d:_chain_search:1129,1162`
- `score_inputs` — `p/experiments:extract_student.inputs_and_scores:154`
- `search_id` — `p/stage_d:_rare_history:1431`
- `seen` — `p/research:discover:1216,1217,1232,1233,1242,1256`
- `select` — `p/augment:plan_augmentations:300 t/test_stage_d4:test_exclusivity_overlap_rival_class_measurability_and_rare_labels:717`
- `set_state` — `p/stage_d:_chain_search:1163 p/stage_d:_lazy_search:1241`
- `shape` — `p/end_to_end:_Engine.__init__:1202,1311 p/features:FeatureExtractor._inputs:242 p/jointbench:run:187`
- `shard_features_with_spectra` — `p/end_to_end:_Engine._evaluate_features:1449`
- `share_inputs` — `p/end_to_end:_prepare_rest:2410,2423 p/end_to_end:_train:2711,2724,2727,2784 p/end_to_end:_update.accumulate:2863`
- `skip` — `t/test_export:_compile:82 t/test_maxwell:test_doctor_without_cuda_records_no_verdict:208 t/test_stage_c5:test_two_component_resolution_is_the_minus_6_db_width:103 t/test_stage_c5b:test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution:56`
- `snapshot` — `p/end_to_end:_accumulate_average:2803 p/end_to_end:_convex_decision:3032,3052 p/end_to_end:_finish:2982 p/end_to_end:_payload:2952 p/end_to_end:_probe_learning_rate:2487 p/end_to_end:_train:2596,2663,2733,2742 t/test_optimizer_audit:_state:30`
- `software_error_history` — `t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:366`
- `specs` — `p/causal:StreamAnalyzer.__init__:1020 p/measurement:analyze:1020 p/measurement:analyze_interior:1056 p/surfaces:catalogue:876`
- `split` — `p/ast:module:140,142,143,144,145,146 p/cancellation:validation_independence:478 p/cli:_csv:38 p/cli:main:785,920 p/config:number_grid:49 p/context:_base:713 p/context:check_inputs:145 p/context:context_dependence:1158,1159 p/corpus_links:recover_corpus_links:579,592 p/dataset:Record.file:129 p/dataset:_common_voice:238 p/dataset:split_labels:527 p/doctor:run:444,459 p/end_to_end:_torch_devices:570 p/events:_clusters:431 p/events:_components:354 p/events:_unpack:1953 p/events:parse_feature:569,574,584,586 p/grammar:generate:285 p/hardware:FFTBackend.__init__:294 p/hardware:_nvidia_smi:204 p/harmonics:harmonic_analysis:380 p/jointbench:run:188 p/negatives:_accepted:115 p/negatives:_fsd50k:173 p/negatives:_musan_vocals:202 p/negatives:import_negatives:433,438 p/phase_audit:_phase_values:171 p/provenance:module_closure:72,74,76 p/rare:LabelUnits.__init__:107 p/speakers:_report:495,518 p/speakers:_words:95 p/stage_d:Checkpoint.code:2099 p/stage_d:EventSet.load:256,266 p/stage_d:RelationLedger.__init__:2174 p/stage_d:analyze:2514 p/stage_d:analyze.cached:2442,2446 p/stage_d:mode_comparison:890 p/tracking:Tracker.run:278 p/tracking:_segments:389 p/tracking:region_frame:777 p/trajectory:_prepared:522 p/trajectory:pieces:816 p/uncertainty:perturbation_sensitivity:262 t/test_export:test_stream_positions_causality_and_chunk_invariance:47 t/test_stage_c2:_rewrite_transcript:389 t/test_stage_c2:test_interval_change_recomputes_only_that_interval:469 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:287 t/test_stage_c_fixes:_rewrite:230,231 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:314,319 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:294`
- `stack` — `p/ast:_apply:453 p/ast:evaluate:557 p/ast:evaluate_many:811 p/ast:evaluate_many.kernel:827 p/ast:value_and_grad:621 p/audio_fingerprint:module:40 p/context:neighbour_effect:934 p/contrasts:_common_pair_tests:460 p/end_to_end:_Engine.terms:1503,1521 p/end_to_end:_TorchArray.stack:256 p/end_to_end:_axis_warp:322 p/end_to_end:_law:388 p/end_to_end:_stats:315 p/end_to_end:representation_report:1933,1965 p/invariance:invariance_report:131 p/measurement:Resolution._peak_rows:845 p/surface_audit:_time_domain_energy:56 p/surface_audit:family_shape:103 p/surfaces:match_frames:655 p/tracking:causal_fit_point:363 p/tracking:local_fit:325 p/trajectory:divided_second:496 p/trajectory:window_correlation:468 p/validation:_count:155,158 p/validation:_summary_totals:210,215 t/test_fusion:_reference_totals:128 t/test_stage_c_context:_table:317 t/test_symbolic:test_batch_axis_preserved_for_mixed_logical_axes:62,66 t/test_symbolic:test_complex_matrix_tensor_dag_and_serialization:30`
- `state` — `p/stage_d:_chain_search:1098 p/stage_d:_lazy_search:1194`
- `step` — `p/end_to_end:_update:2877,2913`
- `stft` — `p/augment:_stretch:373`
- `subset` — `p/stage_d:analyze:2669,2767 t/test_stage_d:test_outlier_driven_relation_is_not_a_candidate:419`
- `summary` — `p/doctor:_research_end_to_end:278 p/experiments:ablate:40 p/research:_inherit:996 p/research:_replay:1071 p/research:calibrate:1476,1519 p/research:discover:1196,1199,1202,1203,1316 p/research:independent_test:1419 t/test_pipeline:test_long_formula_on_short_clips_cannot_learn_padding:209 t/test_pipeline:test_replay_fits_new_unicode_inventory:173 t/test_pipeline:test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial:242 t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:243 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:318 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:434 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:339,365 t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:283`
- `take` — `p/causal:CausalEngine.ingest:865,869 p/tracking:Tracker.run:273,279,283 p/tracking:lobe_residual:943,946 p/tracking:long_frames:974,991 t/test_stage_c:test_flags_and_peaks:296`
- `take_along_axis` — `p/end_to_end:_cubic_sample:361 p/end_to_end:_linear_sample:339,340`
- `terms` — `b/objective_audit:gradients:33 p/end_to_end:_gradient_checks:1774 p/end_to_end:_gradient_checks.objective:1769 p/end_to_end:_prepare_rest:2364 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:346 t/test_gradient_audit:test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes:120`
- `to_decision_rule` — `t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:65`
- `to_device` — `p/features:FeatureExtractor._device_audio:220`
- `to_dict` — `b/decision_audit:audit:75 p/ast:Node.to_dict:59 p/context:measure_context:558,611 p/distill:DistillationResult.from_dict:156 p/distill:DistillationResult.to_dict:134 p/distill:distill_teacher:330 p/end_to_end:_finish_evaluation:3181 p/end_to_end:_payload:2949 p/end_to_end:_train:2622 p/measure_audit:run_audit:641 p/measure_run:measure_dataset:333 p/optimize:Evolution.to_dict:990,991 p/optimize:_node_key:860 p/optimize:fit_model:607 p/recognize:RecognizerModel.to_dict:298 p/research:Experiment._finish:579 p/research:Experiment._joint_models:428,429,501 p/research:Experiment.evaluate_group:616 p/research:_candidate:919 p/research:_inherit:1002 p/research:_inherit.converted:1022 p/research:_replay.structures:1095 p/research:discover:1154,1250,1267,1292 p/research:independent_test:1422,1423,1442 p/stage_d:collect_events:392,440 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:92 t/test_end_to_end:test_group_fit_equals_separate_fits_and_shares_inputs:442,443 t/test_export:test_round_trip:68 t/test_gradient_audit:test_gradient_verification_never_changes_the_trained_coefficients:258 t/test_optimize:test_evolution_resume_preserves_rng_and_weak_parents:108 t/test_symbolic:test_indexed_operator_json_resume_and_default_index_alias:134`
- `to_json` — `p/profiles:ProfileStore.save:208`
- `total` — `p/end_to_end:_gradient_checks:1774 p/end_to_end:_gradient_checks.objective:1769 p/end_to_end:_prepare_rest:2364`
- `trace` — `p/ast:_apply:404 p/ast:_tangent:687 p/context:neighbour_effect.effect:987 p/trajectory:gls_fits:282`
- `transform` — `p/features:apply_alignment:410`
- `trials` — `p/doctor:_research_end_to_end:277 p/research:_inherit.converted:1014 p/research:calibrate:1463 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:59,71 t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:317 t/test_pipeline:test_joint_research_fits_formulas_of_one_terminal_set_together:272 t/test_pipeline:test_replay_fits_new_unicode_inventory:174 t/test_pipeline_overlap:test_research_results_do_not_depend_on_the_pipeline:241 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:317 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:396,403 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:433 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:338,364`
- `trim` — `p/causal:_ResolutionState._trim:809,816`
- `type_spec` — `p/config:ResearchConfig.domain_inputs:198 p/experiments:extract_student:141 p/export:_CCompiler.__init__:260 p/recognize:RecognizerModel.__post_init__:276 p/recognize:RecognizerModel.score_inputs:395 p/recognize:StreamingRecognizer._operation_budget:503 p/research:calibrate:1487 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:154 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:46`
- `unit_profile` — `t/test_stage_d:test_profiles_incremental_equal_batch_and_three_states:283`
- `unrank` — `p/experiments:nested:105 p/research:_inherit.converted:1021 p/research:_replay.structures:1095 p/research:discover:1243`
- `update` — `b/optimizer_benchmark:run:104 p/ast:evaluate_many:795 p/cancellation:confirm:389,443 p/cancellation:search:337 p/causal:_ResolutionState._add_point:528 p/cli:main:748 p/context:Segment.metadata:121 p/context:compare_modes:744 p/context:context_dependence:1122 p/context:load_context:348 p/context:neighbour_effect:887,900,903,924,937,957,998 p/context:pcm_identity:188,189 p/corpus_links:recover_corpus_links:535,552,621,626 p/coverage:_rates:137 p/crossres:classify:473 p/dataset:_assign_splits:688,706 p/dataset:_label_map:220 p/dataset:_read_root:563 p/dataset:pcm_digest:425 p/dataset_audit:audit_dataset:207 p/decompose:decompose:388,394 p/distill:distill_teacher:337,344,348 p/doctor:_fft_pipeline:337 p/doctor:_research_end_to_end:308 p/end_to_end:_compare_directional:1737,1739,1747,1751 p/end_to_end:_data_identity:1155,1156,1158,1159,1160 p/end_to_end:_prepare_rest:2328 p/end_to_end:_torch_devices:580 p/end_to_end:_train:2752,2765,2783 p/end_to_end:_train.fail:2589 p/end_to_end:_update:2925 p/events:module:172,178,181 p/events:_empty_entry:473 p/events:group_relations:873 p/events:parse_feature:567,584,587 p/events:segment_events:529 p/events:segment_features:1655 p/experiments:extract_student:208 p/experiments:nested:99,109,115,118 p/export:export_model:840 p/failures:record_failure:86,90 p/features:FeatureExtractor._inputs:253 p/fourier:SpectralEngine._compute_direct:966 p/fourier:_sample_digest:502,505 p/grammar:Columns.update:726,727 p/grammar:inventory:318 p/grammar:stability:1211 p/hardware:benchmark:480,496 p/harmonics:_walk:723 p/harmonics:harmonic_analysis:366 p/inference:lambda_audit:464 p/inference:paired_unit_bootstrap:142,159,201,204 p/jointbench:run:194 p/optimize:AlignmentLaw.compensate:727 p/optimize:classifier_objective:471 p/optimize:fit_formula_parameters:1064 p/optimize:optimize_coefficients:155,157 p/profiles:ProfileStore.shared_and_specific:191,199 p/profiles:RobustProfile.summary:91 p/protocol:split_development:69 p/provenance:producer_fingerprint:119,120,124,125 p/research:Experiment._finish:577,585 p/research:Experiment._gated:752 p/research:Experiment.evaluate_group:614 p/research:_classification:873,881,885,888 p/research:_inherit.converted:1024,1026 p/research:_optimization_status:839 p/research:_overlap.collect:1361 p/research:calibrate:1526 p/research:discover:1249,1317 p/research:discover.process:1280 p/speakers:link_speakers:394 p/stage_d:_digest_json:1948 p/stage_d:_digest_value:1956,1960,1962,1965,1967,1970,1972,1973,1975,1977 p/stage_d:_init:588 p/stage_d:_parallel:691 p/stage_d:_rare_path:1508,1553 p/stage_d:_rare_relations.score:1355,1359,1363 p/stage_d:analyze:2582,2690,2692 p/stage_d:cancellation:1751,1871 p/stage_d:code_fingerprint:2049,2050 p/stage_d:collect_events:418,440 p/stage_d:context_digest:2019 p/stage_d:design_for:563 p/stage_d:eventset_digest:1995,2007 p/state:Journal.update_assessment:238 p/tracking:causal_fit_point:372 p/tracking:relations:581 p/trajectory:component_dynamics:1042,1047,1054,1055 p/trajectory:pair_dynamics:1182,1188 p/trajectory:relation_trajectory:1126,1130 p/trajectory:shape_events:584 p/uncertainty:_summarise:225 p/uncertainty:inventory:138 p/uncertainty:perturbation_sensitivity:289,332 p/validation:calibrate_permutations:1288 p/validation:classify:1022,1046 p/validation:evaluate:613 t/fake_cuda:make_device:270 t/test_stage_c_fixes:_rewrite:247 t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:326 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:288 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:263 t/test_stage_d4:_harmonic_series_field:518`
- `update_assessment` — `p/research:independent_test:1444`
- `values` — `b/decision_audit:audit:96,97 b/objective_audit:gradients:30 p/ast:evaluate_many:794,811,878 p/ast:infer:337,338 p/audio_fingerprint:FingerprintIndex.matches:166 p/augment:plan_augmentations:309 p/cancellation:discover:233 p/causal:_ResolutionState._emit_points:732 p/causal:_ResolutionState._trim:769 p/causal:_ResolutionState.advance:740 p/causal:_ResolutionState.retained:820,821 p/context:_cluster_field:1039 p/context:load_context:350,351 p/contrasts:analyze_contrasts:220 p/contrasts:complementary_cover:440 p/corpus_links:_choose_tiers:135 p/corpus_links:_detect_columns:319,326 p/corpus_links:_state_associations.shallow_strings:226 p/corpus_links:_state_associations.walk:243 p/corpus_links:recover_corpus_links:453,455,456,603,632,634 p/coverage:selection_summary:178 p/dataset:_assign_splits:649,660,683,685 p/dataset:_split_capacities:618 p/dataset_audit:_conditions:335,337 p/dataset_audit:_labels:308 p/dataset_audit:_negatives:353 p/dataset_audit:_previous_use:416,445,452,465 p/dataset_audit:audit_dataset:186 p/decompose:_components:327,339 p/decompose:decompose:380,385 p/doctor:_cupy_checks.fft_check:403 p/doctor:_torch_rfft:90 p/doctor:run:499 p/end_to_end:JointConfig.__post_init__:207 p/end_to_end:JointTransform.from_dict:429,436 p/end_to_end:SpillPool.close:936 p/end_to_end:_Engine.__init__:1206 p/end_to_end:_Engine.fetch_inputs:1393 p/end_to_end:_RowStore.__init__:792 p/end_to_end:_gradient_checks:1771,1782,1812,1856 p/end_to_end:_prepare_rest:2369 p/end_to_end:_representation:2042 p/end_to_end:_train.fail:2587 p/end_to_end:_update.accumulate:2866 p/end_to_end:fit_joint_many:2117 p/end_to_end:gradient_verification_summary:1902 p/events:module:149 p/events:_match:1472 p/events:feature_units:1899 p/experiments:extract_student.inputs_and_scores:158 p/export:_CCompiler.render:440,447 p/export:_fixed:651,663 p/failures:SoftwareErrorMonitor.total:124 p/features:FeatureExtractor._device_audio:210 p/features:history_valid:131 p/features:required_history:393 p/fourier:window_sizes:54 p/grammar:_evaluate_chain:488 p/grammar:evaluate:1081 p/grammar:inventory:322,339 p/grammar:lazy_coverage:662 p/hardware:toolkit_supports:42 p/harmonics:co_evolution:1085 p/harmonics:periodicity_subintervals:775,794,903 p/inference:lambda_audit:452 p/jointbench:build:87 p/jointbench:run:206 p/jointbench:score:143,144 p/measure_audit:case_chirps:97 p/measure_audit:case_multiresolution:382,383,384 p/measure_audit:case_streaming:551 p/measure_audit:checks:667,679 p/measure_run:measure_dataset:321 p/negatives:_check_update:493 p/negatives:_report:568 p/negatives:import_negatives:380,459 p/optimize:classifier_objective:472 p/profiles:ProfileStore.shared_and_specific:196,197,201 p/profiles:RobustProfile.observations:77 p/profiles:recurrent_frequencies:279 p/protocol:disjoint_components:37 p/rare:contrast:142,143 p/recognize:StreamingRecognizer.__init__:476 p/recognize:StreamingRecognizer._operation_budget:507 p/research:Experiment._evaluate_many:276 p/research:Experiment._record_inputs:205 p/research:Experiment._record_inputs.extract:221 p/research:Experiment.controls:545 p/research:Experiment.evaluate_group:630,637,638,654 p/research:Experiment.fit_parameters:364 p/research:_classification:874,875 p/research:_formula_progress:949 p/research:_training_identity:983 p/research:discover:1172 p/simplify:verify_equivalence:200 p/speakers:CommonVoiceIndex.by_client:116 p/speakers:_report:514,542,543,544,545 p/speakers:link_speakers:360 p/stage_d:_chain_search:1107,1167,1168,1173 p/stage_d:_rare_path:1555,1556,1586,1590,1591 p/stage_d:_rare_relations:1404,1408,1409,1410,1411 p/stage_d:_slim:598 p/stage_d:analyze:2483,2484,2485 p/stage_d:cancellation:1801 p/stage_d:family_summary:926 p/stage_d:label_deviations:858 p/stage_d:recurrent_summary:822,823 p/stage_d:write_report:2895 p/tracking:Tracker.__init__:171 p/uncertainty:_summarise:222 p/uncertainty:inventory:137 p/uncertainty:perturbation_sensitivity:339,341 p/validation:_eligibility_summary:507 p/validation:_label_stability:488 p/validation:_performance_checks:919,921,932,933 p/validation:_permutation_blocks:1205,1215,1231 p/validation:_report_overlap:995,996 p/validation:_stability:324 p/validation:_strict_checks:975,980 p/validation:_summary:296,297 p/validation:calibrate_decision:744 p/validation:classify:1049,1060,1065,1071,1073,1093,1100,1105 p/validation:false_positive_count:897,899,900 t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:183 t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference.example:54 t/test_end_to_end:_objective_and_gradient:308 t/test_end_to_end:test_micro_batch_accumulation_is_exact_for_every_term_and_gradient:325 t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective:365 t/test_export:test_aligned_causal_terms_survive_export:236 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:278,282,283 t/test_export:test_stream_positions_causality_and_chunk_invariance:52 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:214 t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:205 t/test_incremental:test_auto_policy_measures_once_and_never_uses_a_slower_path:144 t/test_optimizer_audit:test_adaptive_budget_learning_rate_and_coverage_are_recorded:126 t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:81 t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:144 t/test_stage_b:test_esc50_requires_the_licence_and_keeps_groups_inside_one_role:210 t/test_stage_b:test_own_recordings_chunking_resampling_and_incremental_update:290 t/test_stage_b_fixes:_corpus:60 t/test_stage_b_fixes:test_fully_identified_new_corpus_is_independent:407 t/test_stage_b_fixes:test_update_refuses_changed_import_parameters:315 t/test_stage_c:test_reconstruction:68 t/test_stage_c:test_same_structure_at_every_resolution:224 t/test_stage_c2:test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size:544 t/test_stage_c5:test_each_point_counts_one_frame_per_longer_resolution:194 t/test_stage_c5b:test_stft_reconstruction_is_exact_at_every_resolution:91 t/test_stage_c_context:test_transient_states:194,196 t/test_stage_c_fixes:test_prefix_on_every_quantity:126 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:269,273 t/test_stage_d2:test_only_a_combination_of_two_properties_is_distinctive:211 t/test_stage_d3:test_contrasts_find_hard_pairs_groups_and_complementary_properties:244 t/test_stage_d3:test_coverage_denominator_is_the_subset_population:158,161 t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:425 t/test_stage_d4:test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se:801 t/test_stage_d4:test_interruptions_of_a_component_are_measured:153`
- `verifiable` — `p/dataset_audit:_content_leakage:399 p/dataset_audit:_previous_use:410,433`
- `window_ends` — `p/end_to_end:tapered_pcm_frames:461 p/features:FeatureExtractor.validity:169`
- `write_reports` — `p/cli:main:757 p/research:calibrate:1530 p/research:discover:1313,1337`

În index apar 62 module și 1890 definiții proprii. Au fost rezolvate 6020 relații definiție–apelant–linie de tip A. Siturile identice pe o singură linie se contorizează o dată pentru aceeași țintă.

**Compatibilitatea interpretorului.** `pyproject.toml:9` și `phonolab/dataset.py:582–587`, `phonolab/augment.py:279–285` au fost verificate împreună pentru compatibilitate cu Python 3.10. Vezi INT-05 în raport.

## Cerințe și constatări pe modul de producție

În fișele individuale se găsesc intervalele, simbolurile, dependențele și limitele. Aici sunt grupate obligațiile principale și constatările care citează direct fișierul. Pentru motorul istoric numerele indică și interfețele relevante cu cerințele actuale. Implementarea istorică a unei interfețe nu satisface automat o etapă viitoare.

| Modul din phonolab/ | Contract urmărit | Cerințe numerotate | Constatări cu referințe directe |
|---|---|---|---|
| __init__.py | Identitatea reviziei și proveniența | 16,20,31 | Niciun defect individual cu trimitere directă |
| __main__.py | Intrare python -m și delegare către CLI | 16,19,20 | Niciun defect individual cu trimitere directă |
| ast.py | Motor simbolic anterior, domenii, tipuri și evaluare derivabilă | 10,11,17 | EN-06, EN-07, EN-08 |
| audio_fingerprint.py | Integritate B și suprapunere fizică între surse | 15,31 | ST-06, ST-17, ST-26 |
| augment.py | Rețete legate de identitatea audio și partiție | 15,16,31 | EN-09, INT-05 |
| benchcorpus.py | Construcția corpusului artificial și a partițiilor | 15,19,31 | EN-05 |
| cancellation.py | Selecție discovery, ajustare λ, bootstrap și confirmare | 10,11,12,15,21,22,23,24,25,26,33 | DSR-02, DSR-08, DSR-13, DSR-15, DSR-17, DSR-19, DSR-23, DSR-32, INT-01, INT-02 |
| causal.py | Cauzalitate și moment de disponibilitate în flux | 2,3,7,9,17,32 | AC-16, AC-17, AC-21, AC-22, AC-23, AC-24, AC-35 |
| cli.py | Interfețe de achiziție, cercetare, continuare și export | 6,15,16,17,19,31,33 | DSR-05, DSR-09, DSR-20, DSR-21, DSR-28, DSR-31, DSR-33, EN-01, EN-12, EN-30, INT-05 |
| config.py | Selecția terminalelor și compatibilitatea setărilor motorului clasic | 8,10,16 | EN-02 |
| context.py | Identitate, interiorul segmentelor, cache și descriptorii agregați C | 6,8,13,15,16,17,26,27,31,32 | AC-12, AC-13, AC-14, DSR-06, DSR-09, DSR-23, DSR-25, DSR-26, DSR-29, DSR-30, DSR-33, INT-05, TS-01 |
| contrasts.py | Contraste țintă/rest și perechi, complementaritate și replicare | 13,15,21,24,27,28,31 | ST-03, ST-05, ST-08, ST-14, ST-23, ST-27, ST-28 |
| corpus_links.py | Alinieri B: timp, text și identitatea înregistrării | 12,15,17,31 | ST-19, ST-22 |
| coverage.py | Numitorii și cele patru stări ale populației observabile | 13,27,28 | DSR-24 |
| crossres.py | Confruntarea rezoluțiilor, ambiguitate, statutul fizic | 1,7,9,26,29,32 | AC-16, AC-18, AC-41 |
| dataset.py | Intrări PCM, metadate B, gruparea și împărțirea surselor | 12,15,16,17,31 | AC-36, DSR-23, DSR-30, DSR-33, EN-30, INT-05, ST-16, ST-20 |
| dataset_audit.py | Audit B al corpusului și antecedentelor de utilizare | 12,15,20,31 | ST-16, ST-17, ST-26 |
| decompose.py | Efectul unității, fonemului, condiției și înregistrării | 12,21,22,23,24,25,31 | ST-04, ST-23 |
| distill.py | Motor istoric, fidelitatea regulii și pragurile | 10,15,18,31 | EN-11 |
| doctor.py | Diagnostic de mediu, probe hardware și statutul comenzilor | 17,19,20 | EN-01 |
| end_to_end.py | Optimizator istoric, măști, metrici, checkpoint și dispozitive | 15,16,17,19,31 | EN-12, EN-15, EN-16, EN-17, EN-18, EN-19, EN-20, EN-21, EN-22, EN-23, EN-24, EN-25, EN-26, EN-27, EN-28, EN-32, INT-03, INT-04, TS-05, TS-06 |
| enumerate.py | Spațiu de formule al motorului clasic, rang și continuare | 10,16,33 | Niciun defect individual cu trimitere directă |
| events.py | Extracție, identitate, selecții, relații, grupuri și stări | 1,2,3,4,5,7,8,9,11,17,26,27,29,32,33 | AC-05, AC-06, AC-07, AC-08, AC-09, AC-10, AC-11, AC-15, AC-16, AC-28, AC-29, AC-30, AC-40, AC-43, DSR-05, DSR-09, DSR-20, DSR-22, DSR-27, INT-06, TS-07 |
| experiments.py | Motor clasic, ablație și evaluare pe unități rezervate | 12,15,16,19,31 | Niciun defect individual cu trimitere directă |
| export.py | Artefacte ale motorului clasic și domeniul admis al generării native | 16,17,18,31 | EN-13 |
| failures.py | Jurnalul de erori și delimitarea respingerilor la reluare | 16,19,20 | Niciun defect individual cu trimitere directă |
| features.py | Terminalele spectrale cauzale ale motorului clasic | 8,9,17,18 | EN-02 |
| fourier.py | FFT complexă, convenția axelor, inversa, ferestre, backenduri | 8,9,17,32 | AC-19, AC-20 |
| grammar.py | Gramatică, semnături, lanțuri, progres, domeniu și propagarea SE | 1,3,4,5,6,9,10,11,13,25,26,32,33 | DSR-01, DSR-07, DSR-08, DSR-12, DSR-13, DSR-14, DSR-15, DSR-18, DSR-19, DSR-24, INT-02, TS-01, TS-02, TS-07 |
| hardware.py | Selectarea backendului și capabilitățile reale ale dispozitivelor | 17,18,19 | Niciun defect individual cu trimitere directă |
| harmonics.py | Sită armonică, relații nearmonice, nul și dovezi pe etichetă | 3,7,8,9,26,27,29,30 | ST-09, ST-10, ST-11, ST-25 |
| incremental.py | FFT incrementală și verificarea numerică a recurenței | 8,17,19 | EN-04 |
| inference.py | Bootstrap/IUT/BH, CI, ajustarea și verificarea coeficienților | 12,21,22,23,24,25,26,32 | DSR-17, ST-01, ST-02 |
| invariance.py | Independența în permutări și evaluarea variației în motorul clasic | 12,15,21,31 | EN-09 |
| jointbench.py | Comparație istorică a metodelor de optimizare | 15,16,19,31 | Niciun defect individual cu trimitere directă |
| measure_audit.py | Definițiile probelor sintetice ale măsurătorilor | 7,8,9,11,17,19,26,32 | AC-38, AC-39, TS-03 |
| measure_run.py | Persistența măsurărilor C, regenerare și identitate | 7,15,16,17,31 | AC-35, AC-36, AC-37 |
| measurement.py | Fereastră și hop, precizie, amplitudine, fază, IF și praguri | 1,2,7,8,9,11,17,26 | AC-01, AC-02, AC-03, AC-04, AC-08, AC-14, AC-23, AC-24, AC-42, AC-43, AR-02, INT-06, TS-03 |
| negatives.py | Importatori și proveniență B; utilizarea în descoperire este ulterioară | 14,15,31 | ST-18, ST-24 |
| optimize.py | Optimizator istoric, obiectiv, gradienți și binar/multiclasă | 10,15,16,19,31 | EN-12, EN-14 |
| phase_audit.py | Controlul fazei și al robusteții la transformări | 9,19,24,30 | ST-12 |
| pipeline.py | Planificare CPU/CUDA, linii de date, sloturi și retry | 16,17,18,19 | EN-03 |
| profiles.py | Profiluri, numărători și descriptorii pe proprietate | 13,17,27,29 | Niciun defect individual cu trimitere directă |
| protocol.py | Partiționare independentă și identități legate | 15,31 | Niciun defect individual cu trimitere directă |
| provenance.py | Producători, revizii și decizia de acceptare | 6,16,31,33 | DSR-09 |
| rare.py | Selecție statistică, acoperire, foneme rare | 13,15,21,27,28,33 | DSR-04, DSR-16 |
| recognize.py | Inferența istorică, procesul cauzal și stările deciziei | 14,17,18,27 | EN-29, EN-30 |
| research.py | Orchestrare și reluare în cercetarea clasică, selecție și export | 15,16,18,19,31 | EN-06, EN-08, EN-09, EN-10, EN-12, EN-15, EN-17, EN-18, EN-26, EN-31, EN-32, EN-33, EN-34 |
| resolution_study.py | Acoperire și limita estimatorului în funcție de durata reală | 2,8,11,19,27 | DSR-22 |
| simplify.py | Echivalență simbolică și domenii în motorul clasic | 10,11,17,33 | EN-06 |
| speakers.py | Dovezile de identitate B, agregare și înregistrări | 12,15,31 | ST-20 |
| stage_d.py | Acoperire, split, selecție, confirmare, registru, CLI și raport | 1–13,15,16,19–33 | AR-07, DSR-02, DSR-03, DSR-04, DSR-05, DSR-06, DSR-07, DSR-08, DSR-09, DSR-10, DSR-11, DSR-13, DSR-14, DSR-15, DSR-16, DSR-20, DSR-21, DSR-22, DSR-23, DSR-24, DSR-25, DSR-26, DSR-27, DSR-28, DSR-29, DSR-30, DSR-31, DSR-32, DSR-33, ST-14, ST-16, ST-23, ST-28 |
| stage_d_audit.py | Definițiile probelor de calibrare și recuperare în D | 19,21,23,25,30,32 | ST-13 |
| state.py | Jurnal SQLite și idempotenta cercetării istorice | 16,20,33 | EN-10, EN-34 |
| surface_audit.py | Oracole C pentru energie, formă, derivate și limite | 5,6,8,11,19 | AC-38 |
| surfaces.py | Suprafețe și intervale de măsurare, Parseval și limite de bandă | 5,6,7,8,11,17,19,26 | AC-16, INT-06, TS-03 |
| textmap.py | Parsarea opțiunilor text și a configurațiilor CLI | 8,16,20 | Niciun defect individual cu trimitere directă |
| tracking.py | Identitatea componentelor și fragmentarea, derivate și ordine temporală | 1,2,3,4,7,9,27,29,32 | AC-08, AC-18, AC-22, AC-35, AR-03 |
| trajectory.py | Derivate, covarianță, grile neregulate, piese, relații de fază | 2,3,4,7,8,9,11,26,32 | AC-11, AC-25, AC-26, AC-27, AC-28, AC-30, AC-31, AC-32, AR-02 |
| tuning.py | Măsurarea istorică a configurației de execuție | 16,17,19 | Niciun defect individual cu trimitere directă |
| uncertainty.py | Statutul și calibrarea propagării incertitudinii | 8,11,19,26,27,32 | AC-34, DSR-22 |
| validation.py | Evaluare, ponderi, independență și contraexemple | 12,13,15,19,21,24,27,28,31 | EN-31, ST-21 |

## Apelanți ai definițiilor auxiliare și apeluri din scripturile istorice

Index invers pentru toate cele 104 fișiere Python din afara pachetului. Cele 36 de fișiere de teste, 7 benchmarkuri și 61 de scripturi istorice au fiecare un rând sau o secțiune, inclusiv scripturile a căror logică este exclusiv la nivel de modul. Perimetrul pentru căutarea apelanților cuprinde toate cele 166 de fișiere Python. Referințele `h/` sunt relative la `docs/rezultate-2.1/`. `t/` indică `tests/`, `b/` indică `bench/` și `p/` indică `phonolab/`. Formatul unei trimiteri este `fișier:funcție:linie`.

`A` indică un apel explicit, `I` un import și `R` utilizarea simbolului ca valoare, de exemplu ca argument al unui callback. `P` indică un apel de protocol dedus din tip, ca inițializarea unui obiect. `F` indică o cerere de fixtură printr-un parametru cu numele declarat în același modul. Mențiunea `pytest` indică un test detectabil de colector dacă modulul poate fi importat; fixturile `autouse` se aplică potrivit domeniului declarat în decorator. Fișierele D2 și D4 întâlnesc eroarea de import TS-02 înainte de execuția testelor. `H` indică ținta nominală urmărită manual într-un literal de subproces, un modul încărcat din cale ori un dicționar de module. `—` înseamnă fără apelant static identificat în acest perimetru.

Mai multe scripturi aleg la pornire o versiune veche ori nouă prin `sys.path` sau import dinamic. Un nume care există în commitul auditat este o corespondență de interfață, nu dovada că acel commit a fost încărcat de o rulare istorică. Codul și datele de cercetare nu au fost executate pentru acest index.

### Apelanți auxiliari — `bench/convex_reference.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `bench/decision_audit.py`

- `predictions@36` — A `b/decision_audit:audit:77,79,83`
- `audit@60` — A `b/decision_audit:module:118`
- `audit.brief@87` — A `b/decision_audit:audit:103,104`

### Apelanți auxiliari — `bench/joint_benchmark.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `bench/measure_benchmark.py`

- `speech_like@34` — A `b/measure_benchmark:timing:51`
- `timing@50` — A `b/measure_benchmark:main:104,105`
- `main@94` — A `b/measure_benchmark:module:119`

### Apelanți auxiliari — `bench/objective_audit.py`

- `gradients@23` — A `b/objective_audit:main:73,77`
- `main@58` — A `b/objective_audit:module:82`

### Apelanți auxiliari — `bench/optimizer_benchmark.py`

- `make@30` — A `b/convex_reference:module:10 b/decision_audit:audit:65,66,67 b/objective_audit:main:61 b/optimizer_benchmark:module:121,122 t/test_optimizer_audit:test_many_classes_learn_a_useful_decision:170,171 t/test_optimizer_audit:test_non_informative_data_does_not_produce_a_useful_decision:179,180 t/test_optimizer_audit:test_random_phase_classes_need_the_quadratic_decision:84,85` · I `b/convex_reference:module:7 b/decision_audit:module:29 b/objective_audit:module:18 t/test_optimizer_audit:module:16`
- `features@70` — A `b/decision_audit:predictions:37 b/optimizer_benchmark:run:96` · I `b/decision_audit:module:29`
- `macro_f1@75` — A `b/convex_reference:module:18 b/optimizer_benchmark:run:98` · I `b/convex_reference:module:7`
- `run@85` — A `b/optimizer_benchmark:module:123 t/test_optimizer_audit:test_many_classes_learn_a_useful_decision:172 t/test_optimizer_audit:test_non_informative_data_does_not_produce_a_useful_decision:181 t/test_optimizer_audit:test_random_phase_classes_need_the_quadratic_decision:87,88` · I `t/test_optimizer_audit:module:16`

### Apelanți auxiliari — `bench/speakers_benchmark.py`

- `build@26` — A `b/speakers_benchmark:module:65`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-1/repro.py`

- `A@12` — R `h/etapa-1/repro:module:13`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-1/stepcost.py`

- `A@13` — R `h/etapa-1/stepcost:module:14`
- `old@27` — R `h/etapa-1/stepcost:module:38`
- `new@34` — R `h/etapa-1/stepcost:module:38`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-1/timing.py`

- `A@18` — R `h/etapa-1/timing:module:19`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-2/classic_worst_pair.py`

- `Args@22` — R `h/etapa-2/classic_worst_pair:module:25`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-2/profile_step.py`

- `A@8` — R `h/etapa-2/profile_step:module:9`
- `t@21` — A `h/etapa-2/profile_step:module:26,28,29,31,35`
- `full@32` — R `h/etapa-2/profile_step:module:35`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-2/wp_summary.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-3/checkpoint_compat.py`

- `run@27` (lambda numită) — A `h/etapa-3/checkpoint_compat:module:29,30,31`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-4/fft_pipe.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-4/inv_bench.py`

- `load@2` — A `h/etapa-4/inv_bench:module:4`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-5/engine_bench.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-6/compare.py`

- `clean@7` — A `h/etapa-6/compare:clean:9,11 h/etapa-6/compare:load:16`
- `load@14` — A `h/etapa-6/compare:module:18`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-6/gather_torch.py`

- `four@3` — R `h/etapa-6/gather_torch:module:17`
- `one@5` — R `h/etapa-6/gather_torch:module:17`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-6/inv_edge.py`

- `load@2` — A `h/etapa-6/inv_edge:module:4`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-6/kernel_bench.py`

- `load@11` — A `h/etapa-6/kernel_bench:module:80`
- `median@22` — A `h/etapa-6/kernel_bench:module:86`
- `decision@32` — R `h/etapa-6/kernel_bench:module:76`
- `summary@41` — R `h/etapa-6/kernel_bench:module:76`
- `invariance@53` — R `h/etapa-6/kernel_bench:module:77`
- `stft@61` — A `h/etapa-6/kernel_bench:module:78`
- `fingerprint@70` — A `h/etapa-6/kernel_bench:module:85`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-6/stft_bench.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C2/analyze_c2.py`

- `group@26` — A `h/etapa-C2/analyze_c2:module:35,53,79`
- `cov@29` — A `h/etapa-C2/analyze_c2:module:39,55`
- `summ@97` — A `h/etapa-C2/analyze_c2:module:102,111`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C2/analyze_c2b.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C2/before_after.py`

- `measure@11` — A `h/etapa-C2/before_after:module:24,33,38,51,55,59,62`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C2/bench_c2.py`

- `timed@17` — A `h/etapa-C2/bench_c2:module:24,25,29,38,49,50,51`
- `ctx@26` — R `h/etapa-C2/bench_c2:module:29`
- `stream@30` — R `h/etapa-C2/bench_c2:module:38`
- `one@42` — A `h/etapa-C2/bench_c2:module:49,50,51`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C2/run_ctx.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C3/analyze_c3.py`

- `key@36` (lambda numită) — A `h/etapa-C3/analyze_c3:module:37,38`
- `k@100` (lambda numită) — —

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C3/repro_c3.py`

- `ar1@10` — A `h/etapa-C3/repro_c3:module:20`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C3/run_ctx.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C3/sens_c3.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C3/sim_report_c3.py`

- `ar1@7` — A `h/etapa-C3/sim_report_c3:module:67 h/etapa-C3/sim_report_c3:session:37 h/etapa-C3/sim_report_c3:unbalanced:31 h/etapa-C3/sim_report_c3:user:12`
- `user@11` — A `h/etapa-C3/sim_report_c3:module:25,26`
- `rate@15` — A `h/etapa-C3/sim_report_c3:module:25,26,33,42,43,50,51,57`
- `unbalanced@27` — R `h/etapa-C3/sim_report_c3:module:33`
- `session@34` — A `h/etapa-C3/sim_report_c3:module:42,43`
- `duration@44` — A `h/etapa-C3/sim_report_c3:module:50,51`
- `heavy@52` — R `h/etapa-C3/sim_report_c3:module:57`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/amplitude.py`

- `quantize@22` — A `h/etapa-C5/amplitude:module:51`
- `clean_peaks@29` — A `h/etapa-C5/amplitude:module:54,72`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/amplitude_syn.py`

- `quantize@10` — A `h/etapa-C5/amplitude_syn:module:32`
- `run@12` — A `h/etapa-C5/amplitude_syn:module:34`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/collin.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/fragment.py`

- `summary@114` — A `h/etapa-C5/fragment:module:134,135`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/resolutions.py`

- `stats@17` — A `h/etapa-C5/resolutions:module:54`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/rho_f.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/signals.py`

- `tone@7` — A `h/etapa-C5/signals:extra:53 h/etapa-C5/signals:signals:31,40,41,42`
- `chirp@11` — A `h/etapa-C5/signals:signals:32,33,34,44`
- `gated@21` — A `h/etapa-C5/signals:signals:43`
- `signals@27` — —
- `extra@50` — —

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/streamdiff.py`

- `walk@16` — A `h/etapa-C5/streamdiff:module:27 h/etapa-C5/streamdiff:walk:18,20`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-C5/track_ends.py`

- `predict@54` — A `h/etapa-C5/track_ends:module:106`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D/run_events.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D/run_stage_d.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D3/bias_probe.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D3/d1_compare.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D3/run_stage_d3.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D4/compare_d3_d4.py`

- `_open@10` — A `h/etapa-D4/compare_d3_d4:_features:27 h/etapa-D4/compare_d3_d4:_json:22`
- `_json@21` — A `h/etapa-D4/compare_d3_d4:module:83 h/etapa-D4/compare_d3_d4:_labels:72 h/etapa-D4/compare_d3_d4:_summary:45,51`
- `_features@26` — A `h/etapa-D4/compare_d3_d4:module:77`
- `_per_family@31` — A `h/etapa-D4/compare_d3_d4:module:78`
- `_summary@44` — A `h/etapa-D4/compare_d3_d4:module:99`
- `_labels@71` — A `h/etapa-D4/compare_d3_d4:module:82`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D4/run_events_d4.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D4/run_stage_d4.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D5/bench_one.py`

- `timed@17` — A `h/etapa-D5/bench_one:module:25,36,50`
- `stream@30` — R `h/etapa-D5/bench_one:module:36`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D5/compare_d1_d5.py`

- `_open@12` — A `h/etapa-D5/compare_d1_d5:_json:22 h/etapa-D5/compare_d1_d5:per_family:34`
- `_json@21` — A `h/etapa-D5/compare_d1_d5:labels:73 h/etapa-D5/compare_d1_d5:summary:44,47`
- `_fam@26` — A `h/etapa-D5/compare_d1_d5:per_family:37`
- `per_family@33` — A `h/etapa-D5/compare_d1_d5:module:79`
- `summary@43` — A `h/etapa-D5/compare_d1_d5:module:78`
- `labels@72` — A `h/etapa-D5/compare_d1_d5:module:86`

### Apelanți auxiliari — `docs/rezultate-2.1/etapa-D5/run_stage_d5.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/bench_checks.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/diag.py`

- `specimens@8` — A `h/remediere-2.6.1/diag:module:35`
- `prepared@25` — A `h/remediere-2.6.1/diag:module:36`
- `terms_at@43` — A `h/remediere-2.6.1/diag:module:61,66`

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/drift.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/fp.py`

- `row@4` — A `h/remediere-2.6.1/fp:module:13,15`

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/helpers.py`

- `specimens@5` — —

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/paired.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/summarize.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.1/twoclass.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/cpu_compare.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/no_pcm.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/return_shapes.py`

- `shapes@5` — —
- `own_returns@22` — A `h/remediere-2.6.2/audit-cercetare/return_shapes:module:42`

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/audit-cercetare/sim_research.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/before_after.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/precision_probe.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/readonly_probe.py`

- `ro@7` — A `h/remediere-2.6.2/readonly_probe:module:20,21,27,31,32,33,35,39,41,46,47`
- `case@11` — A `h/remediere-2.6.2/readonly_probe:module:25,26,27,28,29,32,33,35,40,41,42,47,48,50`

### Apelanți auxiliari — `docs/rezultate-2.1/remediere-2.6.2/timing.py`

Fără definiții locale numite. Corpul de modul este punctul de execuție al fișierului.

### Apelanți auxiliari — `tests/fake_cuda.py`

- `OutOfMemoryError@30` — A `t/fake_cuda:make.rfft:141` · R `t/fake_cuda:make:167`
- `Stream@34` — A `t/fake_cuda:module:65 t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:176` · R `t/fake_cuda:make:165`
- `Stream.__init__@35` — P `t/fake_cuda:module:65 t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:176`
- `Stream.enqueue@40` — A `t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:178`
- `Stream.run_until@44` — A `t/fake_cuda:Stream.synchronize:50`
- `Stream.synchronize@49` — —
- `Stream.__enter__@52` — —
- `Stream.__exit__@57` — —
- `Stream.wait_event@60` — —
- `current_stream@68` — A `t/fake_cuda:Event.record:82 t/fake_cuda:Stream.__enter__:53 t/fake_cuda:make.rfft:152 t/fake_cuda:ndarray.get:113 t/fake_cuda:ndarray.set:109` · R `t/fake_cuda:make:166`
- `Event@75` — A `t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:174` · R `t/fake_cuda:module:94 t/fake_cuda:make:165 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:114`
- `Event.__init__@78` — P `t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:174`
- `Event.record@81` — —
- `Event.done@86` — —
- `Event.synchronize@89` — —
- `TorchEvent@94` — A `t/test_pipeline_overlap:test_event_completion_is_read_through_both_event_apis:174`
- `TorchEvent.query@99` — —
- `ndarray@103` — R `t/fake_cuda:module:123 t/fake_cuda:make:134,170,174 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:199`
- `ndarray.__init__@104` — —
- `ndarray.set@108` — —
- `ndarray.get@111` — —
- `legacy_ndarray@123` — R `t/fake_cuda:make:134`
- `legacy_ndarray.get@126` — —
- `make@130` — A `t/fake_cuda:make_device:249 t/test_pipeline_overlap:test_a_slot_is_rewritten_only_after_its_copy_completed:156 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:101 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:122 t/test_pipeline_overlap:test_doctor_measures_the_pipeline_on_a_simulated_device:259 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:191,197 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:147 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:135`
- `make.empty@136` — R `t/fake_cuda:make:170`
- `make.rfft@139` — R `t/fake_cuda:make:171`
- `make.rfft.run@149` — R `t/fake_cuda:make.rfft:152`
- `make.alloc_pinned_memory@155` — R `t/fake_cuda:make:166`
- `DeviceArray@183` — R `t/fake_cuda:DeviceArray.__array_function__:204 t/fake_cuda:_device:238,239 t/fake_cuda:_plain:226 t/fake_cuda:make_device:271 t/fake_cuda:make_device.asarray:254,257 t/fake_cuda:make_device.asnumpy:260`
- `DeviceArray.__array_finalize__@196` — —
- `DeviceArray.device@200` — —
- `DeviceArray.__array_function__@203` — —
- `DeviceArray.__array_ufunc__@208` — —
- `DeviceArray.get@214` — —
- `DeviceArray.set@221` — —
- `_plain@225` — A `t/fake_cuda:DeviceArray.__array_function__:205 t/fake_cuda:DeviceArray.__array_ufunc__:211 t/fake_cuda:_plain:229,231,233 t/fake_cuda:make_device:274 t/fake_cuda:make_device.factory.wrapped:284 t/fake_cuda:make_device.rfft:267`
- `_device@237` — A `t/fake_cuda:DeviceArray.__array_function__:206 t/fake_cuda:DeviceArray.__array_ufunc__:212 t/fake_cuda:_device:241,243 t/fake_cuda:make_device:274 t/fake_cuda:make_device.factory.wrapped:284 t/fake_cuda:make_device.rfft:267`
- `make_device@247` — A `h/remediere-2.6.2/audit-cercetare/sim_research:module:6 t/test_research_audit:test_doctor_checks_the_complete_research_path_on_the_simulated_device:458 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:425`
- `make_device.asarray@253` — R `t/fake_cuda:make_device:271`
- `make_device.asnumpy@259` — R `t/fake_cuda:make_device:271`
- `make_device.rfft@265` — R `t/fake_cuda:make_device:273`
- `make_device.factory@278` — R `t/fake_cuda:make_device:287`
- `make_device.factory.wrapped@283` — R `t/fake_cuda:make_device.factory:285`

### Apelanți auxiliari — `tests/test_dataset.py`

- `_dataset@17` — A `t/test_dataset:test_client_identity_and_automatic_split_grouping:146 t/test_dataset:test_cross_root_source_links_and_portable_manifest:117,118 t/test_dataset:test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts:99 t/test_dataset:test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings:246 t/test_dataset:test_missing_source_provenance_uses_audio_instead_of_local_filename:134,135 t/test_dataset:test_provenance_requires_declaration_or_original_common_voice_metadata:227 t/test_dataset:test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected:265`
- `_native_24@36` — A `t/test_dataset:test_native_samples_and_explicit_downsampling:49`
- `test_native_samples_and_explicit_downsampling@46` — `pytest`
- `test_mono_container_formats@72` — `pytest`
- `test_dataset_detects_byte_and_decoded_duplicates_and_label_conflicts@97` — `pytest`
- `test_cross_root_source_links_and_portable_manifest@115` — `pytest`
- `test_missing_source_provenance_uses_audio_instead_of_local_filename@133` — `pytest`
- `test_client_identity_and_automatic_split_grouping@143` — `pytest`
- `test_variants_keep_sources_and_realize_known_perturbations@159` — `pytest`
- `test_synthetic_fixture_contains_expected_ratio_and_all_classes@189` — `pytest`
- `test_duration_and_pitch_perturbations_are_independent@203` — `pytest`
- `test_provenance_requires_declaration_or_original_common_voice_metadata@216` — `pytest`
- `test_declared_provenance_and_explicit_background_do_not_infer_phoneme_meanings@238` — `pytest`
- `test_undeclared_empty_phoneme_and_cyclic_aliases_are_rejected@264` — `pytest`
- `test_dynamic_inventory_preserves_ipa_and_scales_through_two_hundred_classes@279` — `pytest`
- `test_adding_a_disjoint_root_expands_labels_without_changing_original_examples@290` — `pytest`
- `test_distinct_background_controls_have_no_labels_and_work_at_low_sample_rate@301` — `pytest`

### Apelanți auxiliari — `tests/test_distill.py`

- `test_recovers_weak_three_way_interaction_by_finite_search@13` — `pytest`
- `test_recovers_weak_three_way_interaction_by_finite_search.example@18` — A `t/test_distill:test_recovers_weak_three_way_interaction_by_finite_search:24,25`
- `test_frozen_symbolic_student_serialization_and_native_inference@38` — `pytest`
- `test_frozen_symbolic_student_serialization_and_native_inference.example@49` — A `t/test_distill:test_frozen_symbolic_student_serialization_and_native_inference:57,58`
- `test_train_only_selection_control_and_budget@76` — `pytest`
- `test_phase_trajectory_cross_resolution_distillation@110` — `pytest`
- `test_phase_trajectory_cross_resolution_distillation.data@120` — A `t/test_distill:test_phase_trajectory_cross_resolution_distillation:129,130`
- `test_discovers_weak_nonlinear_four_component_law_from_waveforms@142` — `pytest`
- `test_discovers_weak_nonlinear_four_component_law_from_waveforms.examples@157` — A `t/test_distill:test_discovers_weak_nonlinear_four_component_law_from_waveforms:179,182`

### Apelanți auxiliari — `tests/test_end_to_end.py`

- `one_torch_thread@15` — `pytest.fixture(scope='module', autouse=True)`
- `specimens@22` — A `h/remediere-2.6.1/twoclass:module:6 h/remediere-2.6.2/audit-cercetare/no_pcm:module:5 h/remediere-2.6.2/before_after:module:31 h/remediere-2.6.2/precision_probe:module:11 h/remediere-2.6.2/readonly_probe:module:38 h/remediere-2.6.2/timing:module:9 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:83,90 t/test_end_to_end:test_checkpoint_resume_is_exact:181 t/test_end_to_end:test_checkpoints_written_before_new_options_existed_still_resume:198 t/test_end_to_end:test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial:139 t/test_end_to_end:test_float32_precision_is_verified_against_float64:247 t/test_end_to_end:test_group_fit_equals_separate_fits_and_shares_inputs:431 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:465 t/test_end_to_end:test_group_fit_without_cache_is_identical:453 t/test_end_to_end:test_joint_cuda_matches_cpu_on_a_small_float64_fit:128 t/test_end_to_end:test_joint_gradient_follows_exact_fourier_ast_and_shared_law:65 t/test_end_to_end:test_micro_batch_accumulation_is_exact_for_every_term_and_gradient:315 t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective:357 t/test_end_to_end:test_monitor_evaluation_is_exact_for_any_chunk_size:400 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:216 t/test_end_to_end:test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume:505 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:337 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:101 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:270 t/test_end_to_end:test_training_trajectory_does_not_depend_on_the_micro_batch_size:384 t/test_hardware_remediation:_data:28 t/test_optimizer_audit:test_a_constant_decision_is_never_reported_as_converged:132 t/test_optimizer_audit:test_adaptive_budget_learning_rate_and_coverage_are_recorded:110 t/test_optimizer_audit:test_legacy_checkpoints_resume_only_under_their_own_schedule:151 t/test_optimizer_audit:test_no_restart_and_no_stop_before_the_epoch_gate:94 t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:59 t/test_optimizer_audit:test_restart_decay_is_applied_once:38 t/test_research_audit:_data:48` · H `h/etapa-3/checkpoint_compat:module:11` · I `h/remediere-2.6.2/audit-cercetare/no_pcm:module:2 h/remediere-2.6.2/before_after:module:10 h/remediere-2.6.2/precision_probe:module:5 h/remediere-2.6.2/readonly_probe:module:36 h/remediere-2.6.2/timing:module:7 t/test_hardware_remediation:module:19 t/test_optimizer_audit:module:18 t/test_research_audit:module:22`
- `formula@51` — A `h/remediere-2.6.1/diag:prepared:27 h/remediere-2.6.2/audit-cercetare/no_pcm:module:7 t/test_end_to_end:_group_formulas:419 t/test_end_to_end:_prepared:292 t/test_end_to_end:fit:58 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:95 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:467,473 t/test_end_to_end:test_optimizer_comparison_population_and_many_formulas:219 t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:100 t/test_research_audit:test_feature_methods_have_one_return_shape_each:140,142 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:79 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:72 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:115,119` · I `h/remediere-2.6.2/audit-cercetare/no_pcm:module:2 t/test_research_audit:module:22`
- `fit@56` — A `h/remediere-2.6.1/twoclass:module:7 h/remediere-2.6.2/before_after:module:33 h/remediere-2.6.2/precision_probe:module:12 h/remediere-2.6.2/readonly_probe:module:40,41,42 h/remediere-2.6.2/timing:module:10,15 t/test_end_to_end:test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers:86 t/test_end_to_end:test_checkpoint_resume_is_exact:183,185,186,193 t/test_end_to_end:test_checkpoints_written_before_new_options_existed_still_resume:200,202,208,212 t/test_end_to_end:test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial:140 t/test_end_to_end:test_float32_precision_is_verified_against_float64:248 t/test_end_to_end:test_joint_cuda_matches_cpu_on_a_small_float64_fit:130,131 t/test_end_to_end:test_joint_gradient_follows_exact_fourier_ast_and_shared_law:67 t/test_end_to_end:test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume:507,512,513 t/test_end_to_end:test_sampling_and_unsupported_ast_are_reported:102 t/test_end_to_end:test_spill_pool_streams_large_inputs_to_memory_mapped_rows:280,281 t/test_end_to_end:test_training_trajectory_does_not_depend_on_the_micro_batch_size:386,387 t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:84 t/test_hardware_remediation:test_auto_precision_keeps_training_bit_identical_when_float32_passes:93,94 t/test_hardware_remediation:test_auto_precision_rejects_float32_when_only_the_features_disagree:47 t/test_hardware_remediation:test_explicit_float32_is_kept_but_a_failed_probe_is_reported:56 t/test_hardware_remediation:test_joint_fit_accepts_read_only_inputs_everywhere:143 t/test_hardware_remediation:test_precision_probe_is_not_vacuous_at_the_zero_decision:37 t/test_optimizer_audit:test_a_constant_decision_is_never_reported_as_converged:134,141 t/test_optimizer_audit:test_adaptive_budget_learning_rate_and_coverage_are_recorded:111,112 t/test_optimizer_audit:test_legacy_checkpoints_resume_only_under_their_own_schedule:155,162,165 t/test_optimizer_audit:test_no_restart_and_no_stop_before_the_epoch_gate:95,103` · H `h/etapa-3/checkpoint_compat:module:16,19,21` · I `h/remediere-2.6.2/before_after:module:10 h/remediere-2.6.2/precision_probe:module:5 h/remediere-2.6.2/readonly_probe:module:36 h/remediere-2.6.2/timing:module:7 t/test_hardware_remediation:module:19 t/test_optimizer_audit:module:18`
- `test_joint_gradient_follows_exact_fourier_ast_and_shared_law@64` — `pytest`
- `test_alternating_law_roundtrip_causality_and_unknown_synthetic_speakers@82` — `pytest`
- `test_sampling_and_unsupported_ast_are_reported@100` — `pytest`
- `test_direct_tapered_pcm_matches_each_causal_fourier_position@113` — `pytest`
- `test_joint_cuda_matches_cpu_on_a_small_float64_fit@127` — `pytest`
- `test_epoch_sampling_uses_every_observation_and_never_returns_worse_than_initial@138` — `pytest`
- `test_all_rows_are_visited_with_record_preserving_batches@154` — `pytest`
- `test_checkpoint_resume_is_exact@180` — `pytest`
- `test_checkpoints_written_before_new_options_existed_still_resume@196` — `pytest`
- `test_optimizer_comparison_population_and_many_formulas@215` — `pytest`
- `test_cubic_interpolation_is_exact_on_grid_and_c1_in_position@232` — `pytest`
- `test_float32_precision_is_verified_against_float64@246` — `pytest`
- `test_representation_report_detects_separation_and_speaker_leakage@255` — `pytest`
- `test_spill_pool_streams_large_inputs_to_memory_mapped_rows@267` — `pytest`
- `_prepared@288` — A `t/test_end_to_end:test_micro_batch_accumulation_is_exact_for_every_term_and_gradient:316 t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective:358 t/test_end_to_end:test_monitor_evaluation_is_exact_for_any_chunk_size:401 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:338 t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:60 t/test_optimizer_audit:test_restart_decay_is_applied_once:39` · I `t/test_optimizer_audit:module:18`
- `_non_trivial_state@299` — A `t/test_end_to_end:test_micro_batch_accumulation_is_exact_for_every_term_and_gradient:318 t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective:360`
- `_objective_and_gradient@307` — A `t/test_end_to_end:test_micro_batch_accumulation_is_exact_for_every_term_and_gradient:320,327 t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective:362 t/test_end_to_end:test_previous_per_micro_batch_averaging_is_detected_as_wrong:341`
- `test_micro_batch_accumulation_is_exact_for_every_term_and_gradient@314` — `pytest`
- `test_previous_per_micro_batch_averaging_is_detected_as_wrong@336` — `pytest`
- `test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective@356` — `pytest`
- `test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective.shifted@369` — A `t/test_end_to_end:test_micro_batched_gradient_matches_finite_differences_of_the_full_batch_objective:379`
- `test_training_trajectory_does_not_depend_on_the_micro_batch_size@383` — `pytest`
- `test_monitor_evaluation_is_exact_for_any_chunk_size@399` — `pytest`
- `_group_formulas@416` — A `t/test_end_to_end:test_group_fit_equals_separate_fits_and_shares_inputs:432 t/test_end_to_end:test_group_fit_without_cache_is_identical:454`
- `_fit_many@422` — A `t/test_end_to_end:test_group_fit_equals_separate_fits_and_shares_inputs:434,436 t/test_end_to_end:test_group_fit_isolates_a_formula_outside_its_domain:470,471,473 t/test_end_to_end:test_group_fit_without_cache_is_identical:456,457`
- `test_group_fit_equals_separate_fits_and_shares_inputs@430` — `pytest`
- `test_group_fit_without_cache_is_identical@452` — `pytest`
- `test_group_fit_isolates_a_formula_outside_its_domain@464` — `pytest`
- `test_worst_pair_terms_lie_between_mean_and_maximum_and_target_the_confused_pair@477` — `pytest`
- `test_parameter_averaging_is_scored_by_the_monitor_and_survives_resume@504` — `pytest`

### Apelanți auxiliari — `tests/test_export.py`

- `_rule@19` — A `t/test_export:_model:34,38 t/test_export:test_aligned_causal_terms_survive_export:227 t/test_export:test_fixed_point_certification_and_integer_evaluation:135 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:171 t/test_export:test_joint_law_roundtrip_and_explicit_native_rejection:306 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:356 t/test_export:test_native_projection_of_multiple_scalar_terms:321 t/test_export:test_startup_windows_are_not_transformed_and_domain_error_abstains:274`
- `_model@29` — A `h/remediere-2.6.2/readonly_probe:module:45,49 t/test_export:test_artifact_policy_requires_explicit_experiment_or_independent_validation:288 t/test_export:test_cli_stream_pcm16:245 t/test_export:test_compiled_scores_equal_python:92 t/test_export:test_fixed_point_certification_and_integer_evaluation:165 t/test_export:test_native_scope_is_checked:195 t/test_export:test_round_trip:64 t/test_export:test_stream_positions_causality_and_chunk_invariance:42 t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:200 t/test_hardware_remediation:test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console:171` · I `h/remediere-2.6.2/readonly_probe:module:43 t/test_hardware_remediation:test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console:168`
- `test_stream_positions_causality_and_chunk_invariance@41` — `pytest`
- `test_round_trip@63` — `pytest`
- `_compile@79` — A `t/test_export:test_compiled_scores_equal_python:95 t/test_export:test_fixed_point_certification_and_integer_evaluation:137 t/test_export:test_fixed_point_folds_the_full_scale_input_convention:174 t/test_export:test_native_phase_trajectory_wrap_and_mixed_types:359 t/test_export:test_native_projection_of_multiple_scalar_terms:331`
- `test_compiled_scores_equal_python@91` — `pytest`
- `test_fixed_point_certification_and_integer_evaluation@131` — `pytest`
- `test_fixed_point_folds_the_full_scale_input_convention@168` — `pytest`
- `test_native_scope_is_checked@193` — `pytest`
- `test_stream_reuses_causal_rows_and_retries_smaller_blocks@199` — `pytest`
- `test_stream_reuses_causal_rows_and_retries_smaller_blocks.bounded@204` — R `t/test_export:test_stream_reuses_causal_rows_and_retries_smaller_blocks:209`
- `test_aligned_causal_terms_survive_export@220` — `pytest`
- `test_cli_stream_pcm16@241` — `pytest`
- `test_history_unknown_and_ambiguity_have_distinct_statuses@257` — `pytest`
- `test_startup_windows_are_not_transformed_and_domain_error_abstains@272` — `pytest`
- `test_artifact_policy_requires_explicit_experiment_or_independent_validation@287` — `pytest`
- `test_joint_law_roundtrip_and_explicit_native_rejection@302` — `pytest`
- `test_native_projection_of_multiple_scalar_terms@318` — `pytest`
- `test_native_phase_trajectory_wrap_and_mixed_types@352` — `pytest`

### Apelanți auxiliari — `tests/test_features.py`

- `FeatureTests@10` — —
- `FeatureTests.setUp@11` — `protocol unittest.setUp`
- `FeatureTests.test_validity_counts_real_samples_per_required_window@15` — `unittest.TestCase / pytest`
- `FeatureTests.test_per_sample_grid_and_nominal_grid_need_no_transforms@34` — `unittest.TestCase / pytest`
- `FeatureTests.test_phase_vocoder_frequency_tracks_known_off_bin_tone_causally@46` — `unittest.TestCase / pytest`
- `FeatureTests.test_adaptive_activity_views_retain_original_coefficients@63` — `unittest.TestCase / pytest`
- `FeatureTests.test_activity_events_report_trailing_and_total_duration_separately@86` — `unittest.TestCase / pytest`
- `FeatureTests.test_resident_device_matches_cpu_without_host_fft_download@98` — `unittest.TestCase / pytest`

### Apelanți auxiliari — `tests/test_fourier.py`

- `FourierTests@18` — —
- `FourierTests.setUp@19` — `protocol unittest.setUp`
- `FourierTests.test_fft_inverse_and_complete_conjugate_spectrum@23` — `unittest.TestCase / pytest`
- `FourierTests.test_stft_all_windows_preserve_native_multichannel_audio@31` — `unittest.TestCase / pytest`
- `FourierTests.test_inverse_reports_noninvertible_window_grid@43` — `unittest.TestCase / pytest`
- `FourierTests.test_pcm_recovery_and_precision_are_experimentally_checked@48` — `unittest.TestCase / pytest`
- `FourierTests.test_dual_reuses_raw_complex_rows_and_respects_hop@59` — `unittest.TestCase / pytest`
- `FourierTests.test_cache_invalidates_for_audio_window_and_origin@71` — `unittest.TestCase / pytest`
- `FourierTests.test_causal_frame_never_reads_future_samples@83` — `unittest.TestCase / pytest`
- `FourierTests.test_observed_frequency_and_raw_phase_are_retained@95` — `unittest.TestCase / pytest`
- `FourierTests.test_rectangular_incremental_and_direct_match@107` — `unittest.TestCase / pytest`
- `FourierTests.test_memory_limit_partitions_full_spectrum_into_reusable_tiles@120` — `unittest.TestCase / pytest`
- `FourierTests.test_partitioned_dual_matches_full_grids_without_recomputing_overlap@132` — `unittest.TestCase / pytest`
- `FourierTests.test_physical_frequency_lookup_changes_bin_across_resolutions@142` — `unittest.TestCase / pytest`
- `FourierTests.test_oom_retry_preserves_every_row_once@150` — `unittest.TestCase / pytest`
- `FourierTests.test_oom_retry_preserves_every_row_once.compute@153` — A `t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:162` · R `t/test_fourier:FourierTests.test_oom_retry_preserves_every_row_once:158`
- `FourierTests.test_window_search_visits_every_length_and_resumes@168` — `unittest.TestCase / pytest`
- `FourierTests.test_cpu_automatic_benchmark_reports_measured_batch_rate@176` — `unittest.TestCase / pytest`
- `FourierTests.test_cuda_matches_cpu_when_hardware_is_available@183` — `unittest.TestCase / pytest`

### Apelanți auxiliari — `tests/test_fusion.py`

- `_reference_decide_status@9` — A `t/test_fusion:test_fused_decision_kernel_equals_the_row_rule:75`
- `_rule@47` — A `t/test_fusion:test_fused_decision_kernel_equals_the_row_rule:68 t/test_fusion:test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes:83`
- `_scores@54` — A `t/test_fusion:test_fused_decision_kernel_equals_the_row_rule:69`
- `test_fused_decision_kernel_equals_the_row_rule@65` — `pytest`
- `test_fused_decision_kernel_handles_empty_and_rejects_bad_shapes@81` — `pytest`
- `_reference_totals@93` — A `t/test_fusion:test_fused_summary_accumulation_is_bit_identical:159`
- `test_fused_summary_accumulation_is_bit_identical@144` — `pytest`
- `_reference_frames@169` — A `t/test_fusion:test_fused_frame_builder_is_bit_identical:196`
- `test_fused_frame_builder_is_bit_identical@181` — `pytest`

### Apelanți auxiliari — `tests/test_gradient_audit.py`

- `one_torch_thread@15` — `pytest.fixture(scope='module', autouse=True)`
- `specimens@25` — A `t/test_gradient_audit:test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training:163 t/test_gradient_audit:test_gradient_verification_never_changes_the_trained_coefficients:252 t/test_gradient_audit:test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes:113 t/test_gradient_audit:test_verification_restores_every_coefficient_bit_for_bit:150`
- `formula@51` — A `t/test_gradient_audit:prepared:61 t/test_gradient_audit:test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training:165 t/test_gradient_audit:test_gradient_verification_never_changes_the_trained_coefficients:255`
- `prepared@59` — A `t/test_gradient_audit:test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes:113 t/test_gradient_audit:test_verification_restores_every_coefficient_bit_for_bit:150`
- `test_tied_extreme_is_exact_and_shares_the_subgradient_between_ties@67` — `pytest`
- `test_tied_extreme_subgradient_does_not_depend_on_class_order@98` — `pytest`
- `test_separation_subgradient_at_the_zero_decision_is_symmetric_over_balanced_classes@112` — `pytest`
- `test_directional_comparison_separates_kinks_from_wrong_gradients@125` — `pytest`
- `test_directional_comparison_separates_kinks_from_wrong_gradients.smooth@126` (lambda numită) — R `t/test_gradient_audit:test_directional_comparison_separates_kinks_from_wrong_gradients:127,129`
- `test_directional_comparison_separates_kinks_from_wrong_gradients.kink@131` (lambda numită) — R `t/test_gradient_audit:test_directional_comparison_separates_kinks_from_wrong_gradients:133`
- `test_directional_comparison_separates_kinks_from_wrong_gradients.steep@136` (lambda numită) — R `t/test_gradient_audit:test_directional_comparison_separates_kinks_from_wrong_gradients:137`
- `test_directional_comparison_separates_kinks_from_wrong_gradients.bend@141` (lambda numită) — R `t/test_gradient_audit:test_directional_comparison_separates_kinks_from_wrong_gradients:142,145`
- `test_verification_restores_every_coefficient_bit_for_bit@149` — `pytest`
- `test_gradient_is_verified_at_ties_at_a_differentiable_point_and_after_training@162` — `pytest`
- `test_false_positive_is_never_accepted_even_with_full_sensitivity@186` — `pytest`
- `test_false_positive_is_never_accepted_even_with_full_sensitivity.row@191` — A `t/test_gradient_audit:test_false_positive_is_never_accepted_even_with_full_sensitivity:196,203`
- `test_pair_report_exposes_a_weakest_pair_hidden_by_a_better_average@217` — `pytest`
- `test_pair_aggregation_option_lies_between_mean_and_worst_pair@233` — `pytest`
- `test_gradient_verification_never_changes_the_trained_coefficients@250` — `pytest`

### Apelanți auxiliari — `tests/test_hardware_remediation.py`

- `_data@27` — A `t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:84 t/test_hardware_remediation:test_auto_precision_keeps_training_bit_identical_when_float32_passes:93,94 t/test_hardware_remediation:test_auto_precision_rejects_float32_when_only_the_features_disagree:47 t/test_hardware_remediation:test_explicit_float32_is_kept_but_a_failed_probe_is_reported:56 t/test_hardware_remediation:test_joint_fit_accepts_read_only_inputs_everywhere:135 t/test_hardware_remediation:test_precision_probe_is_not_vacuous_at_the_zero_decision:37`
- `test_precision_probe_is_not_vacuous_at_the_zero_decision@35` — `pytest`
- `test_auto_precision_rejects_float32_when_only_the_features_disagree@44` — `pytest`
- `test_explicit_float32_is_kept_but_a_failed_probe_is_reported@54` — `pytest`
- `test_auto_precision_is_verified_again_at_the_selected_coefficients@61` — `pytest`
- `test_auto_precision_is_verified_again_at_the_selected_coefficients.probe@66` — R `t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:73`
- `test_auto_precision_is_verified_again_at_the_selected_coefficients.spy@77` — R `t/test_hardware_remediation:test_auto_precision_is_verified_again_at_the_selected_coefficients:83`
- `test_auto_precision_keeps_training_bit_identical_when_float32_passes@91` — `pytest`
- `_store@105` — A `t/test_hardware_remediation:test_device_copies_of_read_only_arrays_never_alias_and_never_warn:119`
- `test_device_copies_of_read_only_arrays_never_alias_and_never_warn@112` — `pytest`
- `test_joint_fit_accepts_read_only_inputs_everywhere@134` — `pytest`
- `test_utf8_streams_reconfigure_a_windows_code_page@151` — `pytest`
- `test_cli_writes_ipa_labels_as_utf8_on_a_cp1252_console@166` — `pytest`

### Apelanți auxiliari — `tests/test_incremental.py`

- `_rfft@12` — A `t/test_incremental:_direct:17` · R `t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:91 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:70 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:54`
- `_direct@16` — A `t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:93 t/test_incremental:test_failed_checks_fall_back_to_direct_transforms:74 t/test_incremental:test_incremental_run_matches_direct_fft_for_every_window_hop_and_length:55`
- `test_spectral_kernels_are_exact_for_cosine_windows_and_absent_otherwise@25` — `pytest`
- `test_incremental_run_matches_direct_fft_for_every_window_hop_and_length@39` — `pytest`
- `test_failed_checks_fall_back_to_direct_transforms@66` — `pytest`
- `test_corrupted_recurrence_is_detected_and_repaired@77` — `pytest`
- `test_corrupted_recurrence_is_detected_and_repaired.corrupted@81` — R `t/test_incremental:test_corrupted_recurrence_is_detected_and_repaired:87`
- `test_uniform_runs_partition_sorted_positions@97` — `pytest`
- `test_engine_sliding_matches_batched_including_edges_gaps_channels_and_integers@107` — `pytest`
- `test_auto_policy_measures_once_and_never_uses_a_slower_path@134` — `pytest`
- `test_short_runs_and_cuda_requests_keep_the_direct_fft@160` — `pytest`
- `test_doctor_reports_incremental_fourier_on_the_cpu@174` — `pytest`
- `test_spectrum_command_accepts_the_incremental_algorithm@184` — `pytest`

### Apelanți auxiliari — `tests/test_integrity.py`

- `test_integer_pcm_scaling_is_exactly_invertible@17` — `pytest`
- `test_wav_fft_and_stft_reconstruct_the_original_samples@27` — `pytest`
- `test_verify_command_reports_exact_integer_recovery_in_full_scale@51` — `pytest`
- `test_overlapping_phonemes_are_two_labels_not_a_combined_class@62` — `pytest`
- `test_new_class_extends_the_vocabulary_without_code_changes@76` — `pytest`

### Apelanți auxiliari — `tests/test_invariance.py`

- `_corpus@6` — A `t/test_invariance:test_an_invariant_relation_is_verified_without_a_classifier:23 t/test_invariance:test_constant_outputs_and_a_single_speaker_are_reported_not_verified:59 t/test_invariance:test_labels_unrelated_to_the_outputs_fail_the_recording_permutation_test:42 t/test_invariance:test_multi_label_and_nonfinite_rows_are_excluded_and_complex_outputs_are_split:49 t/test_invariance:test_speaker_identity_is_not_mistaken_for_a_phonetic_invariant:34`
- `test_an_invariant_relation_is_verified_without_a_classifier@22` — `pytest`
- `test_speaker_identity_is_not_mistaken_for_a_phonetic_invariant@32` — `pytest`
- `test_labels_unrelated_to_the_outputs_fail_the_recording_permutation_test@40` — `pytest`
- `test_multi_label_and_nonfinite_rows_are_excluded_and_complex_outputs_are_split@48` — `pytest`
- `test_constant_outputs_and_a_single_speaker_are_reported_not_verified@58` — `pytest`

### Apelanți auxiliari — `tests/test_maxwell.py`

- `test_m1000m_profile_follows_the_maxwell_capabilities@28` — `pytest`
- `test_kernel_images_and_toolkits_that_cannot_run_on_maxwell_are_detected@46` — `pytest`
- `_fake_torch_cuda@62` — A `t/test_maxwell:test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile:87 t/test_maxwell:test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly:76`
- `test_pytorch_build_without_maxwell_kernels_falls_back_or_fails_clearly@73` — `pytest`
- `test_pytorch_build_with_maxwell_kernels_selects_the_device_and_its_profile@84` — `pytest`
- `_fake_cupy@101` — A `t/test_maxwell:test_cupy_built_for_cuda_13_is_not_used_on_maxwell:113,119`
- `_fake_cupy.device@106` (lambda numită) — R `t/test_maxwell:_fake_cupy:107`
- `test_cupy_built_for_cuda_13_is_not_used_on_maxwell@112` — `pytest`
- `_Event@125` — R `t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:220 t/test_maxwell:test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied:191 t/test_maxwell:test_the_staging_check_detects_the_previous_unsynchronized_reuse:198`
- `_Event.__init__@126` — —
- `_Event.record@129` — —
- `_Event.query@132` — —
- `_Event.synchronize@135` — —
- `_Stream@139` — A `t/test_maxwell:_fake_cuda_namespace:149,150 t/test_maxwell:_staging_run:175`
- `_Stream.wait_stream@140` — —
- `_fake_cuda_namespace@144` — A `t/test_maxwell:_staging_run:174 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:232`
- `_fake_cuda_namespace.stream@146` — R `t/test_maxwell:_fake_cuda_namespace:149`
- `_TorchProxy@153` — A `t/test_maxwell:_staging_run:174 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:234`
- `_TorchProxy.__init__@154` — P `t/test_maxwell:_staging_run:174 t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:234`
- `_TorchProxy.__getattr__@157` — —
- `_staging_run@161` — A `t/test_maxwell:test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied:191 t/test_maxwell:test_the_staging_check_detects_the_previous_unsynchronized_reuse:202`
- `test_pinned_double_buffer_never_overwrites_a_slot_still_being_copied@190` — `pytest`
- `test_the_staging_check_detects_the_previous_unsynchronized_reuse@197` — `pytest`
- `test_the_staging_check_detects_the_previous_unsynchronized_reuse.NoWait@198` — R `t/test_maxwell:test_the_staging_check_detects_the_previous_unsynchronized_reuse:202`
- `test_the_staging_check_detects_the_previous_unsynchronized_reuse.NoWait.synchronize@199` — —
- `test_doctor_without_cuda_records_no_verdict@206` — `pytest`
- `test_doctor_checks_run_end_to_end_with_a_simulated_device@216` — `pytest`
- `test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent@220` — R `t/test_maxwell:test_doctor_checks_run_end_to_end_with_a_simulated_device:232`
- `test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.__init__@221` — —
- `test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.record@225` — —
- `test_doctor_checks_run_end_to_end_with_a_simulated_device.TimedEvent.elapsed_time@229` — —

### Apelanți auxiliari — `tests/test_optimize.py`

- `test_model_gradient_matches_finite_differences_with_groups@21` — `pytest`
- `test_bounded_projected_and_derivative_free_optimization@44` — `pytest`
- `test_bounded_projected_and_derivative_free_optimization.loss@45` — R `t/test_optimize:test_bounded_projected_and_derivative_free_optimization:52`
- `test_bounded_projected_and_derivative_free_optimization.gradient@48` — R `t/test_optimize:test_bounded_projected_and_derivative_free_optimization:51`
- `test_decision_rule_accepts_complex_tensors_and_rejects_constant_features@56` — `pytest`
- `test_alignment_changes_coordinates_without_rewriting_spectrum@72` — `pytest`
- `test_evolution_resume_preserves_rng_and_weak_parents@93` — `pytest`
- `test_formula_ast_parameters_learn_from_multichannel_relationship@111` — `pytest`
- `test_worst_pair_objective_has_the_exact_gradient_and_targets_the_confused_pair@127` — `pytest`

### Apelanți auxiliari — `tests/test_optimizer_audit.py`

- `one_torch_thread@22` — `pytest.fixture(scope='module', autouse=True)`
- `_state@29` — A `t/test_optimizer_audit:test_nonfinite_rollback_halves_the_rate_once:62 t/test_optimizer_audit:test_restart_decay_is_applied_once:42`
- `test_restart_decay_is_applied_once@35` — `pytest`
- `test_nonfinite_rollback_halves_the_rate_once@56` — `pytest`
- `test_complex_outputs_get_a_quadratic_decision_by_default@70` — `pytest`
- `test_random_phase_classes_need_the_quadratic_decision@82` — `pytest`
- `test_no_restart_and_no_stop_before_the_epoch_gate@93` — `pytest`
- `test_adaptive_budget_learning_rate_and_coverage_are_recorded@109` — `pytest`
- `test_a_constant_decision_is_never_reported_as_converged@131` — `pytest`
- `test_legacy_checkpoints_resume_only_under_their_own_schedule@150` — `pytest`
- `test_many_classes_learn_a_useful_decision@169` — `pytest`
- `test_non_informative_data_does_not_produce_a_useful_decision@178` — `pytest`
- `test_optimization_status_keeps_failures_apart_from_rejections@185` — `pytest`
- `test_decision_diagnostics_separate_argmax_from_the_strict_rule@205` — `pytest`
- `test_decision_diagnostics_separate_argmax_from_the_strict_rule.item@208` — A `t/test_optimizer_audit:test_decision_diagnostics_separate_argmax_from_the_strict_rule:214,215`
- `test_journal_refuses_another_algorithm_revision@224` — `pytest`
- `test_reports_are_appended_during_the_run@235` — `pytest`

### Apelanți auxiliari — `tests/test_pipeline.py`

- `test_cli_research_checkpoint_and_independent_stream@15` — `pytest`
- `test_cli_research_checkpoint_and_independent_stream.run@21` — A `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:26,48,62,85,93,105,108,116,129,140,143,148`
- `test_cli_research_checkpoint_and_independent_stream.checked_inputs@36` — R `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:44`
- `test_cli_research_checkpoint_and_independent_stream.checked_predict@40` — R `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:45`
- `test_cli_research_checkpoint_and_independent_stream.replace_one_sample@133` — A `t/test_pipeline:test_cli_research_checkpoint_and_independent_stream:139,146`
- `test_replay_fits_new_unicode_inventory@156` — `pytest`
- `test_gradient_and_recognizer_sizes_from_classes@182` — `pytest`
- `test_long_formula_on_short_clips_cannot_learn_padding@200` — `pytest`
- `test_unrelated_waveforms_have_no_accepted_invariant_and_row_order_is_immaterial@218` — `pytest`
- `test_pipeline_autotuner_returns_measured_bounds@248` — `pytest`
- `test_joint_research_fits_formulas_of_one_terminal_set_together@258` — `pytest`
- `_noise_corpus@288` — A `t/test_pipeline:test_invariance_is_verified_before_the_classifier_and_can_gate_formulas:305`
- `test_invariance_is_verified_before_the_classifier_and_can_gate_formulas@303` — `pytest`
- `test_command_line_mappings_survive_powershell_quote_stripping@328` — `pytest`

### Apelanți auxiliari — `tests/test_pipeline_overlap.py`

- `test_prefetcher_keeps_order_works_ahead_and_raises_in_place@25` — `pytest`
- `test_prefetcher_keeps_order_works_ahead_and_raises_in_place.work@28` — R `t/test_pipeline_overlap:test_prefetcher_keeps_order_works_ahead_and_raises_in_place:35`
- `test_prefetcher_closed_early_stops_producing@45` — `pytest`
- `test_prefetcher_closed_early_stops_producing.work@49` — R `t/test_pipeline_overlap:test_prefetcher_closed_early_stops_producing:54`
- `test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop@61` — `pytest`
- `test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop.compute@62` — A `t/test_pipeline_overlap:test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop:72,81` · R `t/test_pipeline_overlap:test_pipelined_batches_commit_in_order_and_back_off_like_the_sequential_loop:68`
- `_samples@84` — A `t/test_pipeline_overlap:test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged:209 t/test_pipeline_overlap:test_cuda_streamed_fft_equals_the_sequential_and_cpu_results:96 t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:124 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:188 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:145 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:133`
- `_engine@89` — A `t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:126 t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:192 t/test_pipeline_overlap:test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row:148 t/test_pipeline_overlap:test_two_devices_alternate_batches_with_identical_results:136`
- `test_cuda_streamed_fft_equals_the_sequential_and_cpu_results@95` — `pytest`
- `test_cuda_streamed_fft_is_correct_only_because_it_waits@112` — `pytest`
- `test_cuda_streamed_fft_is_correct_only_because_it_waits.Lazy@114` — R `t/test_pipeline_overlap:test_cuda_streamed_fft_is_correct_only_because_it_waits:123`
- `test_cuda_streamed_fft_is_correct_only_because_it_waits.Lazy.synchronize@115` — —
- `test_cuda_streamed_fft_is_correct_only_because_it_waits.Lazy.done@119` — —
- `test_two_devices_alternate_batches_with_identical_results@132` — `pytest`
- `test_out_of_memory_inside_the_stream_halves_the_batch_and_keeps_every_row@144` — `pytest`
- `test_a_slot_is_rewritten_only_after_its_copy_completed@155` — `pytest`
- `test_event_completion_is_read_through_both_event_apis@172` — `pytest`
- `test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download@187` — `pytest`
- `test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download.Broken@199` — A `t/test_pipeline_overlap:test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download:205`
- `test_old_cupy_without_the_blocking_argument_falls_back_to_a_blocking_download.Broken.get@200` — —
- `test_cpu_overlap_gives_identical_spectra_and_research_is_unchanged@208` — `pytest`
- `test_research_results_do_not_depend_on_the_pipeline@220` — `pytest`
- `test_doctor_measures_the_pipeline_on_a_simulated_device@256` — `pytest`

### Apelanți auxiliari — `tests/test_research_audit.py`

- `one_torch_thread@40` — `pytest.fixture(scope='module', autouse=True)`
- `_data@47` — A `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:100,104,108 t/test_research_audit:test_feature_methods_have_one_return_shape_each:138 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:79 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:72 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:112`
- `_spectral_only@51` — A `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:100,104,108 t/test_research_audit:test_feature_methods_have_one_return_shape_each:140 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:79 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:72 t/test_research_audit:test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks:119`
- `_assert_verified@59` — A `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:102 t/test_research_audit:test_fit_joint_many_verifies_gradients_without_time_frames:84 t/test_research_audit:test_fit_joint_verifies_gradients_without_time_frames:73`
- `test_fit_joint_verifies_gradients_without_time_frames@71` — `pytest`
- `test_fit_joint_many_verifies_gradients_without_time_frames@77` — `pytest`
- `test_a_defect_in_one_formula_is_isolated_from_the_group@87` — `pytest`
- `test_a_defect_in_one_formula_is_isolated_from_the_group.selective@93` — R `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group:98`
- `test_gradient_verification_with_and_without_pcm_check_the_same_spectral_blocks@111` — `pytest`
- `test_feature_methods_have_one_return_shape_each@125` — `pytest`
- `test_feature_methods_have_one_return_shape_each.spy@130` — R `t/test_research_audit:test_feature_methods_have_one_return_shape_each:137`
- `test_inputs_with_validity_always_returns_a_pair@153` — `pytest`
- `test_stats_delta_accepts_counters_that_appear_during_the_run@172` — `pytest`
- `test_journal_accumulates_new_counters_and_keeps_maxima@183` — `pytest`
- `_corpus@194` — A `t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:231 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:313 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:381 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:420 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:330`
- `_joint@206` — A `t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:315 t/test_research_audit:test_research_on_the_simulated_cuda_device_has_no_software_errors:421 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:335`
- `_counting_launches@212` — A `t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:239`
- `_counting_launches.evaluate_group@216` — R `t/test_research_audit:_counting_launches:222`
- `_discover@225` — A `t/test_research_audit:test_counters_appearing_mid_research_are_journaled_and_resumed:234,240,252 t/test_research_audit:test_joint_research_without_pcm_frames_verifies_gradients_on_cpu:315 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:393 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:335,361`
- `test_counters_appearing_mid_research_are_journaled_and_resumed@230` — `pytest`
- `_raise_bug@261` — A `t/test_research_audit:test_a_defect_in_one_formula_is_isolated_from_the_group.selective:95 t/test_research_audit:test_record_failure_separates_defects_from_rejections:293 t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect.model:389`
- `test_record_failure_separates_defects_from_rejections@265` — `pytest`
- `_break_joint_gradient_checks@302` — A `t/test_research_audit:test_doctor_research_check_fails_on_a_software_error:472 t/test_research_audit:test_systematic_defect_stops_the_research_and_retry_reevaluates:332`
- `_break_joint_gradient_checks.broken@304` — R `t/test_research_audit:_break_joint_gradient_checks:308`
- `test_joint_research_without_pcm_frames_verifies_gradients_on_cpu@311` — `pytest`
- `test_systematic_defect_stops_the_research_and_retry_reevaluates@329` — `pytest`
- `test_replay_filter_reevaluates_only_formulas_failed_by_a_defect@380` — `pytest`
- `test_replay_filter_reevaluates_only_formulas_failed_by_a_defect.model@386` — R `t/test_research_audit:test_replay_filter_reevaluates_only_formulas_failed_by_a_defect:392`
- `test_research_on_the_simulated_cuda_device_has_no_software_errors@418` — `pytest`
- `test_doctor_checks_the_complete_research_path_on_the_simulated_device@455` — `pytest`
- `test_doctor_research_check_fails_on_a_software_error@469` — `pytest`

### Apelanți auxiliari — `tests/test_simplify.py`

- `n@10` — A `t/test_simplify:module:15,16,17,18,19,20,21,22,23,24,25 t/test_simplify:test_algebraic_rules_are_reported_but_not_exact:35,38 t/test_simplify:test_fingerprint_separates_different_formulas_and_matches_equivalent_ones:49,50,51 t/test_simplify:test_non_identities_are_not_rewritten_and_are_detected:43,45`
- `test_exact_rules_are_bit_identical@27` — `pytest`
- `test_algebraic_rules_are_reported_but_not_exact@34` — `pytest`
- `test_non_identities_are_not_rewritten_and_are_detected@42` — `pytest`
- `test_fingerprint_separates_different_formulas_and_matches_equivalent_ones@48` — `pytest`
- `test_every_exact_simplification_of_the_grammar_stays_in_the_grammar@55` — `pytest`

### Apelanți auxiliari — `tests/test_stage_b.py`

- `_pcm@23` — A `t/test_stage_b:_segment:38 t/test_stage_b:_wav:187 t/test_stage_b:common_voice:50 t/test_stage_b:test_compressed_clips_are_decoded_at_their_native_rate_and_matched:177 t/test_stage_b:test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers:324 t/test_stage_b:test_declared_split_conflicts_are_reported_by_the_audit:339 t/test_stage_b:test_research_journal_records_what_speaker_means:387 t/test_stage_b:test_speaker_unit_declarations_and_weakest_alias:355`
- `_write_table@27` — A `t/test_stage_b:common_voice:53,57,74,75 t/test_stage_b:esc50:198 t/test_stage_b:test_common_voice_tables_index_clip_stems_and_report_contradictions:85,89 t/test_stage_b:test_conflicting_evidence_and_existing_client_ids_are_conflicts:124 t/test_stage_b:test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers:326 t/test_stage_b:test_declared_split_conflicts_are_reported_by_the_audit:342,343 t/test_stage_b:test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences:232,234 t/test_stage_b:test_research_journal_records_what_speaker_means:389 t/test_stage_b:test_speaker_unit_declarations_and_weakest_alias:357,360`
- `_segment@35` — A `t/test_stage_b:common_voice:71`
- `common_voice@42` — F `t/test_stage_b:test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons:131 t/test_stage_b:test_audio_matching_links_the_remaining_segments_uniquely:106 t/test_stage_b:test_cli_stage_b_commands:365 t/test_stage_b:test_common_voice_tables_index_clip_stems_and_report_contradictions:80 t/test_stage_b:test_compressed_clips_are_decoded_at_their_native_rate_and_matched:168 t/test_stage_b:test_conflicting_evidence_and_existing_client_ids_are_conflicts:122 t/test_stage_b:test_identical_candidate_clips_are_an_ambiguous_match_not_a_choice:115 t/test_stage_b:test_textual_evidence_links_segments_without_inventing_identities:93 t/test_stage_b:test_unlinked_segments_can_be_declared_source_recordings:148` · `pytest.fixture`
- `test_common_voice_tables_index_clip_stems_and_report_contradictions@80` — `pytest`
- `test_textual_evidence_links_segments_without_inventing_identities@93` — `pytest`
- `test_audio_matching_links_the_remaining_segments_uniquely@106` — `pytest`
- `test_identical_candidate_clips_are_an_ambiguous_match_not_a_choice@115` — `pytest`
- `test_conflicting_evidence_and_existing_client_ids_are_conflicts@122` — `pytest`
- `test_apply_writes_client_ids_with_backup_and_the_loader_uses_persons@131` — `pytest`
- `test_unlinked_segments_can_be_declared_source_recordings@148` — `pytest`
- `test_best_alignment_finds_the_offset_and_rejects_unrelated_audio@159` — `pytest`
- `test_compressed_clips_are_decoded_at_their_native_rate_and_matched@168` — `pytest`
- `_wav@185` — A `t/test_stage_b:esc50:197 t/test_stage_b:test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences:244,245 t/test_stage_b:test_musan_imports_noise_and_vocal_free_music_only:261 t/test_stage_b:test_own_recordings_chunking_resampling_and_incremental_update:275,276,286`
- `esc50@191` — F `t/test_stage_b:test_cli_stage_b_commands:365 t/test_stage_b:test_dataset_audit_reports_units_negatives_bounds_and_previous_use:297 t/test_stage_b:test_esc50_requires_the_licence_and_keeps_groups_inside_one_role:203 t/test_stage_b:test_human_vocal_sounds_are_an_explicit_separate_group:218` · `pytest.fixture`
- `test_esc50_requires_the_licence_and_keeps_groups_inside_one_role@203` — `pytest`
- `test_human_vocal_sounds_are_an_explicit_separate_group@218` — `pytest`
- `test_fsd50k_excludes_speech_labels_and_unaccepted_clip_licences@226` — `pytest`
- `test_musan_imports_noise_and_vocal_free_music_only@257` — `pytest`
- `test_own_recordings_chunking_resampling_and_incremental_update@273` — `pytest`
- `test_dataset_audit_reports_units_negatives_bounds_and_previous_use@297` — `pytest`
- `test_dataset_audit_without_persons_reports_source_recordings_and_keeps_outliers@318` — `pytest`
- `test_declared_split_conflicts_are_reported_by_the_audit@334` — `pytest`
- `test_speaker_unit_declarations_and_weakest_alias@350` — `pytest`
- `test_cli_stage_b_commands@365` — `pytest`
- `test_research_journal_records_what_speaker_means@378` — `pytest`

### Apelanți auxiliari — `tests/test_stage_b_fixes.py`

- `_pcm@19` — A `t/test_stage_b_fixes:_corpus:56 t/test_stage_b_fixes:_noise:262 t/test_stage_b_fixes:_speech_corpus:381 t/test_stage_b_fixes:built:173 t/test_stage_b_fixes:cv:45 t/test_stage_b_fixes:test_converted_audio_and_overlapping_cuts_are_not_independent:428 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:472 t/test_stage_b_fixes:test_short_segments_are_not_linked_by_audio_alone:101 t/test_stage_b_fixes:test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link:82`
- `_table@23` — A `t/test_stage_b_fixes:_corpus:58,60 t/test_stage_b_fixes:_speech_corpus:384,385 t/test_stage_b_fixes:built:195 t/test_stage_b_fixes:cv:47 t/test_stage_b_fixes:esc:276 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:479 t/test_stage_b_fixes:test_update_refuses_edited_splits_dropped_files_and_declared_role_changes:338,343,347,351`
- `_down@31` — A `t/test_stage_b_fixes:built:172 t/test_stage_b_fixes:test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin:68,69 t/test_stage_b_fixes:test_contradictory_evidence_inside_one_speaker_group:107 t/test_stage_b_fixes:test_short_segments_are_not_linked_by_audio_alone:93 t/test_stage_b_fixes:test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link:83,84`
- `cv@37` — F `t/test_stage_b_fixes:built:164 t/test_stage_b_fixes:test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin:65 t/test_stage_b_fixes:test_contradictory_evidence_inside_one_speaker_group:106 t/test_stage_b_fixes:test_corpus_metadata_contradictions_and_suspect_labels:236 t/test_stage_b_fixes:test_corpus_metadata_links_speakerN_segments_to_their_clips:205 t/test_stage_b_fixes:test_short_segments_are_not_linked_by_audio_alone:92 t/test_stage_b_fixes:test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link:79 t/test_stage_b_fixes:test_speaker_values_are_not_clip_names_without_metadata:224` · `pytest.fixture`
- `_corpus@52` — A `t/test_stage_b_fixes:built:201 t/test_stage_b_fixes:test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin:70 t/test_stage_b_fixes:test_contradictory_evidence_inside_one_speaker_group:108 t/test_stage_b_fixes:test_short_segments_are_not_linked_by_audio_alone:94 t/test_stage_b_fixes:test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link:84`
- `test_clip_of_the_same_speaker_value_is_not_accepted_without_the_margin@65` — `pytest`
- `test_similar_clips_within_the_margin_are_ambiguous_and_distinct_clips_link@79` — `pytest`
- `test_short_segments_are_not_linked_by_audio_alone@92` — `pytest`
- `test_contradictory_evidence_inside_one_speaker_group@106` — `pytest`
- `_textgrid_long@127` — A `t/test_stage_b_fixes:test_textgrid_long_short_and_utf16_formats:154,155` · R `t/test_stage_b_fixes:built:194`
- `_textgrid_long.tier@128` — A `t/test_stage_b_fixes:_textgrid_long:136,137`
- `_textgrid_short@142` — A `t/test_stage_b_fixes:test_textgrid_long_short_and_utf16_formats:156` · R `t/test_stage_b_fixes:built:194`
- `test_textgrid_long_short_and_utf16_formats@151` — `pytest`
- `built@164` — F `t/test_stage_b_fixes:test_corpus_metadata_contradictions_and_suspect_labels:236 t/test_stage_b_fixes:test_corpus_metadata_links_speakerN_segments_to_their_clips:205 t/test_stage_b_fixes:test_speaker_values_are_not_clip_names_without_metadata:224` · `pytest.fixture`
- `test_corpus_metadata_links_speakerN_segments_to_their_clips@205` — `pytest`
- `test_speaker_values_are_not_clip_names_without_metadata@224` — `pytest`
- `test_corpus_metadata_contradictions_and_suspect_labels@236` — `pytest`
- `_noise@260` — A `t/test_stage_b_fixes:esc:275 t/test_stage_b_fixes:test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move:289,295 t/test_stage_b_fixes:test_update_of_an_earlier_manifest_is_verified_from_the_rows:320 t/test_stage_b_fixes:test_update_refuses_changed_import_parameters:308,311 t/test_stage_b_fixes:test_update_refuses_edited_splits_dropped_files_and_declared_role_changes:337,342`
- `_roles@265` — A `t/test_stage_b_fixes:test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move:284,293 t/test_stage_b_fixes:test_update_refuses_edited_splits_dropped_files_and_declared_role_changes:359`
- `esc@271` — F `t/test_stage_b_fixes:test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move:281` · `pytest.fixture`
- `test_update_keeps_groups_in_their_role_and_refuses_a_group_that_would_move@281` — `pytest`
- `test_update_refuses_changed_import_parameters@306` — `pytest`
- `test_update_of_an_earlier_manifest_is_verified_from_the_rows@318` — `pytest`
- `test_update_refuses_edited_splits_dropped_files_and_declared_role_changes@334` — `pytest`
- `_voice@368` — A `t/test_stage_b_fixes:test_converted_audio_and_overlapping_cuts_are_not_independent:425 t/test_stage_b_fixes:test_fully_identified_new_corpus_is_independent:405 t/test_stage_b_fixes:test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage:486,489 t/test_stage_b_fixes:test_same_source_recording_in_another_format_is_not_independent:445 t/test_stage_b_fixes:test_short_records_and_earlier_fingerprint_files_are_unverified:452,460 t/test_stage_b_fixes:test_unknown_persons_or_sources_make_independence_unverified:412 t/test_stage_b_fixes:used:392`
- `_speech_corpus@376` — A `t/test_stage_b_fixes:test_converted_audio_and_overlapping_cuts_are_not_independent:429 t/test_stage_b_fixes:test_fully_identified_new_corpus_is_independent:406 t/test_stage_b_fixes:test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage:490 t/test_stage_b_fixes:test_same_source_recording_in_another_format_is_not_independent:446 t/test_stage_b_fixes:test_short_records_and_earlier_fingerprint_files_are_unverified:453,461 t/test_stage_b_fixes:test_unknown_persons_or_sources_make_independence_unverified:413 t/test_stage_b_fixes:used:395`
- `used@390` — F `t/test_stage_b_fixes:test_converted_audio_and_overlapping_cuts_are_not_independent:419 t/test_stage_b_fixes:test_fully_identified_new_corpus_is_independent:404 t/test_stage_b_fixes:test_mp3_conversion_of_used_audio_is_found:467 t/test_stage_b_fixes:test_same_source_recording_in_another_format_is_not_independent:444 t/test_stage_b_fixes:test_short_records_and_earlier_fingerprint_files_are_unverified:451 t/test_stage_b_fixes:test_unknown_persons_or_sources_make_independence_unverified:411` · `pytest.fixture`
- `_levels@400` — A `t/test_stage_b_fixes:test_converted_audio_and_overlapping_cuts_are_not_independent:436 t/test_stage_b_fixes:test_fully_identified_new_corpus_is_independent:407 t/test_stage_b_fixes:test_same_source_recording_in_another_format_is_not_independent:447 t/test_stage_b_fixes:test_short_records_and_earlier_fingerprint_files_are_unverified:462 t/test_stage_b_fixes:test_unknown_persons_or_sources_make_independence_unverified:414`
- `test_fully_identified_new_corpus_is_independent@404` — `pytest`
- `test_unknown_persons_or_sources_make_independence_unverified@411` — `pytest`
- `test_converted_audio_and_overlapping_cuts_are_not_independent@419` — `pytest`
- `test_same_source_recording_in_another_format_is_not_independent@444` — `pytest`
- `test_short_records_and_earlier_fingerprint_files_are_unverified@451` — `pytest`
- `test_mp3_conversion_of_used_audio_is_found@467` — `pytest`
- `test_overlapping_cuts_in_different_splits_of_one_corpus_are_leakage@485` — `pytest`

### Apelanți auxiliari — `tests/test_stage_c.py`

- `results@26` — F `t/test_stage_c:test_amplitude_functions:131 t/test_stage_c:test_appearance_and_disappearance:148 t/test_stage_c:test_causal_prefix:272 t/test_stage_c:test_constant_frequencies:71 t/test_stage_c:test_crossing_keeps_identity:163 t/test_stage_c:test_distributed_regions:244 t/test_stage_c:test_edge_frames_are_flagged:280 t/test_stage_c:test_harmonic_complex:229 t/test_stage_c:test_linear_chirps:101 t/test_stage_c:test_near_zero_amplitude:194 t/test_stage_c:test_nonlinear_trajectories:115 t/test_stage_c:test_phase_change:206 t/test_stage_c:test_reconstruction:65 t/test_stage_c:test_same_structure_at_every_resolution:219 t/test_stage_c:test_streaming_equals_offline:256 t/test_stage_c:test_transients_and_noise:174` · `pytest.fixture(scope='module')`
- `results.get@29` — R `t/test_stage_c:results:33`
- `test_config_and_grid@36` — `pytest`
- `test_original_complex_stft_is_kept@49` — `pytest`
- `test_reconstruction@65` — `pytest`
- `test_constant_frequencies@71` — `pytest`
- `test_no_invented_points_when_unresolvable@89` — `pytest`
- `test_linear_chirps@101` — `pytest`
- `test_nonlinear_trajectories@115` — `pytest`
- `test_amplitude_functions@131` — `pytest`
- `test_appearance_and_disappearance@148` — `pytest`
- `test_crossing_keeps_identity@163` — `pytest`
- `test_transients_and_noise@174` — `pytest`
- `test_near_zero_amplitude@194` — `pytest`
- `test_phase_change@206` — `pytest`
- `test_same_structure_at_every_resolution@219` — `pytest`
- `test_harmonic_complex@229` — `pytest`
- `test_distributed_regions@244` — `pytest`
- `test_streaming_equals_offline@256` — `pytest`
- `test_causal_prefix@272` — `pytest`
- `test_edge_frames_are_flagged@280` — `pytest`
- `test_flags_and_peaks@285` — `pytest`
- `test_local_fit_derivatives@305` — `pytest`
- `test_relations_and_event_order@316` — `pytest`
- `test_latency_report@331` — `pytest`
- `test_deterministic_regeneration@343` — `pytest`
- `test_measure_dataset_resume_and_regeneration@354` — `pytest`
- `test_measure_cli@389` — `pytest`

### Apelanți auxiliari — `tests/test_stage_c2.py`

- `_tone@21` — A `t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:302 t/test_stage_c2:test_internal_dependency_interval_is_inside_the_segment_and_catalogued:106 t/test_stage_c2:test_lost_block_restart_equals_a_fresh_stream:581 t/test_stage_c2:test_low_amplitude_and_unresolved_components_never_become_absent:318,323 t/test_stage_c2:test_peak_persistence_counts_only_times_both_resolutions_measure:296 t/test_stage_c2:test_record_analysis_cannot_produce_internal_descriptors:133 t/test_stage_c2:test_spectral_gradient_uses_only_bins_above_the_floor:191 t/test_stage_c2:test_track_slope_is_not_fitted_across_an_interruption:253,254`
- `_interior@29` — A `t/test_stage_c2:_variants:65`
- `_exterior@36` — A `t/test_stage_c2:_variants:68`
- `_variants@64` — A `t/test_stage_c2:test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive:96 t/test_stage_c2:test_internal_values_and_states_do_not_depend_on_the_exterior:82`
- `test_internal_values_and_states_do_not_depend_on_the_exterior@75` — `pytest`
- `test_context_mode_does_depend_on_the_exterior_so_the_comparison_is_sensitive@92` — `pytest`
- `test_internal_dependency_interval_is_inside_the_segment_and_catalogued@105` — `pytest`
- `test_record_analysis_cannot_produce_internal_descriptors@132` — `pytest`
- `test_one_sided_parseval_energy_equals_the_time_domain_energy_at_every_resolution@141` — `pytest`
- `test_region_floor_is_compared_in_raw_power_units@164` — `pytest`
- `test_spectral_gradient_uses_only_bins_above_the_floor@188` — `pytest`
- `test_temporal_derivatives_never_span_a_gap@208` — `pytest`
- `test_surface_derivatives_on_an_exact_quadratic_surface_with_irregular_gaps@226` — `pytest`
- `test_track_slope_is_not_fitted_across_an_interruption@250` — `pytest`
- `test_cross_resolution_relations_compare_the_same_physical_times@264` — `pytest`
- `test_peak_persistence_counts_only_times_both_resolutions_measure@293` — `pytest`
- `test_causal_resolutions_are_matched_by_window_centre@301` — `pytest`
- `test_causal_resolutions_are_matched_by_window_centre.centre@309` (lambda numită) — A `t/test_stage_c2:test_causal_resolutions_are_matched_by_window_centre:310`
- `test_low_amplitude_and_unresolved_components_never_become_absent@316` — `pytest`
- `test_mixture_check_needs_every_longer_resolution@329` — `pytest`
- `test_absent_requires_every_frame_measurable_and_nothing_flagged@353` — `pytest`
- `_corpus@380` — A `t/test_stage_c2:test_changed_audio_with_the_same_name_is_remeasured:431 t/test_stage_c2:test_interval_change_recomputes_only_that_interval:457 t/test_stage_c2:test_metadata_change_reuses_the_acoustics:411 t/test_stage_c2:test_metadata_fields_roundtrip_and_excluded_rows:483`
- `_rewrite_transcript@386` — A `t/test_stage_c2:test_metadata_change_reuses_the_acoustics:417,418`
- `_refuse_measuring@395` — A `t/test_stage_c2:test_metadata_change_reuses_the_acoustics:419`
- `_refuse_measuring.fail@398` — R `t/test_stage_c2:_refuse_measuring:402`
- `test_metadata_change_reuses_the_acoustics@406` — `pytest`
- `test_changed_audio_with_the_same_name_is_remeasured@428` — `pytest`
- `test_interval_change_recomputes_only_that_interval@454` — `pytest`
- `test_metadata_fields_roundtrip_and_excluded_rows@480` — `pytest`
- `test_streaming_surfaces_equal_offline_causal_surfaces_for_every_block_size@519` — `pytest`
- `test_streaming_surfaces_of_a_prefix_do_not_depend_on_the_future@552` — `pytest`
- `test_lost_block_restart_equals_a_fresh_stream@578` — `pytest`
- `test_numeric_audit_of_every_descriptor_family_passes@602` — `pytest`
- `test_surface_audit_command_writes_strict_json_and_markdown@612` — `pytest`
- `test_surface_audit_command_writes_strict_json_and_markdown.refuse@619` — R `t/test_stage_c2:test_surface_audit_command_writes_strict_json_and_markdown:622`

### Apelanți auxiliari — `tests/test_stage_c3.py`

- `_ar1@27` — A `t/test_stage_c3:_user_design:39 t/test_stage_c3:test_effect_interval_covers_the_true_within_recording_share:190 t/test_stage_c3:test_session_dependence_needs_the_session_as_cluster.generate:120 t/test_stage_c3:test_unbalanced_groups_ordered_in_time_are_calibrated.generate:101`
- `_user_design@36` — A `t/test_stage_c3:test_autocorrelated_null_with_time_ordered_labels_is_calibrated.generate:69 t/test_stage_c3:test_insufficient_when_independent_units_are_too_few_or_groups_unseen:220,225 t/test_stage_c3:test_position_covariate_keeps_the_null_calibrated_and_gives_power:83,86,89`
- `_rejections@47` — A `t/test_stage_c3:test_autocorrelated_null_with_time_ordered_labels_is_calibrated:74 t/test_stage_c3:test_duration_confound_is_adjusted_and_flagged:150,152 t/test_stage_c3:test_heavy_tails_and_heteroscedastic_recordings_are_calibrated:172 t/test_stage_c3:test_position_covariate_keeps_the_null_calibrated_and_gives_power:83 t/test_stage_c3:test_session_dependence_needs_the_session_as_cluster:129,130 t/test_stage_c3:test_unbalanced_groups_ordered_in_time_are_calibrated:108`
- `test_autocorrelated_null_with_time_ordered_labels_is_calibrated@60` — `pytest`
- `test_autocorrelated_null_with_time_ordered_labels_is_calibrated.generate@67` — R `t/test_stage_c3:test_autocorrelated_null_with_time_ordered_labels_is_calibrated:74`
- `test_position_covariate_keeps_the_null_calibrated_and_gives_power@81` — `pytest`
- `test_unbalanced_groups_ordered_in_time_are_calibrated@94` — `pytest`
- `test_unbalanced_groups_ordered_in_time_are_calibrated.generate@97` — R `t/test_stage_c3:test_unbalanced_groups_ordered_in_time_are_calibrated:108`
- `test_session_dependence_needs_the_session_as_cluster@112` — `pytest`
- `test_session_dependence_needs_the_session_as_cluster.generate@117` — A `t/test_stage_c3:test_session_dependence_needs_the_session_as_cluster:129,130`
- `test_duration_confound_is_adjusted_and_flagged@135` — `pytest`
- `test_duration_confound_is_adjusted_and_flagged.generate@138` — A `t/test_stage_c3:test_duration_confound_is_adjusted_and_flagged:150,152,155`
- `test_heavy_tails_and_heteroscedastic_recordings_are_calibrated@161` — `pytest`
- `test_heavy_tails_and_heteroscedastic_recordings_are_calibrated.generate@164` — R `t/test_stage_c3:test_heavy_tails_and_heteroscedastic_recordings_are_calibrated:172`
- `test_effect_interval_covers_the_true_within_recording_share@177` — `pytest`
- `test_bias_correction_removes_the_null_effect_of_many_small_recordings@203` — `pytest`
- `test_insufficient_when_independent_units_are_too_few_or_groups_unseen@218` — `pytest`
- `_stat_table@234` — A `t/test_stage_c3:test_cluster_unit_is_the_coarsest_nesting_identity:268 t/test_stage_c3:test_pseudo_replication_and_a_real_effect_through_context_dependence:253,260`
- `test_pseudo_replication_and_a_real_effect_through_context_dependence@252` — `pytest`
- `test_cluster_unit_is_the_coarsest_nesting_identity@266` — `pytest`
- `sine16@277` — F `t/test_stage_c3:test_a_run_of_consecutive_clean_points_is_a_long_track:320 t/test_stage_c3:test_flagged_candidates_are_excluded_frames_not_zeros:395 t/test_stage_c3:test_no_track_candidate_is_evidenced_absence:341 t/test_stage_c3:test_scattered_clean_points_are_not_a_long_track:298` · `pytest.fixture(scope='module')`
- `_track@284` — A `t/test_stage_c3:test_a_run_of_consecutive_clean_points_is_a_long_track:321,326,331,337 t/test_stage_c3:test_flagged_candidates_are_excluded_frames_not_zeros:398,402,408 t/test_stage_c3:test_scattered_clean_points_are_not_a_long_track:305,315 t/test_stage_c3:test_track_count_change_needs_complete_evidence_on_both_sides:416,417,424`
- `_surface@292` — A `t/test_stage_c3:test_a_run_of_consecutive_clean_points_is_a_long_track:321,326,331,337 t/test_stage_c3:test_flagged_candidates_are_excluded_frames_not_zeros:398,402,408 t/test_stage_c3:test_no_track_candidate_is_evidenced_absence:344 t/test_stage_c3:test_scattered_clean_points_are_not_a_long_track:305,315`
- `test_scattered_clean_points_are_not_a_long_track@298` — `pytest`
- `test_a_run_of_consecutive_clean_points_is_a_long_track@320` — `pytest`
- `test_no_track_candidate_is_evidenced_absence@341` — `pytest`
- `sine_16_64@353` — F `t/test_stage_c3:test_confirmed_absence_and_partial_coverage:382 t/test_stage_c3:test_track_count_change_needs_complete_evidence_on_both_sides:414 t/test_stage_c3:test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero:367` · `pytest.fixture(scope='module')`
- `_cross@361` — A `t/test_stage_c3:test_confirmed_absence_and_partial_coverage:384,389 t/test_stage_c3:test_track_count_change_needs_complete_evidence_on_both_sides:418,421,423 t/test_stage_c3:test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero:370,374`
- `test_unresolved_long_peaks_make_persistence_unmeasurable_not_zero@367` — `pytest`
- `test_confirmed_absence_and_partial_coverage@382` — `pytest`
- `test_flagged_candidates_are_excluded_frames_not_zeros@395` — `pytest`
- `test_track_count_change_needs_complete_evidence_on_both_sides@414` — `pytest`
- `test_descriptor_catalogue_lists_the_new_descriptors@428` — `pytest`
- `test_discrete_descriptor_constant_in_bootstrap_replicates_is_not_a_zero_effect@440` — `pytest`

### Apelanți auxiliari — `tests/test_stage_c5.py`

- `_t@23` — A `t/test_stage_c5:_chirp:32 t/test_stage_c5:_gated:38 t/test_stage_c5:_mixture_and_components:231 t/test_stage_c5:_tone:28 t/test_stage_c5:single_components:44 t/test_stage_c5:test_harmonic_complex_off_harmonic_points_are_never_clean:159`
- `_tone@27` — A `t/test_stage_c5:_mixture_and_components:232 t/test_stage_c5:mixtures:59,60,61,62 t/test_stage_c5:single_components:46 t/test_stage_c5:test_each_point_counts_one_frame_per_longer_resolution:188 t/test_stage_c5:test_local_measurements_do_not_depend_on_other_resolutions:215 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:150`
- `_chirp@31` — A `t/test_stage_c5:single_components:47,48 t/test_stage_c5:test_local_measurements_do_not_depend_on_other_resolutions:215`
- `_gated@37` — A `t/test_stage_c5:single_components:53`
- `single_components@42` — A `t/test_stage_c5:module:114 t/test_stage_c5:test_a_nearly_identical_resolution_adds_no_mixture_claim:205 t/test_stage_c5:test_single_component_is_never_a_mixture:118 t/test_stage_c5:test_vibrato_is_one_component_at_every_resolution:126`
- `mixtures@57` — A `t/test_stage_c5:module:135 t/test_stage_c5:test_simultaneous_components_are_detected_where_a_longer_window_resolves_them:137`
- `_counts@65` — A `t/test_stage_c5:test_a_nearly_identical_resolution_adds_no_mixture_claim:206 t/test_stage_c5:test_physical_limit_a_window_that_does_not_resolve_says_nothing:152,154 t/test_stage_c5:test_simultaneous_components_are_detected_where_a_longer_window_resolves_them:140 t/test_stage_c5:test_single_component_is_never_a_mixture:120 t/test_stage_c5:test_vibrato_is_one_component_at_every_resolution:129`
- `test_status_packing_and_precedence@84` — `pytest`
- `test_two_component_resolution_is_the_minus_6_db_width@97` — `pytest`
- `test_single_component_is_never_a_mixture@115` — `pytest`
- `test_vibrato_is_one_component_at_every_resolution@125` — `pytest`
- `test_simultaneous_components_are_detected_where_a_longer_window_resolves_them@136` — `pytest`
- `test_physical_limit_a_window_that_does_not_resolve_says_nothing@146` — `pytest`
- `test_harmonic_complex_off_harmonic_points_are_never_clean@158` — `pytest`
- `_evidence@172` — A `t/test_stage_c5:test_causal_engine_applies_the_offline_rule:241 t/test_stage_c5:test_each_point_counts_one_frame_per_longer_resolution:190 t/test_stage_c5:test_local_measurements_do_not_depend_on_other_resolutions:216,217`
- `test_each_point_counts_one_frame_per_longer_resolution@185` — `pytest`
- `test_a_nearly_identical_resolution_adds_no_mixture_claim@202` — `pytest`
- `test_local_measurements_do_not_depend_on_other_resolutions@212` — `pytest`
- `_mixture_and_components@230` — A `t/test_stage_c5:test_available_sample_covers_the_residual:281 t/test_stage_c5:test_causal_engine_applies_the_offline_rule:241 t/test_stage_c5:test_latency_report_separates_local_measurement_from_confirmation:301 t/test_stage_c5:test_stream_equals_offline_causal_with_flags_and_statuses:253`
- `test_causal_engine_applies_the_offline_rule@237` — `pytest`
- `test_stream_equals_offline_causal_with_flags_and_statuses@251` — `pytest`
- `test_available_sample_covers_the_residual@277` — `pytest`
- `test_latency_report_separates_local_measurement_from_confirmation@293` — `pytest`

### Apelanți auxiliari — `tests/test_stage_c5b.py`

- `_points@20` — A `t/test_stage_c5b:test_chirp_instantaneous_frequency_is_measured_at_the_reassigned_time:67 t/test_stage_c5b:test_half_millisecond_window_measures_nothing:39 t/test_stage_c5b:test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution:58 t/test_stage_c5b:test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed:45,47 t/test_stage_c5b:test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence:77,78,81`
- `test_half_millisecond_window_measures_nothing@37` — `pytest`
- `test_tone_outside_the_measurable_band_of_a_short_window_is_not_claimed@43` — `pytest`
- `test_known_tone_is_measured_at_every_usable_resolution_alone_and_in_multiresolution@53` — `pytest`
- `test_chirp_instantaneous_frequency_is_measured_at_the_reassigned_time@66` — `pytest`
- `test_unresolvable_pair_is_flagged_only_with_cross_resolution_evidence@73` — `pytest`
- `test_stft_reconstruction_is_exact_at_every_resolution@87` — `pytest`

### Apelanți auxiliari — `tests/test_stage_c_context.py`

- `_tones@19` — A `t/test_stage_c_context:test_causal_cross_resolution_alignment_by_physical_time:170 t/test_stage_c_context:test_energy_is_parseval_normalised_and_stable_across_resolutions:99 t/test_stage_c_context:test_new_cosine_windows_measure_a_tone:63 t/test_stage_c_context:test_record_analysis_is_refused_for_internal_descriptors:112 t/test_stage_c_context:test_resolutions_up_to_240_ms_and_very_short:52 t/test_stage_c_context:test_transient_states:190,191 t/test_stage_c_context:test_unmeasurable_is_not_absent:118,136,145,147`
- `_state@25` — A `t/test_stage_c_context:test_energy_is_parseval_normalised_and_stable_across_resolutions:103,106,108 t/test_stage_c_context:test_gradients_and_displacement_follow_a_chirp:155,157,159,161,163 t/test_stage_c_context:test_transient_states:195,197 t/test_stage_c_context:test_unmeasurable_is_not_absent:125,127,130,133,134,137,138,139,141,142,143,146,148`
- `test_parameter_roles_cover_every_field_and_reliability_only_tightens@32` — `pytest`
- `test_resolutions_up_to_240_ms_and_very_short@45` — `pytest`
- `test_new_cosine_windows_measure_a_tone@62` — `pytest`
- `test_closed_form_window_response_equals_direct_sum@74` — `pytest`
- `_measure@90` — A `t/test_stage_c_context:test_energy_is_parseval_normalised_and_stable_across_resolutions:100 t/test_stage_c_context:test_gradients_and_displacement_follow_a_chirp:154 t/test_stage_c_context:test_unmeasurable_is_not_absent:121,126,129,132,136,145,147`
- `test_energy_is_parseval_normalised_and_stable_across_resolutions@98` — `pytest`
- `test_record_analysis_is_refused_for_internal_descriptors@111` — `pytest`
- `test_unmeasurable_is_not_absent@117` — `pytest`
- `test_gradients_and_displacement_follow_a_chirp@151` — `pytest`
- `test_causal_cross_resolution_alignment_by_physical_time@167` — `pytest`
- `test_transient_states@189` — `pytest`
- `_corpus@207` — A `t/test_stage_c2:_corpus:383 t/test_stage_c_context:test_context_cli:376 t/test_stage_c_context:test_load_context_searches_moved_and_excludes_altered_segments:264 t/test_stage_c_context:test_load_context_verifies_every_position:256 t/test_stage_c_context:test_measure_context_modes_cache_and_test_guard:282 t/test_stage_c_context:test_parameter_exploration_uses_train_only:358 t/test_stage_c_context:test_source_in_two_partitions_is_refused:274` · I `t/test_stage_c2:_corpus:381`
- `test_load_context_verifies_every_position@253` — `pytest`
- `test_load_context_searches_moved_and_excludes_altered_segments@261` — `pytest`
- `test_source_in_two_partitions_is_refused@270` — `pytest`
- `test_measure_context_modes_cache_and_test_guard@279` — `pytest`
- `_table@308` — A `t/test_stage_c_context:test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs:328`
- `test_context_dependence_finds_neighbour_effects_without_using_them_as_inputs@325` — `pytest`
- `test_forbidden_inputs_are_refused@344` — `pytest`
- `test_parameter_exploration_uses_train_only@355` — `pytest`
- `test_context_cli@371` — `pytest`
- `test_mapping_file_with_bom@398` — `pytest`

### Apelanți auxiliari — `tests/test_stage_c_fixes.py`

- `_signal@19` — A `t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:138 t/test_stage_c_fixes:test_declared_latency_covers_measured_availability:350 t/test_stage_c_fixes:test_describe_follows_the_alignment:47 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:206 t/test_stage_c_fixes:test_long_stream_memory_is_bounded:152 t/test_stage_c_fixes:test_lost_block_restarts_without_interpolation:172 t/test_stage_c_fixes:test_prefix_on_every_quantity:117,120`
- `_run_stream@30` — A `t/test_stage_c_fixes:test_bounded_stream_equals_offline_and_full_history:140,141 t/test_stage_c_fixes:test_explicit_restart_and_discontinuity:209`
- `test_describe_follows_the_alignment@46` — `pytest`
- `test_causal_cross_resolution_alignment_uses_window_centres@62` — `pytest`
- `test_stationary_tone_is_not_nonstationary_in_causal_mode@75` — `pytest`
- `test_causal_descriptors_regenerate_exactly@91` — `pytest`
- `test_prefix_on_every_quantity@116` — `pytest`
- `test_bounded_stream_equals_offline_and_full_history@137` — `pytest`
- `test_long_stream_memory_is_bounded@150` — `pytest`
- `test_lost_block_restarts_without_interpolation@169` — `pytest`
- `test_explicit_restart_and_discontinuity@203` — `pytest`
- `_rewrite@224` — A `t/test_stage_c_fixes:test_identical_audio_reuses_the_computation_and_is_reported:310,312,326 t/test_stage_c_fixes:test_resume_follows_partition_changes_and_removes_stale_rows:288 t/test_stage_c_fixes:test_resume_updates_metadata_without_recomputing:263`
- `test_resume_updates_metadata_without_recomputing@252` — `pytest`
- `test_resume_follows_partition_changes_and_removes_stale_rows@276` — `pytest`
- `test_identical_audio_reuses_the_computation_and_is_reported@300` — `pytest`
- `test_partition_integrity_flags_stored_leaks@331` — `pytest`
- `test_declared_latency_covers_measured_availability@346` — `pytest`

### Apelanți auxiliari — `tests/test_stage_d.py`

- `_design@19` — A `t/test_stage_d:_speaker_corpus:181 t/test_stage_d:test_apparently_distinctive_property_driven_by_duration_or_context:166 t/test_stage_d:test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode:95 t/test_stage_d:test_constant_formula_is_never_a_result:227 t/test_stage_d:test_effects_not_separable_with_insufficient_data_are_reported_not_guessed:142,146 t/test_stage_d:test_outlier_driven_relation_is_not_a_candidate:415 t/test_stage_d:test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared:76 t/test_stage_d:test_speaker_by_phoneme_interaction_is_estimated_from_replicated_cells:129 t/test_stage_d:test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error:55 t/test_stage_d:test_systematically_missing_measurements_are_reported_as_coverage_bias:156 t/test_stage_d2:_ranked_corpus:32 t/test_stage_d2:test_apparent_stability_from_very_low_coverage_is_not_reported_as_stable:269 t/test_stage_d2:test_event_order_is_the_only_distinctive_property:92 t/test_stage_d2:test_no_demonstrable_invariant_gives_no_confirmed_relation:294 t/test_stage_d2:test_only_a_combination_of_two_properties_is_distinctive:200 t/test_stage_d2:test_relation_distinctive_only_through_an_extreme_value_is_flagged:249 t/test_stage_d2:test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation:183` · I `t/test_stage_d2:module:22`
- `_true_share@48` — —
- `test_speaker_only_phoneme_only_both_and_noise_recovered_with_bounded_error@54` — `pytest`
- `test_property_common_to_all_phonemes_is_a_unit_property_and_recurrent_frequency_shared@75` — `pytest`
- `test_channel_property_is_recording_in_confirmed_mode_and_confounded_in_source_mode@94` — `pytest`
- `test_speaker_by_phoneme_interaction_is_estimated_from_replicated_cells@128` — `pytest`
- `test_effects_not_separable_with_insufficient_data_are_reported_not_guessed@141` — `pytest`
- `test_systematically_missing_measurements_are_reported_as_coverage_bias@155` — `pytest`
- `test_apparently_distinctive_property_driven_by_duration_or_context@165` — `pytest`
- `_speaker_corpus@180` — A `t/test_stage_d:_eventset:325 t/test_stage_d:test_held_out_units_never_influence_discovery:242 t/test_stage_d:test_known_cancellation_relations_are_recovered_on_held_out_units:201 t/test_stage_d:test_power_relation_exponent_is_estimated_on_discovery_units:217`
- `test_known_cancellation_relations_are_recovered_on_held_out_units@200` — `pytest`
- `test_power_relation_exponent_is_estimated_on_discovery_units@216` — `pytest`
- `test_constant_formula_is_never_a_result@226` — `pytest`
- `test_held_out_units_never_influence_discovery@241` — `pytest`
- `test_relations_respect_units_and_missing_states@254` — `pytest`
- `test_profiles_incremental_equal_batch_and_three_states@271` — `pytest`
- `test_shared_and_specific_properties_within_one_unit@301` — `pytest`
- `test_evidence_indicators_are_not_candidate_properties@316` — `pytest`
- `_eventset@324` — A `t/test_stage_d:test_orchestrator_end_to_end_on_synthetic_events:347 t/test_stage_d:test_orchestrator_refuses_validation_and_test:343 t/test_stage_d2:test_selection_never_looks_at_held_out_values:395 t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:363` · I `t/test_stage_d2:module:22 t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:361`
- `test_orchestrator_refuses_validation_and_test@340` — `pytest`
- `test_orchestrator_end_to_end_on_synthetic_events@346` — `pytest`
- `test_signal_level_events_recover_speaker_scaled_components@376` — `pytest`
- `test_stage_d_audit_command_passes@397` — `pytest`
- `test_outlier_driven_relation_is_not_a_candidate@410` — `pytest`

### Apelanți auxiliari — `tests/test_stage_d2.py`

- `_ranked_corpus@29` — A `t/test_stage_d2:test_invariant_between_high_rank_components_is_found_without_a_rank_limit:53 t/test_stage_d2:test_invariant_between_very_distant_frequencies:62`
- `_logratio_search@44` — A `t/test_stage_d2:test_invariant_between_high_rank_components_is_found_without_a_rank_limit:54 t/test_stage_d2:test_invariant_between_very_distant_frequencies:63`
- `test_invariant_between_high_rank_components_is_found_without_a_rank_limit@52` — `pytest (colectare blocată, TS-02)`
- `test_invariant_between_very_distant_frequencies@61` — `pytest (colectare blocată, TS-02)`
- `_chirp@68` — A `t/test_stage_d2:test_same_median_different_trajectories_are_separated_by_shape_features:81,82`
- `_components@75` — A `t/test_stage_d2:test_same_median_different_trajectories_are_separated_by_shape_features:81,82`
- `test_same_median_different_trajectories_are_separated_by_shape_features@80` — `pytest (colectare blocată, TS-02)`
- `test_event_order_is_the_only_distinctive_property@91` — `pytest (colectare blocată, TS-02)`
- `test_spectral_shape_without_peaks_is_seen_by_the_band_family@119` — `pytest (colectare blocată, TS-02)`
- `test_cross_resolution_correspondence_is_physical_not_by_rank@138` — `pytest (colectare blocată, TS-02)`
- `test_cross_resolution_correspondence_is_physical_not_by_rank.row@139` — A `t/test_stage_d2:test_cross_resolution_correspondence_is_physical_not_by_rank:144,145,151`
- `test_relative_phase_is_distinctive_and_time_shift_invariant@161` — `pytest (colectare blocată, TS-02)`
- `test_two_speaker_dependent_levels_form_a_speaker_independent_linear_relation@182` — `pytest (colectare blocată, TS-02)`
- `test_only_a_combination_of_two_properties_is_distinctive@199` — `pytest (colectare blocată, TS-02)`
- `_presence_set@215` — A `t/test_stage_d2:test_property_specific_to_a_single_rare_class_is_kept:234`
- `test_property_specific_to_a_single_rare_class_is_kept@233` — `pytest (colectare blocată, TS-02)`
- `test_relation_distinctive_only_through_an_extreme_value_is_flagged@248` — `pytest (colectare blocată, TS-02)`
- `test_apparent_stability_from_very_low_coverage_is_not_reported_as_stable@268` — `pytest (colectare blocată, TS-02)`
- `test_crossing_components_lose_their_certain_rank_but_stay_measured@279` — `pytest (colectare blocată, TS-02)`
- `test_no_demonstrable_invariant_gives_no_confirmed_relation@293` — `pytest (colectare blocată, TS-02)`
- `test_per_point_uncertainty_calibration_is_conservative@307` — `pytest (colectare blocată, TS-02)`
- `test_grammar_respects_units_scales_and_has_no_fixed_span@331` — `pytest (colectare blocată, TS-02)`
- `test_affinely_equivalent_expressions_have_one_fingerprint@353` — `pytest (colectare blocată, TS-02)`
- `test_reliability_marks_relations_drowned_in_measurement_noise@361` — `pytest (colectare blocată, TS-02)`
- `test_every_component_is_measured_without_a_rank_cap@374` — `pytest (colectare blocată, TS-02)`
- `test_pair_relations_use_common_frames_only@383` — `pytest (colectare blocată, TS-02)`
- `test_selection_never_looks_at_held_out_values@394` — `pytest (colectare blocată, TS-02)`
- `test_implied_absent_needs_complete_certain_evidence@414` — `pytest (colectare blocată, TS-02)`

### Apelanți auxiliari — `tests/test_stage_d3.py`

- `_rejections@26` — A `t/test_stage_d3:test_paired_bootstrap_detects_a_real_reduction:51 t/test_stage_d3:test_paired_bootstrap_keeps_its_level_under_the_null:47`
- `test_paired_bootstrap_keeps_its_level_under_the_null@44` — `pytest`
- `test_paired_bootstrap_detects_a_real_reduction@50` — `pytest`
- `test_min_statistic_is_tested_against_every_input_and_ambiguity_is_reported@54` — `pytest`
- `_reduction@69` — A `t/test_stage_d3:test_artificial_reductions_are_told_apart_from_a_true_removal:88,89,92,93`
- `test_artificial_reductions_are_told_apart_from_a_true_removal@78` — `pytest`
- `test_missing_interval_is_never_replaced_by_a_point_estimate@101` — `pytest`
- `test_a_failed_input_is_never_dropped_to_let_a_relation_pass@111` — `pytest`
- `test_residual_inflation_is_not_a_discovery_candidate@126` — `pytest`
- `test_coverage_denominator_is_the_subset_population@152` — `pytest`
- `test_lambda_audit_shows_attenuation_and_recovers_the_coefficient@164` — `pytest`
- `test_reference_of_the_logarithm_changes_no_share@182` — `pytest`
- `test_dependent_inputs_use_the_worst_case_propagation@193` — `pytest`
- `_contrast_corpus@215` — A `t/test_stage_d3:test_contrasts_find_hard_pairs_groups_and_complementary_properties:234`
- `test_contrasts_find_hard_pairs_groups_and_complementary_properties@233` — `pytest`
- `test_recording_sensitive_properties_are_not_used_by_the_cover@247` — `pytest`
- `test_harmonic_structure_is_found_without_imposing_periodicity@252` — `pytest`
- `test_phase_properties_moved_by_polarity_are_recording_sensitive@280` — `pytest`
- `test_checkpoint_resumes_only_identical_analyses@290` — `pytest`
- `test_every_family_keeps_a_floor_of_the_budget@298` — `pytest`
- `test_relations_untestable_on_held_out_get_no_slot@316` — `pytest`
- `test_relations_untestable_on_held_out_get_no_slot.item@321` — A `t/test_stage_d3:test_relations_untestable_on_held_out_get_no_slot:325`
- `_harmonic_field@334` — A `t/test_stage_d3:test_harmonic_sieve_null_does_not_saturate_with_wide_windows:361,366`
- `test_harmonic_sieve_null_does_not_saturate_with_wide_windows@356` — `pytest`
- `test_native_path_lists_identical_features_once_with_their_held_out_class@375` — `pytest`
- `test_native_path_lists_identical_features_once_with_their_held_out_class.res@378` — A `t/test_stage_d3:test_native_path_lists_identical_features_once_with_their_held_out_class:382,383`
- `_blas_probe@392` — R `t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:424`
- `test_parallel_workers_use_one_blas_thread_and_give_identical_results@402` — `pytest`
- `test_parallel_workers_use_one_blas_thread_and_give_identical_results.no_fork@418` — R `t/test_stage_d3:test_parallel_workers_use_one_blas_thread_and_give_identical_results:422`
- `test_stage_d_measures_memory_without_the_posix_resource_module@437` — `pytest`

### Apelanți auxiliari — `tests/test_stage_d4.py`

- `_events@22` — A `t/test_stage_d4:test_approach_and_separation_of_two_components:164 t/test_stage_d4:test_co_rising_components_and_ratio_of_frequency_slopes:174 t/test_stage_d4:test_component_table_slopes_are_the_gls_values:300 t/test_stage_d4:test_frequency_glide_derivatives_and_located_extremes:140 t/test_stage_d4:test_gls_slope_standard_errors_are_calibrated_on_the_real_chain:70 t/test_stage_d4:test_group_delay_of_a_stationary_component_is_near_zero_and_stored:281 t/test_stage_d4:test_interruptions_of_a_component_are_measured:151 t/test_stage_d4:test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain:42 t/test_stage_d4:test_one_to_one_correspondence_carries_uncertainty_and_reliability:270 t/test_stage_d4:test_onsets_censored_by_the_interval_are_not_ordered:220,224 t/test_stage_d4:test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds:619 t/test_stage_d4:test_phase_jump_is_located:293 t/test_stage_d4:test_relations_of_three_components_spacing_ratio:183 t/test_stage_d4:test_same_aggregates_different_evolution_are_distinguished:128`
- `_tone@26` — A `t/test_stage_d4:test_approach_and_separation_of_two_components:162,163 t/test_stage_d4:test_co_rising_components_and_ratio_of_frequency_slopes:173 t/test_stage_d4:test_component_table_slopes_are_the_gls_values:300 t/test_stage_d4:test_frequency_glide_derivatives_and_located_extremes:140 t/test_stage_d4:test_interruptions_of_a_component_are_measured:151 t/test_stage_d4:test_onsets_censored_by_the_interval_are_not_ordered:219,223 t/test_stage_d4:test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds:618 t/test_stage_d4:test_same_aggregates_different_evolution_are_distinguished:126,127`
- `test_noise_correlation_of_overlapping_frames_matches_the_measurement_chain@35` — `pytest (colectare blocată, TS-02)`
- `test_gls_slope_standard_errors_are_calibrated_on_the_real_chain@62` — `pytest (colectare blocată, TS-02)`
- `test_effective_information_never_counts_overlapping_windows_as_independent@86` — `pytest (colectare blocată, TS-02)`
- `test_a_trajectory_no_low_polynomial_describes_has_no_local_derivative@103` — `pytest (colectare blocată, TS-02)`
- `test_same_aggregates_different_evolution_are_distinguished@121` — `pytest (colectare blocată, TS-02)`
- `test_frequency_glide_derivatives_and_located_extremes@137` — `pytest (colectare blocată, TS-02)`
- `test_interruptions_of_a_component_are_measured@148` — `pytest (colectare blocată, TS-02)`
- `test_approach_and_separation_of_two_components@160` — `pytest (colectare blocată, TS-02)`
- `test_co_rising_components_and_ratio_of_frequency_slopes@171` — `pytest (colectare blocată, TS-02)`
- `test_relations_of_three_components_spacing_ratio@180` — `pytest (colectare blocată, TS-02)`
- `test_bartlett_effective_size_refuses_correlating_smooth_noise@193` — `pytest (colectare blocată, TS-02)`
- `test_event_order_is_tri_state_with_censoring@206` — `pytest (colectare blocată, TS-02)`
- `test_onsets_censored_by_the_interval_are_not_ordered@217` — `pytest (colectare blocată, TS-02)`
- `test_many_to_one_correspondence_is_kept_as_a_group@231` — `pytest (colectare blocată, TS-02)`
- `test_many_to_one_correspondence_is_kept_as_a_group.row@236` — A `t/test_stage_d4:test_many_to_one_correspondence_is_kept_as_a_group:250,251,261`
- `test_many_to_one_correspondence_is_kept_as_a_group.entry@242` — A `t/test_stage_d4:test_many_to_one_correspondence_is_kept_as_a_group:250,251`
- `test_one_to_one_correspondence_carries_uncertainty_and_reliability@267` — `pytest (colectare blocată, TS-02)`
- `test_group_delay_of_a_stationary_component_is_near_zero_and_stored@278` — `pytest (colectare blocată, TS-02)`
- `test_phase_jump_is_located@289` — `pytest (colectare blocată, TS-02)`
- `test_component_table_slopes_are_the_gls_values@298` — `pytest (colectare blocată, TS-02)`
- `_ledger_columns@311` — A `t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:415 t/test_stage_d4:test_relation_ledger_continues_a_larger_budget_without_repeating:390 t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:409` · I `t/test_stage_d5:test_ledger_cursor_persists_and_continues_without_abandoning_families:404`
- `test_checkpoint_refuses_the_measurement_cache_and_incompatible_manifests@325` — `pytest (colectare blocată, TS-02)`
- `test_a_phase_computed_by_another_algorithm_revision_is_not_reused@345` — `pytest (colectare blocată, TS-02)`
- `test_digests_cover_labels_metadata_and_aggregated_values@359` — `pytest (colectare blocată, TS-02)`
- `test_digests_cover_labels_metadata_and_aggregated_values.Table@375` — R `t/test_stage_d4:test_digests_cover_labels_metadata_and_aggregated_values:381,383`
- `test_relation_ledger_continues_a_larger_budget_without_repeating@386` — `pytest (colectare blocată, TS-02)`
- `test_an_interrupted_search_resumes_from_inside@411` — `pytest (colectare blocată, TS-02)`
- `test_an_interrupted_search_resumes_from_inside.failing@423` — R `t/test_stage_d4:test_an_interrupted_search_resumes_from_inside:429`
- `phase_audit@443` — F `t/test_stage_d4:test_phase_audit_covers_every_phase_property_and_transform:449 t/test_stage_d4:test_phase_audit_gain_never_moves_a_phase_property:463 t/test_stage_d4:test_relative_phase_depends_on_polarity_not_on_the_time_origin:468` · `pytest.fixture(scope='module')`
- `test_phase_audit_covers_every_phase_property_and_transform@449` — `pytest (colectare blocată, TS-02)`
- `test_phase_audit_gain_never_moves_a_phase_property@463` — `pytest (colectare blocată, TS-02)`
- `test_relative_phase_depends_on_polarity_not_on_the_time_origin@468` — `pytest (colectare blocată, TS-02)`
- `test_phase_audit_tolerance_includes_the_measurement_spread@479` — `pytest (colectare blocată, TS-02)`
- `_harmonic_series_field@487` — A `t/test_stage_d4:test_appearance_of_periodicity_and_recurrent_aperiodic_band:542 t/test_stage_d4:test_harmonic_series_amplitudes_and_intonation_are_measured:530`
- `test_harmonic_series_amplitudes_and_intonation_are_measured@529` — `pytest (colectare blocată, TS-02)`
- `test_appearance_of_periodicity_and_recurrent_aperiodic_band@541` — `pytest (colectare blocată, TS-02)`
- `test_co_evolution_uses_the_instantaneous_ratio@558` — `pytest (colectare blocată, TS-02)`
- `test_uncertainty_inventory_classifies_every_family@575` — `pytest (colectare blocată, TS-02)`
- `test_verdict_of_a_predicted_standard_error@594` — `pytest (colectare blocată, TS-02)`
- `test_propagated_standard_errors_are_never_anti_conservative_under_noise@603` — `pytest (colectare blocată, TS-02)`
- `test_peak_time_and_undemonstrated_offset_carry_their_plateau_and_edge_bounds@616` — `pytest (colectare blocată, TS-02)`
- `test_mixed_event_chains_require_the_same_middle_event@633` — `pytest (colectare blocată, TS-02)`
- `test_analytic_limits_scale_with_the_window_and_bound_the_time_frequency_product@653` — `pytest (colectare blocată, TS-02)`
- `test_no_slope_is_measured_below_its_physical_limit@667` — `pytest (colectare blocată, TS-02)`
- `test_coverage_by_duration_reports_the_physically_unmeasurable_share@678` — `pytest (colectare blocată, TS-02)`
- `test_exclusivity_overlap_rival_class_measurability_and_rare_labels@706` — `pytest (colectare blocată, TS-02)`
- `_confirmed_eventset@735` — A `t/test_stage_d4:test_confirmed_speaker_full_flow_on_known_identities:772`
- `test_confirmed_speaker_full_flow_on_known_identities@767` — `pytest (colectare blocată, TS-02)`
- `test_aggregated_descriptors_enter_the_grammar_within_and_across_resolutions_without_a_zero_se@792` — `pytest (colectare blocată, TS-02)`

### Apelanți auxiliari — `tests/test_stage_d5.py`

- `_features@18` — A `t/test_stage_d5:test_every_level_ordered_pair_and_every_triplet_is_generated:101 t/test_stage_d5:test_indexed_events_reach_the_segment_features_with_units:66 t/test_stage_d5:test_no_derivative_spans_an_unmeasured_interval:87`
- `_complex@22` — A `t/test_stage_d5:test_every_level_ordered_pair_and_every_triplet_is_generated:100`
- `test_every_extremum_inflection_and_interval_is_listed_with_its_time@30` — `pytest`
- `test_no_event_is_claimed_within_the_noise@53` — `pytest`
- `test_indexed_events_reach_the_segment_features_with_units@62` — `pytest`
- `test_pieces_split_where_no_window_covers_the_interval@75` — `pytest`
- `test_no_derivative_spans_an_unmeasured_interval@81` — `pytest`
- `test_every_level_ordered_pair_and_every_triplet_is_generated@99` — `pytest`
- `test_chains_extend_beyond_any_rank_distance@107` — `pytest`
- `test_chain_states_are_distinct_and_incomplete_chains_are_counted@117` — `pytest`
- `_cols@135` — A `t/test_stage_d5:test_each_denominator_is_checked_against_its_own_uncertainty:163 t/test_stage_d5:test_missing_standard_error_is_unknown_not_zero:145`
- `test_missing_standard_error_is_unknown_not_zero@139` — `pytest`
- `test_each_denominator_is_checked_against_its_own_uncertainty@154` — `pytest`
- `test_heteroscedastic_check_equals_the_pooled_one_for_equal_errors@175` — `pytest`
- `_row@194` — A `t/test_stage_d5:test_group_correspondence_is_validated_physically:210,212,214,216,218,219,221,222,224,225,226,227 t/test_stage_d5:test_only_valid_groups_give_group_relations:233,234`
- `test_group_correspondence_is_validated_physically@205` — `pytest`
- `test_only_valid_groups_give_group_relations@230` — `pytest`
- `_table@242` — A `t/test_stage_d5:test_aggregated_table_is_reused_only_with_verified_provenance:266,277,279`
- `test_aggregated_table_is_reused_only_with_verified_provenance@263` — `pytest`
- `test_inputs_on_shared_samples_carry_their_correlation@285` — `pytest`
- `test_grammar_inventory_lists_what_no_relation_uses@307` — `pytest`
- `test_statistical_and_acoustic_reliability_are_reported_apart@322` — `pytest`
- `test_rare_label_gets_an_exploratory_within_unit_path@338` — `pytest`
- `test_periodicity_state_is_compared_across_resolutions@354` — `pytest`
- `test_phase_fingerprint_covers_transitively_imported_modules@366` — `pytest`
- `test_context_digest_covers_the_provenance@388` — `pytest`
- `test_context_digest_covers_the_provenance.Table@391` — R `t/test_stage_d5:test_context_digest_covers_the_provenance:398,400`
- `test_ledger_cursor_persists_and_continues_without_abandoning_families@403` — `pytest`
- `test_intervals_exist_only_where_a_step_decides_them@438` — `pytest`

### Apelanți auxiliari — `tests/test_symbolic.py`

- `test_complex_matrix_tensor_dag_and_serialization@8` — `pytest`
- `test_literal_dynamic_domains_budgets_and_future@34` — `pytest`
- `test_batch_axis_preserved_for_mixed_logical_axes@52` — `pytest`
- `test_typed_rank_unrank_resume_and_explicit_equivalence@70` — `pytest`
- `test_implicit_many_component_search@96` — `pytest`
- `test_forward_mode_matches_finite_differences@105` — `pytest`
- `test_indexed_operator_json_resume_and_default_index_alias@125` — `pytest`
- `test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks@141` — `pytest`
- `test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks.memory_limited@154` — R `t/test_symbolic:test_grouped_dag_keeps_valid_siblings_and_shrinks_blocks:160`
- `test_matrix_spectral_operations_and_temporal_relations@170` — `pytest`

### Apelanți auxiliari — `tests/test_validation.py`

- `_row@26` — A `t/test_validation:_strict_rows:199,201 t/test_validation:test_abstention_negative_is_not_a_false_alarm_or_correct_rejection:299,300 t/test_validation:test_acceptance_detects_train_validation_gap_and_numeric_failure:113 t/test_validation:test_acceptance_needs_nonconstant_model_and_independent_natural_evidence:80,81,84,85,86,87,92,93 t/test_validation:test_balances_speakers_recordings_and_windows:35,36,37 t/test_validation:test_explicit_decisions_and_input_errors:65 t/test_validation:test_leave_one_out_protects_every_source_of_a_mixture:124,125,126,127,128 t/test_validation:test_multilabel_silence_abstention_and_synthetic_separation:50,51 t/test_validation:test_unknown_is_scored_against_permuted_reference_without_leaking_original_label:310`
- `test_balances_speakers_recordings_and_windows@33` — `pytest`
- `test_multilabel_silence_abstention_and_synthetic_separation@49` — `pytest`
- `test_explicit_decisions_and_input_errors@64` — `pytest`
- `test_acceptance_needs_nonconstant_model_and_independent_natural_evidence@77` — `pytest`
- `test_acceptance_detects_train_validation_gap_and_numeric_failure@112` — `pytest`
- `test_leave_one_out_protects_every_source_of_a_mixture@122` — `pytest`
- `test_leave_one_out_protects_every_source_of_a_mixture.fit@133` — R `t/test_validation:test_leave_one_out_protects_every_source_of_a_mixture:139`
- `test_permutations_reproducible_preserve_origin_linkage_and_correct_family@147` — `pytest`
- `test_permutations_reproducible_preserve_origin_linkage_and_correct_family.score@155` — R `t/test_validation:test_permutations_reproducible_preserve_origin_linkage_and_correct_family:160,161,167`
- `test_reports_impossible_independent_split_and_nonexchangeable_labels@170` — `pytest`
- `test_reports_folds_missing_positive_and_negative_controls@180` — `pytest`
- `_strict_rows@192` — A `t/test_validation:test_background_false_positives_and_tts_provenance:258,267,271 t/test_validation:test_strict_all_ordered_unicode_pairs_and_backgrounds:207 t/test_validation:test_target_scope_still_tests_every_other_phoneme_and_background:245 t/test_validation:test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train:276,288 t/test_validation:test_warmup_and_ambiguity_have_distinct_coverage_and_fn:226`
- `test_strict_all_ordered_unicode_pairs_and_backgrounds@206` — `pytest`
- `test_warmup_and_ambiguity_have_distinct_coverage_and_fn@225` — `pytest`
- `test_target_scope_still_tests_every_other_phoneme_and_background@244` — `pytest`
- `test_background_false_positives_and_tts_provenance@257` — `pytest`
- `test_threshold_and_margin_fit_have_support_and_baselines_fit_only_train@275` — `pytest`
- `test_abstention_negative_is_not_a_false_alarm_or_correct_rejection@298` — `pytest`
- `test_unknown_is_scored_against_permuted_reference_without_leaking_original_label@309` — `pytest`
- `test_permutations_keep_negative_augmentations_unlabeled@321` — `pytest`
- `test_permutations_keep_negative_augmentations_unlabeled.metric@328` — R `t/test_validation:test_permutations_keep_negative_augmentations_unlabeled:332`

### Referințe din cele 61 de scripturi către pachet, după definiția apelată

Apar mai jos toate țintele explicite A, utilizările ca valoare R, protocoalele P și legăturile manuale H identificate din aceste scripturi. Pentru fiecare definiție este dat fișierul, simbolul și linia declarării în commitul de referință. Scripturile fără ținte nominale rezolvate sunt enumerate separat.

- `p/ast:Node.from_dict:72` — A `h/etapa-1/repro:module:18 h/etapa-1/stepcost:module:18 h/etapa-1/timing:module:24 h/etapa-2/classic_worst_pair:module:29 h/etapa-2/profile_step:module:12 h/remediere-2.6.1/bench_checks:module:9`
- `p/ast:Spec:119` — A `h/etapa-1/repro:module:14 h/etapa-1/stepcost:module:19 h/etapa-1/timing:module:20 h/etapa-2/classic_worst_pair:module:26 h/etapa-2/profile_step:module:13 h/remediere-2.6.1/bench_checks:module:10 h/remediere-2.6.1/diag:prepared:28 h/remediere-2.6.2/audit-cercetare/no_pcm:module:7`
- `p/ast:Spec.__post_init__:128` — P `h/etapa-1/repro:module:14 h/etapa-1/stepcost:module:19 h/etapa-1/timing:module:20 h/etapa-2/classic_worst_pair:module:26 h/etapa-2/profile_step:module:13 h/remediere-2.6.1/bench_checks:module:10 h/remediere-2.6.1/diag:prepared:28 h/remediere-2.6.2/audit-cercetare/no_pcm:module:7`
- `p/ast:evaluate:463` — A `h/etapa-2/classic_worst_pair:module:32`
- `p/cancellation:split_units:44` — A `h/etapa-D3/bias_probe:module:16 h/etapa-D3/d1_compare:module:23`
- `p/cancellation:confirm:344` — A `h/etapa-D3/d1_compare:module:36`
- `p/causal:StreamAnalyzer:998` — A `h/etapa-C2/bench_c2:stream:33 h/etapa-C5/streamdiff:module:12 h/etapa-D5/bench_one:stream:31`
- `p/causal:StreamAnalyzer.__init__:1011` — P `h/etapa-C2/bench_c2:stream:33 h/etapa-C5/streamdiff:module:12 h/etapa-D5/bench_one:stream:31`
- `p/causal:StreamAnalyzer.push:1040` — A `h/etapa-C2/bench_c2:stream:35 h/etapa-C5/streamdiff:module:14 h/etapa-D5/bench_one:stream:33`
- `p/causal:StreamAnalyzer.finish:1086` — A `h/etapa-C5/streamdiff:module:15 h/etapa-D5/bench_one:stream:34`
- `p/causal:StreamAnalyzer.drain:1089` — A `h/etapa-C5/streamdiff:module:14`
- `p/causal:StreamAnalyzer.describe:1095` — A `h/etapa-C5/streamdiff:module:15`
- `p/causal:StreamAnalyzer.analysis_view:1107` — A `h/etapa-C2/bench_c2:stream:36`
- `p/causal:StreamAnalyzer.retained:1117` — A `h/etapa-D5/bench_one:stream:35`
- `p/cli:main:622` — A `h/remediere-2.6.2/audit-cercetare/cpu_compare:module:21,25 h/remediere-2.6.2/audit-cercetare/sim_research:module:14,23 h/remediere-2.6.2/before_after:module:16,25`
- `p/context:load_context:241` — A `h/etapa-C2/run_ctx:module:5 h/etapa-C3/run_ctx:module:5 h/etapa-C5/amplitude:module:60 h/etapa-C5/fragment:module:22 h/etapa-C5/track_ends:module:33 h/etapa-D/run_events:module:5 h/etapa-D4/run_events_d4:module:5`
- `p/context:ContextTable:475` — A `h/etapa-C2/before_after:module:81`
- `p/context:ContextTable.rows:497` — A `h/etapa-C2/analyze_c2:module:11,12,18 h/etapa-C2/analyze_c2b:module:11 h/etapa-C3/analyze_c3:module:68 h/etapa-C3/sens_c3:module:16`
- `p/context:ContextTable.save:502` — A `h/etapa-C2/run_ctx:module:9 h/etapa-C3/run_ctx:module:9`
- `p/context:ContextTable.load:510` — A `h/etapa-C2/analyze_c2:module:8 h/etapa-C2/analyze_c2b:module:6 h/etapa-C3/analyze_c3:module:19,32 h/etapa-C3/sens_c3:module:8 h/etapa-D/run_stage_d:module:7 h/etapa-D3/d1_compare:module:83 h/etapa-D3/run_stage_d3:module:7 h/etapa-D4/run_stage_d4:module:7 h/etapa-D5/run_stage_d5:module:7`
- `p/context:measure_context:519` — A `h/etapa-C2/run_ctx:module:7 h/etapa-C3/run_ctx:module:7`
- `p/context:compare_modes:717` — A `h/etapa-C2/analyze_c2:module:82`
- `p/context:_benjamini_hochberg:764` — A `h/etapa-C2/analyze_c2b:module:66`
- `p/context:_one_way_p:783` — A `h/etapa-C3/sim_report_c3:rate:20`
- `p/context:neighbour_effect:831` — A `h/etapa-C3/repro_c3:module:25,27 h/etapa-C3/sim_report_c3:module:69 h/etapa-C3/sim_report_c3:rate:19` · R `h/etapa-C3/repro_c3:module:24`
- `p/context:context_dependence:1051` — A `h/etapa-C2/analyze_c2:module:90 h/etapa-C2/analyze_c2b:module:37 h/etapa-C2/before_after:module:82 h/etapa-C3/analyze_c3:module:21,91 h/etapa-C3/sens_c3:module:13`
- `p/context:jsonable:1181` — A `h/etapa-C2/analyze_c2:module:119,120 h/etapa-C2/analyze_c2b:module:74 h/etapa-C3/analyze_c3:module:143,144 h/etapa-C3/sens_c3:module:22,23`
- `p/contrasts:analyze_contrasts:127` — A `h/etapa-D3/d1_compare:module:94`
- `p/dataset:read_audio:365` — A `h/etapa-C5/amplitude:module:65 h/etapa-C5/fragment:module:46 h/etapa-C5/track_ends:module:66`
- `p/decompose:Projector:154` — A `h/etapa-D3/d1_compare:module:103`
- `p/decompose:Projector.__init__:157` — P `h/etapa-D3/d1_compare:module:103`
- `p/decompose:_shares:223` — A `h/etapa-D3/d1_compare:module:103`
- `p/doctor:_fft_pipeline:315` — A `h/remediere-2.6.2/before_after:module:36 h/remediere-2.6.2/timing:module:18`
- `p/end_to_end:JointConfig:64` — A `h/etapa-1/repro:module:23 h/etapa-1/stepcost:module:21 h/etapa-1/timing:module:34 h/etapa-2/profile_step:module:15 h/remediere-2.6.1/bench_checks:module:13 h/remediere-2.6.1/diag:prepared:30 h/remediere-2.6.1/twoclass:module:7 h/remediere-2.6.2/audit-cercetare/no_pcm:module:9 h/remediere-2.6.2/before_after:module:33 h/remediere-2.6.2/precision_probe:module:12 h/remediere-2.6.2/readonly_probe:module:40,41,42 h/remediere-2.6.2/timing:module:10,15` · H `h/etapa-3/checkpoint_compat:module:16,19,21`
- `p/end_to_end:JointConfig.__post_init__:150` — P `h/etapa-1/repro:module:23 h/etapa-1/stepcost:module:21 h/etapa-1/timing:module:34 h/etapa-2/profile_step:module:15 h/remediere-2.6.1/bench_checks:module:13 h/remediere-2.6.1/diag:prepared:30 h/remediere-2.6.1/twoclass:module:7 h/remediere-2.6.2/audit-cercetare/no_pcm:module:9 h/remediere-2.6.2/before_after:module:33 h/remediere-2.6.2/precision_probe:module:12 h/remediere-2.6.2/readonly_probe:module:40,41,42 h/remediere-2.6.2/timing:module:10,15`
- `p/end_to_end:_TorchArray:222` — A `h/etapa-2/profile_step:module:19`
- `p/end_to_end:_TorchArray.__init__:230` — P `h/etapa-2/profile_step:module:19`
- `p/end_to_end:_law:370` — A `h/etapa-2/profile_step:module:28`
- `p/end_to_end:JointTransform:410` — A `h/etapa-2/classic_worst_pair:module:27`
- `p/end_to_end:_torch_evaluate:473` — A `h/etapa-2/profile_step:module:29`
- `p/end_to_end:_torch_model_features:497` — A `h/etapa-2/profile_step:module:29`
- `p/end_to_end:_torch_devices:533` — A `h/remediere-2.6.2/audit-cercetare/sim_research:module:10` · R `h/remediere-2.6.2/audit-cercetare/sim_research:module:9`
- `p/end_to_end:fit_joint:2061` — A `h/etapa-1/repro:module:20 h/etapa-1/timing:module:31 h/remediere-2.6.2/audit-cercetare/no_pcm:module:7`
- `p/end_to_end:fit_joint_many:2085` — A `h/remediere-2.6.1/bench_checks:module:10`
- `p/end_to_end:_prepare:2158` — A `h/etapa-1/stepcost:module:18 h/etapa-2/profile_step:module:12 h/remediere-2.6.1/diag:prepared:27`
- `p/events:measure_events:540` — A `h/etapa-C5/rho_f:module:33 h/etapa-D5/bench_one:module:50`
- `p/events:segment_features:1620` — A `h/etapa-C5/rho_f:module:33 h/etapa-D5/bench_one:module:50`
- `p/fourier:WindowSpec:64` — A `h/etapa-4/fft_pipe:module:6 h/etapa-5/engine_bench:module:14 h/etapa-6/stft_bench:module:12 h/etapa-C2/before_after:module:48 h/remediere-2.6.2/readonly_probe:module:22,29` · H `h/etapa-6/kernel_bench:stft:66`
- `p/fourier:WindowSpec.__post_init__:70` — P `h/etapa-4/fft_pipe:module:6 h/etapa-5/engine_bench:module:14 h/etapa-6/stft_bench:module:12 h/etapa-C2/before_after:module:48 h/remediere-2.6.2/readonly_probe:module:22,29`
- `p/fourier:window_values:196` — A `h/etapa-C2/before_after:module:48`
- `p/fourier:forward_fft:265` — A `h/remediere-2.6.2/readonly_probe:module:28`
- `p/fourier:inverse_stft_blocks:458` — A `h/remediere-2.6.2/readonly_probe:module:29`
- `p/fourier:SpectralEngine:509` — A `h/etapa-4/fft_pipe:module:10 h/etapa-5/engine_bench:module:15,20 h/etapa-6/stft_bench:module:13 h/remediere-2.6.2/readonly_probe:module:25,26,27,29` · H `h/etapa-6/kernel_bench:stft:65`
- `p/fourier:SpectralEngine.__init__:512` — P `h/etapa-4/fft_pipe:module:10 h/etapa-5/engine_bench:module:15,20 h/etapa-6/stft_bench:module:13 h/remediere-2.6.2/readonly_probe:module:25,26,27,29`
- `p/fourier:SpectralEngine.clear_cache:555` — A `h/etapa-5/engine_bench:module:24 h/etapa-6/stft_bench:module:17`
- `p/fourier:SpectralEngine.stft:580` — A `h/etapa-5/engine_bench:module:15,21,26 h/etapa-6/stft_bench:module:14,19 h/remediere-2.6.2/readonly_probe:module:25,26,29` · H `h/etapa-6/kernel_bench:stft:67`
- `p/fourier:SpectralEngine.at:715` — A `h/etapa-4/fft_pipe:module:11 h/remediere-2.6.2/readonly_probe:module:27`
- `p/inference:variance_profile:68` — A `h/etapa-D3/d1_compare:module:104`
- `p/inference:lambda_audit:362` — A `h/etapa-D3/d1_compare:module:72`
- `p/invariance:invariance_report:96` — A `h/remediere-2.6.2/readonly_probe:module:35` · H `h/etapa-4/inv_bench:module:12,13 h/etapa-6/inv_edge:module:12,13 h/etapa-6/kernel_bench:invariance:58`
- `p/jointbench:build:59` — A `h/etapa-1/repro:module:13 h/etapa-1/stepcost:module:14 h/etapa-2/classic_worst_pair:module:25 h/etapa-2/profile_step:module:9 h/remediere-2.6.1/bench_checks:module:7` · H `h/etapa-1/timing:module:19`
- `p/jointbench:score:95` — A `h/etapa-2/classic_worst_pair:module:36`
- `p/jointbench:arguments:147` — A `h/remediere-2.6.1/bench_checks:module:6`
- `p/measurement:MeasureConfig:379` — A `h/etapa-C2/before_after:module:23,30,33,38,44,59,62 h/etapa-C2/bench_c2:module:15 h/etapa-C2/bench_c2:stream:32 h/etapa-C2/run_ctx:module:7 h/etapa-C3/repro_c3:module:37,51 h/etapa-C3/run_ctx:module:7 h/etapa-C5/amplitude:clean_peaks:30 h/etapa-C5/amplitude_syn:run:13 h/etapa-C5/collin:module:15 h/etapa-C5/fragment:module:20,21 h/etapa-C5/resolutions:module:44,49 h/etapa-C5/rho_f:module:32 h/etapa-C5/streamdiff:module:10 h/etapa-C5/track_ends:module:32 h/etapa-D5/bench_one:module:14,43 h/etapa-D5/bench_one:stream:31`
- `p/measurement:MeasureConfig.__post_init__:405` — P `h/etapa-C2/before_after:module:23,30,33,38,44,59,62 h/etapa-C2/bench_c2:module:15 h/etapa-C2/bench_c2:stream:32 h/etapa-C2/run_ctx:module:7 h/etapa-C3/repro_c3:module:37,51 h/etapa-C3/run_ctx:module:7 h/etapa-C5/amplitude:clean_peaks:30 h/etapa-C5/amplitude_syn:run:13 h/etapa-C5/collin:module:15 h/etapa-C5/fragment:module:20,21 h/etapa-C5/resolutions:module:44,49 h/etapa-C5/rho_f:module:32 h/etapa-C5/streamdiff:module:10 h/etapa-C5/track_ends:module:32 h/etapa-D5/bench_one:module:14,43 h/etapa-D5/bench_one:stream:31`
- `p/measurement:analyze:1010` — A `h/etapa-C2/before_after:module:30 h/etapa-C2/before_after:measure:15 h/etapa-C2/bench_c2:ctx:27 h/etapa-C2/bench_c2:one:45,47 h/etapa-C3/repro_c3:module:37,51 h/etapa-C5/amplitude:clean_peaks:33 h/etapa-C5/amplitude_syn:run:16 h/etapa-C5/collin:module:15 h/etapa-C5/fragment:module:50 h/etapa-C5/resolutions:module:47,49,60 h/etapa-C5/streamdiff:module:11 h/etapa-C5/track_ends:module:69 h/etapa-D5/bench_one:module:25`
- `p/measurement:reconstruction_error:1065` — A `h/etapa-C5/resolutions:module:60`
- `p/optimize:fit_model:546` — A `h/etapa-2/classic_worst_pair:module:34 h/remediere-2.6.2/readonly_probe:module:32,33`
- `p/pipeline:set_mode:49` — A `h/remediere-2.6.2/before_after:module:29`
- `p/recognize:DecisionRule:38` — H `h/etapa-6/kernel_bench:decision:34`
- `p/recognize:DecisionRule.decide_status:201` — H `h/etapa-6/kernel_bench:decision:38`
- `p/recognize:StreamingRecognizer:465` — A `h/remediere-2.6.2/readonly_probe:module:48`
- `p/recognize:StreamingRecognizer.__init__:468` — P `h/remediere-2.6.2/readonly_probe:module:48`
- `p/recognize:StreamingRecognizer.push:522` — A `h/remediere-2.6.2/readonly_probe:module:48`
- `p/stage_d:EventSet.shape:163` — P `h/etapa-D3/d1_compare:module:27 h/etapa-D3/run_stage_d3:module:8 h/etapa-D4/run_events_d4:module:9 h/etapa-D4/run_stage_d4:module:8 h/etapa-D5/run_stage_d5:module:8`
- `p/stage_d:EventSet.save:228` — A `h/etapa-D/run_events:module:10 h/etapa-D4/run_events_d4:module:10`
- `p/stage_d:EventSet.load:251` — A `h/etapa-D/run_stage_d:module:6 h/etapa-D3/run_stage_d3:module:6 h/etapa-D4/run_stage_d4:module:6 h/etapa-D5/run_stage_d5:module:6`
- `p/stage_d:EventSet.from_dense:272` — A `h/etapa-D3/bias_probe:module:13 h/etapa-D3/d1_compare:module:20`
- `p/stage_d:collect_events:351` — A `h/etapa-D/run_events:module:7 h/etapa-D4/run_events_d4:module:7`
- `p/stage_d:design_for:537` — A `h/etapa-D3/bias_probe:module:14 h/etapa-D3/d1_compare:module:21`
- `p/stage_d:decompose_features:724` — A `h/etapa-D3/d1_compare:module:90,92`
- `p/stage_d:_columns:2357` — A `h/etapa-D3/bias_probe:module:20 h/etapa-D3/d1_compare:module:32,82`
- `p/stage_d:analyze:2366` — A `h/etapa-D/run_stage_d:module:9 h/etapa-D3/run_stage_d3:module:9 h/etapa-D4/run_stage_d4:module:9 h/etapa-D5/run_stage_d5:module:9`
- `p/stage_d:write_report:2863` — A `h/etapa-D/run_stage_d:module:11 h/etapa-D3/run_stage_d3:module:12 h/etapa-D4/run_stage_d4:module:12 h/etapa-D5/run_stage_d5:module:12`
- `p/state:Journal:62` — A `h/etapa-6/compare:load:15 h/remediere-2.6.2/audit-cercetare/cpu_compare:module:28 h/remediere-2.6.2/audit-cercetare/sim_research:module:29 h/remediere-2.6.2/before_after:module:26`
- `p/state:Journal.__init__:63` — P `h/etapa-6/compare:load:15 h/remediere-2.6.2/audit-cercetare/cpu_compare:module:28 h/remediere-2.6.2/audit-cercetare/sim_research:module:29 h/remediere-2.6.2/before_after:module:26`
- `p/state:Journal.__enter__:91` — P `h/etapa-6/compare:load:15 h/remediere-2.6.2/audit-cercetare/cpu_compare:module:28 h/remediere-2.6.2/audit-cercetare/sim_research:module:29 h/remediere-2.6.2/before_after:module:26`
- `p/state:Journal.__exit__:94` — P `h/etapa-6/compare:load:15 h/remediere-2.6.2/audit-cercetare/cpu_compare:module:28 h/remediere-2.6.2/audit-cercetare/sim_research:module:29 h/remediere-2.6.2/before_after:module:26`
- `p/state:Journal.get:97` — A `h/remediere-2.6.2/audit-cercetare/cpu_compare:module:30 h/remediere-2.6.2/audit-cercetare/sim_research:module:32`
- `p/state:Journal.trials:242` — A `h/etapa-6/compare:load:16 h/remediere-2.6.2/audit-cercetare/cpu_compare:module:29 h/remediere-2.6.2/audit-cercetare/sim_research:module:30 h/remediere-2.6.2/before_after:module:28`
- `p/surfaces:Measured.as_dict:129` — A `h/etapa-C3/repro_c3:module:46,55,63`
- `p/surfaces:select_frames:223` — A `h/etapa-C3/repro_c3:module:53`
- `p/surfaces:surface_descriptors:421` — A `h/etapa-C3/repro_c3:module:45`
- `p/surfaces:cross_resolution:662` — A `h/etapa-C3/repro_c3:module:55,63`
- `p/surfaces:interval_descriptors:785` — A `h/etapa-C2/before_after:measure:16 h/etapa-C2/bench_c2:ctx:28 h/etapa-C2/bench_c2:one:45,48`
- `p/surfaces:measure_interval:846` — A `h/etapa-C2/before_after:measure:13 h/etapa-C2/bench_c2:module:24,25`
- `p/tracking:Tracker.run:269` — A `h/etapa-C5/track_ends:module:74`
- `p/tracking:make_tracker:287` — A `h/etapa-C5/track_ends:module:73`
- `p/tracking:describe:1128` — A `h/etapa-C2/before_after:measure:16 h/etapa-C2/bench_c2:ctx:27 h/etapa-C2/bench_c2:one:45,47 h/etapa-C5/fragment:module:51 h/etapa-C5/resolutions:module:47,49 h/etapa-C5/streamdiff:module:11 h/etapa-D5/bench_one:module:25`
- `p/tracking:latency_report:1181` — A `h/etapa-D5/bench_one:module:43`
- `p/uncertainty:family:51` — A `h/etapa-D4/compare_d3_d4:_per_family:36 h/etapa-D5/compare_d1_d5:_fam:28`
- `p/validation:Observation:15` — A `h/remediere-2.6.1/fp:row:5` · H `h/etapa-6/kernel_bench:summary:45`
- `p/validation:Observation.__post_init__:28` — P `h/remediere-2.6.1/fp:row:5`
- `p/validation:Prediction:63` — A `h/remediere-2.6.1/fp:row:7`
- `p/validation:_count:119` — H `h/etapa-6/kernel_bench:summary:47`
- `p/validation:_summary:238` — H `h/etapa-6/kernel_bench:summary:50`
- `p/validation:evaluate:510` — A `h/remediere-2.6.1/fp:module:16`
- `p/validation:AcceptanceCriteria:826` — A `h/remediere-2.6.1/fp:module:18`
- `p/validation:AcceptanceCriteria.__post_init__:853` — P `h/remediere-2.6.1/fp:module:18`
- `p/validation:classify:1010` — A `h/remediere-2.6.1/fp:module:18`

Scripturi fără o țintă A, H, P sau R identificată în pachet: `h/etapa-2/wp_summary.py`, `h/etapa-6/gather_torch.py`, `h/etapa-C5/signals.py`, `h/remediere-2.6.1/drift.py`, `h/remediere-2.6.1/helpers.py`, `h/remediere-2.6.1/paired.py`, `h/remediere-2.6.1/summarize.py`, `h/remediere-2.6.2/audit-cercetare/return_shapes.py`.


Dispecerizarea prin `getattr`, tabele de callbackuri, funcții întoarse ca obiecte, monkeypatch, module încărcate după calea aleasă la rulare și biblioteci externe pot adăuga alte apeluri. Numele de metodă comun mai multor tipuri nu a fost atribuit unei clase doar pe baza ortografiei. Parametrii primiți din plug-in-uri pytest și callbackurile externe nu au un apelant direct în sursa proiectului. Sintaxa `lambda` fără un nume de definiție nu beneficiază de rând propriu.

Control de inventar: 104 fișiere auxiliare, 858 definiții auxiliare numite (inclusiv lambda atribuită unui nume), 61 scripturi istorice și 281 relații explicite de tip A din scripturile istorice către pachet. Relațiile sunt numărate o dată pentru fiecare triplet țintă, apelant și linie.
