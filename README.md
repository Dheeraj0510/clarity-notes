# ClarityNotes

Turn lecture or meeting transcripts into structured, accessible summaries using Claude.

## What it does

1. Paste or upload a `.txt` transcript
2. Click **Generate Notes** to get:
   - A concise summary (3–5 sentences)
   - A simplified summary (plain language, ADHD-friendly)
   - Action items with optional owner and due date
3. Results are saved automatically to a local SQLite database
4. Browse past sessions in the sidebar

## Requirements

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)

## Setup

```bash
# 1. Clone or cd into the project
cd ClarityNotes

# 2. Create and activate a virtual environment
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set your API key
# Copy the example file and add your key:
copy .env.example .env        # Windows
# cp .env.example .env        # macOS / Linux

# Then set the environment variable before running:
# Windows (PowerShell)
$env:ANTHROPIC_API_KEY = "your-api-key-here"

# macOS / Linux
export ANTHROPIC_API_KEY="your-api-key-here"
```

## Run

```bash
streamlit run app.py
```

Open the URL shown in the terminal (usually `http://localhost:8501`).

## Project layout

```
app.py           Streamlit UI (entry point)
extractor.py     Anthropic API call + JSON parsing
database.py      SQLite setup and CRUD helpers
models.py        Session dataclass
requirements.txt Python dependencies
.env.example     API key placeholder
```

## Notes

- The SQLite database (`claritynotes.db`) is created automatically on first run.
- No authentication or audio transcription — text in, structured notes out.
