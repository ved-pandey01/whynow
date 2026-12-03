"""
whynow/leads.py: the "Get 3 more searches today" sign-up.

check() validates the form. save() appends one row to a private Google Sheet with a service account
(Sheets API through google-auth, already installed for Gemini; no new packages). The credentials only ever
live in Streamlit secrets (deployed) or .env plus a git-ignored JSON file (local), never in GitHub.
If the Sheet isn't set up or Google doesn't answer, saving is skipped and the visitor still gets their
searches. The server log never contains a name, an email address or a key.
"""

import re
import sys
from datetime import datetime

from whynow import config

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
MAX_NAME, MAX_EMAIL = 50, 120
SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
TIMEOUT_SECONDS = 10


def clean(text):
    return " ".join((text or "").split())


def check(first, last, email, consent):
    """A list of friendly problems with the form (empty when it's fine)."""
    problems = []
    if not clean(first) or not clean(last):
        problems.append("Please add your first and last name.")
    elif len(clean(first)) > MAX_NAME or len(clean(last)) > MAX_NAME:
        problems.append(f"Names can be up to {MAX_NAME} characters.")
    if len(clean(email)) > MAX_EMAIL or not EMAIL_PATTERN.match(clean(email)):
        problems.append("Please enter a valid work email, e.g. name@company.com.")
    if not consent:
        problems.append("Please tick the box to agree to be contacted.")
    return problems


def sheet_setup():
    """(sheet id, service account details) from secrets, or (None, None) when the Sheet isn't set up."""
    sheet_id = config.get_secret("GOOGLE_SHEET_ID")
    account = config.get_secret_table("google_service_account", file_setting="GOOGLE_SERVICE_ACCOUNT_FILE")
    return (sheet_id, account) if sheet_id and account else (None, None)


def _session(account):
    """An authorised connection to Google as the service account (tests replace this)."""
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    credentials = service_account.Credentials.from_service_account_info(account, scopes=[SHEETS_SCOPE])
    return AuthorizedSession(credentials)


def save(first, last, email, where, now=None):
    """
    Add one row to the Sheet: date and time, first name, last name, email, consent, where it was submitted.
    True if saved, False if skipped (not set up) or Google didn't accept it. Never raises.
    """
    sheet_id, account = sheet_setup()
    if not sheet_id:
        print("WhyNow sign-up: Google Sheet not set up, so the sign-up wasn't saved.", file=sys.stderr)
        return False
    row = [(now or datetime.now()).strftime("%Y-%m-%d %H:%M"), clean(first), clean(last), clean(email), "yes", where]
    try:
        reply = _session(account).post(
            f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/A1:append",
            params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},   # RAW: text is never run as a formula
            json={"values": [row]}, timeout=TIMEOUT_SECONDS)
        reply.raise_for_status()
        return True
    except Exception as e:   # a Sheet problem never stops the visitor getting their searches
        print(f"WhyNow sign-up: couldn't save to the Google Sheet ({type(e).__name__}).", file=sys.stderr)
        return False
