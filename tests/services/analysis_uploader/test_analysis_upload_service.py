from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from pyfakefs.fake_filesystem import FakeFilesystem
from pytest_mock import MockerFixture
from sqlalchemy.orm import Query

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.scout.scoutapi import ScoutAPI
from cg.apps.tb.api import TrailblazerAPI
from cg.apps.tb.models import TrailblazerAnalysis
from cg.constants import DataDelivery
from cg.constants.constants import Workflow
from cg.constants.housekeeper_tags import SequencingFileTag
from cg.constants.priority import Priority, TrailblazerPriority
from cg.constants.tb import AnalysisType
from cg.exc import MissingFilesError, MissingUploadKeysError
from cg.models.cg_config import CGConfig
from cg.services.analysis_uploader import analysis_upload_service
from cg.services.analysis_uploader.analysis_upload_service import os as upload_os
from cg.services.analysis_uploader.factories.scout_load_config_creator_factory import (
    ScoutLoadConfigCreatorFactory,
)
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.oncoflow_scout_load_config_creator import (
    OncoflowScoutLoadConfigCreator,
)
from cg.services.deliver_files.rsync.service import DeliveryRsyncService
from cg.store.models import Analysis, Case, Customer, Order, Sample, UploadKeys
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


@pytest.mark.freeze_time
def test_upload_results_no_upload_keys(mocker: MockerFixture):
    # GIVEN a store without upload keys for the analysis
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(return_value=[])

    # GIVEN a HousekeeperAPI
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)

    # GIVEN a spy on link
    link_spy = mocker.spy(upload_os, "link")

    # GIVEN an rsync service
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # GIVEN a CG Config
    cg_config = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )

    # WHEN uploading the results
    # THEN a MissingUploadKeysError should be raised
    with pytest.raises(MissingUploadKeysError):
        analysis_upload_service.upload_results(
            analysis=create_autospec(
                Analysis,
                id=1,
                case_internal_id="case_1",
                data_delivery=DataDelivery.FASTQ_ANALYSIS,
            ),
            cg_config=cg_config,
        )

    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN Housekeeper is not called
    housekeeper_api.as_mock.files.assert_not_called()

    # THEN link is not called
    link_spy.assert_not_called()

    # THEN there is no rsync
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()

    # THEN no Trailblazer request was made
    trailblazer_api.as_mock.add_pending_analysis.assert_not_called()
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_not_called()


