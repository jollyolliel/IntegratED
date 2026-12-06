"""Decide a pull request's triage: its release:* label, deploy:skip, and the workflow-edit flag.

.github/workflows/triage.yml pipes the PR in as JSON on stdin
({"author": ..., "labels": [...], "files": [...]}) and gets back the labels to add
and remove and the commit status to post. Standard library only: the workflow runs
it with the runner's own python3, without installing the project.

The rules:
- Exactly one release:* label passes. None fails, unless the PR is Dependabot's
  (release:patch + deploy:skip) or touches nothing the production image contains
  (release:skip + deploy:skip), which are labelled here. Two fail, because
  auto-tag.yml would quietly pick one of them.
- A change under .github/workflows/ gets the ci:workflow-change label: that PR's own
  checks ran its edited copy of those workflows, so read the workflow diff.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field

RELEASE_LABELS = ("release:major", "release:minor", "release:patch", "release:skip", "release:none")
DEPLOY_SKIP = "deploy:skip"
WORKFLOW_FLAG = "ci:workflow-change"
WORKFLOWS_DIR = ".github/workflows/"

# Mirrors .dockerignore: a file the image never contains cannot change production.
# DOCKERFILE and .dockerignore are left out on purpose: they shape the image itself.
_NOT_SHIPPED_DIRS = (".github/", ".claude/", "docs/", "tests/", "lint/", "scripts/", "seed/")
_NOT_SHIPPED_FILES = {"sgconfig.yml", "LICENSE", ".gitignore", ".gitattributes", ".coveragerc"}
_SHIPPED_EXCEPTIONS = {"scripts/tailwind.py"}  # the tailwind-builder stage COPYs it

MAX_DESCRIPTION = 140  # GitHub rejects a longer commit-status description


@dataclass
class Triage:
    state: str  # "success" or "failure", posted as the `triage` commit status
    description: str
    add: list[str] = field(default_factory=list)
    remove: list[str] = field(default_factory=list)
    workflows: list[str] = field(default_factory=list)


def ships(path: str) -> bool:
    """Whether the production image contains this repository path."""
    if path in _SHIPPED_EXCEPTIONS:
        return True
    if path in _NOT_SHIPPED_FILES or path.lower().endswith(".md"):
        return False
    return not path.startswith(_NOT_SHIPPED_DIRS)


def triage(author: str, labels: list[str], files: list[str]) -> Triage:
    release = [label for label in RELEASE_LABELS if label in labels]
    shipped = any(ships(path) for path in files)
    add: list[str] = []

    if not release and author == "dependabot[bot]":
        add = ["release:patch", DEPLOY_SKIP]
        reason = "Dependabot: release:patch, deploy:skip"
    elif not release and not shipped:
        add = ["release:skip", DEPLOY_SKIP]
        reason = "Nothing here ships: release:skip, deploy:skip"
    else:
        reason = ""
    add = [label for label in add if label not in labels]

    if len(release) > 1:
        state, description = "failure", f"Keep one release label, not {', '.join(release)}"
    elif not release and not add:
        state = "failure"
        description = "Add a release label: release:major, release:minor, release:patch or release:skip"
    else:
        state = "success"
        description = reason or release[0] + (f", {DEPLOY_SKIP}" if DEPLOY_SKIP in labels else "")
        if release in (["release:skip"], ["release:none"]) and shipped:
            description += " (note: this PR changes shipped code)"

    workflows = sorted(path for path in files if path.startswith(WORKFLOWS_DIR))
    remove: list[str] = []
    if workflows and WORKFLOW_FLAG not in labels:
        add.append(WORKFLOW_FLAG)
    elif not workflows and WORKFLOW_FLAG in labels:
        remove.append(WORKFLOW_FLAG)

    return Triage(state, description[:MAX_DESCRIPTION], add, remove, workflows)


def main() -> None:
    pr = json.load(sys.stdin)
    result = triage(author=pr["author"], labels=pr["labels"], files=pr["files"])
    json.dump(asdict(result), sys.stdout)


if __name__ == "__main__":
    main()
