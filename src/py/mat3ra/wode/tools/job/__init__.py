from typing import Any, Dict, Optional


def job_get_unit_by_name(job: Dict[str, Any], unit_name: str) -> Dict[str, Any]:
    """
    The first unit named `unit_name` in the job's workflow.
    """
    units = [unit for subworkflow in job["workflow"]["subworkflows"] for unit in subworkflow["units"]]
    return next(unit for unit in units if unit["name"] == unit_name)


def job_get_context_item_from_unit_by_name(
    job: Dict[str, Any], context_item_name: str, unit_name: str
) -> Optional[Dict[str, Any]]:
    """
    The context item named `context_item_name` of the job's `unit_name` unit; None when the unit has none.
    """
    context = job_get_unit_by_name(job, unit_name)["context"]
    return next((item for item in context if item["name"] == context_item_name), None)
