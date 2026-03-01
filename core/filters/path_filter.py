import fnmatch
from dataclasses import dataclass


@dataclass
class PathFilterConfig:
    """
    include_patterns: PR must touch at least one of these paths to be included.
                      Empty list = include everything.
    exclude_patterns: If a PR only touches these paths, it's excluded.
                      A PR that touches BOTH include and exclude paths stays IN
                      (include wins — you want it if it touches your module).
    """
    include_patterns: list[str]
    exclude_patterns: list[str]


def match_pattern(path: str, patterns: list[str]) -> list[str]:
    """Return which patterns matched the given path."""
    matched = []
    for pattern in patterns:
        if fnmatch.fnmatch(path, pattern):
            matched.append(pattern)
    return matched


def filter_pr_by_paths(
    changed_files: list[str],
    config: PathFilterConfig,
) -> tuple[bool, list[str]]:
    """
    Returns (should_include, matched_patterns).

    Logic:
    1. If include_patterns is empty, all paths are candidates.
    2. A file must match at least one include_pattern to count.
    3. If ALL matched files are also in exclude_patterns → exclude the PR.
    4. If at least one file matches include but not exclude → include the PR.
    """
    if not changed_files:
        return False, []

    # Step 1: find files that match include patterns
    if config.include_patterns:
        included_files = []
        matched_patterns = []
        for f in changed_files:
            patterns_hit = match_pattern(f, config.include_patterns)
            if patterns_hit:
                included_files.append(f)
                matched_patterns.extend(patterns_hit)

        if not included_files:
            return False, []  # touches nothing we care about
    else:
        # no include filter = everything qualifies
        included_files = changed_files
        matched_patterns = ["*"]

    # Step 2: from included files, check if any survive exclude filter
    if config.exclude_patterns:
        surviving = [
            f for f in included_files
            if not match_pattern(f, config.exclude_patterns)
        ]
        if not surviving:
            return False, []  # all relevant files are in excluded paths
    
    return True, list(set(matched_patterns))