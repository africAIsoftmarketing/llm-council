"""v46 Chariow payments — integration tests against a running backend + mock Chariow.

Setup (see README, "Tests Chariow"):
  uvicorn backend.tests.chariow_mock:app --port 8199
  backend started with DEV_AUTH=1, CHARIOW_API_KEY=sk_test_local,
  CHARIOW_PULSE_SECRET=whsec_testsecret123, CHARIOW_API_BASE=http://localhost:8199/v1
  REACT_APP_BACKEND_URL=<backend> CHARIOW_MOCK_URL=http://localhost:8199 pytest backend/tests/test_chariow.py
"""
import os
import json
import hmac
import uuid
import hashlib
import threading

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
MOCK_URL = os.environ.get("CHARIOW_MOCK_URL", "").rstrip("/")
SECRET = os.environ.get("CHARIOW_PULSE_SECRET", "whsec_testsecret123")
ADMIN_EMAIL = "somecedric@gmail.com"

pytestmark = pytest.mark.skipif(not (BASE_URL and MOCK_URL), reason="needs REACT_APP_BACKEND_URL and CHARIOW_MOCK_URL")


def _login(email):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/dev-login", json={"email": email}, timeout=30)
    assert r.status_code == 200, r.text
    return s


def _me(s):
    return s.get(f"{BASE_URL}/api/auth/me").json()


def _pulse(payload, event="successful.sale", secret=SECRET, delivery=None, sig=None):
    raw = json.dumps(payload).encode()
    signature = sig if sig is not None else "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return requests.post(f"{BASE_URL}/api/payments/chariow/pulse", data=raw, headers={
        "Content-Type": "application/json", "x-chariow-signature": signature,
        "x-pulse-event": event, "x-pulse-delivery-id": delivery or uuid.uuid4().hex,
        "x-pulse-id": "pls_test",
    })


def _sale_payload(sale_id, amount, product_id, metadata=None, email="x@example.com"):
    return {
        "event": "successful.sale",
        "sale": {"id": sale_id, "status": "completed",
                 "amount": {"value": amount, "formatted": f"{amount} F CFA", "short": str(amount), "currency": "XOF"},
                 "custom_metadata": metadata or {}},
        "product": {"id": product_id}, "customer": {"email": email},
        "store": {"id": "store_498ruezsc62a"}, "affiliate": None, "checkout": None,
    }


BUYER = {"first_name": "Awa", "last_name": "Ouédraogo", "phone_number": "70 12 34 56", "phone_country_code": "BF"}


@pytest.fixture()
def user():
    return _login(f"TEST_chariow_{uuid.uuid4().hex[:8]}@example.com")


def _checkout(s, pack="decouverte", **over):
    return s.post(f"{BASE_URL}/api/payments/chariow/checkout", json={"pack_id": pack, **BUYER, **over})


class TestConfigAndPacks:
    def test_config_keeps_paypal_keys_and_adds_chariow(self):
        cfg = requests.get(f"{BASE_URL}/api/payments/config").json()
        for k in ("client_id", "currency", "mode"):
            assert k in cfg
        assert cfg["chariow"] == {"enabled": True, "currency": "XOF", "default_country_code": "BF"}

    def test_packs_expose_xof_prices(self, user):
        packs = {p["id"]: p for p in user.get(f"{BASE_URL}/api/payments/packs").json()["packs"]}
        assert packs["decouverte"]["price_cad"] == 5 and packs["decouverte"]["credits"] == 50
        assert (packs["decouverte"]["chariow_price"], packs["standard"]["chariow_price"], packs["pro"]["chariow_price"]) == (2500, 7500, 20000)
        assert packs["pro"]["chariow_currency"] == "XOF"


class TestCheckout:
    def test_requires_auth(self):
        r = requests.post(f"{BASE_URL}/api/payments/chariow/checkout", json={"pack_id": "decouverte", **BUYER})
        assert r.status_code == 401

    def test_validation(self, user):
        assert _checkout(user, pack="nope").status_code == 404
        assert _checkout(user, phone_number="12").json()["detail"] == "phone_invalid"
        assert _checkout(user, first_name="").json()["detail"] == "name_required"
        assert _checkout(user, phone_country_code="BFA").json()["detail"] == "country_invalid"

    def test_chariow_422_is_reported(self, user):
        r = _checkout(user, phone_number="000000")
        assert r.status_code == 400 and "téléphone" in r.json()["detail"]

    def test_payload_sent_to_chariow(self, user):
        r = _checkout(user, pack="standard")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["checkout_url"].startswith("https://pay.example/")
        sent = requests.get(f"{MOCK_URL}/_last").json()
        me = _me(user)
        assert sent["product_id"] == "prd_xcw3il04"
        assert sent["email"] == me["email"]
        assert sent["phone"] == {"number": "70123456", "country_code": "BF"}
        assert sent["redirect_url"] == f"https://app.example.com/credits?chariow_ref={body['ref']}"
        assert sent["custom_metadata"] == {"user_id": me["id"], "pack_id": "standard", "checkout_ref": body["ref"]}


