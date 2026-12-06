# Identitatea vorbitorilor (Common Voice)

- Tabele Common Voice: 1, clipuri indexate: 160, conflicte în tabele: 0.
- Segmente: 5120; legate: 5120; conflicte: 0; nelegate: 0.
- Dovezi pentru segmentele legate: {'metadata': 4608, 'speaker_column': 4608, 'audio_match': 151, 'audio_match_source_group': 361}.
- Motivele segmentelor nelegate: {}.
- Identificatori din coloana `speaker`: 311 (legați: 311).
- **Persoane (conturi `client_id`): 40.** Segmente pe persoană: {'min': 128, 'median': 128.0, 'max': 128, 'count': 40}; clipuri pe persoană: {'min': 4, 'median': 4.0, 'max': 4, 'count': 40}; identificatori `speaker` pe persoană: {'min': 6, 'median': 8.0, 'max': 8, 'count': 40}; foneme pe persoană: {'min': 27, 'median': 27.0, 'max': 27, 'count': 40}.
- Persoane prezente în mai multe partiții declarate (scurgere): 0.
- Sex / vârstă (pe persoană, din metadatele Common Voice): {'speaker_gender': {'necunoscut': 40}, 'speaker_age': {'necunoscut': 40}}.
- Aplicat: True; repartizare nouă: True.

## Limitări

- client_id identifică un cont de contribuitor Common Voice, nu o persoană verificată biometric; o persoană poate avea mai multe conturi, iar un cont poate fi folosit de mai multe persoane.
- Segmentele nelegate nu primesc identitate inventată; analiza lor rămâne per înregistrare-sursă sau neverificată.
