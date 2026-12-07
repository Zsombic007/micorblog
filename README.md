# Microblog

A small social blogging web app built with Flask, based on Miguel Grinberg's
[Flask Mega-Tutorial](https://blog.miguelgrinberg.com/post/the-flask-mega-tutorial-part-i-hello-world).

## Features

- Registration, login and password reset by email
- Posts, user profiles, followers and an explore page
- Private messages with live unread notifications
- Full-text post search (Elasticsearch)
- Post translation (Microsoft Translator)
- Interface in English, Spanish and Hungarian
- Export of your posts by email, run as a background job (Redis and RQ)
- REST API for users, with token authentication

## Tech stack

Python, Flask, SQLAlchemy, Flask-Migrate, SQLite by default, Bootstrap 5,
Redis, RQ and Elasticsearch.

## Getting started

The commands below are for Windows PowerShell.

```powershell
git clone https://github.com/Zsombic007/micorblog.git
cd micorblog
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
flask db upgrade
flask translate compile
flask run
```

The app is then available at http://localhost:5000.

## Configuration

Settings are read from environment variables, or from a `.env` file in the
project root. Never commit that file.

| Variable | Purpose | If not set |
|---|---|---|
| `SECRET_KEY` | Signs sessions and password reset links | An insecure development value. **Always set it in production.** |
| `DATABASE_URL` | Database connection | SQLite file `app.db` |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD` | Outgoing email | Email does not work |
| `ELASTICSEARCH_URL` | Post search | Search returns no results |
| `MS_TRANSLATOR_KEY`, `MS_TRANSLATOR_REGION` | Post translation | Translation shows an error message |
| `REDIS_URL` | Background job queue | `redis://localhost:6379/0` |

## Background jobs

Exporting posts needs a running Redis server and a worker:

```bash
rq worker microblog-tasks
```

RQ workers do not run natively on Windows. See
[REDIS_WINDOWS_SETUP.md](REDIS_WINDOWS_SETUP.md) for a setup using WSL.

## API

All endpoints are under `/api`.

| Method | Path | Authentication | Description |
|---|---|---|---|
| POST | `/api/users` | None | Register a user (`username`, `email`, `password`) |
| POST | `/api/tokens` | Basic | Get a token, valid for one hour |
| DELETE | `/api/tokens` | Token | Revoke your token |
| GET | `/api/users` | Token | List users (paginated) |
| GET | `/api/users/<id>` | Token | Get one user |
| GET | `/api/users/<id>/followers` | Token | List a user's followers |
| GET | `/api/users/<id>/following` | Token | List who a user follows |
| PUT | `/api/users/<id>` | Token (own account only) | Update `username`, `email` or `about_me` |

Send the token in the `Authorization: Bearer <token>` header.

## Tests

```powershell
python tests.py
```

## Next feature: toxicity and spam detection

The next feature will probably be automatic detection of toxic and spam posts
using machine learning. The planned approach:

1. Train a simple baseline (TF-IDF with logistic regression) on a public dataset.
2. Compare it with a pretrained transformer model.
3. Score new posts in a background job, so posting stays fast.
4. Flag suspicious posts for review instead of deleting them automatically.

Posts can be written in several languages, so the model also has to be
evaluated on non-English text, including Hungarian.

## Other possible improvements

**Bugs and cleanup**

- Require login on `/search`, which currently fails for logged-out visitors
- Fix `seed.py`, which does not work with the application factory
- Remove the artificial 5-second delay per post in the export task

**Features**

- API endpoints for posts and messages
- Editing and deleting posts
- "Similar posts" and search by meaning using embeddings

**Quality and security**

- Tests for the API and the error pages
- Input validation in the API (types, lengths, allowed characters)
- Rate limiting for login, registration and token requests

**Deployment**

- Documented production setup (application server, worker, HTTPS)
- PostgreSQL instead of SQLite
- Automated tests on every push
