
### Run `images`

Static mining: 150 sessions, 10 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 1.0; static map: precision 0.596, recall 0.596.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 4101 | 26.92 | 26.88 | 26.92 | 113.5 | 0.53 | 0 | 0.6667 |
| cpe2024 | 17 | 1.43 | 1.67 | 8.9 | 47.2 | 1.27 | 21.6 | 0.0191 |
| arrival | 12 | 1.6 | 2.08 | 8.88 | 46.1 | 1.3 | 6.8 | 0.0208 |
| path | 12 | 1.82 | 2.38 | 12.47 | 60.9 | 0.99 | 6.9 | 0.0235 |
| coaccess | 12 | 1.7 | 2.42 | 7.75 | 36.9 | 1.63 | 6.7 | 0.022 |
| online | 12 | 1.7 | 2.42 | 4.55 | 20.8 | 2.88 | 37.5 | 0.022 |

### Run `large`

Static mining: 1500 sessions, 119 clusters, precision 1.0, recall 0.978.  
Online mining (last batch, vs drifted truth): precision 0.997, recall 0.809; static map: precision 0.509, recall 0.497.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 201001 | 27.11 | 27.13 | 27.11 | 92.3 | 1.66 | 0 | 0.6667 |
| cpe2024 | 803 | 6.57 | 8.41 | 12.94 | 58.0 | 2.65 | 264.1 | 0.0821 |
| arrival | 544 | 6.58 | 8.48 | 12.93 | 63.7 | 2.41 | 20.8 | 0.0818 |
| path | 544 | 6.07 | 6.28 | 11.26 | 56.0 | 2.74 | 20.6 | 0.0755 |
| coaccess | 544 | 2.65 | 5.36 | 6.78 | 31.7 | 4.84 | 19.6 | 0.0335 |
| online | 544 | 1.91 | 3.15 | 4.61 | 23.5 | 6.54 | 50.3 | 0.0244 |

### Run `small`

Static mining: 600 sessions, 40 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 0.925; static map: precision 0.518, recall 0.518.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 40401 | 27.09 | 26.99 | 27.09 | 93.4 | 1.64 | 0 | 0.6667 |
| cpe2024 | 169 | 4.63 | 5.48 | 14.01 | 58.3 | 2.63 | 63.3 | 0.0584 |
| arrival | 114 | 4.64 | 5.52 | 14.0 | 62.7 | 2.44 | 7.9 | 0.058 |
| path | 114 | 5.19 | 5.91 | 11.67 | 51.4 | 2.97 | 8.4 | 0.0648 |
| coaccess | 114 | 2.28 | 4.82 | 6.66 | 29.9 | 5.11 | 8.3 | 0.029 |
| online | 114 | 1.56 | 2.37 | 4.11 | 18.1 | 8.47 | 12.2 | 0.0201 |

### Run `small_loc0`

Static mining: 600 sessions, 40 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 0.925; static map: precision 0.518, recall 0.518.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 40401 | 27.09 | 26.99 | 27.09 | 94.2 | 1.61 | 0 | 0.6667 |
| cpe2024 | 169 | 7.06 | 7.12 | 26.48 | 113.8 | 1.34 | 76.3 | 0.0883 |
| arrival | 114 | 7.06 | 7.19 | 26.47 | 119.2 | 1.28 | 9.0 | 0.0878 |
| path | 114 | 9.48 | 9 | 11.67 | 60.3 | 2.52 | 8.5 | 0.1176 |
| coaccess | 114 | 2.29 | 4.89 | 6.55 | 30.0 | 5.08 | 7.9 | 0.0291 |
| online | 114 | 1.57 | 2.46 | 4.08 | 18.8 | 8.09 | 15.9 | 0.0203 |

### Run `small_loc08`

Static mining: 600 sessions, 40 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 0.925; static map: precision 0.518, recall 0.518.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 40401 | 27.09 | 26.99 | 27.09 | 78.9 | 1.93 | 0 | 0.6667 |
| cpe2024 | 169 | 3.74 | 4.92 | 8.97 | 31.4 | 4.85 | 60.1 | 0.0474 |
| arrival | 114 | 3.79 | 5.08 | 8.96 | 33.5 | 4.55 | 7.4 | 0.0476 |
| path | 114 | 3.51 | 4.87 | 11.67 | 43.7 | 3.49 | 7.5 | 0.0441 |
| coaccess | 114 | 2.24 | 4.71 | 6.68 | 24.4 | 6.24 | 7.8 | 0.0285 |
| online | 114 | 1.49 | 2.16 | 4.11 | 15.5 | 9.81 | 17.9 | 0.0193 |

### Run `small_nodrift`

Static mining: 600 sessions, 40 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 0.925; static map: precision 1.0, recall 1.0.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 40401 | 27.09 | 26.99 | 27.09 | 104.3 | 1.47 | 0 | 0.6667 |
| cpe2024 | 169 | 4.25 | 4.2 | 12.0 | 44.1 | 3.48 | 71.7 | 0.0537 |
| arrival | 114 | 4.26 | 4.22 | 11.99 | 46.7 | 3.29 | 9.1 | 0.0534 |
| path | 114 | 4.52 | 3.63 | 11.67 | 47.8 | 3.21 | 8.7 | 0.0566 |
| coaccess | 114 | 1.31 | 1.54 | 3.58 | 15.4 | 9.94 | 8.3 | 0.0171 |
| online | 114 | 1.4 | 1.83 | 3.81 | 18.8 | 8.18 | 21.9 | 0.0182 |

### Run `tiny`

Static mining: 150 sessions, 10 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 1.0; static map: precision 0.596, recall 0.596.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 4101 | 26.92 | 26.88 | 26.92 | 104.4 | 1.44 | 0 | 0.6667 |
| cpe2024 | 24 | 2.55 | 2.79 | 17.73 | 80.8 | 1.87 | 24.5 | 0.0335 |
| arrival | 19 | 2.7 | 3.17 | 17.73 | 81.5 | 1.85 | 7.4 | 0.035 |
| path | 19 | 3.68 | 4.33 | 13.6 | 62.1 | 2.42 | 7.2 | 0.0471 |
| coaccess | 19 | 2.12 | 3.33 | 7.8 | 35.0 | 4.3 | 7.0 | 0.0278 |
| online | 19 | 1.83 | 2.58 | 4.53 | 21.2 | 7.11 | 8.6 | 0.0242 |

### Run `wiki`

Static mining: 150 sessions, 10 clusters, precision 1.0, recall 1.0.  
Online mining (last batch, vs drifted truth): precision 1.0, recall 1.0; static map: precision 0.596, recall 0.596.

| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |
|---|---|---|---|---|---|---|---|---|
| raw | 4101 | 26.92 | 26.88 | 26.92 | 106.0 | 0.64 | 0 | 0.6667 |
| cpe2024 | 17 | 1.37 | 1.54 | 8.9 | 49.9 | 1.35 | 20.7 | 0.0183 |
| arrival | 11 | 1.58 | 2.08 | 8.88 | 44.6 | 1.52 | 6.6 | 0.0205 |
| path | 11 | 1.7 | 2.42 | 12.47 | 59.9 | 1.13 | 6.4 | 0.0219 |
| coaccess | 11 | 1.63 | 2.42 | 7.75 | 37.8 | 1.79 | 6.4 | 0.0211 |
| online | 11 | 1.63 | 2.42 | 4.55 | 21.7 | 3.11 | 37.2 | 0.0211 |