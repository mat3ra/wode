from typing import Optional

from mat3ra.prode import PropertyName

from ...workflows import Workflow


def set_assignment_value(workflow: Workflow, unit_name: str, value: str) -> Workflow:
    """
    Sets the value of the assignment units named `unit_name` in every subworkflow that has one.

    Args:
        workflow: Workflow with subworkflows.
        unit_name: Name of the assignment unit, e.g. "assign-charge".
        value: The unit's new value, as the Python expression the workflow evaluates, e.g. "-1".

    Raises:
        ValueError: If no subworkflow has a unit of that name.
    """
    subworkflows = [
        subworkflow for subworkflow in workflow.subworkflows if subworkflow.get_unit_by_name(name=unit_name)
    ]
    if not subworkflows:
        raise ValueError(f"The workflow has no '{unit_name}' unit.")
    for subworkflow in subworkflows:
        unit = subworkflow.get_unit_by_name(name=unit_name)
        unit.value = value
        subworkflow.set_unit(unit)
    return workflow


def get_fermi_energy_flowchart_id(job: dict) -> Optional[str]:
    """
    Find the flowchart ID of the last unit that declares fermi_energy in its results.
    Mirrors calculateFermiEnergy logic in the web app.
    """
    for subworkflow in job.get("workflow", {}).get("subworkflows", []):
        units_with_fermi_energy = [
            unit
            for unit in subworkflow.get("units", [])
            if any(r.get("name") == PropertyName.scalar.fermi_energy.value for r in unit.get("results", []))
        ]
        if not units_with_fermi_energy:
            continue
        return units_with_fermi_energy[-1].get("flowchartId")
    return None
