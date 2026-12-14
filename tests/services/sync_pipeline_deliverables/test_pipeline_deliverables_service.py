from pathlib import Path
from textwrap import dedent
from unittest.mock import Mock, create_autospec

import pytest
from pydantic import ValidationError
from pyfakefs.fake_filesystem import FakeFilesystem

from cg.constants.constants import Workflow
from cg.models.cg_config import CGConfig, TranaConfig
from cg.models.deliverables_mandatory_conditions import MandatoryCondition
from cg.services.sync_pipeline_deliverables_service import sync_pipeline_deliverables_service
from cg.services.sync_pipeline_deliverables_service.models import (
    PipelineDeliverablesEntry,
    ScoutKey,
    ScoutLevel,
)
from cg.store.models import UploadKeys
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


@pytest.fixture
def pipeline_deliverables_content() -> str:
    return dedent("""
    - file_type: krona_report
      id: SAMPLEID
      mandatory:
      - NEVER
      paths:
        - PATHTOCASE/outputs/SAMPLENAME_sorted_md.cram
      upload_to_customer_inbox: true
      scout:
        key: multiqc
        level: case
    """)


@pytest.fixture
def pipeline_deliverables_content_invalid_rule() -> str:
    return dedent("""
    - file_type: krona_report
      id: SAMPLEID
      mandatory:
      - UNEXISTENT_RULE
      paths:
        - PATHTOCASE/outputs/SAMPLENAME_sorted_md.cram
      upload_to_customer_inbox: true
    """)


@pytest.fixture
def pipeline_deliverables_content_two_file_deliverables() -> str:
    return dedent("""
    - file_type: krona_report
      id: SAMPLEID
      mandatory:
      - ALWAYS
      paths:
        - PATHTOCASE/outputs/SAMPLENAME_sorted_md.cram
      upload_to_customer_inbox: true
      scout:
        key: krona
        level: case
    - file_type: multiqc_json
      id: CASEID
      mandatory:
      - NEVER
      paths:
        - PATHTOCASE/outputs/multiqc.json
      upload_to_customer_inbox: true
    """)


def test_sync_add_new_file_type(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN a pipeline deliverables file for a workflow containing one entry

    # GIVEN StatusDB with no existing UploadKey for the file_type and workflow
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(return_value=[])
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(return_value=None)

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config=config, pipelines_to_sync=[Workflow.TRANA_16S])

    # THEN the new file types have been added to StatusDB
    status_db.as_mock.add_upload_keys.assert_called_once_with(
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
        ),
        workflow=Workflow.TRANA_16S,
    )


def test_sync_add_new_file_type_with_invalid_rule(
    fs: FakeFilesystem, pipeline_deliverables_content_invalid_rule: str
):
    # GIVEN a pipeline deliverables file for a workflow containing one entry

    # GIVEN StatusDB with no existing UploadKey for the file_type and workflow
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(return_value=[])
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(return_value=None)

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file(
        "/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content_invalid_rule
    )

    # WHEN calling the sync function
    with pytest.raises(ValidationError):
        sync_pipeline_deliverables_service.sync(
            config=config, pipelines_to_sync=[Workflow.TRANA_16S]
        )

    # THEN add_upload_keys should not have been called
    status_db.as_mock.add_upload_keys.assert_not_called()


def test_sync_update_existing_file_type(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN a pipeline deliverables file for a workflow containing one entry

    # GIVEN StatusDB with an upload keys entry for the file_type and workflow of the deliverables file entry
    status_db: TypedMock[Store] = create_typed_mock(Store)
    existing_upload_keys: UploadKeys = create_autospec(
        UploadKeys,
        id=13,
        file_type="krona_report",
        workflow=Workflow.TRANA_16S,
        upload_to_customer_inbox=False,
    )
    status_db.as_type.get_upload_keys = Mock(return_value=[existing_upload_keys])
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(
        return_value=existing_upload_keys
    )

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config=config, pipelines_to_sync=[Workflow.TRANA_16S])

    # THEN the existing entry was updated
    status_db.as_mock.update_upload_keys.assert_called_once_with(
        upload_keys_id=13,
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
            loqusdb_key=None,
            chanjo_key=None,
        ),
    )


def test_sync_no_changes(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN a pipeline deliverables file for a workflow containing one entry

    # GIVEN StatusDB with an upload keys identical to the one in the pipeline deliverables file
    status_db: TypedMock[Store] = create_typed_mock(Store)
    existing_upload_keys: UploadKeys = create_autospec(
        UploadKeys,
        id=13,
        file_type="krona_report",
        workflow=Workflow.TRANA_16S,
        upload_to_customer_inbox=True,
    )
    status_db.as_type.get_upload_keys = Mock(return_value=[existing_upload_keys])
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(
        return_value=existing_upload_keys
    )

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config=config, pipelines_to_sync=[Workflow.TRANA_16S])

    # THEN the existing entry was updated anyway
    status_db.as_mock.update_upload_keys.assert_called_once_with(
        upload_keys_id=13,
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
            loqusdb_key=None,
            chanjo_key=None,
        ),
    )


