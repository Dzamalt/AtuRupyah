import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_URI"] = "sqlite://"
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-that-is-long-enough-123")
os.environ.setdefault("SECRET_KEY", "test-secret")

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402


@pytest.fixture()
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _register_and_login(client, email="a@example.com", username="alice"):
    client.post("/api/auth/register", json={"username": username, "email": email, "password": "secret123"})
    res = client.post("/api/auth/login", json={"email": email, "password": "secret123"})
    return {"Authorization": f"Bearer {res.get_json()['access_token']}"}


@pytest.fixture()
def auth(client):
    return _register_and_login(client)


@pytest.fixture()
def other_auth(client):
    return _register_and_login(client, "b@example.com", "bob")
