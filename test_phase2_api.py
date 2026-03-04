"""
Phase 2 — Manual Integration Test
Run: python test_phase2_api.py

Requires the API to be running: python run_api.py
"""

import asyncio
import httpx
import os
from dotenv import load_dotenv

load_dotenv()

LOCAL_REPO_PATH = os.getenv("REPO_LOCAL_PATH")

BASE = "http://127.0.0.1:8000"


async def run():
    async with httpx.AsyncClient(timeout=120) as client:

        # 1. Health check
        r = await client.get(f"{BASE}/health")
        assert r.status_code == 200
        print(" Health check passed")

        # 2. Trigger analysis
        payload = {
            "name": "release/us/02.28.2026",
            "repo_local_path": LOCAL_REPO_PATH,
            "github_repo": "malav312/releasepilot-test-repo",
            "base_branch": "release/us/02.21.2026",
            "head_branch": "release/us/02.28.2026",
            "region": "us",
            "include_patterns": ["src/modules/UsModule/*", "src/shared/*"],
            "exclude_patterns": [],
        }
        r = await client.post(f"{BASE}/releases/analyze", json=payload)
        assert r.status_code == 201, f"Analyze failed: {r.text}"
        release = r.json()
        release_id = release["id"]
        print(f" Release created: id={release_id}, PRs={len(release['prs'])}")

        # 3. List releases
        r = await client.get(f"{BASE}/releases")
        assert r.status_code == 200
        print(f" List releases: {len(r.json())} release(s)")

        # 4. Get full release
        r = await client.get(f"{BASE}/releases/{release_id}")
        assert r.status_code == 200
        print(f" Get release: {r.json()['name']}")

        # 5. Mark first PR as tested
        if release["prs"]:
            pr_id = release["prs"][0]["id"]
            r = await client.patch(f"{BASE}/prs/{pr_id}/status", json={"status": "tested"})
            assert r.status_code == 200
            assert r.json()["status"] == "tested"
            print(f" PR #{release['prs'][0]['pr_number']} marked as tested ")

            # 6. Add notes
            r = await client.patch(f"{BASE}/prs/{pr_id}/notes", json={"notes": "Tested by dev on staging. LGTM."})
            assert r.status_code == 200
            print(f" Notes added to PR")

        # 7. Mark release as in_progress
        r = await client.patch(f"{BASE}/releases/{release_id}/status", json={"status": "in_progress"})
        assert r.status_code == 200
        print(f" Release status updated to in_progress")

        # 8. Filter PRs by status
        r = await client.get(f"{BASE}/prs/release/{release_id}?status=pending")
        assert r.status_code == 200
        print(f" Pending PRs: {len(r.json())}")

        print("\n All Phase 2 tests passed!")


if __name__ == "__main__":
    asyncio.run(run())