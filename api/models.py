from datetime import datetime, timezone
from sqlalchemy import Integer, String, Boolean, DateTime, JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Release(Base):
    __tablename__ = "releases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False)          # e.g. "release/us/02.28.2026"
    repo: Mapped[str] = mapped_column(String, nullable=False)         
    base_branch: Mapped[str] = mapped_column(String, nullable=False)
    head_branch: Mapped[str] = mapped_column(String, nullable=False)
    region: Mapped[str | None] = mapped_column(String, nullable=True)  # optional label
    status: Mapped[str] = mapped_column(String, default="pending")     # pending | in_progress | released | failed
    total_commits: Mapped[int] = mapped_column(Integer, default=0)
    flagged_net_zero: Mapped[list] = mapped_column(JSON, default=list) # [[pr_a, pr_b], ...]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    prs: Mapped[list["ReleasePR"]] = relationship(
        "ReleasePR", back_populates="release", cascade="all, delete-orphan"
    )


class ReleasePR(Base):
    __tablename__ = "release_prs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(Integer, ForeignKey("releases.id"), nullable=False)

    # PR identity
    pr_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    author: Mapped[str] = mapped_column(String, nullable=False)
    pr_url: Mapped[str | None] = mapped_column(String, nullable=True)
    merge_commit_sha: Mapped[str] = mapped_column(String, nullable=False)

    # Status — updated by release manager
    status: Mapped[str] = mapped_column(String, default="pending")  # pending | tested | failed | excluded
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)  # RM comments

    # Detection flags
    is_cherry_pick: Mapped[bool] = mapped_column(Boolean, default=False)
    is_revert: Mapped[bool] = mapped_column(Boolean, default=False)
    revert_of_pr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cherry_pick_of_sha: Mapped[str | None] = mapped_column(String, nullable=True)
    net_zero_pair: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Path / label metadata (stored as JSON arrays)
    files_changed: Mapped[list] = mapped_column(JSON, default=list)
    paths_matched: Mapped[list] = mapped_column(JSON, default=list)
    labels: Mapped[list] = mapped_column(JSON, default=list)

    # Risk level (for Phase 3 AI)
    risk_level: Mapped[str] = mapped_column(String, default="unknown")

    # Slack notification hook (Phase 3)
    slack_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    release: Mapped["Release"] = relationship("Release", back_populates="prs")