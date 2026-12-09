import logging
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, RootModel, model_validator

LOG = logging.getLogger(__name__)


# TODO use these when create case deliverables
class MandatoryCondition(StrEnum):
    """Conditions under which a deliverable file is mandatory."""

    ALWAYS = "ALWAYS"
    NEVER = "NEVER"


class ScoutLevel(StrEnum):
    CASE = "CASE"
    SAMPLE = "SAMPLE"


class ScoutKey(BaseModel):
    key: str
    level: ScoutLevel


class UploadKeysEntry(BaseModel):
    """A single item in an upload keys YAML file, mapping to a row in the UploadKeys table."""

    model_config = ConfigDict(extra="ignore")

    file_type: str
    upload_to_customer_inbox: bool
    mandatory: list[MandatoryCondition]  # TODO Add validation for empty list fail
    is_archived: bool = False
    scout: ScoutKey | None = None
    loqusdb_key: str | None = None
    chanjo_key: str | None = None

    @model_validator(mode="before")
    @classmethod
    def warn_about_extra_fields(cls, data: Any) -> Any:
        """Log a warning for fields that are not part of the model and will be ignored."""
        if isinstance(data, dict):
            extra_fields: list[str] = [key for key in data if key not in cls.model_fields]
            if extra_fields:
                LOG.warning(
                    f"Ignoring unexpected fields {', '.join(extra_fields)} "
                    f"for file_type {data.get('file_type')}"
                )
        return data


class UploadKeysFile(RootModel[list[UploadKeysEntry]]):
    """An upload keys YAML file: a list with one item per UploadKeys entry."""
