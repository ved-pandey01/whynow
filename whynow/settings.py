"""
whynow/settings.py — all the app's choices in one place.

Change things here (your offer, your ICP, limits) without touching any other code.
No API keys here: those come from Streamlit secrets (deployed) or the .env file (local).
"""

# ---------------------------------------------------------------------------
# What you're selling (pre-fills the "What are you selling?" box)
# ---------------------------------------------------------------------------
DEFAULT_OFFER = (
    "An AI tool that helps SDR teams research accounts and personalise "
    "outreach, so reps book more meetings."
)
TARGET_BUYER_ROLES = ["Head of Sales", "VP Sales", "Head of RevOps"]


# ---------------------------------------------------------------------------
# Ideal Customer Profile (ICP) — used for the 1–10 fit score
# ---------------------------------------------------------------------------
ICP_INDUSTRY = "B2B SaaS"
ICP_COUNTRY = "UK"
# Company size bands (employees). Code applies these to the score; the AI can't override them.
#   Best fit: 200–2,000                     → no size limit on the score
#   Good fit: 50–199 or 2,001–10,000        → score slightly lower (max GOOD_FIT_MAX_SCORE)
#   Weak fit: under 50 or over 10,000       → score max WEAK_FIT_MAX_SCORE
BEST_FIT_MIN_EMPLOYEES = 200
BEST_FIT_MAX_EMPLOYEES = 2000
GOOD_FIT_MIN_EMPLOYEES = 50      # below this: too small, usually no SDR team yet
GOOD_FIT_MAX_EMPLOYEES = 10000   # above this: enterprise, long buying cycles
GOOD_FIT_MAX_SCORE = 8
WEAK_FIT_MAX_SCORE = 3

# Signals that push the score UP
STRONG_FIT_SIGNALS = [
    "Hiring SDRs, BDRs or other sales roles",
    "Funding round (Series A to C) in the last 6 months",
    "New sales or revenue leader (CRO, VP Sales, Head of Sales) in the last 6 months",
    "Expansion into new markets or offices, or a new product launch",
]

# Signals that push the score DOWN
BAD_FIT_SIGNALS = [
    f"Fewer than {GOOD_FIT_MIN_EMPLOYEES:,} or more than {GOOD_FIT_MAX_EMPLOYEES:,} employees",
    "Not B2B SaaS (B2C, retail, charity, public sector, local services)",
    "Recent layoffs, hiring freeze or cost-cutting",
]

# How far back signals count
EVENT_WINDOW_MONTHS = 6          # reasons to reach out must have happened in the last 6 months
FUNDING_WINDOW_MONTHS = 6
NEW_LEADER_WINDOW_MONTHS = 6

# Companies House statuses that mean "not worth contacting".
# The code flags these itself, so the AI can't get this wrong.
CLOSED_COMPANY_STATUSES = [
    "dissolved",
    "liquidation",
    "administration",
    "receivership",
    "insolvency-proceedings",
    "converted-closed",
    "removed",
    "closed",
]
# "Dormant" isn't a status. It shows in the company's last accounts type.
DORMANT_ACCOUNTS_TYPE = "dormant"

# Industry codes (SIC) that usually mean a software company.
# This is a hint for the AI, not a hard rule: many SaaS firms use other codes.
SOFTWARE_SIC_CODES = {
    "58290": "Other software publishing",
    "62011": "Ready-made interactive leisure and entertainment software development",
    "62012": "Business and domestic software development",
    "62020": "Information technology consultancy activities",
    "62090": "Other information technology service activities",
    "63110": "Data processing, hosting and related activities",
}


# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------
COMPANY_SEARCH_RESULTS = 10  # how many Companies House matches to show in the picker
SPELLING_CHECKS = 24         # most spelling variants tried when nothing matches closely (free, cached)
COMPANY_SIZE_CHECKS = 25     # how many matches get their size looked up before ranking (free, ~0.1s each)
ADVANCED_SEARCH_SIZE = 100    # results asked for when a Location or Industry filter is used
MAX_SIC_CODES = 50           # an Industry keyword can match many SIC codes; send at most this many
FORMER_BUSINESS_YEARS = 5    # a closed company named after the brand, set up within this many years of the brand's
                             # founding, is treated as the brand's former business (e.g. Cazoo → MOTORS.CO.UK LIMITED)
