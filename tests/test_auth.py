from __future__ import annotations


def test_unauthenticated_catalog_redirects(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_login_rejects_wrong_credentials(client):
    response = client.post(
        "/login",
        data={"username": "tester", "password": "wrong"},
    )

    assert response.status_code == 401
    assert b"Invalid username or password" in response.data
    assert client.get("/").status_code == 302


def test_login_allows_valid_credentials(client):
    response = client.post(
        "/login",
        data={"username": "tester", "password": "test-password"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    assert client.get("/").status_code == 200


def test_logout_clears_session(client):
    client.post(
        "/login",
        data={"username": "tester", "password": "test-password"},
    )

    response = client.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert client.get("/").status_code == 302
