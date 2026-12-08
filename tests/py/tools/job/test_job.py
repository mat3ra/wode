from typing import Any, Dict

import pytest
from mat3ra.prode import PropertyName
from mat3ra.wode.tools.job import (
    job_get_context_item_from_unit_by_name,
    job_get_fermi_energy_flowchart_id,
    job_get_unit_by_name,
)
from mat3ra.wode.tools.unit import UnitNotFoundError

VASP_UNIT_NAME = "vasp"
KGRID_CONTEXT: Dict[str, Any] = {"name": "kgrid", "isEdited": True, "data": {"dimensions": [4, 4, 4]}}
FERMI_ENERGY_RESULT = {"name": PropertyName.scalar.fermi_energy.value}
TOTAL_ENERGY_RESULT = {"name": PropertyName.scalar.total_energy.value}


def _job_with_units(units, *further_subworkflows_units):
    subworkflows = [{"units": subworkflow_units} for subworkflow_units in (units, *further_subworkflows_units)]
    return {"_id": "job-id", "workflow": {"subworkflows": subworkflows}}


@pytest.mark.parametrize(
    ("units", "expected_unit_index"),
    [
        ([{"name": "first"}, {"name": VASP_UNIT_NAME}], 1),
        ([{"name": VASP_UNIT_NAME, "id": 0}, {"name": VASP_UNIT_NAME, "id": 1}], 0),
    ],
)
def test_job_get_unit_by_name(units, expected_unit_index):
    assert job_get_unit_by_name(_job_with_units(units), VASP_UNIT_NAME) is units[expected_unit_index]


def test_job_get_unit_by_name_searches_every_subworkflow_in_order():
    units = [[{"name": "first"}], [{"name": VASP_UNIT_NAME, "id": 0}], [{"name": VASP_UNIT_NAME, "id": 1}]]
    assert job_get_unit_by_name(_job_with_units(*units), VASP_UNIT_NAME) is units[1][0]


def test_job_get_unit_by_name_raises_for_a_missing_unit():
    with pytest.raises(UnitNotFoundError, match=r"No unit named 'vasp' in job 'job-id'. Available: \['first'\]"):
        job_get_unit_by_name(_job_with_units([{"name": "first"}]), VASP_UNIT_NAME)


@pytest.mark.parametrize(("context", "expected_context_item"), [([KGRID_CONTEXT], KGRID_CONTEXT), ([], None)])
def test_job_get_context_item_from_unit_by_name(context, expected_context_item):
    job = _job_with_units([{"name": VASP_UNIT_NAME, "context": context}])
    assert job_get_context_item_from_unit_by_name(job, "kgrid", VASP_UNIT_NAME) == expected_context_item


@pytest.mark.parametrize(
    ("units", "expected_flowchart_id"),
    [
        (
            [
                {"flowchartId": "a", "results": [FERMI_ENERGY_RESULT]},
                {"flowchartId": "b", "results": [FERMI_ENERGY_RESULT]},
            ],
            "b",
        ),
        (
            [
                {"flowchartId": "a", "results": [FERMI_ENERGY_RESULT]},
                {"flowchartId": "b", "results": [TOTAL_ENERGY_RESULT]},
            ],
            "a",
        ),
        ([{"flowchartId": "a", "results": [TOTAL_ENERGY_RESULT]}], None),
    ],
)
def test_job_get_fermi_energy_flowchart_id(units, expected_flowchart_id):
    assert job_get_fermi_energy_flowchart_id(_job_with_units(units)) == expected_flowchart_id


@pytest.mark.parametrize(
    ("subworkflows_units", "expected_flowchart_id"),
    [
        (
            [
                [{"flowchartId": "a", "results": [TOTAL_ENERGY_RESULT]}],
                [{"flowchartId": "b", "results": [FERMI_ENERGY_RESULT]}],
            ],
            "b",
        ),
        (
            [
                [{"flowchartId": "a", "results": [FERMI_ENERGY_RESULT]}],
                [{"flowchartId": "b", "results": [FERMI_ENERGY_RESULT]}],
            ],
            "a",
        ),
    ],
)
def test_job_get_fermi_energy_flowchart_id_uses_the_first_subworkflow_that_has_such_a_unit(
    subworkflows_units, expected_flowchart_id
):
    assert job_get_fermi_energy_flowchart_id(_job_with_units(*subworkflows_units)) == expected_flowchart_id
