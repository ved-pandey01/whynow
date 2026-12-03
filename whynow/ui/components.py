"""
components.py — small pieces of the page, each returned as HTML text.

Safety: everything we fetched from the internet (headlines, names, descriptions)
goes through esc() before it's put into HTML, so a web page title can never add
code to our page. Links only allow http(s) addresses.
"""

import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

from whynow import settings

CSS_FILE = Path(__file__).with_name("style.css")

# Signal type → (label, Material icon name)
SIGNALS = {
    "hiring_sales": ("Hiring for sales", "person_add"),
    "funding": ("Funding", "payments"),
    "headcount_growth": ("Growing team", "trending_up"),
    "headcount_decline": ("Shrinking team", "trending_down"),
    "new_sales_leader": ("New sales leader", "military_tech"),
    "expansion": ("Expansion", "public"),
    "layoffs": ("Layoffs or cost-cutting", "warning"),
    "new_director": ("New director", "badge"),
}
WARNING_SIGNALS = {"layoffs", "headcount_decline"}
GROWTH_SIGNALS = {"headcount_growth", "funding", "expansion", "hiring_sales"}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def esc(text):
    """Make fetched text safe to put inside HTML."""
    return html.escape(str(text if text is not None else ""), quote=True)


def safe_url(url):
    """Only allow normal web links; anything else becomes a dead link."""
    url = str(url or "").strip()
    if url and not url.startswith(("http://", "https://")) and "." in url and " " not in url:
        url = "https://" + url   # e.g. 'www.paddle.com'
    return esc(url) if url.startswith(("http://", "https://")) else "#"


def link(url, text):
    return f'<a href="{safe_url(url)}" target="_blank" rel="noopener noreferrer">{esc(text)}</a>'


def icon(name):
    return f'<span class="icon" aria-hidden="true">{esc(name)}</span>'


def clean_title(title):
    """Drop our internal tags, e.g. '[expansion] Paddle opens…' → 'Paddle opens…'."""
    return re.sub(r"^\[\w+\]\s*", "", title or "")


def cite(ids, by_id):
    """Small clickable source tags: S1 S4."""
    return "".join(f'<a class="wn-cite" href="{safe_url(by_id[i]["url"])}" target="_blank" '
                   f'rel="noopener noreferrer" title="{esc(clean_title(by_id[i]["title"]))}">{esc(i)}</a>'
                   for i in ids if i in by_id)


def fact_cite(fact, by_id):
    return cite([fact["source"]], by_id) if fact and fact.get("source") else ""


def bullets(claims, by_id, empty="Nothing found."):
    if not claims:
        return f'<p class="wn-empty">{esc(empty)}</p>'
    return "<ul>" + "".join(f"<li>{esc(c['text'])}{cite(c['sources'], by_id)}</li>" for c in claims) + "</ul>"


def card(title, icon_name, body):
    return f'<div class="wn-card"><h4>{icon(icon_name)}{esc(title)}</h4>{body}</div>'


def css():
    return f"<style>{CSS_FILE.read_text()}</style>"


# ---------------------------------------------------------------------------
# Site: announcement bar, navigation, hero, home page sections and footer
# ---------------------------------------------------------------------------
HOME_URL = "./"   # the home page without "?sample=…"; loading it starts fresh, so the report is cleared
SAMPLE_URL = settings.SAMPLE_LINK   # opens the saved sample report


def a(href, text, cls=None, new_tab=None):
    """A link. Outside links open in a new tab; links within WhyNow stay in this tab."""
    outside = href.startswith("http")
    tab = new_tab if new_tab is not None else outside
    target = ' target="_blank" rel="noopener noreferrer"' if tab else ' target="_self"'
    url = safe_url(href) if outside else esc(href)
    css_class = f' class="{cls}"' if cls else ""
    return f'<a{css_class} href="{url}"{target}>{text}</a>'


def logo_mark():
    """WhyNow's own mark: 'WHYNOW' in a wide geometric face, navy, inside an emerald pill."""
    return f'<span class="wn-logo-mark" aria-label="{esc(settings.APP_NAME)}">{esc(settings.APP_NAME.upper())}</span>'


def announcement():
    """A thin lavender line above the navigation, about one real, public feature."""
    text, href = settings.ANNOUNCEMENT
    label = (f'<span class="wn-long">{esc(text)}</span><span class="wn-short">{esc(settings.ANNOUNCEMENT_SHORT)}</span>'
             ' <span aria-hidden="true">→</span>')
    return f'<div class="wn-announce">{a(href, label)}</div>'


# Icons are drawn by CSS (style.css, ".wn-ico-…"): Streamlit removes <svg> from page HTML, but keeps CSS
def ico(name):
    return f'<span class="wn-ico wn-ico-{name}" aria-hidden="true"></span>'


CHEVRON = ico("chevron")
SEARCH_ICON = ico("search")
MENU_ICON = ico("menu")
LINKEDIN_ICON = ico("linkedin")
GITHUB_ICON = ico("github")
MAIL_ICON = ico("mail")
CALENDAR_ICON = ico("calendar")


