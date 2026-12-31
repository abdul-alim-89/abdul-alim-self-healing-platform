import pytest

from types import SimpleNamespace
from fastapi.testclient import TestClient

from app.main import app
from app.auth.dependencies import get_current_user


@pytest.fixture
def client():
    return TestClient(app)


def override_user(monkeypatch, role="developer"):
    user = SimpleNamespace(
        id=1,
        role=role,
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )


def test_search_code_success(client, monkeypatch):
    from app.api.v1 import search as search_api

    override_user(monkeypatch)

    monkeypatch.setattr(
        search_api,
        "search_code_chunks",
        lambda **kwargs: {
            "items": [],
            "total": 1,
            "page": 1,
            "page_size": 20,
        },
    )

    monkeypatch.setattr(
        search_api,
        "search_past_fixes",
        lambda **kwargs: {
            "items": [
                {
                    "id": 1,
                    "repo": "test-repo",
                    "commit_sha": "abc1234",
                    "diff_hash": "a" * 64,
                    "diff": "return user.name",
                    "risk": "low",
                    "cause": "Missing user validation",
                }
            ],
            "total": 1,
        },
    )

    response = client.get(
        "/api/v1/search",
        params={"q": "user"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["fixes_total"] == 1
    assert data["fixes"][0]["repo"] == "test-repo"
    assert data["fixes"][0]["risk"] == "low"


def test_search_code_pagination(client, monkeypatch):
    from app.api.v1 import search as search_api

    override_user(monkeypatch)

    def fake_code_search(**kwargs):
        assert kwargs["page"] == 2
        assert kwargs["page_size"] == 5

        return {
            "items": [],
            "total": 10,
            "page": 2,
            "page_size": 5,
        }

    def fake_fix_search(**kwargs):
        assert kwargs["page"] == 2
        assert kwargs["page_size"] == 5

        return {
            "items": [],
            "total": 3,
        }

    monkeypatch.setattr(
        search_api,
        "search_code_chunks",
        fake_code_search,
    )

    monkeypatch.setattr(
        search_api,
        "search_past_fixes",
        fake_fix_search,
    )

    response = client.get(
        "/api/v1/search",
        params={
            "q": "user",
            "page": 2,
            "page_size": 5,
        },
    )

    assert response.status_code == 200
    assert response.json()["page"] == 2
    assert response.json()["fixes_total"] == 3


def test_search_code_unauthenticated(client):
    response = client.get(
        "/api/v1/search",
        params={"q": "user"},
    )

    assert response.status_code == 401


def test_search_code_forbidden(client, monkeypatch):
    override_user(monkeypatch, role="admin")

    response = client.get(
        "/api/v1/search",
        params={"q": "user"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"q": ""},
        {"q": "test", "page": 0},
        {"q": "test", "page_size": 0},
        {"q": "test", "page_size": 101},
    ],
)
def test_search_code_invalid_parameters(
    client,
    monkeypatch,
    params,
):
    override_user(monkeypatch)

    response = client.get(
        "/api/v1/search",
        params=params,
    )

    assert response.status_code == 422