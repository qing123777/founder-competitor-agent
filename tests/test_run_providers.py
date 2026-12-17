"""Real providers behind the Run seam: live fetch with a Scrapfly retry, LLM fallback, cleaned pages."""

from __future__ import annotations

import json
from dataclasses import replace

from fastapi.testclient import TestClient

from pricing_agent.access_policy import TERMS_BLOCKED
from pricing_agent.app import create_app
from pricing_agent.providers import LLMConfig
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    FakeWeb,
    Pages,
    is_evaluator_request,
    main_and_evaluator,
    pricing_page_and_model,
    record_claim_then_stop,
    wait_for,
)

TABLE_PAGE = """<html><head><title>Fernly pricing</title><style>.x{color:red}</style></head><body>
<h1>Pricing</h1><img src="https://cdn.fernly.example/hero.png" alt="hero">
<table><tr><th>Plan</th><th>Price</th></tr><tr><td>Pro</td><td>$49 per seat / month</td></tr></table>
<script>var tracking = 1;</script></body></html>"""


def _live(settings: Settings, web: FakeWeb, **changes: object) -> Settings:
    """Settings that fetch pages live (no saved-page folder), with Scrapfly pointed at the fake web."""
    return replace(
        settings,
        fetch_fixture_dir=None,
        scrapfly_api_key="scrapfly-test-key",
        scrapfly_url=web.base_url + "/scrape",
        **changes,  # type: ignore[arg-type]
    )


def _run(client: TestClient, url: str) -> dict:
    res = client.post("/api/runs", json={"product_description": "AI support agent", "competitor_url": url})
    assert res.status_code == 201, res.text
    run_id = res.json()["id"]
    wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "running")
    return client.get(f"/api/runs/{run_id}").json()


def _price_claim(fake_llm: FakeLLM, quote: str = "$49 per seat / month") -> None:
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly", plan="Pro", kind="price", value_text="$49 per seat / month", quote=quote
        )
    )


def test_a_live_page_is_cleaned_to_markdown_with_its_table_kept_and_no_images(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    url = fake_web.add("/pricing", TABLE_PAGE)
    _price_claim(fake_llm)
    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, url)

    assert run["status"] == "done", run
    [claim] = run["claims"]
    assert claim["label"] == "verified"
    assert claim["source"]["access_state"] == "readable"
    page_seen_by_model = str(fake_llm.requests[0]["messages"])
    assert "| Pro | $49 per seat / month |" in page_seen_by_model
    assert "hero.png" not in page_seen_by_model
    assert "tracking" not in page_seen_by_model
    assert fake_web.calls_to("/scrape") == []


def test_nul_bytes_in_a_live_page_are_removed_before_postgres_storage(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    url = fake_web.add("/pricing", TABLE_PAGE.replace("Pricing", "Pri\x00cing"))
    _price_claim(fake_llm)

    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, url)

    assert run["status"] == "done", run
    assert "\x00" not in str(fake_llm.requests)


def _with_backup_llm(settings: Settings, backup: FakeLLM) -> Settings:
    return replace(
        settings,
        llm_name="First LLM",
        llm_fallbacks=(LLMConfig(backup.base_url, "backup-key-not-real", "backup-model", "Backup LLM"),),
    )


def test_when_the_first_llm_is_out_of_quota_the_next_one_reads_the_page_and_the_switch_is_recorded(
    settings: Settings, fake_llm: FakeLLM, backup_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, backup_llm)
    fake_llm.fail_status = 429
    with TestClient(create_app(_with_backup_llm(settings, backup_llm))) as client:
        run = _run(client, PRICING_URL)

    assert run["status"] == "done", run
    [claim] = run["claims"]
    assert claim["label"] == "verified"
    [switch] = run["provider_switches"]
    assert (switch["kind"], switch["from_provider"], switch["to_provider"]) == (
        "llm",
        "First LLM",
        "Backup LLM",
    )
    assert "429" in switch["reason"]
    # The evaluator agent inherits the same chain, so its support check also ran on the backup.
    assert claim["support_check"]["quote_found"] is True
    assert any(is_evaluator_request(r) for r in backup_llm.requests)


def test_when_every_llm_fails_the_price_is_unknown_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, backup_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    fake_llm.fail_status = 401
    backup_llm.fail_status = 401
    with TestClient(create_app(_with_backup_llm(settings, backup_llm))) as client:
        run = _run(client, PRICING_URL)

    assert run["status"] == "done", run
    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "No language model could read the page: every provider failed"
    assert [s["to_provider"] for s in run["provider_switches"]] == ["Backup LLM", "none left"]
    assert "key-not-real" not in json.dumps(run)


CHALLENGE = "<html><head><title>Just a moment...</title></head><body>Checking your browser</body></html>"


def _scrapfly_returns(web: FakeWeb, html: str, status: int = 200) -> None:
    body = {"result": {"content": html, "status_code": 200, "url": "x"}} if status == 200 else {"error": "x"}
    web.add("/scrape", json.dumps(body), status=status, content_type="application/json")


