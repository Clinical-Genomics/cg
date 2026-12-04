"""Models for parsing upload keys from a YAML file."""

from pydantic import BaseModel, ConfigDict, RootModel

from cg.constants import Workflow


class UploadKeysEntry(BaseModel):
    """A single section in an upload keys YAML file, mapping to a row in the UploadKeys table."""

    model_config = ConfigDict(extra="forbid")

    file_type: str
    workflow: Workflow
    upload_to_customer_inbox: bool
    is_archived: bool = False
    scout_key: str | None = None
    loqusdb_key: str | None = None
    chanjo_key: str | None = None


class UploadKeysFile(RootModel[dict[str, UploadKeysEntry]]):
    """An upload keys YAML file: one section per UploadKeys entry, keyed by a section name."""
