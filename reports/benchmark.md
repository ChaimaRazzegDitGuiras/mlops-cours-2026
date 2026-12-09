# Benchmark de latence — german-credit, modèle v6

1000 appels par backend, après 10 appels de chauffe · x86_64 · Python 3.12.16

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 3.575 | 4.862 | 8.433 |
| onnx_python | 0.089 | 0.096 | 0.114 |
| onnx_batch_100 | 0.334 | 0.357 | 0.375 |

Accélération ONNX vs scikit-learn (P50, 1 ligne) : x40.3
