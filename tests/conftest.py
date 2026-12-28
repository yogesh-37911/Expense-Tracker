import pytest

from app import create_app, db


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, name="Alex User", email="alex@example.com", password="correct-horse-123"):
    return client.post("/auth/register", data={"full_name": name, "email": email, "password": password, "confirm_password": password}, follow_redirects=True)


def login(client, email="alex@example.com", password="correct-horse-123"):
    return client.post("/auth/login", data={"email": email, "password": password}, follow_redirects=True)

