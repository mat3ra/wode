from typing import Any, Dict

import pytest
from mat3ra.made.material import Material
from mat3ra.standata.workflows import WorkflowStandata
from mat3ra.wode import Workflow
from mat3ra.wode.tools.espresso import (
    apply_planewave_cutoffs,
    apply_scf_kgrid,
    get_kgrid_of_job,
    get_kgrid_query,
    patch_workflow_qe_input,
)

FIXED_CELL_RELAXATION = "fixed_cell_relaxation.json"
RELAX_UNIT_NAMES = ["pw_relax"]
SURFACE_ENERGY_WORKFLOW = "surface_energy.json"
SCF_KGRID = [4, 4, 1]


def _relax_workflow():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(FIXED_CELL_RELAXATION)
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
def test_patch_workflow_qe_input(parameters, present, absent, error):
    workflow = _relax_workflow()
    if error:
        with pytest.raises(ValueError, match=error):
            patch_workflow_qe_input(workflow, parameters, unit_names=RELAX_UNIT_NAMES)
        return
    patch_workflow_qe_input(workflow, parameters, unit_names=RELAX_UNIT_NAMES)
    content = _pw_relax_content(workflow)
    for text in present:
        assert text in content
    for text in absent:
        assert text not in content


def _surface_workflow():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(SURFACE_ENERGY_WORKFLOW)
    return Workflow.create(config)


def _material_stub(number_of_atoms=2, reciprocal_vector_ratios=[1.0, 1.0, 0.5]):
    """A real `Material` whose orthorhombic lattice yields the requested ratios."""
    a, b, c = (2.0 / ratio for ratio in reciprocal_vector_ratios)
    return Material.create(
        {
            "name": "test",
            "lattice": {
                "a": a,
                "b": b,
                "c": c,
                "alpha": 90,
                "beta": 90,
                "gamma": 90,
                "type": "ORC",
                "units": {"length": "angstrom", "angle": "degree"},
            },
            "basis": {
                "elements": [{"id": i, "value": "Si"} for i in range(number_of_atoms)],
                "coordinates": [{"id": i, "value": [i * 0.1] * 3} for i in range(number_of_atoms)],
                "units": "crystal",
            },
        }
    )


def test_apply_scf_kgrid_updates_pw_scf_context():
    workflow = _surface_workflow()
    apply_scf_kgrid(workflow, scf_kgrid=SCF_KGRID, first_only=True, material=_material_stub())
    unit = next(
        subworkflow.get_unit_by_name(name="pw_scf")
        for subworkflow in workflow.subworkflows
        if subworkflow.get_unit_by_name(name="pw_scf")
    )
    kgrid_item = next(item for item in unit.context if item.get("name") == "kgrid")
    assert kgrid_item["data"]["dimensions"] == SCF_KGRID
    # KPPRA is per reciprocal atom, and the ratios come from the lattice -- both via `material`.
    assert kgrid_item["data"]["gridMetricValue"] == 4 * 4 * 1 * 2
    assert kgrid_item["data"]["reciprocalVectorRatios"] == [1.0, 1.0, 0.5]


@pytest.mark.parametrize("wavefunction,density", [(40, 200), (60, 480)])
def test_apply_planewave_cutoffs_updates_pw_relax_context(wavefunction, density):
    workflow = _relax_workflow()
    apply_planewave_cutoffs(workflow, wavefunction, density, unit_name="pw_relax")
    unit = workflow.subworkflows[0].get_unit_by_name(name="pw_relax")
    cutoffs_item = next(item for item in unit.context if item.get("name") == "cutoffs")
    assert cutoffs_item["data"]["wavefunction"] == float(wavefunction)
    assert cutoffs_item["data"]["density"] == float(density)


SCF_KGRID_QUERY: Dict[str, Any] = {
    "workflow.subworkflows.units": {
        "$elemMatch": {"name": "pw_scf", "context": {"$elemMatch": {"name": "kgrid", "data.dimensions": [4, 4, 4]}}}
    }
}
RELAX_KGRID_QUERY: Dict[str, Any] = {
    "workflow.subworkflows.units": {
        "$elemMatch": {"name": "pw_relax", "context": {"$elemMatch": {"name": "kgrid", "data.dimensions": [4, 4, 4]}}}
    }
}


@pytest.mark.parametrize(
    ("kgrid", "unit_name", "expected_query"),
    [(None, "pw_relax", {}), ([4, 4, 4], "pw_scf", SCF_KGRID_QUERY), ([4, 4, 4], "pw_relax", RELAX_KGRID_QUERY)],
)
def test_get_kgrid_query(kgrid, unit_name, expected_query):
    assert get_kgrid_query(kgrid, unit_name) == expected_query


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
def test_get_kgrid_of_job(unit, expected_kgrid):
    assert get_kgrid_of_job({"workflow": {"subworkflows": [{"units": [unit]}]}}) == expected_kgrid
