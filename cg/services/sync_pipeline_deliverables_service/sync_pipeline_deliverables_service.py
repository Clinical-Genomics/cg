"""Models for parsing upload keys from a YAML file."""

import logging

from cg.constants.constants import Workflow
from cg.io.yaml import read_yaml
from cg.models.cg_config import CGConfig
from cg.services.sync_pipeline_deliverables_service.models import UploadKeysFile
from cg.store.models import UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)


def sync(config: CGConfig):
    pipeline_deliverables_path = config.trana_16s.pipeline_deliverables
    file_type_entries = UploadKeysFile.model_validate(read_yaml(pipeline_deliverables_path))
    status_db: Store = config.status_db
    _archive_upload_keys(file_type_entries=file_type_entries, status_db=status_db)
    _add_or_update_upload_keys(file_type_entries=file_type_entries, status_db=status_db)


def _archive_upload_keys(file_type_entries: UploadKeysFile, status_db: Store):
    workflow_upload_keys: list[UploadKeys] = status_db.get_upload_keys_by_workflow(
        workflow=Workflow.TRANA_16S
    )
    deliverables_file_types = [entry.file_type for entry in file_type_entries.root]
    for existing_upload_key in workflow_upload_keys:
        existing_file_type = existing_upload_key.file_type
        if existing_file_type not in deliverables_file_types:
            status_db.update_archived_upload_keys(upload_keys=existing_upload_key, archived=True)
        elif existing_upload_key.is_archived:
            status_db.update_archived_upload_keys(upload_keys=existing_upload_key, archived=False)


def _add_or_update_upload_keys(file_type_entries: UploadKeysFile, status_db: Store):
    for entry in file_type_entries.root:
        if db_upload_keys := status_db.get_upload_keys_by_file_type_and_workflow(
            file_type=entry.file_type, workflow=Workflow.TRANA_16S
        ):
            # TODO: Use a method that could update any column
            status_db.update_upload_keys(
                upload_keys=db_upload_keys, upload_to_customer_inbox=entry.upload_to_customer_inbox
            )
        else:
            status_db.add_upload_keys(
                file_type=entry.file_type,
                workflow=Workflow.TRANA_16S,
                upload_to_customer_inbox=entry.upload_to_customer_inbox,
            )
