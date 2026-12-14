# Mission Lab 3 — Un défaut que le contrat laissait passer
Binôme : Zakia Hajouni, Chaima Razzeg Dit Guiras

## Le problème
Un export qui livre la durée en années au lieu de mois était accepté : les valeurs restent
dans les bornes larges [0 ; max + étendue], alors que toutes les durées sont fausses.

## La démarche
Une erreur x100 (src/simulate.py) était déjà bloquée par les bornes. Une erreur par division
ne l'est pas, car la borne basse vaut 0. Plutôt que de resserrer les bornes (risque de refuser
des valeurs rares mais valides), nous contrôlons la médiane de chaque colonne numérique :
entre la moitié et le double de celle d'entraînement. La règle est générée, sans nom de colonne.

## La preuve
### Avant
$ python -m src.validate_data /tmp/dataset_years.csv
{
  "success": true,
  "n_checks": 67,
  "n_failed": 0,
  "failed": [],
  "rows": 1000,
  "positive_rate": 0.3,
  "suite": "scoring_contract"
}
Code retour : 0


### Après (années, propre, drift, corrompu)
Les échecs de médiane ci-dessous portent sur la colonne duration.

$ python -m src.validate_data /tmp/dataset_years.csv
{
  "success": false,
  "n_checks": 74,
  "n_failed": 1,
  "failed": [
    "expect_column_median_to_be_between"
  ],
  "rows": 1000,
  "positive_rate": 0.3,
  "suite": "scoring_contract"
}
Code retour : 1
$ python -m src.validate_data data/raw/dataset.csv
{
  "success": true,
  "n_checks": 74,
  "n_failed": 0,
  "failed": [],
  "rows": 1000,
  "positive_rate": 0.3,
  "suite": "scoring_contract"
}
Code retour : 0
$ python -m src.validate_data /tmp/test_drifted.csv
{
  "success": true,
  "n_checks": 74,
  "n_failed": 0,
  "failed": [],
  "rows": 200,
  "positive_rate": 0.3,
  "suite": "scoring_contract"
}
Code retour : 0
$ python -m src.validate_data /tmp/dataset_corrupted.csv
{
  "success": false,
  "n_checks": 74,
  "n_failed": 4,
  "failed": [
    "expect_column_values_to_be_between",
    "expect_column_median_to_be_between",
    "expect_column_values_to_be_in_set",
    "expect_column_values_to_not_be_null"
  ],
  "rows": 1000,
  "positive_rate": 0.284,
  "suite": "scoring_contract"
}
Code retour : 1

## Les limites
- Un facteur inférieur à 2 passe (ex. montants convertis de DM en euros, divisés par 1,96).
- Une erreur touchant une minorité de lignes peut ne pas déplacer assez la médiane.
- Contrôle grossier pour les colonnes à très peu de valeurs (médiane 1).
- Les lignes dupliquées et les incohérences entre colonnes ne sont pas détectées.
- Les colonnes à médiane nulle ou négative ne sont pas couvertes.
