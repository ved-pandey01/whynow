"""
Tests for the site design (3 Dec 2026): the home page sections use real content only, every button goes
somewhere real, the colours pass WCAG AA contrast, and the stylesheet can't be dropped by Streamlit. Offline.
"""

import re
from pathlib import Path

import pytest

from whynow import settings
from whynow.ui import components as ui

ROOT = Path(__file__).resolve().parent.parent
CSS = ui.CSS_FILE.read_text()


def token(name):
    return re.search(rf"--{name}:\s*(#[0-9A-Fa-f]{{6}})", CSS).group(1)


def contrast(a, b):
    def lum(hex_colour):
        rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --- Colours ----------------------------------------------------------------------------------
@pytest.mark.parametrize("text, background", [
    ("ink", "page"), ("muted", "page"), ("ink", "card"), ("muted", "card"), ("ink", "lavender"), ("muted", "lavender"),
    ("link", "page"), ("link", "card"), ("link", "tint"), ("on-dark", "navy"), ("on-dark-muted", "navy"),
    ("on-dark-muted", "navy-2"), ("ink", "emerald"), ("green", "green-bg"), ("amber", "amber-bg"), ("red", "red-bg"),
    ("green", "card"), ("amber", "card"), ("red", "card"),
])
def test_text_colours_pass_wcag_aa(text, background):
    assert contrast(token(text), token(background)) >= 4.5, (text, background)


def test_requested_colours_are_used():
    assert token("page").upper() == "#F7F8FC" and token("ink").upper() == "#0B1430"
    assert token("lavender").upper() == "#E4E7FB" and token("emerald").upper() == "#34D399"


def test_stylesheet_has_no_angle_bracket():
    """Real problem: a comment mentioning an svg tag made Streamlit drop the whole stylesheet (an unstyled page)."""
    assert "<" not in CSS


def test_one_type_scale_and_8px_spacing():
    assert "--f-head: 'Inter'" in CSS and "--f-body: 'Inter'" in CSS and "--f-display: 'Inter Tight'" in CSS
    spaces = re.findall(r"--s\d+:\s*(\d+)px", CSS)
    assert spaces and all(int(x) % 8 == 0 for x in spaces)


# --- Real content only --------------------------------------------------------------------------
def test_proof_numbers_match_the_readme():
    readme = (ROOT / "README.md").read_text()
    assert "15 of 15 companies matched, 0 unsourced claims, about 45 seconds per report" in readme
    assert f"tests-{settings.TEST_COUNT}%20passing" in readme      # keep TEST_COUNT and the badge in step
    out = ui.proof()
    for number in ("About 45s", "15 of 15", ">0<", f">{settings.TEST_COUNT}<"):
        assert number in out


def test_what_you_get_cards_are_complete():
    out = ui.what_you_get()
    assert out.count('class="wn-offer-card"') == 4
    for card in settings.WHAT_YOU_GET:
        assert len(card["bullets"]) == 4 and card["pill"] and card["best_for"]
        assert ui.esc(card["title"]) in out
    assert "lorem" not in out.lower() and "ipsum" not in out.lower()


def test_every_home_page_button_goes_somewhere_real():
    hrefs = re.findall(r'href="([^"]+)"', ui.nav() + ui.what_you_get() + ui.showcase() + ui.footer() + ui.announcement())
    assert hrefs and "#" not in hrefs
    for href in hrefs:
        if href.startswith("app/static/"):
            assert (ROOT / "static" / href.split("/")[-1]).exists(), href
        else:
            assert href.startswith(("https://", "./", "#search", "#what-you-get", "#showcase", "#proof", "mailto:")), href
    for anchor in ("what-you-get", "showcase", "proof"):
        assert f'id="{anchor}"' in ui.what_you_get() + ui.showcase() + ui.proof()


def test_showcase_pictures_and_sample_pdf_exist():
    for _, file, alt in settings.SHOWCASE["slides"]:
        assert (ROOT / "static" / file).stat().st_size > 10_000 and alt
    assert (ROOT / "static" / Path(settings.SAMPLE_PDF_LINK).name).read_bytes().startswith(b"%PDF")
    assert "enableStaticServing = true" in (ROOT / ".streamlit" / "config.toml").read_text()


def test_carousel_needs_no_script():
    out = ui.showcase()
    assert "<script" not in out and out.count('type="radio"') == 3 and out.count('class="wn-dot"') == 3


