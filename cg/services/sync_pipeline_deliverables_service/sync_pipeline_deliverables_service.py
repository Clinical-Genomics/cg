"""Models for parsing upload keys from a YAML file."""

import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, RootModel, model_validator

from cg.constants.constants import Workflow
from cg.io.yaml import read_yaml
from cg.models.cg_config import CGConfig
from cg.store.models import UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)


class UploadKeysEntry(BaseModel):
    """A single item in an upload keys YAML file, mapping to a row in the UploadKeys table."""

    model_config = ConfigDict(extra="ignore")

    file_type: str
    upload_to_customer_inbox: bool
    is_archived: bool = False
    scout_key: str | None = None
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


def sync(config: CGConfig):
    pipeline_deliverables_path = config.trana_16s.pipeline_deliverables
    upload_keys = UploadKeysFile.model_validate(read_yaml(pipeline_deliverables_path))
    status_db: Store = config.status_db
    for entry in upload_keys.root:
        if db_upload_keys := status_db.get_upload_keys_by_file_type_and_workflow(
            file_type=entry.file_type, workflow=Workflow.TRANA_16S
        ):
            status_db.update_upload_keys(
                upload_keys=db_upload_keys, upload_to_customer_inbox=entry.upload_to_customer_inbox
            )
        else:
            status_db.add_upload_keys(
                file_type=entry.file_type,
                workflow=Workflow.TRANA_16S,
                upload_to_customer_inbox=entry.upload_to_customer_inbox,
            )
