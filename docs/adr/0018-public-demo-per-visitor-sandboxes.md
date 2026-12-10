---
status: proposed
---

# Public demo: master's code on fake data, one sandbox per visitor, no sign-in

For a public test, anyone should be able to try IntegratED as a learner, a
volunteer (mentor) or a teacher without an invite code, a password or a
Google account: sign up with a button that fills the form in, skip the survey
or the placement test, pair themselves with someone, become the teacher who
runs it all. It must still be safe to put on the open internet next to an app
whose real users are refugee minors.

## Decision

1. **A fourth environment, `APP_ENV=demo`**, sandboxed like a preview
   (ADR 0013): `REFUSED_IN_PREVIEW` applies, so a demo handed a
   `DATABASE_URL`, a bucket, Google or PostHog credential will not start;
   SQLite and a local bucket in the container, a per-boot secret key. Unlike a
   preview it may hold three keys of its own (`ALLOWED_IN_DEMO`), all spent
   only on made-up data: a Gemini key makes the assistant the real model,
   rationed per sandbox and per day (`helpers/demo/quota.py`); an ElevenLabs
   key with `TTS_ENABLED` gives read-aloud the real voice; a Stripe key, which
   must be a test key, makes Donate open Stripe's test checkout. Without them
   the assistant is scripted and voice and Stripe are off. It only runs as the
   Cloud Run service `demo`. It serves `master`, never PR code, so it needs no
   IAP: it is public.
2. **No shared accounts.** A public site with the preview's shared personas
   would let one visitor rename, delete or deface what the next one sees, and
   the preview's hub signs in as an administrator. Instead the first role a
   visitor picks builds them a **sandbox**: a made-up school with a teacher,
   three volunteers and six learners, two of them a pair with history. Every
   later start, switch or sign-up stays inside it. The browser's signed
   session names the sandbox, nothing the browser sends picks an account, and
   the app's own row scoping (a teacher's roster, a volunteer's learners)
   keeps sandboxes apart. No administrator or school admin is ever created.
3. **Sign-up without codes or Google**: the dock shows the sandbox's invite
   code and fills the forms; "Sign in with Google" opens a stand-in that only
   ever creates a *new* account on the sandbox's own domain, never signs in
   as an email the browser names.
4. **Switched off**: worksheet uploads (the library is shared by every
   teacher, so one visitor's upload would reach all, and the bucket lives in
   memory), request bodies over 256 KB. Sandboxes are hidden from every public
   list of schools and another visitor's school page is a 404.
5. **Bounded, not cleaned up.** Sandboxes are never deleted one by one; a
   restart (idle scale-to-zero or a deploy) wipes everything, new sandboxes
   are rationed per address, and `MAX_SANDBOXES` caps the total until then.

## Consequences

- `routes/demo/` and the dock exist only under `APP_ENV=demo`; tests cover
  that they 404 elsewhere and that the guard refuses real credentials.
- A visitor who clears cookies loses their sandbox (it stays until restart).
- Real Google sign-in cannot be tried in the demo. Real LLM answers, real
  TTS and Stripe's (test) checkout can, once the demo is given its keys.
- One-time setup outside the repo: a `demo` Cloud Run service in the preview
  project, public (`allUsers` invoker), `--max-instances=1`
  ([../operations/demo.md](../operations/demo.md)).
