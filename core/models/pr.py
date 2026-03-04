from pydantic import BaseModel
from typing import Optional
from enum import Enum


class PRStatus(str, Enum):
    PENDING = "pending"
    TESTED = "tested"      
    FAILED = "failed"       
    APPROVED = "approved"
    EXCLUDED = "excluded"


class PRRiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


class PRRecord(BaseModel):
    pr_number: int
    title: str
    author: str
    merge_commit_sha: str
    files_changed: list[str]
    paths_matched: list[str]          # which include patterns matched
    labels: list[str]
    status: PRStatus = PRStatus.PENDING
    risk_level: PRRiskLevel = PRRiskLevel.UNKNOWN

    # detection flags
    is_cherry_pick: bool = False
    is_revert: bool = False
    revert_of_pr: Optional[int] = None   # PR number this reverts
    cherry_pick_of_sha: Optional[str] = None
    net_zero_pair: Optional[int] = None  # PR number it cancels out with

    class Config:
        use_enum_values = True


class ReleaseComparison(BaseModel):
    repo: str
    base_branch: str       # older release  e.g. release/us/02.21.2026
    head_branch: str       # newer release  e.g. release/us/02.28.2026
    total_commits: int
    prs: list[PRRecord]
    flagged_net_zero: list[tuple[int, int]]  # pairs of (pr, revert_pr)
    excluded_prs: list[PRRecord]