def nav_menus(home=True):
    """The menu items and their links. Section links only work on the home page, so elsewhere they go home."""
    section = (lambda anchor: anchor) if home else (lambda anchor: HOME_URL)
    return [
        ("Product", [("What you get", section("#what-you-get")), ("See it in action", section("#showcase")),
                     ("Results", section("#proof"))]),
        ("How it works", [("Step-by-step guide", settings.DOCS_URL), ("README", settings.README_URL)]),
        # (label, None) is a small heading; ("", None) is a divider
        ("Samples", [("Sample reports", None)]
                          + [(name, f"./?sample={key}") for key, (name, *_rest) in settings.SAMPLE_COMPANIES.items()]
                          + [("", None), ("Sample email", settings.SAMPLE_EMAIL_LINK), ("Sample PDF", settings.SAMPLE_PDF_LINK)]),
        ("Builder", [("Portfolio", settings.PORTFOLIO_URL), ("LinkedIn", settings.AUTHOR_LINKEDIN),
                     ("GitHub", settings.AUTHOR_GITHUB), ("Book a call", settings.BOOK_CALL_URL)]),
    ]


def nav(home=True, active=None):
    """
    The light top bar (sticky): logo, four menus with small dropdowns, then search, 'Book a call' and
    'Try it live'. On phones the menus fold into one menu button. Plain HTML details elements, so no scripts.
    """
    menus = nav_menus(home)

    def entry(label, href):
        if href and href == active:   # the page the visitor is on
            return a(href, esc(label), "is-current").replace("<a ", '<a aria-current="page" ', 1)
        if href:
            return a(href, esc(label))
        return f'<div class="wn-drop-head">{esc(label)}</div>' if label else '<div class="wn-drop-divider"></div>'

    def menu_class(items):
        return "wn-menu is-active" if active and any(href == active for _, href in items) else "wn-menu"

    drops = "".join(
        f'<details class="{menu_class(items)}"><summary>{esc(title)}{CHEVRON}</summary><div class="wn-drop">'
        + "".join(entry(label, href) for label, href in items) + "</div></details>"
        for title, items in menus)
    burger = "".join(f'<div class="wn-burger-group"><div class="wn-burger-title">{esc(title)}</div>'
                     + "".join(entry(label, href) for label, href in items if href) + "</div>" for title, items in menus)
    return (f'<nav class="wn-nav" aria-label="Main">'
            f'<a class="wn-nav-logo" href="{HOME_URL}" target="_self" title="WhyNow home">{logo_mark()}</a>'
            f'<div class="wn-menus">{drops}</div>'
            f'<div class="wn-nav-actions">'
            f'<a class="wn-icon-btn" href="#search" target="_self" aria-label="Search for a company">{SEARCH_ICON}</a>'
            f'{a(settings.BOOK_CALL_URL, "Book a call", "wn-btn wn-btn-outline wn-hide-sm")}'
            f'{a("#search", "Start research", "wn-btn wn-btn-navy")}'
            f'<details class="wn-burger"><summary aria-label="Menu">{MENU_ICON}</summary>'
            f'<div class="wn-burger-panel">{burger}</div></details>'
            f'</div></nav>')


def nav_script():
    """
    A tiny script for the menus: opening one closes the others, and a click elsewhere, a chosen link or
    Esc closes them. It also opens outside links (LinkedIn, Book a call…) and the sample PDF in a new tab:
    Streamlit removes target="_blank" from page HTML. The consent line's 'privacy note' link opens the privacy
    popup without ticking the box (Streamlit's checkbox would otherwise catch the click).
    Added once per page. No '<' inside the script.
    """
    return ('<div class="wn-nav-script"></div><script>(function(){var w=window.parent||window,d=w.document;'
            'if(w.wnNavReady){return;}w.wnNavReady=true;'
            "function close(keep){var all=d.querySelectorAll('details.wn-menu[open],details.wn-burger[open]');"
            'for(var i=0;all.length>i;i++){if(all[i]!==keep){all[i].removeAttribute(\'open\');}}}'
            "d.addEventListener('click',function(e){var t=e.target;var link=t.closest?t.closest('a[href]'):null;"
            "if(link&&link.getAttribute('href')==='#privacy-note'){e.preventDefault();e.stopPropagation();"
            "w.location.hash='privacy-note';return;}"
            "if(link&&!e.defaultPrevented){var h=link.getAttribute('href')||'';"
            "if((/^https?:/.test(h)&&link.host!==w.location.host)||/[.]pdf$/.test(h)){e.preventDefault();"
            "w.open(link.href,'_blank','noopener');}}"
            "var mine=t.closest?t.closest('details.wn-menu,details.wn-burger'):null;"
            "if(link&&link.getAttribute('href')==='#search'){setTimeout(function(){var box=d.querySelector('.st-key-wn_company input');"
            "if(box){box.focus({preventScroll:true});}},350);}"
            "if(t.closest&&t.closest('.wn-drop a,.wn-burger-panel a')){close(null);return;}close(mine);},true);"
            "d.addEventListener('keydown',function(e){if(e.key==='Escape'){close(null);}});})();</script>")


def search_anchor():
    """An invisible marker just above the search bar, so '#search' links scroll to it."""
    return '<div id="search" class="wn-anchor"></div>'


def hero():
    """The hero's left side: the big headline (one sentence per line) and the two-line product description."""
    sentences = [x.strip() for x in settings.APP_HEADLINE.replace(". ", ".|").split("|")]
    headline = "".join(f"<span>{esc(x)}</span>" for x in sentences)
    return (f'<div class="wn-hero-text"><h1 class="wn-hero-headline">{headline}</h1>'
            f'<p class="wn-hero-desc">{esc(settings.HERO_DESCRIPTION)}</p></div>')


