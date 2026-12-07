from functools import lru_cache
from pathlib import Path

import joblib
from sentence_transformers import SentenceTransformer

MODEL_PATH = Path(__file__).resolve().parent.parent / "models"/"spam_embeddings.joblib"
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
@lru_cache(maxsize=1)
def _load_model():
    return SentenceTransformer(ENCODER_NAME), joblib.load(MODEL_PATH)

def spam_score(text):
    encoder,model = _load_model()
    return float(model.decision_function(encoder.encode([text]))[0])