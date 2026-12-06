"""Unit tests for scripts/triage_pr.py, the rules triage.yml applies to every PR."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

APP_FILES = ["routes/learner.py", "templates/pages/map.jx"]


def triage(files, labels=(), author="jollyolliel"):
    from scripts.triage_pr import triage as run

    return run(author=author, labels=list(labels), files=list(files))


def test_a_code_pr_without_a_release_label_fails_and_says_which_labels_to_add():
    result = triage(APP_FILES)

    assert result.state == "failure"
    assert "release:" in result.description
    assert result.add == []


@pytest.mark.parametrize("label", ["release:major", "release:minor", "release:patch", "release:skip"])
def test_one_release_label_passes(label):
    result = triage(APP_FILES, [label])

    assert result.state == "success"
    assert label in result.description


def test_two_release_labels_fail_because_auto_tag_would_pick_one_silently():
    result = triage(APP_FILES, ["release:patch", "release:minor"])

    assert result.state == "failure"
    assert "release:minor" in result.description and "release:patch" in result.description


def test_unrelated_labels_do_not_count():
    result = triage(APP_FILES, ["bug", "documentation"])

    assert result.state == "failure"


@pytest.mark.parametrize(
    "files",
    [
        ["docs/backend/README.md"],
        ["tests/unit/test_x.py", "tests/support/app.py"],
        [".github/dependabot.yml", ".claude/skills/run/SKILL.md"],
        ["README.md", "CLAUDE.md", "routes/README.md"],
        ["scripts/add_translation_key.py", "lint/rules/x.yml", "sgconfig.yml"],
        ["seed/seed.toml"],
    ],
)
def test_a_pr_that_changes_nothing_in_the_image_is_labelled_skip_and_passes(files):
    result = triage(files)

    assert result.add == ["release:skip", "deploy:skip"]
    assert result.state == "success"


@pytest.mark.parametrize(
    "shipped",
    ["scripts/tailwind.py", "DOCKERFILE", ".dockerignore", "pyproject.toml", "uv.lock", "main.py",
     "migrations/versions/abc.py", "static/js/x.js", "translations/en.json", "entrypoint.sh"],
)
def test_one_shipped_file_makes_it_a_code_pr(shipped):
    result = triage(["docs/x.md", shipped])

    assert result.state == "failure"
    assert result.add == []


def test_a_labelled_docs_pr_keeps_its_labels():
    result = triage(["docs/x.md"], ["release:patch"])

    assert result.add == []
    assert result.state == "success"


def test_auto_skip_does_not_add_deploy_skip_twice():
    result = triage(["docs/x.md"], ["deploy:skip"])

    assert result.add == ["release:skip"]


def test_dependabot_gets_patch_and_deploy_skip():
    result = triage(["uv.lock", "pyproject.toml"], author="dependabot[bot]")

    assert result.add == ["release:patch", "deploy:skip"]
    assert result.state == "success"


def test_dependabot_with_its_own_labels_needs_nothing_added():
    result = triage(["uv.lock"], ["dependencies", "release:patch", "deploy:skip"], author="dependabot[bot]")

    assert result.add == []
    assert result.state == "success"


def test_release_skip_on_shipped_code_passes_with_a_note():
    result = triage(APP_FILES, ["release:skip"])

    assert result.state == "success"
    assert "shipped code" in result.description


def test_a_workflow_edit_is_flagged():
    result = triage([".github/workflows/tests.yml"])

    assert "ci:workflow-change" in result.add
    assert result.workflows == [".github/workflows/tests.yml"]


def test_the_flag_comes_off_when_the_workflow_edit_is_reverted():
    result = triage(APP_FILES, ["release:patch", "ci:workflow-change"])

    assert result.remove == ["ci:workflow-change"]
    assert result.workflows == []


def test_the_flag_is_not_added_twice():
    result = triage([".github/workflows/tests.yml"], ["release:skip", "ci:workflow-change"])

    assert "ci:workflow-change" not in result.add
    assert result.remove == []


def test_status_description_fits_githubs_140_character_limit():
    labels = ["release:major", "release:minor", "release:patch", "release:skip", "release:none"]

    assert len(triage(APP_FILES, labels).description) <= 140


def test_cli_reads_the_pr_on_stdin_and_prints_the_result():
    script = Path(__file__).resolve().parents[2] / "scripts" / "triage_pr.py"
    pr = {"author": "jollyolliel", "labels": [], "files": ["docs/x.md", ".github/workflows/x.yml"]}

    out = subprocess.run(
        [sys.executable, str(script)], input=json.dumps(pr), capture_output=True, text=True, check=True
    )

    result = json.loads(out.stdout)
    assert result["state"] == "success"
    assert result["add"] == ["release:skip", "deploy:skip", "ci:workflow-change"]
    assert result["remove"] == []
    assert result["workflows"] == [".github/workflows/x.yml"]
    assert result["description"]
