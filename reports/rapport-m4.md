# Rapport — Lab 4 : packaging du modèle

Binôme : TODO · Dataset : voir `dataset.yaml` · Modèle : `scoring-model` v6

## 1. Comparatif des tailles

| Image | Taille | CVE HIGH + CRITICAL |
|---|---:|---:|
| `scoring-api:naive` | Non construite | Non scannée |
| `scoring-api:optimized` | 535 MB | 56 |
| `scoring-api:bentoml` | 1.44 GB | 117 |

L'image optimisée utilise une base Python slim, un build multi-stage et uniquement les dépendances nécessaires à l'exécution.

## 2. Comparatif des latences

Environnement : x86_64, Python 3.12.16. Mesures effectuées sur 1 000 appels par backend après 10 appels de chauffe. Dataset : german-credit.

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---:|---:|---:|
| sklearn_pipeline | 3.575 | 4.862 | 8.433 |
| onnx_python | 0.089 | 0.096 | 0.114 |
| onnx_batch_100 | 0.334 | 0.357 | 0.375 |

ONNX en prédiction individuelle est environ 40,3 fois plus rapide que sklearn en P50.

## 3. Interprétation

- L'image optimisée est plus petite grâce à `python:3.12-slim`, au build multi-stage et à l'installation des seules dépendances nécessaires.
- ONNX est plus rapide car son runtime optimise l'exécution du modèle et réduit une partie du surcoût de l'exécution Python de scikit-learn.
- Trivy détecte 56 vulnérabilités HIGH et aucune CRITICAL dans l'image optimisée. L'image BentoML présente 116 HIGH et 1 CRITICAL.
- ModelScan n'a pas pu être exécuté dans cet environnement.
- Le test du registry local est réussi : push, pull et démarrage de l'image avec health check valide.

## 4. Choix recommandé

Je recommande l'image FastAPI optimisée avec ONNX pour ce cas d'usage : elle est plus légère que l'image BentoML et offre de meilleures performances d'inférence que le pipeline sklearn. Les vulnérabilités Trivy doivent néanmoins être analysées et corrigées avant la mise en production.

## 5. Pistes d'amélioration

- Mettre à jour les dépendances et l'image de base, puis relancer Trivy pour mesurer la réduction des vulnérabilités.
- Automatiser les tests de parité sklearn/ONNX dans la CI et vérifier que l'écart maximal de probabilité reste inférieur à une tolérance définie.
- Ajouter un benchmark régulier pour suivre les latences P50, P95 et P99.
