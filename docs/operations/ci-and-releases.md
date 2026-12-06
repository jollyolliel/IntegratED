# CI and releases

The workflows in `.github/workflows/` and the labels that steer them.

## What runs when

| Workflow | Trigger | Does |
|---|---|---|
| `tests.yml` | every push / PR to `master` | `ruff check`, `ty check`, then the full test suite with coverage (floor 78%). Dependabot PRs run a smoke job instead (install without dev deps, `import main`) |
| `codeql.yml` | every push / PR to `master`, weekly, manually | CodeQL code scanning for Python, JS and the workflows, configured by `.github/codeql/codeql-config.yml` (see [Security scanning](#security-scanning)) |
| `migrations.yml` | changes to migrations, models or the lock | replays every migration on a real Postgres 17 and diffs against the models — catches SQLite-only migrations |
| `deploy.yml` | push to `master` | builds and deploys ([deployment.md](deployment.md)) unless skipped — **independent of tests** |
| `preview.yml` | `/preview` replies on PRs, PR open/close, pushes to `master`, nightly | a preview URL per PR on request plus a `main` baseline ([previews.md](previews.md)); skipped until the one-time setup is done |
| `auto-tag.yml` | after `tests.yml` succeeds on `master` | tags `vX.Y.Z` and creates the GitHub Release |
| `release.yml` | a hand-pushed `v*.*.*` tag | creates a Release |
| `triage.yml` | PR opened, pushed to or relabelled; manually for every open PR | posts the `triage` status that merging needs (see [Triage](#triage)) |
| `labels.yml` | its own change, or manually | creates the CI labels |
| `claude.yml` | `@claude` comments | Claude in GitHub |

So a red test run blocks the version tag, not the deploy. Run ruff, ty and the
relevant tests before pushing.

## Steering a merge

Pull requests carry **labels**; direct pushes carry **tokens in the commit
message**. Labels win for PRs (a stray token in one squashed commit can't
hijack them).

| Want | PR | Direct push |
|---|---|---|
| Version bump | `release:major` / `release:minor` / `release:patch`; none → **minor** | `#major` / `#minor` / `#patch`; none → **patch** |
| No release | `release:skip` | `#none` |
| No deploy | `deploy:skip` | `#donttriggerdeploy` |

Commit-message wording: the `.claude/skills/create-commit-message` skill.

## Triage

A PR can't merge until `triage.yml` posts a green `triage` status (a required
check in the `master` ruleset). Green means exactly one `release:*` label; none
or two is red. The rules are `scripts/triage_pr.py`, and it labels the obvious
cases itself:

- Dependabot → `release:patch` + `deploy:skip`;
- nothing the image contains changes (docs, tests, `.github/`, `.claude/`,
  `scripts/`, `seed/`, any `.md`; mirrors `.dockerignore`) → `release:skip` +
  `deploy:skip`;
- an edit under `.github/workflows/` → `ci:workflow-change` (see below).

Anything else is picked by whoever opens the PR, agents included: the
`release:*` label, `deploy:skip` when a redeploy is pointless, and a note on
risk and merge order (the PR template has the headings). Changing a label
re-runs the check. After `triage.yml` first lands, run it once by hand
(Actions → Triage → Run workflow) to triage the PRs already open.

## Which copy of a workflow runs

| Trigger | Copy that runs | Here |
|---|---|---|
| `pull_request` | the PR's merge commit, so **the PR's edited copy** | `tests.yml`, `codeql.yml`, `migrations.yml`, `preview.yml`'s offer and teardown |
| `pull_request_target`, `issue_comment`, `workflow_run`, `schedule` | `master`'s | `triage.yml`, `preview.yml`'s `/preview` deploy, `claude.yml`, `auto-tag.yml` |
| `push` to `master` | the pushed (merged) commit | `deploy.yml`, `labels.yml` |

A PR that edits `tests.yml` is tested by its own edit: that is how a workflow
change gets tried before it merges, and also how one could quietly weaken a
check. So `triage.yml` labels such PRs `ci:workflow-change` and says which
files: read the workflow diff before trusting their green checks. Nothing that
holds production credentials runs a PR's copy: `deploy.yml` runs only after the
merge, and the prod deployer trusts only `deploy.yml` on `master`
([previews.md](previews.md#the-rules-that-keep-it-safe)).

## Dependabot

One weekly PR for every ecosystem together (Python via uv, GitHub Actions,
the Docker base images — a multi-ecosystem group), labelled `release:patch` +
`deploy:skip`; that weekly PR also picks up fixes for non-critical
advisories. Only **critical** advisories get an immediate security PR (one
per dependency, same labels).
The severity filter is a repo setting, not `dependabot.yml`: Settings → Code
security → "Dependabot security updates" is off, and a custom Dependabot rule
targeting `severity:critical` opens the pull requests. Dependabot PRs never deploy (skipped by
author, not only by label) and skip the full suite; the full suite runs on the
merge commit instead, so tagging is still gated on it.

The "does this bump break anything?" judgement is not a workflow: a scheduled
Claude Code session reviews the weekly Dependabot PR on Monday mornings, after
the 06:00 Europe/Athens run has opened it.

## Security scanning

`codeql.yml` is CodeQL's *advanced* setup, so GitHub's default setup must stay
off (it rejects uploads from a workflow while default setup is on). The config
runs `security-and-quality` (a superset of the default and
`security-extended` suites), the `local` threat model (CLI arguments,
environment variables and files count as untrusted, which is what reaches
`commands.py` and the content-folder sync), and the GitHub Security Lab
community packs. It skips `scripts/`, `.claude/` and `tests/`: none of them
ships in the image or runs on the server, and ruff and ty still lint them. Five
queries whose every alert here was a false positive are excluded in
`query-filters`, each with the reason and what still covers the risk.
Findings land under the repository's *Security → Code scanning*. How to report
a vulnerability: `SECURITY.md`.

## Workflow hygiene

Every `uses:` is pinned to a full commit SHA with the version in a trailing
comment (`@<sha> # v7.0.1`), so a moved tag cannot change what runs;
Dependabot bumps the SHA and the comment together.

Untrusted text (commit messages, PR labels and titles) is read through
environment variables inside scripts, never interpolated as `${{ }}` into a
shell line.

`pull_request_target` runs `master`'s copy with a write token, even for a
fork's PR, so a job on it never checks out or runs the PR's code: `triage.yml`
checks out `master` and reads the PR's labels and file names as data.
