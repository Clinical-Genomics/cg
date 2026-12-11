from enum import StrEnum


class MandatoryCondition(StrEnum):
    """Conditions under which a deliverable file is mandatory."""

    ALWAYS = "ALWAYS"
    NEVER = "NEVER"
