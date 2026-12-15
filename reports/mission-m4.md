# Mission Lab 4 — Une image plus légère
Binôme : Zakia Hajouni, Chaima Razzeg Dit Guiras

## Le problème
L'image scoring-api pesait 535 Mo (docker images). Elle embarquait des paquets inutiles
pour servir le modèle ONNX, dont pandas (75 Mo), chargé seulement par un import en tête
de src/dataset_config.py.

## La démarche
Mesure avec docker history et du -sh /deps/* : presque tout le poids ajouté vient des
dépendances (pandas 75 Mo, onnxruntime 67 Mo, numpy 43 + 27 Mo, uvloop 17 Mo).
Changements :
1. import de pandas déplacé dans les fonctions qui l'utilisent, puis retiré de l'image ;
2. uvicorn[standard] remplacé par uvicorn ;
3. pip --no-compile et suppression des dossiers tests et __pycache__ dans le builder.
onnxruntime et numpy sont conservés : ils sont nécessaires à l'inférence.

Résultat : 535 -> 354 Mo (-34 %) ; inspect .Size : 125,2 -> 87,0 Mo (-30 %).

## La preuve
200 demandes identiques envoyées avant et après.

### Avant
~~~text
docker images : 535MB
inspect .Size : 125184780 octets
health : {"status":"ok","model_loaded":true}
predictions : 229afdb271af9105a17e3b60d591f63569f4bff8762d62b68b961aff4f9532a5  -
uid=10001(ml) gid=10001(ml) groups=10001(ml)
~~~


### Après

~~~text
docker images : 354MB
inspect .Size : 87041307 octets
health : {"status":"ok","model_loaded":true}
predictions : 229afdb271af9105a17e3b60d591f63569f4bff8762d62b68b961aff4f9532a5  -
uid=10001(ml) gid=10001(ml) groups=10001(ml)
PREDICTIONS IDENTIQUES
~~~


### Dépendances après

~~~text
62M	/deps/onnxruntime
27M	/deps/numpy.libs
22M	/deps/numpy
4.7M	/deps/pydantic_core
2.9M	/deps/yaml
2.0M	/deps/pydantic
1.5M	/deps/google
1012K	/deps/fastapi
~~~

## Les limites
- Sans uvloop ni httptools, le serveur peut être moins rapide sous forte charge (non mesuré).
- Sans fichiers .pyc, le démarrage du conteneur peut être plus lent (non mesuré).
- Les extras de uvicorn[standard] (websockets, rechargement) ne sont plus disponibles.
- Identité vérifiée sur les 200 lignes de test, pas sur toutes les entrées possibles.
- Si serve.py utilise un jour pandas, il faudra le remettre dans requirements.txt.
