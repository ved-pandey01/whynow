"""
app.py — the WhyNow web page.

  1. Landing: type a UK company (and, optionally, what you're selling), or open the sample report.
  2. Pick the right company from the Companies House matches (one card each).
  3. The report: banner, key stats, fit score, who to contact, "why now" signals, news,
     what we couldn't find, sources, and an email written only when you ask.

The look lives in whynow/ui/style.css and whynow/ui/components.py; this file only arranges the pieces.

Run it with:
    .venv/bin/streamlit run app.py
"""

import contextlib
import hashlib
import hmac
import json
import time
from pathlib import Path

import streamlit as st

from whynow import batch
from whynow import cache
from whynow import exports
from whynow import report
from whynow import config
from whynow import leads
from whynow import settings
from whynow import usage
from whynow.ai.provider import AIError, AllModelsBusy
from whynow.sources import uk_companies_house as ch
from whynow.sources import news_tavily as tavily
from whynow.sources.news_tavily import domain_of
from whynow.ui import components as ui



# ---------------------------------------------------------------------------
# Fetching (cached, so looking at the same company again costs no API credits)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def find_companies(typed, location=None, industry=None, active_only=False):
    """Used by 'Research a list' (one company per row)."""
    return ch.search_companies(typed, location=location, industry=industry, active_only=active_only)


def search_filters():
    """The optional 'Filters' under the search bar (collapsed by default). Active companies by default."""
    with st.expander("Filters", key="wn_filters"):
        place, trade = st.columns(2)
        place.text_input("Location", placeholder="Town or postcode, e.g. Bedford", key="wn_location",
                         max_chars=60)
        trade.text_input("Industry", placeholder="Keyword or SIC code, e.g. software", key="wn_industry",
                         max_chars=60)
        st.text_input(settings.BRAND_LABEL, placeholder=settings.BRAND_PLACEHOLDER, key="wn_brand",
                      max_chars=settings.MAX_SEARCH_CHARS, help=settings.BRAND_HELP)
        st.toggle("Include dissolved companies", value=False, key="wn_include_dissolved")


def typed_brand():
    """The 'Brand name or website (optional)' box, tidied ('' when empty). Not a filter: it never hides companies."""
    return " ".join((st.session_state.get("wn_brand") or "").split())[:settings.MAX_SEARCH_CHARS]


def current_filters():
    """What's set in Filters now: location, industry and whether closed companies are included."""
    return {"location": (st.session_state.get("wn_location") or "").strip(),
            "industry": (st.session_state.get("wn_industry") or "").strip(),
            "include_dissolved": bool(st.session_state.get("wn_include_dissolved", False))}


def picker_search(typed, filters):
    """
    The picker's search: the matches to show, plus what was hidden and why, so nothing is hidden silently.
    Returns (matches, info). Free: Companies House only.
    """
    everything = ch.search_companies(typed, location=filters["location"], industry=filters["industry"],
                                     active_only=False, limit=settings.COMPANY_SEARCH_RESULTS * 3)
    active = [m for m in everything if (m.get("status") or "active") == "active"]
    matches = (everything if filters["include_dissolved"] else active)[: settings.COMPANY_SEARCH_RESULTS]
    filtered = bool(filters["location"] or filters["industry"])
    info = {
        "hidden_closed": [] if filters["include_dissolved"] else
                         [m for m in everything if m not in active and m.get("close_match")][:5],
        "hidden_by_filters": ch.hidden_by_filters(typed, everything, filters["include_dissolved"]) if filtered else [],
        "spelling": next((m["spelling"] for m in matches if m.get("spelling")), None),
        "nearest": bool(matches) and all(m.get("nearest") for m in matches),
    }
    return matches, info


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def find_registered(typed):
    """
    For brands that aren't the registered name (e.g. 'Gousto'): look for the registered name or
    number in public sources, then on Companies House. About 2 Tavily credits; never guesses.
    Returns {"match": a Companies House match or None, "found": what the source said, "error": text}.
    """
    website = typed if report.looks_like_website(typed) else None
    try:
        found = tavily.find_registration(report.brand_from(typed), website)
    except tavily.NewsError as e:
        return {"match": None, "found": None, "error": str(e)}
    match = ch.lookup_registration(found)
    if match:
        match = dict(match, registered_as={"brand": report.brand_from(typed), "source": found["source"],
                                           "source_title": found["source_title"]},
                     typed=found.get("website") or typed)   # research by the website found, for accuracy
    return {"match": match, "found": found, "error": None}


REPORT_CACHE_SECONDS = settings.REPORT_CACHE_HOURS * 3600


def report_id(company_number, typed, offer):
    return hashlib.sha1(f"{company_number}|{typed}|{offer}".encode()).hexdigest()[:12]


def cached_report(rid):
    """A finished report made in the last 24 hours (kept on disk, so it survives restarts), or None."""
    r = cache.get("report", rid, REPORT_CACHE_SECONDS)
    return None if r is cache.MISSING else r


def make_report(company_number, typed, offer, on_step=report._no_progress):
    """A report from the cache if we made it in the last 24 hours (no API credits), otherwise a new one."""
    rid = report_id(company_number, typed, offer)
    r = cached_report(rid)
    if r is None:
        research = report.research_company(company_number, typed, on_step=on_step)
        r = dict(report.build_report(research, offer=offer, on_step=on_step), report_id=rid)
        cache.put("report", rid, r)
    else:
        for step in range(len(report.STEPS)):   # cached: every step is already done
            on_step(step, report.DONE)
    return r


# ---------------------------------------------------------------------------
# Running costs: who is visiting, daily limits, owner mode
# ---------------------------------------------------------------------------
def visitor_id():
    """
    A short hash of the visitor's IP address and browser, so the daily limit survives a refresh.
    Only the hash is stored, never the IP address itself.
    """
    return usage.visitor_from(st.context.headers or {}, st.context.ip_address)


def is_owner():
    return bool(st.session_state.get("owner"))