@pytest.mark.freeze_time
def test_upload_results_analysis(fs: FakeFilesystem):
    # GIVEN an analysis ready to be uploaded
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    sample: Sample = create_autospec(Sample)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        priority=Priority.priority,
        samples=[sample],
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=DataDelivery.ANALYSIS_FILES,
        housekeeper_version_id=123666,
        order=order,
        order_id=12,
        trailblazer_id=53,
    )

    # GIVEN HK files
    file_one: File = create_autospec(File, full_path="/path/to/file_one")
    fs.create_file("/path/to/file_one")
    file_two: File = create_autospec(File, full_path="/path/to/file_two")
    fs.create_file("/path/to/file_two")

    # GIVEN a HousekeeperAPI
    housekeeper_api: HousekeeperAPI = create_autospec(HousekeeperAPI)
    file_query: Query = create_autospec(Query)
    file_query.all = Mock(return_value=[file_one, file_two])
    housekeeper_api.files = Mock(return_value=file_query)

    # GIVEN a StatusDB with the upload keys for the files
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(
        return_value=[
            create_autospec(UploadKeys, file_type="file-type-1"),
            create_autospec(UploadKeys, file_type="file-type-2"),
        ]
    )

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    trailblazer_api.as_type.add_pending_analysis = Mock(
        return_value=create_autospec(TrailblazerAnalysis, id=1)
    )

    # GIVEN an DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )
    rsync_service.as_type.run_rsync_for_analysis = Mock(return_value=93)

    # GIVEN a CG Config
    cg_config = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )

    # WHEN uploading the analysis results
    analysis_upload_service.upload_results(
        analysis=analysis,
        cg_config=cg_config,
    )
    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN the case_delivery_directory should have been created
    assert Path("base/delivery/path/cust000/inbox/123456/test-case").exists()

    # THEN the expected files were linked to the customer directory
    assert Path("base/delivery/path/cust000/inbox/123456/test-case/file_one").exists()
    assert Path("base/delivery/path/cust000/inbox/123456/test-case/file_two").exists()

    # THEN we query housekeeper with the correct parameters
    housekeeper_api.files.assert_called_once_with(
        file_types=["file-type-1", "file-type-2"], version=123666
    )

    # THEN the files were submitted to be rsynced to the delivery server
    rsync_service.as_mock.run_rsync_for_analysis.assert_called_once_with(
        analysis=analysis,
        folders_to_deliver={Path("base/delivery/path/cust000/inbox/123456/test-case")},
    )

    # THEN an RSYNC "analysis" should have been created in Trailblazer
    trailblazer_api.as_mock.add_pending_analysis.assert_called_once_with(
        case_id="case_1_rsync",
        analysis_type=AnalysisType.OTHER,
        config_path="",
        order_id=12,
        out_dir="/path/to/rsync/log/dir",
        priority=TrailblazerPriority.HIGH,
        workflow=Workflow.RSYNC,
        ticket="123456",
    )

    # THEN the upload job was added to the RSYNC "analysis" in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=1, slurm_id=93)

    # THEN the upload job was added to the case analysis in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=53, slurm_id=93)

    # THEN uploaded_at should not be set, since the customer inbox delivery is still running
    status_db.as_mock.update_analysis_uploaded_at.assert_not_called()


