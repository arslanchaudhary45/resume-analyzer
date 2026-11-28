"""Unit tests for the Resume Analyzer service layer (resume.py).

Run from the project folder with:

    pip install -r requirements-dev.txt
    pytest
"""

from __future__ import annotations

import pytest

import resume

SAMPLE = """
Arslan Nasir — arslan@example.com — linkedin.com/in/arslan — 0300-1234567
Summary: Software engineer with 3 years of experience building web apps.
Experience: Developed a blog platform with Python and Django. Led a team
of 4 and improved page load time by 30%. Built REST APIs with Flask.
Education: BS Software Engineering, COMSATS University.
Skills: Python, Django, Flask, JavaScript, React, SQL, Docker, Git,
machine learning, communication, leadership.
"""


@pytest.fixture(autouse=True)
def isolated_data_file(tmp_path, monkeypatch):
    """Point the service at a fresh temporary data file per test."""
    monkeypatch.setattr(resume, "DATA_FILE", str(tmp_path / "analyses.json"))


def test_analyze_finds_skills_grouped():
    """Skills are extracted and grouped by category."""
    result = resume.analyze_resume(SAMPLE)
    assert "Python" not in result["skills"].get("Programming", [])
    assert "python" in result["skills"]["Programming"]
    assert "react" in result["skills"]["Frameworks & tools"]
    assert result["skill_count"] >= 8


def test_analyze_experience_and_education():
    """Years of experience and degree phrases are detected."""
    result = resume.analyze_resume(SAMPLE)
    assert result["experience_years"] == 3.0
    assert "bs" in result["education"]


def test_analyze_score_and_grade():
    """A strong resume scores high with a good grade."""
    result = resume.analyze_resume(SAMPLE)
    assert result["score"] >= 60
    assert result["grade"] in ("Good", "Excellent")


def test_analyze_weak_resume_suggests_improvements():
    """A thin resume gets a low score and concrete suggestions."""
    result = resume.analyze_resume("John Doe. I like computers and I "
                                   "worked at a shop for a while doing "
                                   "various tasks every single day.")
    assert result["score"] < 60
    assert result["suggestions"]


def test_analyze_rejects_short_text():
    """Very short text is refused."""
    with pytest.raises(resume.ResumeError, match="at least a few lines"):
        resume.analyze_resume("Hi")


def test_add_and_get_analysis():
    """Adding stores the analysis with its score."""
    item = resume.add_analysis("Arslan", SAMPLE)
    assert item["id"] == 1
    assert item["score"] >= 60
    assert resume.get_analysis(1)["name"] == "Arslan"


def test_add_rejects_blank_name():
    """A blank name is refused."""
    with pytest.raises(resume.ResumeError, match="name for this resume"):
        resume.add_analysis("  ", SAMPLE)


def test_get_missing_analysis():
    """A missing id raises a clear error."""
    with pytest.raises(resume.ResumeError, match="No analysis with id 9"):
        resume.get_analysis(9)


def test_delete_analysis():
    """Deleting removes the analysis."""
    resume.add_analysis("Arslan", SAMPLE)
    deleted = resume.delete_analysis(1)
    assert deleted["name"] == "Arslan"
    assert resume.list_analyses() == []


def test_analysis_stats():
    """Stats average scores across saved analyses."""
    resume.add_analysis("A", SAMPLE)
    resume.add_analysis("B", SAMPLE)
    stats = resume.analysis_stats()
    assert stats["analyses"] == 2
    assert stats["avg_score"] > 0
    assert stats["total_skills"] > 0


def test_corrupt_data_file_falls_back_empty():
    """A corrupted analyses.json loads as an empty list."""
    with open(resume.DATA_FILE, "w", encoding="utf-8") as f:
        f.write("not json")
    assert resume.load_analyses() == []