def check_owner_password(entered):
    """True if it matches OWNER_PASSWORD (Streamlit secrets or .env; compared safely). No password set: owner mode is off."""
    expected = config.get_secret("OWNER_PASSWORD") or ""
    return bool(expected) and hmac.compare_digest(entered.encode(), expected.encode())


def owner_link_opened():
    """The Owner area only appears when the address ends with ?owner=1, so normal visitors never see it."""
    return st.query_params.get("owner") == "1"


def owner_login():
    """With ?owner=1: the owner's password box, near the top of the page (or how to set the password up)."""
    if is_owner():
        st.caption("Owner mode: no daily limit, 'Research a list' and usage totals are on.")
        return
    if not config.get_secret("OWNER_PASSWORD"):
        st.warning(settings.OWNER_SETUP_MESSAGE, icon=":material/key:")
        return
    with st.container(key="wn_box_owner"):
        st.markdown("**Owner login**")
        entered = st.text_input("Owner password", type="password", key="wn_owner_password")
        if st.button("Unlock", key="wn_owner_unlock", type="primary"):
            if check_owner_password(entered):
                st.session_state["owner"] = True
                st.rerun()
            st.error("That password isn't right.")


def signup_box(where):
    """
    'Get 3 more searches today': first name, last name, work email and consent. On a valid sign-up, this visitor
    gets 3 more live searches today (one sign-up per email and per visitor a day; the total cap still applies).
    The details go to the private Google Sheet if it's set up; if not, saving is skipped and the searches still work.
    """
    visitor = visitor_id()
    with st.container(key=f"wn_signup_{where}"):
        if usage.bonus_for(visitor) > 0:
            note = st.session_state.pop("signup_note", None)
            if note:
                st.success(note, icon=":material/check_circle:")
            if usage.searches_left(visitor) > 0:
                st.caption(f"You've unlocked {settings.SIGNUP_BONUS_SEARCHES} more searches today.")
            else:
                st.html(ui.upsell())
            return
        st.html(f'<h4 class="wn-signup-title">{ui.esc(settings.SIGNUP_TITLE)}</h4>')
        with st.form(f"wn_signup_form_{where}", border=False, clear_on_submit=False):
            first_col, last_col = st.columns(2)
            first = first_col.text_input("First name", max_chars=leads.MAX_NAME, key=f"wn_first_{where}",
                                         placeholder="First name", label_visibility="collapsed")
            last = last_col.text_input("Last name", max_chars=leads.MAX_NAME, key=f"wn_last_{where}",
                                       placeholder="Last name", label_visibility="collapsed")
            email = st.text_input("Work email", max_chars=leads.MAX_EMAIL, key=f"wn_email_{where}",
                                  placeholder="Work email", label_visibility="collapsed")
            # The consent line links to the privacy note (a small popup on the page, see ui.privacy_popup)
            consent = st.checkbox(settings.SIGNUP_CONSENT.replace("privacy note", "[privacy note](#privacy-note)"),
                                  key=f"wn_consent_{where}")
            sent = st.form_submit_button("Unlock searches", type="primary")
        if sent:
            unlock_searches(visitor, first, last, email, consent, where)


def unlock_searches(visitor, first, last, email, consent, where):
    """Check the sign-up, give the extra searches, then try to save the details (never blocks the visitor)."""
    problems = leads.check(first, last, email, consent)
    refused = None if problems else usage.signup_refused(visitor, email)
    if problems:
        for problem in problems:
            st.error(problem, icon=":material/error:")
        return
    if refused:
        st.info("You've already unlocked extra searches today. Come back tomorrow for more.", icon=":material/info:")
        return
    usage.add_bonus(visitor, email)
    leads.save(first, last, email, where)          # skipped quietly if the Sheet isn't set up
    if st.session_state.get("limit_reason") == "visitor":
        st.session_state.pop("limit_reason")       # they have searches again: the limit card can go
    st.session_state["signup_note"] = settings.SIGNUP_DONE
    st.toast(settings.SIGNUP_DONE, icon=":material/check_circle:")
    st.rerun()


def site_footer():
    """The light footer: logo, the sign-up box and icons on the left; the link columns on the right."""
    with st.container(key="wn_footer"):
        st.html(ui.footer_brand())                       # the logo and tagline, above the whole footer row
        left, right = st.columns([2, 4])                 # the left column is about as wide as two link columns
        with left, st.container(key="wn_foot_left"):
            if not is_owner():
                st.html('<div id="signup" class="wn-anchor"></div>')
                signup_box("footer")
            st.html(ui.footer_icons())
        right.html(ui.footer_links())
        st.html(ui.footer_bottom())
        st.html(ui.privacy_popup())


def limit_card_if_reached():
    """The limit card, while the visitor's last attempt was stopped by today's limit (see run_report)."""
    reason = st.session_state.get("limit_reason")
    if reason:
        with st.container(key="wn_limit"):
            show_limit_card(reason)


def show_limit_card(reason):
    """
    Friendly message when today's free live searches are used up, with a way to the sample. A visitor who
    hasn't signed up today sees the 'Get 3 more searches' box; once those are used too, the offer of a call.
    """
    signed_up = usage.bonus_for(visitor_id()) > 0
    if reason == "visitor":
        used = (f"including your {settings.SIGNUP_BONUS_SEARCHES} extra ones" if signed_up
                else f"{settings.VISITOR_LIVE_SEARCHES_PER_DAY} per day")
        text = (f"You've used today's free live searches ({used}). You can still open the sample report, or any "
                f"company researched in the last {settings.REPORT_CACHE_HOURS} hours.")
    else:
        text = ("WhyNow has reached today's limit of live searches for everyone. You can still open the sample "
                f"report, or any company researched in the last {settings.REPORT_CACHE_HOURS} hours. Try again tomorrow.")
    st.info(text, icon=":material/hourglass_top:")
    if reason == "visitor":
        if signed_up:
            st.html(ui.upsell())
        else:
            signup_box("limit")
    if load_sample() and st.button("See sample report", type="primary", icon=":material/visibility:", key="wn_limit_sample"):
        open_sample(load_sample())