NEWS_ITEMS = 3               # recent news items in the report
NEWS_WINDOW_MONTHS = 6       # "recent" news means published in the last 6 months
NEWS_CANDIDATES = 8          # news items fetched; the AI picks the 3 really about the company
LINKEDIN_NOTE_MAX_CHARS = 300   # LinkedIn connection notes allow 300 characters
CALL_OPENER_MAX_LINES = 2
COMPETITORS_SHOWN = 4           # "More about": similar companies shown
HIRING_EXAMPLES_SHOWN = 6       # "More about": example open roles shown
OVERVIEW_SENTENCES = 4          # the overview card: 3–4 sentences
OVERVIEW_MORE_SENTENCES = 7     # overview + "Read more" together: 5–7 sentences (Read more only adds new ones)
EMAIL_MAX_WORDS = 120        # outreach email length limit

# ---------------------------------------------------------------------------
# Time limits (seconds). A slow service gives a clear message instead of a long wait.
# ---------------------------------------------------------------------------
COMPANIES_HOUSE_TIMEOUT_SECONDS = 15   # per request
TAVILY_TIMEOUT_SECONDS = 20            # per search or page read
GEMINI_TIMEOUT_SECONDS = 60            # per AI request (no hidden retries)
RESEARCH_TIME_BUDGET_SECONDS = 35      # after this, skip any searches not yet started


# ---------------------------------------------------------------------------
# AI provider (kept swappable: change these two lines to use another AI)
# ---------------------------------------------------------------------------
AI_PROVIDER = "gemini"
# Model history (Nov 2026):
#   gemini-2.5-flash / 2.5-flash-lite: listed, but "no longer available to new users"
#   gemini-3.8-flash / 3.7-flash: failing on Google's side (server errors after ~58s)
#   gemini-3.6-flash: tested working (full report shape in ~6s). Using this for now;
#   try 3.8-flash again once Google's service is stable.
GEMINI_MODEL = "gemini-3.6-flash"
GEMINI_FALLBACK_MODELS = [          # tried in order, once each, if the main model is busy, slow, rate-limited or retired
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",         # each model has its own free daily allowance
    "gemini-3.1-flash-lite",
]


# ---------------------------------------------------------------------------
# Page wording and author links (shown on the web page)
# ---------------------------------------------------------------------------
APP_NAME = "WhyNow"
APP_LABEL = "AI account research agent"
APP_HEADLINE = "Know the fit. Know the moment."
HERO_DESCRIPTION = ("Research any UK company in under a minute. Get verified company data, recent buying signals, "
                    "a fit score and a ready outreach email, with every fact linked to its source.")
SIGNALS_TITLE = "Why reach out now"   # the heading for "why now" signals, in the report and the landing preview
APP_TYPING_LINES = [             # the animated amber line on the landing page
    "Because they're hiring a sales team…",
    "Because they just raised funding…",
    "Because they hired a new sales leader…",
    "Because they're expanding to new markets…",
]
SEARCH_PLACEHOLDER = "Type a company or website, e.g. cognism.com"
SEARCH_PLACEHOLDER_PHONE = "Company or website"   # on screens under 600px, so it isn't cut off
OFFER_LABEL = "Tailor report"   # the link that opens the offer panel (no "sell" in the hero)
OFFER_BOX_LABEL = "What you do, or why you're researching"
OFFER_HINT = "Tell us what you do or why you're researching, and we'll tailor the fit score and email to it."
OFFER_LINE_WORDS = 8               # "Scored against: …" on each report shows the offer's first words
BRAND_LABEL = "Brand name or website (optional)"
BRAND_PLACEHOLDER = "e.g. The AA or theaa.com"
BRAND_HELP = ("Big brands often trade under a different name from their legal one (The AA is registered as "
              "AUTOMOBILE ASSOCIATION DEVELOPMENTS LIMITED). Search for the legal name or number above; this is "
              "then used for the news, website and LinkedIn searches and as the report's title. "
              "A brand name gives the best title.")
