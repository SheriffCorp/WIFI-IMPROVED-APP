import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta, timezone

# Use an isolated temporary SQLite DB for tests
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["DISABLE_POLLER"] = "1"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-at-least-32-characters"
os.environ["ENCRYPTION_KEY"] = "test-encryption-key-at-least-32-characters"
os.environ["BOOTSTRAP_ADMIN_USERNAME"] = "test-admin"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "test-admin-password"
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "test-admin@example.com"

from app.core.database import engine, SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.crypto import decrypt_secret, encrypt_secret, SecretDecryptionError  # noqa: E402
from app.models.organization import Organization, PlanTier, OrgStatus  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.models.router import Router  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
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


def test_router_topology_validation(client):
    headers = _auth_header(client)
    site_resp = client.post("/api/v1/sites/", json={
        "name": "Topology Site",
        "code": "TOP",
    }, headers=headers)
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    root_resp = client.post("/api/v1/routers/", json={
        "site_id": site_id,
        "tag_id": "TOP-001",
        "router_name": "Topology Root",
    }, headers=headers)
    assert root_resp.status_code == 201
    root_id = root_resp.json()["id"]

    child_resp = client.post("/api/v1/routers/", json={
        "site_id": site_id,
        "tag_id": "TOP-002",
        "router_name": "Topology Child",
        "upstream_router_id": root_id,
    }, headers=headers)
    assert child_resp.status_code == 201
    child_id = child_resp.json()["id"]

    assert client.patch(
        f"/api/v1/routers/{root_id}",
        json={"upstream_router_id": child_id},
        headers=headers,
    ).status_code == 400

    assert client.patch(
        f"/api/v1/routers/{child_id}",
        json={"upstream_router_id": child_id},
        headers=headers,
    ).status_code == 400


def test_mikrotik_parser_and_role_permissions(client):
    headers = _auth_header(client)

    # Create a viewer user
    u = client.post("/api/v1/auth/users", json={
        "username": "viewer1",
        "password": "password1234",
        "role": "VIEWER",
    }, headers=headers)
    assert u.status_code == 201

    v_headers = _auth_header(client, "viewer1", "password1234")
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


def test_auth_hardening_and_tenant_isolation(client):
    headers = _auth_header(client)
    tenant_headers = _auth_header(client, "viewer1", "password1234")

    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "test-admin").one()
        other_org = Organization(
            name="Other Tenant",
            slug="other-tenant",
            plan=PlanTier.PRO,
            status=OrgStatus.ACTIVE,
            max_sites=10,
            max_routers=100,
        )
        db.add(other_org)
        db.flush()
        other_admin = User(
            organization_id=other_org.id,
            username="other-admin",
            hashed_password=hash_password("other-admin-password"),
            role=UserRole.ADMIN,
            is_active=True,
            email_verified=True,
        )
        other_site = Site(
            organization_id=other_org.id,
            name="Other Site",
            code="OTHER",
        )
        db.add_all([other_admin, other_site])
        db.flush()
        other_router = Router(
            site_id=other_site.id,
            tag_id="OTHER-001",
            router_name="Other Router",
            power_source="Grid",
        )
        otp_user = User(
            organization_id=admin.organization_id,
            username="otp-user",
            email="otp-user@example.com",
            hashed_password=hash_password("otp-user-password"),
            role=UserRole.VIEWER,
            is_active=True,
            email_verified=False,
            verification_token="123456",
            token_expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
        db.add_all([other_router, otp_user])
        db.commit()
        other_site_id = other_site.id
        other_router_id = other_router.id
    finally:
        db.close()

    assert client.get(f"/api/v1/sites/{other_site_id}", headers=tenant_headers).status_code == 404
    assert client.get(f"/api/v1/routers/{other_router_id}", headers=tenant_headers).status_code == 404
    assert client.get(f"/api/v1/mikrotik/health/{other_site_id}", headers=tenant_headers).status_code == 404

    for _ in range(5):
        response = client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "otp-user@example.com", "otp": "000000"},
        )
        assert response.status_code == 400
    assert client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "otp-user@example.com", "otp": "123456"},
    ).status_code == 400

    for _ in range(3):
        response = client.post(
            "/api/v1/auth/resend-verification",
            json={"email": "unknown@example.com"},
        )
        assert response.status_code == 200
    assert client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "unknown@example.com"},
    ).status_code == 429

    old_token = headers["Authorization"]
    assert client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "test-admin-password", "new_password": "new-admin-password"},
        headers=headers,
    ).status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": old_token}).status_code == 401
    assert _auth_header(client, "test-admin", "new-admin-password")


