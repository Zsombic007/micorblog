from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import classification_report

ROOT = Path(__file__).resolve().parent.parent

model = joblib.load(ROOT/"models/spam.joblib")
posts = pd.read_csv(ROOT/"ml/eval_posts.csv")

for language, group in posts.groupby("language"):
    print(f"Language: {language}")
    print(classification_report(group["label"], model.predict(group["text"])))