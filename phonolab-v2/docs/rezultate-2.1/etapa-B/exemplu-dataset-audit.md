# Auditul datasetului (etapa B)

- Înregistrări: 5120 (vorbire 5120, negative 0); etichete: 27.
- Probleme semnalate la încărcare: {'unverified_provenance': 1}.

## Identitate și unitatea de analiză

- Unități: {'client_id': 5120}.
- **Toate segmentele de vorbire au o persoană (cont client_id sau persoană declarată): analiza între vorbitori este între persoane.**

| partiție | fișiere | înregistrări-sursă | persoane | identificatori care nu sunt persoane |
|---|---|---|---|---|
| train | 3072 | 96 | 24 | 0 |
| val | 1024 | 32 | 8 | 0 |
| test | 1024 | 32 | 8 | 0 |

## Scurgeri între partiții

- Conflicte raportate de încărcare: 0; persoane în mai multe partiții: 0; surse: 0; audio duplicat: 0.

## Etichete

- Etichete lipsă pe partiții: {'train': [], 'val': [], 'test': []}.
- Calitate (semnalări, nimic eliminat): {'dc_offset': 64}.

## Negative

- Pe partiții: {'train': (0, 0), 'val': (0, 0), 'test': (0, 0)} (fișiere, grupuri).
- Grupuri care traversează partițiile: 0; fără licență: 0.
- Categorii cerute lipsă în descoperire: ['keyboard', 'mouse', 'rustl', 'click', 'knock', 'wind', 'rain', 'engine', 'fan', 'noise', 'music', 'silence']; în validare: ['keyboard', 'mouse', 'rustl', 'click', 'knock', 'wind', 'rain', 'engine', 'fan', 'noise', 'music', 'silence'].

## Utilizare anterioară

- {'checked': False}
