"""Step 2 of the JD workflow: score how well the profile fits a parsed JD.

The LLM only judges each skill (matched or not, with evidence).
The score itself is calculated in code, so it is consistent and explainable.
"""
from typing import List

from pydantic import BaseModel

from app.llm import ask_json
from app.modules.jd_parser import ParsedJD
from app.profile import load_profile, profile_evidence


class SkillCheck(BaseModel):
    skill: str
    matched: bool
    evidence: str = ""  # where in the profile this skill shows up


class EducationCheck(BaseModel):
    requirement: str
    profile_degree: str
    status: str  # Matched | Related field | JD requirement


class MatchResult(BaseModel):
    score: int
    required: List[SkillCheck]
    nice_to_have: List[SkillCheck]
    education_checks: List[EducationCheck] = []
    language_requirements: List[str] = []

    @property
    def missing_required(self) -> List[str]:
        return [c.skill for c in self.required if not c.matched]

    @property
    def missing_nice(self) -> List[str]:
        return [c.skill for c in self.nice_to_have if not c.matched]


SYSTEM = """You check whether a candidate profile supports each skill from a job description.
Return JSON: {"checks": [{"skill": str, "matched": bool, "evidence": str}]}
Rules:
- One check per skill, in the same order and with the same skill text as given.
- matched = true ONLY if the profile text clearly shows the skill, a direct synonym
  (e.g. "ML" = "Machine Learning", "Node" = "Node.js"), or a closely related framework/stack
  (e.g. "Java" supports "Java backend", "Express"/"React"/"MongoDB" supports "MERN stack", "PyTorch" supports "Deep Learning").
- evidence = a short quote or pointer from the profile. If not matched, use "".
- Never assume or invent skills the profile does not show."""


def _check(skills: List[str], evidence: str) -> List[SkillCheck]:
    if not skills:
        return []
    user = f"Profile:\n{evidence}\n\nJD skills to check:\n" + "\n".join(f"- {s}" for s in skills)
    data = ask_json(SYSTEM, user)
    return [SkillCheck(**c) for c in data["checks"]]


def _ratio(checks: List[SkillCheck]) -> float:
    return sum(c.matched for c in checks) / len(checks) if checks else 1.0


def _check_education(requirements: List[str], profile: dict) -> List[EducationCheck]:
    """Compare JD education requirements against profile.json degree without inventing degrees."""
    profile_degree = (profile.get("education") or {}).get("degree", "").strip()
    checks = []
    for req in requirements:
        r_clean = (req or "").strip()
        if not r_clean:
            continue
        r_low = r_clean.lower()
        if profile_degree and profile_degree.lower() in r_low:
            status = "Matched"
        elif "or related" in r_low:
            status = "Related field"
        else:
            status = r_clean
        checks.append(EducationCheck(requirement=r_clean, profile_degree=profile_degree, status=status))
    return checks


def match_profile(jd: ParsedJD, profile: dict | None = None) -> MatchResult:
    profile = profile or load_profile()
    evidence = profile_evidence(profile)
    required = _check(jd.required_skills, evidence)
    nice = _check(jd.nice_to_have_skills, evidence)
    edu_checks = _check_education(jd.education_requirements, profile)
    score = round(80 * _ratio(required) + 20 * _ratio(nice))
    return MatchResult(
        score=score,
        required=required,
        nice_to_have=nice,
        education_checks=edu_checks,
        language_requirements=jd.language_requirements,
    )


if __name__ == "__main__":
    from app.modules.jd_parser import parse_jd

    sample = """
    Capgemini - Software Engineer (Fresher), Chennai.
    We are looking for 2027 graduates with strong Java or Python, SQL, and
    knowledge of OOP and DBMS. Experience with REST APIs and Git is expected.
    Exposure to cloud (AWS/Azure) or machine learning is a plus.
    """
    jd = parse_jd(sample)
    result = match_profile(jd)
    print(f"Match score: {result.score}/100")
    print("Missing required:", result.missing_required)
    print("Missing nice-to-have:", result.missing_nice)
    for c in result.required + result.nice_to_have:
        print(("OK  " if c.matched else "MISS"), c.skill, "->", c.evidence)
