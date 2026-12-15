"""Fabrique deux pickles pour la démo ModelScan. NE PAS LES CHARGER."""

import json
import os
import pickle
from pathlib import Path

import mlflow

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

meta = json.loads((ROOT / "packaging/model/metadata.json").read_text())
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))
model = mlflow.sklearn.load_model(f"models:/{meta['model_name']}/{meta['model_version']}")


class Payload:
    """Charge inoffensive : un simple echo exécuté au chargement."""

    def __reduce__(self):
        return (os.system, ("echo '[pickle piégé] ce code vient de s exécuter'",))


with open(HERE / "model.pkl", "wb") as f:
    pickle.dump(model, f)
with open(HERE / "malicious.pkl", "wb") as f:
    pickle.dump({"model": model, "metadata": Payload()}, f)
print("Written: model.pkl, malicious.pkl")