def live_progress(company_name, box=None):
    """Show the steps as a card that ticks off live. Returns the on_step function for the report code."""
    box = box or st.empty()
    states = ["todo"] * len(report.STEPS)

    def on_step(step, state):
        states[step] = "done" if state == report.DONE else "active"
        box.html(ui.progress_card(company_name, report.STEPS, states))

    box.html(ui.progress_card(company_name, report.STEPS, states))
    return on_step


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def make_email(r, persona):
    return report.write_email(r, persona=persona)


def load_sample(key="paddle"):
    """A saved real report (Paddle by default; also Cognism and Darktrace). No API calls, no keys needed, never counted."""
    company = settings.SAMPLE_COMPANIES.get(key)
    try:
        return json.loads((Path(__file__).parent / company[3]).read_text()) if company else None
    except (OSError, ValueError):
        return None


def sample_key_from_link():
    """?sample=paddle / cognism / darktrace (any case); ?sample=1, true or yes mean Paddle. Anything else: None."""
    value = (st.query_params.get("sample") or "").strip().lower()
    return "paddle" if value in SAMPLE_LINK_VALUES else value if value in settings.SAMPLE_COMPANIES else None


def safe(text):
    """Stop '$' in text (e.g. '$50m') being read as a maths formula in Streamlit messages."""
    return (text or "").replace("$", "\\$")


def friendly_error(e):
    """Our own errors already have friendly wording; anything else gets a general message."""
    if isinstance(e, (ch.CompaniesHouseError, AIError)):
        st.error(safe(str(e)))
    else:
        print(f"Unexpected error: {type(e).__name__}: {e}")  # shown in the terminal, for fixing
        st.error("Something unexpected went wrong. Please try again in a minute.")


# ---------------------------------------------------------------------------
# Landing page
# ---------------------------------------------------------------------------
def search_form(sample_button=False, row_box=None):
    """
    One rounded search bar with the button inside (on the dark hero or band), then the free-searches line,
    'Filters' and 'Add what you sell' just under it (their panels open in place, so the hero grows), then the
    free-searches line and Try chips. On the home page, the outlined "See a sample report" button sits beside the
    bar, and the free-searches line and Try chips go into row_box (a container just below the hero).
    """
    st.html(ui.search_anchor())   # where '#search' links ("Try it live", "Research a company") scroll to
    with st.container(key="wn_search"):
        # The search box, with 'Filters · Tailor report' right under it, aligned to its right edge (their panels
        # open below, inside the hero, so the hero grows)
        with st.container(key="wn_search_box"):
            with st.form("search", border=False):
                text, button = st.columns([5, 1.3], vertical_alignment="center")
                typed = text.text_input("Company name or website", placeholder=settings.SEARCH_PLACEHOLDER,
                                        label_visibility="collapsed", max_chars=settings.MAX_SEARCH_CHARS,
                                        key="wn_company")
                submitted = button.form_submit_button("Research →", type="primary")
            with st.container(key="wn_tools"):
                search_filters()
                offer_box()
        sample = load_sample() if sample_button else None
        if sample_button and st.button("See a sample report", key="wn_hero_sample", icon=":material/visibility:",
                                       disabled=sample is None):
            open_sample(sample)
    with st.container(key="wn_scroll_hint"):   # hidden box: the short search hint on phones
        st.html(ui.phone_placeholder_script(), unsafe_allow_javascript=True)
    # One small grey row: '2 free searches left today · Try: Cognism · Darktrace · Paddle'
    with (row_box if row_box is not None else contextlib.nullcontext()), \
            st.container(key="wn_quickrow", horizontal=True, vertical_alignment="center", gap="small"):
        if not is_owner():
            visitor = visitor_id()
            allowed, reason = usage.live_search_allowed(visitor)
            st.html(ui.searches_left_line(usage.searches_left(visitor), bonus_used=usage.bonus_for(visitor) > 0,
                                          total_reached=reason == "total"))
        tried = try_chips()
    if tried:
        run_try(tried)
    if submitted and len(typed) > settings.MAX_SEARCH_CHARS:
        st.error("That's too long for a company name. Type the name or website only.", icon=":material/error:")
        return
    if submitted and not typed.strip():
        st.info("Type a company name or website first, e.g. cognism.com.", icon=":material/info:")
        return
    if submitted:
        start_search(typed)


def current_offer():
    """The offer applied with 'Apply offer' (kept for the whole visit), or the default one."""
    return (st.session_state.get("applied_offer") or "").strip() or settings.DEFAULT_OFFER


def offer_box():
    """
    'Add what you sell': type what you're selling, then press 'Apply offer'. The applied offer is remembered for the
    rest of the visit and used for every new search; typing alone changes nothing.
    """
    if "offer_text" not in st.session_state:
        st.session_state["offer_text"] = current_offer()   # the box shows the offer in use
    with st.expander(settings.OFFER_LABEL, key="wn_offer", on_change="rerun"):
        # A form sends the text and the click together, so a click straight after typing always applies the new text
        with st.form("wn_offer_form", border=False):
            st.text_area(settings.OFFER_BOX_LABEL, height=80, key="offer_text")
            st.caption(settings.OFFER_HINT)
            st.form_submit_button("Apply offer", key="wn_apply_offer", icon=":material/check:", on_click=apply_offer)
        note = st.session_state.pop("offer_note", None)
        if note:
            st.success(note)
    if st.session_state.pop("scroll_to_offer", False):
        scroll_to(".st-key-wn_offer", "offer")


def open_offer_box():
    """'(change)' on a report: open 'Add what you sell' and scroll to it (runs before the page is redrawn)."""
    st.session_state["wn_offer"] = True
    st.session_state["scroll_to_offer"] = True


