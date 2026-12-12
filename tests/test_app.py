import pytest

from app.main import app


@pytest.fixture()
def client():
    return app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json["status"] == "ok"


def test_crud(client):
    client.post("/add", data={"text": "hello"})
    assert "hello" in client.get("/").get_data(as_text=True)
    client.post("/edit/1", data={"text": "changed"})
    page = client.get("/").get_data(as_text=True)
    assert "changed" in page and "hello" not in page
    client.post("/delete/1")
    assert "changed" not in client.get("/").get_data(as_text=True)


def test_metrics_and_visits(client):
    client.get("/")
    body = client.get("/metrics").get_data(as_text=True)
    assert "app_visits_total" in body and "app_visits_current_hour" in body
    assert client.get("/api/status").json["visits_current_hour"] >= 1