def hero_art():
    """
    The hero's right side, CSS only (no images): a large frosted glass tile with a light-catching blue-to-teal edge,
    in a grid of bigger, softer tiles that fade away, with 'WhyNow' inside in a blue, indigo and teal gradient.
    """
    return (f'<div class="wn-hero-art" role="img" aria-label="{esc(settings.APP_NAME)}">'
            f'<div class="wn-art-glow"></div><div class="wn-art-grid"></div>'
            f'<div class="wn-glass"><span class="wn-glass-word">{esc(settings.APP_NAME)}</span></div></div>')


def section_head(anchor, title, kicker=None):
    kick = f'<div class="wn-kicker">{esc(kicker)}</div>' if kicker else ""
    return f'<div id="{esc(anchor)}" class="wn-section-head">{kick}<h2>{esc(title)}</h2></div>'


def what_you_get():
    """'What you get': four soft lavender cards, each with a pill, 'Best for', four bullets and two working buttons."""
    cards = []
    for c in settings.WHAT_YOU_GET:
        (p_label, p_href), (s_label, s_href) = c["primary"], c["secondary"]
        download = " download" if p_href.endswith(".pdf") else ""
        primary = a(p_href, esc(p_label), "wn-btn wn-btn-light").replace("<a ", f"<a{download} ", 1)
        cards.append(
            f'<article class="wn-offer-card"><span class="wn-pill">{esc(c["pill"])}</span>'
            f'<h3>{esc(c["title"])}</h3><p class="wn-offer-line">{esc(c["line"])}</p>'
            f'<p class="wn-best"><b>Best for:</b> {esc(c["best_for"])}</p>'
            f'<ul>' + "".join(f"<li>{esc(b)}</li>" for b in c["bullets"]) + '</ul>'
            f'<div class="wn-card-btns">{primary}{a(s_href, esc(s_label), "wn-btn wn-btn-outline")}</div></article>')
    return (f'<section class="wn-section">{section_head("what-you-get", "What you get")}'
            f'<div class="wn-offer-grid">{"".join(cards)}</div></section>')


def showcase():
    """Text on the left; on the right a dark frame with three real screenshots (report, email, PDF), switched by
    dots. A CSS-only carousel (radio buttons and labels), so it needs no scripts and no page reload."""
    sc = settings.SHOWCASE
    slides = sc["slides"]
    radios = "".join(f'<input type="radio" name="wn-slide" id="wn-slide-{i}" class="wn-slide-radio"'
                     f'{" checked" if i == 0 else ""} aria-label="Show {esc(label)}">'
                     for i, (label, _, _) in enumerate(slides))
    images = "".join(f'<figure class="wn-slide"><img src="app/static/{esc(file)}" alt="{esc(alt)}" loading="lazy">'
                     f'</figure>' for _, file, alt in slides)
    tabs = "".join(f'<label for="wn-slide-{i}" class="wn-tab">{esc(label)}</label>' for i, (label, _, _) in enumerate(slides))
    dots = "".join(f'<label for="wn-slide-{i}" class="wn-dot" title="{esc(label)}"></label>'
                   for i, (label, _, _) in enumerate(slides))
    return (f'<section class="wn-section wn-showcase" id="showcase">'
            f'<div class="wn-showcase-text"><h2>{esc(sc["heading"])}</h2><p>{esc(sc["text"])}</p>'
            f'{a("#search", "Try it now", "wn-btn wn-btn-navy wn-btn-lg")}</div>'
            f'<div class="wn-carousel">{radios}<div class="wn-frame"><div class="wn-tabs">{tabs}</div>'
            f'<div class="wn-track-window"><div class="wn-track">{images}</div></div></div>'
            f'<div class="wn-dots">{dots}</div></div></section>')


def proof():
    """Four plain stat blocks, all measured (README 'Results') or counted (the test suite)."""
    blocks = "".join(f'<div class="wn-proof-block"><div class="wn-proof-num">{esc(n)}</div>'
                     f'<div class="wn-proof-label">{esc(label)}</div></div>' for n, label in settings.PROOF)
    return f'<section class="wn-section wn-proof" id="proof">{blocks}</section>'


FOOTER_COLUMNS = [
    ("Product", [("Live app", settings.LIVE_APP_URL), ("Sample report", settings.SAMPLE_LINK),
                 ("How it works", settings.DOCS_URL)]),
    ("Builder", [("Portfolio", settings.PORTFOLIO_URL), ("LinkedIn", settings.AUTHOR_LINKEDIN),
                 ("GitHub", settings.AUTHOR_GITHUB)]),
    ("Resources", [("GitHub repo", settings.REPO_URL), ("README", settings.README_URL)]),
    ("Contact", [("Email", f"mailto:{settings.AUTHOR_EMAIL}"), ("Book a call", settings.BOOK_CALL_URL)]),
]


def footer_brand():
    """Above the footer row: the logo and one line about WhyNow."""
    return f'<div class="wn-foot-brand">{logo_mark()}<p>{esc(settings.FOOTER_TAGLINE)}</p></div>'


