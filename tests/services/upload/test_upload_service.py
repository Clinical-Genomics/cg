from datetime import datetime
from unittest.mock import Mock, call, create_autospec

import pytest

from cg.apps.tb.api import TrailblazerAPI
from cg.exc import AnalysisAlreadyUploadedError
from cg.services.upload.upload_service import UploadService
from cg.services.upload.uploader import UploadDestination, Uploader
from cg.store.models import Analysis
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def create_uploader(
    destination: UploadDestination, should_upload: bool, sets_uploaded_at: bool = False
) -> Uploader:
    uploader: Uploader = create_autospec(Uploader, instance=True)
    uploader.destination = destination
    uploader.sets_uploaded_at = sets_uploaded_at
    uploader.should_upload = Mock(return_value=should_upload)
    return uploader


@pytest.mark.freeze_time
def test_upload_runs_applicable_uploaders_in_order_and_sets_uploaded_at():
    # GIVEN an analysis that has not been uploaded
    analysis: Analysis = create_autospec(Analysis, id=1, trailblazer_id=7, uploaded_at=None)

    # GIVEN uploaders where only Scout and GENS apply, and none sets uploaded_at itself
    manager = Mock()
    scout = create_uploader(UploadDestination.SCOUT, should_upload=True)
    inbox = create_uploader(
        UploadDestination.CUSTOMER_INBOX, should_upload=False, sets_uploaded_at=True
    )
    gens = create_uploader(UploadDestination.GENS, should_upload=True)
    manager.attach_mock(scout.upload, "scout")
    manager.attach_mock(gens.upload, "gens")

    # GIVEN an upload service
    status_db: TypedMock[Store] = create_typed_mock(Store)
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    service = UploadService(
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api.as_type,
        uploaders=[scout, gens, inbox],
    )

    # WHEN uploading
    service.upload(analysis=analysis, re_upload=False)

    # THEN upload_started_at is set
    status_db.as_mock.update_analysis_upload_started_at.assert_called_once_with(
        analysis_id=1, upload_started_at=datetime.now()
    )

    # THEN the applicable uploaders ran in the given order and the customer inbox was skipped
    assert manager.mock_calls == [
        call.scout(analysis=analysis, re_upload=False),
        call.gens(analysis=analysis, re_upload=False),
    ]
    inbox.upload.assert_not_called()

    # THEN uploaded_at is set in StatusDB and Trailblazer, since no rsync job will do it
    status_db.as_mock.update_analysis_uploaded_at.assert_called_once_with(
        analysis_id=1, uploaded_at=datetime.now()
    )
    trailblazer_api.as_mock.set_analysis_uploaded.assert_called_once_with(
        analysis_id=7, uploaded_at=datetime.now()
    )


def test_upload_leaves_uploaded_at_to_rsync_job():
    # GIVEN an analysis that has not been uploaded
    analysis: Analysis = create_autospec(Analysis, id=1, uploaded_at=None)

    # GIVEN a customer inbox uploader that applies and sets uploaded_at asynchronously
    inbox = create_uploader(
        UploadDestination.CUSTOMER_INBOX, should_upload=True, sets_uploaded_at=True
    )
    status_db: TypedMock[Store] = create_typed_mock(Store)
    trailblazer_api: TypedMock[TrailblazerAPI] = create_typed_mock(TrailblazerAPI)
    service = UploadService(
        status_db=status_db.as_type, trailblazer_api=trailblazer_api.as_type, uploaders=[inbox]
    )

    # WHEN uploading
    service.upload(analysis=analysis)

    # THEN the uploader ran
    inbox.upload.assert_called_once_with(analysis=analysis, re_upload=False)

    # THEN uploaded_at is not set by the service
    status_db.as_mock.update_analysis_uploaded_at.assert_not_called()
    trailblazer_api.as_mock.set_analysis_uploaded.assert_not_called()


def test_upload_already_uploaded_analysis_raises():
    # GIVEN an analysis that has already been uploaded
    analysis: Analysis = create_autospec(Analysis, id=1, uploaded_at=datetime(2026, 1, 1))
    scout = create_uploader(UploadDestination.SCOUT, should_upload=True)
    status_db: TypedMock[Store] = create_typed_mock(Store)
    service = UploadService(
        status_db=status_db.as_type,
        trailblazer_api=create_autospec(TrailblazerAPI),
        uploaders=[scout],
    )

    # WHEN uploading without re-upload
    # THEN an error is raised and nothing is uploaded
    with pytest.raises(AnalysisAlreadyUploadedError):
        service.upload(analysis=analysis, re_upload=False)
    scout.upload.assert_not_called()
    status_db.as_mock.update_analysis_upload_started_at.assert_not_called()


def test_re_upload_already_uploaded_analysis():
    # GIVEN an analysis that has already been uploaded
    analysis: Analysis = create_autospec(Analysis, id=1, uploaded_at=datetime(2026, 1, 1))
    scout = create_uploader(UploadDestination.SCOUT, should_upload=True)
    service = UploadService(
        status_db=create_autospec(Store),
        trailblazer_api=create_autospec(TrailblazerAPI),
        uploaders=[scout],
    )

    # WHEN re-uploading
    service.upload(analysis=analysis, re_upload=True)

    # THEN the uploader is run with the re-upload flag
    scout.upload.assert_called_once_with(analysis=analysis, re_upload=True)
