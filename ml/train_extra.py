"""Compare training sets and vectorizers for the spam model.

Only reports metrics. Nothing is saved and no eval_posts.csv text is printed.
"""
import csv
import html
from pathlib import Path

import pandas as pd
from scipy.stats import binomtest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVC

ML = Path(__file__).resolve().parent


def normalize(texts):
    return texts.str.casefold().str.split().str.join(" ")


def load_sms():
    data = pd.read_csv(ML / "data/SpamVsHam.tsv", sep="\t", names=["label", "message"],
                       quoting=csv.QUOTE_NONE)
    data["message"] = data["message"].map(html.unescape)
    return data.drop_duplicates(subset="message")


def load_youtube():
    files = sorted((ML / "data/youtube_spam").glob("Youtube*.csv"))
    if not files:
        raise SystemExit("YouTube Spam Collection not found in ml/data/youtube_spam")
    data = pd.concat([pd.read_csv(f, encoding="utf-8-sig") for f in files])
    message = (data["CONTENT"].map(html.unescape)
               .str.replace(r"<br\s*/?>", " ", regex=True)
               .str.replace("﻿", "").str.strip())
    label = data["CLASS"].map({1: "spam", 0: "ham"})
    return pd.DataFrame({"label": label, "message": message}).drop_duplicates(subset="message")


def load_synthetic():
    data = pd.read_csv(ML / "synthetic_posts.csv").rename(columns={"text": "message"})
    return data[["label", "message"]]


sms = load_sms()
sms_train, sms_test = train_test_split(sms, test_size=0.2, stratify=sms["label"],
                                       random_state=42)
posts = pd.read_csv(ML / "eval_posts.csv")

test_sets = {"sms": (sms_test["message"], sms_test["label"])}
for language in ["en", "es", "hu"]:
    subset = posts[posts["language"] == language]
    test_sets[language] = (subset["text"], subset["label"])

youtube = load_youtube()
synthetic = load_synthetic()
train_sets = {
    "sms": [sms_train],
    "sms+yt": [sms_train, youtube],
    "sms+yt+syn": [sms_train, youtube, synthetic],
}
vectorizers = {
    "word": lambda: TfidfVectorizer(),
    "char": lambda: TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)),
}

# Extra data must not contain any test message.
test_keys = set()
for texts, _ in test_sets.values():
    test_keys |= set(normalize(texts))
for name, extra in [("youtube", youtube), ("synthetic", synthetic)]:
    print(f"{name}: {len(extra)} rows, {(extra['label'] == 'spam').sum()} spam, "
          f"{normalize(extra['message']).isin(test_keys).sum()} also in a test set (removed)")

print("\nTest sets:")
for name, (_, y) in test_sets.items():
    print(f"  {name}: {(y == 'spam').sum()} spam, {(y == 'ham').sum()} ham")

predictions, results = {}, []
for vec_name, make_vectorizer in vectorizers.items():
    for train_name, parts in train_sets.items():
        extra = [p[~normalize(p["message"]).isin(test_keys)] for p in parts[1:]]
        train = pd.concat([parts[0], *extra]).drop_duplicates(subset="message")
        model = make_pipeline(make_vectorizer(), SVC(kernel="linear"))
        model.fit(train["message"], train["label"])
        for test_name, (X, y) in test_sets.items():
            pred = model.predict(X)
            predictions[vec_name, train_name, test_name] = pred
            spam, flagged = (y == "spam").to_numpy(), pred == "spam"
            caught, false_alarms = (spam & flagged).sum(), (~spam & flagged).sum()
            results.append({
                "vectorizer": vec_name, "train": train_name, "test": test_name,
                "precision": caught / flagged.sum() if flagged.sum() else float("nan"),
                "recall": caught / spam.sum(),
                "caught": f"{caught}/{spam.sum()}",
                "false_alarms": f"{false_alarms}/{(~spam).sum()}",
            })

results = pd.DataFrame(results)
for test_name in test_sets:
    print(f"\n=== {test_name} ===")
    print(results[results["test"] == test_name].drop(columns="test")
          .to_string(index=False, float_format="%.2f"))

# Paired exact (McNemar) test against the current setup: of the posts where the two
# models differ in being right, is the split further from 50/50 than chance?
print("\n=== versus word/sms (the current setup) ===")
pooled = ["en", "es", "hu"]
for vec_name in vectorizers:
    for train_name in train_sets:
        if (vec_name, train_name) == ("word", "sms"):
            continue
        for group_name, group in [("sms", ["sms"]), ("en", ["en"]), ("es", ["es"]),
                                  ("hu", ["hu"]), ("en+es+hu", pooled)]:
            fixed = broken = 0
            for test_name in group:
                y = test_sets[test_name][1].to_numpy()
                old = predictions["word", "sms", test_name] == y
                new = predictions[vec_name, train_name, test_name] == y
                fixed += (new & ~old).sum()
                broken += (old & ~new).sum()
            p = binomtest(int(fixed), int(fixed + broken)).pvalue if fixed + broken else 1.0
            print(f"{vec_name:5}{train_name:12}{group_name:10}"
                  f"fixed {fixed:3}  broke {broken:3}  p={p:.4f}")
