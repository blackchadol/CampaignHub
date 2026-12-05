"""Run offline tests, or PostgreSQL integration tests with explicit TEST_PG_* variables."""
import os
from pathlib import Path
import subprocess
import sys
import uuid

root = Path(__file__).resolve().parents[1]
environment = os.environ.copy()
if environment.get('TEST_PG_USER') and not environment.get('TEST_PG_DATABASE'):
    environment['TEST_PG_DATABASE'] = 'campaignhub_test_' + uuid.uuid4().hex
raise SystemExit(subprocess.call([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                                 cwd=root, env=environment))
