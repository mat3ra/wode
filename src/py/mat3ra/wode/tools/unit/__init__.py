class UnitNotFoundError(LookupError):
    """A job's workflow has no unit of the requested name."""


def set_unit_input_content_by_name(unit: dict, input_name: str, content: str) -> None:
    """
    Replaces one input file of an execution unit with fixed content.

    `isManuallyChanged` stops the platform re-rendering the file at job creation, which is what
    lets the runner keep its `{{ ... }}` placeholders for the compute node to resolve, and keeps a
    user's requirements verbatim. Inputs are matched by input name rather than position, so
    adding a file to the flavor cannot silently write content into the wrong one.

    Args:
        unit (dict): Execution unit config from a workflow.
        input_name (str): Name of the input file to replace, e.g. "script.py".
        content (str): Content to write.

    Raises:
        KeyError: If the unit has no input with that name.
    """
    for unit_input in unit["input"]:
        if unit_input["template"]["name"] == input_name:
            unit_input["template"]["content"] = content
            unit_input["rendered"] = content
            unit_input["isManuallyChanged"] = True
            return
    available = [unit_input["template"]["name"] for unit_input in unit["input"]]
    raise KeyError(f"No input named '{input_name}' in unit '{unit.get('name')}'. Available: {available}")
