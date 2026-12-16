from datetime import datetime
from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from sqlalchemy.orm import Query

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims import LimsAPI
from cg.constants import DataDelivery, Priority
from cg.constants.constants import SexOptions, Workflow
from cg.constants.sequencing import ReadType, SeqLibraryPrepCategory
from cg.store.models import Analysis, Case, CaseSample, Customer, Sample, ScoutLevel, UploadKeys
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def _create_case_sample(internal_id: str, name: str, is_tumour: bool) -> CaseSample:
    sample: Sample = create_autospec(
        Sample,
        prep_category=SeqLibraryPrepCategory.WHOLE_GENOME_SEQUENCING,
        read_type=ReadType.SHORT_READ,
        internal_id=internal_id,
        is_tumour=is_tumour,
        sex=SexOptions.MALE,
        subject_id="patient0",
    )
    sample.name = name
    return create_autospec(CaseSample, sample=sample, father=None, mother=None)


@pytest.fixture
def oncoflow_analysis() -> Analysis:
    """An Oncoflow tumour/normal analysis with Scout delivery."""
    case: Case = create_autospec(
        Case,
        internal_id="case_id",
        links=[
            _create_case_sample(internal_id="ACC1A1", name="tumour", is_tumour=True),
            _create_case_sample(internal_id="ACC1A2", name="normal", is_tumour=False),
        ],
        customer=create_autospec(Customer, internal_id="cust000"),
        panels=[],
        priority=Priority.standard,
        synopsis="Synopsis",
    )
    case.name = "case_name"
    return create_autospec(
        Analysis,
        case=case,
        case_internal_id="case_id",
        completed_at=datetime(2026, 11, 1, 23, 4, 56),
        data_delivery=DataDelivery.ANALYSIS_SCOUT,
        housekeeper_version_id=12,
        workflow=Workflow.ONCOFLOW,
    )


@pytest.fixture
def scout_upload_keys_store() -> TypedMock[Store]:
    """A store with Oncoflow upload keys on case and sample level."""
    case_keys = [
        create_autospec(UploadKeys, file_type="snv-vcf", scout_key="vcf_cancer"),
        create_autospec(
            UploadKeys, file_type="orange-report", scout_key="oncoanalyser_orange_report"
        ),
    ]
    sample_keys = [create_autospec(UploadKeys, file_type="cram", scout_key="alignment_path")]
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys_for_scout = Mock(
        side_effect=lambda workflow, scout_level: (
            case_keys if scout_level == ScoutLevel.CASE else sample_keys
        )
    )
    return status_db


def create_query(files: list[File]) -> Query:
    query: Query = create_autospec(Query)
    query.all = Mock(return_value=files)
    return query


@pytest.fixture
def oncoflow_housekeeper_api() -> TypedMock[HousekeeperAPI]:
    """A Housekeeper API returning the Oncoflow case files, then each sample's files."""
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    housekeeper_api.as_type.files = Mock(
        side_effect=[
            create_query(
                [
                    create_autospec(File, file_type="snv-vcf", full_path="/snv.vcf.gz"),
                    create_autospec(File, file_type="orange-report", full_path="/orange.pdf"),
                ]
            ),
            create_query([create_autospec(File, file_type="cram", full_path="/tumour.cram")]),
            create_query([create_autospec(File, file_type="cram", full_path="/normal.cram")]),
        ]
    )
    return housekeeper_api


@pytest.fixture
def oncoflow_lims_api() -> LimsAPI:
    lims_api: LimsAPI = create_autospec(LimsAPI)
    lims_api.sample = Mock(
        side_effect=lambda internal_id: {
            "ACC1A1": {"source": "tissue (FFPE)", "tumour_purity": 0.5},
            "ACC1A2": {"source": "blood"},
        }[internal_id]
    )
    return lims_api
