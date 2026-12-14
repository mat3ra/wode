from typing import Any, Dict

import pytest
from mat3ra.wode.tools.job import job_get_context_item_from_unit_by_name

VASP_UNIT_NAME = "vasp"
KGRID_CONTEXT: Dict[str, Any] = {"name": "kgrid", "isEdited": True, "data": {"dimensions": [4, 4, 4]}}


@pytest.mark.parametrize(("context", "expected_context_item"), [([KGRID_CONTEXT], KGRID_CONTEXT), ([], None)])
def test_job_get_context_item_from_unit_by_name(context, expected_context_item):
    job = {"workflow": {"subworkflows": [{"units": [{"name": VASP_UNIT_NAME, "context": context}]}]}}
    assert job_get_context_item_from_unit_by_name(job, "kgrid", VASP_UNIT_NAME) == expected_context_item
