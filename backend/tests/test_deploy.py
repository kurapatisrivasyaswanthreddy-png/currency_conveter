"""Deployment: the API also serves the built website (one address for site and API).

The "website" here is a TEST-ONLY stand-in made of three tiny files, not the real build.
"""

import pytest

import app.main as main


@pytest.fixture
def site_client(make_client, tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>test page</title>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log('test')", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path.parent / "secret.txt").write_text("outside", encoding="utf-8")
    monkeypatch.setattr(main, "FRONTEND_DIST", tmp_path)
    return make_client()


def test_page_routes_get_index_html(site_client):
    for path in ("/", "/tax", "/history", "/import-duty"):
        r = site_client.get(path)
        assert r.status_code == 200
        assert "test page" in r.text
        assert r.headers["cache-control"] == "no-cache"


def test_built_files_are_served(site_client):
    assert site_client.get("/assets/app.js").text == "console.log('test')"
    assert site_client.get("/favicon.svg").text == "<svg/>"
    assert site_client.get("/assets/missing.js").status_code == 404


def test_api_still_wins_and_unknown_api_is_404(site_client):
    assert site_client.get("/api/health").json()["status"] == "ok"
    r = site_client.get("/api/does-not-exist")
    assert r.status_code == 404
    assert "test page" not in r.text
    assert site_client.get("/docs").status_code == 200


def test_no_files_outside_the_build(site_client):
    r = site_client.get("/..%2Fsecret.txt")
    assert "outside" not in r.text


def test_without_a_build_no_website_routes(make_client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "FRONTEND_DIST", tmp_path / "missing")
    assert make_client().get("/tax").status_code == 404
