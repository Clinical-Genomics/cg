import logging
from enum import StrEnum
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, RootModel, model_validator

from cg.models.deliverables_mandatory_conditions import MandatoryCondition

LOG = logging.getLogger(__name__)


class ScoutLevel(StrEnum):
    CASE = "case"
    SAMPLE = "sample"


class ScoutKey(BaseModel):
    key: str
    level: ScoutLevel


def _validate_not_empty(mandatory: list[MandatoryCondition]) -> list[MandatoryCondition]:
    """Raise an error if no mandatory conditions are given."""
    if not mandatory:
        raise ValueError(
            "At least one mandatory condition must be provided. For not mandatory add NEVER"
        )
    return mandatory


class PipelineDeliverablesEntry(BaseModel):
    """A single item in an upload keys YAML file, mapping to a row in the UploadKeys table."""

    model_config = ConfigDict(extra="ignore")

    file_type: str
    upload_to_customer_inbox: bool
    mandatory: Annotated[list[MandatoryCondition], AfterValidator(_validate_not_empty)]
    scout: ScoutKey | None = None
    loqusdb_key: str | None = None
    chanjo_key: str | None = None

    @model_validator(mode="before")
    @classmethod
    def warn_about_extra_fields(cls, data: Any) -> Any:
        """Log a warning for fields that are not part of the model and will be ignored."""
        recognised_fields: set[str] = {"id", "paths", *cls.model_fields}
        if isinstance(data, dict):
            extra_fields: list[str] = [key for key in data if key not in recognised_fields]
            if extra_fields:
                LOG.warning(
                    f"Ignoring unexpected fields {', '.join(extra_fields)} "
                    f"for file_type {data.get('file_type')}"
                )
        return data


class PipelineDeliverablesFile(RootModel[list[PipelineDeliverablesEntry]]):
    """An upload keys YAML file: a list with one item per UploadKeys entry."""
