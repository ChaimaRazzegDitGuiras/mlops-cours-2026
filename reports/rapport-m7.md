# Rapport — Lab 7 : monitoring du modèle de scoring

Binôme : Zakia Hajouni et Chaima Razzeg Dit Guiras

## 1. Architecture déployée

    Client -> Kourier (NodePort 30080) -> InferenceService scoring-model (Knative, révisions)
                                              |  /metrics + logs JSON des prédictions
    PodMonitor scoring-api --------> Prometheus --> règles (PrometheusRule) --> Alertmanager --> webhook (Secret slack-webhook)
                                              |
                                           Grafana (dashboard scoring-overview, ConfigMap versionnée)
    Alloy (logs des pods) --> Loki --> CronJob scoring-drift (Evidently, PSI) --> Pushgateway --> Prometheus
    Référence du drift : train.csv versionné par DVC (S3) ; rapport HTML déposé sur S3
    Déploiement : PR -> CI -> staging (Argo CD) -> canary prod -> analyse par métriques -> promotion/rollback par Git

## 2. Instrumentation et dashboard

L'API (`packaging/app/serve.py`) expose `/metrics` (prometheus-client) : `http_requests_total` (compteur par méthode, route, code : taux d'erreur), `ml_inference_latency_seconds` (histogramme : latence P95), `ml_prediction_score` (histogramme : distribution des scores), `ml_predictions_total` (compteur par modèle, version, décision : taux de refus), `ml_predictions_by_group_total` (par groupe d'attribut sensible : équité) et `ml_model_info` (version, seuil). Labels à valeurs bornées (pas d'identifiant ni de montant). Chaque prédiction est aussi journalisée en JSON (lue par Alloy, Loki, puis le job de drift). Le PodMonitor vise les pods (port 8000) et recopie les labels `revision` et `isvc`. Le dashboard `scoring-overview` (18 panneaux : SLO, modèle, drift, infra, logs) est versionné dans `monitoring/dashboards/` et chargé par une ConfigMap. Les tests `tests/test_monitoring.py` passent (13). Mesure en charge normale : environ 20 req/s, 0 erreur, taux de refus autour de 57 %.

## 3. Alertes

| Alerte | Condition (PromQL) | Sévérité | Runbook |
|---|---|---|---|
| ScoringHighLatency | `scoring:latency_p95:5m > 0.2` pendant 5 min | warning | runbooks.md#scoringhighlatency |
| ScoringErrorBudgetBurn | burn rate 14,4x (1 h et 5 min) ou 6x (6 h et 30 min) du budget 0,5 % | critical | runbooks.md#scoringerrorbudgetburn |
| ScoringDataDrift | `ml_drift_detected == 1` (PSI > 0,25) pendant 5 min | warning | runbooks.md#scoringdatadrift |
| ScoringPositiveRateShift | taux de refus 5 min à plus de 10 points du taux sur 6 h | warning | runbooks.md#scoringpositiverateshift |
| ScoringNoReplicaAvailable | aucun pod prêt en production pendant 2 min | critical | runbooks.md#scoringnoreplicaavailable |
| ScoringDriftJobStale | pas de publication du job de drift depuis 45 min | warning | runbooks.md#scoringdriftjobstale |
| ScoringNoTraffic (mission M7) | débit /predict sous 0,05 req/s pendant 2 min | warning | runbooks.md#scoringnotraffic |

Routage par sévérité (AlertmanagerConfig) vers un webhook dont l'URL est dans un Secret, pas dans Git ; test de bout en bout validé (notification `[FIRING]` reçue). Pourquoi un burn rate plutôt qu'un seuil brut ? Un seuil brut de taux d'erreur réveille l'astreinte pour un pic d'une minute. Le burn rate mesure la vitesse à laquelle le budget d'erreur du SLO (99,5 %) se consomme, et la double fenêtre évite de rester en alerte après la fin de l'incident.

## 4. Démo drift -> alerte -> ré-entraînement

Démo réalisée le 2027-01-02 (horodatages UTC, journal complet dans `reports/m7/demo-drift.txt`) :

| Horodatage (UTC) | Événement |
|---|---|
| 13:HH:MM | début du trafic dérivé (âge x0,6, montant x2,5), 20 req/s ; taux de refus de 57 % à environ 64 % |
| 13:18:20 | job de drift (CronJob lancé à la main) sur 5 000 demandes : `age` PSI 4,176 et `credit_amount` PSI 1,431 en dérive, 18 autres variables stables (2/20) ; métriques dans Prometheus |
| 13:22:48 | alerte `ScoringDataDrift` Firing (`age`, `credit_amount`), notification reçue sur le webhook |
| 13:23:49 | webhook de ré-entraînement (Lab 6) : HTTP 202, run KFP `731c3089-5ddd-4b80-bad8-554c5d83a930` |

État du run KFP : Running au moment du rendu. Sorties brutes : `reports/m7/drift-demo-job.txt` et `reports/m7/drift-demo-ct.txt`. La promotion automatique est désactivée (`CT_AUTO_PROMOTE=0`) : le modèle éventuel s'arrêterait au canary à 10 %, à juger par l'analyse de l'étape 5.

## 5. Analyse du canary

Canary défectueux simulé : déploiement en production de l'image du Lab 5 (`scoring-api:2.0.0`, sans `/metrics`) à 10 % (commit `canary 10% 2.0.0`). `monitoring/canary_analysis.py` compare le canary (révision 00014) à la stable (00012) :

| Garde-fou | Statut | Détail |
|---|---|---|
| observabilité | FAIL | canary non scrapé (up=0) |
| volume | WAIT | 0 requête /predict de chaque côté |
| erreurs | WAIT | pas de données |
| latence | WAIT | P95 indisponible |
| scores | WAIT | histogramme indisponible |
| décisions | WAIT | aucune décision |

Décision : **ROLLBACK**, appliquée par Git (commit `gitops(prod): rollback 0% 2.0.0`, Argo CD applique). Puis retour à la version saine : `gitops deploy --env prod --canary 100` (2.1.16). État final : `scoring-model` READY, LATEST 100, `/version` répond 2.1.16 et `ml_model_info` est exposé. Limite : pendant cette analyse, le trafic de test a reçu des 404 (routage en cours de bascule), donc les garde-fous de volume et de latence sont restés en attente ; la décision repose sur le seul garde-fou d'observabilité, qui suffisait à refuser la version.

## 6. Améliorations à prévoir

- Adapter les fenêtres du burn rate (30 jours de SLO réels) et garder chaque palier de canary plusieurs heures.
- Brancher Alertmanager directement sur le webhook de ré-entraînement (label `ct_trigger`) et rejouer la démo de drift.
- Suivre les performances réelles avec des labels retardés (décisions de crédit confirmées) : le drift des entrées ne dit pas si le modèle se dégrade.
- Un dashboard par équipe et une rétention courte des journaux (72 h, données personnelles).
- Corriger la restauration de `@champion` dans `gitops rollback` (erreur MLflow en fin de rollback, sans effet sur Git).
