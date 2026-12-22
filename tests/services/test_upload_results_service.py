from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from pyfakefs.fake_filesystem import FakeFilesystem
from pytest_mock import MockerFixture
from sqlalchemy.orm import Query

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.tb.api import TrailblazerAPI
from cg.apps.tb.models import TrailblazerAnalysis
from cg.constants.constants import Workflow
from cg.constants.priority import Priority, TrailblazerPriority
from cg.constants.tb import AnalysisType
from cg.exc import MissingFilesError, MissingUploadKeysError
from cg.services import upload_results_service
from cg.services.deliver_files.rsync.service import DeliveryRsyncService
from cg.services.upload_results_service import os as upload_os
from cg.store.models import Analysis, Case, Customer, Order, UploadKeys
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


@pytest.mark.freeze_time
def test_upload_results_trana(fs: FakeFilesystem):
    # GIVEN an analysis ready to be uploaded
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case, customer=customer, internal_id="case_1", priority=Priority.priority
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        housekeeper_version_id=123666,
        order=order,
        order_id=12,
        trailblazer_id=53,
        workflow=Workflow.TRANA_16S,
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

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(
        DeliveryRsyncService, log_dir=Path("/path/to/rsync/log/dir")
    )
    rsync_service.as_type.run_rsync_for_analysis = Mock(return_value=93)

    # WHEN uploading the Trana results
    upload_results_service.upload_results(
        analysis=analysis,
        base_delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api,
        rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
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

    # THEN the upload job was added to the Trana-16s analysis in Trailblazer
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_any_call(analysis_id=53, slurm_id=93)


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

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # WHEN uploading the results
    # THEN a MissingUploadKeysError should be raised
    with pytest.raises(MissingUploadKeysError):
        upload_results_service.upload_results(
            analysis=create_autospec(Analysis, id=1, case_internal_id="case_1"),
            base_delivery_path=Path("base/delivery/path"),
            housekeeper_api=housekeeper_api.as_type,
            rsync_service=rsync_service.as_type,
            status_db=status_db.as_type,
            trailblazer_api=trailblazer_api.as_type,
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
def test_upload_results_case_does_not_need_upload_to_customer_inbox(fs: FakeFilesystem):
    # GIVEN a case that does not need its analysis uploaded to the customer inbox
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        needs_analysis_uploaded_to_customer_inbox=False,
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis, id=1, case=case, case_internal_id="case_1", order=order
    )

    # GIVEN a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)

    # GIVEN a HousekeeperAPI
    housekeeper_api: TypedMock[HousekeeperAPI] = create_typed_mock(HousekeeperAPI)

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # WHEN uploading the results
    upload_results_service.upload_results(
        analysis=analysis,
        base_delivery_path=Path("base/delivery/path"),
        housekeeper_api=housekeeper_api.as_type,
        rsync_service=rsync_service.as_type,
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
    )

    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN no case delivery directory should have been created
    assert not Path("base/delivery/path").exists()

    # THEN no upload keys were fetched and Housekeeper is not called
    status_db.as_mock.get_upload_keys.assert_not_called()
    housekeeper_api.as_mock.files.assert_not_called()

    # THEN there is no rsync
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()

    # THEN no Trailblazer request was made
    trailblazer_api.as_mock.add_pending_analysis.assert_not_called()
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_not_called()


@pytest.mark.freeze_time
def test_upload_results_no_files_in_housekeeper(fs: FakeFilesystem, mocker: MockerFixture):
    # GIVEN an analysis ready to be uploaded
    customer: Customer = create_autospec(Customer, internal_id="cust000")
    order: Order = create_autospec(Order, ticket_id=123456)
    case: Case = create_autospec(
        Case,
        customer=customer,
        internal_id="case_1",
        needs_analysis_uploaded_to_customer_inbox=True,
    )
    case.name = "test-case"
    analysis: Analysis = create_autospec(
        Analysis,
        id=1,
        case=case,
        case_internal_id="case_1",
        housekeeper_version_id=123666,
        order=order,
        workflow=Workflow.TRANA_16S,
    )

    # GIVEN a StatusDB with upload keys for the workflow
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_upload_keys = Mock(
        return_value=[
            create_autospec(UploadKeys, file_type="file-type-1"),
            create_autospec(UploadKeys, file_type="file-type-2"),
        ]
    )

    # GIVEN a HousekeeperAPI without any files for those upload keys
    housekeeper_api: HousekeeperAPI = create_autospec(HousekeeperAPI)
    file_query: Query = create_autospec(Query)
    file_query.all = Mock(return_value=[])
    housekeeper_api.files = Mock(return_value=file_query)

    # GIVEN a TrailblazerAPI
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)

    # GIVEN a spy on link
    link_spy = mocker.spy(upload_os, "link")

    # GIVEN a DeliveryRsyncService
    rsync_service: TypedMock[DeliveryRsyncService] = create_typed_mock(DeliveryRsyncService)

    # WHEN uploading the results
    # THEN a MissingFilesError should be raised
    with pytest.raises(MissingFilesError):
        upload_results_service.upload_results(
            analysis=analysis,
            base_delivery_path=Path("base/delivery/path"),
            housekeeper_api=housekeeper_api,
            rsync_service=rsync_service.as_type,
            status_db=status_db.as_type,
            trailblazer_api=trailblazer_api.as_type,
        )

    # THEN the analysis uploaded_started_at should be set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN we query housekeeper with the correct parameters
    housekeeper_api.files.assert_called_once_with(
        file_types=["file-type-1", "file-type-2"], version=123666
    )

    # THEN the case delivery directory was created but is empty
    case_delivery_directory = Path("base/delivery/path/cust000/inbox/123456/test-case")
    assert case_delivery_directory.exists()
    assert not any(case_delivery_directory.iterdir())

    # THEN link is not called
    link_spy.assert_not_called()

    # THEN there is no rsync
    rsync_service.as_mock.run_rsync_for_analysis.assert_not_called()

    # THEN no Trailblazer request was made
    trailblazer_api.as_mock.add_pending_analysis.assert_not_called()
    trailblazer_api.as_mock.add_upload_job_to_analysis.assert_not_called()
