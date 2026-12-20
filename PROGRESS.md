# Progress Log

Update this file after every work session. If a chat or tool hits its limit, paste this file
plus `LinkedIn-Career-Agent-Project.md` into any new chat (or any AI tool) and say "continue from the next step".

## Decisions
- Main project: LinkedIn Career Agent (MVP first: JD Workflow + Profile Auditor + Telegram reminder)
- LLM: Gemini API (free tier). All LLM calls go through `app/llm.py`, so the provider can be swapped.
- Match score is computed in code; the LLM only judges each skill (matched or not, with evidence).
- No scraping or auto-actions on LinkedIn. The user approves everything.
- Deadline: Capgemini application by Dec 26, 2026.

## Done
- [x] GitHub repo created, README.md and project .md uploaded
- [x] data/profile.json
- [x] Step 3: app/llm.py, app/modules/jd_parser.py
- [x] Step 4: app/profile.py, app/modules/match_score.py (written, run to verify)

## Next steps
- [ ] Run `python -m app.modules.jd_parser` and `python -m app.modules.match_score`, fix any errors
- [ ] Step 5: profile tweaks + cover note (app/modules/jd_tweaks.py)
- [ ] Step 6: SQLite job tracker (app/db) + save each JD result
- [ ] Step 7: `run_jd_workflow(jd_text)` function joining all steps
- [ ] Step 8: Streamlit page (text box + button + result card)
- [ ] Step 9: Telegram reminder bot
- [ ] Fill README `TODO` results with real before/after numbers

## How to run
```bash
python -m venv venv
venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
# copy .env.example to .env and add GEMINI_API_KEY
python -m app.modules.match_score
```

## Notes / issues
- (write errors and fixes here)