class TestPulse:
    def test_rejects_bad_or_missing_signature(self):
        p = _sale_payload("sal_x", 2500, "prd_xy92zzl6")
        assert _pulse(p, secret="whsec_wrong").status_code == 401
        assert _pulse(p, sig="").status_code == 401

    def test_test_pulse_is_acknowledged(self):
        r = _pulse(_sale_payload("test_sal_123", 2500, "prd_xy92zzl6"))
        assert r.status_code == 200 and r.json()["action"] == "none"

    def test_pulse_credits_once(self, user):
        start = _me(user)["credits"]
        co = _checkout(user).json()
        p = _sale_payload(co["sale_id"], 2500, "prd_xy92zzl6", {"checkout_ref": co["ref"]})
        r1, r2 = _pulse(p), _pulse(p)
        assert r1.status_code == 200 and r1.json()["status"] == "credited" and r1.json()["granted"] == 50
        assert r2.status_code == 200 and r2.json()["granted"] == 0
        assert _me(user)["credits"] == start + 50
        tx = user.get(f"{BASE_URL}/api/payments/transactions").json()["transactions"][0]
        assert tx["kind"] == "purchase" and tx["provider"] == "chariow" and tx["chariow_sale_id"] == co["sale_id"]

    def test_concurrent_pulses_credit_once(self, user):
        start = _me(user)["credits"]
        co = _checkout(user, pack="pro").json()
        p = _sale_payload(co["sale_id"], 20000, "prd_qmkm3bwl", {"checkout_ref": co["ref"]})
        results = []
        threads = [threading.Thread(target=lambda: results.append(_pulse(p).status_code)) for _ in range(6)]
        [t.start() for t in threads]; [t.join() for t in threads]
        assert all(c == 200 for c in results)
        assert _me(user)["credits"] == start + 650

    def test_amount_mismatch_not_credited(self, user):
        start = _me(user)["credits"]
        co = _checkout(user, pack="pro").json()
        r = _pulse(_sale_payload(co["sale_id"], 100, "prd_qmkm3bwl", {"checkout_ref": co["ref"]}))
        assert r.status_code == 200 and r.json()["status"] == "amount_mismatch"
        assert _me(user)["credits"] == start

    def test_product_mismatch_not_credited(self, user):
        start = _me(user)["credits"]
        co = _checkout(user).json()
        r = _pulse(_sale_payload(co["sale_id"], 2500, "prd_qmkm3bwl", {"checkout_ref": co["ref"]}))
        assert r.json()["status"] == "error"
        assert _me(user)["credits"] == start

    def test_failed_sale_marks_checkout(self, user):
        co = _checkout(user).json()
        r = _pulse(_sale_payload(co["sale_id"], 2500, "prd_xy92zzl6"), event="failed.sale")
        assert r.json()["status"] == "failed"
        st = user.get(f"{BASE_URL}/api/payments/chariow/checkouts/{co['ref']}").json()
        assert st["status"] == "failed"

    def test_direct_store_purchase_matched_by_email(self, user):
        start = _me(user)["credits"]
        sid = "sal_store_" + uuid.uuid4().hex[:8]
        r = _pulse(_sale_payload(sid, 7500, "prd_xcw3il04", email=_me(user)["email"].upper()))
        assert r.json()["status"] == "credited"
        assert _me(user)["credits"] == start + 200

    def test_store_purchase_unknown_email_ignored(self):
        r = _pulse(_sale_payload("sal_unknown_" + uuid.uuid4().hex[:6], 2500, "prd_xy92zzl6", email="nobody@nowhere.test"))
        assert r.status_code == 200 and r.json()["status"] == "ignored"


class TestReturnPage:
    def test_pending_then_reconciled_from_api(self, user):
        start = _me(user)["credits"]
        co = _checkout(user).json()
        st = user.get(f"{BASE_URL}/api/payments/chariow/checkouts/{co['ref']}").json()
        assert st["status"] == "awaiting_payment" and st["credits"] == start
        requests.post(f"{MOCK_URL}/_set/{co['sale_id']}", json={"status": "completed"})
        st = user.get(f"{BASE_URL}/api/payments/chariow/checkouts/{co['ref']}").json()
        assert st["status"] == "credited" and st["granted_now"] == 50 and st["credits"] == start + 50
        # The late Pulse must not credit again.
        _pulse(_sale_payload(co["sale_id"], 2500, "prd_xy92zzl6", {"checkout_ref": co["ref"]}))
        assert _me(user)["credits"] == start + 50

    def test_other_user_cannot_read_checkout(self, user):
        co = _checkout(user).json()
        other = _login(f"TEST_chariow_other_{uuid.uuid4().hex[:6]}@example.com")
        assert other.get(f"{BASE_URL}/api/payments/chariow/checkouts/{co['ref']}").status_code == 404


class TestAdmin:
    def test_setting_normalized_and_admin_only(self, user):
        admin = _login(ADMIN_EMAIL)
        assert user.get(f"{BASE_URL}/api/payments/chariow/admin/checkouts").status_code == 403
        orig = admin.get(f"{BASE_URL}/api/admin/settings").json()["chariow"]
        try:
            r = admin.put(f"{BASE_URL}/api/admin/settings/chariow", json={"value": {
                "enabled": True, "currency": "xof", "default_country_code": "ci",
                "products": {"decouverte": {"product_id": "prd_xy92zzl6", "price": "2500"},
                             "standard": {"product_id": "", "price": 7500}}}})
            v = r.json()["value"]
            assert v["currency"] == "XOF" and v["default_country_code"] == "CI"
            assert list(v["products"]) == ["decouverte"]
            packs = {p["id"]: p for p in user.get(f"{BASE_URL}/api/payments/packs").json()["packs"]}
            assert "chariow_price" not in packs["standard"]  # PayPal-only now
            listing = admin.get(f"{BASE_URL}/api/payments/chariow/admin/checkouts").json()
            assert listing["env"]["api_key"] and listing["env"]["pulse_secret"]
        finally:
            admin.put(f"{BASE_URL}/api/admin/settings/chariow", json={"value": orig})