def test_a_bot_checked_page_is_retried_once_through_scrapfly_and_the_switch_is_recorded(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    url = fake_web.add("/pricing", CHALLENGE, status=403, headers={"Server": "cloudflare"})
    _scrapfly_returns(fake_web, TABLE_PAGE)
    _price_claim(fake_llm)
    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, url)

    [claim] = run["claims"]
    assert claim["label"] == "verified"
    assert len(fake_web.calls_to("/scrape")) == 1
    assert run["provider_switches"] == [
        {
            "kind": "fetch",
            "from_provider": "plain fetch",
            "to_provider": "Scrapfly",
            "reason": "Blocked by a bot check",
        }
    ]


def test_a_page_still_blocked_after_the_scrapfly_retry_is_unknown_with_the_reason_and_no_key(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    url = fake_web.add("/pricing", CHALLENGE, status=403, headers={"Server": "cloudflare"})
    _scrapfly_returns(fake_web, "", status=429)
    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, url)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["source"]["access_state"] == "blocked"
    assert claim["reason"].startswith("Blocked by a bot check; the retry through Scrapfly failed")
    assert len(fake_web.calls_to("/scrape")) == 1
    assert "scrapfly-test-key" not in json.dumps(run)
    assert fake_llm.requests == []


def test_a_login_page_is_never_logged_into_or_retried(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_web.add("/login", '<html><body><form><input type="password" name="pw"></form></body></html>')
    url = fake_web.add("/pricing", "", status=302, headers={"Location": "/login"})
    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, url)

    [claim] = run["claims"]
    assert (claim["label"], claim["source"]["access_state"], claim["reason"]) == (
        "unknown",
        "blocked",
        "Needs login",
    )
    assert [r for r in fake_web.requests if r[0] == "POST"] == []
    assert fake_web.calls_to("/scrape") == []


def test_a_page_that_does_not_exist_is_unreachable_not_blocked(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, fake_web.base_url + "/gone")

    [claim] = run["claims"]
    assert claim["source"]["access_state"] == "unreachable"
    assert claim["reason"] == "Page could not be read: the site answered HTTP 404"
    assert fake_web.calls_to("/scrape") == []


def test_a_page_the_sites_robots_txt_disallows_is_not_fetched(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_web.add("/robots.txt", "User-agent: *\nDisallow: /pricing\n", content_type="text/plain")
    url = fake_web.add("/pricing", TABLE_PAGE)
    with TestClient(create_app(_live(settings, fake_web))) as client:
        run = _run(client, url)

    [claim] = run["claims"]
    assert (claim["source"]["access_state"], claim["label"]) == ("blocked", "unknown")
    assert fake_web.calls_to("/pricing") == []
    assert fake_web.calls_to("/wayback/available") == []  # the site asked agents to stay away


def test_reviewed_terms_block_before_http_scrapfly_archive_or_model(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_web.add(
        "/wayback/available", json.dumps({"archived_snapshots": {}}), content_type="application/json"
    )
    live = _live(settings, fake_web, wayback_url=fake_web.base_url + "/wayback/available")
    with TestClient(create_app(live)) as client:
        run = _run(client, "https://www.tidio.com/pricing/")

    [claim] = run["claims"]
    assert (claim["source"]["access_state"], claim["label"], claim["reason"]) == (
        "blocked",
        "unknown",
        TERMS_BLOCKED,
    )
    assert fake_web.requests == []
    assert fake_llm.requests == []


def _wayback_has(web: FakeWeb, url: str, stamp: str, html: str) -> None:
    copy = f"{web.base_url}/web/{stamp}/{url}"
    closest = {"available": True, "status": "200", "timestamp": stamp, "url": copy}
    web.add(
        "/wayback/available",
        json.dumps({"archived_snapshots": {"closest": closest}}),
        content_type="application/json",
    )
    web.add(f"/web/{stamp}id_/{url}", html)


def test_a_blocked_page_falls_back_to_the_wayback_machine_and_the_old_value_stays_unknown(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    url = fake_web.add("/pricing", CHALLENGE, status=403, headers={"Server": "cloudflare"})
    _scrapfly_returns(fake_web, "", status=429)
    _wayback_has(fake_web, url, "20250503120000", "<p>Pro: $29 per seat / month</p>")
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly",
            plan="Pro",
            kind="price",
            value_text="$29 per seat / month",
            quote="Pro: $29 per seat / month",
        )
    )
    live = _live(settings, fake_web, wayback_url=fake_web.base_url + "/wayback/available")
    with TestClient(create_app(live)) as client:
        run = _run(client, url)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"].endswith("only an archived copy: $29 per seat / month (2025-05-03)")
    assert claim["source"]["source_type"] == "archived copy"
    assert claim["source"]["url"] == f"{fake_web.base_url}/web/20250503120000/{url}"
    [(_, query, _)] = fake_web.calls_to("/wayback/available")
    assert "url=" in query


def test_with_no_archived_copy_a_blocked_page_stays_unknown_with_its_reason(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    url = fake_web.add("/pricing", CHALLENGE, status=403, headers={"Server": "cloudflare"})
    _scrapfly_returns(fake_web, "", status=429)
    fake_web.add(
        "/wayback/available", json.dumps({"archived_snapshots": {}}), content_type="application/json"
    )
    live = _live(settings, fake_web, wayback_url=fake_web.base_url + "/wayback/available")
    with TestClient(create_app(live)) as client:
        run = _run(client, url)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"].startswith("Blocked by a bot check")
    assert claim["value_text"] == "Unknown"
    assert fake_llm.requests == []
