from enum import StrEnum


# TODO use these when create case deliverables
class MandatoryCondition(StrEnum):
    """Conditions under which a deliverable file is mandatory."""

    ALWAYS = "ALWAYS"
    NEVER = "NEVER"
