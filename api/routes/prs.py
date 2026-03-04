from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.database import get_db
from api.models import ReleasePR
from api.schemas import (
    PRResponse,
    UpdatePRStatusRequest,
    UpdatePRNotesRequest,
)

router = APIRouter(prefix="/prs", tags=["prs"])


@router.get("/{pr_id}", response_model=PRResponse)
async def get_pr(pr_id: int, db: AsyncSession = Depends(get_db)):
    row = await db.execute(select(ReleasePR).where(ReleasePR.id == pr_id))
    pr = row.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")
    return pr


@router.patch("/{pr_id}/status", response_model=PRResponse)
async def update_pr_status(
    pr_id: int,
    body: UpdatePRStatusRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Mark a PR as tested ✅, failed ❌, pending, or excluded.
    This is the primary release manager workflow action.
    """
    row = await db.execute(select(ReleasePR).where(ReleasePR.id == pr_id))
    pr = row.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")

    pr.status = body.status.value
    await db.commit()
    await db.refresh(pr)
    return pr


@router.patch("/{pr_id}/notes", response_model=PRResponse)
async def update_pr_notes(
    pr_id: int,
    body: UpdatePRNotesRequest,
    db: AsyncSession = Depends(get_db),
):
    """Add or update release manager notes on a PR (e.g. 'needs revert', 'waiting on dev')."""
    row = await db.execute(select(ReleasePR).where(ReleasePR.id == pr_id))
    pr = row.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")

    pr.notes = body.notes
    await db.commit()
    await db.refresh(pr)
    return pr


@router.get("/release/{release_id}", response_model=list[PRResponse])
async def list_prs_for_release(
    release_id: int,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    List all PRs for a release. Optionally filter by status:
    ?status=pending  ?status=tested  ?status=failed  ?status=excluded
    """
    stmt = select(ReleasePR).where(ReleasePR.release_id == release_id)
    if status:
        stmt = stmt.where(ReleasePR.status == status)
    stmt = stmt.order_by(ReleasePR.pr_number)

    rows = await db.execute(stmt)
    return rows.scalars().all()