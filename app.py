#!/usr/bin/env python3
"""Resume Analyzer — web UI (Flask).

Thin routes only: each handler parses and validates its HTTP input,
calls one service function from :mod:`resume`, then renders a page or
redirects. All rules (skill extraction, scoring, suggestions) live in
``resume.py``; nothing about resumes is decided here.

Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
The command-line app still works: python3 resume.py --help
"""

from __future__ import annotations

import os
import sys

from flask import Flask, flash, redirect, render_template, request, url_for

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import resume

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "Resume Analyzer"
APP_TAGLINE = "Identify skills, experience and areas for improvement"


@app.context_processor
def inject_globals() -> dict:
    """Make the app name and tagline available to every template."""
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE}


@app.route("/")
def index() -> str:
    """Dashboard: stats, analyze form, saved analyses and results."""
    items = resume.list_analyses()
    stats = resume.analysis_stats()
    return render_template("index.html", items=items, stats=stats,
                           result=None, text="")


@app.route("/analyze", methods=["POST"])
def analyze() -> str:
    """Analyze pasted/uploaded resume text and show the result."""
    try:
        text = request.form.get("text", "")
        uploaded = request.files.get("file")
        if uploaded and uploaded.filename:
            text = uploaded.read().decode("utf-8", errors="replace")
        result = resume.analyze_resume(text)
    except resume.ResumeError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    items = resume.list_analyses()
    stats = resume.analysis_stats()
    return render_template("index.html", items=items, stats=stats,
                           result=result, text=text)


@app.route("/save", methods=["POST"])
def save() -> str:
    """Save an analysis, then go back."""
    try:
        item = resume.add_analysis(request.form.get("name", ""),
                                   request.form.get("text", ""))
    except resume.ResumeError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Saved analysis [{item['id']}] {item['name']!r}: "
          f"{item['score']}/100 ({item['grade']}).", "success")
    return redirect(url_for("index"))


@app.route("/view/<int:analysis_id>")
def view(analysis_id: int) -> str:
    """Show one saved analysis."""
    try:
        item = resume.get_analysis(analysis_id)
    except resume.ResumeError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("view.html", item=item,
                           badge=resume.score_badge(item["score"]))


@app.route("/delete/<int:analysis_id>", methods=["POST"])
def delete(analysis_id: int) -> str:
    """Delete a saved analysis, then go back to the list."""
    try:
        item = resume.delete_analysis(analysis_id)
    except resume.ResumeError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Deleted analysis [{item['id']}] {item['name']!r}.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
