from functools import lru_cache
from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).resolve().parent.parent / "models"/"spam.joblib"

@lru_cache(maxsize=1)
def _load_model():
    return joblib.load(MODEL_PATH)

def spam_score(text):
    return float(_load_model().decision_function([text])[0])