def privacy_popup():
    """The privacy note as a small CSS-only popup: the consent line's 'privacy note' link opens it (#privacy-note)."""
    mail = f"mailto:{settings.AUTHOR_EMAIL}"
    body = "".join(f"<p><b>{esc(head)}</b> {esc(text)}</p>" for head, text in settings.PRIVACY_POINTS).replace(
        esc(settings.AUTHOR_EMAIL) + ".", a(mail, esc(settings.AUTHOR_EMAIL)) + ".")
    return (f'<div id="privacy-note" class="wn-modal" role="dialog" aria-label="Privacy note"><div class="wn-modal-box">'
            f'<h4>Privacy note</h4>{body}<a class="wn-btn wn-btn-navy" href="#signup" target="_self">Close</a></div></div>')


def footer_links():
    """The footer's four link columns: Product, Builder, Resources and Contact."""
    columns = "".join(f'<div class="wn-foot-col"><h4>{esc(title)}</h4>'
                      + "".join(a(href, esc(label)) for label, href in links) + "</div>" for title, links in FOOTER_COLUMNS)
    return f'<div class="wn-foot-cols">{columns}</div>'


def footer_icons():
    """Four solid round icons: LinkedIn, GitHub, Email (opens the mail app) and Book a call (calendar)."""
    icons = [("LinkedIn", settings.AUTHOR_LINKEDIN, LINKEDIN_ICON), ("GitHub", settings.AUTHOR_GITHUB, GITHUB_ICON),
             ("Email", f"mailto:{settings.AUTHOR_EMAIL}", MAIL_ICON), ("Book a call", settings.BOOK_CALL_URL, CALENDAR_ICON)]
    links = "".join(a(href, icon_html, "wn-social").replace("<a ", f'<a aria-label="{esc(label)}" title="{esc(label)}" ', 1)
                    for label, href, icon_html in icons)
    return f'<div class="wn-socials">{links}</div>'


def footer_bottom():
    return (f'<div class="wn-foot-bottom"><span>{esc(settings.APP_NAME)} · {esc(settings.APP_LABEL)}</span>'
            f'<span>© {settings.COPYRIGHT_YEAR} {esc(settings.AUTHOR_NAME)}</span></div>')


def footer():
    """The whole footer as one piece of HTML (the page builds it in parts, with the sign-up form in between)."""
    return (f'<footer class="wn-footer"><div class="wn-foot-top"><div>{footer_brand()}{footer_icons()}</div>'
            f'{footer_links()}</div>{footer_bottom()}</footer>')


def faq():
    """'Frequently asked questions': heading on the left, an accordion on the right (plain HTML, first one open)."""
    items = []
    for i, (question, answer, links) in enumerate(settings.FAQ[:settings.FAQ_SHOWN]):
        extra = ""
        if links:
            extra = '<p class="wn-faq-links">' + " · ".join(a(url, esc(label)) for label, url in links) + "</p>"
        items.append(f'<details class="wn-faq-item"{" open" if i == 0 else ""}><summary>{esc(question)}{CHEVRON}'
                     f'</summary><div class="wn-faq-answer"><p>{esc(answer)}</p>{extra}</div></details>')
    return (f'<section class="wn-section wn-faq" id="faq"><div class="wn-faq-head"><h2>Frequently asked questions</h2>'
            f'</div><div class="wn-faq-list">{"".join(items)}</div></section>')


def upsell():
    """Shown once a visitor has used every search, including the extra ones from signing up."""
    return (f'<div class="wn-upsell"><p>{esc(settings.UPSELL_TEXT)}</p>'
            f'{a(settings.BOOK_CALL_URL, "Book a call", "wn-btn wn-btn-navy")}</div>')


def searches_left_line(left, bonus_used=False, total_reached=False):
    """
    The small grey line under the search bar for normal visitors: '2 free searches left today'. With none left:
    a link to the sign-up for 3 more, or (once those are used too) the offer of a call.
    """
    if left > 0:
        text = esc(f"{left} free search{'' if left == 1 else 'es'} left today")
    elif total_reached:
        text = esc("No free searches left today. The sample and recently researched companies are still free.")
    elif not bonus_used:
        text = (esc("No free searches left today. ")
                + a("#signup", esc(f"Get {settings.SIGNUP_BONUS_SEARCHES} more")) + esc(", or open a sample report."))
    else:
        text = esc(settings.UPSELL_TEXT) + " " + a(settings.BOOK_CALL_URL, "Book a call")
    return f'<div class="wn-searches-left">{text}</div>'


def scroll_script(selector):
    """
    A tiny script that smoothly scrolls the page to an element. The page is still loading when it runs,
    so it keeps checking for about 3 seconds and nudges again until the element is near the top
    (or as near as the page allows). No '<' inside the script: it stops Streamlit loading it.
    """
    target = json.dumps(selector)
    return ("<script>(function(){var tries=0,last=null;function go(){var d=(window.parent||window).document;"
            f"var el=d.querySelector({target});tries++;"
            "if(el){var top=Math.round(el.getBoundingClientRect().top);"
            "if(top>40||0>top){if(top!==last){el.scrollIntoView({behavior:'smooth',block:'start'});}last=top;}"
            "else{return;}}"
            "if(25>tries){setTimeout(go,150);}}"
            "setTimeout(go,300);})();</script>")


