"""
Tests for 'Get 3 more searches today', the upsell, the FAQ and the footer icons (Dec 2026).
All offline: Google is never called (a fake connection records what would be sent).
"""

import json

import pytest
from streamlit.testing.v1 import AppTest

from whynow import leads, settings, usage
from whynow.ui import components as ui
from tests.test_app import MATCHES, REPORT


# --- The form's checks ----------------------------------------------------------------------------
@pytest.mark.parametrize("first, last, email, consent, problem", [
    ("Ada", "Lovelace", "ada@example.com", True, None),
    ("", "Lovelace", "ada@example.com", True, "first and last name"),
    ("Ada", "Lovelace", "not-an-email", True, "valid work email"),
    ("Ada", "Lovelace", "ada@example", True, "valid work email"),
    ("Ada", "Lovelace", "ada@example.com", False, "agree to be contacted"),
    ("A" * 51, "Lovelace", "ada@example.com", True, "up to 50 characters"),
])
def test_form_checks(first, last, email, consent, problem):
    problems = leads.check(first, last, email, consent)
    assert (not problems) if problem is None else any(problem in p for p in problems)


# --- Extra searches ---------------------------------------------------------------------------------
def test_signing_up_adds_three_searches_today():
    assert usage.searches_left("v1") == 2
    usage.add_bonus("v1", "ada@example.com")
    assert usage.searches_left("v1") == 5 and usage.allowance("v1") == 5
    for _ in range(5):
        assert usage.live_search_allowed("v1") == (True, None)
        usage.record_live_search("v1")
    assert usage.live_search_allowed("v1") == (False, "visitor")


def test_the_total_daily_cap_still_applies(monkeypatch):
    monkeypatch.setattr(settings, "TOTAL_LIVE_SEARCHES_PER_DAY", 3)
    for visitor in ("a", "b", "c"):
        usage.record_live_search(visitor)
    usage.add_bonus("v1", "ada@example.com")
    assert usage.searches_left("v1") == 0 and usage.live_search_allowed("v1") == (False, "total")


def test_one_signup_per_email_and_per_visitor_a_day():
    usage.add_bonus("v1", "Ada@Example.com")
    assert usage.signup_refused("v2", "ada@example.com ") == "email"     # same email, any capitals or spaces
    assert usage.signup_refused("v1", "other@example.com") == "visitor"   # same visitor, another email
    assert usage.signup_refused("v3", "new@example.com") is None


def test_the_email_is_never_stored_on_the_server(tmp_path):
    usage.add_bonus("v1", "ada@example.com")
    stored = "".join(p.read_text() for p in (tmp_path / "usage").glob("signups-*.json"))
    assert "ada" not in stored and "example" not in stored and usage.email_hash("ada@example.com") in stored


# --- Google Sheet -----------------------------------------------------------------------------------
class FakeSession:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def post(self, url, params=None, json=None, timeout=None):
        if self.fail:
            raise ConnectionError("Google is down")
        self.calls.append((url, params, json, timeout))

        class Reply:
            def raise_for_status(self):
                pass
        return Reply()


def test_saved_to_the_sheet_when_set_up(monkeypatch):
    from datetime import datetime
    session = FakeSession()
    monkeypatch.setattr(leads, "sheet_setup", lambda: ("sheet123", {"client_email": "x"}))
    monkeypatch.setattr(leads, "_session", lambda account: session)
    assert leads.save(" Ada ", "Lovelace", "ada@example.com", "footer", now=datetime(2026, 12, 3, 9, 30)) is True
    url, params, body, timeout = session.calls[0]
    assert "spreadsheets/sheet123/values/A1:append" in url and params["valueInputOption"] == "RAW"
    assert body == {"values": [["2026-12-03 09:30", "Ada", "Lovelace", "ada@example.com", "yes", "footer"]]}
    assert timeout == leads.TIMEOUT_SECONDS


def test_skipped_quietly_when_the_sheet_isnt_set_up(monkeypatch, capsys):
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_FILE", raising=False)
    monkeypatch.setattr(leads, "_session", lambda account: pytest.fail("no Google call without a Sheet"))
    assert leads.save("Ada", "Lovelace", "ada@example.com", "footer") is False
    assert "not set up" in capsys.readouterr().err


