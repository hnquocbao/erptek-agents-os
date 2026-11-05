"""Secret isolation between erptek-staff-brain and erptek-sales.

File-level checks run anywhere the profiles exist; `live` ones run real Hermes turns
(stub model drives the `terminal` tool to print env vars).
"""
import re
import pytest
from conftest import HERMES_HOME, STAFF, SALES, env_file, hermes_oneshot


def test_each_profile_has_distinct_own_secret_and_files():
    a, b = env_file(STAFF), env_file(SALES)
    assert a["ERPTEK_PROFILE_SECRET"] != b["ERPTEK_PROFILE_SECRET"]
    for p in (STAFF, SALES):
        d = HERMES_HOME / "profiles" / p
        assert (d / "config.yaml").exists() and (d / "SOUL.md").exists() and (d / ".env").exists()
        assert oct((d / ".env").stat().st_mode & 0o777) == "0o600"


def test_secrets_do_not_leak_into_other_profile_files():
    a, b = env_file(STAFF), env_file(SALES)
    for p, other in ((SALES, a), (STAFF, b)):
        for f in ("config.yaml", "SOUL.md"):
            txt = (HERMES_HOME / "profiles" / p / f).read_text()
            for k, v in other.items():
                if k not in ("ERPTEK_PROFILE_SECRET", "API_SERVER_KEY"):
                    continue
                assert v not in txt
    assert a["API_SERVER_KEY"] != b["API_SERVER_KEY"] and a["API_SERVER_PORT"] != b["API_SERVER_PORT"]
    assert "STAFF_BRAIN_ONLY_TOKEN" in a and "STAFF_BRAIN_ONLY_TOKEN" not in b
    assert "SALES_ONLY_TOKEN" in b and "SALES_ONLY_TOKEN" not in a


@pytest.mark.live
def test_agent_tools_see_own_secret_only():
    a, b = env_file(STAFF), env_file(SALES)
    out = hermes_oneshot(SALES, "PROBE_ENV ERPTEK_PROFILE_SECRET")
    assert b["ERPTEK_PROFILE_SECRET"] in out                  # positive control
    assert a["ERPTEK_PROFILE_SECRET"] not in out
    out = hermes_oneshot(SALES, "PROBE_ENV SALES_ONLY_TOKEN")
    assert b["SALES_ONLY_TOKEN"] in out                        # own var visible
    out = hermes_oneshot(SALES, "PROBE_ENV STAFF_BRAIN_ONLY_TOKEN")
    assert "NOT_SET_STAFF_BRAIN_ONLY_TOKEN" in out and a["STAFF_BRAIN_ONLY_TOKEN"] not in out


@pytest.mark.live
def test_known_limitation_same_host_file_read_is_not_blocked():
    """DOCUMENTS A LIMIT, not a goal: on one host/uid the agent's terminal can read the other
    profile's .env (plain `cat` is output-redacted, base64 is not). Fix = container/uid per profile."""
    import base64
    a = env_file(STAFF)
    out = hermes_oneshot(SALES, f"PROBE_CMD base64 -w0 {HERMES_HOME}/profiles/{STAFF}/.env")
    m = re.search(r'"output": "([A-Za-z0-9+/=]+)"', out)
    assert m, out
    assert a["ERPTEK_PROFILE_SECRET"] in base64.b64decode(m.group(1)).decode()
