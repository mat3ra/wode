import pytest
from mat3ra.standata.workflows import WorkflowStandata
from mat3ra.wode import Workflow
from mat3ra.wode.tools.workflow import set_assignment_value

FIXED_CELL_RELAXATION = "fixed_cell_relaxation.json"
SURFACE_ENERGY_WORKFLOW = "surface_energy.json"


def _relax_workflow():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(FIXED_CELL_RELAXATION)
    return Workflow.create(config)


def test_set_assignment_value_sets_every_unit_of_that_name():
    config = WorkflowStandata.filter_by_application("espresso").get_by_name_first_match(SURFACE_ENERGY_WORKFLOW)
    workflow = set_assignment_value(Workflow.create(config), "assign-bulk-id", "'bulk-1'")
    units = [
        subworkflow.get_unit_by_name(name="assign-bulk-id")
        for subworkflow in workflow.subworkflows
        if subworkflow.get_unit_by_name(name="assign-bulk-id")
    ]
    assert units
    assert all(unit.value == "'bulk-1'" for unit in units)


def test_set_assignment_value_raises_for_an_unknown_unit():
    with pytest.raises(ValueError, match="no 'assign-nothing' unit"):
        set_assignment_value(_relax_workflow(), "assign-nothing", "1")
