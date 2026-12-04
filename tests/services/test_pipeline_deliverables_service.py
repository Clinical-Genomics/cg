from textwrap import dedent
from unittest.mock import create_autospec

import pytest
from pyfakefs.fake_filesystem import FakeFilesystem

from cg.models.cg_config import CGConfig
from cg.services import sync_pipeline_deliverables_service
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


@pytest.fixture
def pipeline_deliverables_content() -> str:
    return dedent("""
    - file_type: krona_report
      id: SAMPLEID
      mandatory: false
      paths:
        - PATHTOCASE/outputs/SAMPLENAME_sorted_md.cram
    """)


def test_sync_add_new_file_type(fs: FakeFilesystem, pipeline_deliverables_content: str):
    # GIVEN StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    # GIVEN a CGConfig
    config: CGConfig = create_autospec(CGConfig, status_db=status_db.as_type)

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=pipeline_deliverables_content)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config)

    # THEN the new file has been added to StatusDB
    status_db.as_mock.add_upload_keys.assert_called_once_with(file_type="krona_report")
