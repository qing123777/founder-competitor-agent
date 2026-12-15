"""Run seam (ticket #7): what each plan includes. Numbers a plan includes (free quota, usage included in a
paid plan, seat limits) and up to 2 key features per plan are their own claims, checked by the evaluator agent
and labelled like prices."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    Pages,
    main_and_evaluator,
    read_progress,
    start_run,
    tool_steps,
    wait_for,
)

PLANS_HTML = """<html><body><h1>Pricing</h1>
<div class="plan"><h2>Free</h2><p>Free forever: 100 conversations / month</p></div>
<div class="plan"><h2>Pro</h2><p>$49 per seat / month</p>
<ul><li>2,000 conversations / month included</li><li>Up to 3 seats</li>
<li>Email and live chat channels</li><li>Help center article suggestions</li>
<li>Slack handoff to a human agent</li><li>Custom branding</li><li>Shopify order lookups</li>
<li>Weekly analytics report</li></ul></div>
</body></html>"""


def _claim(plan: str, kind: str, value_text: str, quote: str, **more: str) -> tuple[str, dict]:
    return (
        "record_claim",
        {"company": "Fernly", "plan": plan, "kind": kind, "value_text": value_text, "quote": quote, **more},
    )


def _feature(text: str) -> tuple[str, dict]:
    return _claim("Pro", "included", text, text, inclusion="feature")


PRICE = _claim("Pro", "price", "$49 per seat / month", "$49 per seat / month")
USAGE = _claim(
    "Pro",
    "included",
    "2,000 conversations / month",
    "2,000 conversations / month included",
    inclusion="usage",
    unit="conversation",
)
SEATS = _claim("Pro", "included", "Up to 3 seats", "Up to 3 seats", inclusion="seats", unit="seat")
FREE_QUOTA = _claim(
    "Free",
    "included",
    "100 conversations / month",
    "Free forever: 100 conversations / month",
    inclusion="free quota",
    unit="conversation",
)


def _by_value(run: dict) -> dict[str, dict]:
    return {c["value_text"]: c for c in run["claims"]}


def test_a_plan_with_a_price_an_included_quota_and_features_gives_separate_checked_claims(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, PLANS_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(PRICE, USAGE, SEATS, FREE_QUOTA, _feature("Email and live chat channels"))
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    claims = _by_value(run)
    assert len(run["claims"]) == 5, run["claims"]
    usage = claims["2,000 conversations / month"]
    assert (usage["kind"], usage["inclusion"], usage["amount"], usage["unit"]) == (
        "included",
        "usage",
        "2000",
        "conversation",
    )
    seats = claims["Up to 3 seats"]
    assert (seats["inclusion"], seats["amount"], seats["unit"]) == ("seats", "3", "seat")
    free = claims["100 conversations / month"]
    assert (free["plan"], free["inclusion"], free["amount"]) == ("Free", "free quota", "100")
    feature = claims["Email and live chat channels"]
    assert (feature["inclusion"], feature["amount"], feature["unit"], feature["currency"]) == (
        "feature",
        None,
        None,
        None,
    )
    # Each one went through the evaluator agent's support check and got its label like a price. Each value
    # is word for word in its quote, so no NLI model was asked (ADR 0008).
    for c in run["claims"]:
        assert c["label"] == "verified", c
        assert c["support_check"]["quote_found"] is True
        assert c["support_check"]["value_in_quote"] is True
    assert fake_nli.requests == []


def test_a_plan_keeps_at_most_two_features_and_the_main_agent_is_told_when_it_records_a_third(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """Five features per plan gave 28 claims for one company on a real run (#30), each costing model
    requests on a free tier; two per plan still lets the founder compare plans."""
    pages.add(PRICING_URL, PLANS_HTML)
    features = ["Email and live chat channels", "Help center article suggestions", "Custom branding"]
    # "Pro plan" is the same plan as "Pro", so the third is refused whatever the model calls the plan.
    third = _claim("Pro plan", "included", features[2], features[2], inclusion="feature")
    fake_llm.script = main_and_evaluator(tool_steps(*map(_feature, features[:2]), third, USAGE))
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    kept = [c["value_text"] for c in run["claims"] if c["inclusion"] == "feature"]
    assert kept == features[:2]
    # A number the plan includes is not a feature, so it is still kept after the cap.
    assert "2,000 conversations / month" in _by_value(run)
    main_requests = [r for r in fake_llm.requests if "Support check for claim_id" not in str(r["messages"])]
    tool_results = [m["content"] for m in main_requests[-1]["messages"] if m.get("role") == "tool"]
    assert "already has 2 key features" in tool_results[2]
    # The refused call still counts toward the run's tool call limit: 4 record_claim calls and 3 checked
    # claims (a spawn and a check each).
    assert run["records"]["tool_calls"] == 4 + 3 * 2


def test_the_main_agent_reads_the_founders_product_so_it_picks_the_features_closest_to_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PLANS_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(PRICE))
    with TestClient(create_app(settings)) as client:
        start_run(client)

    first_prompt = str(fake_llm.requests[0]["messages"])
    assert "AI support agent for SaaS" in first_prompt
    assert "at most 2" in first_prompt


def test_each_inclusion_shows_its_steps_in_the_live_progress_with_a_plain_caption(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PLANS_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(USAGE, FREE_QUOTA, _feature("Custom branding")))
    with TestClient(create_app(settings)) as client:
        run = start_run(client)
        events, _ = read_progress(client, run["id"])

    found = [e["caption"] for e in events if e["step"] == "found"]
    assert found == [
        "Found what Pro includes: 2,000 conversations / month",
        "Found the free quota of Free: 100 conversations / month",
        "Found a key feature of Pro: Custom branding",
    ]
    for claim in run["claims"]:
        steps = [e["step"] for e in events if e["claim_id"] == claim["id"]]
        assert steps == ["found", "handed", "checking", "labelled"], (claim["value_text"], steps)


def test_an_included_number_the_quote_does_not_state_is_unknown_even_if_the_nli_model_agrees(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, PLANS_HTML)
    wrong = _claim(
        "Pro",
        "included",
        "5,000 conversations / month",
        "2,000 conversations / month included",
        inclusion="usage",
        unit="conversation",
    )
    fake_llm.script = main_and_evaluator(tool_steps(wrong))
    fake_nli.entailment = lambda premise, hypothesis: 0.99
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Source does not support the claim"
    assert claim["support_check"]["numbers_match"] is False


def test_a_value_with_no_number_is_kept_as_a_feature_whatever_the_model_called_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PLANS_HTML)
    text = "Slack handoff to a human agent"
    fake_llm.script = main_and_evaluator(
        tool_steps(_claim("Pro", "included", text, text, inclusion="usage", unit="handoff", amount="7"))
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    [claim] = run["claims"]
    assert (claim["inclusion"], claim["amount"], claim["unit"]) == ("feature", None, None)
    assert claim["label"] == "verified"


def test_included_usage_follows_the_price_label_rules_newer_official_page_wins_and_third_party_is_unknown(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    faq, review = "https://fernly.example/faq", "https://g2.example/products/fernly"
    pages.add(
        PRICING_URL,
        '<html><head><meta property="article:modified_time" content="2026-11-01"></head>'
        "<body><p>Pro: 2,000 conversations / month included</p></body></html>",
    )
    pages.add(
        faq,
        '<html><head><meta property="article:modified_time" content="2025-01-10"></head>'
        "<body><p>Pro includes 1,000 conversations / month.</p></body></html>",
    )
    pages.add(review, "<p>Fernly Free plan: 50 conversations / month.</p>")
    usage = ("Pro", "included")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _claim(
                *usage,
                "2,000 conversations / month",
                "Pro: 2,000 conversations / month included",
                inclusion="usage",
                unit="conversations",
            ),
            ("read_page", {"url": faq}),
            _claim(
                *usage,
                "1,000 conversations / month",
                "Pro includes 1,000 conversations / month.",
                inclusion="usage",
                unit="conversation",
                source_url=faq,
            ),
            ("read_page", {"url": review}),
            _claim(
                "Free",
                "included",
                "50 conversations / month",
                "Fernly Free plan: 50 conversations / month.",
                inclusion="free quota",
                unit="conversation",
                source_url=review,
            ),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    claims = _by_value(run)
    newer, older = claims["2,000 conversations / month"], claims["1,000 conversations / month"]
    assert newer["label"] == "verified"
    assert older["label"] == "outdated"
    assert older["replaced_by"] == newer["id"]
    free = claims["50 conversations / month"]
    assert free["label"] == "unknown"
    assert free["reason"].startswith("Third-party only: 50 conversations / month (g2.example")


def test_an_amount_written_with_a_k_or_m_suffix_is_never_stored_as_the_bare_number(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """ "10k credits" is ten thousand, not 10: code keeps no amount rather than a wrong one."""
    pages.add(PRICING_URL, "<p>Pro includes 10k credits / month</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _claim(
                "Pro",
                "included",
                "10k credits / month",
                "Pro includes 10k credits / month",
                inclusion="usage",
                unit="credit",
            )
        )
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    [claim] = run["claims"]
    assert (claim["inclusion"], claim["amount"], claim["unit"]) == ("usage", None, "credit")
    assert claim["label"] == "verified"


def test_two_numbers_one_plan_includes_with_no_unit_given_are_two_facts_not_a_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The unit is read from the value when the model gives none, and a free quota is never compared with a
    paid plan's usage."""
    pages.add(PRICING_URL, "<p>Pro: 10 projects</p><p>Pro: 5,000 API calls</p><p>Pro trial: 10 API calls</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _claim("Pro", "included", "10 projects", "Pro: 10 projects", inclusion="usage"),
            _claim("Pro", "included", "5,000 API calls", "Pro: 5,000 API calls", inclusion="usage"),
            _claim("Pro", "included", "10 API calls", "Pro trial: 10 API calls", inclusion="free quota"),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    claims = _by_value(run)
    assert claims["10 projects"]["unit"] == "projects"
    assert claims["5,000 API calls"]["unit"] == "API"
    assert [c["label"] for c in run["claims"]] == ["verified"] * 3


def test_a_feature_whose_check_fails_does_not_take_one_of_the_two_places(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PLANS_HTML)
    # A real sentence that does not hold the claim's number, so the number check fails it.
    made_up = _claim("Pro", "included", "50 AI agents", "Weekly analytics report", inclusion="feature")
    features = ["Email and live chat channels", "Help center article suggestions"]
    steps = tool_steps(made_up, *map(_feature, features))

    def main(body: dict) -> dict:
        if sum(1 for m in body["messages"] if m.get("role") == "tool") == 2:  # before the last feature
            wait_for(lambda: "Source does not support the claim" in str(fake_llm.requests), timeout=30)
        return steps(body)

    fake_llm.script = main_and_evaluator(main)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    verified = [c["value_text"] for c in run["claims"] if c["label"] == "verified"]
    assert verified == features


def test_the_main_agent_is_told_that_an_add_on_price_is_a_price_not_included_usage(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A real run recorded "Extra credits $40 / 1,000" as included usage worded "Extra AI credits at $40 per
    1,000", and the NLI check rightly rejected it (#29): it costs extra, and "AI" is not on the page."""
    pages.add(PRICING_URL, PLANS_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(PRICE))
    with TestClient(create_app(settings)) as client:
        start_run(client)

    [record_claim] = [t for t in fake_llm.requests[0]["tools"] if t["function"]["name"] == "record_claim"]
    fields = record_claim["function"]["parameters"]["properties"]
    assert "add-on" in fields["kind"].get("description", ""), fields["kind"]
    assert "only the page's words" in fields["value_text"]["description"]
