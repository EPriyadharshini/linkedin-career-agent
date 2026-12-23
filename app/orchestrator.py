"""Placement Agent Orchestrator: routes user requests across all career modules."""
from typing import Optional

from pydantic import BaseModel

from app.bot.telegram_bot import build_weekly_report
from app.llm import ask_json
from app.modules.form_qa import draft_application_answer
from app.modules.interview_prep import generate_prep_pack
from app.modules.network_manager import generate_outreach
from app.modules.post_planner import generate_post
from app.modules.skill_roadmap import generate_roadmap
from app.workflow import run_jd_workflow


class RouteDecision(BaseModel):
    action: str  # analyze_jd | skill_roadmap | interview_prep | post_draft | outreach_draft | form_qa | weekly_report
    argument: Optional[str] = ""
    company: Optional[str] = ""
    role: Optional[str] = ""


ROUTER_SYSTEM = """You route a student's placement request to the right tool.
Return JSON: {"action": "...", "argument": "...", "company": "...", "role": "..."}
Valid actions:
- analyze_jd (when user pastes a job description)
- skill_roadmap (when user asks for a learning plan for missing skills)
- interview_prep (when user asks for interview questions/prep for a company/role)
- post_draft (when user wants a LinkedIn post)
- outreach_draft (when user wants a recruiter/referral message)
- form_qa (when user asks how to answer an application form question)
- weekly_report (when user asks for a weekly summary/report)"""


def route_request(user_prompt: str) -> dict:
    """Route a natural-language request to the matching module (never auto-saves without confirm)."""
    if not (user_prompt or "").strip():
        raise ValueError("Prompt cannot be empty.")
    decision = RouteDecision(**ask_json(ROUTER_SYSTEM, user_prompt))
    if decision.action == "analyze_jd":
        return {"action": decision.action, "result": run_jd_workflow(decision.argument or user_prompt, save=False)}
    if decision.action == "skill_roadmap":
        skills = [s.strip() for s in (decision.argument or "SQL, Docker").split(",") if s.strip()]
        return {"action": decision.action, "result": generate_roadmap(skills, role=decision.role or "Software Engineer")}
    if decision.action == "interview_prep":
        return {"action": decision.action, "result": generate_prep_pack(decision.company, decision.role or "Software Engineer")}
    if decision.action == "post_draft":
        return {"action": decision.action, "result": generate_post(decision.argument or user_prompt)}
    if decision.action == "outreach_draft":
        return {"action": decision.action, "result": generate_outreach(decision.company or "Company", decision.role or "Software Engineer")}
    if decision.action == "form_qa":
        return {"action": decision.action, "result": draft_application_answer(decision.argument or user_prompt, decision.company, decision.role)}
    return {"action": "weekly_report", "result": build_weekly_report()}
