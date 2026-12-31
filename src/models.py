from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator
from urllib.parse import urlsplit

Category = Literal["global_tech", "global_business", "india", "watches"]
Kind = Literal["primary", "reporting", "social", "reference"]

class Source(BaseModel):
    name: str
    url: str
    kind: Kind

    @field_validator("url")
    @classmethod
    def public_http_link(cls, value):
        u = urlsplit(value)
        if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password or u.hostname in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Source must be a public HTTP(S) link")
        return value

class Article(BaseModel):
    id: str
    title: str
    evidence: str
    source: Source
    published_at: datetime
    categories: list[Category]
    related_sources: list[Source] = Field(default_factory=list)

class ScoutItem(BaseModel):
    id: str
    impact: int = Field(ge=0, le=30)
    novelty: int = Field(ge=0, le=20)
    relevance: int = Field(ge=0, le=20)
    summary: str = Field(min_length=10, max_length=360)
    why_it_matters: str = Field(min_length=10, max_length=250)
    anchor: str = Field(min_length=8, max_length=180)
    developing: bool
    impact_tags: list[str] = Field(default_factory=list, max_length=4)

class ScoutResult(BaseModel):
    stories: list[ScoutItem] = Field(max_length=10)

class EditorResult(BaseModel):
    selected_ids: list[str] = Field(max_length=15)

class Story(BaseModel):
    id: str
    headline: str
    summary: str
    why_it_matters: str
    category: Category
    status: Literal["confirmed", "developing"]
    score: int = Field(ge=0, le=100)
    published_at: datetime
    sources: list[Source] = Field(min_length=1)
    impact_tags: list[str] = Field(default_factory=list)
    evidence_anchor: str | None = Field(default=None, max_length=180)
    coverage: Literal["editorial", "additional", "evergreen"] = "editorial"
    feature: Literal["news", "research_paper", "architecture", "funding_watch", "case_study", "industry_insight", "developing"] = "news"

class Digest(BaseModel):
    schema_version: Literal[1] = 1
    edition: str
    generated_at: datetime
    status: Literal["complete", "partial", "empty"]
    stories: list[Story] = Field(max_length=45)
    email_story_ids: list[str] | None = Field(default=None, max_length=15)

    def email_stories(self):
        if self.email_story_ids is None:
            return [s for s in self.stories if s.coverage == "editorial"][:15]
        indexed = {s.id: s for s in self.stories if s.coverage == "editorial"}
        return [indexed[sid] for sid in dict.fromkeys(self.email_story_ids) if sid in indexed][:15]