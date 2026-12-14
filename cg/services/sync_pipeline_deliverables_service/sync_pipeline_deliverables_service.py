"""Models for parsing upload keys from a YAML file."""

import logging
from pathlib import Path

from cg.constants.constants import Workflow
from cg.io.yaml import read_yaml
from cg.models.cg_config import CGConfig
from cg.services.sync_pipeline_deliverables_service.models import UploadKeysFile
from cg.store.models import UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)

PIPELINES_TO_SYNC = [Workflow.TRANA_16S, Workflow.TRANA_ITS]


def sync(config: CGConfig, pipelines_to_sync: list[Workflow] = PIPELINES_TO_SYNC) -> None:
    """Sync the UploadKeys table with the pipeline deliverables files of the given workflows.

    For each workflow, the pipeline deliverables YAML file is parsed and validated. UploadKeys
    whose file type is no longer in the file are archived, previously archived ones that are
    back in the file are unarchived, and every entry in the file is added or updated.

    Raises:
        pydantic.ValidationError:
            - The mandatory list is empty or contains a value that is not a MandatoryCondition.
            - The scout field is missing its key or level.
    """
    status_db: Store = config.status_db
    LOG.info(f"Syncing pipeline deliverables files for workflows {pipelines_to_sync}")
    for workflow in pipelines_to_sync:
        pipeline_config = config.get_pipeline_config(workflow)
        pipeline_deliverables_path: Path = pipeline_config.pipeline_deliverables  # type: ignore will always be a nextflow config
        file_type_entries = UploadKeysFile.model_validate(read_yaml(pipeline_deliverables_path))
        LOG.debug(f"Parsed {workflow} pipeline deliverables file successfully")
        _archive_upload_keys(
            file_type_entries=file_type_entries, status_db=status_db, workflow=workflow
        )
        _add_or_update_upload_keys(
            file_type_entries=file_type_entries, status_db=status_db, workflow=workflow
        )


def _archive_upload_keys(
    file_type_entries: UploadKeysFile, status_db: Store, workflow: Workflow
) -> None:
    db_upload_keys: list[UploadKeys] = status_db.get_upload_keys(workflow=workflow)
    deliverables_file_types = [entry.file_type for entry in file_type_entries.root]
    LOG.debug(f"Found upload keys for {workflow}: {db_upload_keys}")
    LOG.debug(f"Found deliverables file types: {deliverables_file_types}")
    for db_upload_key in db_upload_keys:
        if db_upload_key.file_type not in deliverables_file_types:
            LOG.debug(
                f"Archiving existing upload keys for file type {db_upload_key.file_type} "
                f"in workflow {workflow}"
            )
            status_db.update_archived_upload_keys(upload_keys_id=db_upload_key.id, archived=True)
        elif db_upload_key.is_archived:
            LOG.debug(
                f"Unarchiving existing upload keys for file type {db_upload_key.file_type} "
                f"in workflow {workflow}"
            )
            status_db.update_archived_upload_keys(upload_keys_id=db_upload_key.id, archived=False)
        else:
            LOG.debug(f"No update to is_archived for entry: {workflow}, {db_upload_key.file_type}")
            return


def _add_or_update_upload_keys(
    file_type_entries: UploadKeysFile, status_db: Store, workflow: Workflow
) -> None:
    for entry in file_type_entries.root:
        if db_upload_keys := status_db.get_upload_keys_by_file_type_and_workflow(
            file_type=entry.file_type, workflow=workflow
        ):
            LOG.debug(
                f"Updating existing upload keys for file type {entry.file_type} "
                f"in workflow {workflow} with {entry}"
            )
            status_db.update_upload_keys(
                upload_keys_id=db_upload_keys.id, pipeline_deliverables_entry=entry
            )

        else:
            LOG.debug(
                f"Adding new upload keys entry {entry} for file type {entry.file_type} "
                f"in workflow {workflow}"
            )
            status_db.add_upload_keys(workflow=workflow, pipeline_deliverables_entry=entry)
