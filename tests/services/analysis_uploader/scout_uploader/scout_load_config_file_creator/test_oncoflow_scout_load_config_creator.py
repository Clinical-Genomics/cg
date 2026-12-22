from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from pyfakefs.fake_filesystem import FakeFilesystem
from pytest_mock import MockerFixture
from sqlalchemy.orm import Query

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims import LimsAPI
from cg.constants import DataDelivery, Priority, SexOptions, Workflow
from cg.constants.sequencing import ReadType, SeqLibraryPrepCategory
from cg.constants.subject import SCOUT_PRIORITIZED_STATUS
from cg.models.cg_config import OncoflowConfig
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator import (
    oncoflow_scout_load_config_creator,
)
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.oncoflow_scout_load_config_creator import (
    OncoflowScoutLoadConfigCreator,
)
from cg.services.sync_pipeline_deliverables_service.models import ScoutLevel
from cg.store.models import Analysis, Case, CaseSample, Customer, Sample, UploadKeys
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


@pytest.fixture
def oncoflow_analysis(fs: FakeFilesystem) -> Analysis:
    """Return an Oncoflow analysis with Scout delivery for a case with a tumour and a normal sample."""
    sample_1: Sample = create_autospec(
        Sample,
        prep_category=SeqLibraryPrepCategory.WHOLE_GENOME_SEQUENCING,
        read_type=ReadType.SHORT_READ,
        internal_id="ACC1A1",
        is_tumour=True,
        links=[create_autospec(CaseSample, mother_id=None, father_id=None)],
        sex=SexOptions.MALE,
        subject_id="patient0",
    )
    sample_1.name = "truman"
    case_sample_1: CaseSample = create_autospec(
        CaseSample, sample=sample_1, father=None, mother=None
    )

    sample_2: Sample = create_autospec(
        Sample,
        prep_category=SeqLibraryPrepCategory.WHOLE_GENOME_SEQUENCING,
        read_type=ReadType.SHORT_READ,
        internal_id="ACC1A2",
        is_tumour=False,
        links=[create_autospec(CaseSample, mother_id=None, father_id=None)],
        sex=SexOptions.MALE,
        subject_id="patient0",
    )
    sample_2.name = "norman"
    case_sample_2: CaseSample = create_autospec(
        CaseSample, sample=sample_2, father=None, mother=None
    )

    case: Case = create_autospec(
        Case,
        data_analysis=Workflow.ONCOFLOW,
        samples=[sample_1, sample_2],
        internal_id="case_id",
        links=[case_sample_1, case_sample_2],
        customer=create_autospec(Customer, internal_id="cust6666"),
        panels=[],
        priority=Priority.standard,
        synopsis="Synopsis",
    )
    case.name = "uncle_name"
    case.get_scout_load_config_path = Mock(return_value=Path("root/case/scout_load.yaml"))
    fs.create_dir("root/case")
    case_sample_1.case = case
    case_sample_2.case = case

    return create_autospec(
        Analysis,
        case=case,
        data_delivery=DataDelivery.SCOUT,
        workflow=Workflow.ONCOFLOW,
        completed_at=datetime.now(),
    )


