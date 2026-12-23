"""Behind Cloud Run, TLS ends at the front end: the app learns the request was https from
X-Forwarded-Proto. ProxyFix is only installed outside development, so this boots production."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]

_PROBE = """
import json
from urllib.parse import parse_qs, urlsplit

from flask import redirect

import main
from routes.auth import _oauth


class FakeGoogle:
    def authorize_redirect(self, redirect_uri):
        return redirect("https://accounts.google.test/auth?redirect_uri=" + redirect_uri)


_oauth._google = lambda: FakeGoogle()
response = main.app.test_client().get(
    "/login/google",
    # Cloud Run's front end is not on loopback, so gunicorn's own trust list never covers it.
    environ_base={"REMOTE_ADDR": "169.254.1.1"},
    headers={"Host": "app.example", "X-Forwarded-Proto": "https", "X-Forwarded-Host": "evil.example"},
)
print(json.dumps(parse_qs(urlsplit(response.location).query)["redirect_uri"][0]))
"""


def test_google_redirect_uri_is_https_on_the_requested_host(tmp_path):
    env = {k: v for k, v in os.environ.items() if k not in {"DATABASE_URL", "TEST_DATABASE_URL", "APP_ENV"}}
    env.update(
        APP_ENV="production",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'prod.db').as_posix()}",
        GCS_BUCKET_NAME="example-bucket",
        POSTHOG_API_KEY="",
        SECRET_KEY="test-secret-key",
        GOOGLE_CLIENT_ID="test-client-id",
        GOOGLE_CLIENT_SECRET="test-client-secret",
    )
    result = subprocess.run(
        [sys.executable, "-c", _PROBE], check=False, cwd=ROOT, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )
    assert result.returncode == 0, result.stderr[-4000:]
    # https, and the Host header's name: X-Forwarded-Host is a client's to forge, so it is ignored.
    assert json.loads(result.stdout.strip().splitlines()[-1]) == "https://app.example/authorize"
