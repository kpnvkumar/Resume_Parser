# Resume Parser

Simple Flask app for uploading resumes (PDF/DOCX), matching them by skills, and emailing matched candidates.

## Setup

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

Then open http://127.0.0.1:5000.

## Notes

- Upload PDF/DOCX resumes and enter comma-separated skills; a resume matches only if all skills are found.
- Uploaded files are stored in `uploads/`.
- Email sending uses Gmail SMTP. Set these environment variables before using the email step:
  - `SENDER_EMAIL`
  - `SENDER_APP_PASSWORD` (Gmail app password)
- `Data/resumes_dataset.csv` is used by `calculate_accuracy.py` for the sample accuracy calculation printed to the terminal.