@pytest.mark.freeze_time
def test_create_file(oncoflow_analysis: Analysis, mocker: MockerFixture):
    # GIVEN an analysis tied to a case with Scout delivery
    status_db: TypedMock[Store] = create_typed_mock(Store)

    # GIVEN upload keys
    status_db.as_type.get_upload_keys_for_scout = Mock(
        side_effect=[
            [create_autospec(UploadKeys, file_type="sample-file-type", scout_key="sample_key")],
            [create_autospec(UploadKeys, file_type="case-file-type", scout_key="case_key")],
        ]
    )

    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    case_query = create_autospec(Query)
    case_query.all = Mock(
        return_value=[create_autospec(File, file_type="case-file-type", full_path="case/path")]
    )
    sample_1_query = create_autospec(Query)
    sample_1_query.all = Mock(
        return_value=[
            create_autospec(File, file_type="sample-file-type", full_path="sample_1/path")
        ]
    )
    sample_2_query = create_autospec(Query)
    sample_2_query.all = Mock(
        return_value=[
            create_autospec(File, file_type="sample-file-type", full_path="sample_2/path")
        ]
    )
    housekeeper_api.as_type.files = Mock(side_effect=[sample_1_query, sample_2_query, case_query])

    # GIVEN values in LIMS
    lims_api: LimsAPI = create_autospec(LimsAPI)
    lims_api.sample = Mock(
        side_effect=[
            {"source": "tissue", "tumour_purity": 50.0},
            {"source": "blood"},
        ]
    )

    # GIVEN write yaml spy
    write_yaml_spy = mocker.spy(oncoflow_scout_load_config_creator, "write_yaml")

    # GIVEN an OncoflowConfig
    oncoflow_config = create_autospec(
        OncoflowConfig, rank_score_threshold=-100, root=Path("root/dir")
    )

    # WHEN uploading results
    scout_load_config_creator = OncoflowScoutLoadConfigCreator(
        housekeeper_api=housekeeper_api.as_type,
        lims_api=lims_api,
        oncoflow_config=oncoflow_config,
        status_db=status_db.as_type,
    )
    scout_load_config_creator.create_file(oncoflow_analysis)

    # THEN we should have fetched the correct case upload keys
    status_db.as_mock.get_upload_keys_for_scout.assert_any_call(
        workflow=oncoflow_analysis.workflow, scout_level=ScoutLevel.CASE
    )

    # THEN a Scout upload config should have been created
    expected_content: dict = {
        "analysis_date": datetime.now().isoformat(),
        "family": "case_id",
        "family_name": "uncle_name",
        "owner": "cust6666",
        "human_genome_build": "38",
        "default_gene_panels": [],
        "rank_score_threshold": -100,
        "case_key": "case/path",
        "samples": [
            {
                "sample_key": "sample_1/path",
                "analysis_type": "wgs",
                "father": "0",
                "mother": "0",
                "phenotype": "affected",
                "sample_id": "ACC1A1",
                "sample_name": "truman",
                "sex": "male",
                "subject_id": "patient0",
                "tissue_type": "tissue",
                "tumor_purity": 50.0,
            },
            {
                "sample_key": "sample_2/path",
                "analysis_type": "wgs",
                "father": "0",
                "mother": "0",
                "phenotype": "unaffected",
                "sample_id": "ACC1A2",
                "sample_name": "norman",
                "sex": "male",
                "subject_id": "patient0",
                "tissue_type": "blood",
                "tumor_purity": 0,
            },
        ],
        "status": None,  # TODO (1) now it will be status="null", should we remove all null from the config?
        "synopsis": "Synopsis",
        "track": "cancer",
    }
    write_yaml_spy.assert_called_once_with(
        content=expected_content, file_path=Path("root/case/scout_load.yaml")
    )


