import re
from functools import partial
from typing import Any, Dict, List, Optional

from mat3ra.made.material import Material

from ...workflows import Workflow
from ..unit import patch_unit_input_by_name
from ..workflow import apply_kgrid_to_unit_context_by_name, apply_planewave_cutoffs_to_unit_context_by_name
from ..workflow import get_kgrid_of_job as get_kgrid_of_job_from_context
from ..workflow import get_unit_of_job
from .helpers import format_fortran_value

PW_SCF_UNIT_NAME = "pw_scf"
PW_RELAX_UNIT_NAME = "pw_relax"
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


def patch_workflow_qe_input(
    workflow: Workflow,
    parameters: Dict[str, Dict[str, object]],
    unit_names: List[str],
    input_name: Optional[str] = None,
) -> Workflow:
    """
    Patch QE inputs across workflow subworkflows for named units.

    Args:
        workflow: Workflow with subworkflows.
        parameters: Multi-section parameters {section: {key: val}}.
        unit_names: List of unit names to patch.
        input_name: Optional input file name filter.

    Example:
        patch_workflow_qe_input(workflow, {"system": {"vdw_corr": "d3_grimme"}}, ["pw_relax"])
    """
    return patch_unit_input_by_name(workflow, unit_names, partial(patch_namelists, parameters=parameters), input_name)


def apply_scf_kgrid(
    workflow: Workflow,
    scf_kgrid=None,
    *,
    material: Optional[Material] = None,
    unit_name: str = PW_SCF_UNIT_NAME,
    first_only: bool = False,
) -> Workflow:
    """
    `apply_kgrid_to_unit_context_by_name` for the `pw_scf` unit by default.
    """
    return apply_kgrid_to_unit_context_by_name(workflow, scf_kgrid, unit_name, material=material, first_only=first_only)


def apply_planewave_cutoffs(
    workflow: Workflow, wavefunction, density, *, unit_name: str = PW_RELAX_UNIT_NAME
) -> Workflow:
    """
    `apply_planewave_cutoffs_to_unit_context_by_name` for the `pw_relax` unit by default.
    """
    return apply_planewave_cutoffs_to_unit_context_by_name(workflow, wavefunction, density, unit_name)


def get_kgrid_of_rendered_input(rendered_input: str) -> Optional[List[int]]:
    """
    K-grid dimensions of the `K_POINTS automatic` card of a rendered pw.x input; None when it has none.
    """
    match = K_POINTS_AUTOMATIC_PATTERN.search(rendered_input)
    return [int(dimension) for dimension in match.groups()] if match else None


def get_kgrid_of_job(job: Dict[str, Any], unit_name: str = PW_SCF_UNIT_NAME) -> Optional[List[int]]:
    """
    K-grid dimensions the job's `unit_name` unit ran on: its `kgrid` context, or, for a job created without one, the
    grid the platform rendered into the unit's input, `workflow.subworkflows[].units[name].input[0].rendered`.
    """
    kgrid = get_kgrid_of_job_from_context(job, unit_name)
    if kgrid is not None:
        return kgrid
    return get_kgrid_of_rendered_input(get_unit_of_job(job, unit_name)["input"][0]["rendered"])
