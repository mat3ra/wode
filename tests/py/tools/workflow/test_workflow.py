from typing import Any, Dict

import pytest
from mat3ra.made.material import Material
from mat3ra.standata.materials import Materials
from mat3ra.standata.workflows import WorkflowStandata
from mat3ra.wode import Workflow
from mat3ra.wode.tools.unit import UnitNotFoundError
from mat3ra.wode.tools.workflow import (
    add_context_to_unit_by_name,
    apply_kgrid_to_unit_context_by_name,
    apply_planewave_cutoffs_to_unit_context_by_name,
    build_job_query_by_kgrid_and_unit_name,
    patch_unit_input_by_names,
    set_assignment_unit_value_by_name,
)

FIXED_CELL_RELAXATION = "fixed_cell_relaxation.json"
PYTHON_SCRIPT_WORKFLOW = "python_script.json"
PYTHON_UNIT_NAME = "python"
SURFACE_ENERGY_WORKFLOW = "surface_energy.json"
VALENCE_BAND_OFFSET_WORKFLOW = "valence_band_offset.json"
VASP_TOTAL_ENERGY_WORKFLOW = "total_energy.json"
VASP_UNIT_NAME = "vasp"
AVERAGE_ESP_UNIT_NAME = "average ESP"
KGRID = [4, 4, 1]
MATERIAL_NAME = "Graphene"
CONTEXT_ITEM: Dict[str, Any] = {"name": "example", "data": {"value": 1}}


def _relax_workflow():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(FIXED_CELL_RELAXATION)
    return Workflow.create(config)


def _vasp_workflow():
    config = WorkflowStandata.filter_by_application("vasp").get_by_name_first_match(VASP_TOTAL_ENERGY_WORKFLOW)
    return Workflow.create(config)


def _vasp_unit(workflow):
    return workflow.subworkflows[0].get_unit_by_name(name=VASP_UNIT_NAME)


def _context_item(unit, name):
    return next(item for item in unit.context if item.get("name") == name)


def test_set_assignment_unit_value_by_name_sets_every_unit_of_that_name():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(SURFACE_ENERGY_WORKFLOW)
    workflow = set_assignment_unit_value_by_name(Workflow.create(config), "assign-bulk-id", "'bulk-1'")
    units = [
        subworkflow.get_unit_by_name(name="assign-bulk-id")
        for subworkflow in workflow.subworkflows
        if subworkflow.get_unit_by_name(name="assign-bulk-id")
    ]
    assert units
    assert all(unit.value == "'bulk-1'" for unit in units)


def test_set_assignment_unit_value_by_name_raises_for_an_unknown_unit():
    with pytest.raises(ValueError, match="no 'assign-nothing' unit"):
        set_assignment_unit_value_by_name(_relax_workflow(), "assign-nothing", "1")


# The valence band offset workflow has an "average ESP" unit in three of its subworkflows.
@pytest.mark.parametrize(("first_only", "expected_number_of_units"), [(True, 1), (False, 3)])
def test_add_context_to_unit_by_name(first_only, expected_number_of_units):
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(VALENCE_BAND_OFFSET_WORKFLOW)
    workflow = add_context_to_unit_by_name(Workflow.create(config), CONTEXT_ITEM, AVERAGE_ESP_UNIT_NAME, first_only)
    units = [subworkflow.get_unit_by_name(name=AVERAGE_ESP_UNIT_NAME) for subworkflow in workflow.subworkflows]
    units_with_context = [unit for unit in units if unit and CONTEXT_ITEM in unit.context]
    assert len(units_with_context) == expected_number_of_units


def test_apply_kgrid_to_unit_context_by_name():
    material = Material.create(Materials.get_by_name_first_match(MATERIAL_NAME))
    workflow = apply_kgrid_to_unit_context_by_name(_vasp_workflow(), KGRID, VASP_UNIT_NAME, material=material)
    kgrid_item = _context_item(_vasp_unit(workflow), "kgrid")
    assert kgrid_item["data"]["dimensions"] == KGRID
    # KPPRA is per reciprocal atom, and the ratios come from the lattice -- both via `material`.
    assert kgrid_item["data"]["gridMetricValue"] == 4 * 4 * 1 * material.basis.number_of_atoms
    assert kgrid_item["data"]["reciprocalVectorRatios"] == [1.0, 1.0, 0.107]


@pytest.mark.parametrize("wavefunction,density", [(40, 200), (60, 480)])
def test_apply_planewave_cutoffs_to_unit_context_by_name(wavefunction, density):
    workflow = apply_planewave_cutoffs_to_unit_context_by_name(_vasp_workflow(), wavefunction, density, VASP_UNIT_NAME)
    cutoffs_item = _context_item(_vasp_unit(workflow), "cutoffs")
    assert cutoffs_item["data"]["wavefunction"] == float(wavefunction)
    assert cutoffs_item["data"]["density"] == float(density)


VASP_KGRID_QUERY: Dict[str, Any] = {
    "workflow.subworkflows.units": {
        "$elemMatch": {"name": "vasp", "context": {"$elemMatch": {"name": "kgrid", "data.dimensions": [4, 4, 4]}}}
    }
}


@pytest.mark.parametrize(("kgrid", "expected_query"), [(None, {}), ([4, 4, 4], VASP_KGRID_QUERY)])
def test_build_job_query_by_kgrid_and_unit_name(kgrid, expected_query):
    assert build_job_query_by_kgrid_and_unit_name(kgrid, VASP_UNIT_NAME) == expected_query


@pytest.mark.parametrize(
    ("input_name", "expected_patched_input_names"),
    [(None, ["script.py", "requirements.txt"]), ("requirements.txt", ["requirements.txt"])],
)
def test_patch_unit_input_by_names(input_name, expected_patched_input_names):
    config = WorkflowStandata.filter_by_application("python").get_by_name_first_match(PYTHON_SCRIPT_WORKFLOW)
    workflow = patch_unit_input_by_names(
        Workflow.create(config), [PYTHON_UNIT_NAME], lambda content: content + "# patched\n", input_name
    )
    unit = workflow.subworkflows[0].get_unit_by_name(name=PYTHON_UNIT_NAME)
    patched_input_names = [
        input_item.template.name for input_item in unit.input if input_item.template.content.endswith("# patched\n")
    ]
    assert patched_input_names == expected_patched_input_names


def test_patch_unit_input_by_names_raises_for_a_name_no_subworkflow_has():
    config = WorkflowStandata.filter_by_application("python").get_by_name_first_match(PYTHON_SCRIPT_WORKFLOW)
    with pytest.raises(UnitNotFoundError, match="no unit named"):
        patch_unit_input_by_names(Workflow.create(config), ["pyton"], lambda content: content + "# patched\n")


def test_patch_unit_input_by_names_patches_the_name_the_workflow_has():
    config = WorkflowStandata.filter_by_application("python").get_by_name_first_match(PYTHON_SCRIPT_WORKFLOW)
    workflow = patch_unit_input_by_names(
        Workflow.create(config), ["pyton", PYTHON_UNIT_NAME], lambda content: content + "# patched\n"
    )
    unit = workflow.subworkflows[0].get_unit_by_name(name=PYTHON_UNIT_NAME)
    assert all(input_item.template.content.endswith("# patched\n") for input_item in unit.input)