@pytest.mark.parametrize(
    "data_delivery_type",
    [
        DataDelivery.FASTQ,
        DataDelivery.BAM,
    ],
)
@pytest.mark.freeze_time
def test_upload_results_raw_data_fastq(
    fs: FakeFilesystem, data_delivery_type: DataDelivery
) -> None:
    # GIVEN an analysis ready to be uploaded
    sample_1: Sample = create_autospec(Sample, internal_id="sample_1_internal_id")
    sample_1.name = "sample-1-name"
    sample_2: Sample = create_autospec(Sample, internal_id="sample_2_internal_id")
    sample_2.name = "sample-2-name"
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        priority=Priority.priority,
        samples=[sample_1, sample_2],
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=data_delivery_type,
        housekeeper_version_id=123666,
        order=order,
        order_id=12,
        trailblazer_id=53,
    )

    # GIVEN HK fastq files
    fastq_file_1_for_sample_1: File = create_autospec(
        File, full_path="/path/to/sample_1/sample_1_internal_id_fastq_file_r1.gz"
    )
    fs.create_file("/path/to/sample_1/sample_1_internal_id_fastq_file_r1.gz")

    fastq_file_2_for_sample_1: File = create_autospec(
        File, full_path="/path/to/sample_1/sample_1_internal_id_fastq_file_r2.gz"
    )
    fs.create_file("/path/to/sample_1/sample_1_internal_id_fastq_file_r2.gz")

    fastq_file_1_for_sample_2: File = create_autospec(
        File, full_path="/path/to/sample_2/sample_2_internal_id_fastq_file_r1.gz"
    )
    fs.create_file("/path/to/sample_2/sample_2_internal_id_fastq_file_r1.gz")

    fastq_file_2_for_sample_2: File = create_autospec(
        File, full_path="/path/to/sample_2/sample_2_internal_id_fastq_file_r2.gz"
    )
    fs.create_file("/path/to/sample_2/sample_2_internal_id_fastq_file_r2.gz")

    # GIVEN a HousekeeperAPI
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    sample_1_fastq_file_query: Query = create_autospec(Query)
    sample_1_fastq_file_query.all = Mock(
        return_value=[fastq_file_1_for_sample_1, fastq_file_2_for_sample_1]
    )
    sample_1_bam_file_query: Query = create_autospec(Query)
    sample_1_bam_file_query.all = Mock(return_value=[])

    sample_2_fastq_file_query: Query = create_autospec(Query)
    sample_2_fastq_file_query.all = Mock(
        return_value=[fastq_file_1_for_sample_2, fastq_file_2_for_sample_2]
    )
    sample_2_bam_file_query: Query = create_autospec(Query)
    sample_2_bam_file_query.all = Mock(return_value=[])
    housekeeper_api.as_type.get_files = Mock(
        side_effect=[
            sample_1_fastq_file_query,
            sample_1_bam_file_query,
            sample_2_fastq_file_query,
            sample_2_bam_file_query,
        ]
    )

    # GIVEN a StatusDB with the upload keys for the files
    status_db: TypedMock[Store] = create_typed_mock(Store)

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    trailblazer_api.as_type.add_pending_analysis = Mock(
        return_value=create_autospec(TrailblazerAnalysis, id=1)
    )

    # GIVEN an DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )
    rsync_service.as_type.run_rsync_for_analysis = Mock(return_value=93)

    # GIVEN a CG Config
    cg_config = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )

    # WHEN uploading the analysis results and raw data
    analysis_upload_service.upload_results(
        analysis=analysis,
        cg_config=cg_config,
    )
    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN the case_delivery_directory should not have been created
    assert not Path("base/delivery/path/cust000/inbox/123456/test-case").exists()

    # THEN we query housekeeper with the correct parameters
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_1_internal_id", tags=[SequencingFileTag.FASTQ]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_1_internal_id", tags=[SequencingFileTag.BAM]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_2_internal_id", tags=[SequencingFileTag.FASTQ]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_2_internal_id", tags=[SequencingFileTag.BAM]
    )

    # THEN the sample directories should have been created
    assert Path(
        "base/delivery/path/cust000/inbox/123456/sample-1-name/sample-1-name_fastq_file_r1.gz"
    ).exists()
    assert Path(
        "base/delivery/path/cust000/inbox/123456/sample-1-name/sample-1-name_fastq_file_r2.gz"
    ).exists()
    assert Path(
        "base/delivery/path/cust000/inbox/123456/sample-2-name/sample-2-name_fastq_file_r1.gz"
    ).exists()
    assert Path(
        "base/delivery/path/cust000/inbox/123456/sample-2-name/sample-2-name_fastq_file_r2.gz"
    ).exists()

    # THEN the files were submitted to be rsynced to the delivery server
    rsync_service.as_mock.run_rsync_for_analysis.assert_called_once_with(
        analysis=analysis,
        folders_to_deliver={
            Path("base/delivery/path/cust000/inbox/123456/sample-1-name"),
            Path("base/delivery/path/cust000/inbox/123456/sample-2-name"),
        },
    )

    # THEN an RSYNC "analysis" should have been created in Trailblazer
    trailblazer_api.as_mock.add_pending_analysis.assert_called_once_with(
        case_id="case_1_rsync",
        analysis_type=AnalysisType.OTHER,
        config_path="",
        order_id=12,
        out_dir="/path/to/rsync/log/dir",
        priority=TrailblazerPriority.HIGH,
        workflow=Workflow.RSYNC,
        ticket="123456",
    )

    # THEN the upload job was added to the RSYNC "analysis" in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=1, slurm_id=93)

    # THEN the upload job was added to the case analysis in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=53, slurm_id=93)

    # THEN uploaded_at should not be set, since the customer inbox delivery is still running
    status_db.as_mock.update_analysis_uploaded_at.assert_not_called()


