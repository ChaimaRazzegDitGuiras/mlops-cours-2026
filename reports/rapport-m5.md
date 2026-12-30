# Rapport — Lab 5 : serving avec KServe

Binôme : Zakia Hajouni, Chaima Razzeg Dit Guiras · Dataset : german-credit · Modèle : `scoring-model` v 6 ·
Seuil de décision servi : 0.3182

## 1. Résumé

InferenceService `scoring-model` en mode Knative (KServe 0.21), image FastAPI + ONNX Runtime
`localhost:5001/scoring-api`, exposée par la passerelle Kourier (NodePort 30080, sélection par
l'en-tête Host). Autoscaling KPA sur le métrique rps (cible 200, fenêtre 60 s, 0 à 5 pods).
Version en production à la fin du lab : image 2.0.0 (canary promu à 100 %).

## 2. Benchmark de latence

~~~text
| Run | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|---|
| run_100 | 55696 | 467.5 | 5 | 18 | 73 | 0.00 |
| run_500 | 136269 | 759.3 | 350 | 520 | 660 | 0.00 |
| run_1000 | 140680 | 773.6 | 840 | 1100 | 1200 | 0.00 |
~~~

Point de saturation : le P99 décroche entre 100 et 500 utilisateurs (73 ms puis 660 ms) ; le débit
plafonne vers 770 req/s avec la commande par défaut, et 920 req/s avec `--processes 4`
(Locust partage les 8 cœurs de la machine avec le cluster, ce qui limite la mesure).

## 3. Scale-up observé

| Run | Pods (max observé) | CPU moyen par pod | Temps pour atteindre ce nombre de pods |
|---|---|---|---|
| run_100 | non relevé | non relevé | non relevé |
| run_500 | non relevé | non relevé | non relevé |
| run_1000 | non relevé | non relevé | non relevé |
| base_1000 (diagnostic, `--processes 4`) | 5 (maxReplicas atteint) | 600-640 m (limite 1000 m) | environ 50-60 s depuis 0 pod |

Les trois runs run_* ont été lancés sans relevé des pods ; la mesure détaillée a été faite sur
le run de diagnostic base_1000 (voir `reports/mission-m5.md`).

Scale-to-zero : délai observé avant 0 pod : non chronométré (configuré : fenêtre 60 s + délai
de 30 s) · démarrage à froid (`curl -w`) : 2,565 s, contre 0,0038 s pour l'appel suivant.

## 4. Analyse canary

- Répartition observée sur 200 requêtes : 186 × 1.0.0 / 14 × 2.0.0.
- Le split est-il cohérent avec 90/10 ? Attendu : 180 / 20. Écart de 6 requêtes ; l'écart-type
  d'un tirage binomial est d'environ 4,2 requêtes, donc l'écart est à 1,4 écart-type : cohérent.
- Décision : promotion à 100 %. La v2 ne diffère que par la route `/version` et la variable
  APP_VERSION, le modèle (v6) est identique et aucune erreur n'a été observée ; en cas de
  problème, le retour arrière consiste à remettre `canaryTrafficPercent` à 0.

## 5. Points d'amélioration

- Garder `minReplicas` à 1 ou plus et passer `maxReplicas` à 8 : à 1000 utilisateurs, le
  maximum de 5 pods est atteint. La mesure qui prouverait le gain : même run (1000 utilisateurs,
  90 s, `--processes 4`) avec un P95 inférieur ou égal à 900 ms et 0 erreur 502.
- Mettre une machine dédiée au générateur de charge : Locust à plus de 90 % de CPU fausse les mesures.

## 6. (Optionnel) Comparatif des serveurs et bonus batch

Non traité (Triton et BentoML non déployés).
