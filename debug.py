import os
from git import Repo
from github import Github
from dotenv import load_dotenv

load_dotenv()

REPO_LOCAL_PATH = os.getenv("REPO_LOCAL_PATH")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_REPO = "malav312/releasepilot-test-repo"
BASE = "release/us/02.21.2026"
HEAD = "release/us/02.28.2026"

print(f"Token loaded: {'yes' if GITHUB_TOKEN else 'NO - CHECK .env'}")
print(f"Local path: {REPO_LOCAL_PATH}\n")

# Step 1: local git - what commits are between the two branches?
local_repo = Repo(REPO_LOCAL_PATH)
local_repo.remotes.origin.fetch()

base_ref = f"origin/{BASE}"
head_ref = f"origin/{HEAD}"

commits = list(local_repo.iter_commits(f"{base_ref}..{head_ref}"))
print(f"Found {len(commits)} commits between branches:\n")

for c in commits:
    print(f"  SHA : {c.hexsha}")
    print(f"  MSG : {c.message.strip()[:80]}")
    print(f"  Author: {c.author.name}")
    print()

# Step 2: for each commit, check what GitHub API returns
gh = Github(GITHUB_TOKEN)
repo = gh.get_repo(GITHUB_REPO)

print("--- GitHub API PR lookup ---\n")
for c in commits:
    sha = c.hexsha
    print(f"Checking SHA: {sha[:8]}...")
    try:
        pulls = list(repo.get_commit(sha).get_pulls())
        if pulls:
            for pr in pulls:
                print(f"  -> PR #{pr.number} | '{pr.title}' | merged={pr.merged}")
        else:
            print(f"  -> No PRs found for this commit")
    except Exception as e:
        print(f"  -> ERROR: {e}")
    print()