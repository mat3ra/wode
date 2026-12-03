from typing import Any, Callable, Dict, List, Optional

from mat3ra.made.material import Material
from mat3ra.prode import PropertyName

from ...context.providers import PlanewaveCutoffsContextProvider, PointsGridDataProvider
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


def add_context_to_unit_by_name(
    workflow: Workflow, context: Dict[str, Any], unit_name: str, first_only: bool = False
) -> Workflow:
    """
    Adds a context item to the units named `unit_name`, replacing the unit's item of the same name.

    Args:
        workflow: Workflow with subworkflows.
        context: Context item, e.g. the `get_context_item_data()` of a context provider.
        unit_name: Name of the unit to add the context to.
        first_only: If True, only the first subworkflow with such a unit is changed.
    """
    for subworkflow in workflow.subworkflows:
        if not (unit := subworkflow.get_unit_by_name(name=unit_name)):
            continue
        unit.add_context(context)
        subworkflow.set_unit(unit)
        if first_only:
            break
    return workflow


def apply_kgrid_to_unit_context_by_name(
    workflow: Workflow,
    kgrid: Optional[List[int]],
    unit_name: str,
    *,
    material: Optional[Material] = None,
    first_only: bool = False,
) -> Workflow:
    """
    Adds an edited k-grid context to the units named `unit_name`.

    Args:
        workflow: Workflow with subworkflows.
        kgrid: K-grid dimensions, e.g. [4, 4, 1]. If None, the workflow is returned unchanged.
        unit_name: Name of the unit to add the k-grid context to.
        material: Material the grid applies to. KPPRA is per reciprocal atom and the reciprocal
            vector ratios come from the lattice, so both are derived from it.
        first_only: If True, only the first subworkflow with such a unit is changed.
    """
    if kgrid is None:
        return workflow
    context = PointsGridDataProvider(material=material, dimensions=kgrid, isEdited=True).get_context_item_data()
    return add_context_to_unit_by_name(workflow, context, unit_name, first_only)


def apply_planewave_cutoffs_to_unit_context_by_name(
    workflow: Workflow, wavefunction: float, density: float, unit_name: str
) -> Workflow:
    """
    Adds an edited planewave cutoffs context to the units named `unit_name`.
    """
    context = PlanewaveCutoffsContextProvider(
        wavefunction=wavefunction, density=density, isEdited=True
    ).get_context_item_data()
    return add_context_to_unit_by_name(workflow, context, unit_name)


def get_kgrid_query(kgrid: Optional[List[int]], unit_name: str) -> Dict[str, Any]:
    """
    `jobs.list` condition for jobs whose `unit_name` unit ran on `kgrid` (empty when `kgrid` is None), matched where
    `apply_kgrid_to_unit_context_by_name` sets it:
    `workflow.subworkflows[].units[name].context[name="kgrid"].data.dimensions`.
    A job created without an explicit k-grid has no such context and never matches.
    """
    if kgrid is None:
        return {}
    kgrid_context = {"$elemMatch": {"name": "kgrid", "data.dimensions": list(kgrid)}}
    return {"workflow.subworkflows.units": {"$elemMatch": {"name": unit_name, "context": kgrid_context}}}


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
