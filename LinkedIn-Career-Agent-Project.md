# LinkedIn Career Agent

An AI agent that helps a fresher manage their LinkedIn presence from top to bottom: profile, posts, network, and job applications. It suggests and drafts, and the user approves every action (human-in-the-loop). It never scrapes LinkedIn or auto-clicks, so the account stays safe.

## Problem

- Existing LinkedIn AI tools each cover one part only (profile score, post writing, or scheduling).
- Most are paid ($25+/month) and built for marketers or sales teams, not for freshers in placement season.
- Students struggle to stay consistent with posting, networking, and follow-ups.

## Goal

One free, open-source, fresher-focused agent that covers the full cycle: improve the profile, plan content, grow the network, and track job applications.

## Safety Rules (to avoid account ban)

- No scraping, no auto-connect, no auto-follow, no auto-like, no auto-comment.
- Use only the official LinkedIn API (OAuth login, Share API) and the user's own data export (CSV).
- The agent drafts and suggests. The user clicks and sends.
- Publishing a post happens only after the user approves the draft.

## Modules

### 1. Profile Auditor
- Input: profile text pasted by the user, or data export CSV.
- Scores headline, About, Skills, Projects, Certifications (0-100).
- Rewrites sections for a target role (e.g. "Data Scientist fresher") or a target company (e.g. Capgemini).
- Gives a priority checklist of fixes.

### 2. Post Planner
- Generates weekly post ideas from the user's projects, certificates, and learning.
- Writes drafts in the user's tone. The user edits and approves.
- Approved posts are published through the Share on LinkedIn API, or saved to copy manually.
- Keeps a content calendar with status: idea, draft, approved, posted.

### 3. Network Manager
- Imports Connections.csv and Following data from the LinkedIn export.
- Dashboard: connections by company, role, and connected date.
- Suggests who to connect with or follow (e.g. recruiters and engineers at target companies). The user does it manually.
- Drafts connection notes (under 300 characters), referral requests, and thank-you messages.
- Follow-up tracker: who was messaged, reply status, next reminder date.
- Following audit: flags inactive or irrelevant accounts as unfollow candidates.
- Weekly goals, e.g. "10 new connections, 3 referral messages", with progress tracking.

### 4. Job Tracker
- Paste a job description to get a resume match score, missing skills, and keyword gaps.
- Tracks applications: company, role, status, date, follow-up reminder.

### 5. Orchestrator Agent
- A chat interface where the user says things like "Prepare my profile for Capgemini" or "Plan this week's posts."
- The agent picks the right module using tool calling.
- Memory: remembers the user's goals, tone, past decisions, and weekly targets.

## Tech Stack

| Part | Choice |
|------|--------|
| LLM | Claude API (tool use) |
| Agent logic | Plain Python tool-calling loop (LangGraph optional) |
| Backend | FastAPI |
| Database | SQLite |
| UI | Streamlit (chat + dashboards) |
| LinkedIn | OAuth (Sign In with LinkedIn), Share API, CSV data export |

## Database Tables (draft)

- `profile_sections` (section, current_text, suggested_text, score)
- `posts` (idea, draft, status, scheduled_date, posted_date)
- `connections` (name, company, role, connected_on, tags)
- `outreach` (person, message_type, draft, sent_date, reply_status, follow_up_date)
- `following_audit` (name, type, last_active, keep_or_unfollow)
- `jobs` (company, role, jd_text, match_score, status, applied_date)
- `memory` (key, value, updated_at)
- `goals` (week, target_type, target_count, done_count)

## Build Plan

| Week | Deliverable |
|------|-------------|
| 1 | Profile Auditor: paste profile, get score and rewrites |
| 2 | Post Planner with approve flow and content calendar |
| 3 | Network Manager (CSV import, dashboard, message drafts) and Job Tracker with JD match |
| 4 | Orchestrator agent connecting all modules, memory, polish, demo |

## What Makes It Unique

- Covers the full cycle in one tool, not just one feature.
- Built for freshers and placement season.
- Human-in-the-loop and ban-safe by design.
- Free and open-source.

## Resume Points

- Built an agentic AI system using Claude API tool calling with persistent memory.
- Integrated LinkedIn OAuth and Share API with an approval workflow.
- Designed a network analytics dashboard from exported connection data.
- Implemented JD-to-profile matching to score fit and find skill gaps.

## Interview Talking Points

- Why human-in-the-loop instead of full automation (platform rules, account safety, trust).
- How the orchestrator chooses tools, and how memory is stored and used.
- How prompts were designed to keep the user's tone in drafts.
- Existing tools exist, so the focus is fresher-specific, end-to-end, and free.

## Priority Note

Finish the Contract Intelligence Engine (RAG) first, since it is the stronger resume project. Start this agent after that, beginning with the Profile Auditor.