def phone_placeholder_script():
    """
    A tiny script that swaps the search bar's hint to the short one on screens under 600px wide
    (CSS can't change a placeholder). It follows the screen if it's rotated or resized.
    No '<' inside the script: it stops Streamlit loading it.
    """
    long_text, short_text = json.dumps(settings.SEARCH_PLACEHOLDER), json.dumps(settings.SEARCH_PLACEHOLDER_PHONE)
    return ("<script>(function(){var w=window.parent||window,d=w.document,m=w.matchMedia('(max-width: 599px)'),tries=0;"
            "function set(){var box=d.querySelectorAll('.st-key-wn_company input');"
            f"for(var i=0;box.length>i;i++){{box[i].placeholder=m.matches?{short_text}:{long_text};}}return box.length;}}"
            "function go(){tries++;if(!set()&&20>tries){setTimeout(go,150);}}go();"
            "if(!w.wnPhoneHint){w.wnPhoneHint=true;m.addEventListener('change',set);}})();</script>")


def back_link():
    """'← Back to home' above every report (live or sample)."""
    return f'<a class="wn-back" href="{HOME_URL}" target="_self">← Back to home</a>'


# ---------------------------------------------------------------------------
# Company picker
# ---------------------------------------------------------------------------
def status_chip(status):
    status = status or "status unknown"
    kind = "ok" if status == "active" else "bad"
    return f'<span class="wn-chip {kind}">{esc(status.capitalize())}</span>'


def picker_card(m, typed_domain=None):
    """One Companies House match: name, status, then one quiet line of details."""
    details = [f"No. {m['company_number']}" if m.get("company_number") else None,
               f"Incorporated {nice_date(m['founded'])}" if m.get("founded") else None,
               m.get("postcode") or m.get("city"),
               m.get("industry"), m.get("size")]
    if typed_domain and typed_domain in (m.get("name") or "").lower():
        details.append(typed_domain)   # the website the user typed, only when it's in this company's name
    meta = " · ".join(esc(d) for d in details if d) or "No details found"
    closed = " closed" if (m.get("status") or "active") != "active" else ""
    name = esc(m["name"])
    if m.get("registered_as"):   # found through a public source: 'Gousto (registered as SCHOOLING LTD)'
        name = f'{esc(m["registered_as"]["brand"])} <span class="wn-quiet">(registered as {esc(m["name"])})</span>'
    return (f'<div class="wn-pick{closed}"><div class="wn-pick-name">{name} {status_chip(m.get("status"))}</div>'
            f'<div class="wn-pick-meta">{meta} · {link(m["source"], "Companies House")}</div></div>')


# ---------------------------------------------------------------------------
# Report: banner, profile card, stat tiles
# ---------------------------------------------------------------------------
def initials(name):
    words = [w for w in re.split(r"\W+", name or "") if w]
    return "".join(w[0] for w in words[:2]).upper() or "?"


def logo(profile):
    """The company's website icon on top of its initials. If the icon fails, the initials show."""
    name = (profile.get("brand") or {}).get("value") or (profile.get("legal_name") or {}).get("value")
    img = ""
    if profile.get("domain"):
        img = f'<img src="https://icons.duckduckgo.com/ip3/{esc(profile["domain"])}.ico" alt="">'
    return f'<div class="wn-logo">{esc(initials(name))}{img}</div>'


def banner(r, by_id):
    p, c = r["profile"], r["company"]
    name = (p.get("brand") or {}).get("value") or c["name"]
    chips = status_chip(c["status"])
    if (p.get("business_model") or {}).get("value"):
        chips += f'<span class="wn-chip">{esc(p["business_model"]["value"])}</span>'
    if ((p.get("saas") or {}).get("value") or "").lower() == "yes":
        chips += '<span class="wn-chip">SaaS</span>'
    what_html = overview_html(r, by_id)
    alert = ""
    if r["not_worth_contacting"]:
        alert = f'<div class="wn-alert">Not worth contacting. {esc(r["fit_reasons"][0]["text"])}</div>'
    return (f'<div class="wn-card"><div class="wn-banner">{logo(p)}<div>'
            f'<div class="wn-name">{esc(name)}</div>'
            f'<div class="wn-legal">{esc(c["name"])} · {link(c["source"], c["number"])}</div>'
            f'<div>{chips}</div></div></div>{what_html}{alert}</div>')


def sentences(claims, by_id):
    """Sentences in a row, each followed by its own source tags."""
    return " ".join(f"{esc(c['text'])}{cite(c['sources'], by_id)}" for c in claims)


def overview_html(r, by_id):
    """3–4 sourced sentences, a 'Read more' toggle (plain HTML, no scripts) with 5–7, and an About/website link."""
    overview = r.get("overview") or ([r["what_they_do"]] if r.get("what_they_do") else [])
    if not overview:
        return '<div class="wn-what wn-empty">What they do: not found</div>'
    html_out = f'<div class="wn-what">{sentences(overview, by_id)}</div>'
    more, about = r.get("overview_more") or [], r.get("about_link")
    if more or about:
        about_html = (f'<div class="wn-about">{icon("open_in_new")}{link(about["url"], about["label"])}</div>'
                      if about else "")
        more_html = f'<div class="wn-what">{sentences(more, by_id)}</div>' if more else ""
        html_out += (f'<details class="wn-more"><summary>Read more</summary>{more_html}{about_html}</details>')
    return html_out


