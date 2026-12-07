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