def apply_offer():
    """'Apply offer' (runs before the page is redrawn): save what's in the box as the offer for this visit.
    An empty box means the default offer, which is then shown in the box."""
    text = " ".join((st.session_state.get("offer_text") or "").split())
    default = not text or text == " ".join(settings.DEFAULT_OFFER.split())
    st.session_state["applied_offer"] = "" if default else text
    note = "Using the default offer ✓" if default else "Offer applied ✓"
    if "report" in st.session_state:
        note += " New research will use this offer."
    st.session_state["offer_note"] = note
    if default:
        st.session_state["offer_text"] = settings.DEFAULT_OFFER



def start_search(typed, paid_lookup=True):
    """
    Search Companies House and show the company list (the Research button and ?company= links both use this).
    Free: a visitor's free search is only used when research starts. paid_lookup=False skips the public-sources
    lookup for brand names (about 2 Tavily credits), so a link alone can never spend credits.
    """
    for key in ("report", "email", "emails", "sample", "limit_reason", "email_page"):
        st.session_state.pop(key, None)
    st.session_state["offer"] = current_offer()
    st.session_state["typed"] = typed
    st.session_state["brand"] = typed_brand()   # used for the research, if filled in (see run_report)
    for key in ("registration", "last_matches", "chosen", "search_info"):
        st.session_state.pop(key, None)
    filters = current_filters()
    st.session_state["filters"] = filters
    try:
        matches, info = picker_search(typed, filters)
        st.session_state["search_info"] = info
        filtered = bool(filters["location"] or filters["industry"])
        # The public-sources lookup ignores Location and Industry, so it isn't run (or paid for) when they're
        # set; a company number or a spelling suggestion already points at a registered company
        if (paid_lookup and typed.strip() and not filtered and not ch.as_company_number(typed)
                and not info["spelling"] and ch.registration_check_needed(typed, matches)):
            # No active company with this name (or, for a website, no clear one): look for the registered name
            with st.spinner("Looking for the registered company name in public sources…"):
                registration = find_registered(typed if report.looks_like_website(typed) else ch.main_name(typed))
            st.session_state["registration"] = registration
            if registration["match"]:
                number = registration["match"]["company_number"]
                matches = [registration["match"]] + [m for m in matches if m["company_number"] != number]
        st.session_state["matches"] = matches
    except Exception as e:
        st.session_state["matches"] = None
        friendly_error(e)
        return
    st.rerun()   # redraw with the picker


def try_chips():
    """'Try: Cognism · Darktrace · Paddle' as small chips. Returns the website clicked, or None."""
    clicked = None
    with st.container(key="wn_try", horizontal=True, vertical_alignment="center", gap="small"):
        st.html('<span class="wn-try-label">Try:</span>')
        for name, website, number in settings.TRY_COMPANIES:
            if st.button(name, key=f"wn_try_{website}", type="tertiary"):
                clicked = (name, website, number)
        if is_owner() and st.button("Research a list", key="wn_batch_open", type="tertiary",
                                     icon=":material/format_list_bulleted:"):
            for key in ("report", "email", "emails", "sample", "matches"):
                st.session_state.pop(key, None)
            st.session_state["batch_mode"] = True
            st.rerun()
    return clicked


def run_try(chip):
    """Research a 'Try' company straight away, using its fixed Companies House number (no search, no guessing)."""
    name, website, number = chip
    for key in ("report", "email", "emails", "sample", "matches", "last_matches", "chosen", "limit_reason", "email_page"):
        st.session_state.pop(key, None)
    st.session_state["offer"] = current_offer()
    st.session_state.pop("brand", None)   # a Try company has its own website
    st.session_state["typed"] = website   # the website still guides the news and signal searches
    run_report({"company_number": number, "name": name})


SAMPLE_LINK_VALUES = {"1", "true", "yes"}   # ?sample=1 also opens the Paddle sample (?sample=<key>: see settings)


def current_menu_page():
    """The menu link for the page being shown (a sample report or the sample email), so the menu can highlight it."""
    if not st.session_state.get("sample") or "report" not in st.session_state:
        return None
    if st.session_state.get("email_page"):
        return settings.SAMPLE_EMAIL_LINK
    return f"./?sample={st.session_state.get('sample_key') or 'paddle'}"


def search_from_link():
    """
    A link ending in ?company=<name> (e.g. ?company=Monzo, from the portfolio's "Research my company") puts the
    name in the search bar and starts the search once, when the visitor arrives. Only the free Companies House
    search runs: no free search is used until the visitor clicks 'Research this company', and the paid
    public-sources lookup is skipped (pressing Research runs the full search). A ?sample= or ?report= link wins.
    """
    if st.session_state.get("wn_prefilled"):
        return
    st.session_state["wn_prefilled"] = True
    company = " ".join((st.query_params.get("company") or "").split())[:settings.MAX_SEARCH_CHARS]
    if not company:
        return
    st.session_state["wn_company"] = company
    sample_link = sample_key_from_link() is not None
    if not sample_link and not st.query_params.get("report"):
        start_search(company, paid_lookup=False)


def open_sample_from_link():
    """A link ending in ?sample=paddle (or ?sample=1) opens the saved Paddle report; ?report=<id> opens a report
    from the 24-hour cache (the links in the batch results table)."""
    if "report" in st.session_state:
        return
    if sample_key_from_link():
        sample = load_sample(sample_key_from_link())
        if sample:
            st.session_state.update(report=sample, sample=True, matches=None, sample_key=sample_key_from_link())
            if st.query_params.get("show") == "email" and sample.get("saved_email") and not st.session_state.get("wn_email_link"):
                st.session_state["wn_email_link"] = True   # once per visit
                persona = sample["saved_email"].get("persona", settings.DEFAULT_PERSONA)
                st.session_state["emails"] = {persona: sample["saved_email"]}
                st.session_state["email_page"] = True     # the 'Sample email' page, not the whole report
    elif st.query_params.get("report"):
        r = cached_report(st.query_params["report"])
        if r:
            st.session_state.update(report=r, sample=False, matches=None)
        else:
            st.info(f"That report has expired (reports are kept for {settings.REPORT_CACHE_HOURS} hours). "
                    "Search for the company again.")


