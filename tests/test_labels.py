"""Label rules and the honest source fallback table (`docs/features.md`), through the Run seam.

Each test saves the pages a run reads, scripts the main agent to read them and record claims, and checks
the label and reason code gives every claim."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.evaluator import NO_PRICE_VALUE
from pricing_agent.runs import NOT_READ
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    Pages,
    main_and_evaluator,
    tool_steps,
)
from tests.conftest import start_run as _run

G2_URL = "https://g2.example/products/fernly/pricing"
CAPTERRA_URL = "https://capterra.example/p/fernly"
FAQ_URL = "https://fernly.example/faq"


def _price(plan: str, value_text: str, quote: str, source_url: str | None = None, **more: object) -> tuple:
    args = {"company": "Fernly", "plan": plan, "kind": "price", "value_text": value_text, "quote": quote}
    if source_url:
        args["source_url"] = source_url
    return ("record_claim", {**args, **more})


def _read(url: str) -> tuple:
    return ("read_page", {"url": url})


def _by_value(run: dict) -> dict[str, dict]:
    return {c["value_text"]: c for c in run["claims"]}


def _dated(body: str, day: str | None) -> str:
    meta = f'<meta property="article:modified_time" content="{day}">' if day else ""
    return f"<html><head>{meta}</head><body>{body}</body></html>"


def test_a_price_found_only_on_a_third_party_page_is_unknown_with_the_figure_and_its_source(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(G2_URL, _dated("<p>Fernly Enterprise starts at $199 per month.</p>", "2026-03-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _read(G2_URL),
            _price("Enterprise", "$199 per month", "Fernly Enterprise starts at $199 per month.", G2_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["source"]["url"] == G2_URL
    assert claim["source"]["source_type"] == "third-party"
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Third-party only: $199 per month (g2.example, 2026-03-01)"


def test_two_third_party_figures_stay_unknown_and_every_figure_is_listed_with_its_source(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(G2_URL, _dated("<p>Enterprise: $199 per month</p>", "2026-03-01"))
    pages.add(CAPTERRA_URL, "<p>Enterprise plan costs $219 per month.</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _read(G2_URL),
            _price("Enterprise", "$199 per month", "Enterprise: $199 per month", G2_URL),
            _read(CAPTERRA_URL),
            _price("Enterprise", "$219 per month", "Enterprise plan costs $219 per month.", CAPTERRA_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    figures = "$199 per month (g2.example, 2026-03-01); $219 per month (capterra.example, no date)"
    assert [(c["label"], c["reason"]) for c in run["claims"]] == [
        ("unknown", f"Third-party only: {figures}"),
        ("unknown", f"Third-party only: {figures}"),
    ]


def test_the_official_price_beats_a_differing_third_party_figure_which_stays_as_a_note(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(G2_URL, _dated("<p>Fernly Pro: $39 per seat / month</p>", "2026-03-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", PRICING_QUOTE, billing="monthly"),
            _read(G2_URL),
            _price(
                "Pro", "$39 per seat / month", "Fernly Pro: $39 per seat / month", G2_URL, billing="monthly"
            ),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    claims = _by_value(run)
    assert claims["$49 per seat / month"]["label"] == "verified"
    note = claims["$39 per seat / month"]
    assert note["label"] == "unknown"
    assert note["reason"] == (
        "Third-party figure (g2.example, 2026-03-01); the official page says $49 per seat / month"
    )


def test_of_two_official_pages_that_disagree_the_newer_is_verified_and_the_older_outdated_links_to_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, _dated("<p>Pro: $59 per seat / month</p>", "2026-10-01"))
    pages.add(FAQ_URL, _dated("<p>The Pro plan is $49 per seat / month.</p>", "2026-03-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$59 per seat / month", "Pro: $59 per seat / month"),
            _read(FAQ_URL),
            _price("Pro", "$49 per seat / month", "The Pro plan is $49 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    claims = _by_value(run)
    newer, older = claims["$59 per seat / month"], claims["$49 per seat / month"]
    assert newer["label"] == "verified"
    assert newer["source"]["page_date"] == "2026-10-01"
    assert older["label"] == "outdated"
    assert older["reason"] == (
        "Replaced by a newer official page: $59 per seat / month (fernly.example/pricing, 2026-10-01)"
    )
    assert older["replaced_by"] == newer["id"]


def test_two_official_pages_with_no_date_that_disagree_are_conflicting_and_show_both_values(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro: $59 per seat / month</p>")
    pages.add(FAQ_URL, "<p>The Pro plan is $49 per seat / month.</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$59 per seat / month", "Pro: $59 per seat / month"),
            _read(FAQ_URL),
            _price("Pro", "$49 per seat / month", "The Pro plan is $49 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    both = (
        "Official pages disagree: $59 per seat / month (fernly.example/pricing, no date); "
        "$49 per seat / month (fernly.example/faq, no date)"
    )
    assert [(c["label"], c["reason"], c["replaced_by"]) for c in run["claims"]] == [
        ("conflicting", both, None),
        ("conflicting", both, None),
    ]


def test_two_official_pages_with_the_same_date_that_disagree_are_conflicting(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, _dated("<p>Pro: $59 per seat / month</p>", "2026-10-01"))
    pages.add(FAQ_URL, _dated("<p>The Pro plan is $49 per seat / month.</p>", "2026-10-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$59 per seat / month", "Pro: $59 per seat / month"),
            _read(FAQ_URL),
            _price("Pro", "$49 per seat / month", "The Pro plan is $49 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert {c["label"] for c in run["claims"]} == {"conflicting"}


def test_monthly_and_annual_prices_are_two_claims_not_a_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    quote = "Pro: $49 per seat / month billed monthly, or $39 per seat / month billed annually"
    pages.add(PRICING_URL, f"<p>{quote}</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", quote, billing="monthly"),
            _price("Pro", "$39 per seat / month", quote, billing="annual"),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [(c["value_text"], c["billing"], c["label"]) for c in run["claims"]] == [
        ("$49 per seat / month", "monthly", "verified"),
        ("$39 per seat / month", "annual", "verified"),
    ]


def test_when_only_an_archived_copy_can_be_read_the_price_is_unknown_with_the_old_value_and_its_date(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add_refusal(PRICING_URL, "Blocked by a bot check")
    pages.add_archived_copy(PRICING_URL, "<p>Pro: $29 per seat / month</p>", "20250503120000")
    fake_llm.script = main_and_evaluator(
        tool_steps(_price("Pro", "$29 per seat / month", "Pro: $29 per seat / month"))
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["value_text"] == "$29 per seat / month"
    assert claim["label"] == "unknown"
    assert (
        claim["reason"] == "Blocked by a bot check; only an archived copy: $29 per seat / month (2025-05-03)"
    )
    assert claim["source"]["source_type"] == "archived copy"
    assert claim["source"]["page_date"] == "2025-05-03"
    assert claim["source"]["url"] == f"https://web.archive.org/web/20250503120000/{PRICING_URL}"


def test_a_page_that_needs_a_login_gives_an_unknown_price_and_no_value_is_guessed(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add_refusal(PRICING_URL, "Needs login")
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["label"], claim["reason"], claim["value_text"], claim["amount"]) == (
        "unknown",
        "Needs login",
        "Unknown",
        None,
    )
    assert claim["source"]["access_state"] == "blocked"
    assert fake_llm.requests == []


def test_a_contact_sales_plan_is_unknown_and_a_price_the_model_guessed_for_it_is_dropped(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro: $49 per seat / month</p><p>Enterprise: Contact sales</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(_price("Enterprise", "$500 per month", "Enterprise: Contact sales", amount="500"))
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["label"], claim["reason"]) == ("unknown", "Contact sales: the page shows no price")
    assert (claim["value_text"], claim["amount"]) == ("Contact sales", None)
    assert fake_nli.requests == []


def test_a_price_claim_whose_value_states_no_price_is_unknown_never_verified(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    # Gorgias-like page: a sentence about how prices work is no plan price, even quoted word for word.
    pages.add(
        PRICING_URL,
        "<h1>Pricing</h1><p>Our plans are never priced per agent.</p><p>Starter: $10 per month</p>",
    )
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price(
                "Starter", "never priced per agent", "Our plans are never priced per agent.", unit="agent"
            ),
            _price("Starter", "$10 per month", "Starter: $10 per month"),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    claims = _by_value(run)
    words = claims["never priced per agent"]
    assert (words["label"], words["reason"], words["amount"]) == ("unknown", NO_PRICE_VALUE, None)
    assert claims["$10 per month"]["label"] == "verified"
    assert fake_nli.requests == []


def test_a_page_that_only_says_contact_sales_gives_an_unknown_price_with_that_reason(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<h1>Pricing</h1><p>Every plan is tailored to you. Talk to sales.</p>")
    fake_llm.script = main_and_evaluator(tool_steps())
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["kind"], claim["label"], claim["reason"], claim["value_text"]) == (
        "price",
        "unknown",
        "Contact sales: the page shows no price",
        "Unknown",
    )
    assert claim["source"]["access_state"] == "contact sales"


def test_a_price_shown_only_as_an_image_is_unknown_and_never_guessed(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, '<h1>Pricing</h1><h2>Pro</h2><img src="/img/pro-price.png" alt="$49 per month">')
    # The model names the plan's heading: the price itself is only in the image.
    fake_llm.script = main_and_evaluator(tool_steps(_price("Pro", "$49 per month", "Pro")))
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["label"], claim["reason"]) == ("unknown", "Price shown only as an image")
    assert (claim["value_text"], claim["amount"]) == ("Unknown", None)


def test_a_page_with_its_prices_only_in_an_image_and_no_claim_still_gives_an_unknown_price(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, '<h1>Pricing</h1><img src="/img/plans.png" alt="Our plans">')
    fake_llm.script = main_and_evaluator(tool_steps())
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["label"], claim["reason"], claim["value_text"]) == (
        "unknown",
        "Price shown only as an image",
        "Unknown",
    )


def test_a_number_one_leader_claim_from_the_companys_own_page_is_company_claimed(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<h1>The #1 AI support agent for SaaS teams</h1><p>Pro: $49 per seat / month</p>")
    leader = {
        "company": "Fernly",
        "kind": "basic",
        "value_text": "#1 AI support agent for SaaS teams",
        "quote": "The #1 AI support agent for SaaS teams",
    }
    fake_llm.script = main_and_evaluator(tool_steps(("record_claim", leader)))
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["label"], claim["reason"]) == ("company-claimed", "Only the company says it")


def test_the_currency_is_kept_as_the_page_shows_it_even_if_the_model_converted_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro: €39 per user / month</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(_price("Pro", "€39 per user / month", "Pro: €39 per user / month", currency="USD"))
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["value_text"], claim["amount"], claim["currency"]) == ("€39 per user / month", "39", "€")
    assert claim["label"] == "verified"


def test_a_contact_sales_price_lists_the_third_party_figures_found_for_that_plan(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro: $49 per seat / month</p><p>Enterprise: Contact sales</p>")
    pages.add(G2_URL, _dated("<p>Enterprise: $199 per month</p>", "2026-03-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Enterprise", "Contact sales", "Enterprise: Contact sales"),
            _read(G2_URL),
            _price("Enterprise", "$199 per month", "Enterprise: $199 per month", G2_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    official = _by_value(run)["Contact sales"]
    assert official["reason"] == (
        "Contact sales: the page shows no price; third-party only: $199 per month (g2.example, 2026-03-01)"
    )


def test_an_official_price_with_no_billing_still_beats_a_third_party_monthly_figure_for_the_same_plan(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro plan: $49 per seat / month</p>")
    pages.add(G2_URL, "<p>Fernly Pro: $39 per seat / month</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro plan", "$49 per seat / month", "Pro plan: $49 per seat / month"),
            _read(G2_URL),
            _price(
                "Pro", "$39 per seat / month", "Fernly Pro: $39 per seat / month", G2_URL, billing="monthly"
            ),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    claims = _by_value(run)
    assert claims["$49 per seat / month"]["label"] == "verified"
    assert claims["$39 per seat / month"]["reason"].endswith("the official page says $49 per seat / month")


def test_an_undated_official_page_that_agrees_with_the_newest_does_not_make_a_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    about_url = "https://fernly.example/plans"
    pages.add(PRICING_URL, _dated("<p>Pro: $59 per seat / month</p>", "2026-10-01"))
    pages.add(about_url, "<p>Pro costs $59 per seat / month.</p>")
    pages.add(FAQ_URL, _dated("<p>The Pro plan is $49 per seat / month.</p>", "2026-03-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$59 per seat / month", "Pro: $59 per seat / month"),
            _read(about_url),
            _price("Pro", "$59 per seat / month", "Pro costs $59 per seat / month.", about_url),
            _read(FAQ_URL),
            _price("Pro", "$49 per seat / month", "The Pro plan is $49 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [c["label"] for c in run["claims"]] == ["verified", "verified", "outdated"]


def test_the_same_amount_in_a_currency_symbol_and_its_code_is_not_a_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro: $49 per seat / month</p>")
    pages.add(FAQ_URL, "<p>Pro is USD 49 per seat / month.</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", "Pro: $49 per seat / month"),
            _read(FAQ_URL),
            _price("Pro", "USD 49 per seat / month", "Pro is USD 49 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [c["label"] for c in run["claims"]] == ["verified", "verified"]


def test_an_archived_copy_with_the_same_value_as_the_official_page_is_a_note_not_outdated(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    copy_url = f"https://web.archive.org/web/20250503120000/{PRICING_URL}"
    pages.add(PRICING_URL, "<p>Pro: $49 per seat / month</p>")
    pages.add(copy_url, "<p>Pro: $49 per seat / month</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", "Pro: $49 per seat / month"),
            _read(copy_url),
            _price("Pro", "$49 per seat / month", "Pro: $49 per seat / month", copy_url),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    official, copy = run["claims"]
    assert official["label"] == "verified"
    assert copy["source"]["source_type"] == "archived copy"
    assert (copy["label"], copy["reason"]) == (
        "unknown",
        "Archived copy (2025-05-03); the official page says the same",
    )


def test_a_price_guessed_for_an_image_only_page_is_dropped_even_when_its_quote_is_real_text(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, '<h1>Pricing</h1><h2>Pro plan</h2><img src="/img/pro-price.png" alt="$49">')
    fake_nli.entailment = lambda premise, hypothesis: 0.1
    fake_llm.script = main_and_evaluator(tool_steps(_price("Pro", "$49 per month", "Pro plan")))
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["label"], claim["reason"], claim["value_text"], claim["amount"]) == (
        "unknown",
        "Price shown only as an image",
        "Unknown",
        None,
    )


def test_a_claim_from_a_page_the_run_has_not_read_is_refused(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(_price("Enterprise", "$199 per month", "", G2_URL, sentences=[1]))
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [c["reason"] for c in run["claims"]] == ["No price was recorded from the page"]
    tool_results = [m for r in fake_llm.requests for m in r["messages"] if m.get("role") == "tool"]
    assert NOT_READ in str(tool_results)


def test_two_values_from_the_same_page_are_tiers_not_a_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    # Betterment on the live demo (2026-12-15): two fee tiers of one page were labelled conflicting.
    quote = "Pro: $49 per seat / month for up to 10 seats, $39 per seat / month from 11 seats"
    pages.add(PRICING_URL, f"<p>{quote}</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", quote),
            _price("Pro", "$39 per seat / month", quote),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        review = client.get(f"/api/runs/{run['id']}/review").json()

    assert [(c["label"], c["reason"]) for c in run["claims"]] == [
        ("verified", "Official pricing page"),
        ("verified", "Official pricing page"),
    ]
    assert review["cards"] == []


def test_two_pages_that_show_the_same_tiers_do_not_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    tiers = "Pro: $49 per seat / month for up to 10 seats, $39 per seat / month from 11 seats"
    pages.add(PRICING_URL, f"<p>{tiers}</p>")
    pages.add(FAQ_URL, f"<p>{tiers}</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", tiers),
            _price("Pro", "$39 per seat / month", tiers),
            _read(FAQ_URL),
            _price("Pro", "$49 per seat / month", tiers, FAQ_URL),
            _price("Pro", "$39 per seat / month", tiers, FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert {c["label"] for c in run["claims"]} == {"verified"}


def test_a_newer_page_with_tiers_replaces_an_older_page_with_another_value(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    tiers = "Pro: $49 per seat / month for up to 10 seats, $39 per seat / month from 11 seats"
    pages.add(PRICING_URL, _dated(f"<p>{tiers}</p>", "2026-10-01"))
    pages.add(FAQ_URL, _dated("<p>The Pro plan is $59 per seat / month.</p>", "2026-03-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("Pro", "$49 per seat / month", tiers),
            _price("Pro", "$39 per seat / month", tiers),
            _read(FAQ_URL),
            _price("Pro", "$59 per seat / month", "The Pro plan is $59 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [c["label"] for c in run["claims"]] == ["verified", "verified", "outdated"]
