"""
Tests for four fixes (1 Dec 2026): the 'Apply offer' button, searching by company number,
the optional brand box in Filters, and the owner login near the top. All offline, with fakes.
"""

from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from whynow import report, settings
from whynow.sources import uk_companies_house as ch
from whynow.ui import components as ui
from tests.test_app import MATCHES, REPORT, button, html
from tests.test_report import FakeAI, make_draft, make_research


@pytest.fixture
def calls():
    return {"research": [], "offers": []}


@pytest.fixture
def page(monkeypatch, calls):
    """The page with a fake search and fake research that record what they were asked for."""
    import streamlit as st
    st.cache_data.clear()
    st.cache_resource.clear()
    monkeypatch.setattr(ch, "search_companies", lambda typed, **kw: MATCHES)

    def fake_research(number, typed, **k):
        calls["research"].append(typed)
        return {"number": number}

    def fake_build(research, offer=None, **k):
        calls["offers"].append(offer)
        return dict(REPORT, offer=offer)

    monkeypatch.setattr(report, "research_company", fake_research)
    monkeypatch.setattr(report, "build_report", fake_build)
    return lambda: AppTest.from_file("../app.py", default_timeout=30)


def search_and_pick(at, typed="Acme", number="123"):
    at.text_input(key="wn_company").input(typed)
    button(at, "Research →").click().run()
    at.button(key=f"pick_{number}").click().run()
    assert not at.exception
    return at


def apply(at, text):
    at.text_area(key="offer_text").input(text)
    at.button(key="wn_apply_offer").click().run()
    return at


# --- 1. Add what you sell (the offer) ---------------------------------------------------------------------------
def test_apply_offer_saves_it_and_says_so(page):
    at = page()
    at.run()
    apply(at, "Payroll software for UK retailers")
    assert at.session_state["applied_offer"] == "Payroll software for UK retailers"
    assert any(s.value == "Offer applied ✓" for s in at.success)


def test_typing_without_apply_changes_nothing(page, calls):
    at = page()
    at.run()
    at.text_area(key="offer_text").input("Something I forgot to apply").run()
    assert "applied_offer" not in at.session_state or not at.session_state["applied_offer"]
    search_and_pick(at)
    assert calls["offers"] == [settings.DEFAULT_OFFER]


def test_applied_offer_is_remembered_for_every_company(page, calls):
    at = page()
    at.run()
    apply(at, "Payroll software for UK retailers")
    search_and_pick(at, number="123")
    search_and_pick(at, number="456")
    assert calls["offers"] == ["Payroll software for UK retailers"] * 2
    assert at.text_area(key="offer_text").value == "Payroll software for UK retailers"   # still in the box


def test_empty_offer_uses_the_default_and_says_so(page, calls):
    at = page()
    at.run()
    apply(at, "Payroll software")
    apply(at, "   ")
    assert any(s.value == "Using the default offer ✓" for s in at.success)
    assert at.text_area(key="offer_text").value == settings.DEFAULT_OFFER
    search_and_pick(at)
    assert calls["offers"] == [settings.DEFAULT_OFFER]


def test_report_says_which_offer_it_was_scored_against(page):
    at = page()
    at.run()
    apply(at, "Payroll software for UK retailers with large shift teams and high staff turnover")
    search_and_pick(at)
    assert ("Scored against: <i>Payroll software for UK retailers with large shift…</i>" in html(at))
    assert at.button(key="wn_change_offer").label == "(change)"


def test_change_link_opens_the_offer_box(page):
    at = page()
    at.run()
    search_and_pick(at)
    assert "Scored against: the default offer, <i>An AI tool that helps SDR teams research…</i>" in html(at)
    at.button(key="wn_change_offer").click().run()
    assert not at.exception
    assert next(e for e in at.expander if e.label == "Add what you sell").proto.expanded is True


def test_applying_while_a_report_is_open_explains_what_happens(page):
    at = page()
    at.run()
    search_and_pick(at)
    apply(at, "Payroll software")
    assert any(s.value == "Offer applied ✓ New research will use this offer." for s in at.success)


@pytest.mark.parametrize("offer, expected", [
    (None, "the default offer, <i>"),
    (settings.DEFAULT_OFFER, "the default offer, <i>"),
    ("Short offer", "Scored against: <i>Short offer</i>"),
])
def test_offer_line(offer, expected):
    assert expected in ui.offer_line({"offer": offer})


