"""pytest-bdd binding for scenario orchestrator catalog scenario."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenario, then, when

from uci_common.scenario import catalog_entry, list_scenarios

ROOT = Path(__file__).resolve().parents[2]
FEATURE = ROOT / "features" / "scenario-orchestrator.feature"

READY = (
    "doolittle_raid_1942",
    "dday_neptune_1944",
    "linebacker_1972",
    "gulf_war_1991",
)
PLANNED = (
    "afghanistan_withdrawal_2021",
    "venezuela_maduro_extraction",
    "midnight_hammer",
)


@pytest.fixture
def scenario_list():
    return {"all": None, "ready": None}


@given(parsers.parse("the scenario catalog at {path}"))
def catalog_at_path(path: str, scenario_list):
    catalog_path = ROOT / path
    assert catalog_path.is_file(), f"missing catalog: {catalog_path}"
    scenario_list["catalog"] = catalog_path


@when("an operator lists scenarios")
def operator_lists(scenario_list):
    scenario_list["all"] = list_scenarios()
    scenario_list["ready"] = [
        r for r in scenario_list["all"] if r.get("status") == "ready"
    ]


@then(
    parsers.parse(
        "doolittle_raid_1942, dday_neptune_1944, linebacker_1972, "
        "and gulf_war_1991 are ready"
    )
)
def four_campaigns_ready(scenario_list):
    ready_ids = {r["id"] for r in scenario_list["ready"]}
    for sid in READY:
        assert sid in ready_ids, sid
        entry = catalog_entry(sid)
        assert entry is not None
        assert entry.get("status") == "ready"


@then(
    parsers.parse(
        "planned follow-ons include afghanistan_withdrawal_2021, "
        "venezuela_maduro_extraction, and midnight_hammer"
    )
)
def planned_followons(scenario_list):
    planned = {r["id"] for r in scenario_list["all"] if r.get("status") == "planned"}
    for sid in PLANNED:
        assert sid in planned, sid


@scenario(str(FEATURE), "Catalog exposes the four ready campaigns")
def test_catalog_exposes_four_ready_campaigns():
    """Gherkin: multi-scenario catalog lists ready campaigns and planned follow-ons."""