def landing():
    """The home page: the dark hero with the search bar, then What you get, the product showcase and results."""
    hero = st.container(key="wn_hero")
    below = st.container(key="wn_below_hero")   # the small grey row sits just below the hero, centred
    with hero:
        st.html(ui.hero())                       # the headline and the product description
        search_form(sample_button=True, row_box=below)
    limit_card_if_reached()     # e.g. a Try chip when today's searches are used up
    st.html(ui.what_you_get())
    st.html(ui.showcase())
    st.html(ui.proof())
    st.html(ui.faq())


def open_sample(sample, show_email=False, key="paddle"):
    """Open a saved sample report (free: no API calls). show_email opens its 'Sample email' page instead."""
    st.session_state.update(report=sample, sample=True, matches=None, sample_key=key)
    for key in ("email", "emails", "limit_reason", "email_page"):
        st.session_state.pop(key, None)
    if show_email and sample.get("saved_email"):
        persona = sample["saved_email"].get("persona", settings.DEFAULT_PERSONA)
        st.session_state["emails"] = {persona: sample["saved_email"]}
        st.session_state["email_page"] = True
    st.rerun()


# ---------------------------------------------------------------------------
# Company picker
# ---------------------------------------------------------------------------
TIP = "Tip: add a location in Filters, or type the company's website."
EMPTY_TIP = ("Check the spelling, or search by the 8-digit company number (for example 00445790) "
             "or the company's website.")


def _names(matches, most=3):
    """'CARILLION PLC (liquidation)' for up to 3 companies, for the messages."""
    return ", ".join(f'{safe(m["name"])} ({safe(m.get("status") or "status not found")})' for m in matches[:most])


def search_messages(typed, matches, registration, info=None, filters=None):
    """
    Short messages about the search, most important first: [(kind, text), ...], or [] if all is well.
    Whatever a filter hid is always mentioned, so no result is hidden silently.
    """
    info, out = info or {}, []
    name = f'"{safe(typed)}"'
    used = " · ".join(x for x in ((filters or {}).get("location"), (filters or {}).get("industry")) if x)
    looked_elsewhere = bool(registration) and not registration.get("match")
    reason = f" ({registration['error']})" if looked_elsewhere and registration.get("error") else ""
    where = "on Companies House or in public sources" if looked_elsewhere else "on Companies House"
    hidden_closed, hidden_by_filters = info.get("hidden_closed") or [], info.get("hidden_by_filters") or []
    close = [m for m in matches if m.get("close_match")]

    if used and not close:
        what = "matches" if not matches else "closely matches"
        out.append(("warning", f"No company named {name} {what} your filters ({safe(used)}). Companies House records "
                               "the registered office and official industry codes, which can differ from where a "
                               "company works or what it sells. Try removing a filter, or type the company's website."))
    elif info.get("spelling") and matches:
        out.append(("info", f'No company matches {name} exactly. Did you mean "{safe(info["spelling"].upper())}"? '
                            f"It's listed first. {EMPTY_TIP}"))
    elif info.get("nearest"):
        out.append(("warning", f"No close match for {name} {where}{reason}. These are the nearest names on "
                               f"Companies House; only pick one if you're sure. {EMPTY_TIP}"))
    elif not matches and not hidden_closed:
        out.append(("warning", f"No company found for {name} {where}{reason}. {EMPTY_TIP}"))
    elif matches and all((m.get("status") or "active") != "active" for m in matches):
        out.append(("info", f"Only closed companies match this name. {TIP}"))
    elif matches and not close:
        out.append(("warning", f"No close match for {name} {where}{reason}. Only pick one below if you're sure. {TIP}"))

    if hidden_closed:
        one = len(hidden_closed) == 1
        lead = (f"No active company found for {name}; only closed ones match" if not close
                else f"{len(hidden_closed)} closed {'company' if one else 'companies'} with this name "
                     f"{'is' if one else 'are'} hidden")
        out.append(("info", f"{lead}: {_names(hidden_closed)}. Turn on 'Include dissolved companies' in Filters "
                            "to see them."))
    if hidden_by_filters:
        one = len(hidden_by_filters) == 1
        out.append(("info", f"Your filters ({safe(used)}) hide {len(hidden_by_filters)} other "
                            f"{'company' if one else 'companies'} with this name: {_names(hidden_by_filters)}. "
                            "Remove a filter to see them."))
    return out


def pick_company():
    """
    One card per Companies House match. 'Research this company' is the only way to start research
    (the name and card aren't clickable). Once clicked, the list collapses and the live progress
    shows straight under the search bar; if research can't start or fails, the list comes back.
    """
    matches, typed = st.session_state.get("matches"), st.session_state.get("typed")
    if matches is None:
        return
    chosen = st.session_state.pop("chosen", None)
    if chosen and run_report(chosen):
        return
    registration = st.session_state.get("registration")
    if registration and registration["match"]:
        found = registration["match"]
        st.success(f'**{safe(found["registered_as"]["brand"])}** is registered as **{safe(found["name"])}** '
                   f'(company {found["company_number"]}), as stated on [{safe(found["registered_as"]["source_title"])}]'
                   f'({found["registered_as"]["source"]}).', icon=":material/verified:")
    for kind, message in search_messages(typed, matches, registration, st.session_state.get("search_info"),
                                         st.session_state.get("filters")):
        (st.warning if kind == "warning" else st.info)(message, icon=":material/search_off:")
    if not matches:
        return
    st.markdown("##### Which company did you mean?")
    filters = st.session_state.get("filters") or {}
    used = " · ".join(x for x in (filters.get("location"), filters.get("industry")) if x)
    st.caption("Biggest first. Size is a guide from the accounts each company files, not a staff count. "
               "Not the right one? Search by its 8-digit company number."
               + (f" Filtered by: {safe(used)}." if used else ""))
    typed_domain = domain_of(typed) if report.looks_like_website(typed) else None
    for m in matches:
        with st.container(border=True, key=f"wn_box_pick_{m['company_number']}"):
            text, button = st.columns([4, 1.4], vertical_alignment="center")
            text.html(ui.picker_card(m, typed_domain))
            closed = (m.get("status") or "active") != "active"
            if button.button("Research this company", key=f"pick_{m['company_number']}",
                             type="secondary" if closed else "primary", use_container_width=True):
                st.session_state["chosen"] = m
                st.rerun()   # redraw without the list, with the live progress under the search bar


