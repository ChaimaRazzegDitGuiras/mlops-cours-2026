# Mission M7 : un incident invisible sur nos tableaux de bord

Binôme : Zakia Hajouni et Chaima Razzeg Dit Guiras

## Le problème

Quand le trafic vers l'API de scoring s'arrête (client amont en panne, route coupée), **rien ne s'allume** : l'API répond `ok` à `/health`, il n'y a aucune 5xx, et nos règles (taux d'erreur, taux de refus, latence) n'ont « pas de données », donc ne tirent pas. Pour un service de crédit, c'est l'incident le plus silencieux : le service est sain en apparence mais ne sert plus personne.

## La démarche

1. Idée de départ : provoquer un score constant ou une variable vide. Écarté : il fallait modifier l'API, et le job de drift (PSI) aurait sans doute vu une partie de l'incident. Nous avons préféré l'arrêt du trafic : réaliste, prouvable en une commande, et invisible pour les 6 alertes du lab.
2. Première tentative ratée : nous avons cru avoir coupé le trafic, mais `traffic.py` tournait toujours (débit mesuré à 19,96 req/s, `pgrep` a montré les deux processus). La preuve « avant » de cette tentative était donc invalide ; nous l'avons jetée et refaite après `pkill -f monitoring/traffic.py`.
3. Les alertes par défaut de kube-prometheus-stack (`NodeFilesystem*`, `KubeAPIErrorBudgetBurn`, `Watchdog`) noyaient la sortie de `/api/v1/alerts` : nous avons filtré sur les alertes `Scoring*` pour la preuve.
4. Détection ajoutée : une `PrometheusRule` (`monitoring/scoring-alerts-m7.yaml`) qui alerte quand le débit `/predict` passe sous 0,05 req/s sur 5 min, pendant 2 min. Elle utilise `or vector(0)` car, sans trafic, la série de la règle d'enregistrement disparaît et l'expression resterait vide (donc muette).
5. Runbook `ScoringNoTraffic` ajouté à `monitoring/runbooks.md` (signification, confirmation, actions).

## La preuve

Les sorties brutes sont dans `reports/m7/mission-avant.txt`, `mission-pendant.txt` et `mission-apres.txt`.

**Avant (01:16:32 UTC)** : trafic coupé depuis plus de 6 min, règle absente.

    débit /predict : 0
    alertes Scoring* : aucune

`/health` répond `{"status":"ok","model_loaded":true}` : l'API est saine et aucune alerte ne prévient que plus personne ne l'appelle.

**Pendant (01:21:16 UTC)** : règle `ScoringNoTraffic` appliquée, trafic toujours coupé.

    débit /predict : 0
    alertes Scoring* : [('ScoringNoTraffic', 'firing')]

La notification `[FIRING] ScoringNoTraffic` est arrivée sur le webhook (capture `reports/m7/webhook-firing.png`).

**Après (01:28:11 UTC)** : trafic relancé depuis 5 min.

    débit /predict : 19.96 req/s
    alertes Scoring* : aucune

L'alerte s'est résolue d'elle-même (notification `[RESOLVED]`, capture `reports/m7/webhook-resolved.png`).

## Les limites

- Un arrêt de trafic **attendu** (nuit, week-end, maintenance) déclenche la même alerte : le seuil et le `for` sont à adapter à la saisonnalité réelle, ou à couvrir par un silence planifié dans Alertmanager.
- La règle ne regarde que le namespace `scoring` (production), pas `scoring-staging`.
- Elle ne distingue pas « plus de trafic » de « Prometheus ne scrape plus » : si la cible tombe, la règle tire aussi. `up == 0` reste à surveiller à part.
- Elle ne couvre pas les autres incidents silencieux envisagés : score constant, variable vide remplacée par une valeur par défaut, groupe sensible qui reçoit beaucoup plus de refus. Ils demanderaient une métrique dédiée (variance des scores, taux de valeurs manquantes par variable).
- Le webhook de test (webhook.site) n'est pas un canal d'astreinte réel.