def profile_card(r, by_id):
    p = r["profile"]

    def row(label, fact, value=None):
        if not fact:
            shown = '<span class="wn-empty">not found</span>'
        else:
            shown = value or esc(fact["value"])
        return (f'<div><div class="wn-fact-label">{esc(label)}</div>'
                f'<div class="wn-fact-value">{shown}{fact_cite(fact, by_id)}</div></div>')

    website = p.get("website")
    followers = p.get("linkedin_followers")
    rows = [
        row("Industry", p.get("industry")),
        row("Headquarters", p.get("headquarters")),
        row("Website", website, link(website["value"], p.get("domain") or website["value"]) if website else None),
        row("LinkedIn followers", followers, f"{followers['value']:,}" if followers else None),
    ]
    return f'<div class="wn-card"><div class="wn-facts">{"".join(rows)}</div></div>'


def stat_tile(label, icon_name, fact, by_id, value=None, trend=None, note=None):
    if fact:
        shown = f'<div class="wn-stat-value">{value or esc(fact["value"])}{fact_cite(fact, by_id)}</div>'
    else:
        shown = '<div class="wn-stat-value missing">not found</div>'
    trend_html = ""
    if trend:
        direction = "down" if trend.strip().startswith("-") else "up"
        arrow = "▼" if direction == "down" else "▲"
        trend_html = f'<div class="wn-trend {direction}">{arrow} {esc(trend)}</div>'
    note_html = f'<div class="wn-stat-note">{esc(note)}</div>' if note else ""
    return (f'<div class="wn-stat"><div class="wn-stat-label">{icon(icon_name)}{esc(label)}</div>'
            f'{shown}{trend_html}{note_html}</div>')


def split_totals(value):
    """'318.34M USD, 8.00M GBP' → ('318.34M USD', 'Also reported: 8.00M GBP'). The first listed total is the main one."""
    parts = [x.strip() for x in str(value or "").split(",") if x.strip()]
    if len(parts) < 2:
        return value, None
    return parts[0], "Also reported: " + ", ".join(parts[1:])


def stats_row(r, by_id):
    p = r["profile"]
    headcount = p.get("headcount")
    change = (p.get("headcount_change") or {}).get("value")
    tiles = [
        stat_tile("Employees", "groups", headcount, by_id,
                  value=f"{headcount['value']:,}" if headcount else None, trend=change),
        stat_tile("Founded", "calendar_month", p.get("founded"), by_id, note=p.get("founded_note")),
        stat_tile("Funding raised", "savings", p.get("total_raised"), by_id,
                  value=esc(split_totals(p["total_raised"]["value"])[0]) if p.get("total_raised") else None,
                  note=split_totals(p["total_raised"]["value"])[1] if p.get("total_raised") else None),
        stat_tile("Revenue", "bar_chart", p.get("revenue"), by_id),
    ]
    return f'<div class="wn-stats">{"".join(tiles)}</div>'


# ---------------------------------------------------------------------------
# Report: fit, contact, signals, news, gaps, sources
# ---------------------------------------------------------------------------
def fit_band(score):
    """(css class, label) for a score: green 7–10, amber 4–6, red 1–3."""
    if score >= 7:
        return "strong", "Strong fit"
    if score >= 4:
        return "possible", "Possible fit"
    return "weak", "Weak fit"


def fit_badge(score):
    kind, label = fit_band(score)
    return (f'<div class="wn-badge {kind}"><div class="wn-badge-circle">{int(score)}<small>/10</small></div>'
            f'<div class="wn-badge-label">{esc(label)}</div></div>')


def fit_card(r, by_id):
    body = f'<div class="wn-fit">{fit_badge(r["fit_score"])}<div>{bullets(r["fit_reasons"], by_id)}</div></div>'
    return card("ICP fit", "target", body)


def offer_line(r):
    """'Scored against: <first words of the offer>' under the fit card, so it's clear which offer was used."""
    offer = " ".join((r.get("offer") or "").split())
    default = not offer or offer == " ".join(settings.DEFAULT_OFFER.split())
    words = (offer or settings.DEFAULT_OFFER).split()
    short = " ".join(words[:settings.OFFER_LINE_WORDS]) + ("…" if len(words) > settings.OFFER_LINE_WORDS else "")
    label = f"the default offer, <i>{esc(short)}</i>" if default else f"<i>{esc(short)}</i>"
    return f'<div class="wn-scored">Scored against: {label}</div>'


def role_html(r):
    if not r.get("suggested_role"):
        return '<p class="wn-empty">No one: this company isn\'t worth contacting.</p>'
    return (f'<div class="wn-name" style="font-size:1.15rem">{esc(r["suggested_role"])}</div>'
            f'<p class="wn-quiet" style="margin-top:0.4rem">{esc(r.get("role_reason"))}</p>')


def linkedin_search_url(role, company):
    """A normal LinkedIn people search. We only build the link; nothing is fetched from LinkedIn."""
    return "https://www.linkedin.com/search/results/people/?keywords=" + quote_plus(f"{role} {company}")


def time_ago(iso_date, today=None):
    """'2026-10-28' → '3 weeks ago'. None if there's no date (or it's in the future): then we show nothing."""
    try:
        days = ((today or date.today()) - date.fromisoformat(str(iso_date)[:10])).days
    except (TypeError, ValueError):
        return None
    if days < 0:
        return None
    if days < 2:
        return "today" if days == 0 else "yesterday"
    for size, unit in ((365, "year"), (30, "month"), (7, "week"), (1, "day")):
        if days >= size:
            n = days // size
            return f"{n} {unit}{'s' if n > 1 else ''} ago"


