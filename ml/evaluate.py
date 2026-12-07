from pathlib import Path

import joblib
from sentence_transformers import SentenceTransformer
from sklearn.metrics import classification_report

from data_loading import load_posts

ROOT = Path(__file__).resolve().parent.parent
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

encoder = SentenceTransformer(ENCODER_NAME)
model = joblib.load(ROOT/"models/spam_embeddings.joblib")



for language, group in load_posts().groupby("language"):
    predicted = model.predict(encoder.encode(group["text"].tolist()))
    spam = group["label"] == "spam"
    print(f"Language: {language}")
    print(classification_report(group["label"],predicted))
    print(f"Spam caught: {(predicted[spam] == "spam").sum()} of {spam.sum()}")
    print(f"Ham wrongly flagged: {(predicted[~spam] == "spam").sum()} of {(~spam).sum()}\n")