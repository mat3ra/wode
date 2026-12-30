from __future__ import annotations

from typing import Any, Dict

from mat3ra.standata.applications import ApplicationStandata


def _get_dictionary(config: Dict[str, Any], key: str) -> Dict[str, Any]:
    value = config.get(key)
    return value if isinstance(value, dict) else {}


def build_execution_unit_config(config: Dict[str, Any]) -> Dict[str, Any]:
    application = _get_dictionary(config, "application")
    executable = _get_dictionary(config, "executable")

    application_name = application.get("name")
    executable_name = executable.get("name")
    if not application_name or not executable_name or executable.get("results"):
        return config

    executable_flavor_map = ApplicationStandata.get_executable_flavor_map_by_application_name(application_name)
    full_executable = executable_flavor_map.get(executable_name) or {}
    results = full_executable.get("results") if isinstance(full_executable, dict) else None
    if not results:
        return config

    updated = dict(config)
    updated["executable"] = {**executable, "results": results}
    return updated