def scroll_to(selector, name):
    """Smoothly scroll the page to an element (a tiny script; the box holding it is hidden by the CSS)."""
    with st.container(key=f"wn_scroll_{name}"):
        st.html(ui.scroll_script(selector), unsafe_allow_javascript=True)


def go_back_to_list():
    """'Choose a different company': bring back the list the report was picked from."""
    st.session_state["matches"] = st.session_state.pop("last_matches")
    for key in ("report", "email", "emails", "sample"):
        st.session_state.pop(key, None)


def run_report(choice):
    """
    Make the report for a chosen company, with the live progress card. Returns True when research started
    and the report is ready (the page then reloads), False if it couldn't start or failed.
    Only fresh research counts towards today's limits, counted as it starts; the sample and cached
    companies are free, and a failed attempt is given back.
    """
    # The brand box wins (e.g. "The AA" for AUTOMOBILE ASSOCIATION DEVELOPMENTS LIMITED); a company number
    # typed in the search bar is swapped for the official name inside report.research_company
    typed = st.session_state.get("brand") or choice.get("typed") or st.session_state["typed"]
    offer = st.session_state.get("offer") or current_offer()
    fresh = cached_report(report_id(choice["company_number"], typed, offer)) is None
    if fresh:
        allowed, reason = usage.live_search_allowed(visitor_id(), owner=is_owner())
        if not allowed:
            # Remembered, so the card (and its sign-up form) stays on the page until the visitor signs up or moves on
            st.session_state["limit_reason"] = reason
            st.rerun()
        usage.record_live_search(visitor_id())     # counted now, as the research starts (the owner adds to the total)
    with st.container(key="wn_progress"):
        on_step = live_progress(choice["name"])
    scroll_to(".st-key-wn_progress", "progress")
    try:
        r = make_report(choice["company_number"], typed, offer, on_step)
    except AllModelsBusy:
        give_back(fresh)
        st.error(f"The AI couldn't write the report right now (all models are busy). The research is saved for "
                 f"{settings.TAVILY_CACHE_HOURS} hours, so trying again in a few minutes won't use search credits.",
                 icon=":material/hourglass_top:")
        return False
    except Exception as e:
        give_back(fresh)
        friendly_error(e)
        return False
    if st.session_state.get("matches"):
        st.session_state["last_matches"] = st.session_state["matches"]   # for 'Choose a different company'
    st.session_state.update(report=r, matches=None, sample=False, scroll_to_report=True)
    st.session_state.pop("email", None)
    st.session_state.pop("emails", None)
    st.rerun()
    return True


def give_back(fresh):
    """A failed fresh search doesn't use up one of the visitor's free searches."""
    if fresh:
        usage.undo_live_search(visitor_id())


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def show_contact(r):
    """Who to contact, with a LinkedIn people search (we only build the link)."""
    with st.container(border=True, key="wn_box_contact"):
        st.html(f'<div class="wn-card wn-card-head">'
                f'<h4>{ui.icon("person_search")}Who to contact</h4>{ui.role_html(r)}</div>')
        role = r.get("suggested_role")
        if role:
            brand = (r["profile"].get("brand") or {}).get("value") or r["company"]["name"]
            st.link_button(f"Find {role} at {brand} on LinkedIn", ui.linkedin_search_url(role, brand),
                           icon=":material/open_in_new:", use_container_width=True)


def show_email(r, by_id):
    """The email is written only when asked, so we don't spend AI time on companies we skip."""
    if st.session_state.pop("scroll_to_email", False):
        scroll_to(".st-key-wn_box_email", "email")
    with st.container(border=True, key="wn_box_email"):
        st.html(f'<div class="wn-card wn-card-head">'
                f'<h4>{ui.icon("mail")}Outreach email</h4></div>')
        if r["not_worth_contacting"]:
            st.caption("No email: this company isn't worth contacting.")
            return
        button, choose = st.columns([2, 3], vertical_alignment="center")
        clicked = button.button("Create email for this company", type="primary", use_container_width=True)
        persona = choose.segmented_control("Who is it for?", list(settings.EMAIL_PERSONAS), key="wn_persona",
                                           default=settings.DEFAULT_PERSONA, label_visibility="collapsed")
        persona = persona or settings.DEFAULT_PERSONA
        if r["fit_score"] <= report.LOW_FIT_SCORE:
            st.caption(report.LOW_FIT_NOTE)
        if clicked:
            create_email(r, persona)
        # One email per persona: switching back shows the one already written (free)
        e = st.session_state.setdefault("emails", {}).get(persona)
        st.session_state["email"] = e   # the email the downloads include
        if e:
            show_email_text(e, by_id)


def create_email(r, persona):
    saved = r.get("saved_email")
    if saved and saved.get("persona", settings.DEFAULT_PERSONA) == persona:
        email = saved                       # the sample's saved email: no AI needed
    else:
        with st.spinner(f"Writing the email for the {persona}…"):
            try:
                email = make_email(r, persona)
            except AllModelsBusy:
                st.error("The AI couldn't write the email right now (all models are busy). The report is safe; "
                         "try again in a few minutes.", icon=":material/hourglass_top:")
                return
            except Exception as e:
                friendly_error(e)
                return
    st.session_state.setdefault("emails", {})[persona] = email
    st.session_state["email"] = email
    st.rerun()   # redraw so the downloads at the top include the new email


