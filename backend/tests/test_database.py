"""Phase 3 tests: database schema, seeding, rule history and the database endpoints.

The database is a throw-away SQLite file (see conftest.py), seeded from the real seed
files in app/data/. Exchange rates used by /api/countries/{code} are MOCK values.
"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import models
from app.db.reference import prepare
from app.db.seed import seed, seed_if_needed, seed_version
from app.db.session import new_session
from app.services import tax_rules
from tests.conftest import TEST_DB_URL

import json

from app.db.seed import TAX_FILE

N_RULES = len(json.loads(TAX_FILE.read_text(encoding="utf-8"))["rules"])


@pytest.fixture
def db():
    prepare(TEST_DB_URL)
    with new_session(TEST_DB_URL) as session:
        yield session
        session.rollback()


# ------------------------------------------------------------------ seeding
def test_seed_loads_every_country_currency_and_rule(db):
    assert db.query(models.Country).count() == 246
    assert db.query(models.TaxRule).count() == N_RULES
    india = db.get(models.Country, "IN")
    assert [l.currency_code for l in india.currency_links] == ["INR"]
    assert db.get(models.Currency, "KWD").minor_units == 3
    assert db.get(models.Currency, "VND").minor_units == 0


def test_rates_are_stored_exactly_as_text(db):
    # Liechtenstein 8.1%: must come back as Decimal("8.1"), never 8.0999999â€¦
    rule = db.scalars(select(models.TaxRule).where(models.TaxRule.country_code == "LI")).one()
    assert rule.rate == Decimal("8.1")
    from sqlalchemy import text

    raw = db.execute(text("SELECT rate FROM tax_rules WHERE id = :id"), {"id": rule.id}).scalar()
    assert raw == "8.1"  # the exact text in the database


def test_every_rule_has_an_official_source_and_is_verified(db):
    for rule in db.scalars(select(models.TaxRule)):
        assert rule.status == "verified"
        assert rule.source.kind == "official_publication"
        assert rule.source.url.startswith("http")
    assert not db.scalars(select(models.DataSource).where(models.DataSource.url.contains("pwc"))).first()


def test_reseed_only_when_files_change(db):
    assert seed_if_needed(db) is False  # already loaded
    state = db.get(models.SeedState, "seed_version")
    assert state.value == seed_version()


def test_forced_reseed_is_idempotent(db):
    before = db.query(models.TaxRule).count()
    seed(db)
    db.flush()
    assert db.query(models.TaxRule).count() == before
    assert db.query(models.Country).count() == 246


def test_database_rejects_invalid_rule(db):
    src = db.scalars(select(models.DataSource)).first()
    db.add(models.TaxRule(country_code="IN", tax_name="GST", kind="standard", rate=None,
                          coverage="partial", source_id=src.id, verified_on=date(2026, 12, 6)))
    with pytest.raises(IntegrityError):
        db.flush()


def test_database_rejects_unknown_country(db):
    src = db.scalars(select(models.DataSource)).first()
    db.add(models.TaxRule(country_code="QQ", tax_name="VAT", kind="standard", rate=Decimal("10"),
                          coverage="complete", source_id=src.id, verified_on=date(2026, 12, 6)))
    with pytest.raises(IntegrityError):
        db.flush()


def test_seed_check_refuses_bad_files():
    from app.db.seed import _check_tax_rules

    with pytest.raises(ValueError, match="EU member state"):
        _check_tax_rules([{"country": "DE", "kind": "standard", "rate": "19", "source_url": "https://x"}], {"DE"})
    with pytest.raises(ValueError, match="between 0 and 100"):
        _check_tax_rules([{"country": "IN", "kind": "standard", "rate": "150", "source_url": "https://x"}], {"IN"})


# ------------------------------------------------------------- rule history
def test_rule_in_force_is_chosen_by_date():
    base = tax_rules.get_rule("IN")
    old = tax_rules.TaxRule(**{**base.__dict__, "id": -1, "rate": Decimal("12"),
                               "effective_from": date(2017, 7, 1), "valid_until": date(2025, 9, 21)})
    from app.db import reference

    ref = reference.current()
    original = ref.rules
    object.__setattr__(ref, "rules", {**original, "IN": (old, base)})
    try:
        assert tax_rules.get_rule("IN", date(2020, 1, 1)).rate == Decimal("12")
        assert tax_rules.get_rule("IN", date(2025, 9, 22)).rate == Decimal("18")
        assert tax_rules.get_rule("IN", date(2010, 1, 1)).effective_from == date(2017, 7, 1)  # nearest
    finally:
        object.__setattr__(ref, "rules", original)


# ---------------------------------------------------------------- endpoints
def test_tax_rules_endpoint(client):
    body = client.get("/api/tax-rules").json()
    assert body["count"] == N_RULES
    assert "European Commission" in body["eu_note"]
    india = next(r for r in body["rules"] if r["country"]["code"] == "IN")
    assert india["rate"] == "18"
    assert india["status"] == "verified"
    assert india["in_force"] is True
    assert "gstcouncil.gov.in" in india["source"]["url"]


def test_tax_rules_filters(client):
    none_rules = client.get("/api/tax-rules", params={"kind": "none"}).json()["rules"]
    assert {r["country"]["code"] for r in none_rules} >= {"US", "HK"}
    assert all(r["rate"] is None for r in none_rules)
    th = client.get("/api/tax-rules", params={"country": "th", "date": "2027-10-01"}).json()
    assert th["rules"][0]["in_force"] is False  # temporary 7% ends 2027-09-30
    assert client.get("/api/tax-rules", params={"country": "QQ"}).status_code == 400


def test_country_profile_official_rule(client):
    body = client.get("/api/countries/IN").json()
    assert body["name"] == "India"
    assert body["rate_currency"] == "INR" and body["rate_source"] == "ecb"
    assert body["tax_source"] == "official_rule"
    assert body["current_rule"]["rate"] == "18"
    assert len(body["rule_history"]) >= 1


def test_country_profile_eu_and_unknown(client):
    de = client.get("/api/countries/de").json()
    assert de["tax_source"] == "eu_tedb"
    assert "live" in de["tax_summary"]
    me = client.get("/api/countries/ME").json()
    assert me["tax_source"] is None
    assert "does not estimate" in me["tax_summary"]
    r = client.get("/api/countries/QQ")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_data_sources_endpoint(client):
    body = client.get("/api/data-sources").json()
    kinds = {s["kind"] for s in body["sources"]}
    assert kinds == {"standard", "official_publication", "live_api"}
    assert sum(s["tax_rules"] for s in body["sources"]) == N_RULES
    assert any("Frankfurter" in s["name"] for s in body["sources"])


def test_database_status_endpoint(client):
    body = client.get("/api/database/status").json()
    assert body["backend"] == "sqlite"
    assert body["schema_revision"] == "0002"
    assert body["seed_version"] == seed_version()
    assert body["counts"]["countries"] == 246
    assert "app/data/tax_rules.json" in body["seed_files"]
