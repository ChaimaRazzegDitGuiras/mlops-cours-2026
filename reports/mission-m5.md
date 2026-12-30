# Mission Lab 5 — Tenir la charge mieux
Binôme : Zakia Hajouni, Chaima Razzeg Dit Guiras

## Le problème
À 1000 utilisateurs, le service plafonne vers 920 req/s (P95 1200 ms) et renvoie quelques
erreurs 502 (15 sur 83 275 requêtes). Les 5 pods sont déjà au maximum, mais leur CPU n'est
qu'à 60 % de la limite et les nœuds à 30 % : le service n'est pas saturé en CPU.

## La démarche
Hypothèse : avec minReplicas 0, le run démarre sur 0 pod ; les pods ont 48 à 58 s d'âge
pendant un run de 90 s, donc la charge arrive sur peu de pods au début et des requêtes
tombent sur des pods pas encore prêts (502). Un seul paramètre changé : minReplicas 0 -> 3.
Conditions identiques : mêmes 1000 utilisateurs, 90 s, --processes 4 (pour que Locust ne
sature pas), même image 1.0.0, mêmes ressources.
Résultat : erreurs 15 -> 0 ; P95 1200 -> 1300 ms (pas d'amélioration) ; P99 1800 -> 1500 ms.
Pistes non testées faute de temps : maxReplicas 8, scaleTarget plus bas.

## La preuve
Mesure de départ (minReplicas 0) puis essai (minReplicas 3) :

~~~text
| Run | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|---|
| base_1000 | 83275 | 922.5 | 780 | 1200 | 1800 | 0.02 |
| Run | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|---|
| essai_minrep3 | 81858 | 905.9 | 820 | 1300 | 1500 | 0.00 |
~~~

Commande de l'essai : kubectl patch isvc scoring-model -n scoring --type merge
-p '{"spec":{"predictor":{"minReplicas":3}}}', puis le même run Locust (voir ci-dessus).
Les erreurs de la mesure de départ étaient 15 x « 502 Bad Gateway » sur /predict.

Mesures en plein run (essai) :

~~~text
--- KPA / pods ---
NAME                                                                           DESIREDSCALE   ACTUALSCALE   READY   REASON
podautoscaler.autoscaling.internal.knative.dev/scoring-model-predictor-00001   0              0             False   NoTraffic
podautoscaler.autoscaling.internal.knative.dev/scoring-model-predictor-00002   0              0             False   NoTraffic
podautoscaler.autoscaling.internal.knative.dev/scoring-model-predictor-00003   5              5             True    

NAME                                                            READY   STATUS    RESTARTS   AGE
pod/scoring-model-predictor-00003-deployment-5b945d54d6-d8zxv   2/2     Running   0          73s
pod/scoring-model-predictor-00003-deployment-5b945d54d6-ftqw6   2/2     Running   0          73s
pod/scoring-model-predictor-00003-deployment-5b945d54d6-gw46r   2/2     Running   0          51s
pod/scoring-model-predictor-00003-deployment-5b945d54d6-mzsrv   2/2     Running   0          73s
pod/scoring-model-predictor-00003-deployment-5b945d54d6-rrlxd   2/2     Running   0          51s
--- CPU pods ---
POD                                                         NAME               CPU(cores)   MEMORY(bytes)   
scoring-model-predictor-00003-deployment-5b945d54d6-d8zxv   kserve-container   541m         75Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-d8zxv   queue-proxy        115m         40Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-ftqw6   kserve-container   582m         75Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-ftqw6   queue-proxy        136m         41Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-gw46r   kserve-container   549m         70Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-gw46r   queue-proxy        111m         31Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-mzsrv   kserve-container   600m         78Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-mzsrv   queue-proxy        139m         39Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-rrlxd   kserve-container   533m         70Mi            
scoring-model-predictor-00003-deployment-5b945d54d6-rrlxd   queue-proxy        111m         34Mi            
--- CPU noeuds ---
NAME                      CPU(cores)   CPU(%)   MEMORY(bytes)   MEMORY(%)   
mlops-lab-control-plane   195m         2%       2023Mi          12%         
mlops-lab-worker          2205m        27%      1493Mi          9%          
mlops-lab-worker2         2740m        34%      1812Mi          11%         
~~~

## Coût de la solution
3 pods tournent en permanence, même sans trafic (3 x 200 m de CPU et 256 Mi de mémoire
demandés). On perd le scale-to-zero : à 0 pod, le premier appel prenait 2,57 s
(démarrage à froid), contre 0,004 s ensuite.

## Les limites
- Un seul run par configuration : la variance entre deux runs n'est pas mesurée.
- 15 erreurs est un petit échantillon ; le gain en erreurs est réel mais peu précis.
- Le P95 n'est pas amélioré : à ce niveau de charge il est limité par le nombre de pods
  (5 maximum) et par Locust, qui partage les 8 cœurs de la machine avec le cluster.
- maxReplicas et scaleTarget n'ont pas été testés.
