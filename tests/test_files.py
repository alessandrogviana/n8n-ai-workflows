"""The exported workflows must be safe to publish and complete."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FILES = sorted((ROOT / "workflows").glob("*.json"))
FLOWS = {file.name: json.loads(file.read_text("utf-8")) for file in FILES}


def test_all_workflows_are_there():
    assert len(FLOWS) == 4


@pytest.mark.parametrize("name", FLOWS)
def test_no_credentials_or_personal_data(name):
    text = json.dumps(FLOWS[name])
    for key in ("credentials", "pinData", "instanceId", "shared", "staticData"):
        assert f'"{key}"' not in text
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", text), "e-mail address"
    # The only address allowed is the simulated API of this repository.
    assert set(re.findall(r"https?://([^/\s\"']+)", text)) <= {"store-api:8000"}


@pytest.mark.parametrize("name", FLOWS)
def test_failures_always_reach_the_alert(name):
    alert = FLOWS["3-error-alert.json"]["id"]
    if FLOWS[name]["id"] != alert:
        assert FLOWS[name]["settings"]["errorWorkflow"] == alert


def test_the_import_script_turns_on_every_workflow():
    script = (ROOT / "import.sh").read_text("utf-8")
    assert all(flow["id"] in script for flow in FLOWS.values())
