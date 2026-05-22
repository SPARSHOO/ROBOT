import os
import re
from pathlib import Path

import pdfplumber
from flask import Flask, flash, redirect, render_template, request, url_for

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)
ALLOWED_EXTENSIONS = {"pdf"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.secret_key = "replace-with-a-strong-secret"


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


def find_query_matches(text: str, query: str) -> list[str]:
    if not query:
        return []
    escaped = re.escape(query)
    regex = re.compile(rf"(.{{0,40}}{escaped}.{{0,40}})", re.IGNORECASE)
    return [m.group(1).strip() for m in regex.finditer(text)]


@app.route("/", methods=["GET", "POST"])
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
            filename = file.filename
            filepath = UPLOAD_FOLDER / filename
            file.save(filepath)

            extracted_text = extract_text_from_pdf(str(filepath))
            parsed_data = parse_hospital_data(extracted_text)
            query = request.form.get("query", "").strip()
            query_results = find_query_matches(extracted_text, query)
        else:
            flash("Please upload a valid PDF file.")
            return redirect(request.url)

    return render_template(
        "index.html",
        extracted_text=extracted_text,
        parsed_data=parsed_data,
        query=query,
        query_results=query_results,
    )


if __name__ == "__main__":
    app.run(debug=True)