def test_a_google_problem_never_leaks_personal_data(monkeypatch, capsys):
    monkeypatch.setattr(leads, "sheet_setup", lambda: ("sheet123", {"client_email": "x"}))
    monkeypatch.setattr(leads, "_session", lambda account: FakeSession(fail=True))
    assert leads.save("Ada", "Lovelace", "ada@example.com", "footer") is False
    log = capsys.readouterr().err
    assert "ConnectionError" in log and "Ada" not in log and "ada@example.com" not in log


def test_service_account_can_come_from_a_local_json_file(monkeypatch, tmp_path):
    from whynow import config
    key = tmp_path / "key.json"
    key.write_text(json.dumps({"client_email": "bot@project.iam.gserviceaccount.com"}))
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", str(key))
    monkeypatch.setenv("GOOGLE_SHEET_ID", "sheet123")
    assert leads.sheet_setup() == ("sheet123", {"client_email": "bot@project.iam.gserviceaccount.com"})
    assert config.get_secret_table("google_service_account", "NOT_SET") is None


# --- On the page -------------------------------------------------------------------------------------
@pytest.fixture
def page(monkeypatch):
    import streamlit as st
    from whynow import report
    from whynow.sources import uk_companies_house as ch
    st.cache_data.clear()
    st.cache_resource.clear()
    saved = []
    monkeypatch.setattr(usage, "visitor_from", lambda headers, ip: "visitor-1")   # the test runner changes IP each load
    monkeypatch.setattr(leads, "save", lambda *a, **k: saved.append(a) or False)
    monkeypatch.setattr(ch, "search_companies", lambda typed, **kw: MATCHES)
    monkeypatch.setattr(report, "research_company", lambda number, typed, **k: {"number": number})
    monkeypatch.setattr(report, "build_report", lambda research, offer=None, **k: REPORT)
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.saved = saved
    return at


def fill(at, where="footer", first="Ada", last="Lovelace", email="ada@example.com", consent=True):
    at.text_input(key=f"wn_first_{where}").input(first)
    at.text_input(key=f"wn_last_{where}").input(last)
    at.text_input(key=f"wn_email_{where}").input(email)
    if consent:
        at.checkbox(key=f"wn_consent_{where}").check()
    next(b for b in at.button if b.label == "Unlock searches").click().run()
    return at


def test_footer_signup_unlocks_three_more(page):
    page.run()
    assert f'<h4 class="wn-signup-title">{settings.SIGNUP_TITLE}</h4>' in " ".join(h.proto.body for h in page.get("html"))
    assert page.text_input(key="wn_email_footer").placeholder == "Work email"
    assert "[privacy note](#privacy-note)" in page.checkbox(key="wn_consent_footer").label
    fill(page)
    assert not page.exception
    assert any(s.value == "Done, you have 3 more searches today" for s in page.success)
    assert page.saved and page.saved[0][:3] == ("Ada", "Lovelace", "ada@example.com")
    assert "5 free searches left today" in " ".join(h.proto.body for h in page.get("html"))


def test_a_bad_signup_explains_and_unlocks_nothing(page):
    page.run()
    fill(page, email="nope", consent=False)
    errors = " ".join(e.value for e in page.error)
    assert "valid work email" in errors and "agree to be contacted" in errors
    assert not page.saved and usage._signups_today() == {"visitors": {}, "emails": []}


def research_acme(page):
    page.text_input(key="wn_company").input("Acme")
    next(b for b in page.button if b.label == "Research →").click().run()
    page.button(key="pick_123").click().run()
    return page


def test_limit_card_offers_the_signup_and_it_works_there(page, monkeypatch):
    """Real problem found while building: the card vanished on the form's reload, so the sign-up was lost."""
    monkeypatch.setattr(settings, "VISITOR_LIVE_SEARCHES_PER_DAY", 0)
    page.run()
    research_acme(page)
    assert any("You've used today's free live searches (0 per day)" in i.value for i in page.info)
    assert [t for t in page.text_input if t.key == "wn_email_limit"]          # the sign-up box, automatically
    fill(page, where="limit")
    assert not page.exception
    assert usage.allowance("visitor-1") == 3
    assert any(s.value == settings.SIGNUP_DONE for s in page.success)
    assert not [t for t in page.text_input if t.key == "wn_email_limit"]      # the card has gone: searches are back
    research_acme(page)
    assert 'class="wn-badge strong"' in " ".join(h.proto.body for h in page.get("html"))   # the extra search works


