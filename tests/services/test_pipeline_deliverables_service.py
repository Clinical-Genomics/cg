from textwrap import dedent
from unittest.mock import create_autospec

import pytest
from pyfakefs.fake_filesystem import FakeFilesystem

from cg.models.cg_config import CGConfig
from cg.services import sync_pipeline_deliverables_service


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
    # GIVEN a CGConfig
    config: CGConfig = create_autospec(CGConfig)

    # GIVEN an updated pipeline deliverables YAML with a new file type
    fs.create_file("/path/to/pipeline_deliverables.yaml", contents=contents)

    # WHEN calling the sync function
    sync_pipeline_deliverables_service.sync(config)

    # THEN the new file has been added to StatusDB
