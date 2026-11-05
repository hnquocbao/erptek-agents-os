import json, os, shutil, subprocess, sys, urllib.request, urllib.error
from pathlib import Path
import pytest

SPIKE = Path(__file__).resolve().parents[1]
HERMES_HOME = Path(os.environ.get("HERMES_HOME", "/home/user/src/hermes-home"))
HERMES_VENV = Path(os.environ.get("HERMES_VENV", "/home/user/src/hermes-venv"))
HERMES = HERMES_VENV / "bin" / "hermes"
STUB_URL = os.environ.get("STUB_URL", "http://127.0.0.1:8700")
API_URL = os.environ.get("HERMES_API_URL", "http://127.0.0.1:8642")
STAFF, SALES = "erptek-staff-brain", "erptek-sales"


def env_file(profile):
    out = {}
    p = HERMES_HOME / "profiles" / profile / ".env"
    if not p.exists():
        pytest.skip(f"profile {profile} not set up (run setup_profiles.sh)")
    for line in p.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def http(method, url, body=None, headers=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except (urllib.error.URLError, ConnectionError) as e:
        pytest.skip(f"service not reachable at {url}: {e}")


def hermes_oneshot(profile, query, timeout=180):
    """Run `hermes -p <profile> chat --oneshot` in a scrubbed env (only PATH/HOME/HERMES_HOME)."""
    if not HERMES.exists():
        pytest.skip("hermes venv not installed")
    env = {"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/root"), "HERMES_HOME": str(HERMES_HOME)}
    r = subprocess.run([str(HERMES), "-p", profile, "chat", "-Q", "--oneshot", "-q", query],
                       capture_output=True, text=True, timeout=timeout, env=env, cwd="/tmp")
    return r.stdout + r.stderr