def test_footer_has_the_requested_links():
    out = ui.footer()
    for url in (settings.PORTFOLIO_URL, settings.AUTHOR_LINKEDIN, settings.AUTHOR_GITHUB, settings.REPO_URL,
                settings.BOOK_CALL_URL, settings.LIVE_APP_URL):
        assert f'href="{url}"' in out
    assert f"© {settings.COPYRIGHT_YEAR} Ved Prakash Pandey" in out
    assert 'aria-label="LinkedIn"' in out and 'aria-label="GitHub"' in out


def test_nav_script_has_no_angle_bracket_and_opens_outside_links_in_a_new_tab():
    script = ui.nav_script()
    inside = script[script.index("<script>") + len("<script>"):-len("</script>")]
    assert "<" not in inside and "w.open(" in inside


def test_footer_has_email_above_book_a_call_and_an_email_icon():
    out = ui.footer()
    contact = out[out.index("<h4>Contact</h4>"):]
    assert contact.index('href="mailto:vedpandey0108@gmail.com"') < contact.index(">Book a call<")
    assert 'aria-label="Email"' in out and "wn-ico-mail" in out
    assert "target=\"_blank\"" not in contact.split(">Book a call<")[0].split("mailto:")[1][:80]   # opens the email app


def test_sample_menu_lists_all_three_samples():
    out = ui.nav()
    menu = out[out.index("<summary>Samples"):]
    menu = menu[:menu.index("</details>")]
    assert '<div class="wn-drop-head">Sample reports</div>' in menu
    for name, key in (("Paddle", "paddle"), ("Cognism", "cognism"), ("Darktrace", "darktrace")):
        assert f'href="./?sample={key}" target="_self">{name}<' in menu
    assert "Full report" not in menu
    assert menu.index("Darktrace<") < menu.index('wn-drop-divider') < menu.index(">Sample email<") < menu.index(">Sample PDF<")


def test_start_research_focuses_the_search_bar():
    script = ui.nav_script()
    assert "'#search'" in script and ".st-key-wn_company input" in script and "focus(" in script


def test_lighter_headings_smaller_hero_and_rounded_panels():
    """Headings: Inter semi-bold, normal spacing, navy (section 48px, page titles 44px, cards 28px). The hero 'WhyNow'
    stays Inter Tight extra-bold, 30% smaller than the 77px before."""
    def rule(selector):
        return CSS.split(selector + " {")[1].split("}")[0]
    for selector, size, spacing in ((".stApp .wn-section h2", "--t-48", "-0.01em"), (".stApp .wn-page-head h1", "--t-44", "-0.01em"),
                                    (".wn-name", "--t-44", "-0.01em"), (".stApp .wn-offer-card h3", "--t-28", "0")):
        body = rule(selector)
        assert "font-weight: 600" in body and f"letter-spacing: {spacing};" in body and size in body, selector
    assert "letter-spacing: -0.01em" in rule(".stApp .wn-hero-headline")      # big headings: about -1%
    assert "font-weight: 600" in CSS.split(".wn-faq-item > summary {")[1].split("}")[0]
    hero = rule(".stApp .wn-hero-title")
    assert "var(--f-display)" in hero and "calc(var(--t-96) * 0.56)" in hero and "font-weight: 800" in hero
    assert "--panel-gap: 24px" in CSS and "--r-panel: 28px" in CSS
    assert "border-radius: var(--r-panel)" in rule(".st-key-wn_hero::before, .st-key-wn_hero::after, .st-key-wn_band::before")


def test_simple_hero_headline_description_and_glass_grid():
    out = ui.hero()
    assert out.index("wn-hero-headline") < out.index("wn-hero-desc")
    headline = CSS.split(".stApp .wn-hero-headline {")[1].split("}")[0]
    assert "var(--t-56)" in headline and "white-space: nowrap" in headline       # one line on desktop
    desc = CSS.split(".stApp .wn-hero-desc {")[1].split("}")[0]
    assert "var(--t-20)" in desc and "font-weight: 400" in desc and "max-width: 1000px" in desc
    grid = [r for r in CSS.split(".st-key-wn_hero::after {")[1:] if "background-image" in r.split("}")[0]][0].split("}")[0]
    assert "display: block" in grid and "rx='36'" in grid and "stroke-opacity='0.24'" in grid   # faint glass squares
    assert not hasattr(ui, "hero_art") and "wn-glass" not in CSS                 # no tile, no logo in the hero


