import re
from git import Repo


# Git automatically adds this trailer when you run `git cherry-pick -x`
CHERRY_PICK_TRAILER = re.compile(
    r"\(cherry picked from commit ([0-9a-f]{7,40})\)", re.IGNORECASE
)

# GitHub auto-generates this title when you click "Revert PR" in the UI
REVERT_TITLE_PATTERN = re.compile(r'^Revert\s+"?(.*?)"?\s*$', re.IGNORECASE)

# Match "Reverts #123" or "This reverts PR #123" in PR body/commit message
REVERT_REF_PATTERN = re.compile(r'[Rr]everts?\s+(?:PR\s+)?#(\d+)')


def detect_cherry_pick(commit_message: str) -> str | None:
    """
    Returns the original commit SHA if this commit is a cherry-pick, else None.
    Relies on the -x flag trailer that git cherry-pick adds automatically.
    """
    match = CHERRY_PICK_TRAILER.search(commit_message)
    return match.group(1) if match else None


def detect_revert(pr_title: str, pr_body: str | None) -> int | None:
    """
    Returns the original PR number if this PR is a revert of another PR.
    Checks both the title pattern ('Revert "PR title"') and body references.
    """
    # Check title first — GitHub's auto-generated revert titles are reliable
    if REVERT_TITLE_PATTERN.match(pr_title):
        # Try to find the PR number from the body
        body = pr_body or ""
        ref_match = REVERT_REF_PATTERN.search(body)
        if ref_match:
            return int(ref_match.group(1))
        # Title looks like a revert but no PR number found — still flag it
        return -1  # -1 = is a revert but couldn't identify original PR number

    return None


def get_commits_in_range(repo: Repo, base_branch: str, head_branch: str) -> list:
    """
    Returns commits that are in head_branch but NOT in base_branch.
    This is git log base_branch..head_branch
    """
    base_commit = repo.commit(base_branch)
    head_commit = repo.commit(head_branch)
    commits = list(repo.iter_commits(f"{base_commit.hexsha}..{head_commit.hexsha}"))
    return commits


def build_base_sha_set(repo: Repo, base_branch: str) -> set[str]:
    """
    Returns full set of commit SHAs reachable from base_branch.
    Used to cross-check if a cherry-pick's original commit is already in base.
    """
    return {c.hexsha for c in repo.iter_commits(base_branch)} 