@pytest.mark.parametrize(
    "data_delivery_type",
    [
        DataDelivery.FASTQ,
        DataDelivery.BAM,
    ],
)
@pytest.mark.freeze_time
def test_upload_results_raw_data_bam(fs: FakeFilesystem, data_delivery_type: DataDelivery) -> None:
    # TODO: Should we raise and error when DataDelivery is BAM but no bam files were found?
    # GIVEN an analysis ready to be uploaded
    sample_1: Sample = create_autospec(Sample, internal_id="sample_1_internal_id")
    sample_1.name = "sample-1-name"
    sample_2: Sample = create_autospec(Sample, internal_id="sample_2_internal_id")
    sample_2.name = "sample-2-name"
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        priority=Priority.priority,
        samples=[sample_1, sample_2],
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=data_delivery_type,
        housekeeper_version_id=123666,
        order=order,
        order_id=12,
        trailblazer_id=53,
    )

    # GIVEN HK bam files
    bam_file_for_sample_1: File = create_autospec(
        File, full_path="/path/to/sample_1/sample_1_internal_id_bam_file.bam"
    )
    fs.create_file("/path/to/sample_1/sample_1_internal_id_bam_file.bam")

    bam_file_for_sample_2: File = create_autospec(
        File, full_path="/path/to/sample_2/sample_2_internal_id_bam_file.bam"
    )
    fs.create_file("/path/to/sample_2/sample_2_internal_id_bam_file.bam")

    # GIVEN a HousekeeperAPI
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    sample_1_fastq_file_query: Query = create_autospec(Query)
    sample_1_fastq_file_query.all = Mock(return_value=[])
    sample_1_bam_file_query: Query = create_autospec(Query)
    sample_1_bam_file_query.all = Mock(return_value=[bam_file_for_sample_1])

    sample_2_fastq_file_query: Query = create_autospec(Query)
    sample_2_fastq_file_query.all = Mock(return_value=[])
    sample_2_bam_file_query: Query = create_autospec(Query)
    sample_2_bam_file_query.all = Mock(return_value=[bam_file_for_sample_2])
    housekeeper_api.as_type.get_files = Mock(
        side_effect=[
            sample_1_fastq_file_query,
            sample_1_bam_file_query,
            sample_2_fastq_file_query,
            sample_2_bam_file_query,
        ]
    )

    # GIVEN a StatusDB with the upload keys for the files
    status_db: TypedMock[Store] = create_typed_mock(Store)

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    trailblazer_api.as_type.add_pending_analysis = Mock(
        return_value=create_autospec(TrailblazerAnalysis, id=1)
    )

    # GIVEN an DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )
    rsync_service.as_type.run_rsync_for_analysis = Mock(return_value=93)

    # GIVEN a CG Config
    cg_config = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )

    # WHEN uploading the analysis results and raw data
    analysis_upload_service.upload_results(
        analysis=analysis,
        cg_config=cg_config,
    )
    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN the case_delivery_directory should not have been created
    assert not Path("base/delivery/path/cust000/inbox/123456/test-case").exists()

    # THEN we query housekeeper with the correct parameters
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_1_internal_id", tags=[SequencingFileTag.FASTQ]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_1_internal_id", tags=[SequencingFileTag.BAM]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_2_internal_id", tags=[SequencingFileTag.FASTQ]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_2_internal_id", tags=[SequencingFileTag.BAM]
    )

    # THEN the bam files should have been linked to the sample directories
    assert Path(
        "base/delivery/path/cust000/inbox/123456/sample-1-name/sample-1-name_bam_file.bam"
    ).exists()
    assert Path(
        "base/delivery/path/cust000/inbox/123456/sample-2-name/sample-2-name_bam_file.bam"
    ).exists()

    # THEN the files were submitted to be rsynced to the delivery server
    rsync_service.as_mock.run_rsync_for_analysis.assert_called_once_with(
        analysis=analysis,
        folders_to_deliver={
            Path("base/delivery/path/cust000/inbox/123456/sample-1-name"),
            Path("base/delivery/path/cust000/inbox/123456/sample-2-name"),
        },
    )

    # THEN an RSYNC "analysis" should have been created in Trailblazer
    trailblazer_api.as_mock.add_pending_analysis.assert_called_once_with(
        case_id="case_1_rsync",
        analysis_type=AnalysisType.OTHER,
        config_path="",
        order_id=12,
        out_dir="/path/to/rsync/log/dir",
        priority=TrailblazerPriority.HIGH,
        workflow=Workflow.RSYNC,
        ticket="123456",
    )

    # THEN the upload job was added to the RSYNC "analysis" in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=1, slurm_id=93)

    # THEN the upload job was added to the case analysis in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=53, slurm_id=93)

    # THEN uploaded_at should not be set, since the customer inbox delivery is still running
    status_db.as_mock.update_analysis_uploaded_at.assert_not_called()


