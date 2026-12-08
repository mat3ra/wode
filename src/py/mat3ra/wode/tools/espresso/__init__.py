import re
from functools import partial
from typing import Any, Dict, List, Optional

from mat3ra.made.material import Material

from ...workflows import Workflow
from ..job import job_get_context_item_from_unit_by_name, job_get_unit_by_name
from ..workflow import (
    apply_kgrid_to_unit_context_by_name,
    patch_unit_input_by_unit_names,
)
from .helpers import format_fortran_value

PW_SCF_UNIT_NAME = "pw_scf"
K_POINTS_AUTOMATIC_PATTERN = re.compile(r"K_POINTS automatic\s+(\d+)\s+(\d+)\s+(\d+)")


def patch_namelists(content: str, parameters: Dict[str, Dict[str, object]]) -> str:
    """
    Sets `parameters` {section: {key: value}} in the namelists of a pw.x input, adding the keys a namelist lacks.

    Raises:
        ValueError: If the input has no namelist of a section.
    """
    for section, updates in parameters.items():
        name = section.lstrip("&")
        match = re.search(rf"(?ims)(^&{re.escape(name)}\s*\n)(.*?)(^/\s*$)", content)
        if not match:
            raise ValueError(f"Namelist '&{name.upper()}' not found.")
        header, body, footer = match.groups()
        for key, value in updates.items():
            line = f"    {key} = {format_fortran_value(value)}"
            pattern = rf"(?im)^\s*{re.escape(key)}\s*=.*$"
            body = re.sub(pattern, line, body) if re.search(pattern, body) else f"{body.rstrip()}\n{line}\n"
        content = content[: match.start()] + header + body + footer + content[match.end() :]
    return content


def patch_workflow_espresso_input_by_unit_names(
    workflow: Workflow,
    parameters: Dict[str, Dict[str, object]],
    unit_names: List[str],
    input_name: Optional[str] = None,
) -> Workflow:
    """
    Patches the pw.x inputs of the units named in `unit_names` across workflow subworkflows, in place. Returns the
    same `workflow`. A name in `unit_names` that no subworkflow has is skipped without error, so a misspelled name
    leaves the workflow unpatched.

    Args:
        workflow: Workflow with subworkflows.
        parameters: Multi-section parameters {section: {key: val}}.
        unit_names: List of unit names to patch.
        input_name: Optional input file name filter.

    Raises:
        ValueError: If an input has no namelist of a section.

    Example:
        patch_workflow_espresso_input_by_unit_names(workflow, {"system": {"vdw_corr": "d3_grimme"}}, ["pw_relax"])
    """
    return patch_unit_input_by_unit_names(
        workflow, unit_names, partial(patch_namelists, parameters=parameters), input_name
    )


def apply_kgrid_to_unit_context_pw_scf(
    workflow: Workflow,
    kgrid: Optional[List[int]],
    *,
    material: Optional[Material] = None,
    first_only: bool = False,
) -> Workflow:
    """
    `apply_kgrid_to_unit_context_by_name` for the `pw_scf` unit.
    """
    return apply_kgrid_to_unit_context_by_name(
        workflow, kgrid, PW_SCF_UNIT_NAME, material=material, first_only=first_only
    )


def input_get_kgrid(rendered_input: str) -> Optional[List[int]]:
    """
    K-grid dimensions of the `K_POINTS automatic` card of a rendered pw.x input; None when it has none.
    """
    match = K_POINTS_AUTOMATIC_PATTERN.search(rendered_input)
    return [int(dimension) for dimension in match.groups()] if match else None


def job_get_kgrid(job: Dict[str, Any], unit_name: str = PW_SCF_UNIT_NAME) -> Optional[List[int]]:
    """
    K-grid dimensions the job's `unit_name` unit ran on: its `kgrid` context, or, for a job created without one, the
    grid the platform rendered into the unit's input, `workflow.subworkflows[].units[name].input[0].rendered`.

    Raises:
        mat3ra.wode.tools.unit.UnitNotFoundError: If the job's workflow has no unit of that name.
        KeyError: If the job has no `kgrid` context and the unit has no rendered input.
    """
    kgrid_context = job_get_context_item_from_unit_by_name(job, "kgrid", unit_name)
    if kgrid_context is not None:
        return kgrid_context["data"]["dimensions"]
    return input_get_kgrid(job_get_unit_by_name(job, unit_name)["input"][0]["rendered"])
