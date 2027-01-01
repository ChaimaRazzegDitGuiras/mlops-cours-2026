# Mission Lab 6 — Une régression que la chaîne ne voit pas
Binôme : Zakia Hajouni, Chaima Razzeg Dit Guiras

## Le problème
Notre Dockerfile fixe l'utilisateur non-root (USER 10001:10001, acquis du Lab 4). Si cette ligne
disparaît, le conteneur tourne en root : c'est une régression de sécurité en production (un
processus compromis aurait les droits root dans le conteneur). La CI ne la voit pas : les tests
vérifient l'API, et le test de fumée vérifie seulement que /health, /version et /predict répondent.

## La démarche
- Idée de départ : regarder ce que la CI ne contrôle pas. Elle teste le code, le contrat de l'API et
  le démarrage du conteneur, mais jamais l'identité du processus dans l'image.
- Régression : suppression de la ligne USER du Dockerfile (commit b7e3aa880cc73b7347614433eccec1815e02b0dd).
- Premier essai raté : nous avions poussé la régression et le contrôle avant d'ouvrir la PR. La CI n'a
  donc tourné qu'avec le contrôle (rouge), et nous n'avions aucun run vert avec la régression seule.
  Correction : le commit de régression a été poussé seul sur une branche de preuve (PR #13, jamais
  fusionnée, une PR ne publie aucune image).
- Contrôle ajouté : une étape du workflow, avant le test de fumée, lit la configuration de l'image
  (docker inspect, Config.User) et échoue si l'utilisateur est vide, 0 ou root.

## La preuve
Avant la régression, dans l'image construite : uid=10001(ml) (reports/m6/avant.txt).
Après la régression : uid=0(root) (reports/m6/apres.txt).

| Situation | Run de la CI | Résultat |
|---|---|---|
| Régression seule, sans contrôle | PR #13, commit b7e3aa880cc73b7347614433eccec1815e02b0dd : https://github.com/ChaimaRazzegDitGuiras/mlops-cours-2026/commit/b7e3aa880cc73b7347614433eccec1815e02b0dd | VERT : la chaîne laisse passer le root |
| Régression + contrôle | PR #12, commit 1cb9775a2ed26d10032cf4adcfdc128ca39a9aa9 : https://github.com/ChaimaRazzegDitGuiras/mlops-cours-2026/commit/1cb9775a2ed26d10032cf4adcfdc128ca39a9aa9 | ROUGE à l'étape « Contrôle — le conteneur ne tourne pas en root » (USER configuré : '') |
| Régression annulée + contrôle | PR #12, commit 437f8f0af6572ef1d74b57f5b5fc6be5e426a132 : https://github.com/ChaimaRazzegDitGuiras/mlops-cours-2026/commit/437f8f0af6572ef1d74b57f5b5fc6be5e426a132 | VERT |

Sur une PR, l'étape de déploiement de staging est sautée ; sur main, la même image aurait été
publiée sur GHCR puis déployée par Argo CD : le run vert de la PR #13 est donc bien un run
qui aurait laissé partir la régression en production.

## Les limites
- Le contrôle lit la configuration de l'image (Config.User), pas l'utilisateur réel à l'exécution : un
  ENTRYPOINT qui ferait su/sudo vers root passerait. Un test plus strict lancerait le conteneur et
  vérifierait id -u.
- Un USER numérique autre que 0 mais avec des droits excessifs (groupe privilégié) n'est pas détecté.
- Il ne couvre pas les autres régressions du même type : seuil de décision modifié, modèle dégradé,
  image de base non épinglée, paquet vulnérable (un scan Trivy serait l'étape suivante).
- Le contrôle ne tourne que sur la CI GitHub : un kubectl apply direct d'une autre image le contourne
  (une politique d'admission, par exemple runAsNonRoot dans le pod, le ferait côté cluster).