def signal_date(s, by_id):
    """The newest date among the signal's own sources, or None if none of them is dated."""
    dates = [by_id[i]["date"] for i in s.get("sources", []) if i in by_id and by_id[i].get("date")]
    return max(dates) if dates else None


def signal_label(s, by_id, today=None):
    """'Funding · 3 weeks ago', or just 'Funding' when no source is dated."""
    label, icon_name = SIGNALS.get(s["type"], (s["type"].replace("_", " ").capitalize(), "bolt"))
    age = time_ago(signal_date(s, by_id), today)
    return (f"{label} · {age}" if age else label), icon_name


def signal_tile(s, by_id, today=None):
    label, icon_name = signal_label(s, by_id, today)
    warn = " warn" if s["type"] in WARNING_SIGNALS else (" grow" if s["type"] in GROWTH_SIGNALS else "")
    return (f'<div class="wn-signal{warn}"><div class="wn-signal-head">{icon(icon_name)}{esc(label)}</div>'
            f'<div class="wn-signal-text">{esc(s["text"])}{cite(s["sources"], by_id)}</div></div>')


def signals_card(r, by_id, today=None):
    if not r["signals"]:
        body = '<p class="wn-empty">No recent public signals found.</p>'
    else:
        body = f'<div class="wn-signals">{"".join(signal_tile(s, by_id, today) for s in r["signals"])}</div>'
    return card(settings.SIGNALS_TITLE, "bolt", body)


def news_card(r, by_id):
    items = []
    for n in r["news"]:
        s = by_id[n["source"]]
        items.append(f'<div class="wn-news-item"><div class="wn-news-title">{link(s["url"], clean_title(s["title"]))}'
                     f' <span class="wn-quiet">· {esc(s.get("date") or "no date")}</span></div>'
                     f'<div class="wn-news-why">{esc(n["why_it_matters"])}</div></div>')
    body = "".join(items) or f'<p class="wn-empty">No relevant news in the last {settings.NEWS_WINDOW_MONTHS} months.</p>'
    return card("Recent news", "newspaper", body)


def not_found_card(r):
    gaps = r["not_found"]
    body = ("<ul>" + "".join(f"<li>{esc(g)}</li>" for g in gaps) + "</ul>") if gaps \
        else '<p class="wn-empty">Nothing missing.</p>'
    return card("What we couldn't find", "search_off", body)


def sources_card(r):
    rows = "".join(f'<li><b>{esc(s["id"])}</b>{link(s["url"], clean_title(s["title"]))}'
                   f'{" · " + esc(s["date"]) if s.get("date") else ""}</li>' for s in r["sources"])
    return card("Sources", "link", f'<ul class="wn-sources">{rows}</ul>')


def model_note(model):
    """A short grey line: 'Written by gemini-3.5-flash'. Never error messages (those go in 'Behind the scenes')."""
    if not model:
        return ""
    return f'<div class="wn-model">Written by {esc(model["name"])}</div>'


def model_details(model, what):
    """For 'Behind the scenes': which model wrote it and, if a backup was used, why."""
    if not model:
        return None
    line = f"{what} written by {model['name']}"
    if model.get("backup") and model.get("reason"):
        line += f" (backup model; {model['reason']})"
    return line


def progress_card(company_name, steps, states):
    """Live research steps: a tick when done, a small spinner on the current one, later ones dimmed."""
    rows = []
    for step, state in zip(steps, states):
        if state == "done":
            mark = icon("check_circle")
        elif state == "active":
            mark = '<span class="wn-spin" aria-hidden="true"></span>'
        else:
            mark = icon("radio_button_unchecked")
        rows.append(f'<li class="wn-step-row {state}">{mark}<span>{esc(step)}</span></li>')
    done = states.count("done")
    return (f'<div class="wn-card wn-progress"><h4>{icon("travel_explore")}Researching {esc(company_name)}</h4>'
            f'<ul class="wn-progress-list">{"".join(rows)}</ul>'
            f'<div class="wn-quiet">{done} of {len(steps)} done · usually 20–40 seconds</div></div>')


# ---------------------------------------------------------------------------
# "More about [company]": Key people, Owners, Competitors, Hiring now
# ---------------------------------------------------------------------------
NOT_FOUND = "Not found in public sources"


def nice_date(iso):
    """'2024-01-02' → '2 Jan 2024'."""
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%-d %b %Y")
    except (TypeError, ValueError):
        return None


def nice_company(name):
    """Lower-case names from the company profile ('paypro global') → 'Paypro Global'. Others are left alone."""
    if not name or not name.islower():
        return name
    return " ".join(w if w[:1].isdigit() else w[:1].upper() + w[1:] for w in name.split())


def _mini_card(title, icon_name, body, wide=False):
    return f'<div class="wn-mini-card{" wide" if wide else ""}"><h5>{icon(icon_name)}{esc(title)}</h5>{body}</div>'


def _not_found():
    return f'<p class="wn-empty">{NOT_FOUND}</p>'


