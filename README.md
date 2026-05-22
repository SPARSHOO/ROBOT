# Hospital PDF Reader

A Flask-based website that extracts data from PDF hospital records and displays parsed patient details in a modern interface.

## Features
- Upload PDF files
- Extract text with `pdfplumber`
- Detect hospital fields such as Patient Name, ID, DOB, Age, Gender, Admission Date, Diagnosis, and Doctor
- Search within extracted PDF text
- Beautiful responsive frontend

## Run locally
```bash
pip install -r requirements.txt
python app.py
```

## Notes
- The project is currently configured as a local git repository.
- Add a GitHub remote and push to publish it to your GitHub account.
