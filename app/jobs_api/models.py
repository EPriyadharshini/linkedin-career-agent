"""Common JobListing model for official job APIs."""
from typing import Optional

from pydantic import BaseModel


class JobListing(BaseModel):
    external_id: str
    source: str
    title: str
    company: str = ""
    location: str = ""
    url: str = ""
    posted_at: str = ""
    description: str = ""
    fresher_hint: bool = False
    matched_keyword: str = ""
    analyzed_job_id: Optional[int] = None
