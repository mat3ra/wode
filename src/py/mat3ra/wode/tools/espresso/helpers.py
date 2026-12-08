import re

FORTRAN_NUMBER_PATTERN = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[de][+-]?\d+)?$", re.IGNORECASE)


def format_fortran_value(value: object) -> str:
    """
    `value` as a Fortran namelist literal: a bool as `.true.`/`.false.`, a string that is not a number quoted, anything
    else as `str(value)`. A string that looks like a number, e.g. "1.0d-3", is left unquoted so that it lands in the
    input as a Fortran number rather than a character string.
    """
    if isinstance(value, bool):
        return f".{str(value).lower()}."
    if isinstance(value, str) and not FORTRAN_NUMBER_PATTERN.match(value):
        return repr(value)
    return str(value)
