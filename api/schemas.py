from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


# ─── Enums ────────────────────────────────────────────────────────────────────

class ReleaseStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    RELEASED = "released"
    FAILED = "failed"


class PRStatus(str, Enum):
    PENDING = "pending"
    TESTED = "tested"
    FAILED = "failed"
    EXCLUDED = "excluded"


# ─── Requests ─────────────────────────────────────────────────────────────────

class AnalyzeReleaseRequest(BaseModel):
    """POST /releases/analyze — trigger Phase 1 engine + persist results."""
    name: str = Field(..., description="Human label e.g. 'release/us/02.28.2026'")
    repo_local_path: str = Field(..., description="Local path to cloned git repo")
    github_repo: str = Field(..., description="GitHub repo e.g. 'malav312/releasepilot-test-repo'")
    base_branch: str = Field(..., description="Older release branch")
    head_branch: str = Field(..., description="Newer release branch")
    region: Optional[str] = Field(None, description="Optional label e.g. 'us'")
    include_patterns: list[str] = Field(default_factory=list)
    exclude_patterns: list[str] = Field(default_factory=list)


class UpdateReleaseStatusRequest(BaseModel):
    status: ReleaseStatus


class UpdatePRStatusRequest(BaseModel):
    status: PRStatus


class UpdatePRNotesRequest(BaseModel):
    notes: str


# ─── Responses ────────────────────────────────────────────────────────────────

class PRResponse(BaseModel):
    id: int
    release_id: int
    pr_number: int
    title: str
    author: str
    pr_url: Optional[str]
    merge_commit_sha: str
    status: str
    notes: Optional[str]
    is_cherry_pick: bool
    is_revert: bool
    revert_of_pr: Optional[int]
    cherry_pick_of_sha: Optional[str]
    net_zero_pair: Optional[int]
    files_changed: list[str]
    paths_matched: list[str]
    labels: list[str]
    risk_level: str
    slack_notified_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ReleaseResponse(BaseModel):
    id: int
    name: str
    repo: str
    base_branch: str
    head_branch: str
    region: Optional[str]
    status: str
    total_commits: int
    flagged_net_zero: list
    created_at: datetime
    analyzed_at: Optional[datetime]
    prs: list[PRResponse] = []

    model_config = {"from_attributes": True}


class ReleaseSummaryResponse(BaseModel):
    """Lightweight list view — no PRs embedded."""
    id: int
    name: str
    repo: str
    base_branch: str
    head_branch: str
    region: Optional[str]
    status: str
    total_commits: int
    pr_count: int
    created_at: datetime
    analyzed_at: Optional[datetime]

    model_config = {"from_attributes": True}