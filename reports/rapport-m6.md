# Rapport — Lab 6 : CI/CD/CT de bout en bout

Binôme : Zakia Hajouni, Chaima Razzeg Dit Guiras · Fork : ChaimaRazzegDitGuiras/mlops-cours-2026 · Dataset : german-credit ·
Image en prod à la fin du lab : ghcr.io/chaimarazzegditguiras/mlops-cours-2026/scoring-api:2.1.13 · champion : v 9

## 1. Architecture

Trois chaînes qui ne communiquent que par Git.

    CI   (GitHub)   git push/PR --> GitHub Actions : ruff, pytest, build, test de fumée
                                    --> GHCR : scoring-api:2.1.N  (la CI POUSSE l'image)
                                    --> commit k8s/overlays/staging (la CI POUSSE dans Git)
    CD   (cluster)  Argo CD TIRE Git toutes les 60 s --> staging (scoring-staging) et prod (scoring)
                    KServe TIRE l'image sur GHCR (package public)
    CT   (poste)    Evidently --> rapport + lot dans MLflow (POUSSE) --> webhook (POST, jeton)
                    webhook --> KFP ct-pipeline (POUSSE un run) --> MLflow : @champion
                    bot GitOps --> commit du modèle sur main (POUSSE) --> CI --> staging --> canary prod

Qui pousse : la CI (image, tag de staging), le bot GitOps (modèle, canary, promotion), nous (PR).
Qui tire : Argo CD (manifests depuis Git), KServe (image depuis GHCR), KFP (lot depuis MLflow).
Le cluster n'est jamais joint par GitHub : il lit Git.

## 2. Temps du cycle

Démo de l'étape 9 (dérive simulée x1.8 sur duration, credit_amount et age ; horodatages du
journal du webhook et de git log, heure locale).

| Étape | Début | Fin | Durée |
|---|---|---|---|
| Dérive détectée → run KFP lancé | 21:43:51 | 21:43:57 | 6 s |
| Pipeline CT (ingest → gate) | 21:43:57 | 21:52:17 | 8 min 20 s |
| Commit du modèle → image publiée (CI) | 21:52:17 | 21:54:35 | 2 min 18 s |
| Image publiée → staging servi | 21:54:35 | 21:55:09 | 34 s |
| Canary 10 % → promotion 100 % | 21:55:09 | 21:57:08 | 1 min 59 s |
| **Cycle complet** | 21:43:51 | 21:57:08 | **13 min 17 s** |

L'étape qui domine est le pipeline CT (environ 63 % du cycle) : sept pods démarrent un par un
dans Kubeflow. Pour la raccourcir : garder les images du pipeline déjà présentes sur les nœuds,
fusionner validate et prepare dans un seul pod, réduire les délais de démarrage de chaque étape.
Viennent ensuite la CI (2 min 18 s, grâce au cache de build) et l'attente du canary.

## 3. Gates et décisions

- Gate de promotion (KFP, promotion-gate) : le challenger v9 est promu. Métrique primaire (roc_auc)
  et coût métier mesurés par la gate : v9 = 0.8094 / 108 ; champion remplacé v8 = 0.8094 / 108 (valeurs
  notées à sa propre promotion, sur son propre lot). Règles : métrique >= promotion_threshold ET
  coût du challenger <= coût du champion actuel sur le même lot récent. Décision : PROMUE.
- Un premier essai avec une dérive x2 a été arrêté AVANT l'entraînement par la gate de données
  validate-data (notre mission du Lab 3 : médiane de chaque colonne entre la moitié et le double
  de celle d'entraînement). Un lot dont les médianes sont multipliées par 2 est refusé : la chaîne se
  comporte comme prévu. La démo a été refaite avec x1.8.
- Canary : 10 % du trafic vers 2.1.13 à 21:55:09, analyse naïve du bot (50 prédictions sur la nouvelle
  révision, aucune erreur tolérée) : aucune erreur, promotion à 100 % à 21:57:08. La répartition
  90/10 n'a pas été mesurée pendant cette démo ; l'historique Git (git log -- k8s/overlays/prod)
  prouve le canary et la promotion.

## 4. Points d'attention

- Sécurité du webhook : jeton CT_WEBHOOK_TOKEN (dans .env, jamais dans Git), comparaison à temps
  constant, serveur lié à 127.0.0.1 (pas exposé au réseau), un seul ré-entraînement à la fois et
  10 minutes minimum entre deux (une alerte qui boucle ne lance pas dix pipelines).
- Gate automatique sur le CT : une étiquette corrompue peut produire un mauvais modèle. Garde-fous :
  gate de données, gate de promotion (métrique et coût), CI (tests, test de fumée), canary de 10 %.
  Pour un modèle de crédit (haut risque), il faudrait une validation humaine : le bot ouvrirait une PR.
- Retour arrière : gitops canary 0 (instantané, la révision précédente est chaude) ou gitops rollback
  (canary 0 et @champion restauré). Tout passe par un commit, donc relu et daté.
- Secrets : GITHUB_TOKEN (éphémère, géré par GitHub Actions), jeton du webhook dans .env,
  identifiants Git du poste utilisés par le bot. Rien de tout cela n'est dans Git.
- Mission : un conteneur qui tourne en root passait la CI ; un contrôle a été ajouté
  (reports/mission-m6.md).

## 5. Différences avec la prod

Secrets dans un gestionnaire (Vault, Sealed Secrets) plutôt que dans .env ; bot dans le cluster
avec une GitHub App limitée au dépôt ; PR plutôt que commit direct sur main (protection de
branche, relecture obligatoire) ; environnements séparés (clusters distincts, pas un seul kind) ;
stockage du modèle en registre (Git LFS ou S3) plutôt que dans Git ; données réellement récentes
et étiquetées (le lot de la démo est simulé) ; canary analysé sur des métriques métier et la
latence, pas sur 50 prédictions ; audit, sauvegarde et reprise après sinistre (le cluster a
d'ailleurs cessé de fonctionner pendant le lab : kube-proxy en boucle de redémarrage).

## 6. Captures d'écran

Fichiers dans reports/m6/ : argocd-synced.png (Applications Synced/Healthy), kfp-run-ct.png
(run CT réussi), kfp-gate.png (rapport de la gate), kfp-validate-echec.png (gate de données qui
refuse le lot x2), actions-vert.png (run vert), pr13-vert.png, pr12-rouge.png (mission),
kubectl-isvc.png (kubectl get isvc -n scoring).
