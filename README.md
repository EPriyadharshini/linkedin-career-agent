# LinkedIn Career Agent

An AI agent that helps freshers manage their LinkedIn presence end to end: profile, posts, network, and job applications. It drafts and suggests, you approve with one tap. No scraping, no auto-clicking, so your account stays safe.

> Status: in development. Numbers marked `TODO` will be filled in after real testing.

## Why this exists

- Most LinkedIn AI tools cover only one thing (profile score, post writing, or scheduling).
- Many are paid and built for marketers, not for students in placement season.
- Chat tools can rewrite a profile once, but they forget everything, never remind you, and never track progress.
- Staying consistent (posting, networking, following up) is the hard part, so this tool comes to you on Telegram instead of waiting to be opened.

## Features

| Module | What it does |
|--------|--------------|
| Profile Auditor | Scores your headline, About, skills, and projects (0-100), rewrites them for a target role or company, and tracks score history |
| JD Workflow | Paste a job description: get a match score, missing skills, profile tweaks, a cover note draft, and an automatic tracker entry, all in one step |
| Post Planner | Weekly post drafts from your own projects and certificates; approve with one tap, publish via the official Share API or copy manually |
| Network Manager | Upload your LinkedIn export to get a connections dashboard, who-to-connect suggestions, message drafts, and follow-up reminders |
| Job Tracker | Tracks applications, status, and follow-up dates |
| Telegram Reminders | Weekly drafts, small daily nudges, streaks, and a weekly summary, with Approve / Edit / Skip buttons |
| Orchestrator | Chat with the agent ("Prepare my profile for Capgemini"); it picks the right tool and remembers your goals and tone |

## How the JD Workflow works

```
Paste JD
  -> Parse JD (company, role, skills as structured JSON)
  -> Match score + missing skills
  -> Profile tweaks
  -> Cover note draft
  -> Saved to job tracker
```

Guardrails: every step returns validated JSON (Pydantic), and prompts forbid claiming skills or experience that are not in your stored profile.

## Safety by design

- No scraping, auto-connect, auto-follow, auto-like, or auto-comment.
- Only the official LinkedIn API (Sign In with LinkedIn, Share API) and your own data export (CSV) are used.
- The agent drafts; you click and send. Posts are published only after you approve.

## Chat tool vs. this tool

| Chat tool | LinkedIn Career Agent |
|-----------|-----------------------|
| Paste your profile every time | Profile, projects, goals, and tone are stored |
| One-time rewrite | Score history over time |
| Waits for you to ask | Reminds and drafts proactively |
| Generic advice | Advice based on your own data |
| Several prompts for one job | One-step JD workflow |

## Results

Measured on `TODO` users over `TODO` weeks.

| Metric | Before | After |
|--------|--------|-------|
| Profile score (0-100) | TODO | TODO |
| Posts per week | TODO | TODO |
| New connections per week | TODO | TODO |
| Applications tracked | TODO | TODO |

Example JD match (to be replaced with a real run):

```
Job: TODO (company, role)
Match score: TODO / 100
Missing skills: TODO
Suggested headline change: TODO
```

Add a before/after screenshot of the profile score here.

## Tech stack

| Part | Choice |
|------|--------|
| LLM | Claude API (tool use) |
| Backend | FastAPI |
| Database | SQLite |
| UI | Streamlit |
| Reminders | python-telegram-bot + APScheduler |
| LinkedIn | OAuth, Share API, CSV data export |

## Project structure

```
linkedin-career-agent/
├── app/
│   ├── agent/          # orchestrator, tool definitions, memory
│   ├── modules/        # profile_auditor, jd_workflow, post_planner, network, job_tracker
│   ├── bot/            # Telegram bot and scheduler
│   ├── db/             # SQLite models
│   └── ui/             # Streamlit app
├── data/               # profile.json, sample exports (no private data committed)
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

## Getting started

```bash
git clone https://github.com/<your-username>/linkedin-career-agent.git
cd linkedin-career-agent
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # add your API keys
streamlit run app/ui/main.py
```

Environment variables (`.env`):

```
ANTHROPIC_API_KEY=
TELEGRAM_BOT_TOKEN=
LINKEDIN_CLIENT_ID=
LINKEDIN_CLIENT_SECRET=
```

Never commit `.env` or your personal LinkedIn export.

## Roadmap

- [ ] Profile Auditor + score history
- [ ] JD Workflow
- [ ] Telegram reminders with 1-tap approvals
- [ ] Post Planner with Share API publishing
- [ ] Network Manager (CSV import, dashboard, drafts)
- [ ] Orchestrator agent with memory
- [ ] Freemium limits (later, only if there are users)

## Limitations

- The official LinkedIn API does not allow reading full profiles, connections, or following lists, so the tool uses your CSV export and pasted text.
- Match scores are estimates, not a guarantee of selection.
- This project is not affiliated with or endorsed by LinkedIn.

## License

MIT