@pytest.mark.parametrize(
    "data_delivery_type",
    [
        DataDelivery.FASTQ_ANALYSIS,
        DataDelivery.RAW_DATA_ANALYSIS,
    ],
)
@pytest.mark.freeze_time
def test_upload_results_raw_data_and_analysis(
    fs: FakeFilesystem, data_delivery_type: DataDelivery
) -> None:
    # GIVEN an analysis ready to be uploaded
    sample_1: Sample = create_autospec(Sample, internal_id="sample_1")
    sample_1.name = "sample-1-name"
    sample_2: Sample = create_autospec(Sample, internal_id="sample_2")
    sample_2.name = "sample-2-name"
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        priority=Priority.priority,
        samples=[sample_1, sample_2],
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=data_delivery_type,
        housekeeper_version_id=123666,
        order=order,
        order_id=12,
        trailblazer_id=53,
    )

    # GIVEN HK analyses files
    file_one: File = create_autospec(File, full_path="/path/to/file_one")
    fs.create_file("/path/to/file_one")
    file_two: File = create_autospec(File, full_path="/path/to/file_two")
    fs.create_file("/path/to/file_two")

    # GIVEN HK fastq files
    fastq_file_1_for_sample_1: File = create_autospec(
        File, full_path="/path/to/sample_1/fastq_file_r1.gz"
    )
    fs.create_file("/path/to/sample_1/fastq_file_r1.gz")
    fastq_file_2_for_sample_1: File = create_autospec(
        File, full_path="/path/to/sample_1/fastq_file_r2.gz"
    )
    fs.create_file("/path/to/sample_1/fastq_file_r2.gz")
    fastq_file_1_for_sample_2: File = create_autospec(
        File, full_path="/path/to/sample_2/fastq_file_r1.gz"
    )
    fs.create_file("/path/to/sample_2/fastq_file_r1.gz")
    fastq_file_2_for_sample_2: File = create_autospec(
        File, full_path="/path/to/sample_2/fastq_file_r2.gz"
    )
    fs.create_file("/path/to/sample_2/fastq_file_r2.gz")

    # GIVEN a HousekeeperAPI
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    analysis_file_query: Query = create_autospec(Query)
    analysis_file_query.all = Mock(return_value=[file_one, file_two])
    housekeeper_api.as_type.files = Mock(return_value=analysis_file_query)
    sample_1_fastq_file_query: Query = create_autospec(Query)
    sample_1_fastq_file_query.all = Mock(
        return_value=[fastq_file_1_for_sample_1, fastq_file_2_for_sample_1]
    )
    sample_1_bam_file_query: Query = create_autospec(Query)
    sample_1_bam_file_query.all = Mock(return_value=[])

    sample_2_fastq_file_query: Query = create_autospec(Query)
    sample_2_fastq_file_query.all = Mock(
        return_value=[fastq_file_1_for_sample_2, fastq_file_2_for_sample_2]
    )
    sample_2_bam_file_query: Query = create_autospec(Query)
    sample_2_bam_file_query.all = Mock(return_value=[])
    housekeeper_api.as_type.get_files = Mock(
        side_effect=[
            sample_1_fastq_file_query,
            sample_1_bam_file_query,
            sample_2_fastq_file_query,
            sample_2_bam_file_query,
        ]
    )

    # GIVEN a StatusDB with the upload keys for the files
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(
        return_value=[
            create_autospec(UploadKeys, file_type="file-type-1"),
            create_autospec(UploadKeys, file_type="file-type-2"),
        ]
    )

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    trailblazer_api.as_type.add_pending_analysis = Mock(
        return_value=create_autospec(TrailblazerAnalysis, id=1)
    )

    # GIVEN an DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )
    rsync_service.as_type.run_rsync_for_analysis = Mock(return_value=93)

    # GIVEN a CG Config
    cg_config = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )

    # WHEN uploading the analysis results and raw data
    analysis_upload_service.upload_results(analysis=analysis, cg_config=cg_config)
    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN the case_delivery_directory should have been created
    assert Path("base/delivery/path/cust000/inbox/123456/test-case").exists()

    # THEN the expected files were linked to the customer directory
    assert Path("base/delivery/path/cust000/inbox/123456/test-case/file_one").exists()
    assert Path("base/delivery/path/cust000/inbox/123456/test-case/file_two").exists()

    # THEN we query housekeeper with the correct parameters
    housekeeper_api.as_mock.files.assert_called_once_with(
        file_types=["file-type-1", "file-type-2"], version=123666
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_1", tags=[SequencingFileTag.FASTQ]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_1", tags=[SequencingFileTag.BAM]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_2", tags=[SequencingFileTag.FASTQ]
    )
    housekeeper_api.as_mock.get_files.assert_any_call(
        bundle="sample_2", tags=[SequencingFileTag.BAM]
    )

    # THEN the files were submitted to be rsynced to the delivery server
    rsync_service.as_mock.run_rsync_for_analysis.assert_called_once_with(
        analysis=analysis,
        folders_to_deliver={
            Path("base/delivery/path/cust000/inbox/123456/test-case"),
            Path("base/delivery/path/cust000/inbox/123456/sample-1-name"),
            Path("base/delivery/path/cust000/inbox/123456/sample-2-name"),
        },
    )

    # THEN an RSYNC "analysis" should have been created in Trailblazer
    trailblazer_api.as_mock.add_pending_analysis.assert_called_once_with(
        case_id="case_1_rsync",
        analysis_type=AnalysisType.OTHER,
        config_path="",
        order_id=12,
        out_dir="/path/to/rsync/log/dir",
        priority=TrailblazerPriority.HIGH,
        workflow=Workflow.RSYNC,
        ticket="123456",
    )

    # THEN the upload job was added to the RSYNC "analysis" in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=1, slurm_id=93)

    # THEN the upload job was added to the case analysis in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=53, slurm_id=93)

    # THEN uploaded_at should not be set, since the customer inbox delivery is still running
    status_db.as_mock.update_analysis_uploaded_at.assert_not_called()


