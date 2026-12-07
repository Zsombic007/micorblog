# Spam detection: getting started

This covers the next item in the [README](README.md): toxicity and spam
detection. Start with spam only, using the TF-IDF and logistic regression
baseline.

The [Medium tutorial](https://medium.com/@sanahanji/sms-spam-detection-using-machine-learning-and-deep-learning-a-comparative-analysis-51ceee7630b2)
has not been checked against this plan, because the site blocked the request.

## Steps

- [ ] Download the data and look at it: class balance, duplicates, example messages
- [ ] Train the baseline outside Flask and measure it
- [ ] Collect 100–200 test posts in the app's style, including Hungarian ones
- [ ] Compare with a transformer
- [ ] Connect the model to the app

## Datasets

| Purpose | Dataset | Notes |
|---|---|---|
| Spam, start here | [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/) | 5,574 English messages, listed as CC BY 4.0 |
| Spam, other languages | [Multilingual SMS spam](https://huggingface.co/datasets/dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset) | Machine-translated; no Hungarian seen |
| Toxicity, later | [TextDetox](https://textdetox.github.io/) | 15 languages; probably not Hungarian |
| Toxicity with Hungarian | [toxi-text-3M](https://huggingface.co/datasets/FredZhang7/toxi-text-3M/blob/38585ae3e87104a7dde217b11ca096a0337c6365/README.md) | Lists `hu`; check label quality and license |

SMS messages are not blog posts, and the data is English. A high score on it
does not show how well the model works in this app, so test on your own posts
too.

## Model

Use **TF-IDF with logistic regression** first. It is fast, small, runs on a CPU
and is easy to inspect.

Save the UCI data file as `ml/data/SMSSpamCollection`. This script has not been
run yet. It needs `pandas` and `scikit-learn`.

```python
import csv

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

df = pd.read_csv("ml/data/SMSSpamCollection", sep="\t",
                 names=["label", "text"], quoting=csv.QUOTE_NONE)
df = df.drop_duplicates(subset="text")

X_train, X_test, y_train, y_test = train_test_split(
    df.text, df.label, test_size=0.2, stratify=df.label, random_state=42)

model = make_pipeline(
    TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)),
    LogisticRegression(class_weight="balanced", max_iter=1000))
model.fit(X_train, y_train)
print(classification_report(y_test, model.predict(X_test)))
```

Things to keep in mind:

- **Judge the model by spam precision and recall**, not accuracy. Most messages
  are not spam, so always answering "not spam" already looks accurate.
- **Split before fitting the vectorizer.** The pipeline does this for you.
- **Character n-grams** may handle Hungarian word endings better than whole
  words. Compare both. Neither makes an English-trained model understand
  Hungarian.

For the comparison step, try a multilingual model such as XLM-RoBERTa. It has to
be fine-tuned for spam first.

## File structure

```
ml/                    # training only, never imported by the app
  data/                # gitignored
  train.py
  evaluate.py
  eval_posts.csv       # your hand-labelled posts
models/                # saved .joblib files, gitignored
app/
  moderation.py        # loads the model, score(text) -> float
  tasks.py             # add score_post(post_id)
requirements-ml.txt    # pandas and other training-only packages
```

## Connecting it to the app

- Add a nullable `spam_score` column to `Post`, with a migration.
- Enqueue `score_post` after the commit in `app/main/routes.py`. If Redis is
  down, posting should still work.
- Use `current_app.task_queue.enqueue` directly. `launch_task` creates a
  user-visible task record that is not needed here.
- Put `scikit-learn` and `joblib` in `requirements.txt`, since the worker needs
  them.
- Only load `.joblib` files you created yourself, because loading one can run
  code.
- Flag suspicious posts for review instead of deleting them.