def show_email_text(e, by_id):
    for w in e["warnings"]:
        if w != report.LOW_FIT_NOTE:   # already shown beside the button
            st.warning(safe(w))
    st.markdown(f"**Subject:** {safe(e['subject'])}")
    st.code(e["body"], language=None, wrap_lines=True)
    st.html(f'<div class="wn-quiet">{e["word_count"]} words · opening trigger '
            f'{ui.cite(e["trigger_sources"], by_id) or "none"}</div>')
    # The LinkedIn note and call opener come from the same AI request as the email
    if e.get("linkedin_note"):
        st.html(f'<div class="wn-outreach-label">{ui.icon("person_add")}LinkedIn connection note '
                f'<span class="wn-quiet">· {len(e["linkedin_note"])}/{settings.LINKEDIN_NOTE_MAX_CHARS} characters</span></div>')
        st.code(e["linkedin_note"], language=None, wrap_lines=True)
    if e.get("call_opener"):
        st.html(f'<div class="wn-outreach-label">{ui.icon("call")}Call opener</div>')
        st.code(e["call_opener"], language=None, wrap_lines=True)
    if e.get("ai_model"):
        st.html(ui.model_note(e["ai_model"]))


def show_behind_the_scenes(r):
    with st.expander("Behind the scenes: code checks and timings"):
        st.markdown("**Code checks** (what code changed in the AI's answer)")
        st.markdown("\n".join(f"- {safe(c)}" for c in r["checks"]) or "None needed.")
        if r.get("timings"):
            st.markdown("**Time taken:** " + " · ".join(f"{k} {v}s" for k, v in r["timings"].items()))
        email = st.session_state.get("email") or {}
        models = [ui.model_details(r.get("ai_model"), "Report"), ui.model_details(email.get("ai_model"), "Email")]
        if any(models):
            st.markdown("**AI model:**\n" + "\n".join(f"- {safe(m)}" for m in models if m))
        if is_owner():
            show_usage_totals()


def show_usage_totals():
    """Owner only: today's paid API calls and live searches."""
    t = usage.today_totals()
    searches = usage.searches_today()
    gemini = ", ".join(f"{model}: {n}" for model, n in t["gemini"].items()) or "none"
    st.markdown(
        "**Today's usage** (owner only)\n"
        f"- Live searches: {searches['total']} of {settings.TOTAL_LIVE_SEARCHES_PER_DAY}\n"
        f"- Tavily: {t['tavily_searches']} searches, {t['tavily_page_reads']} pages read, "
        f"about {t['tavily_credits']} credits\n"
        f"- Gemini requests: {gemini}\n"
        f"- Answers reused from the cache (free): {t['cached']}")


def report_bar(r):
    """'← Back to home' on the left; 'Download PDF' and 'Download CSV' on the right.
    The downloads include the email once it has been created."""
    email = st.session_state.get("email")
    name = "whynow-" + "".join(c if c.isalnum() else "-" for c in exports.company_name(r).lower()).strip("-")
    left, right = st.columns([1, 1], vertical_alignment="center")
    with left, st.container(key="wn_report_links", horizontal=True, vertical_alignment="center", gap="medium"):
        st.html(ui.back_link())
        if st.session_state.get("last_matches") and not st.session_state.get("sample"):
            if st.button("Choose a different company", key="wn_choose_again", type="tertiary",
                         icon=":material/list:"):
                go_back_to_list()
                st.rerun()
    with right, st.container(key="wn_downloads", horizontal=True, horizontal_alignment="right", gap="small"):
        st.download_button("Download PDF", exports.report_to_pdf(r, email), file_name=f"{name}.pdf",
                           mime="application/pdf", icon=":material/picture_as_pdf:")
        st.download_button("Download CSV", exports.report_to_csv(r, email), file_name=f"{name}.csv",
                           mime="text/csv", icon=":material/table_view:")


def email_page(r):
    """'Sample email' (from the menu or a ?sample=paddle&show=email link): the heading, then the email card."""
    by_id = {s["id"]: s for s in r["all_sources"]}
    name = exports.company_name(r)
    st.html(f'{ui.back_link()}<div class="wn-page-head"><h1>Sample email</h1>'
            f'<p>A real outreach email WhyNow wrote for {ui.esc(name)}, saved {ui.esc(r.get("saved_on", ""))}. '
            f'It opens with a sourced reason to reach out now.</p></div>')
    show_email(r, by_id)
    if st.button(f"See the full {name} report", key="wn_full_report", icon=":material/description:"):
        st.session_state.pop("email_page", None)
        st.rerun()


def show_report(r):
    if st.session_state.get("email_page") and st.session_state.get("sample"):
        email_page(r)
        return
    by_id = {s["id"]: s for s in r["all_sources"]}
    if st.session_state.pop("scroll_to_report", False):
        scroll_to(".st-key-wn_report_links", "report")   # the top of the report: its 'Back to home' row
    report_bar(r)
    note = r.get("ownership_note")
    if note:   # e.g. Cazoo → MOTORS.CO.UK LIMITED: the profile may describe the former business
        st.warning(f'{safe(note["text"])} The former company, [{safe(note["former"])}]({note["former_source"]}), '
                   "is closed. The founded date and status come from Companies House.", icon=":material/swap_horiz:")
    if st.session_state.get("sample"):
        st.info(f"Saved example from {r.get('saved_on', 'an earlier run')}. "
                "Search above to research any UK company live.", icon=":material/history:")

    with st.container(key="wn_overview"):   # the CSS makes both cards the same height
        left, right = st.columns([2, 1])
        left.html(ui.banner(r, by_id))
        right.html(ui.profile_card(r, by_id))
    for w in r["warnings"]:
        if w.startswith(report.NEWS_UNAVAILABLE):
            st.warning(safe(w), icon=":material/cloud_off:")
        else:
            st.caption(safe(w))
    st.html(ui.stats_row(r, by_id))
    if r.get("more_about"):   # closed by default, directly under the overview and key numbers
        with st.expander(f"More about {exports.company_name(r)}", expanded=False, key="wn_more_about",
                         icon=":material/expand_circle_down:"):
            st.html(ui.more_about_cards(r, by_id))

    left, right = st.columns([3, 2])
    left.html(ui.fit_card(r, by_id))
    with left, st.container(key="wn_scored", horizontal=True, vertical_alignment="center"):
        st.html(ui.offer_line(r))
        st.button("(change)", key="wn_change_offer", type="tertiary", on_click=open_offer_box)
    with right:
        show_contact(r)

    st.html(ui.signals_card(r, by_id))
    st.html(ui.news_card(r, by_id))
    st.html(ui.not_found_card(r))
    st.html(ui.sources_card(r))
    if r.get("ai_model"):
        st.html(ui.model_note(r["ai_model"]))
    show_email(r, by_id)
    show_behind_the_scenes(r)


