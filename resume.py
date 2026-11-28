#!/usr/bin/env python3
"""Resume Analyzer — analyze resumes and identify skills, experience
and areas for improvement.

Architecture
------------
This module is the **service layer**: pure functions that own the
data and the rules (skill extraction against a built-in taxonomy,
experience/education detection, scoring and improvement
suggestions). They raise :class:`ResumeError` on bad input instead
of printing or exiting, so the command-line app and the Flask web
app (``app.py``) can both use them.

The ``cmd_*`` functions at the bottom are thin command-line wrappers.
``app.py`` does the same for HTTP requests.

Analyses are stored in ``analyses.json`` next to this file.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "analyses.json")

# Built-in skill taxonomy: category -> skills (lowercase match terms).
SKILL_TAXONOMY: dict[str, list[str]] = {
    "Programming": ["python", "java", "javascript", "typescript", "c++",
                    "c#", "go", "rust", "ruby", "php", "sql", "html", "css"],
    "Frameworks & tools": ["react", "next.js", "node.js", "django",
                           "flask", "spring", "angular", "vue", "laravel",
                           "docker", "kubernetes", "git", "linux", "aws",
                           "azure", "firebase"],
    "Data & AI": ["machine learning", "deep learning", "data analysis",
                  "pandas", "numpy", "tensorflow", "pytorch",
                  "scikit-learn", "power bi", "tableau", "excel",
                  "statistics"],
    "Soft skills": ["communication", "leadership", "teamwork",
                    "problem solving", "time management", "adaptability",
                    "critical thinking", "project management"],
}

DEGREES = ["phd", "m.s.", "msc", "mba", "b.s.", "bsc", "bse", "bsse",
           "bachelor", "master", "associate", "diploma"]

ACTION_VERBS = ["built", "led", "developed", "designed", "implemented",
                "improved", "increased", "reduced", "managed", "created",
                "launched", "automated", "delivered", "optimized"]

SECTION_KEYWORDS = {
    "contact": ["@", "phone", "linkedin", "github"],
    "summary": ["summary", "profile", "objective"],
    "experience": ["experience", "work history", "employment"],
    "education": ["education", "university", "college", "degree"],
    "skills": ["skills", "technologies", "tools"],
}


class ResumeError(ValueError):
    """Raised when a resume operation is invalid (bad input, missing id)."""


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load_analyses() -> list[dict]:
    """Load all saved analyses; empty list when missing or corrupted."""
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        print(f"Warning: {DATA_FILE} is corrupted; starting with an "
              "empty list.", file=sys.stderr)
        return []
    return data if isinstance(data, list) else []


def save_analyses(items: list[dict]) -> None:
    """Persist ``items`` to :data:`DATA_FILE` as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)


def next_id(items: list[dict]) -> int:
    """Return the next free analysis id."""
    return max((a["id"] for a in items), default=0) + 1


def find_analysis(items: list[dict], analysis_id: int) -> dict | None:
    """Return the analysis with ``analysis_id``, or ``None``."""
    for item in items:
        if item["id"] == analysis_id:
            return item
    return None


# ---------------------------------------------------------------------------
# Pure analysis (no I/O)
# ---------------------------------------------------------------------------

def require_text(text: str) -> str:
    """Strip ``text``; raise :class:`ResumeError` when blank or tiny."""
    text = (text or "").strip()
    if len(text) < 50:
        raise ResumeError(
            "Resume text is required (paste at least a few lines, "
            "50 characters or more).")
    return text


def extract_skills(text: str) -> dict[str, list[str]]:
    """Return ``{category: [matched skills]}`` found in ``text``."""
    low = text.lower()
    found: dict[str, list[str]] = {}
    for category, skills in SKILL_TAXONOMY.items():
        hits = [s for s in skills
                if re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])",
                             low)]
        if hits:
            found[category] = hits
    return found


