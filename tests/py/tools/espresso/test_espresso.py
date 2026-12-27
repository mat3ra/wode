from typing import Any, Dict

import pytest
from mat3ra.made.material import Material
from mat3ra.standata.materials import Materials
from mat3ra.standata.workflows import WorkflowStandata
from mat3ra.wode import Workflow
from mat3ra.wode.tools.espresso import (
    apply_kgrid_to_unit_context_pw_scf,
    input_get_kgrid,
    job_get_kgrid,
    patch_workflow_espresso_input_by_unit_names,
)

FIXED_CELL_RELAXATION = "fixed_cell_relaxation.json"
TOTAL_ENERGY = "total_energy.json"
RELAX_UNIT_NAMES = ["pw_relax"]


def _relax_workflow():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(FIXED_CELL_RELAXATION)
    return Workflow.create(config)


def _scf_workflow():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(TOTAL_ENERGY)
    return Workflow.create(config)


def _pw_relax_content(workflow):
    return workflow.subworkflows[0].get_unit_by_name(name="pw_relax").input[0].template.content


@pytest.mark.parametrize(
    "parameters,present,absent,error",
    [
        (
            {"system": {"vdw_corr": "d3_grimme"}, "electrons": {"mixing_beta": 0.5, "diago_full_acc": True}},
            ["vdw_corr = 'd3_grimme'", "{{ input.IBRAV }}", "mixing_beta = 0.5", "diago_full_acc = .true."],
            ["mixing_beta = 0.3"],
            None,
        ),
        ({"FAKESECTION": {"x": 1}}, [], [], "Namelist '&FAKESECTION' not found."),
    ],
)
def test_patch_workflow_espresso_input_by_unit_names(parameters, present, absent, error):
    workflow = _relax_workflow()
    if error:
        with pytest.raises(ValueError, match=error):
            patch_workflow_espresso_input_by_unit_names(workflow, parameters, unit_names=RELAX_UNIT_NAMES)
        return
    patch_workflow_espresso_input_by_unit_names(workflow, parameters, unit_names=RELAX_UNIT_NAMES)
    content = _pw_relax_content(workflow)
    for text in present:
        assert text in content
    for text in absent:
        assert text not in content


# The pw_scf unit with a kgrid context, input not rendered yet, and as production job BLmZo5WZfFXKKTb2H stores a job
# created without a grid: no context, the platform's grid rendered into the input.
KGRID_CONTEXT: Dict[str, Any] = {
    "name": "kgrid",
    "isEdited": True,
    "data": {"dimensions": [4, 4, 4], "shifts": [0, 0, 0], "gridMetricType": "KPPRA", "gridMetricValue": 768},
    "extraData": {"materialHash": "041d30e32f91e2eeb14c74298dffd08b"},
}


RENDERED_INPUT = (
    "CELL_PARAMETERS angstrom\n   0.000000000    0.000000000    5.326038000\nK_POINTS automatic\n1 1 1 0 0 0 \n"
)
UNIT_WITH_KGRID_CONTEXT: Dict[str, Any] = {
    "name": "pw_scf",
    "context": [KGRID_CONTEXT],
    "input": [{"template": {"name": "pw_scf.in"}, "rendered": "", "isManuallyChanged": False}],
}
UNIT_WITH_RENDERED_INPUT: Dict[str, Any] = {
    "name": "pw_scf",
    "context": [],
    "input": [{"template": {"name": "pw_scf.in"}, "rendered": RENDERED_INPUT, "isManuallyChanged": False}],
}


@pytest.mark.parametrize(
    ("unit", "expected_kgrid"),
    [(UNIT_WITH_KGRID_CONTEXT, [4, 4, 4]), (UNIT_WITH_RENDERED_INPUT, [1, 1, 1])],
)
def test_job_get_kgrid(unit, expected_kgrid):
    assert job_get_kgrid({"workflow": {"subworkflows": [{"units": [unit]}]}}) == expected_kgrid


@pytest.mark.parametrize(
    ("rendered_input", "expected_kgrid"),
    [(RENDERED_INPUT, [1, 1, 1]), ("K_POINTS automatic\n4 4 1 0 0 0\n", [4, 4, 1]), ("K_POINTS gamma\n", None)],
)
def test_input_get_kgrid(rendered_input, expected_kgrid):
    assert input_get_kgrid(rendered_input) == expected_kgrid


@pytest.mark.parametrize(("kgrid", "expected_dimensions"), [([4, 4, 1], [4, 4, 1]), (None, None)])
def test_apply_kgrid_to_unit_context_pw_scf(kgrid, expected_dimensions):
    material = Material.create(Materials.get_by_name_first_match("Graphene"))
    workflow = apply_kgrid_to_unit_context_pw_scf(_scf_workflow(), kgrid, material=material)
    unit = workflow.subworkflows[0].get_unit_by_name(name="pw_scf")
    dimensions = [item["data"]["dimensions"] for item in unit.context if item.get("name") == "kgrid"]
    assert dimensions == ([expected_dimensions] if expected_dimensions else [])