def key_people_card(m, brand, by_id):
    d = m.get("directors") or {}
    people = d.get("people") or []
    if not people:
        return _mini_card("Key people", "badge", _not_found())
    rows = "".join(
        f'<li><div class="wn-person"><b>{esc(p["name"])}</b>'
        f'<span class="wn-quiet">{esc(p["role"])}'
        f'{" · appointed " + esc(nice_date(p["appointed_on"])) if nice_date(p.get("appointed_on")) else ""}</span></div>'
        f'<a class="wn-li-search" href="{safe_url(linkedin_search_url(p["name"], brand))}" target="_blank" '
        f'rel="noopener noreferrer">{icon("person_search")}LinkedIn</a></li>' for p in people)
    more = d.get("total", 0) - len(people)
    footer = f'{d.get("total", len(people))} current director{"s" if d.get("total", 0) != 1 else ""} on Companies House'
    if more > 0:
        footer += f" ({more} more not shown)"
    return _mini_card("Key people", "badge",
                      f'<ul class="wn-mini-list">{rows}</ul><div class="wn-mini-foot">{esc(footer)}'
                      f'{cite([d["source"]], by_id) if d.get("source") else ""}</div>')


def owners_card(m, by_id):
    o = m.get("owners") or {}
    owners = o.get("owners") or []
    if not owners:
        return _mini_card("Owners", "account_balance", _not_found())
    rows = "".join(
        f'<li><div class="wn-person"><b>{esc(x["name"])}</b> <span class="wn-chip">{esc(x["kind"])}</span>'
        f'<span class="wn-quiet">{esc("; ".join(x["control"]) or "control not described")}'
        f'{" · since " + esc(nice_date(x["since"])) if nice_date(x.get("since")) else ""}</span></div></li>' for x in owners)
    return _mini_card("Owners", "account_balance",
                      f'<ul class="wn-mini-list">{rows}</ul><div class="wn-mini-foot">People with significant control, '
                      f'from Companies House{cite([o["source"]], by_id) if o.get("source") else ""}</div>')


def competitors_card(m, by_id):
    c = m.get("competitors") or {}
    names = c.get("names") or []
    if not names:
        return _mini_card("Competitors", "compare_arrows", _not_found())
    chips = "".join(f'<span class="wn-chip">{esc(nice_company(n))}</span>' for n in names)
    return _mini_card("Competitors", "compare_arrows",
                      f'<div class="wn-chips">{chips}</div><div class="wn-mini-foot">Listed as similar companies in the '
                      f'company profile{cite([c["source"]], by_id) if c.get("source") else ""}</div>')


def hiring_card(m, by_id):
    h = m.get("hiring") or {}
    roles, count = h.get("roles") or [], h.get("open_roles")
    if not roles and not count:
        return _mini_card("Hiring now", "work", _not_found())
    body = ""
    if count:
        body += (f'<div class="wn-hiring-count"><b>{count:,}</b> open role{"s" if count != 1 else ""} listed'
                 f'{cite([h["open_roles_source"]], by_id) if h.get("open_roles_source") else ""}</div>')
    if roles:
        sales = sum(1 for r in roles if r["sales"])
        rows = []
        for r in roles:
            chip = '<span class="wn-chip ok">Sales</span>' if r["sales"] else ""
            rows.append(f'<li><div class="wn-person"><span>{esc(r["title"])}</span></div>'
                        f'<span>{chip}{cite([r["source"]], by_id)}</span></li>')
        in_sales = f" · {sales} in sales" if sales else ""
        body += (f'<div class="wn-quiet">Examples from job adverts{in_sales}</div>'
                 f'<ul class="wn-mini-list">{"".join(rows)}</ul>')
    return _mini_card("Hiring now", "work", body)


def more_about_cards(r, by_id):
    """The 2×2 grid (stacked on phones). Empty cards say 'Not found in public sources', never a guess."""
    m = r.get("more_about") or {}
    brand = ((r.get("profile") or {}).get("brand") or {}).get("value") or r["company"]["name"]
    return ('<div class="wn-more-grid">' + key_people_card(m, brand, by_id) + owners_card(m, by_id)
            + competitors_card(m, by_id) + hiring_card(m, by_id) + filings_card(m, by_id) + "</div>")


def filings_card(m, by_id):
    """Filing history from Companies House, full width under the 2×2 grid (useful for small companies)."""
    f = m.get("filings")
    if f is None:          # a report saved before this card existed
        return ""
    accounts = []
    if f.get("last_accounts"):
        accounts.append(f"Last accounts made up to {nice_date(f['last_accounts']) or f['last_accounts']}")
    if f.get("next_accounts_due"):
        accounts.append(f"next due {nice_date(f['next_accounts_due']) or f['next_accounts_due']}")
    lead = ""
    if accounts:
        overdue = ' <span class="wn-chip">Accounts overdue</span>' if f.get("accounts_overdue") else ""
        lead = (f'<div class="wn-hiring-count">{esc(", ".join(accounts))}{overdue}'
                f'{cite([f["profile_source"]], by_id) if f.get("profile_source") else ""}</div>')
    if not f.get("filings"):
        return _mini_card("Filing history", "description", lead + _not_found(), wide=True)
    rows = "".join(f'<li><div class="wn-person"><b>{esc(x["what"])}</b>'
                   f'<span class="wn-quiet">{esc(nice_date(x["date"]) or x["date"] or "date not given")}</span></div></li>'
                   for x in f["filings"])
    total = f.get("total") or len(f["filings"])
    return _mini_card("Filing history", "description",
                      f'{lead}<ul class="wn-mini-list">{rows}</ul><div class="wn-mini-foot">Latest {len(f["filings"])} '
                      f'of {total:,} filings at Companies House{cite([f["source"]], by_id) if f.get("source") else ""}</div>',
                      wide=True)
