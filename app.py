from flask import Flask, request, render_template, redirect, url_for, session, send_from_directory, abort
from werkzeug.utils import secure_filename
import os
import re
import smtplib
from email.mime.text import MIMEText

import PyPDF2
import docx

from calculate_accuracy import calculate_accuracy

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "docx"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(file_path):
    text = []
    with open(file_path, "rb") as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            page_text = page.extract_text() or ""
            text.append(page_text)
    return "\n".join(text)


def extract_text_from_docx(file_path):
    document = docx.Document(file_path)
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


def extract_text(file_path, filename):
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(file_path)
    if lower.endswith(".docx"):
        return extract_text_from_docx(file_path)
    return ""


def extract_emails(text):
    email_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
    return re.findall(email_pattern, text)


def send_email(sender_email, sender_password, receiver_emails, subject, message):
    """Send a single email to all recipients at once."""
    recipients = [e for e in (receiver_emails or []) if e]
    if not recipients:
        print("No recipient emails to send.")
        return False
    try:
        msg = MIMEText(message)
        msg["Subject"] = subject
        msg["From"] = sender_email
        msg["To"] = sender_email
        msg["Bcc"] = ", ".join(recipients)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(sender_email, sender_password)
            smtp.sendmail(sender_email, [sender_email] + recipients, msg.as_string())

        print(f"Email sent successfully to {len(recipients)} recipient(s).")
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False


def safe_upload_path(filename):
    safe = secure_filename(filename)
    if not safe:
        abort(404)
    path = os.path.join(app.config["UPLOAD_FOLDER"], safe)
    if not os.path.exists(path):
        abort(404)
    return safe, path


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_files():
    files = request.files.getlist("files")
    raw_skills = request.form.get("skills", "")
    skills = [s.strip() for s in raw_skills.split(",") if s.strip()]

    session["skills"] = skills
    matched = []

    for file in files:
        if not file or not file.filename or not allowed_file(file.filename):
            continue

        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(file_path)

        text = extract_text(file_path, filename)

        if skills and all(
            re.search(r"\b" + re.escape(skill) + r"\b", text, re.IGNORECASE)
            for skill in skills
        ):
            emails = []
            seen = set()
            for email in extract_emails(text):
                if email not in seen:
                    seen.add(email)
                    emails.append(email)
            preview = re.sub(r"\s+", " ", text).strip()[:600]
            matched.append({
                "filename": filename,
                "emails": emails,
                "preview": preview,
            })

    session["matched"] = matched
    session["selected"] = [m["filename"] for m in matched]
    session["emails"] = []
    session["skill_resumes"] = {}

    dataset_path = os.path.join(BASE_DIR, "Data", "resumes_dataset.csv")
    if not os.path.exists(dataset_path):
        dataset_path = os.path.join(BASE_DIR, "data", "resumes_dataset.csv")
    # keep legacy metric printout
    legacy = {", ".join(skills): [m["filename"] for m in matched]}
    accuracy = calculate_accuracy(legacy, skills, dataset_path)
    print(f"Calculated Accuracy: {accuracy:.2f}%")

    return redirect(url_for("review"))


@app.route("/review")
def review():
    matched = session.get("matched", [])
    skills = session.get("skills", [])
    return render_template("review.html", matched=matched, skills=skills)


@app.route("/confirm_selection", methods=["POST"])
def confirm_selection():
    selected = request.form.getlist("selected")
    matched = session.get("matched", [])
    selected_set = set(selected)

    chosen = [m for m in matched if m["filename"] in selected_set]
    session["selected"] = [m["filename"] for m in chosen]

    emails = []
    seen = set()
    for m in chosen:
        for email in m.get("emails", []):
            if email not in seen:
                seen.add(email)
                emails.append(email)
    session["emails"] = emails

    skills = session.get("skills", [])
    group_key = ", ".join(skills) if skills else "matches"
    session["skill_resumes"] = {group_key: [m["filename"] for m in chosen]}

    return redirect(url_for("email_page"))


@app.route("/uploads/<filename>")
def download_file(filename):
    safe, _ = safe_upload_path(filename)
    return send_from_directory(app.config["UPLOAD_FOLDER"], safe)


@app.route("/preview/<filename>")
def preview_file(filename):
    safe, path = safe_upload_path(filename)
    if safe.lower().endswith(".pdf"):
        # Serve the PDF directly; browsers can render it in an iframe.
        return send_from_directory(app.config["UPLOAD_FOLDER"], safe)

    # For DOCX (or others), show extracted text as a simple readable page.
    try:
        text = extract_text(path, safe)
    except Exception as e:
        text = f"Could not preview this file: {e}"
    return render_template("preview.html", filename=safe, text=text)


@app.route("/email", methods=["GET", "POST"])
def email_page():
    if request.method == "POST":
        message = request.form.get("message", "")
        session["email_content"] = message

        sender_email = os.environ.get("SENDER_EMAIL", "Your_email")
        sender_password = os.environ.get("SENDER_APP_PASSWORD", "Your_app_passkey")

        emails = session.get("emails", [])
        send_email(sender_email, sender_password, emails, "Hello from Python!", message)

        return redirect(url_for("results"))

    selected = session.get("selected", [])
    emails = session.get("emails", [])
    return render_template("email.html", selected=selected, emails=emails)


@app.route("/results")
def results():
    skill_resumes = session.get("skill_resumes", {})
    selected = session.get("selected", [])
    return render_template("results.html", skill_resumes=skill_resumes, selected=selected)


if __name__ == "__main__":
    app.run(debug=True)