def test_the_small_row_sits_just_below_the_hero():
    from pathlib import Path
    app = (Path(__file__).resolve().parent.parent / "app.py").read_text()
    landing = app[app.index("def landing():"):]
    landing = landing[:landing.index("\n\n\ndef ")]
    assert 'below = st.container(key="wn_below_hero")' in landing and "row_box=below" in landing
    assert "justify-content: center" in CSS.split(".st-key-wn_below_hero .st-key-wn_quickrow {")[1].split("}")[0]
    tools = app[app.index('st.container(key="wn_tools")'):]
    tools = tools[:tools.index("sample = load_sample()")]
    assert "search_filters()" in tools and "offer_box()" in tools          # inside the hero, under the search bar
    row = app[app.index('st.container(key="wn_quickrow"'):]
    row = row[:row.index("if tried:")]
    assert row.index("searches_left_line") < row.index("try_chips()")       # below the hero
    assert "search_filters()" not in row and "offer_box()" not in row


def test_panels_open_inside_the_hero_and_the_offer_is_renamed():
    tools = CSS.split(".st-key-wn_tools summary {")[1].split("}")[0]
    assert "position: absolute" in tools                                    # the two links share one row
    assert "position: absolute" not in CSS.split('.st-key-wn_tools [data-testid="stExpanderDetails"] {')[1].split("}")[0]
    assert settings.OFFER_LABEL == "Tailor report"
    assert settings.OFFER_HINT == ("Tell us what you do or why you're researching, and we'll tailor the fit score "
                                   "and email to it.")
    for text in (settings.OFFER_LABEL, settings.OFFER_BOX_LABEL, settings.OFFER_HINT, ui.hero()):
        assert "sell" not in text.lower()                                   # no 'sell' anywhere in the hero


def test_gentle_hero_motion_that_respects_reduce_motion():
    assert "animation: wn-glow-drift 20s" in CSS and "animation: wn-light-pass" in CSS
    reduced = CSS.split("@media (prefers-reduced-motion: reduce) {\n  .st-key-wn_hero::before")[1].split("} }")[0]
    assert reduced.count("animation: none") == 2                               # the glow and the light both stop
    grid = [r for r in CSS.split(".st-key-wn_hero::after {")[1:] if "background-image" in r.split("}")[0]][0]
    assert "mask-composite: add" in grid.split("@keyframes")[0]


def test_the_page_youre_on_is_highlighted_in_the_samples_menu():
    out = ui.nav(active="./?sample=cognism")
    assert '<details class="wn-menu is-active"><summary>Samples' in out
    assert '<a aria-current="page" class="is-current" href="./?sample=cognism"' in out
    assert out.count('aria-current="page"') == 2          # the dropdown and the phone menu
    assert "is-active" not in ui.nav()


def test_wording_is_for_everyone_not_only_sdrs():
    site = " ".join([ui.hero(), ui.what_you_get(), ui.faq(), ui.footer_brand(), ui.nav(), ui.showcase()])
    assert "SDR" not in site.replace("SDR teams research accounts", "")   # the default offer is a feature, kept
    assert settings.FOOTER_TAGLINE == ("Know the fit. Know the moment. Research any UK company in under a minute. "
                                       "Built by Ved Prakash Pandey.")
    assert ui.esc(settings.FOOTER_TAGLINE) in ui.footer_brand()


def test_privacy_popup_opens_from_the_consent_line():
    out = ui.privacy_popup()
    assert 'id="privacy-note"' in out and 'href="mailto:vedpandey0108@gmail.com"' in out and ">Close<" in out
    assert ".wn-modal:target { display: flex; }" in CSS


def test_announcement_is_about_a_public_feature():
    """'Research a list' is owner-only on the live demo, so the announcement mustn't promise it to visitors."""
    assert "list" not in settings.ANNOUNCEMENT[0].lower()


def test_inside_every_report_heading_is_smaller_with_a_grey_line():
    out = ui.what_you_get()
    assert '<h2>Inside every report</h2><p class="wn-section-sub">Four things you get from a single search.</p>' in out
    assert 'class="wn-section-head smaller"' in out and "What you get</h2>" not in out
    assert "calc(var(--t-48) * 0.7)" in CSS.split(".stApp .wn-section .wn-section-head.smaller h2 {")[1].split("}")[0]
    assert "color: var(--muted)" in CSS.split(".wn-section-sub {")[1].split("}")[0]


def test_fit_scoring_card_wording_and_less_space_above_inside_every_report():
    card = next(c for c in settings.WHAT_YOU_GET if c["title"] == "Fit scoring")
    assert card["line"] == "An ICP fit score against your goals, with the reasons behind it."
    assert "Tailored to you" in card["bullets"] and "Scored against your own offer" not in card["bullets"]
    assert ".wn-section:has(> #what-you-get) { margin-top: var(--s6); }" in CSS      # 48px instead of 96px
