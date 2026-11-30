# Quote Generator with History (Flask + SQLite)

Core requirement: the browser calls **`POST /generate`** (Fetch API) → Flask fetches a quote from an external API
(DummyJSON, then ZenQuotes as backup) with Requests, validates it, and saves it to SQLite history.
If both APIs fail, nothing is saved; a saved quote is shown instead (flagged `fallback`).

## Run (Windows 11, VS Code terminal)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 for the public home page. Sign in at `/login` or create an account at `/register` · Tests: `pytest -q`

## Routes
GET / (public home; signed-in users see the quote generator) · GET /login · GET /register ·
POST /register · POST /login · POST /logout

Quote features require sign-in: POST /generate · GET /history (q, author, date, order, page, favorites) ·
DELETE /delete/<id> · DELETE /clear-history · POST /favorite/<id> · GET /export/csv · GET /analytics.

Accounts use email and password (8–128 characters); quote history is private to each account. Passwords are stored as
hashes. When upgrading an existing database, its old anonymous history is preserved but is not assigned to an account.

## GitHub
`git init && git add . && git commit -m "Quote generator" && git branch -M main && git remote add origin <URL> && git push -u origin main`

## Render
Build: `pip install -r requirements.txt` · Start: `gunicorn app:app` · Env: `SECRET_KEY`, and
`DATABASE_URL=sqlite:////var/data/quotes.db` with a Persistent Disk mounted at `/var/data` (otherwise history is lost on redeploy).
