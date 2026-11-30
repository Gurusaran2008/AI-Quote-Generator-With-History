import pytest
import re
import sqlite3
from sqlalchemy import inspect
from app import create_app
from database import db
from models import User
import routes.quote_routes as qr
from werkzeug.security import check_password_hash

GOOD = {"quote_text": "Stay hungry.", "author": "Steve", "category": None, "source_api": "dummyjson"}

@pytest.fixture
def client():
    app = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    })
    with app.app_context():
        db.drop_all(); db.create_all()
        user = User(email="tester@example.com", password_hash="unused")
        db.session.add(user); db.session.commit()
        user_id = user.id
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True
    yield client

def test_generate_saves(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: dict(GOOD))
    r = client.post("/generate")
    assert r.status_code == 201 and r.json["quote"]["author"] == "Steve"
    assert client.get("/history").json["total"] == 1

def test_generate_get_not_allowed(client):
    assert client.get("/generate").status_code == 405

def test_duplicate_not_duplicated(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: dict(GOOD))
    client.post("/generate"); client.post("/generate")
    assert client.get("/history").json["total"] == 1

def test_api_failure_empty_db(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: None)
    assert client.post("/generate").status_code == 503
    assert client.get("/history").json["total"] == 0

def test_api_failure_uses_history_without_saving(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: dict(GOOD))
    client.post("/generate")
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: None)
    r = client.post("/generate")
    assert r.status_code == 200 and r.json["fallback"] is True
    assert client.get("/history").json["total"] == 1

def test_favorite_delete_and_invalid_id(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: dict(GOOD))
    qid = client.post("/generate").json["quote"]["id"]
    assert client.post(f"/favorite/{qid}").json["is_favorite"] is True
    assert client.get("/history?favorites=1").json["total"] == 1
    assert client.delete("/delete/999").status_code == 404
    assert client.post("/favorite/999").status_code == 404
    assert client.delete(f"/delete/{qid}").status_code == 200

def test_csv_and_analytics_and_clear(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: dict(GOOD))
    client.post("/generate")
    assert "Stay hungry." in client.get("/export/csv").text
    a = client.get("/analytics").json
    assert a["total"] == 1 and a["today"] == 1
    assert client.delete("/clear-history").json["deleted"] == 1

def test_quote_history_is_private_per_account(client, monkeypatch):
    monkeypatch.setattr(qr, "fetch_random_quote", lambda t: dict(GOOD))
    first_quote_id = client.post("/generate").json["quote"]["id"]

    second_client = client.application.test_client()
    assert second_client.get("/history").status_code == 401
    second_client.post("/register", data={
        "email": "second@example.com",
        "password": "secure-passphrase",
    })
    assert second_client.get("/history").json["total"] == 0

    second_quote_id = second_client.post("/generate").json["quote"]["id"]
    assert second_quote_id != first_quote_id
    assert second_client.delete(f"/delete/{first_quote_id}").status_code == 404
    assert client.get("/history").json["total"] == 1

@pytest.fixture
def auth_client():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    })
    with app.app_context():
        db.drop_all()
        db.create_all()
    return app.test_client()

def csrf_token(client):
    response = client.get("/login")
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True))
    assert match
    return match.group(1)

def test_login_and_registration_have_separate_pages(auth_client):
    root = auth_client.get("/")
    assert root.status_code == 200
    assert b"Small words." in root.data
    assert b'href="/login"' in root.data
    assert b'href="/register"' in root.data

    login_page = auth_client.get("/login")
    assert login_page.status_code == 200
    assert b"<h2 class=\"h3 mb-2\">Welcome back</h2>" in login_page.data
    assert b'href="/register"' in login_page.data
    assert b'action="/register"' not in login_page.data

    register_page = auth_client.get("/register")
    assert register_page.status_code == 200
    assert b"<h2 class=\"h3 mb-2\">Create your account</h2>" in register_page.data
    assert b'href="/login"' in register_page.data
    assert b'action="/login"' not in register_page.data

def test_signed_in_home_remains_the_quote_generator(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b'id="btn-new"' in response.data
    assert b"tester@example.com" in response.data

def test_signup_login_logout_and_csrf(auth_client):
    assert auth_client.get("/history").status_code == 401
    assert auth_client.post("/register", data={
        "email": "new@example.com",
        "password": "secure-passphrase",
    }).status_code == 400

    token = csrf_token(auth_client)
    response = auth_client.post("/register", data={
        "csrf_token": token,
        "email": "New@Example.com",
        "password": "secure-passphrase",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"new@example.com" in response.data
    assert auth_client.get("/history").status_code == 200

    with auth_client.application.app_context():
        user = User.query.filter_by(email="new@example.com").one()
        assert check_password_hash(user.password_hash, "secure-passphrase")
        assert user.password_hash != "secure-passphrase"

    auth_client.post("/logout", data={"csrf_token": token})
    assert auth_client.get("/history").status_code == 401

    response = auth_client.post("/login", data={
        "csrf_token": token,
        "email": "new@example.com",
        "password": "wrong-password",
    }, follow_redirects=True)
    assert b"Email or password is incorrect." in response.data

    response = auth_client.post("/login", data={
        "csrf_token": token,
        "email": "NEW@example.com",
        "password": "secure-passphrase",
    }, follow_redirects=True)
    assert b"new@example.com" in response.data

def test_legacy_quote_database_migrates_without_losing_history(tmp_path):
    database_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(database_path)
    connection.executescript("""
        CREATE TABLE quotes (
            id INTEGER PRIMARY KEY,
            quote_text TEXT NOT NULL,
            author VARCHAR(120) NOT NULL,
            category VARCHAR(60),
            created_at DATETIME,
            is_favorite BOOLEAN NOT NULL,
            source_api VARCHAR(40),
            CONSTRAINT uq_quote_author UNIQUE (quote_text, author)
        );
        INSERT INTO quotes (
            quote_text, author, category, created_at, is_favorite, source_api
        ) VALUES ('Legacy quote', 'Author', NULL, CURRENT_TIMESTAMP, 0, 'old');
    """)
    connection.commit()
    connection.close()

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(database_path),
    })
    with app.app_context():
        legacy_quote = qr.Quote.query.filter_by(quote_text="Legacy quote").one()
        assert legacy_quote.user_id is None
        unique_columns = [
            constraint["column_names"]
            for constraint in inspect(db.engine).get_unique_constraints("quotes")
        ]
        assert ["user_id", "quote_text", "author"] in unique_columns

        first_user = User(email="first@example.com", password_hash="unused")
        second_user = User(email="second@example.com", password_hash="unused")
        db.session.add_all([first_user, second_user])
        db.session.flush()
        db.session.add_all([
            qr.Quote(user_id=first_user.id, quote_text="Shared quote", author="Author"),
            qr.Quote(user_id=second_user.id, quote_text="Shared quote", author="Author"),
        ])
        db.session.commit()
