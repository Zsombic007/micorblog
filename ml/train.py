import csv
import html
from pathlib import Path

import joblib
import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report

from data_loading import train_test_data

ROOT = Path(__file__).resolve().parent.parent
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

train, sms_test = train_test_data()
encoder = SentenceTransformer(ENCODER_NAME)

model = LogisticRegression(class_weight="balanced", max_iter=100)
model.fit(encoder.encode(train["text"].tolist()), train["label"])

print("SMS test set")
predicted = model.predict(encoder.encode(sms_test["text"].tolist()))
print(classification_report(sms_test["label"], predicted))

(ROOT / "models").mkdir(exist_ok=True)
joblib.dump(model, ROOT / "models/spam_embeddings.joblib")