import os
from git import Repo
from github import Github
from dotenv import load_dotenv

from core.models.pr import PRRecord, PRStatus, ReleaseComparison
from core.filters.path_filter import PathFilterConfig, filter_pr_by_paths
from core.git.detector import (
    detect_cherry_pick,
    detect_revert,
    get_commits_in_range,
    build_base_sha_set,
)

load_dotenv()


class PRFetcher:
    def __init__(self, repo_local_path: str, github_repo_name: str):
        """
        repo_local_path   : local path to the cloned repo (for git ops)
        github_repo_name  : e.g. "malav312/releasepilot-test-repo"
        """
        token = os.getenv("GITHUB_TOKEN")
        if not token:
            raise ValueError("GITHUB_TOKEN not set in .env")

        self.local_repo = Repo(repo_local_path)
        self.gh_repo = Github(token).get_repo(github_repo_name)
        self.github_repo_name = github_repo_name

    def _fetch_remote(self):
        """Pull latest from remote so our local view is up to date."""
        self.local_repo.remotes.origin.fetch()

    def _get_pr_for_commit(self, sha: str) -> dict | None:
        """
        Ask GitHub API: which merged PR does this commit belong to?
        Returns dict with pr_number, title, author, labels, body — or None.
        """
        try:
            pulls = self.gh_repo.get_commit(sha).get_pulls()
            for pr in pulls:
                if pr.merged:
                    return {
                        "pr_number": pr.number,
                        "title": pr.title,
                        "author": pr.user.login,
                        "labels": [l.name for l in pr.labels],
                        "body": pr.body or "",
                        "files": [f.filename for f in pr.get_files()],
                    }
        except Exception:
            pass
        return None

    def compare(
        self,
        base_branch: str,
        head_branch: str,
        path_filter: PathFilterConfig,
    ) -> ReleaseComparison:
        """
        Core method. Compares base_branch..head_branch, returns ReleaseComparison.
        """
        self._fetch_remote()

        # Use remote refs so we don't need local tracking branches
        base_ref = f"origin/{base_branch}"
        head_ref = f"origin/{head_branch}"

        commits = get_commits_in_range(self.local_repo, base_ref, head_ref)
        base_sha_set = build_base_sha_set(self.local_repo, base_ref)

        seen_prs: dict[int, PRRecord] = {}   # pr_number → PRRecord
        excluded: list[PRRecord] = []

        for commit in commits:
            sha = commit.hexsha
            message = commit.message

            pr_data = self._get_pr_for_commit(sha)
            if not pr_data:
                continue  # direct push commit, no PR — skip for now

            pr_num = pr_data["pr_number"]
            if pr_num in seen_prs:
                continue  # already processed this PR via another commit

            # --- cherry-pick detection ---
            original_sha = detect_cherry_pick(message)
            is_cherry_pick = original_sha is not None
            cherry_of = None
            if is_cherry_pick and original_sha:
                # If the original commit is already in base, this is a backport
                # that's already accounted for — flag it
                cherry_of = original_sha if original_sha not in base_sha_set else original_sha

            # --- revert detection ---
            reverted_pr = detect_revert(pr_data["title"], pr_data["body"])
            is_revert = reverted_pr is not None

            # --- path filtering ---
            files = pr_data["files"]
            should_include, matched_patterns = filter_pr_by_paths(files, path_filter)

            record = PRRecord(
                pr_number=pr_num,
                title=pr_data["title"],
                author=pr_data["author"],
                merge_commit_sha=sha,
                files_changed=files,
                paths_matched=matched_patterns,
                labels=pr_data["labels"],
                is_cherry_pick=is_cherry_pick,
                cherry_pick_of_sha=cherry_of,
                is_revert=is_revert,
                revert_of_pr=reverted_pr if reverted_pr and reverted_pr > 0 else None,
            )

            if should_include:
                seen_prs[pr_num] = record
            else:
                record.status = PRStatus.EXCLUDED
                excluded.append(record)

        # --- net-zero detection ---
        # If PR X is a revert of PR Y and both are in our included list → flag pair
        flagged_pairs: list[tuple[int, int]] = []
        for pr_num, record in seen_prs.items():
            if record.is_revert and record.revert_of_pr in seen_prs:
                original = seen_prs[record.revert_of_pr]
                record.net_zero_pair = record.revert_of_pr
                original.net_zero_pair = pr_num
                pair = tuple(sorted([pr_num, record.revert_of_pr]))
                if pair not in flagged_pairs:
                    flagged_pairs.append(pair)

        return ReleaseComparison(
            repo=self.github_repo_name,
            base_branch=base_branch,
            head_branch=head_branch,
            total_commits=len(commits),
            prs=list(seen_prs.values()),
            flagged_net_zero=flagged_pairs,
            excluded_prs=excluded,
        )