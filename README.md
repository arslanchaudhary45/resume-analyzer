# Resume Analyzer

Analyze resumes and identify skills, experience, and areas for
improvement. Paste resume text (or upload a `.txt` file): skills are
matched against a built-in taxonomy (programming, frameworks, data &
AI, soft skills), years of experience and education are detected,
and you get a 0–100 score plus concrete improvement suggestions.
Standard library only.

## Web app

```bash
cd resume-analyzer
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers
everything the CLI does: analyze pasted or uploaded text, save
analyses, view and delete them. Set the `PORT` environment variable
to run on a different port.

## Setup

```bash
cd resume-analyzer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests in `tests/` cover the service layer in `resume.py`: skill
extraction, experience/education detection, scoring, suggestions,
validation errors, saving, viewing and deleting analyses, stats and
corrupted data files.

## Architecture

- `resume.py` — the service layer: skill taxonomy matching,
  experience/education detection, scoring and suggestions, plus
  analysis storage (typed functions, `ResumeError` on bad input).
  The `cmd_*` functions at the bottom are thin command-line
  wrappers around it.
- `app.py` — the Flask web UI: thin routes that validate HTTP input
  and call the service. No resume rules live in the routes.
- `templates/` + `static/` — the web pages and the shared design
  system (same layout, colors and components as the other projects).
- `analyses.json` — the data file (created on first use).

## Command line

```bash
cd resume-analyzer
python3 resume.py --help
```

## Commands

### Analyze a resume (no save)

```bash
python3 resume.py analyze --file resume.txt
python3 resume.py analyze --text "Software engineer with 3 years of experience in Python and Django..."
```

### Analyze and save

```bash
python3 resume.py add "Arslan — Software Engineer" --file resume.txt
```

### List, show and delete analyses

```bash
python3 resume.py list
python3 resume.py show 1
python3 resume.py delete 1
```

## Data

Analyses are saved in `analyses.json` in this folder, each with its
name, resume text, grouped skills, score, grade, detected sections,
action verbs, quantified achievements and suggestions.