def test_sync_archive_existing_entry(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN that the pipeline deliverables file contains an entry not present in the database

    # GIVEN StatusDB with an upload keys entry not present in the pipeline deliverables file
    status_db: TypedMock[Store] = create_typed_mock(Store)
    existing_upload_keys: UploadKeys = create_autospec(
        UploadKeys,
        id=13,
        file_type="multiqc_json",
        workflow=Workflow.TRANA_16S,
        upload_to_customer_inbox=True,
    )
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(return_value=None)
    status_db.as_type.get_upload_keys = Mock(return_value=[existing_upload_keys])

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config=config, pipelines_to_sync=[Workflow.TRANA_16S])

    # THEN the existing entry was archived
    status_db.as_mock.update_archived_upload_keys.assert_called_once_with(
        upload_keys_id=existing_upload_keys.id, archived=True
    )

    # THEN the new entry in the pipeline deliverables file has been added to StatusDB
    status_db.as_mock.add_upload_keys.assert_called_once_with(
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
        ),
        workflow=Workflow.TRANA_16S,
    )


def test_sync_unarchive_existing_entry(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN a pipeline deliverables file for a workflow containing one entry

    # GIVEN StatusDB with an archived entry corresponding to the entry in the pipeline deliverables file
    status_db: TypedMock[Store] = create_typed_mock(Store)
    archived_upload_keys: UploadKeys = create_autospec(
        UploadKeys,
        id=13,
        archived=True,
        file_type="krona_report",
        workflow=Workflow.TRANA_16S,
        upload_to_customer_inbox=False,
    )
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(
        return_value=archived_upload_keys
    )
    status_db.as_type.get_upload_keys = Mock(return_value=[archived_upload_keys])

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config=config, pipelines_to_sync=[Workflow.TRANA_16S])

    # THEN the existing entry was unarchived
    status_db.as_mock.update_archived_upload_keys.assert_called_once_with(
        upload_keys_id=13, archived=False
    )

    # THEN the existing entry was updated
    status_db.as_mock.update_upload_keys.assert_called_once_with(
        upload_keys_id=13,
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
            loqusdb_key=None,
            chanjo_key=None,
        ),
    )


def test_sync_all_pipelines(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN two pipeline deliverable files
    fs.create_file("/path/to/pipeline_deliverables1.yaml", contents=pipeline_deliverables_content)
    fs.create_file("/path/to/pipeline_deliverables2.yaml", contents=pipeline_deliverables_content)

    # GIVEN statusDB without any upload keys
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(return_value=None)
    status_db.as_type.get_upload_keys = Mock(return_value=[])

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = lambda workflow: (
        create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables1.yaml")
        )
        if workflow == Workflow.TRANA_16S
        else create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables2.yaml")
        )
    )

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(
        config=config, pipelines_to_sync=[Workflow.TRANA_16S, Workflow.TRANA_ITS]
    )

    # THEN entries for both pipelines were added to the database
    status_db.as_mock.add_upload_keys.assert_any_call(
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
        ),
        workflow=Workflow.TRANA_16S,
    )
    status_db.as_mock.add_upload_keys.assert_any_call(
        pipeline_deliverables_entry=PipelineDeliverablesEntry(
            file_type="krona_report",
            upload_to_customer_inbox=True,
            mandatory=[MandatoryCondition.NEVER],
            scout=ScoutKey(key="multiqc", level=ScoutLevel.CASE),
        ),
        workflow=Workflow.TRANA_ITS,
    )


def test_sync_update_two_files(
    pipeline_deliverables_content_two_file_deliverables: str, fs: FakeFilesystem
):
    # GIVEN a pipeline deliverables file for a workflow containing two entries

    # GIVEN StatusDB with entries for the two files but with different fields
    status_db: TypedMock[Store] = create_typed_mock(Store)
    existing_upload_keys_1: UploadKeys = create_autospec(
        UploadKeys,
        id=13,
        file_type="krona_report",
        workflow=Workflow.TRANA_16S,
        scout_key="krona_report",
        scout_level=ScoutLevel.SAMPLE,
        upload_to_customer_inbox=False,
    )
    existing_upload_keys_2: UploadKeys = create_autospec(
        UploadKeys,
        id=14,
        file_type="multiqc_json",
        workflow=Workflow.TRANA_16S,
        upload_to_customer_inbox=False,
    )
    status_db.as_type.get_upload_keys = Mock(
        return_value=[existing_upload_keys_1, existing_upload_keys_2]
    )
    status_db.as_type.get_upload_keys_by_file_type_and_workflow = Mock(
        side_effect=lambda file_type, workflow: (
            existing_upload_keys_1 if file_type == "krona_report" else existing_upload_keys_2
        )
    )

    # GIVEN a CGConfig
    config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )
    config.get_pipeline_config = Mock(
        return_value=create_autospec(
            TranaConfig, pipeline_deliverables=Path("/path/to/pipeline_deliverables.yaml")
        )
    )

    # GIVEN an updated pipeline deliverables YAML with two file types
    fs.create_file(
        "/path/to/pipeline_deliverables.yaml",
        contents=pipeline_deliverables_content_two_file_deliverables,
    )

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config=config, pipelines_to_sync=[Workflow.TRANA_16S])

    # THEN the new file types have been added to StatusDB
    assert status_db.as_mock.update_upload_keys.call_count == 2
