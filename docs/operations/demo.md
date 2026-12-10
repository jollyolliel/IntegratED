# Public demo

A public test site where anyone can try every role without a code, a password
or a Google account. Why it is shaped this way:
[ADR 0018](../adr/0018-public-demo-per-visitor-sandboxes.md). Code:
`routes/demo/`, `helpers/demo/sandbox.py`, the dock in
`templates/components/shell/demo_dock.jx`.

## What a visitor gets

`/demo/` offers learner, volunteer and teacher, each starting at sign-up, the
survey, the placement map or the dashboard. The first pick builds the
visitor's own sandbox school. Every page then carries a **Demo** button in the
bottom start corner: fill in the form on screen, skip the survey or the
placement test, pair with someone, switch role, leave.

## Running it

It is the preview image booting into demo mode. It needs no credential, and
refuses all but its own three (`ALLOWED_IN_DEMO` in `settings.py`):

```sh
docker build -f DOCKERFILE --target demo --build-context previewdata=seed/files -t demo .
docker run --rm -p 8080:8080 -e APP_ENV=demo demo
```

On Cloud Run: a service named `demo` (the only name `APP_ENV=demo` accepts)
in the preview project, as the zero-role runtime account,
`--set-env-vars=APP_ENV=demo`, `--max-instances=1` (one SQLite database),
`--min-instances=0`, and `--allow-unauthenticated` with no IAP.
`.github/workflows/demo.yml` builds and deploys it on every push to `master`
(or by hand), as its own runtime account `DEMO_RUNTIME_SERVICE_ACCOUNT`, the
only account that may read its keys: never the PR previews' one.

Its own keys live in the preview project's Secret Manager and are mounted
with `--set-secrets`, listed in the `DEMO_SECRETS` repository variable: `demo-gemini-key` as `GEMINI_AISTUDIO_API_KEY` (the
real assistant, rationed in `helpers/demo/quota.py`), `demo-eleven-key` as
`ELEVEN_API_KEY` with `TTS_ENABLED=true` (the real read-aloud voice), and
`demo-stripe-test-key` as `STRIPE_SECRET_KEY` (Stripe's test checkout; a live
key stops startup). Set `CONTACT_EMAIL` and `GITHUB_REPO_URL` too, for the
footer and legal pages.

The same rule as previews holds: each new credential setting belongs in
`REFUSED_IN_PREVIEW`, and each new outside service needs a decision about
what it does in the demo. A new feature that lets one user put something in
front of users of other schools needs a line in `OFF_IN_DEMO`.