# ---------------------------------------------------------------------------
# Research a list (batch mode)
# ---------------------------------------------------------------------------
def batch_page():
    """Upload a CSV of up to 10 companies, research them one by one, then see them ranked by fit."""
    st.html(ui.back_link())
    st.html(f'<div class="wn-card wn-card-head"><h4>{ui.icon("format_list_bulleted")}Research a list</h4></div>')
    st.caption(f"Upload a CSV with up to {settings.BATCH_MAX_COMPANIES} companies: one per row, as names or websites "
               "(a column called company or website is used if there is one). Websites find the right company fastest.")
    st.warning(f"This uses more API credits: about {settings.TAVILY_CREDITS_PER_REPORT} Tavily credits and 1 Gemini "
               f"request per company, so a list of {settings.BATCH_MAX_COMPANIES} uses about "
               f"{settings.TAVILY_CREDITS_PER_REPORT * settings.BATCH_MAX_COMPANIES} Tavily credits and "
               f"{settings.BATCH_MAX_COMPANIES} Gemini requests. Companies researched in the last "
               f"{settings.REPORT_CACHE_HOURS} hours are free.", icon=":material/warning:")
    upload = st.file_uploader("Your list (CSV)", type=["csv"], key="wn_batch_file")
    if upload is not None:
        names, left_out, problem = batch.read_upload(upload.getvalue())
        if problem:
            st.warning(problem, icon=":material/error:")
        else:
            if left_out:
                st.caption(f"Only the first {settings.BATCH_MAX_COMPANIES} are used ({left_out} left out).")
            st.html('<div class="wn-quiet">' + " · ".join(ui.esc(n) for n in names) + "</div>")
            if st.button(f"Start research ({len(names)} {'company' if len(names) == 1 else 'companies'})",
                         type="primary", icon=":material/play_arrow:"):
                run_batch(names)
    if st.session_state.get("batch_rows"):
        show_batch_results()


def batch_report(match, typed, offer, box):
    """One company in 'Research a list': from the cache if possible; a fresh one counts towards today's total."""
    fresh = cached_report(report_id(match["company_number"], typed, offer)) is None
    r = make_report(match["company_number"], typed, offer, live_progress(match["name"], box))
    if fresh:
        usage.record_live_search(visitor_id())
    return r


def run_batch(names):
    """Research each company in turn with live progress (the work itself is in batch.research_list)."""
    offer = current_offer()
    overall = st.progress(0.0)
    box = st.empty()
    rows, reports = batch.research_list(
        names,
        find=find_companies,
        make=lambda match, typed: batch_report(match, typed, offer, box),
        company_name=exports.company_name,
        employees=lambda r: exports._value(r, "headcount"),
        friendly_errors=(ch.CompaniesHouseError, AIError),
        on_company=lambda n, typed: overall.progress(n / len(names), text=f"{n + 1} of {len(names)}: {typed}"),
        find_registered=lambda typed: find_registered(typed)["match"],   # e.g. Gousto → SCA INVESTMENTS LIMITED
    )
    overall.progress(1.0, text=f"Done: {len(names)} of {len(names)}")
    box.empty()
    st.session_state["batch_rows"] = rows
    st.session_state["batch_reports"] = reports


def show_batch_results():
    import pandas as pd
    rows = st.session_state["batch_rows"]
    table = pd.DataFrame([{
        "Company": row["company"],
        "Fit score": f"{row['fit_score']}/10" if row["fit_score"] is not None else "—",
        "Employees": f"{row['employees']:,}" if row["employees"] else "—",
        "Top reason to reach out": row["top_reason"] or ("—" if row["fit_score"] is not None else row["status"]),
        "Report": f"./?report={row['report_id']}" if row["report_id"] else "",
    } for row in rows])
    st.markdown("##### Ranked by fit")
    st.dataframe(table, hide_index=True, use_container_width=True, column_config={
        "Report": st.column_config.LinkColumn(display_text="View report"),
    })
    reports = st.session_state.get("batch_reports") or []
    if reports:
        st.download_button("Download all as CSV", exports.rows_to_csv([exports.csv_row(r) for r in reports]),
                           file_name="whynow-list.csv", mime="text/csv", icon=":material/table_view:", type="primary")


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(page_title=f"{settings.APP_NAME} · {settings.APP_LABEL}",
                       page_icon=":material/bolt:", layout="wide")
    st.html(ui.css())
    search_from_link()
    open_sample_from_link()
    page_is_home = not (st.session_state.get("batch_mode") and is_owner()) and "report" not in st.session_state \
        and st.session_state.get("matches") is None
    st.html(ui.announcement())
    st.html(ui.nav(home=page_is_home, active=current_menu_page()))
    st.html(ui.nav_script(), unsafe_allow_javascript=True)
    if owner_link_opened():
        owner_login()            # near the top, so it's easy to find
    if st.session_state.get("batch_mode") and is_owner() and "report" not in st.session_state:
        batch_page()
    elif "report" in st.session_state or st.session_state.get("matches") is not None:
        with st.container(key="wn_band"):   # the same search bar on a slim dark band, above the picker or report
            search_form()
        limit_card_if_reached()
        pick_company()
        if "report" in st.session_state:
            show_report(st.session_state["report"])
    else:
        landing()
    site_footer()

main()
