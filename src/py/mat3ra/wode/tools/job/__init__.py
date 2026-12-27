from typing import Any, Dict, Optional

from mat3ra.prode import PropertyName

from ..unit import UnitNotFoundError


def job_get_unit_by_name(job: Dict[str, Any], unit_name: str) -> Dict[str, Any]:
    """
    The first unit named `unit_name` in the job's workflow.

    Raises:
        UnitNotFoundError: If the job's workflow has no unit of that name.
    """
    units = [unit for subworkflow in job["workflow"]["subworkflows"] for unit in subworkflow["units"]]
    unit = next((unit for unit in units if unit["name"] == unit_name), None)
    if unit is None:
        available = [unit["name"] for unit in units]
        raise UnitNotFoundError(f"No unit named '{unit_name}' in job '{job['_id']}'. Available: {available}")
    return unit


def job_get_context_item_from_unit_by_name(
    job: Dict[str, Any], context_item_name: str, unit_name: str
) -> Optional[Dict[str, Any]]:
    """
    The context item named `context_item_name` of the job's `unit_name` unit; None when the unit has none.

    Raises:
        UnitNotFoundError: If the job's workflow has no unit of that name.
    """
    context = job_get_unit_by_name(job, unit_name)["context"]
    return next((item for item in context if item["name"] == context_item_name), None)


def job_get_fermi_energy_flowchart_id(job: Dict[str, Any]) -> Optional[str]:
    """
    Flowchart ID of the last unit that declares fermi_energy in its results, in the first subworkflow of the job that
    has such a unit; None when no unit declares it. Mirrors calculateFermiEnergy logic in the web app.
    """
    for subworkflow in job["workflow"]["subworkflows"]:
        units_with_fermi_energy = [
            unit
            for unit in subworkflow.get("units", [])
            if any(r.get("name") == PropertyName.scalar.fermi_energy.value for r in unit.get("results", []))
        ]
        if not units_with_fermi_energy:
            continue
        return units_with_fermi_energy[-1].get("flowchartId")
    return None
