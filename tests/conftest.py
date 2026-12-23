from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.config import Settings  # noqa: E402
from api.main import create_app  # noqa: E402
from scripts.seed_data import seed  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
BOT_TOKEN = "test-only-bot-token"           # synthetic; never a real secret
INV, INV2, SUP, ADM = "OFF-INV-01", "OFF-INV-02", "OFF-SUP-01", "OFF-ADM-01"


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 23, 10, 0, tzinfo=IST)

    def __call__(self):
        return self.t

    def advance(self, **kw):
        self.t += timedelta(**kw)


@pytest.fixture()
def clock():
    return Clock()


def make_client(tmp_path, clock, allow_self_approval=False):
    store_dir = tmp_path / "store"
    seed(store_dir)
    settings = Settings(store_dir=store_dir, allow_self_approval=allow_self_approval, bot_service_token=BOT_TOKEN)
    app = create_app(settings, clock)
    return TestClient(app, headers={"X-Service-Token": BOT_TOKEN}), app.state.service


@pytest.fixture()
def api(tmp_path, clock):
    client, svc = make_client(tmp_path, clock)
    client.svc = svc
    return client


@pytest.fixture()
def api_self_approve(tmp_path, clock):
    client, svc = make_client(tmp_path, clock, allow_self_approval=True)
    client.svc = svc
    return client


def h(officer_id):
    return {"X-Officer-Id": officer_id}


CASE = {"case_ref": "SYN-REF-001", "district": "Coimbatore", "police_station": "Synthetic Cyber Crime PS",
        "fraud_category": "task_part_time_job", "background": "SYNTHETIC SECRET BACKGROUND TEXT"}


def new_case(api, officer=INV, **over):
    r = api.post("/api/cases", json={**CASE, **over}, headers=h(officer))
    assert r.status_code == 201, r.text
    return r.json()["case_id"]


def new_lead(api, case_id, platform, id_type, value, officer=INV):
    r = api.post(f"/api/cases/{case_id}/leads", json={"platform": platform, "identifier_type": id_type, "value": value},
                 headers=h(officer))
    assert r.status_code == 201, r.text
    return r.json()


def new_plan(api, case_id, lead_ids, modes=None, officer=INV, hours=48):
    vu = (datetime(2026, 12, 23, 10, 0, tzinfo=IST) + timedelta(hours=hours)).isoformat()
    r = api.post(f"/api/cases/{case_id}/plans", json={
        "lead_ids": lead_ids, "objectives": ["identify_payment_identifiers"],
        "mode_per_lead": modes or {}, "max_messages_per_day": 50, "valid_until": vu}, headers=h(officer))
    return r
