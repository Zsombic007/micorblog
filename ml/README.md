# Spam detection

How the spam model is trained, tested and used in the app.

## Structure

```
ml/
  data/                  # gitignored
    SpamVsHam.tsv        # SMS Spam Collection (tab-separated)
    youtube_spam/        # YouTube Spam Collection (Youtube*.csv)
  data_loading.py        # loads and cleans the data
  train.py               # trains and saves the model
  evaluate.py            # tests the saved model on eval_posts.csv
  train_tfidf.py         # the old model, kept for comparison
  eval_posts.csv         # test posts, never train on these
  synthetic_posts.csv    # made-up posts, for training only
app/
  moderation.py          # scores one post
models/                  # gitignored
  spam_embeddings.joblib
```

`train_extra.py` and `train_embeddings.py` are earlier experiments. Nothing
below depends on them.

## How it works

An encoder (`paraphrase-multilingual-MiniLM-L12-v2`) turns each text into a list
of numbers, and a logistic regression classifier decides spam or ham from those
numbers. Only the classifier is saved to `models/`. The encoder is downloaded by
name the first time it is used.

## 1. Install

```powershell
venv\Scripts\pip install pandas scikit-learn joblib sentence-transformers
```

## 2. `ml/data_loading.py`

```python
"""Loads and cleans the data."""
import csv
import html
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

ML = Path(__file__).resolve().parent


def load_sms():
    data = pd.read_csv(ML / "data/SpamVsHam.tsv", sep="\t",
                       names=["label", "text"], quoting=csv.QUOTE_NONE)
    data["text"] = data["text"].map(html.unescape)
    return data.drop_duplicates(subset="text")


def load_youtube():
    files = sorted((ML / "data/youtube_spam").glob("Youtube*.csv"))
    if not files:
        raise SystemExit("No YouTube files in ml/data/youtube_spam")
    data = pd.concat([pd.read_csv(f, encoding="utf-8-sig") for f in files])
    text = (data["CONTENT"].map(html.unescape)
            .str.replace(r"<br\s*/?>", " ", regex=True)
            .str.replace("﻿", "").str.strip())
    label = data["CLASS"].map({1: "spam", 0: "ham"})
    return pd.DataFrame({"label": label, "text": text})


def load_synthetic():
    return pd.read_csv(ML / "synthetic_posts.csv")[["label", "text"]]


def load_posts():
    """Test posts. Never train on these."""
    return pd.read_csv(ML / "eval_posts.csv")


def train_test_data():
    sms = load_sms()
    sms_train, sms_test = train_test_split(
        sms, test_size=0.2, stratify=sms["label"], random_state=42)
    train = pd.concat([sms_train, load_youtube(), load_synthetic()])
    train = train.drop_duplicates(subset="text")
    # Remove anything that also appears in a test set.
    test_texts = pd.concat([sms_test["text"], load_posts()["text"]])
    return train[~train["text"].isin(test_texts)], sms_test
```

Do not name this file `datasets.py`: a popular library has the same name, and
the two can get mixed up.

## 3. `ml/train.py`

```python
from pathlib import Path

import joblib
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report

from data_loading import train_test_data

ROOT = Path(__file__).resolve().parent.parent
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

train, sms_test = train_test_data()
encoder = SentenceTransformer(ENCODER_NAME)

model = LogisticRegression(class_weight="balanced", max_iter=1000)
model.fit(encoder.encode(train["text"].tolist()), train["label"])

print("SMS test set")
predicted = model.predict(encoder.encode(sms_test["text"].tolist()))
print(classification_report(sms_test["label"], predicted))

(ROOT / "models").mkdir(exist_ok=True)
joblib.dump(model, ROOT / "models/spam_embeddings.joblib")
```

## 4. `ml/evaluate.py`

```python
from pathlib import Path

import joblib
from sentence_transformers import SentenceTransformer
from sklearn.metrics import classification_report

from data_loading import load_posts

ROOT = Path(__file__).resolve().parent.parent
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

encoder = SentenceTransformer(ENCODER_NAME)
model = joblib.load(ROOT / "models/spam_embeddings.joblib")

for language, group in load_posts().groupby("language"):
    predicted = model.predict(encoder.encode(group["text"].tolist()))
    spam = group["label"] == "spam"
    print(f"Language: {language}")
    print(classification_report(group["label"], predicted))
    print(f"Spam caught: {(predicted[spam] == 'spam').sum()} of {spam.sum()}")
    print(f"Ham wrongly flagged: {(predicted[~spam] == 'spam').sum()} of {(~spam).sum()}\n")
```

## 5. `app/moderation.py`

```python
from functools import lru_cache
from pathlib import Path

import joblib
from sentence_transformers import SentenceTransformer

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "spam_embeddings.joblib"
# Must be the same as in ml/train.py.
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"


@lru_cache(maxsize=1)
def _load_model():
    return SentenceTransformer(ENCODER_NAME), joblib.load(MODEL_PATH)


def spam_score(text):
    """Above 0 means spam; higher means more confident."""
    encoder, model = _load_model()
    return float(model.decision_function(encoder.encode([text]))[0])
```

## 6. Run

```powershell
venv\Scripts\python.exe ml\train.py
venv\Scripts\python.exe ml\evaluate.py
```

Try the app code without Redis. Replace `1` with the ID of one of your posts:

```powershell
venv\Scripts\python -c "from app.tasks import score_post; score_post(1)"
venv\Scripts\flask flagged
```

## Results

Measured on 7 December 2026.

| On `eval_posts.csv` | Old TF-IDF model | New model |
|---|---|---|
| Spam caught | 16 of 48 | 46 of 48 |
| Ham wrongly flagged | 2 of 72 | 20 of 72 |

On the SMS test set, the new model has 0.66 spam precision and 0.95 recall (old
model: 0.97 and 0.86).

The new model misses far less spam but raises many more false alarms, so only
flag posts for review. Never delete or hide them automatically. The test posts
and part of the training data are made up, so real results may be worse.

## Deploying

1. Add `sentence-transformers==6.3.0` to `requirements.txt`.
2. On the server: `pip install -r requirements.txt`, then `flask db upgrade`.
3. Copy `models/spam_embeddings.joblib` to the server, since Git ignores it.
4. Start the worker with
   `rq worker --worker-class rq.SimpleWorker microblog-tasks`. The default worker
   would reload the encoder for every post.
5. Restart the app.

Only load `.joblib` files you created yourself, because loading one can run code.