@pytest.mark.freeze_time
def test_create_missing_file(oncoflow_analysis: Analysis, mocker: MockerFixture):
    # GIVEN an analysis tied to a case with Scout delivery
    status_db: TypedMock[Store] = create_typed_mock(Store)

    # GIVEN upload keys
    status_db.as_type.get_upload_keys_for_scout = Mock(
        side_effect=[
            [create_autospec(UploadKeys, file_type="sample-file-type", scout_key="sample_key")],
            [create_autospec(UploadKeys, file_type="case-file-type", scout_key="case_key")],
        ]
    )

    # GIVEN that the case file and sample file were missing in Housekeeper
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    case_query = create_autospec(Query)
    case_query.all = Mock(return_value=[])
    sample_1_query = create_autospec(Query)
    sample_1_query.all = Mock(return_value=[])
    sample_2_query = create_autospec(Query)
    sample_2_query.all = Mock(
        return_value=[
            create_autospec(File, file_type="sample-file-type", full_path="sample_2/path")
        ]
    )
    housekeeper_api.as_type.files = Mock(side_effect=[sample_1_query, sample_2_query, case_query])

    # GIVEN values in LIMS
    lims_api: LimsAPI = create_autospec(LimsAPI)
    lims_api.sample = Mock(
        side_effect=[
            {"source": "tissue", "tumour_purity": 50.0},
            {"source": "blood"},
        ]
    )

    # GIVEN write yaml spy
    write_yaml_spy = mocker.spy(oncoflow_scout_load_config_creator, "write_yaml")

    # GIVEN an OncoflowConfig
    oncoflow_config = create_autospec(
        OncoflowConfig, rank_score_threshold=-100, root=Path("root/dir")
    )

    # WHEN uploading results
    scout_load_config_creator = OncoflowScoutLoadConfigCreator(
        housekeeper_api=housekeeper_api.as_type,
        lims_api=lims_api,
        oncoflow_config=oncoflow_config,
        status_db=status_db.as_type,
    )
    scout_load_config_creator.create_file(oncoflow_analysis)

    # THEN we should have fetched the correct case upload keys
    status_db.as_mock.get_upload_keys_for_scout.assert_any_call(
        workflow=oncoflow_analysis.workflow, scout_level=ScoutLevel.CASE
    )

    # THEN a Scout upload config should have been created and the missing files should be excluded
    expected_content: dict = {
        "analysis_date": datetime.now().isoformat(),
        "family": "case_id",
        "family_name": "uncle_name",
        "owner": "cust6666",
        "human_genome_build": "38",
        "default_gene_panels": [],
        "rank_score_threshold": -100,
        "samples": [
            {
                "analysis_type": "wgs",
                "father": "0",
                "mother": "0",
                "phenotype": "affected",
                "sample_id": "ACC1A1",
                "sample_name": "truman",
                "sex": "male",
                "subject_id": "patient0",
                "tissue_type": "tissue",
                "tumor_purity": 50.0,
            },
            {
                "sample_key": "sample_2/path",
                "analysis_type": "wgs",
                "father": "0",
                "mother": "0",
                "phenotype": "unaffected",
                "sample_id": "ACC1A2",
                "sample_name": "norman",
                "sex": "male",
                "subject_id": "patient0",
                "tissue_type": "blood",
                "tumor_purity": 0,
            },
        ],
        "status": None,
        "synopsis": "Synopsis",
        "track": "cancer",
    }
    write_yaml_spy.assert_called_once_with(
        content=expected_content, file_path=Path("root/case/scout_load.yaml")
    )


@pytest.mark.parametrize(
    "priority, expected_status",
    [
        (Priority.research, None),
        (Priority.standard, None),
        (Priority.clinical_trials, None),
        (Priority.priority, SCOUT_PRIORITIZED_STATUS),
        (Priority.express, SCOUT_PRIORITIZED_STATUS),
    ],
)
def test_create_file_status(
    oncoflow_analysis: Analysis,
    mocker: MockerFixture,
    priority: Priority,
    expected_status: str | None,
):
    # GIVEN an analysis for a case with the given priority
    oncoflow_analysis.case.priority = priority

    # GIVEN no upload keys
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys_for_scout = Mock(return_value=[])

    # GIVEN no files in Housekeeper
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    empty_query = create_autospec(Query)
    empty_query.all = Mock(return_value=[])
    housekeeper_api.as_type.files = Mock(return_value=empty_query)

    # GIVEN no values in LIMS
    lims_api: LimsAPI = create_autospec(LimsAPI)
    lims_api.sample = Mock(return_value={})

    # GIVEN write yaml spy
    write_yaml_spy = mocker.spy(oncoflow_scout_load_config_creator, "write_yaml")

    # GIVEN a Scout load config creator
    scout_load_config_creator = OncoflowScoutLoadConfigCreator(
        housekeeper_api=housekeeper_api.as_type,
        lims_api=lims_api,
        oncoflow_config=create_autospec(
            OncoflowConfig, rank_score_threshold=-100, root=Path("root/dir")
        ),
        status_db=status_db.as_type,
    )

    # WHEN creating the Scout load config
    scout_load_config_creator.create_file(oncoflow_analysis)

    # THEN the case status should reflect whether the case is prioritized
    assert write_yaml_spy.call_args.kwargs["content"]["status"] == expected_status