OWNER_SETUP_MESSAGE = ("Owner mode is off: no owner password is set. On Streamlit Cloud, add OWNER_PASSWORD to "
                       "this app's Secrets (App settings → Secrets), then reboot the app. Locally, add it to .env.")
EMAIL_PERSONAS = {                 # who the email is for, and what that person cares about
    "Head of Sales": "meetings and pipeline: helping their reps book more meetings and build more pipeline",
    "Head of RevOps": "tools and data: cleaner data, less manual research, and tools that fit the sales stack",
    "Founder / CEO": "growth and cost: growing revenue without adding headcount or cost",
}
DEFAULT_PERSONA = "Head of Sales"
BATCH_MAX_COMPANIES = 10           # "Research a list": the most companies in one upload
TAVILY_CREDITS_PER_REPORT = 10     # roughly, for the credit warning
TRY_COMPANIES = [                  # the "Try:" chips: (name shown, website, fixed Companies House number)
    ("Cognism", "cognism.com", "09392705"),       # COGNISM LIMITED
    ("Darktrace", "darktrace.com", "08562035"),   # DARKTRACE HOLDINGS LIMITED (not the Midco deal vehicle)
    ("Paddle", "paddle.com", "08172165"),         # PADDLE.COM MARKET LIMITED
]
AUTHOR_NAME = "Ved Prakash Pandey"
AUTHOR_SHORT_NAME = "Ved"          # used in the header pill on phones
AUTHOR_INITIALS = "VP"
AUTHOR_LINKEDIN = "https://www.linkedin.com/in/vedprakashpandey01"
AUTHOR_GITHUB = "https://github.com/ved-pandey01"
SAMPLE_REPORT_FILE = "data/sample_report_paddle.json"   # the saved example behind "See a sample report"
# Saved sample reports, one per Try company: ?sample=<key> opens it (free: no API calls, never counted)
SAMPLE_COMPANIES = {   # key → (name shown, website researched, Companies House number, saved file)
    "paddle": ("Paddle", "paddle.com", "08172165", "data/sample_report_paddle.json"),
    "cognism": ("Cognism", "cognism.com", "09392705", "data/sample_report_cognism.json"),
    "darktrace": ("Darktrace", "darktrace.com", "08562035", "data/sample_report_darktrace.json"),
}
AUTHOR_EMAIL = "vedpandey0108@gmail.com"   # the footer's Email link (opens the visitor's email app)

# ---------------------------------------------------------------------------
# Site: links, navigation and the home page sections (real content only: every number is measured,
# every bullet is a feature that exists; see README "Results")
# ---------------------------------------------------------------------------
PORTFOLIO_URL = "https://vedpandey.vercel.app"
BOOK_CALL_URL = "https://cal.com/vedpandey/15min"
LIVE_APP_URL = "https://whynow.streamlit.app"
REPO_URL = "https://github.com/ved-pandey01/whynow"
README_URL = REPO_URL + "#readme"
DOCS_URL = REPO_URL + "/blob/main/docs/how-it-works.md"
SAMPLE_LINK = "./?sample=paddle"
SAMPLE_EMAIL_LINK = "./?sample=paddle&show=email"
SAMPLE_PDF_LINK = "app/static/whynow-sample-report-paddle.pdf"   # made by scripts/make_showcase.py
COPYRIGHT_YEAR = 2026
ANNOUNCEMENT = ("New: search by company number, or add a brand name in Filters", "#search")
ANNOUNCEMENT_SHORT = "New: search by company number"   # on phones, so it fits on one line
TEST_COUNT = 583                   # keep in step with the README badge (a test checks they match)

