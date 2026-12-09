import pytest

pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from rdie.config import OUT

pytestmark = pytest.mark.skipif(not (OUT / "forward.npz").exists(), reason="run the pipeline first")


@pytest.fixture(scope="module")
def client():
    from api.main import app
    return TestClient(app)


def test_health_and_series(client):
    assert client.get("/health").json()["status"] == "ok"
    s = client.get("/series", params={"limit": 3}).json()
    assert len(s) == 3


def test_forecast_and_policy_monotonic_in_service_level(client):
    sid = client.get("/series", params={"limit": 1}).json()[0]["series_id"]
    f = client.get(f"/forecast/{sid}").json()
    assert len(f["mean"]) == 28 and f["quantiles"]["0.95"][0] >= f["quantiles"]["0.05"][0]
    a = client.get(f"/policy/{sid}", params={"service_level": 0.90}).json()
    b = client.get(f"/policy/{sid}", params={"service_level": 0.99}).json()
    assert b["safety_stock"] >= a["safety_stock"] and b["order_up_to"] >= a["order_up_to"]
    assert client.get(f"/policy/{sid}", params={"lead_time": 21, "review_period": 14}).status_code == 422
    assert client.get("/forecast/nope").status_code == 404


def test_simulate_and_risk(client):
    r = client.post("/simulate", json={"model": "lgbm", "service_level": 0.95}).json()
    assert 0.5 < r["fill_rate"] <= 1 and r["total_cost"] > 0
    assert client.post("/simulate", json={"model": "bad"}).status_code == 422
    top = client.get("/risk", params={"top": 5}).json()
    assert len(top) == 5 and top[0]["risk_score"] >= top[-1]["risk_score"]
