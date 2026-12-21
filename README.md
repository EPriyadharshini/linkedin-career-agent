# LinkedIn Career Agent

Paste a job description (JD) and get a match score, profile tweaks, a cover note, and an automatic tracker entry.

## Getting Started

1. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Configure your Gemini API key:
   ```powershell
   copy .env.example .env
   ```
   Open `.env` and set `GEMINI_API_KEY=...` (free tier works with `gemini-2.5-flash`).
3. Run the Streamlit app:
   ```powershell
   streamlit run app/ui/main.py
   ```
   Or run the CLI workflow:
   ```powershell
   python -m app.workflow
   ```

## Roadmap
- [x] JD parser (`app/modules/jd_parser.py`)
- [x] Match score (`app/modules/match_score.py`)
- [x] Profile tweaks & cover note (`app/modules/jd_tweaks.py`)
- [x] SQLite job tracker (`app/db/database.py`)
- [x] One-step workflow (`app/workflow.py`)
- [x] Streamlit UI (`app/ui/main.py`)
- [x] Network Manager v2 (CSV import, dashboard, outreach tracker, following audit, weekly goals)

## Exporting LinkedIn Connections
In LinkedIn: **Settings > Data privacy > Get a copy of your data > Connections** (or **Following**), then upload the `.csv` file in the **Network manager** tab.
