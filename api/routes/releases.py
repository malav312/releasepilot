from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from api.database import get_db
from api.models import Release, ReleasePR
from api.schemas import (
    AnalyzeReleaseRequest,
    UpdateReleaseStatusRequest,
    ReleaseResponse,
    ReleaseSummaryResponse,
)

# Phase 1 engine imports
from core.git.fetcher import PRFetcher
from core.filters.path_filter import PathFilterConfig

router = APIRouter(prefix="/releases", tags=["releases"])


@router.post("/analyze", response_model=ReleaseResponse, status_code=201)
async def analyze_release(body: AnalyzeReleaseRequest, db: AsyncSession = Depends(get_db)):
    """
    Triggers the Phase 1 engine, persists the release + all PRs to SQLite.
    Returns the full release object with embedded PRs.
    """
    path_filter = PathFilterConfig(
        include_patterns=body.include_patterns,
        exclude_patterns=body.exclude_patterns,
    )

    try:
        fetcher = PRFetcher(body.repo_local_path, body.github_repo)
        result = fetcher.compare(body.base_branch, body.head_branch, path_filter)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

    # Persist release row
    release = Release(
        name=body.name,
        repo=result.repo,
        base_branch=result.base_branch,
        head_branch=result.head_branch,
        region=body.region,
        status="pending",
        total_commits=result.total_commits,
        flagged_net_zero=[list(pair) for pair in result.flagged_net_zero],
        analyzed_at=datetime.now(timezone.utc),
    )
    db.add(release)
    await db.flush()  # get release.id before inserting PRs

    # Persist included PRs
    for pr in result.prs:
        db_pr = ReleasePR(
            release_id=release.id,
            pr_number=pr.pr_number,
            title=pr.title,
            author=pr.author,
            pr_url=f"https://github.com/{result.repo}/pull/{pr.pr_number}",
            merge_commit_sha=pr.merge_commit_sha,
            status=pr.status if isinstance(pr.status, str) else pr.status.value,
            is_cherry_pick=pr.is_cherry_pick,
            is_revert=pr.is_revert,
            revert_of_pr=pr.revert_of_pr,
            cherry_pick_of_sha=pr.cherry_pick_of_sha,
            net_zero_pair=pr.net_zero_pair,
            files_changed=pr.files_changed,
            paths_matched=pr.paths_matched,
            labels=pr.labels,
            risk_level=pr.risk_level if isinstance(pr.risk_level, str) else pr.risk_level.value,
        )
        db.add(db_pr)

    # Persist excluded PRs too (status = excluded) — useful for audit trail
    for pr in result.excluded_prs:
        db_pr = ReleasePR(
            release_id=release.id,
            pr_number=pr.pr_number,
            title=pr.title,
            author=pr.author,
            pr_url=f"https://github.com/{result.repo}/pull/{pr.pr_number}",
            merge_commit_sha=pr.merge_commit_sha,
            status="excluded",
            is_cherry_pick=pr.is_cherry_pick,
            is_revert=pr.is_revert,
            revert_of_pr=pr.revert_of_pr,
            cherry_pick_of_sha=pr.cherry_pick_of_sha,
            net_zero_pair=pr.net_zero_pair,
            files_changed=pr.files_changed,
            paths_matched=pr.paths_matched,
            labels=pr.labels,
            risk_level=pr.risk_level if isinstance(pr.risk_level, str) else pr.risk_level.value,
        )
        db.add(db_pr)

    await db.commit()
    await db.refresh(release)

    # Reload with PRs eagerly
    stmt = (
        select(Release)
        .options(selectinload(Release.prs))
        .where(Release.id == release.id)
    )
    result_row = await db.execute(stmt)
    return result_row.scalar_one()


@router.get("", response_model=list[ReleaseSummaryResponse])
async def list_releases(db: AsyncSession = Depends(get_db)):
    """List all releases (summary, no embedded PRs)."""
    stmt = select(Release).order_by(Release.created_at.desc())
    rows = await db.execute(stmt)
    releases = rows.scalars().all()

    summaries = []
    for r in releases:
        # Count PRs separately to avoid loading full objects
        pr_stmt = select(ReleasePR).where(ReleasePR.release_id == r.id)
        pr_rows = await db.execute(pr_stmt)
        pr_count = len(pr_rows.scalars().all())
        summaries.append(
            ReleaseSummaryResponse(
                id=r.id,
                name=r.name,
                repo=r.repo,
                base_branch=r.base_branch,
                head_branch=r.head_branch,
                region=r.region,
                status=r.status,
                total_commits=r.total_commits,
                pr_count=pr_count,
                created_at=r.created_at,
                analyzed_at=r.analyzed_at,
            )
        )
    return summaries


@router.get("/{release_id}", response_model=ReleaseResponse)
async def get_release(release_id: int, db: AsyncSession = Depends(get_db)):
    """Get a single release with all its PRs."""
    stmt = (
        select(Release)
        .options(selectinload(Release.prs))
        .where(Release.id == release_id)
    )
    row = await db.execute(stmt)
    release = row.scalar_one_or_none()
    if not release:
        raise HTTPException(status_code=404, detail="Release not found")
    return release


@router.patch("/{release_id}/status", response_model=ReleaseResponse)
async def update_release_status(
    release_id: int,
    body: UpdateReleaseStatusRequest,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Release)
        .options(selectinload(Release.prs))
        .where(Release.id == release_id)
    )
    row = await db.execute(stmt)
    release = row.scalar_one_or_none()
    if not release:
        raise HTTPException(status_code=404, detail="Release not found")

    release.status = body.status.value
    await db.commit()
    await db.refresh(release)
    return release


@router.delete("/{release_id}", status_code=204)
async def delete_release(release_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete a release and all its PRs (cascade)."""
    row = await db.execute(select(Release).where(Release.id == release_id))
    release = row.scalar_one_or_none()
    if not release:
        raise HTTPException(status_code=404, detail="Release not found")
    await db.delete(release)
    await db.commit()