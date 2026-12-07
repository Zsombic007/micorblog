import csv
from pathlib import Path
import html

import joblib
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import SVC
from sklearn.metrics import classification_report, ConfusionMatrixDisplay
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent.parent
data = pd.read_csv(ROOT/"ml/data/SpamVsHam.tsv", sep='\t', names=["label", "message"], quoting=csv.QUOTE_NONE)


data["message"] = data["message"].map(html.unescape)
data = data.drop_duplicates(subset="message")

X = data["message"]
y = data["label"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2,stratify=y, random_state=42)

model = make_pipeline(TfidfVectorizer(), SVC(kernel="linear"))
model.fit(X_train, y_train)
print(classification_report(y_test, model.predict(X_test)))

(ROOT / "models").mkdir(exist_ok=True)
joblib.dump(model, ROOT / "models/spam.joblib")

ConfusionMatrixDisplay.from_estimator(model, X_test, y_test)
plt.show()