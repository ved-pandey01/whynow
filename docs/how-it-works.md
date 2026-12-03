# How WhyNow works

The detail behind the [README](../README.md): every step of the app, the code checks on the AI, running costs and error handling.

## Using the app
```
.venv/bin/streamlit run app.py
```
Your browser opens at http://localhost:8501. Then:
1. Type a company name or website in the search bar and press **Research →** (or Enter). What you're selling is pre-filled from [whynow/settings.py](../whynow/settings.py). Open the small **Change offer** link to edit it, then press **Apply offer** ("Offer applied ✓" confirms it). WhyNow uses it to score the fit and write your email, and remembers it for the rest of your visit, so every company is scored against it. An empty box means the default offer. Each report says which offer it was scored against, under the fit score ("Scored against: …"), with a **(change)** link that opens the offer box.
   - Or click one of the **Try:** chips under the search bar (Cognism, Darktrace, Paddle). Each chip uses a fixed Companies House number, so it always opens the right company, and goes straight to the report. The chips are set in `TRY_COMPANIES` in whynow/settings.py. The first click on each costs about 10 Tavily credits, then it's cached for 24 hours. Each counts as a live search (see Running costs).
2. Pick the right company. Each Companies House match is a small card showing its industry, size, founded year and city. The biggest companies come first. You get a warning if none of them is a close match.
3. Click **Research this company** (usually 20–45 seconds). While it runs, a card ticks off the live steps: finding the company on Companies House, reading recent news, checking reasons to reach out, scoring the fit and writing the report. The report shows:
   - a banner with the logo and a 3–4 sentence overview (what they do and their main products, who their customers are, one notable fact), every sentence with its source tag, plus **Read more** (5–7 sentences and a link to the About page or website, only if a source gives it); fewer sentences if the sources don't support more. Next to it, a profile card (industry, HQ, website, LinkedIn followers)
   - **More about [company]** (closed until you open it), with four cards, each saying "Not found in public sources" rather than guessing:
     - **Key people:** current directors from Companies House (role and appointment date), each with a LinkedIn search link (the link only, nothing is scraped)
     - **Owners:** current people or companies with significant control, from Companies House, in plain English (e.g. "owns 75–100% of shares")
     - **Competitors:** up to 4 similar companies named in the company profile, with its source tag
     - **Hiring now:** the number of open roles listed in the company profile, plus example roles from job adverts, sales roles first. This uses the one extra Tavily search per report (about 11 credits in all)
   - key stat tiles (if funding is reported in more than one currency, the first is shown as the total and the others in small grey text), and the fit score as a colour-coded badge (green 7–10, amber 4–6, red 1–3)
   - who to contact, "Why reach out now" tiles with icons and how recent each one is (e.g. "Funding · 3 weeks ago", worked out from the source's own date; undated sources such as many job adverts show no age), recent news, what we couldn't find, and sources

   Every small `S1`-style tag links to its source.
4. Use **Download PDF** (a clean, printable report with the WhyNow logo and every source as a clickable link) or **Download CSV** (one CRM-ready row: company, company number, website, employees, fit score, top reasons to reach out, directors, competitors, email subject, email body, report date) at the top of any report. Both include the email once it's been created.
5. Choose who the email is for (**Head of Sales**, **Head of RevOps** or **Founder / CEO**; Head of Sales by default), then click **Create email for this company** and **Copy** it. Each persona gets its own angle: sales = meetings and pipeline, RevOps = tools and data, founder = growth and cost (set in `EMAIL_PERSONAS` in whynow/settings.py). Each email is kept, so switching back is free.
   - The same single AI request also writes a **LinkedIn connection note** (300 characters at most; if it's longer, code cuts it at the last full sentence) and a **2-line call opener**, each with its own Copy button. All three use only facts from the report. For scores of 3 or under, a note says it's probably not worth contacting.
6. Open "Behind the scenes" to see what code changed in the AI's answer and how long each step took.
7. To start again, click the **WhyNow** logo in the top bar or **← Back to home** above the report. Both clear the current report.

**Research a list:** click **Research a list** next to the Try chips and upload a CSV of up to 10 companies (one per row, as names or websites; a `company` or `website` column is used if there is one). WhyNow researches them one by one with the live steps and an overall progress bar, then shows a table ranked by fit score with a **View report** link for each (it opens `?report=<id>` from the 24-hour cache) and **Download all as CSV**. Brands registered under another name are found the same way as a single search (e.g. "Gousto (registered as SCA INVESTMENTS LIMITED)"). A company with no close Companies House match and no registered name in public sources is listed as such, never guessed, and a problem with one company doesn't stop the rest. It warns you first: each company uses about 10 Tavily credits and 1 Gemini request, unless it was researched in the last 24 hours. Research a list is only shown in owner mode. Batch mode doesn't write emails, to save AI quota; open any report to create one. The simple parts (reading the list, ranking) are in [whynow/batch.py](../whynow/batch.py).

**See a sample report:** on the home page, click **See a sample report** next to the search bar (a real result for Paddle, saved 18 Nov 2026). You can also link straight to it with `http://localhost:8501/?sample=paddle` (or `?sample=1`). Saved samples also exist for the other two Try companies: `?sample=cognism` and `?sample=darktrace` (all three are in the **Sample report** menu, free and never counted). A link ending in `?company=Monzo` fills in the company and shows the company list straight away. Only the free Companies House search runs: no free search is used until you choose a company, and the paid public-sources lookup for brand names only runs when you press Research yourself. It uses no API calls and needs no keys. To refresh it: `.venv/bin/python -m scripts.save_sample` (add `--company cognism` or `--company darktrace` for the others; each uses the Try chip's fixed company number). The research is saved first in `.cache/` (git-ignored), so if the AI step fails, running it again costs no Tavily credits.

Results are cached: looking up the same company again within 24 hours costs no API credits (all the steps tick at once). See **Running costs** below. Stop the app with `Ctrl + C` in the terminal.

## Under the hood
- **Companies House lookup** ([whynow/sources/uk_companies_house.py](../whynow/sources/uk_companies_house.py)): finds UK companies by name or website, ranks exact name matches first, and fetches status, industry codes, founded date, address and recently appointed directors. Every fact links to its public Companies House page. Dissolved, insolvent or dormant companies are flagged as "not worth contacting" by code, not by the AI.
  - Try it: `.venv/bin/python -m whynow.sources.uk_companies_house "Cognism"`
  - Tip: typing the website (e.g. `paddle.com`) finds the right company more reliably than a short name.
  - **Finding any company:** search by name, website or company number (8 digits, or 2 letters and 6 digits such as SC123456). Case, punctuation, apostrophes, "&" and endings like Ltd, Limited or PLC (even a misspelt "Limted") don't matter. Companies House's own search isn't fuzzy, so when nothing matches closely WhyNow tries small spelling changes (at most 24 free, cached calls) and says "Did you mean …?". A one-word search with no exact match also checks for a large company one spelling change away ("Gregs" → GREGGS PLC). Very short brands also search their group name ("BT" → BT GROUP PLC). If Companies House returns names but none share a word with the search, the nearest names are shown with a warning, never "no results". The picker shows up to 10 matches, each with its company number, status, incorporation date and postcode. After a company number search, the report uses the official Companies House name for its title, logo, "More about", the LinkedIn button and every news, website and signal search (never the number). If nothing matches, the page suggests checking the spelling or searching by company number. Run `.venv/bin/python -m scripts.search_check` (free) to test 20 searches.
  - **Filters** (under the search bar, closed by default): **Location** (town or postcode, e.g. Bedford), **Industry** (a SIC code like 62012, or a keyword like "software", turned into SIC codes from the official list) and **Include dissolved companies** (off by default). Nothing is hidden silently: the page names any closed companies the default hides, and any close matches that Location or Industry hide. With a location or industry, WhyNow uses the free Companies House advanced search.
  - **Cleaner search text:** words after a spaced dash or in brackets are ignored, so "BT Local Business – Home Counties North" searches for "BT Local Business" first (names like "Rolls-Royce" are left alone).
  - **No unrelated names:** a company is only listed if its name shares a main word with the search. Legal, filler and generic words (Ltd, Group, Local, Business, Services…) don't count, so "BT Local Business" only lists names containing "BT".
  - **Brands with a different registered name:** if Companies House has no active close match (e.g. "Gousto" only finds a dissolved takeaway), WhyNow looks for the registered name or company number in public sources: the company's profile page, then its website footer, terms and privacy pages (about 2 Tavily credits). It then looks that up on Companies House, using the company number first, or a name only if it's an exact, active match. The picker shows "Gousto (registered as SCA INVESTMENTS LIMITED)" with a link to where it was found. Nothing is guessed: if no source states it, the page says so. Closed companies are hidden unless "Include dissolved companies" is turned on in Filters.
  - **Brand name or website (optional), in Filters:** some brands trade under a different name from their legal one (The AA is AUTOMOBILE ASSOCIATION DEVELOPMENTS LIMITED, at theaa.com). Search for the legal name or company number as usual, and type the brand or website in this box. The research then uses it for the news, website and LinkedIn searches, and the report shows it as the title with the legal name underneath. It never hides companies from the list. A brand name gives a better title than a website.
  - **Brands with a new owner:** if the registered company's name doesn't include the brand, and Companies House has a closed company named after the brand that was set up around the brand's founding year, the brand has changed hands. The report then shows "This brand is now owned by [company]. Some details may describe the former business." at the top (and in the PDF), and the founded date comes from Companies House. Real case: Cazoo, now run by MOTORS.CO.UK LIMITED after CAZOO GROUP LTD closed.
  - **Holding companies newer than the brand:** when the matched company was registered after the brand began (often a holding company, spotted by its industry code, group accounts or a name like "Holdings" or "Group"), "Founded" shows the brand's year from the sources (the company profile, or a "founded in …" line in a fetched page) with a note such as "Holding company registered 2021". If no source gives the brand's year, "Founded" says "not found" rather than passing off the registration year. Real cases: ONFIDO HOLDINGS LIMITED (registered 2021), RIGHTMOVE PLC (2007, brand from 2000), HUBOO TECH LIMITED ("Company registered 2024", brand from 2017).
  - **Typed websites checked against the website itself:** if Companies House alone can't tell which company is behind a website (the top match doesn't contain the website and isn't an exact-name company with filed accounts), WhyNow reads the site's footer or terms for the registered name. Real cases: tide.co → TIDE PLATFORM LTD, ravelin.com → RAVELIN TECHNOLOGY LTD.
  - **Main company before deal vehicles:** names with Midco, Bidco, Topco, Holdco (or Finco, Debtco, Propco) are listed after the main company, unless you typed that name (real case: DARKTRACE MIDCO I LIMITED was ranked above DARKTRACE HOLDINGS LIMITED).
  - **Big companies first:** Companies House lists similar names roughly alphabetically, so for "Howden" the big companies were buried under local firms. The app fetches 100 matches, checks the size of the most likely 25 from the type of accounts they file (group, full, small, micro…), and lists the biggest first. Companies House has no staff counts, so this is a guide. Headcount comes later, from the company profile.
  - Industry (SIC) codes come with their **official meanings** from Companies House, stored in [data/sic_codes.csv](../data/sic_codes.csv) (all 731 codes). The AI never has to guess what a code means.

- **News, signals and company card** ([whynow/sources/news_tavily.py](../whynow/sources/news_tavily.py)), using Tavily:
  - **Company card:** headcount and its yearly trend, funding rounds, B2B/SaaS, website. It's only used if one of these confirms it's the company we found: its legal name matches, its website matches, or its name *and* head office city both match Companies House. Each report says how its card was confirmed. If the full name finds no card (e.g. "Sage Group"), one more search tries the short name ("Sage").
  - **News:** recent articles with the company in the headline.
  - **"Why reach out now" signals:** targeted searches for sales hiring, funding, new sales leaders, expansion and layoffs.
  - **Website:** homepage text, so the AI knows what the company actually does.
  - Searches include the website and a topic word from the company card. That stops brands that are ordinary words ("Paddle") pulling in unrelated stories.
  - Try it (about 9 Tavily credits): `.venv/bin/python -m whynow.sources.news_tavily "Paddle" "PADDLE.COM MARKET LIMITED" "paddle.com"`

- **AI report** ([whynow/report.py](../whynow/report.py), [whynow/ai/](../whynow/ai/), [whynow/models.py](../whynow/models.py)):
  - Every fetched fact gets a source ID (S1, S2…). Gemini sees **only** those sources and must cite them.
  - **Code checks the AI's work:**
    - claims citing sources we didn't fetch are removed
    - news picks must be real stories from the last 6 months
    - any recent story used as a "Why reach out now" signal also appears under "Recent news", so the two never disagree
    - **only events from the last 6 months count:** older dated search results are left out before the AI sees them, so they never become a reason to reach out or affect the score (set by `EVENT_WINDOW_MONTHS` in whynow/settings.py)
    - **funding uses the real round date:** a news page dated this month can report an older round. If the company profile dates the last round more than 6 months ago and the signal mentions the same amount, code removes it (real case: Paddle's $25m was debt financing on 17 Aug 2025)
    - each fit reason appears once: when code adds the company-size reason, the AI's own size reason is removed
    - sources are numbered S1, S2, S3… in order with no gaps, and every tag matches
    - the email (written only when asked) may only use facts already in the report, must be under 120 words and must open with a cited trigger
    - common American spellings in the email are corrected to British (e.g. personalize → personalise)
    - every change is listed under "Code checks"
  - **Hard rules in code, not AI:**
    - dissolved, insolvent or dormant companies score 1 with no AI call
    - company size bands, using headcount from the company profile:

      | Band | Employees | Effect on score |
      |---|---|---|
      | Best fit | 200–2,000 | no limit |
      | Good fit | 50–199 or 2,001–10,000 | at most 8, with the reason shown |
      | Weak fit | under 50 or over 10,000 | at most 3, plus a "low fit" warning |

    - if headcount isn't found, the AI judges size only from evidence in the sources
  - The AI provider sits behind one function ([whynow/ai/provider.py](../whynow/ai/provider.py)), so swapping Gemini for another model is a settings change.
  - **Backup models:** if the main Gemini model is busy, slow, rate-limited or retired, the request is tried with each model in `GEMINI_FALLBACK_MODELS` in turn, once each (gemini-3.5-flash, then gemini-3.5-flash-lite, then gemini-3.1-flash-lite). Each model has its own free daily allowance (the main model's is only 20 requests a day), so this keeps the app working on busy days. Key problems don't trigger it, because another model wouldn't help. The report and the email each end with a short "Written by [model]" line; if a backup model was used, the reason is shown under "Behind the scenes".
  - Try it (about 9 Tavily credits + 1–2 Gemini requests): `.venv/bin/python -m whynow.report "paddle.com"`

- **Time limits** (set in [whynow/settings.py](../whynow/settings.py)):
  - Every service has a limit: Companies House 15s, Tavily 20s per search, Gemini 60s with no hidden retries. A slow service gives a clear message instead of an endless wait.
  - One slow search is skipped with a note, and the rest carry on.
  - After 35 seconds of research, no new searches start, so the report stays near a minute.
  - Each report shows how long each part took.

## Running costs
WhyNow is built to be cheap to run. Every limit is in the "Running costs" section of [whynow/settings.py](../whynow/settings.py).
- **Daily limits:** each visitor gets **2 live searches a day**, with **30 a day across all visitors**. The sample report and any company researched in the last 24 hours are free and don't count. The count is kept on the server (a hash of the visitor's IP address and browser, never the IP itself), so a refresh doesn't reset it. When the limit is reached, a friendly message offers the sample report instead.
- **When a search counts:** only when research actually starts after **Research this company** (not when the company list is shown). A failed attempt is given back. Visitors see a small grey line under the search bar, e.g. "2 free searches left today" (hidden in owner mode).
- **Picking a company:** **Research this company** is the only way to start research (the name and card aren't clickable). The list then collapses, the live progress card appears under the search bar and the page scrolls to it; when the report is ready the page scrolls to its top. **Choose a different company** above the report brings the list back.
- **Caches** ([whynow/cache.py](../whynow/cache.py), on disk in `.cache/`, so they survive restarts):
  - Companies House replies: 7 days
  - Tavily searches and page reads: 24 hours, so the same Tavily request is never paid for twice
  - finished reports: 24 hours
- **Gemini:** one request per report and one for all the outreach (email, LinkedIn note and call opener). Over-long emails are trimmed by code, not a second request. Each model is tried once before the next backup.
- **Call log** ([whynow/usage.py](../whynow/usage.py)): every Gemini and Tavily call, including cache hits at no cost, is logged to `.usage/`. No keys or search text are logged.
- **Owner mode:** set `OWNER_PASSWORD` in `.env`, then open the page with `?owner=1` at the end of the address (e.g. `localhost:8501/?owner=1`) and use the **Owner login** box at the top of the page. Deployed, `OWNER_PASSWORD` goes in the app's Secrets on Streamlit Cloud; if it's missing, `?owner=1` shows a message saying how to add it. Without `?owner=1`, the owner area is never shown. The owner has no daily limit and sees **Research a list** and today's usage totals in "Behind the scenes". With no password set, owner mode is off.

## When something goes wrong
WhyNow never crashes: each problem gets a plain message saying what happened and what to try next.

| Problem | What you see |
|---|---|
| Company not found or misspelled | One short message: "No UK company found…" or "No close match…", ending "Tip: add a location in Filters, or type the company's website." |
| Only dissolved companies match | "No active company found…; only closed ones match: [names]. Turn on 'Include dissolved companies' in Filters to see them." |
| Industry filter matches nothing | "No industry matches…. Try a simpler word (e.g. software) or a SIC code (e.g. 62012)." |
| Companies House down or slow | "Companies House isn't responding right now. Try again in a few minutes; the sample report still works." |
| Tavily down or out of credits | The report still appears, with a note that news and reasons to reach out are unavailable and the score uses Companies House data only |
| All Gemini models busy | "The AI couldn't write the report right now…", noting that trying again won't use search credits (the research is cached for 24 hours) |
| No internet | "Couldn't connect to the internet. Check your connection and try again." |
| Bad CSV in Research a list | Separate messages for an empty file, a non-CSV file, a file that's too big, or no company names |
| Over-long search | The search box stops at 100 characters |

Anything unexpected shows "Something unexpected went wrong. Please try again in a minute." and prints only the error type (never a key) in the terminal. Each case has a mocked test in [tests/test_errors.py](../tests/test_errors.py).

## Downloads
- [whynow/exports.py](../whynow/exports.py) builds the CSV (Python's own `csv` module) and the PDF ([fpdf2](https://py-pdf.github.io/fpdf2/)), using only what's already in the report.
- The PDF uses the Inter font in [assets/fonts](../assets/fonts) (SIL Open Font Licence, included), so £, € and dashes print properly.

## Design
- Our own look in [whynow/ui/style.css](../whynow/ui/style.css): a dark navy hero, then a light page (#F7F8FC, navy #0B1430 text), up to 1200px wide. Every colour, size, space and corner is a token at the top of the file: one type scale (Inter Tight for headings, Inter for text), 8px spacing steps, 8/16/24px corners and one soft shadow. Text colours are checked for WCAG AA contrast in [tests/test_design.py](../tests/test_design.py).
- **Logo:** WhyNow's own mark, "WHYNOW" in Archivo (wide, black weight) on an emerald pill.
- **Top of every page:** a thin lavender announcement line, then a light, sticky navigation bar: Product, How it works, Sample report and Builder menus, a search button, **Book a call** and **Start research** (which scrolls to the search bar and puts the cursor in it). On phones the menus fold into one menu button. Outside links open in a new tab.
- **Headings:** Inter semi-bold (600), normal letter spacing, dark navy: section headings 48px, page titles 44px (the "Sample email" page and the company name on a report), card titles 28px. **Hero:** a calm text block on the left: the headline "Know the fit. Know the moment." on one line (about 34px, 60% of the earlier 56px, so it ends above "verified" in the description; 24px on phones), the two-line description, then the search bar with an outlined **See a sample report** button, and, right under the search box (aligned to its right edge, ending under **Research →**), a small light row: **Filters** · **Tailor report**. Each opens its panel right below, inside the hero (a dark glass card with white inputs), and the hero grows to fit. "Tailor report" asks "What you do, or why you're researching" and says: "Tell us what you do or why you're researching, and we'll tailor the fit score and email to it." The right side is left empty apart from a very faint grid of large rounded glass squares (thin light-blue edges) across the whole panel, on the navy-to-blue gradient with a soft teal glow in the top right. Gentle movement, CSS only: the teal glow drifts across the top right (20-second loop) and a soft band of light passes over the squares (16 seconds); both stop for visitors with "reduce motion" turned on. The small grey row (free searches left · Try: Cognism · Darktrace · Paddle) sits just below the hero, centred. The top of "What you get" shows on a 1440x900 screen. The hero and the report pages' search band are rounded panels (28px corners) with 24px of light page around them (16px on phones).
- **Samples menu:** a small "Sample reports" heading with Paddle, Cognism and Darktrace, then a divider, Sample email and Sample PDF. **Sample email** opens a page headed "Sample email" with the email card at the top, and a button to the full report. On a sample page, the Samples menu shows as active and that page's item is highlighted.
- **FAQ:** the first five real questions and answers above the footer (an accordion, first answer open), written in [whynow/settings.py](../whynow/settings.py) from the real limits (`FAQ_SHOWN` sets how many show).
- **Footer:** the logo and tagline across the top; then a compact sign-up form (placeholders, a consent line with a link to the privacy note popup, a small navy button) and four solid round icons (LinkedIn, GitHub, Email and Book a call) in the left column, about as wide as two link columns; the four link columns on the right.
- **Home page:** the hero (a CSS-only glass grid of rounded tiles, the WhyNow name, "Know the fit. Know the moment.", the quiet "Because…" line, the search bar and **See a sample report**), then **Inside every report** (a slightly smaller heading with the grey line "Four things you get from a single search.", then four cards: Account research, Fit scoring, Outreach writing, Exports and batch, each with working buttons), a **product showcase** (real screenshots of the Paddle sample: report, email and PDF, switched by dots with no page reload), the **results** (all measured: about 45s per report, 15 of 15 matched, 0 unsourced claims, and the test count) and a multi-column footer (Product, Builder, Resources and Contact, with Email and Book a call, plus LinkedIn, GitHub and email icons).
- **Report pages:** a slim dark band with the search bar, then the report on the light page in white cards. Light reads better for long, dense reports and matches the PDF.
- **Showcase pictures:** `.venv/bin/python -m scripts.make_showcase` remakes the sample PDF in `static/` and its page-1 picture (free, no API calls). The report and email pictures are 1280x800 screenshots of the sample report, saved as JPEG in `static/`. Streamlit serves that folder at `app/static/…` (`enableStaticServing` in `.streamlit/config.toml`).
- **Links:** `?sample=paddle&show=email` opens the sample report with its saved email, scrolled to the email.
- Each part of the page is a small function in [whynow/ui/components.py](../whynow/ui/components.py).
- **Safety:** all text fetched from the internet is escaped before it goes on the page, and links only allow http(s), so a web page title can never add code to WhyNow.
- Logos come from the company website's icon (DuckDuckGo's icon service), with the company's initials behind it as a fallback.

## Get 3 more searches today (sign-up)
- **Where:** a box in the footer's left column, and automatically in the "you've used today's free searches" card.
- **The form:** first name, last name, work email and a required consent box ("I agree to be contacted by Ved Prakash Pandey about WhyNow"), with a **Privacy note** popup (what's collected, why, never sold, and how to ask for deletion).
- **What it does:** checks the details, then gives that visitor 3 extra live searches for today. The 30-a-day total for everyone still applies. One sign-up per email and one per visitor each day. The server keeps only scrambled codes (hashes) of the visitor and the email, never the email itself ([whynow/usage.py](../whynow/usage.py)).
- **When everything is used:** "Need more? Book a 15-minute call and I'll set you up." with a **Book a call** button.
- **Saving the details:** one row per sign-up in a private Google Sheet (date and time, first name, last name, email, consent, where it was submitted), written with a Google service account ([whynow/leads.py](../whynow/leads.py)). If the Sheet isn't set up, or Google doesn't answer, the visitor still gets the searches and saving is skipped.

### Set up the Google Sheet (once, about 10 minutes)
1. **Make the Sheet.** Go to sheets.google.com and create a blank sheet, e.g. "WhyNow sign-ups". In row 1 type the headings: `Date`, `First name`, `Last name`, `Email`, `Consent`, `Where`. Copy the Sheet ID: the long code in its address between `/d/` and `/edit`.
2. **Make a Google Cloud project.** Go to console.cloud.google.com, click the project picker at the top, then **New project**, name it "WhyNow" and click **Create**.
3. **Turn on the Sheets API.** In that project, open **APIs & Services → Library**, search for "Google Sheets API", open it and click **Enable**.
4. **Make a service account** (a robot Google account for WhyNow). Open **IAM & Admin → Service accounts → Create service account**, name it "whynow-signups", click **Create and continue**, skip the optional roles, then **Done**.
5. **Make its key.** Click the new service account, open **Keys → Add key → Create new key → JSON → Create**. A JSON file downloads. Treat it like a password: never email it or upload it to GitHub.
6. **Share the Sheet with it.** Copy the service account's email (it ends in `iam.gserviceaccount.com`). In your Sheet, click **Share**, paste that email, choose **Editor**, untick "Notify people" and click **Share**.
7. **Add the secrets on Streamlit Cloud.** On share.streamlit.io, click **⋮** next to WhyNow, then **Settings → Secrets**. Add `GOOGLE_SHEET_ID = "your-sheet-id"`, then a `[google_service_account]` section with each field from the JSON file, in the format of [.streamlit/secrets.toml.example](../.streamlit/secrets.toml.example). Copy the `private_key` exactly as it is, including the `\n` parts. Click **Save**; the app restarts.
8. **Locally (optional).** Make a folder called `secrets` in the project (it's git-ignored), move the JSON file into it, and add to `.env`: `GOOGLE_SHEET_ID=your-sheet-id` and `GOOGLE_SERVICE_ACCOUNT_FILE=secrets/<the file name>.json`.
9. **Test it.** Open the app, fill in the sign-up box in the footer, and check a new row appears in the Sheet. If not, the app's logs (**Manage app**) say why, without any names or emails.
