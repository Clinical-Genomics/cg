import logging
import os
from datetime import datetime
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
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.creator import (
    ScoutLoadFileCreator,
)
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.factory import (
    ScoutLoadCreatorFactory,
)
from cg.services.deliver_files.rsync.service import DeliveryRsyncService
from cg.store.models import Analysis, Case, Sample, UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)


def upload_results(
    analysis: Analysis,
    base_delivery_path: Path,
    housekeeper_api: HousekeeperAPI,
    rsync_service: DeliveryRsyncService,
    status_db: Store,
    trailblazer_api: TrailblazerAPI,
    scout_load_creator_factory: ScoutLoadCreatorFactory,
    workflow_root: Path,
):
    status_db.update_analysis_upload_started_at(
        analysis_id=analysis.id, upload_started_at=datetime.now()
    )

    if not analysis.data_delivery.excludes_customer_inbox_delivery:
        _upload_to_customer_inbox(
            analysis=analysis,
            base_delivery_path=base_delivery_path,
            housekeeper_api=housekeeper_api,
            rsync_service=rsync_service,
            status_db=status_db,
            trailblazer_api=trailblazer_api,
        )

    # TODO think of order so uploaded_at is not set multiple times

    if analysis.data_delivery.includes_scout_delivery:
        _upload_to_scout(
            analysis=analysis,
            scout_load_creator_factory=scout_load_creator_factory,
            workflow_root=workflow_root,
        )


def _upload_to_customer_inbox(
    analysis: Analysis,
    base_delivery_path: Path,
    housekeeper_api: HousekeeperAPI,
    rsync_service: DeliveryRsyncService,
    status_db: Store,
    trailblazer_api: TrailblazerAPI,
) -> None:
    LOG.debug(f"Uploading files to delivery server for case {analysis.case_internal_id}")

    folders_to_deliver = set()
    match analysis.data_delivery:
        case (
            DataDelivery.FASTQ
            | DataDelivery.BAM
            | DataDelivery.RAW_DATA_SCOUT
            | DataDelivery.FASTQ_SCOUT
        ):
            sample_delivery_directories = _link_raw_data_files(
                analysis=analysis,
                base_delivery_path=base_delivery_path,
                housekeeper_api=housekeeper_api,
            )
            folders_to_deliver = folders_to_deliver.union(sample_delivery_directories)
        case (
            DataDelivery.FASTQ_ANALYSIS
            | DataDelivery.FASTQ_ANALYSIS_SCOUT
            | DataDelivery.RAW_DATA_ANALYSIS
            | DataDelivery.RAW_DATA_ANALYSIS_SCOUT
        ):
            case_delivery_directory: Path = _link_analysis_files(
                analysis=analysis,
                base_delivery_path=base_delivery_path,
                housekeeper_api=housekeeper_api,
                status_db=status_db,
            )
            folders_to_deliver.add(case_delivery_directory)
            sample_delivery_directories = _link_raw_data_files(
                analysis=analysis,
                base_delivery_path=base_delivery_path,
                housekeeper_api=housekeeper_api,
            )
            folders_to_deliver = folders_to_deliver.union(sample_delivery_directories)
        case DataDelivery.ANALYSIS_FILES | DataDelivery.ANALYSIS_SCOUT:
            case_delivery_directory: Path = _link_analysis_files(
                analysis=analysis,
                base_delivery_path=base_delivery_path,
                housekeeper_api=housekeeper_api,
                status_db=status_db,
            )
            folders_to_deliver.add(case_delivery_directory)
        case _:
            raise NotImplementedError()

    slurm_job_id: int = rsync_service.run_rsync_for_analysis(
        analysis=analysis, folders_to_deliver=folders_to_deliver
    )

    tb_rsync_analysis: TrailblazerAnalysis = trailblazer_api.add_pending_analysis(
        case_id=f"{analysis.case_internal_id}_rsync",
        analysis_type=AnalysisType.OTHER,
        config_path="",
        order_id=analysis.order_id,
        out_dir=rsync_service.log_dir.as_posix(),
        priority=MAP_TO_TRAILBLAZER_PRIORITY[analysis.case.priority],
        workflow=Workflow.RSYNC,
        ticket=str(analysis.order.ticket_id),
    )

    trailblazer_api.add_upload_job_to_analysis(
        analysis_id=tb_rsync_analysis.id, slurm_id=slurm_job_id
    )

    trailblazer_api.add_upload_job_to_analysis(
        analysis_id=cast(int, analysis.trailblazer_id), slurm_id=slurm_job_id
    )


