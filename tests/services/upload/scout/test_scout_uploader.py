from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from pyfakefs.fake_filesystem import FakeFilesystem
from sqlalchemy.orm import Query

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims import LimsAPI
from cg.apps.scout.scoutapi import ScoutAPI
from cg.constants import DataDelivery
from cg.services.upload.scout.extensions.oncoflow_scout_extension import OncoflowScoutExtension
from cg.services.upload.scout.scout_config_builder import ScoutConfigBuilder
from cg.services.upload.scout.scout_uploader import ScoutPostLoadStep, ScoutUploader
from cg.store.models import Analysis
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


@pytest.mark.parametrize(
    "data_delivery, expected",
    [
        (DataDelivery.ANALYSIS_SCOUT, True),
        (DataDelivery.SCOUT, True),
        (DataDelivery.ANALYSIS_FILES, False),
        (DataDelivery.FASTQ, False),
    ],
)
def test_should_upload(data_delivery: DataDelivery, expected: bool):
    # GIVEN a Scout uploader and an analysis with a data delivery
    uploader = ScoutUploader(
        config_builder=create_autospec(ScoutConfigBuilder),
        housekeeper_api=create_autospec(HousekeeperAPI),
        root_directory="root",
        scout_api=create_autospec(ScoutAPI),
    )
    analysis: Analysis = create_autospec(Analysis, data_delivery=data_delivery)

    # WHEN checking whether to upload
    # THEN it is decided by the data delivery
    assert uploader.should_upload(analysis) is expected


@pytest.mark.parametrize("re_upload", [True, False])
def test_upload_oncoflow_case(
    fs: FakeFilesystem,
    oncoflow_analysis: Analysis,
    oncoflow_housekeeper_api: TypedMock[HousekeeperAPI],
    oncoflow_lims_api: LimsAPI,
    scout_upload_keys_store: TypedMock[Store],
    re_upload: bool,
):
    # GIVEN an Oncoflow case directory
    config_path = Path("/root/case_id/scout_load.yaml")
    fs.create_dir(config_path.parent)
    oncoflow_analysis.case.get_scout_load_config_path = Mock(return_value=config_path)

    # GIVEN that the load config is not yet in Housekeeper
    not_found: Query = create_autospec(Query)
    not_found.first = Mock(return_value=None)
    files_side_effect = list(oncoflow_housekeeper_api.as_mock.files.side_effect) + [not_found]
    oncoflow_housekeeper_api.as_type.files = Mock(side_effect=files_side_effect)

    # GIVEN a post-load step
    post_load_step: TypedMock[ScoutPostLoadStep] = create_typed_mock(ScoutPostLoadStep)

    # GIVEN a Scout uploader
    scout_api: TypedMock[ScoutAPI] = create_typed_mock(ScoutAPI)
    uploader = ScoutUploader(
        config_builder=ScoutConfigBuilder(
            extension=OncoflowScoutExtension(lims_api=oncoflow_lims_api, rank_score_threshold=-100),
            housekeeper_api=oncoflow_housekeeper_api.as_type,
            status_db=scout_upload_keys_store.as_type,
        ),
        housekeeper_api=oncoflow_housekeeper_api.as_type,
        root_directory="/root",
        scout_api=scout_api.as_type,
        post_load_steps=[post_load_step.as_type],
    )

    # WHEN uploading
    uploader.upload(analysis=oncoflow_analysis, re_upload=re_upload)

    # THEN the load config was written with plain YAML values (no Python object tags)
    content: str = config_path.read_text()
    assert "!!python" not in content
    assert "human_genome_build: '38'" in content
    assert "track: cancer" in content

    # THEN it was added to Housekeeper
    oncoflow_housekeeper_api.as_mock.add_and_include_file_to_latest_version.assert_called_once_with(
        bundle_name="case_id", file=config_path, tags=["scout-load-config"]
    )

    # THEN it was loaded into Scout, forced on re-upload
    scout_api.as_mock.upload.assert_called_once_with(scout_load_config=config_path, force=re_upload)

    # THEN the post-load step was run
    post_load_step.as_mock.run.assert_called_once_with(
        analysis=oncoflow_analysis, scout_api=scout_api.as_type, re_upload=re_upload
    )


def test_upload_does_not_add_existing_config_to_housekeeper(fs: FakeFilesystem):
    # GIVEN an analysis whose load config is already in Housekeeper
    config_path = Path("/root/case_id/scout_load.yaml")
    fs.create_dir(config_path.parent)
    analysis: Analysis = create_autospec(Analysis, case_internal_id="case_id")
    analysis.case.get_scout_load_config_path = Mock(return_value=config_path)
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    found: Query = create_autospec(Query)
    found.first = Mock(return_value=create_autospec(File))
    housekeeper_api.as_type.files = Mock(return_value=found)
    config_builder: ScoutConfigBuilder = create_autospec(ScoutConfigBuilder)
    config_builder.build.return_value.model_dump = Mock(return_value={"family": "case_id"})
    uploader = ScoutUploader(
        config_builder=config_builder,
        housekeeper_api=housekeeper_api.as_type,
        root_directory="/root",
        scout_api=create_autospec(ScoutAPI),
    )

    # WHEN re-uploading
    uploader.upload(analysis=analysis, re_upload=True)

    # THEN the load config is not added to Housekeeper again
    housekeeper_api.as_mock.add_and_include_file_to_latest_version.assert_not_called()
