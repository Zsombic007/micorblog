"""Compare TF-IDF + SVC with multilingual embeddings + logistic regression.

Both train on the same SMS split. Nothing is saved to models/.
"""
import csv
import html
from pathlib import Path
import joblib

import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parent.parent
data = pd.read_csv(ROOT / "ml/data/SpamVsHam.tsv", sep="\t",
                   names=["label", "message"], quoting=csv.QUOTE_NONE)
data["message"] = data["message"].map(html.unescape)
data = data.drop_duplicates(subset="message")
posts = pd.read_csv(ROOT / "ml/eval_posts.csv")

X_train, X_test, y_train, y_test = train_test_split(
    data.message, data.label, test_size=0.2, stratify=data.label, random_state=42)

test_sets = {"sms": (X_test, y_test)}
for language, group in posts.groupby("language"):
    test_sets[language] = (group.text, group.label)

encoder = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")


def encode(texts):
    return encoder.encode(list(texts))


tfidf = make_pipeline(TfidfVectorizer(), SVC(kernel="linear")).fit(X_train, y_train)
logreg = LogisticRegression(class_weight="balanced", max_iter=1000)
logreg.fit(encode(X_train), y_train)

models = {
    "tfidf+svc": (tfidf, lambda texts: texts),
    "embeddings+logreg": (logreg, encode),
}

# AP (average precision) rates the ranking of posts, whatever the threshold.
print(f"{'model':18} {'set':4} precision recall false_alarms    AP")
for name, (model, prepare) in models.items():
    for set_name, (texts, labels) in test_sets.items():
        features = prepare(texts)
        predicted = model.predict(features)
        precision, recall, _, _ = precision_recall_fscore_support(
            labels, predicted, pos_label="spam", average="binary", zero_division=0)
        false_alarms = ((predicted == "spam") & (labels == "ham")).sum()
        ap = average_precision_score(labels == "spam", model.decision_function(features))
        print(f"{name:18} {set_name:4} {precision:9.2f} {recall:6.2f} "
              f"{false_alarms:5} of {(labels == 'ham').sum():<4} {ap:5.2f}")