def _create_case_delivery_directory(analysis: Analysis, base_delivery_path: Path) -> Path:
    case: Case = analysis.case
    case_delivery_directory = Path(
        base_delivery_path,
        case.customer.internal_id,
        "inbox",
        str(analysis.order.ticket_id),
        case.name,
    )
    case_delivery_directory.mkdir(parents=True, exist_ok=True)

    return case_delivery_directory


def _link_analysis_files(
    analysis: Analysis,
    base_delivery_path: Path,
    housekeeper_api: HousekeeperAPI,
    status_db: Store,
) -> Path:

    case_delivery_directory: Path = _create_case_delivery_directory(
        analysis=analysis, base_delivery_path=base_delivery_path
    )
    upload_keys_list: list[UploadKeys] = status_db.get_upload_keys(
        is_archived=False,
        upload_to_customer_inbox=True,
        workflow=analysis.workflow,
    )
    if not upload_keys_list:
        LOG.error(
            f"No upload keys to upload to customer inbox found for case: {analysis.case_internal_id}"
        )
        raise MissingUploadKeysError(
            f"No upload keys found for caesar delivery of workflow {analysis.workflow}"
        )

    file_types: list[str] = [upload_keys.file_type for upload_keys in upload_keys_list]

    files: list[File] = housekeeper_api.files(
        file_types=file_types, version=analysis.housekeeper_version_id
    ).all()

    linked_paths = []
    for file in files:
        source_path = Path(file.full_path)
        destination_path = Path(case_delivery_directory, source_path.name)
        linked_paths.append(destination_path)
        os.link(src=source_path, dst=destination_path)

    if not linked_paths:
        raise MissingFilesError(
            f"No analysis files could be linked for case {analysis.case_internal_id}."
        )

    return case_delivery_directory


def _link_raw_data_files(
    analysis: Analysis, base_delivery_path: Path, housekeeper_api: HousekeeperAPI
) -> set[Path]:

    sample_delivery_directories: set[Path] = set()
    for sample in analysis.case.samples:
        sample_delivery_directory = _create_sample_delivery_directory(
            analysis=analysis, base_delivery_path=base_delivery_path, sample=sample
        )
        sample_delivery_directories.add(sample_delivery_directory)
        sample_files: list[File] = housekeeper_api.get_files(
            bundle=sample.internal_id, tags=[SequencingFileTag.FASTQ]
        ).all()
        sample_files.extend(
            housekeeper_api.get_files(bundle=sample.internal_id, tags=[SequencingFileTag.BAM]).all()
        )
        linked_paths = []
        for file in sample_files:
            source_path = Path(file.full_path)
            file_with_sample_name = _get_customer_file_name(
                file_name=source_path.name, sample=sample
            )
            destination_path = Path(sample_delivery_directory, file_with_sample_name)
            linked_paths.append(destination_path)
            os.link(src=source_path, dst=destination_path)
        if not linked_paths:
            raise MissingFilesError(
                f"No sample files could be linked for sample {sample.internal_id}."
            )
    return sample_delivery_directories


def _get_customer_file_name(file_name: str, sample: Sample) -> str:
    return file_name.replace(sample.internal_id, sample.name)


def _create_sample_delivery_directory(
    analysis: Analysis, base_delivery_path: Path, sample: Sample
) -> Path:
    sample_delivery_directory = Path(
        base_delivery_path,
        analysis.case.customer.internal_id,
        "inbox",
        str(analysis.order.ticket_id),
        sample.name,
    )

    sample_delivery_directory.mkdir(parents=True, exist_ok=True)

    return sample_delivery_directory


def _upload_to_scout(
    analysis: Analysis, scout_load_creator_factory: ScoutLoadCreatorFactory, workflow_root: Path
):
    # TODO: Upload the created load config to Scout
    scout_load_config_path: Path = analysis.case.get_scout_load_config_path(workflow_root)
    scout_load_file_creator: ScoutLoadFileCreator = scout_load_creator_factory.get_creator(
        analysis.workflow
    )
    scout_load_file_creator.create(analysis=analysis, file_path=scout_load_config_path)
