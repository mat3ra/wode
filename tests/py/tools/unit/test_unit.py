import pytest
from mat3ra.standata.workflows import WorkflowStandata
from mat3ra.wode import Workflow
from mat3ra.wode.tools.unit import patch_unit_input_by_name, set_execution_unit_input

PYTHON_SCRIPT_WORKFLOW = "python_script.json"
PYTHON_UNIT_NAME = "python"


def _unit():
    return {
        "name": "custom_script",
        "input": [
            {"template": {"name": "script.py", "content": "original"}},
            {"template": {"name": "requirements.txt", "content": ""}},
        ],
    }


def test_replaces_the_named_input_and_marks_it_manually_changed():
    """isManuallyChanged is what stops the platform re-rendering the runner's placeholders."""
    unit = _unit()
    set_execution_unit_input(unit, "requirements.txt", "numpy<2\n")

    changed = unit["input"][1]
    assert changed["template"]["content"] == "numpy<2\n"
    assert changed["rendered"] == "numpy<2\n"
    assert changed["isManuallyChanged"] is True
    assert unit["input"][0]["template"]["content"] == "original", "other inputs are untouched"


def test_matches_by_name_not_position():
    """A flavor may list its inputs in any order; position would write into the wrong file."""
    unit = _unit()
    unit["input"].reverse()
    set_execution_unit_input(unit, "script.py", "print(1)")

    by_name = {item["template"]["name"]: item for item in unit["input"]}
    assert by_name["script.py"]["rendered"] == "print(1)"
    assert "rendered" not in by_name["requirements.txt"]


def test_unknown_input_name_is_an_error_naming_what_is_available():
    with pytest.raises(KeyError, match="requirements.txt"):
        set_execution_unit_input(_unit(), "nope.txt", "x")


@pytest.mark.parametrize(
    ("input_name", "expected_patched_input_names"),
    [(None, ["script.py", "requirements.txt"]), ("requirements.txt", ["requirements.txt"])],
)
def test_patch_unit_input_by_name(input_name, expected_patched_input_names):
    config = WorkflowStandata.filter_by_application("python").get_by_name_first_match(PYTHON_SCRIPT_WORKFLOW)
    workflow = patch_unit_input_by_name(
        Workflow.create(config), [PYTHON_UNIT_NAME], lambda content: content + "# patched\n", input_name
    )
    unit = workflow.subworkflows[0].get_unit_by_name(name=PYTHON_UNIT_NAME)
    patched_input_names = [
        input_item.template.name for input_item in unit.input if input_item.template.content.endswith("# patched\n")
    ]
    assert patched_input_names == expected_patched_input_names
