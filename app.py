"""Web app to generate updated Release Deployment notes from a BRS document."""

import os
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

from brs_parser import extract_document_name, extract_purpose_sections
from ods_updater import generate_from_template

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_TEMPLATE = BASE_DIR / "template_data" / "Release_Deployment_IMobile.ods"
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_BRS_EXTENSIONS = {".docx"}
ALLOWED_TEMPLATE_EXTENSIONS = {".ods"}

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "release-deployment-dev-key")


def _allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    return Path(filename).suffix.lower() in allowed_extensions


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    brs_file = request.files.get("brs_file")
    cr_number = request.form.get("cr_number", "").strip()
    deployment_date = request.form.get("deployment_date", "").strip()
    files_components = request.form.get("files_components", "").strip()
    template_file = request.files.get("template_file")

    if not brs_file or not brs_file.filename:
        flash("Please upload a BRS document (.docx).", "error")
        return redirect(url_for("index"))

    if not cr_number:
        flash("Please enter a CR number.", "error")
        return redirect(url_for("index"))

    if not deployment_date:
        flash("Please enter a deployment date.", "error")
        return redirect(url_for("index"))

    if not files_components:
        flash(
            "Please enter the number of files/components being moved as part of this CR/Project.",
            "error",
        )
        return redirect(url_for("index"))

    if not _allowed_file(brs_file.filename, ALLOWED_BRS_EXTENSIONS):
        flash("BRS file must be a .docx document.", "error")
        return redirect(url_for("index"))

    brs_path = UPLOAD_DIR / secure_filename(brs_file.filename)
    brs_file.save(brs_path)

    if template_file and template_file.filename:
        if not _allowed_file(template_file.filename, ALLOWED_TEMPLATE_EXTENSIONS):
            flash("Template file must be an .ods spreadsheet.", "error")
            return redirect(url_for("index"))
        template_path = UPLOAD_DIR / secure_filename(template_file.filename)
        template_file.save(template_path)
    else:
        if not DEFAULT_TEMPLATE.exists():
            flash("Default release deployment template is missing.", "error")
            return redirect(url_for("index"))
        template_path = DEFAULT_TEMPLATE

    try:
        purpose_sections = extract_purpose_sections(brs_path)
        document_name = extract_document_name(brs_path)
        output_path = generate_from_template(
            template_path=template_path,
            cr_number=cr_number,
            deployment_date=deployment_date,
            purpose_sections=purpose_sections,
            cr_description=document_name,
            files_components=files_components,
        )
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("index"))
    except Exception as error:
        flash(f"Failed to generate release note: {error}", "error")
        return redirect(url_for("index"))

    download_name = f"Release_Deployment_{cr_number.replace('/', '-')}.ods"
    return send_file(
        output_path,
        as_attachment=True,
        download_name=download_name,
        mimetype="application/vnd.oasis.opendocument.spreadsheet",
    )


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
