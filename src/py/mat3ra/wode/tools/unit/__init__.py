from typing import Callable, List, Optional

from ...workflows import Workflow


def set_execution_unit_input(unit: dict, template_name: str, content: str) -> None:
    """
    Replaces one input file of an execution unit with fixed content.

    `isManuallyChanged` stops the platform re-rendering the file at job creation, which is what
    lets the runner keep its `{{ ... }}` placeholders for the compute node to resolve, and keeps a
    user's requirements verbatim. Inputs are matched by template name rather than position, so
    adding a file to the flavor cannot silently write content into the wrong one.

    Args:
        unit (dict): Execution unit config from a workflow.
        template_name (str): Name of the input file to replace, e.g. "script.py".
        content (str): Content to write.

    Raises:
        KeyError: If the unit has no input with that template name.
    """
    for unit_input in unit["input"]:
        if unit_input["template"]["name"] == template_name:
            unit_input["template"]["content"] = content
            unit_input["rendered"] = content
            unit_input["isManuallyChanged"] = True
            return
    available = [unit_input["template"]["name"] for unit_input in unit["input"]]
    raise KeyError(f"No input named '{template_name}' in unit '{unit.get('name')}'. Available: {available}")


def patch_unit_input_by_name(
    workflow: Workflow,
    unit_names: List[str],
    patch: Callable[[str], str],
    input_name: Optional[str] = None,
) -> Workflow:
    """
    Replaces the input templates of the units named in `unit_names`, across subworkflows, with `patch` of their content.

    Args:
        workflow: Workflow with subworkflows.
        unit_names: List of unit names to patch.
        patch: Takes a template's content and returns the new content.
        input_name: Optional input file name filter.
    """
    for subworkflow in workflow.subworkflows:
        for unit_name in unit_names:
            if not (unit := subworkflow.get_unit_by_name(name=unit_name)):
                continue
            for input_item in getattr(unit, "input", []):
                template = input_item.template
                if input_name not in (None, template.name):
                    continue
                template.set_content(patch(template.content))
            subworkflow.set_unit(unit)
    return workflow