WHAT_YOU_GET_TITLE = "Inside every report"
WHAT_YOU_GET_SUB = "Four things you get from a single search."
WHAT_YOU_GET = [
    {"pill": "About 45 seconds", "title": "Account research",
     "line": "A sourced brief on any UK company, from official and public data.",
     "best_for": "Sales teams, job seekers and founders researching a company.",
     "bullets": ["Companies House status, directors, owners and filings",
                 "News and buying signals from the last 6 months",
                 "Brands found under their registered name",
                 "Every fact linked to its source"],
     "primary": ("Research a company", "#search"), "secondary": ("See a sample report", SAMPLE_LINK)},
    {"pill": "Scored 1 to 10", "title": "Fit scoring",
     "line": "An ICP fit score against what you sell, with the reasons behind it.",
     "best_for": "Deciding who to contact first.",
     "bullets": ["2 to 3 sourced reasons for every score",
                 "Company-size rules checked in code, not left to the AI",
                 "Scored against your own offer",
                 "A suggested role to contact, with a LinkedIn search"],
     "primary": ("See a scored report", SAMPLE_LINK), "secondary": ("How scoring works", DOCS_URL)},
    {"pill": "Under 120 words", "title": "Outreach writing",
     "line": "A short email that opens with a real, recent trigger.",
     "best_for": "Personal first emails at speed.",
     "bullets": ["Opens with a cited trigger, never generic flattery",
                 "Written for a Head of Sales, Head of RevOps or Founder / CEO",
                 "A LinkedIn connection note from the same request",
                 "A two-line call opener"],
     "primary": ("See a sample email", SAMPLE_EMAIL_LINK), "secondary": ("How it works", DOCS_URL)},
    {"pill": "PDF and CSV", "title": "Exports and batch",
     "line": "Take the research into your CRM, or share it with your team.",
     "best_for": "Account planning and handovers.",
     "bullets": ["A printable PDF with clickable sources",
                 "A CRM-ready CSV row",
                 "Research a list of up to 10 companies, ranked by fit (owner mode on this demo)",
                 "Reports kept for 24 hours, so opening one again is free"],
     "primary": ("Download a sample PDF", SAMPLE_PDF_LINK), "secondary": ("How it works", DOCS_URL)},
]
SHOWCASE = {
    "heading": "Research an account in under a minute",
    "text": ("WhyNow checks Companies House, the company's website, recent news, buying signals and job ads, "
             "then writes a brief where every fact links to its source. In a live test of 15 UK companies it "
             "took about 45 seconds per report."),
    "slides": [("Report", "showcase-report.jpg", "The WhyNow report for Paddle: overview, key numbers and fit score"),
               ("Email", "showcase-email.jpg", "The outreach email, LinkedIn note and call opener for Paddle"),
               ("PDF", "showcase-pdf.jpg", "Page 1 of the printable PDF report for Paddle")],
}
# "Get 3 more searches today": a sign-up that unlocks extra searches for that visitor, today only
SIGNUP_BONUS_SEARCHES = 3
SIGNUP_TITLE = f"Get {SIGNUP_BONUS_SEARCHES} more searches today"
SIGNUP_CONSENT = "I agree to be contacted by Ved Prakash Pandey about WhyNow. See the privacy note."
SIGNUP_DONE = f"Done, you have {SIGNUP_BONUS_SEARCHES} more searches today"
UPSELL_TEXT = "Need more? Book a 15-minute call and I'll set you up."
PRIVACY_POINTS = [   # (bold start, the rest); the deletion line links the email address
    ("What's collected:", "your first name, last name and work email, when you sign up for extra searches."),
    ("Why:", f"to unlock {SIGNUP_BONUS_SEARCHES} extra searches for you today and, as you agreed, so Ved Prakash "
             "Pandey can contact you about WhyNow."),
    ("Where it's kept:", "a private Google Sheet that only Ved can open. WhyNow's server keeps only a scrambled code "
                         "(a hash) of your email, to allow one sign-up per email per day."),
    ("Never sold or shared", "with anyone."),
    ("To have your details deleted,", f"email {AUTHOR_EMAIL}."),
]
PRIVACY_NOTE = "\n\n".join(f"**{head}** {text}" for head, text in PRIVACY_POINTS).replace(
    f"email {AUTHOR_EMAIL}.", f"email [{AUTHOR_EMAIL}](mailto:{AUTHOR_EMAIL}).")

PROOF = [   # from the live test on 19 Nov 2026 (README "Results") and the test suite
    ("About 45s", "per report, on average"),
    ("15 of 15", "companies matched in a live test"),
    ("0", "unsourced claims reached a report"),
    (f"{TEST_COUNT}", "automated tests"),
]


