from mat3ra.esse.models.workflow.unit.io.object_storage import ObjectStorageIoSchema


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


def to_object_storage_input(cloud_file: dict) -> ObjectStorageIoSchema:
    """
    Converts an upload record into an `object_storage` input item for a workflow IO unit.

    Args:
        cloud_file (dict): A record returned by `client.files.upload` (mat3ra-api-client).

    Returns:
        ObjectStorageIoSchema: IO unit input item. The runner fetches it into the job's working directory under
            `basename`, which is what makes the user script's relative paths resolve.
    """
    return ObjectStorageIoSchema.model_validate(
        {
            "type": "object_storage",
            "basename": cloud_file["key"].split("/")[-1],
            "pathname": "",
            "objectData": {
                "NAME": cloud_file["key"],
                "PROVIDER": cloud_file["provider"],
                "CONTAINER": cloud_file["bucket"],
                "REGION": cloud_file["region"],
            },
        }
    )
