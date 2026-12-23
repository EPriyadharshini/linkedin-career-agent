"""Skill roadmap generator: turn missing JD skills into a 2-4 week learning plan."""
from typing import List

from pydantic import BaseModel, ValidationError

from app.llm import ask_json


class RoadmapWeek(BaseModel):
    week: str
    focus_skills: List[str]
    free_resources: List[str]
    mini_project: str


class SkillRoadmap(BaseModel):
    role: str
    missing_skills: List[str]
    weeks: List[RoadmapWeek]


SYSTEM = """You create a practical 2-4 week learning roadmap for a student's missing job skills.
Return JSON with exactly these keys:
role (string),
missing_skills (list of strings),
weeks (list of 2 to 4 objects, each with: week (e.g. "Week 1"), focus_skills (list), free_resources (list of 2-3 free docs/courses), mini_project (1 short hands-on task)).
Rules:
- Cover only the given missing skills.
- Recommend only free, well-known resources (official docs, freeCodeCamp, MDN, AWS Skill Builder, Microsoft Learn).
- Keep each mini_project realistic for a 1-week student build."""


def generate_roadmap(missing_skills: List[str], role: str = "Software Engineer") -> SkillRoadmap:
    """Generate a 2-4 week learning roadmap for missing skills."""
    skills = [s.strip() for s in missing_skills if s and s.strip()]
    if not skills:
        raise ValueError("No missing skills provided.")
    user = f"Target role: {role}\nMissing skills to learn: {', '.join(skills)}"
    for attempt in range(2):
        try:
            return SkillRoadmap(**ask_json(SYSTEM, user))
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid roadmap JSON: {exc}") from exc
    raise RuntimeError("Failed to generate skill roadmap.")


if __name__ == "__main__":
    rm = generate_roadmap(["Azure", "Docker"], role="Software Engineer (Fresher)")
    print(rm.model_dump_json(indent=2))