# ---------------------------------------------------------------------------
# Running costs: limits and caches (keep WhyNow cheap to run)
# ---------------------------------------------------------------------------
VISITOR_LIVE_SEARCHES_PER_DAY = 2   # fresh reports per visitor per day (the sample and cached companies are free)
TOTAL_LIVE_SEARCHES_PER_DAY = 30    # fresh reports across all visitors per day
COMPANIES_HOUSE_CACHE_DAYS = 7      # Companies House replies are reused for 7 days (it's free, but polite and fast)
TAVILY_CACHE_HOURS = 24             # Tavily searches and page reads are reused for 24 hours (never paid for twice)
REPORT_CACHE_HOURS = 24             # finished reports are reused for 24 hours (no repeat Gemini requests)
CACHE_FOLDER = ".cache"             # git-ignored
USAGE_FOLDER = ".usage"             # git-ignored: the call log and daily search counts
TAVILY_CREDITS_PER_SEARCH = 1       # Tavily's price for a basic search
TAVILY_PAGES_PER_CREDIT = 5         # Tavily's price for reading pages: 1 credit per 5 pages
MAX_SEARCH_CHARS = 100              # longest company name or website accepted


# ---------------------------------------------------------------------------
# FAQ on the home page: real answers only (README and the code). (question, answer, links)
# Only the first FAQ_SHOWN are on the page (the rest are kept here for later).
# ---------------------------------------------------------------------------
FAQ_SHOWN = 5
FOOTER_TAGLINE = "Know the fit. Know the moment. Research any UK company in under a minute. Built by Ved Prakash Pandey."
FAQ = [
    ("What does WhyNow do?",
     "It researches any UK company from official and public sources, scores its fit from 1 to 10 against what "
     "you sell, finds a reason to reach out now, and writes a short email, LinkedIn note and call opener. "
     "A report takes about 45 seconds.", []),
    ("Where does the data come from?",
     "Companies House, the official UK register, for status, directors, owners and filings. Public web sources, "
     "found with Tavily, for the company's profile, website, recent news, buying signals and job ads. Google "
     "Gemini then writes the report from those sources only.", []),
    ("How do I know the facts are right?",
     "Every fact links to its source (S1, S2 and so on), so you can check it in one click. Code checks the AI's "
     "answer before you see it and removes any claim without a valid source, and every change is listed under "
     f"\"Behind the scenes\". Events older than {EVENT_WINDOW_MONTHS} months never count as a reason to reach out.", []),
    ("How is the fit score worked out?",
     "Against your ideal customer profile and the offer you set. Company-size bands are applied in code, not left "
     f"to the AI: {BEST_FIT_MIN_EMPLOYEES:,} to {BEST_FIT_MAX_EMPLOYEES:,} employees is the ideal range. Each score comes with 2 to 3 "
     "sourced reasons.", []),
    (f"Why only {VISITOR_LIVE_SEARCHES_PER_DAY} free searches a day?",
     f"Each live report costs real API credits (about {TAVILY_CREDITS_PER_REPORT} Tavily credits and 1 Gemini "
     f"request), so limits keep WhyNow free to try: {VISITOR_LIVE_SEARCHES_PER_DAY} per visitor and "
     f"{TOTAL_LIVE_SEARCHES_PER_DAY} in total each day. Sign up below for {SIGNUP_BONUS_SEARCHES} more today. "
     "The sample reports are always free.", []),
    ("Does it work outside the UK?",
     "UK only for now. WhyNow relies on Companies House, the official UK company register.", []),
    ("Is my search data stored?",
     "Your searches aren't logged: the call log records only which service was used, when, and the cost. To keep "
     f"costs down, results are cached on the server: reports for {REPORT_CACHE_HOURS} hours, web searches for "
     f"{TAVILY_CACHE_HOURS} hours and "
     f"Companies House data for {COMPANIES_HOUSE_CACHE_DAYS} days. The caches clear when the app restarts. The daily "
     "limit stores only a scrambled code (a hash) of your IP address and browser, never the IP address itself.", []),
    ("Who built it?",
     f"{AUTHOR_NAME}, a Business Development professional moving into GTM Engineering. WhyNow is the outbound "
     "partner to his n8n Inbound Lead Engine.",
     [("Portfolio", PORTFOLIO_URL), ("LinkedIn", AUTHOR_LINKEDIN), ("GitHub", AUTHOR_GITHUB)]),
]
