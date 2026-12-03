"""
Make the files behind the home page's product showcase and 'Download a sample PDF' (free: no API calls).

    .venv/bin/python -m scripts.make_showcase

1. static/whynow-sample-report-paddle.pdf: the real PDF export of the saved Paddle sample, with its saved email.
2. static/showcase-pdf.jpg: page 1 of that PDF as a picture (made with the Mac's built-in 'sips' tool).
The other two pictures (showcase-report.jpg, showcase-email.jpg) are screenshots of the sample report in the
app, taken with headless Chrome at 1280px wide and saved as JPEG (see docs/how-it-works.md, "Showcase pictures").
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path

from whynow import exports, settings

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"


def main():
    STATIC.mkdir(exist_ok=True)
    sample = json.loads((ROOT / settings.SAMPLE_REPORT_FILE).read_text())
    saved_on = datetime.strptime(sample["saved_on"], "%d %b %Y").date()   # e.g. "18 Nov 2026": the PDF shows that date
    pdf = exports.report_to_pdf(sample, sample.get("saved_email"), today=saved_on)
    pdf_path = STATIC / Path(settings.SAMPLE_PDF_LINK).name
    pdf_path.write_bytes(pdf)
    print(f"Saved {pdf_path.relative_to(ROOT)} ({len(pdf) // 1024} KB)")
    picture = STATIC / "showcase-pdf.jpg"
    subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "70", "-Z", "1400",
                    str(pdf_path), "--out", str(picture)], check=True, capture_output=True)
    print(f"Saved {picture.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
