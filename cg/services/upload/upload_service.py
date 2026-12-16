import logging
from datetime import datetime

from cg.apps.tb.api import TrailblazerAPI
from cg.exc import AnalysisAlreadyUploadedError
from cg.services.upload.uploader import Uploader
from cg.store.models import Analysis
from cg.store.store import Store

LOG = logging.getLogger(__name__)


class UploadService:
    """Upload the results of an analysis to every destination its data delivery requires.

    The uploaders are run in the given order. Uploaders that depend on the output of others (e.g.
    Scout needs the delivery report) must come after them, and the customer inbox upload must come
    last since its rsync job ships everything and sets uploaded_at when it finishes.
    """

    def __init__(
        self, status_db: Store, trailblazer_api: TrailblazerAPI, uploaders: list[Uploader]
    ):
        self.status_db = status_db
        self.trailblazer_api = trailblazer_api
        self.uploaders = uploaders

    def upload(self, analysis: Analysis, re_upload: bool = False) -> None:
        if analysis.uploaded_at and not re_upload:
            raise AnalysisAlreadyUploadedError(
                f"Analysis {analysis.id} for case {analysis.case_internal_id} was already uploaded "
                f"at {analysis.uploaded_at}. Use the re-upload flag to upload it again."
            )
        uploaders: list[Uploader] = [
            uploader for uploader in self.uploaders if uploader.should_upload(analysis)
        ]
        LOG.info(
            f"Uploading case {analysis.case_internal_id} to: "
            f"{', '.join(uploader.destination for uploader in uploaders) or 'nothing'}"
        )
        self.status_db.update_analysis_upload_started_at(
            analysis_id=analysis.id, upload_started_at=datetime.now()
        )
        for uploader in uploaders:
            uploader.upload(analysis=analysis, re_upload=re_upload)

        if not any(uploader.sets_uploaded_at for uploader in uploaders):
            self._set_uploaded_at(analysis)

    def _set_uploaded_at(self, analysis: Analysis) -> None:
        uploaded_at = datetime.now()
        self.status_db.update_analysis_uploaded_at(analysis_id=analysis.id, uploaded_at=uploaded_at)
        if analysis.trailblazer_id:
            self.trailblazer_api.set_analysis_uploaded(
                analysis_id=analysis.trailblazer_id, uploaded_at=uploaded_at
            )
