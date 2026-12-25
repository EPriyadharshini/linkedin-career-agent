"""Step 1 of the JD workflow: turn a job description into structured data."""
from typing import List, Optional

from pydantic import BaseModel

from app.llm import ask_json


class ParsedJD(BaseModel):
    company: Optional[str] = None
    role: str
    location: Optional[str] = None
    experience_level: Optional[str] = None
    required_skills: List[str] = []
    nice_to_have_skills: List[str] = []
    education_requirements: List[str] = []
    language_requirements: List[str] = []
    responsibilities: List[str] = []


SYSTEM = """You extract structured data from job descriptions.
Return JSON with exactly these keys:
company (string or null), role (string), location (string or null),
experience_level (string or null, e.g. "Fresher", "0-2 years"),
required_skills (list of short skill names), nice_to_have_skills (list),
education_requirements (list of degree/field requirements, e.g. "Computer Science", "Computer Science or related", "B.Tech"),
language_requirements (list of spoken languages, e.g. "English", "Mandarin", "Tamil"),
responsibilities (list of up to 5 short items).
Put degree fields (like "Computer Science" or "Engineering") in education_requirements, and spoken languages in language_requirements, NOT in required_skills or nice_to_have_skills.
Use only what is written in the job description. Use null or [] if missing.
Do not guess or invent anything."""


def parse_jd(jd_text: str) -> ParsedJD:
    data = ask_json(SYSTEM, f"Job description:\n\n{jd_text}")
    return ParsedJD(**data)


if __name__ == "__main__":
    sample = """
    Capgemini - Software Engineer (Fresher), Chennai.
    We are looking for 2027 graduates with strong Java or Python, SQL, and
    knowledge of OOP and DBMS. Experience with REST APIs and Git is expected.
    Exposure to cloud (AWS/Azure) or machine learning is a plus.
    You will build and test application features and work with the team.
    """
    print(parse_jd(sample).model_dump_json(indent=2))