def test_limit_card_offers_a_call_once_the_extra_searches_are_used(page, monkeypatch):
    monkeypatch.setattr(settings, "VISITOR_LIVE_SEARCHES_PER_DAY", 0)
    page.run()
    research_acme(page)
    fill(page, where="limit")
    for _ in range(3):
        usage.record_live_search("visitor-1")
    research_acme(page)
    assert any("including your 3 extra ones" in i.value for i in page.info)
    page_html = " ".join(h.proto.body for h in page.get("html"))
    assert "Need more? Book a 15-minute call" in page_html and settings.BOOK_CALL_URL in page_html
    assert not [t for t in page.text_input if t.key == "wn_email_limit"]      # no second sign-up today


def test_upsell_once_every_search_is_used():
    out = ui.upsell()
    assert ui.esc(settings.UPSELL_TEXT) in out and f'href="{settings.BOOK_CALL_URL}"' in out and 'target="_blank"' in out
    line = ui.searches_left_line(0, bonus_used=True)
    assert "Need more? Book a 15-minute call" in line and settings.BOOK_CALL_URL in line
    assert 'href="#signup"' in ui.searches_left_line(0, bonus_used=False)
    assert "#signup" not in ui.searches_left_line(0, total_reached=True)    # signing up wouldn't help


def test_privacy_note_says_what_why_and_how_to_delete():
    note = settings.PRIVACY_NOTE
    for text in ("first name, last name and work email", "Never sold or shared", "mailto:vedpandey0108@gmail.com",
                 "deleted"):
        assert text in note


# --- FAQ and footer icons ------------------------------------------------------------------------------
def test_faq_shows_the_first_five_real_answers_first_open():
    out = ui.faq()
    assert "Frequently asked questions" in out and out.count('class="wn-faq-item"') == 5
    assert out.count("<details") == 5 and out.count(" open>") == 1 and out.index(" open>") < out.index("Where does")
    for question in ("What does WhyNow do?", "Where does the data come from?", "How do I know the facts are right?",
                     "How is the fit score worked out?", "Why only 2 free searches a day?"):
        assert question in out
    assert "Is my search data stored?" not in out and "Who built it?" not in out
    assert f"{settings.VISITOR_LIVE_SEARCHES_PER_DAY} per visitor" in out


def test_footer_icons_are_solid_and_labelled():
    out = ui.footer_icons()
    for label in ("LinkedIn", "GitHub", "Email", "Book a call"):
        assert f'aria-label="{label}"' in out
    assert 'href="mailto:vedpandey0108@gmail.com"' in out and f'href="{settings.BOOK_CALL_URL}"' in out
    assert "wn-ico-calendar" in out
    css = ui.CSS_FILE.read_text()
    assert "--icon-bg: #EEF0F5" in css and "width: 56px; height: 56px" in css
    assert ".wn-social .wn-ico { width: 24px; height: 24px; }" in css


def test_sheet_credentials_never_in_the_repo():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    assert "secrets/" in (root / ".gitignore").read_text().split()
    assert "GOOGLE_SHEET_ID=\n" in (root / ".env.example").read_text()


def test_sample_email_page_has_its_own_heading_and_the_email_first(page):
    page.query_params["sample"] = "paddle"
    page.query_params["show"] = "email"
    page.run()
    assert not page.exception
    body = " ".join(h.proto.body for h in page.get("html"))
    assert "<h1>Sample email</h1>" in body
    assert page.code and page.code[0].value.startswith("Hi")                 # the saved email, straight away
    assert 'class="wn-name"' not in body                                      # not the whole report
    next(b for b in page.button if b.key == "wn_full_report").click().run()
    assert 'class="wn-name"' in " ".join(h.proto.body for h in page.get("html"))


def test_menu_highlights_the_sample_youre_viewing(page):
    page.query_params["sample"] = "cognism"
    page.run()
    body = " ".join(h.proto.body for h in page.get("html"))
    assert 'class="is-current" href="./?sample=cognism"' in body
    page.query_params["sample"] = "paddle"
    page.query_params["show"] = "email"
