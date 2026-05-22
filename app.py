import os
import re
import sys
from pathlib import Path

import pdfplumber
from flask import (
    Flask,
    flash,
    redirect,
    render_template_string,
    request,
)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)
ALLOWED_EXTENSIONS = {"pdf"}


TEMPLATE = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>ROBOT — Hospital PDF Intelligence</title>
  <style>
  /* Minimal embedded CSS inspired by the project style */
  :root{--bg:#081127;--surface:rgba(255,255,255,0.07);--text:#eef2ff;--muted:#9aa7bf;--accent:#4f9bff}
  *{box-sizing:border-box}
  body{margin:0;min-height:100vh;font-family:Inter,system-ui,Segoe UI,Arial;background:linear-gradient(180deg,#06101e,#091724);color:var(--text)}
  .wrap{max-width:1100px;margin:28px auto;padding:20px}
  header{display:flex;align-items:center;justify-content:space-between;padding:10px 0}
  .logo{font-weight:800;color:var(--accent);font-size:1.25rem}
  nav a{color:var(--muted);margin-left:16px;text-decoration:none}
  .hero{display:grid;grid-template-columns:1fr 360px;gap:24px;background:linear-gradient(180deg,rgba(79,155,255,0.04),transparent);padding:28px;border-radius:14px;border:1px solid rgba(255,255,255,0.04)}
  h1{margin:0 0 8px;font-size:clamp(1.6rem,3.2vw,2.4rem)}
  .lead{color:var(--muted);margin:0}
  form{display:flex;gap:8px;margin-top:14px}
  input[type=file],input[type=text]{padding:12px;border-radius:10px;border:1px solid rgba(255,255,255,0.06);background:rgba(255,255,255,0.02);color:var(--text)}
  button{background:linear-gradient(90deg,var(--accent),#76e2ff);border:none;padding:12px 18px;border-radius:10px;color:#031127;font-weight:700;cursor:pointer}
  .card{background:rgba(255,255,255,0.02);padding:18px;border-radius:12px;border:1px solid rgba(255,255,255,0.03);margin-top:18px}
  .grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
  pre{white-space:pre-wrap;color:#e6eef8;background:#021124;padding:12px;border-radius:8px;overflow:auto}
  @media(max-width:900px){.hero{grid-template-columns:1fr}.grid{grid-template-columns:1fr}}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="logo">ROBOT</div>
      <nav>
        <a href="#services">Services</a>
        <a href="#how">How it works</a>
        <a href="#contact">Contact</a>
      </nav>
    </header>

    <section class="hero">
      <div>
        <h1>Smart hospital record extraction from any PDF</h1>
        <p class="lead">Upload medical documents and automatically extract patient details, diagnoses, admission data and more.</p>
        <form method="post" enctype="multipart/form-data">
          <input id="pdf_file" name="pdf_file" type="file" accept="application/pdf" required>
          <input id="query" name="query" type="text" placeholder="Search keyword (optional)">
          <button type="submit">Upload</button>
        </form>
      </div>
      <aside>
        <div class="card">
          <strong>Quick Info</strong>
          <p style="color:var(--muted);margin:8px 0 0;">Parses patient name, ID, DOB, diagnosis, doctor and more. Use in clinical workflows.</p>
        </div>
      </aside>
    </section>

    {% if parsed_data %}
    <section class="card">
      <h3>Parsed Hospital Data</h3>
      <div class="grid" style="margin-top:12px">
        {% for key,value in parsed_data.items() %}
          <div class="card" style="padding:12px">
            <strong>{{ key }}</strong>
            <div style="color:var(--muted);margin-top:6px">{{ value }}</div>
          </div>
        {% endfor %}
      </div>
    </section>
    {% endif %}

    {% if query_results %}
    <section class="card">
      <h3>Search Results for "{{ query }}"</h3>
      {% for r in query_results %}
        <div style="margin-top:8px;padding:10px;background:rgba(255,255,255,0.01);border-radius:8px">{{ r }}</div>
      {% endfor %}
    </section>
    {% endif %}

    {% if extracted_text %}
    <section id="contact" class="card">
      <h3>Extracted PDF Text</h3>
      <pre>{{ extracted_text }}</pre>
    </section>
    {% endif %}

    <footer style="margin-top:20px;color:var(--muted);font-size:13px">© {{ now().year }} ROBOT — Hospital PDF extraction</footer>
  </div>
</body>
</html>
"""


app = Flask(__name__)
app.secret_key = os.environ.get("ROBOT_SECRET", "change-me-locally")


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(path: str) -> str:
    text_parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def parse_hospital_data(text: str) -> dict:
    patterns = {
        "Patient Name": r"(?:Patient Name|Name)[:\s]*([A-Za-z ,.-]+)",
        "Patient ID": r"(?:Patient ID|ID|Hospital No\.|Hospital Number)[:\s]*(\w+)",
        "Date of Birth": r"(?:DOB|Date of Birth)[:\s]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        "Age": r"(?:Age)[:\s]*(\d{1,3})",
        "Gender": r"(?:Gender|Sex)[:\s]*(Male|Female|M|F|male|female)",
        "Admission Date": r"(?:Admission Date|Admit Date)[:\s]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        "Diagnosis": r"(?:Diagnosis|Dx)[:\s]*(.+)",
        "Doctor": r"(?:Doctor|Physician|Consultant)[:\s]*([A-Za-z .,-]+)",
    }

    extracted = {}
    for label, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        extracted[label] = match.group(1).strip() if match else "Not found"
    return extracted


def find_query_matches(text: str, query: str) -> list:
    if not query:
        return []
    escaped = re.escape(query)
    regex = re.compile(rf"(.{{0,60}}{escaped}.{{0,60}})", re.IGNORECASE)
    return [m.group(1).strip() for m in regex.finditer(text)]


@app.template_global()
def now():
    from datetime import datetime

    return datetime.utcnow()


@app.route("/", methods=("GET", "POST"))
def index():
    extracted_text = ""
    parsed_data = {}
    query = ""
    query_results = []

    if request.method == "POST":
        if "pdf_file" not in request.files:
            flash("No file part in request")
            return redirect(request.url)

        file = request.files["pdf_file"]
        if file.filename == "":
            flash("No PDF selected")
            return redirect(request.url)

        if file and allowed_file(file.filename):
            # save safely
            filename = os.path.basename(file.filename)
            dst = UPLOAD_FOLDER / filename
            file.save(dst)

            extracted_text = extract_text_from_pdf(str(dst))
            parsed_data = parse_hospital_data(extracted_text)
            query = (request.form.get("query") or "").strip()
            query_results = find_query_matches(extracted_text, query)
        else:
            flash("Please upload a valid PDF file.")
            return redirect(request.url)

    return render_template_string(
        TEMPLATE,
        extracted_text=extracted_text,
        parsed_data=parsed_data,
        query=query,
        query_results=query_results,
    )


def main():
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)


if __name__ == "__main__":
    # quick syntax check for PDF dependency
    try:
        import pdfplumber  # noqa: F401
    except Exception as e:
        print("Warning: pdfplumber import failed:", e, file=sys.stderr)
    main()