def test_upload_results_not_implemented_error():
    # GIVEN an analysis with data delivery type that is not implemented
    analysis: Analysis = create_autospec(Analysis, data_delivery=DataDelivery.FASTQ_QC)

    # GIVEN an DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )

    # WHEN uploading the results
    # THEN a NotImplementedError is raised
    with pytest.raises(NotImplementedError):
        analysis_upload_service.upload_results(
            analysis=analysis,
            cg_config=create_autospec(
                CGConfig,
                delivery_path=Path("base/delivery/path"),
                delivery_rsync_service=rsync_service,
            ),
        )

    # THEN the rsync service should not have been called
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()


@pytest.mark.freeze_time
def test_upload_results_scout_upload(fs: FakeFilesystem, mocker: MockerFixture):

    # GIVEN an analysis with scout delivery
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        data_delivery=DataDelivery.SCOUT,
        workflow=Workflow.ONCOFLOW,
        completed_at=datetime.now(),
    )

    # GIVEN a status_db
    status_db: TypedMock[Store] = create_typed_mock(Store)

    # GIVEN mocked ScoutLoadConfigCreatorFactories
    factory: ScoutLoadConfigCreatorFactory = create_autospec(ScoutLoadConfigCreatorFactory)
    scout_config_creator: TypedMock[OncoflowScoutLoadConfigCreator] = create_typed_mock(
        OncoflowScoutLoadConfigCreator
    )
    scout_config_creator.as_type.create_file = Mock(return_value=Path("path/to/scout_config.yaml"))
    factory.get_scout_load_config_creator = Mock(return_value=scout_config_creator.as_type)
    scout_load_factory_mock = mocker.patch.object(
        analysis_upload_service, "ScoutLoadConfigCreatorFactory", return_value=factory
    )

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # GIVEN a CG config and Scout API
    cg_config: CGConfig = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )
    scout_api: TypedMock[ScoutAPI] = create_typed_mock(ScoutAPI)
    cg_config.get_scout_api = Mock(return_value=scout_api.as_type)

    # WHEN uploading results
    analysis_upload_service.upload_results(
        analysis=analysis,
        cg_config=cg_config,
    )

    # THEN we should have instantiated the ScoutLoadConfiguratorFactory
    scout_load_factory_mock.assert_called_once_with(cg_config)

    # THEN we should have got the correct scout load config file creator
    factory.get_scout_load_config_creator.assert_called_once_with(Workflow.ONCOFLOW)

    # THEN we should have created the Scout load config file
    scout_config_creator.as_mock.create_file.assert_called_once_with(analysis)

    # THEN scout should have been called with the created file
    scout_api.as_mock.upload.assert_called_once_with(
        scout_load_config=Path("path/to/scout_config.yaml")
    )

    # THEN uploaded_at should have been set, since this analysis only includes scout upload
    status_db.as_mock.update_analysis_uploaded_at.assert_called_once_with(
        analysis_id=1,
        uploaded_at=datetime.now(),
    )

    # THEN no customer inbox delivery directory was created
    assert not Path("base/delivery/path").exists()

    # THEN there is no rsync
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()

    # THEN no Trailblazer request was made
    trailblazer_api.as_mock.add_pending_analysis.assert_not_called()
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_not_called()


