"""The OpenTelemetry names `helpers/analytics/_logging.py` imports exist in the installed packages.

The suite swaps every `opentelemetry` module for a fake (tests/support/app.py), so a rename in a
dependency bump is invisible to it and only shows at startup. This imports against the real ones.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]

REAL_IMPORTS = """
from opentelemetry import logs
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
"""


def test_the_logging_setup_imports_resolve_against_the_real_packages():
    result = subprocess.run(
        [sys.executable, "-I", "-c", REAL_IMPORTS],
        cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
    )
    assert result.returncode == 0, result.stderr