def test_secrets_fail_loudly_when_decryption_is_invalid():
    encrypted = encrypt_secret("sensitive-value")
    assert decrypt_secret(encrypted) == "sensitive-value"
    with pytest.raises(SecretDecryptionError):
        decrypt_secret("enc::invalid-token")


def test_router_delete_cascade_bssid_multitenant_and_csv_savepoint(client):
    from app.models.router import RouterStatus, UptimeEvent
    from app.services.notifications import _load_settings

    headers = _auth_header(client, "test-admin", "new-admin-password")
    site_resp = client.post("/api/v1/sites/", json={"name": "Cascade Site", "code": "CAS"}, headers=headers)
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    root_resp = client.post("/api/v1/routers/", json={
        "site_id": site_id,
        "tag_id": "CAS-001",
        "router_name": "Cascade Root",
        "bssid_2ghz": "AA:BB:CC:DD:EE:01",
    }, headers=headers)
    assert root_resp.status_code == 201
    root_id = root_resp.json()["id"]

    child_resp = client.post("/api/v1/routers/", json={
        "site_id": site_id,
        "tag_id": "CAS-002",
        "router_name": "Cascade Child",
        "upstream_router_id": root_id,
    }, headers=headers)
    assert child_resp.status_code == 201
    child_id = child_resp.json()["id"]

    db = SessionLocal()
    try:
        db.add(UptimeEvent(router_id=root_id, status=RouterStatus.ONLINE, response_ms=2.5))
        db.commit()
    finally:
        db.close()

    # Deleting root with uptime history & downstream child succeeds and detaches child
    assert client.delete(f"/api/v1/routers/{root_id}", headers=headers).status_code == 204
    child_after = client.get(f"/api/v1/routers/{child_id}", headers=headers)
    assert child_after.status_code == 200
    assert child_after.json()["upstream_router_id"] is None

    # CSV import: invalid row must not roll back earlier valid row
    csv_body = (
        "tag_id,router_name,gps_lat\n"
        "CAS-010,Valid CSV AP,-1.25\n"
        "CAS-011,Bad CSV AP,not-a-float\n"
    )
    csv_resp = client.post(
        "/api/v1/routers/import-csv",
        data={"site_id": str(site_id)},
        files={"file": ("routers.csv", csv_body, "text/csv")},
        headers=headers,
    )
    assert csv_resp.status_code == 200
    assert csv_resp.json()["created"] == 1
    assert csv_resp.json()["skipped"] == 1
    routers_list = client.get(f"/api/v1/routers/?site_id={site_id}", headers=headers).json()
    assert any(r["tag_id"] == "CAS-010" for r in routers_list)

    # Same BSSID in another organization does not collide, and missing org settings does not leak
    db = SessionLocal()
    try:
        org_b = Organization(
            name="Org B",
            slug="org-b-bssid",
            plan=PlanTier.PRO,
            status=OrgStatus.ACTIVE,
            max_sites=10,
            max_routers=100,
        )
        db.add(org_b)
        db.flush()
        site_b = Site(organization_id=org_b.id, name="Org B Site", code="ORGB")
        db.add(site_b)
        db.flush()
        db.add(Router(site_id=site_b.id, tag_id="ORGB-001", router_name="Org B AP", bssid_2ghz="AA:BB:CC:DD:EE:01"))
        db.commit()
        org_b_id = org_b.id
    finally:
        db.close()

    assert _load_settings(org_b_id) is None


def test_must_change_password_enforcement_and_new_token_on_change(client):
    db = SessionLocal()
    try:
        default_org = db.query(Organization).first()
        forced_user = User(
            organization_id=default_org.id,
            username="forced-change",
            email="forced@example.com",
            hashed_password=hash_password("temp-password-123"),
            role=UserRole.ADMIN,
            is_active=True,
            email_verified=True,
            must_change_password=True,
        )
        db.add(forced_user)
        db.commit()
    finally:
        db.close()

    forced_headers = _auth_header(client, "forced-change", "temp-password-123")
    # Restricted endpoints are blocked until password is changed
    assert client.get("/api/v1/sites/", headers=forced_headers).status_code == 403
    # /auth/me and /auth/change-password remain accessible
    assert client.get("/api/v1/auth/me", headers=forced_headers).status_code == 200

    chg = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "temp-password-123", "new_password": "permanent-password-123"},
        headers=forced_headers,
    )
    assert chg.status_code == 200
    new_token = chg.json()["access_token"]
    new_headers = {"Authorization": f"Bearer {new_token}"}
    assert client.get("/api/v1/sites/", headers=new_headers).status_code == 200
