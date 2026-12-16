import logging
import os
from pathlib import Path
from typing import cast

from housekeeper.store.models import File

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.tb.api import TrailblazerAPI
from cg.apps.tb.models import TrailblazerAnalysis
from cg.constants import DataDelivery, SequencingFileTag, Workflow
from cg.constants.tb import AnalysisType
from cg.exc import MissingFilesError, MissingUploadKeysError
from cg.meta.workflow.utils.utils import MAP_TO_TRAILBLAZER_PRIORITY
from cg.services.deliver_files.rsync.service import DeliveryRsyncService
from cg.services.upload.uploader import UploadDestination, Uploader
from cg.store.models import Analysis, Sample, UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)

RAW_DATA_DELIVERIES = {
    DataDelivery.BAM,
    DataDelivery.FASTQ,
    DataDelivery.FASTQ_ANALYSIS,
    DataDelivery.FASTQ_ANALYSIS_SCOUT,
    DataDelivery.FASTQ_SCOUT,
    DataDelivery.RAW_DATA_ANALYSIS,
    DataDelivery.RAW_DATA_ANALYSIS_SCOUT,
    DataDelivery.RAW_DATA_SCOUT,
}
ANALYSIS_DELIVERIES = {
    DataDelivery.ANALYSIS_FILES,
    DataDelivery.ANALYSIS_SCOUT,
    DataDelivery.FASTQ_ANALYSIS,
    DataDelivery.FASTQ_ANALYSIS_SCOUT,
    DataDelivery.RAW_DATA_ANALYSIS,
    DataDelivery.RAW_DATA_ANALYSIS_SCOUT,
}


class CustomerInboxUploader(Uploader):
    """Link analysis and raw data files to the customer inbox and rsync them to Caesar.

    The rsync job sets uploaded_at when it finishes, so this uploader must run last.
    """

    destination = UploadDestination.CUSTOMER_INBOX
    sets_uploaded_at = True

    def __init__(
        self,
        base_delivery_path: Path,
        housekeeper_api: HousekeeperAPI,
        rsync_service: DeliveryRsyncService,
        status_db: Store,
        trailblazer_api: TrailblazerAPI,
    ):
        self.base_delivery_path = base_delivery_path
        self.housekeeper_api = housekeeper_api
        self.rsync_service = rsync_service
        self.status_db = status_db
        self.trailblazer_api = trailblazer_api

    def should_upload(self, analysis: Analysis) -> bool:
        return not analysis.data_delivery.excludes_customer_inbox_delivery

    def upload(self, analysis: Analysis, re_upload: bool) -> None:
        LOG.debug(f"Uploading files to delivery server for case {analysis.case_internal_id}")
        data_delivery: DataDelivery = analysis.data_delivery
        if data_delivery not in ANALYSIS_DELIVERIES | RAW_DATA_DELIVERIES:
            raise NotImplementedError(f"Customer inbox upload not supported for {data_delivery}")

        folders_to_deliver: set[Path] = set()
        if data_delivery in ANALYSIS_DELIVERIES:
            folders_to_deliver.add(
                self._link_analysis_files(analysis=analysis, re_upload=re_upload)
            )
        if data_delivery in RAW_DATA_DELIVERIES:
            folders_to_deliver.update(
                self._link_raw_data_files(analysis=analysis, re_upload=re_upload)
            )

        self._submit_rsync(analysis=analysis, folders_to_deliver=folders_to_deliver)

    def _link_analysis_files(self, analysis: Analysis, re_upload: bool) -> Path:
        upload_keys: list[UploadKeys] = self.status_db.get_upload_keys(
            is_archived=False, upload_to_customer_inbox=True, workflow=analysis.workflow
        )
        if not upload_keys:
            raise MissingUploadKeysError(
                f"No upload keys found for customer inbox delivery of workflow {analysis.workflow}"
            )
        files: list[File] = self.housekeeper_api.files(
            file_types=[keys.file_type for keys in upload_keys],
            version=analysis.housekeeper_version_id,
        ).all()
        if not files:
            raise MissingFilesError(
                f"No analysis files could be linked for case {analysis.case_internal_id}."
            )
        case_delivery_directory: Path = self._create_delivery_directory(
            analysis=analysis, directory_name=analysis.case.name
        )
        for file in files:
            source = Path(file.full_path)
            _link(
                source=source,
                destination=Path(case_delivery_directory, source.name),
                re_upload=re_upload,
            )
        return case_delivery_directory

    def _link_raw_data_files(self, analysis: Analysis, re_upload: bool) -> set[Path]:
        sample_delivery_directories: set[Path] = set()
        for sample in analysis.case.samples:
            files: list[File] = []
            for tag in (SequencingFileTag.FASTQ, SequencingFileTag.BAM):
                files.extend(
                    self.housekeeper_api.get_files(bundle=sample.internal_id, tags=[tag]).all()
                )
            if not files:
                raise MissingFilesError(
                    f"No sample files could be linked for sample {sample.internal_id}."
                )
            sample_delivery_directory: Path = self._create_delivery_directory(
                analysis=analysis, directory_name=sample.name
            )
            sample_delivery_directories.add(sample_delivery_directory)
            for file in files:
                source = Path(file.full_path)
                destination = Path(
                    sample_delivery_directory, _get_customer_file_name(source.name, sample)
                )
                _link(source=source, destination=destination, re_upload=re_upload)
        return sample_delivery_directories

    def _create_delivery_directory(self, analysis: Analysis, directory_name: str) -> Path:
        directory = Path(
            self.base_delivery_path,
            analysis.case.customer.internal_id,
            "inbox",
            str(analysis.order.ticket_id),
            directory_name,
        )
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def _submit_rsync(self, analysis: Analysis, folders_to_deliver: set[Path]) -> None:
        slurm_job_id: int = self.rsync_service.run_rsync_for_analysis(
            analysis=analysis, folders_to_deliver=folders_to_deliver
        )
        tb_rsync_analysis: TrailblazerAnalysis = self.trailblazer_api.add_pending_analysis(
            case_id=f"{analysis.case_internal_id}_rsync",
            analysis_type=AnalysisType.OTHER,
            config_path="",
            order_id=analysis.order_id,
            out_dir=self.rsync_service.log_dir.as_posix(),
            priority=MAP_TO_TRAILBLAZER_PRIORITY[analysis.case.priority],
            workflow=Workflow.RSYNC,
            ticket=str(analysis.order.ticket_id),
        )
        self.trailblazer_api.add_upload_job_to_analysis(
            analysis_id=tb_rsync_analysis.id, slurm_id=slurm_job_id
        )
        self.trailblazer_api.add_upload_job_to_analysis(
            analysis_id=cast(int, analysis.trailblazer_id), slurm_id=slurm_job_id
        )


def _link(source: Path, destination: Path, re_upload: bool) -> None:
    """Hard link a file. On re-upload, an existing link is replaced instead of raising an error."""
    if re_upload and destination.exists():
        destination.unlink()
    os.link(src=source, dst=destination)


def _get_customer_file_name(file_name: str, sample: Sample) -> str:
    return file_name.replace(sample.internal_id, sample.name)
