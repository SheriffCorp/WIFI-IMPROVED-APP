import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Use an isolated temporary SQLite DB for tests
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["DISABLE_POLLER"] = "1"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-at-least-32-characters"
os.environ["BOOTSTRAP_ADMIN_USERNAME"] = "test-admin"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "test-admin-password"
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "test-admin@example.com"

from app.core.database import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if os.path.exists(_tmp_db.name):
        os.unlink(_tmp_db.name)


def _auth_header(client: TestClient, username: str = "test-admin", password: str = "test-admin-password"):
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_public_settings(client):
    assert client.get("/health").status_code == 200
    pub = client.get("/api/v1/settings/public")
    assert pub.status_code == 200
    assert "brand_name" in pub.json()


def test_sites_routers_maintenance_and_reports(client):
    headers = _auth_header(client)

    # Update white-label settings
    s_upd = client.patch("/api/v1/settings/", json={"brand_name": "Acme Wi-Fi"}, headers=headers)
    assert s_upd.status_code == 200
    assert s_upd.json()["brand_name"] == "Acme Wi-Fi"

    # Create a site
    site_resp = client.post("/api/v1/sites/", json={
        "name": "Test Campus",
        "code": "TC",
        "location": "Main St",
        "uplink_mbps": 300,
    }, headers=headers)
    assert site_resp.status_code == 201, site_resp.text
    site_id = site_resp.json()["id"]

    # Create root & child router
    r1 = client.post("/api/v1/routers/", json={
        "site_id": site_id,
        "tag_id": "TC-001",
        "router_name": "BlockA-1F-01",
        "power_source": "Grid-A",
        "purchase_cost": 4500.0,
        "gps_lat": -1.30,
        "gps_lon": 36.80,
    }, headers=headers)
    assert r1.status_code == 201, r1.text
    r1_id = r1.json()["id"]

    r2 = client.post("/api/v1/routers/", json={
        "site_id": site_id,
        "tag_id": "TC-002",
        "router_name": "BlockA-2F-01",
        "power_source": "Grid-A",
        "upstream_router_id": r1_id,
        "purchase_cost": 4500.0,
    }, headers=headers)
    assert r2.status_code == 201, r2.text

    # Blast radius on root should include child
    br = client.get(f"/api/v1/routers/{r1_id}/blast-radius", headers=headers)
    assert br.status_code == 200
    assert len(br.json()) == 1

    # Maintenance log
    m = client.post(f"/api/v1/routers/{r1_id}/maintenance", json={
        "action_type": "REPAIR",
        "description": "Replaced 12V adapter",
    }, headers=headers)
    assert m.status_code == 201

    logs = client.get(f"/api/v1/routers/{r1_id}/maintenance", headers=headers)
    assert logs.status_code == 200
    assert len(logs.json()) == 1

    # Executive report
    rep = client.get(f"/api/v1/routers/reports/summary?site_id={site_id}", headers=headers)
    assert rep.status_code == 200
    assert rep.json()["total_asset_value"] == 9000.0
    assert rep.json()["total_routers"] == 2

    # CSV & KML exports
    assert client.get(f"/api/v1/routers/export/csv?site_id={site_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/routers/export/kml?site_id={site_id}", headers=headers).status_code == 200


def test_mikrotik_parser_and_role_permissions(client):
    headers = _auth_header(client)

    # Create a viewer user
    u = client.post("/api/v1/auth/users", json={
        "username": "viewer1",
        "password": "password123",
        "role": "VIEWER",
    }, headers=headers)
    assert u.status_code == 201

    v_headers = _auth_header(client, "viewer1", "password123")
    # Viewer cannot access admin settings or create sites
    assert client.get("/api/v1/settings/", headers=v_headers).status_code == 403
    assert client.post("/api/v1/sites/", json={"name": "Nope", "code": "NP"}, headers=v_headers).status_code == 403

    # MikroTik parse works for admin/tech
    p = client.post("/api/v1/mikrotik/parse", json={
        "arp_dump": "0 D 192.168.88.10 AA:BB:CC:DD:EE:FF bridge",
        "dhcp_dump": "0 D 192.168.88.10 AA:BB:CC:DD:EE:FF hostname=AP-1",
    }, headers=headers)
    assert p.status_code == 200
    assert p.json()["merged_count"] == 1