@pytest.mark.freeze_time
def test_upload_results_scout_and_customer_inbox_upload(fs: FakeFilesystem, mocker: MockerFixture):
    # GIVEN an analysis with analysis files and Scout delivery
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        priority=Priority.priority,
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=DataDelivery.ANALYSIS_SCOUT,
        housekeeper_version_id=123666,
        order=order,
        order_id=12,
        trailblazer_id=53,
        workflow=Workflow.ONCOFLOW,
    )

    # GIVEN HK analysis files
    file_one: File = create_autospec(File, full_path="/path/to/file_one")
    fs.create_file("/path/to/file_one")

    # GIVEN a HousekeeperAPI
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    file_query: Query = create_autospec(Query)
    file_query.all = Mock(return_value=[file_one])
    housekeeper_api.as_type.files = Mock(return_value=file_query)

    # GIVEN a StatusDB with upload keys for the customer inbox files
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(
        return_value=[create_autospec(UploadKeys, file_type="file-type-1")]
    )

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    trailblazer_api.as_type.add_pending_analysis = Mock(
        return_value=create_autospec(TrailblazerAnalysis, id=1)
    )

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )
    rsync_service.as_type.run_rsync_for_analysis = Mock(return_value=93)

    # GIVEN a mocked ScoutLoadConfigCreatorFactory
    factory: ScoutLoadConfigCreatorFactory = create_autospec(ScoutLoadConfigCreatorFactory)
    scout_config_creator: TypedMock[OncoflowScoutLoadConfigCreator] = create_typed_mock(
        OncoflowScoutLoadConfigCreator
    )
    scout_config_creator.as_type.create_file = Mock(return_value=Path("path/to/scout_config.yaml"))
    factory.get_scout_load_config_creator = Mock(return_value=scout_config_creator.as_type)
    mocker.patch.object(
        analysis_upload_service, "ScoutLoadConfigCreatorFactory", return_value=factory
    )

    # GIVEN a CG config and Scout API
    cg_config: CGConfig = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )
    scout_api: TypedMock[ScoutAPI] = create_typed_mock(ScoutAPI)
    cg_config.get_scout_api = Mock(return_value=scout_api.as_type)

    # WHEN uploading results
    analysis_upload_service.upload_results(analysis=analysis, cg_config=cg_config)

    # THEN the analysis files were linked to the customer inbox
    assert Path("base/delivery/path/cust000/inbox/123456/test-case/file_one").exists()

    # THEN the case delivery directory was submitted to be rsynced to the delivery server
    rsync_service.as_mock.run_rsync_for_analysis.assert_called_once_with(
        analysis=analysis,
        folders_to_deliver={Path("base/delivery/path/cust000/inbox/123456/test-case")},
    )

    # THEN the Scout load config was created and uploaded to Scout
    scout_config_creator.as_mock.create_file.assert_called_once_with(analysis)
    scout_api.as_mock.upload.assert_called_once_with(
        scout_load_config=Path("path/to/scout_config.yaml")
    )

    # THEN uploaded_at should not be set, since the customer inbox delivery is still running
    status_db.as_mock.update_analysis_uploaded_at.assert_not_called()