# --- 2. Searching by company number ------------------------------------------------------------
def fake_companies_house(monkeypatch, seen):
    monkeypatch.setattr(report.ch, "get_company_profile", lambda n: {
        "name": "AUTOMOBILE ASSOCIATION DEVELOPMENTS LIMITED", "company_number": "01878835", "status": "active",
        "closed_on": None, "founded": "1985-01-01", "address": "Basingstoke", "sic_codes": [], "sic_descriptions": [],
        "last_accounts_type": "full", "company_type": "ltd", "source": "https://ch/aa", "not_worth_contacting": False})
    monkeypatch.setattr(report.ch, "get_recent_directors", lambda n: [])
    monkeypatch.setattr(report.ch, "get_current_directors", lambda n: {"people": [], "total": 0, "source": "https://ch/o"})
    monkeypatch.setattr(report.ch, "get_owners", lambda n: {"owners": [], "source": "https://ch/p"})
    monkeypatch.setattr(report.ch, "get_filing_history", lambda n: {"filings": [], "total": 0, "source": "https://ch/f"})
    record = lambda step: (lambda *a, **k: seen.append((step, a[0] if a else None)) or None)
    monkeypatch.setattr(report.tavily, "get_company_card", record("card"))
    monkeypatch.setattr(report.tavily, "get_website_text", lambda w: seen.append(("website", w)))
    monkeypatch.setattr(report.tavily, "get_recent_news", lambda *a, **k: seen.append(("news", a[0])) or [])
    monkeypatch.setattr(report.tavily, "get_signals", lambda *a, **k: seen.append(("signals", a[0])) or {})
    monkeypatch.setattr(report.tavily, "get_job_listings", lambda *a, **k: seen.append(("jobs", a[0])) or [])


@pytest.mark.parametrize("typed", ["01878835", "1878835", " 01878835 ", ""])
def test_company_number_is_swapped_for_the_official_name(monkeypatch, typed):
    seen = []
    fake_companies_house(monkeypatch, seen)
    research = report.research_company("01878835", typed)
    assert research["typed"] == "AUTOMOBILE ASSOCIATION DEVELOPMENTS LIMITED"
    searched = {step: name for step, name in seen if step != "website"}
    assert searched["card"] == "Automobile Association Developments"
    assert searched["news"] == "Automobile Association Developments"
    assert not any("1878835" in str(name) for _, name in seen)


def test_report_title_logo_and_linkedin_use_the_name_not_the_number():
    research = make_research()
    research["typed"] = "ACME LTD"        # what research_company now keeps for a typed company number
    r = report.build_report(research, ai=FakeAI(make_draft()), today=date(2026, 12, 1))
    assert r["profile"]["brand"]["value"] == "Acme"
    assert 'class="wn-logo">A' in ui.logo(r["profile"])
    assert "Acme" in ui.linkedin_search_url("Head of Sales", r["profile"]["brand"]["value"])


def test_a_typed_brand_is_still_used(monkeypatch):
    fake_companies_house(monkeypatch, [])
    assert report.research_company("01878835", "The AA")["typed"] == "The AA"


# --- 3. Brand name or website (optional) -------------------------------------------------------
def test_brand_box_is_used_for_the_research(page, calls):
    at = page()
    at.run()
    at.text_input(key="wn_brand").input("The AA")
    search_and_pick(at, typed="01878835")
    assert calls["research"] == ["The AA"]


def test_brand_box_is_inside_filters_and_is_not_a_filter(page):
    at = page()
    at.run()
    assert at.text_input(key="wn_brand").label == settings.BRAND_LABEL
    at.text_input(key="wn_brand").input("The AA")
    at.text_input(key="wn_company").input("Acme")
    button(at, "Research →").click().run()
    assert at.session_state["filters"] == {"location": "", "industry": "", "include_dissolved": False}
    assert [b.key for b in at.button if (b.key or "").startswith("pick_")] == ["pick_123", "pick_456"]


def test_brand_box_wins_over_the_public_sources_website(page, calls, monkeypatch):
    from tests.test_app import DISSOLVED_TAKEAWAY, GOUSTO_FOUND, GOUSTO_MATCH
    from whynow.sources import news_tavily as tavily
    monkeypatch.setattr(ch, "search_companies", lambda typed, **kw: [DISSOLVED_TAKEAWAY])
    monkeypatch.setattr(tavily, "find_registration", lambda brand, website=None: GOUSTO_FOUND)
    monkeypatch.setattr(ch, "lookup_registration", lambda found: GOUSTO_MATCH)
    at = page()
    at.run()
    at.text_input(key="wn_brand").input("Gousto Recipes")
    search_and_pick(at, typed="Gousto", number="07294209")
    assert calls["research"] == ["Gousto Recipes"]                   # not the website found (gousto.co.uk)


def test_empty_brand_box_keeps_the_normal_behaviour(page, calls):
    at = page()
    at.run()
    search_and_pick(at, typed="Acme")
    assert calls["research"] == ["Acme"]


def test_brand_title_with_the_legal_name_underneath():
    research = make_research()
    research["typed"] = "The AA"
    r = report.build_report(research, ai=FakeAI(make_draft()), today=date(2026, 12, 1))
    banner = ui.banner(r, {s["id"]: s for s in r["all_sources"]})
    assert '<div class="wn-name">The AA</div>' in banner
    assert '<div class="wn-legal">ACME LTD' in banner


# --- 4. Owner login ----------------------------------------------------------------------------
def test_owner_box_shows_and_unlocks(page, monkeypatch):
    monkeypatch.setenv("OWNER_PASSWORD", "open-sesame")
    at = page()
    at.query_params["owner"] = "1"
    at.run()
    assert any(m.value == "**Owner login**" for m in at.markdown)
    at.text_input(key="wn_owner_password").input("open-sesame")
    at.button(key="wn_owner_unlock").click().run()
    assert at.session_state["owner"] is True
    assert any("Owner mode: no daily limit" in c.value for c in at.caption)
