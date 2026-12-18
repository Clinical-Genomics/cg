from unittest.mock import Mock, create_autospec

import pytest

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.oncoflow_sample_sheet_creator import (
    OncoflowSampleSheetCreator,
)
from cg.constants.constants import ControlOptions
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.raredisease_sample_sheet_creator import (
    RarediseaseSampleSheetCreator,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.rnafusion_sample_sheet_creator import (
    RNAFusionSampleSheetCreator,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.taxprofiler_sample_sheet_creator import (
    TaxprofilerSampleSheetCreator,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.tomte_sample_sheet_creator import (
    TomteSampleSheetCreator,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.trana_sample_sheet_creator import (
    TranaSampleSheetCreator,
)
from cg.store.models import Case, Sample
from cg.store.store import Store


@pytest.fixture
def oncoflow_sample_sheet_creator(
    mock_store_for_oncoflow_file_creators: Store,
    mock_housekeeper_for_nf_sample_sheet: HousekeeperAPI,
) -> OncoflowSampleSheetCreator:
    return OncoflowSampleSheetCreator(
        store=mock_store_for_oncoflow_file_creators,
        housekeeper_api=mock_housekeeper_for_nf_sample_sheet,
    )


@pytest.fixture
def raredisease_sample_sheet_creator(
    mock_store_for_raredisease_file_creators: Store,
    mock_housekeeper_for_nf_sample_sheet: HousekeeperAPI,
) -> RarediseaseSampleSheetCreator:
    return RarediseaseSampleSheetCreator(
        store=mock_store_for_raredisease_file_creators,
        housekeeper_api=mock_housekeeper_for_nf_sample_sheet,
    )


@pytest.fixture
def rnafusion_sample_sheet_creator(
    mock_store_for_rnafusion_file_creators: Store,
    mock_housekeeper_for_nf_sample_sheet: HousekeeperAPI,
) -> RNAFusionSampleSheetCreator:
    return RNAFusionSampleSheetCreator(
        store=mock_store_for_rnafusion_file_creators,
        housekeeper_api=mock_housekeeper_for_nf_sample_sheet,
    )


@pytest.fixture
def taxprofiler_sample_sheet_creator(
    mock_store_for_taxprofiler_file_creators: Store,
    mock_housekeeper_for_nf_sample_sheet: HousekeeperAPI,
) -> TaxprofilerSampleSheetCreator:
    return TaxprofilerSampleSheetCreator(
        store=mock_store_for_taxprofiler_file_creators,
        housekeeper_api=mock_housekeeper_for_nf_sample_sheet,
    )


@pytest.fixture
def tomte_sample_sheet_creator(
    mock_housekeeper_for_nf_sample_sheet: HousekeeperAPI,
    nextflow_case_id: str,
    nextflow_sample_id: str,
) -> TomteSampleSheetCreator:
    store: Store = create_autospec(Store)
    sample: Sample = create_autospec(Sample, internal_id=nextflow_sample_id)
    case: Case = create_autospec(Case, internal_id=nextflow_case_id, samples=[sample])
    store.get_case_by_internal_id_strict = Mock(return_value=case)
    return TomteSampleSheetCreator(
        store=store,
        housekeeper_api=mock_housekeeper_for_nf_sample_sheet,
    )


@pytest.fixture
def trana_sample_sheet_creator(
    mock_housekeeper_for_trana_sample_sheet: HousekeeperAPI,
    nextflow_case_id: str,
    nextflow_sample_id: str,
    trana_control_sample_id: str,
) -> TranaSampleSheetCreator:
    store: Store = create_autospec(Store)
    sample: Sample = create_autospec(
        Sample, internal_id=nextflow_sample_id, is_negative_control=False, control=None
    )
    control_sample: Sample = create_autospec(
        Sample,
        internal_id=trana_control_sample_id,
        is_negative_control=True,
        control=ControlOptions.NEGATIVE,
    )
    sample.name = nextflow_sample_id
    control_sample.name = "control_sample"
    case: Case = create_autospec(
        Case, internal_id=nextflow_case_id, samples=[sample, control_sample]
    )
    store.get_case_by_internal_id_strict = Mock(return_value=case)
    return TranaSampleSheetCreator(
        store=store,
        housekeeper_api=mock_housekeeper_for_trana_sample_sheet,
    )