def extract_experience_years(text: str) -> float | None:
    """Estimate years of experience from phrases like "5 years"."""
    years = [float(n) for n in
             re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*years?", text.lower())]
    return max(years) if years else None


def detect_sections(text: str) -> dict[str, bool]:
    """Return ``{section: present}`` for the standard resume sections."""
    low = text.lower()
    return {name: any(k in low for k in keywords)
            for name, keywords in SECTION_KEYWORDS.items()}


def analyze_resume(text: str) -> dict:
    """Analyze resume ``text`` and return a full result dict.

    Result keys: ``skills`` (grouped), ``skill_count``,
    ``experience_years``, ``education`` (degree phrases found),
    ``sections`` (presence map), ``word_count``, ``action_verbs``,
    ``quantified`` (count of numbers like "30%" / "5 users"),
    ``score`` (0–100), ``grade`` and ``suggestions``.
    Raises :class:`ResumeError` on blank/tiny text.
    """
    text = require_text(text)
    low = text.lower()
    skills = extract_skills(text)
    skill_count = sum(len(v) for v in skills.values())
    years = extract_experience_years(text)
    education = [d for d in DEGREES if d in low]
    if re.search(r"\bbs\b", low) and "bs" not in education:
        education.append("bs")
    sections = detect_sections(text)
    words = text.split()
    verbs = sorted({v for v in ACTION_VERBS if v in low})
    quantified = len(re.findall(r"\d+\s*(?:%|percent|users|customers|"
                                r"projects|team|million|k\b)", low))
    score = 0
    score += min(30, skill_count * 3)          # skills, up to 30
    score += 20 if years else 5                # experience
    score += 10 if education else 0            # education
    score += sum(5 for present in sections.values() if present)  # sections
    score += 10 if verbs else 0                # action verbs
    score += 5 if quantified else 0            # quantified achievements
    score = min(100, score)
    grade = ("Excellent" if score >= 80 else "Good" if score >= 60
             else "Fair" if score >= 40 else "Needs work")
    suggestions: list[str] = []
    if skill_count < 5:
        suggestions.append("Add more specific technical skills — only "
                           f"{skill_count} recognized skill(s) were found.")
    if not years:
        suggestions.append("State your years of experience explicitly, "
                           "e.g. '3 years of experience in Python'.")
    if not sections.get("summary"):
        suggestions.append("Add a short professional summary at the top.")
    if not sections.get("contact"):
        suggestions.append("Add contact details: email, phone, LinkedIn "
                           "or GitHub.")
    if not education:
        suggestions.append("Add an education section with your degree "
                           "and institution.")
    if not verbs:
        suggestions.append("Start bullet points with action verbs such as "
                           "built, led, improved or delivered.")
    if not quantified:
        suggestions.append("Quantify achievements with numbers, e.g. "
                           "'reduced load time by 30%'.")
    if len(words) < 150:
        suggestions.append("The resume looks short — add more detail about "
                           "projects and responsibilities.")
    if not suggestions:
        suggestions.append("Strong resume — keep it to one or two pages "
                           "and tailor it to each job.")
    return {
        "skills": skills,
        "skill_count": skill_count,
        "experience_years": years,
        "education": education,
        "sections": sections,
        "word_count": len(words),
        "action_verbs": verbs,
        "quantified": quantified,
        "score": score,
        "grade": grade,
        "suggestions": suggestions,
    }


def score_badge(score: int) -> str:
    """Return the CSS badge class for a ``score``."""
    return ("green" if score >= 80 else "indigo" if score >= 60
            else "amber" if score >= 40 else "red")


# ---------------------------------------------------------------------------
# Service operations (stored analyses)
# ---------------------------------------------------------------------------

def add_analysis(name: str, text: str) -> dict:
    """Analyze and store a resume; return the stored analysis."""
    name = (name or "").strip()
    if not name:
        raise ResumeError("A name for this resume is required.")
    result = analyze_resume(text)
    items = load_analyses()
    item = {"id": next_id(items), "name": name, "text": text.strip(),
            "created": date.today().isoformat(), **result}
    items.append(item)
    save_analyses(items)
    return item


def list_analyses() -> list[dict]:
    """Return all saved analyses, newest first."""
    return sorted(load_analyses(), key=lambda a: a["id"], reverse=True)


def get_analysis(analysis_id: int) -> dict:
    """Return one analysis; raises :class:`ResumeError` when missing."""
    item = find_analysis(load_analyses(), analysis_id)
    if item is None:
        raise ResumeError(f"No analysis with id {analysis_id}.")
    return item


def delete_analysis(analysis_id: int) -> dict:
    """Delete an analysis and return it; raises when missing."""
    items = load_analyses()
    item = find_analysis(items, analysis_id)
    if item is None:
        raise ResumeError(f"No analysis with id {analysis_id}.")
    items.remove(item)
    save_analyses(items)
    return item


def analysis_stats() -> dict[str, int | float]:
    """Return ``{"analyses", "avg_score", "total_skills"}``."""
    items = load_analyses()
    if not items:
        return {"analyses": 0, "avg_score": 0, "total_skills": 0}
    return {
        "analyses": len(items),
        "avg_score": round(sum(a["score"] for a in items) / len(items), 1),
        "total_skills": sum(a["skill_count"] for a in items),
    }


# ---------------------------------------------------------------------------
# Command-line wrappers
# ---------------------------------------------------------------------------

def _read_text(args: argparse.Namespace) -> str:
    return args.file.read() if args.file else args.text


def cmd_analyze(args: argparse.Namespace) -> int:
    """Analyze resume text from the CLI (no save)."""
    try:
        result = analyze_resume(_read_text(args))
    except ResumeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Score: {result['score']}/100 ({result['grade']})")
    print(f"Skills found ({result['skill_count']}):")
    for cat, skills in result["skills"].items():
        print(f"  {cat}: {', '.join(skills)}")
    print(f"Experience: {result['experience_years'] or 'not stated'} years")
    print(f"Education: {', '.join(result['education']) or 'not found'}")
    print("Suggestions:")
    for s in result["suggestions"]:
        print(f"  - {s}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Analyze and save a resume from the CLI."""
    try:
        item = add_analysis(args.name, _read_text(args))
    except ResumeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Saved analysis [{item['id']}] {item['name']!r}: "
          f"{item['score']}/100 ({item['grade']}).")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """List saved analyses from the CLI."""
    items = list_analyses()
    if not items:
        print("No analyses saved yet.")
        return 0
    for a in items:
        print(f"[{a['id']}] {a['name']} — {a['score']}/100 "
              f"({a['grade']}), {a['skill_count']} skills, {a['created']}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Show one saved analysis from the CLI."""
    try:
        a = get_analysis(args.id)
    except ResumeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"[{a['id']}] {a['name']} — {a['score']}/100 ({a['grade']})")
    for cat, skills in a["skills"].items():
        print(f"  {cat}: {', '.join(skills)}")
    for s in a["suggestions"]:
        print(f"  - {s}")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Delete a saved analysis from the CLI."""
    try:
        item = delete_analysis(args.id)
    except ResumeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Deleted analysis [{item['id']}] {item['name']!r}.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="resume.py",
        description="Resume Analyzer — identify skills, experience and "
                    "areas for improvement.")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_text_args(p: argparse.ArgumentParser) -> None:
        group = p.add_mutually_exclusive_group(required=True)
        group.add_argument("--text", help="Resume text.")
        group.add_argument("--file", type=argparse.FileType("r"),
                           help="Read resume text from a file.")

    p_an = sub.add_parser("analyze", help="Analyze resume text (no save).")
    add_text_args(p_an)
    p_an.set_defaults(func=cmd_analyze)

    p_add = sub.add_parser("add", help="Analyze and save a resume.")
    p_add.add_argument("name", help="Name for this resume.")
    add_text_args(p_add)
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List saved analyses.")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one saved analysis.")
    p_show.add_argument("id", type=int, help="Analysis id.")
    p_show.set_defaults(func=cmd_show)

    p_del = sub.add_parser("delete", help="Delete a saved analysis.")
    p_del.add_argument("id", type=int, help="Analysis id.")
    p_del.set_defaults(func=cmd_delete)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