def test_upload_results_analysis_missing_files(fs: FakeFilesystem):
    # GIVEN an analysis with analysis files delivery
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(Case, customer=customer, internal_id="case_1")
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=DataDelivery.ANALYSIS_FILES,
        housekeeper_version_id=123666,
        order=order,
    )

    # GIVEN a HousekeeperAPI without files for the upload keys
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    file_query: Query = create_autospec(Query)
    file_query.all = Mock(return_value=[])
    housekeeper_api.as_type.files = Mock(return_value=file_query)

    # GIVEN a StatusDB with upload keys for the customer inbox files
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(
        return_value=[create_autospec(UploadKeys, file_type="file-type-1")]
    )

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # GIVEN a CG config
    cg_config: CGConfig = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
    )

    # WHEN uploading the results
    # THEN a MissingFilesError is raised
    with pytest.raises(MissingFilesError):
        analysis_upload_service.upload_results(analysis=analysis, cg_config=cg_config)

    # THEN there is no rsync
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()


def test_upload_results_raw_data_missing_files(fs: FakeFilesystem):
    # GIVEN an analysis with raw data delivery
    sample: Sample = create_autospec(Sample, internal_id="sample_1")
    sample.name = "sample-1-name"
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(Case, customer=customer, internal_id="case_1", samples=[sample])
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        data_delivery=DataDelivery.FASTQ,
        order=order,
    )

    # GIVEN a HousekeeperAPI without fastq or bam files for the sample
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)
    empty_query: Query = create_autospec(Query)
    empty_query.all = Mock(return_value=[])
    housekeeper_api.as_type.get_files = Mock(return_value=empty_query)

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # GIVEN a CG config
    cg_config: CGConfig = create_autospec(
        CGConfig,
        delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        delivery_rsync_service=rsync_service.as_type,
        status_db=create_typed_mock(Store).as_type,
    )

    # WHEN uploading the results
    # THEN a MissingFilesError is raised
    with pytest.raises(MissingFilesError):
        analysis_upload_service.upload_results(analysis=analysis, cg_config=cg_config)

    # THEN there is no rsync
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()
