import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from housekeeper.store.models import File

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims import LimsAPI
from cg.apps.tb.api import TrailblazerAPI
from cg.apps.tb.models import TrailblazerAnalysis
from cg.constants import DataDelivery, SequencingFileTag, Workflow
from cg.constants.constants import WORKFLOW_TO_GENOME_VERSION_MAP
from cg.constants.scout import MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE, UploadTrack
from cg.constants.subject import PhenotypeStatus, RelationshipStatus
from cg.constants.tb import AnalysisType
from cg.exc import MissingFilesError, MissingUploadKeysError
from cg.io.yaml import write_yaml
from cg.meta.workflow.utils.utils import MAP_TO_TRAILBLAZER_PRIORITY
from cg.services.deliver_files.rsync.service import DeliveryRsyncService
from cg.store.models import Analysis, Case, CaseSample, Sample, ScoutLevel, UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)


def upload_results(
    analysis: Analysis,
    base_delivery_path: Path,
    housekeeper_api: HousekeeperAPI,
    rsync_service: DeliveryRsyncService,
    status_db: Store,
    trailblazer_api: TrailblazerAPI,
    lims_api: LimsAPI,
    workflow_root_directory: Path,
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

    # TODO think of order so uploaded at is not set multiple times

    if analysis.data_delivery.includes_scout_delivery:
        _upload_to_scout(
            analysis=analysis,
            status_db=status_db,
            housekeeper_api=housekeeper_api,
            lims_api=lims_api,
            workflow_root_directory=workflow_root_directory,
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
    analysis: Analysis,
    status_db: Store,
    housekeeper_api: HousekeeperAPI,
    lims_api: LimsAPI,
    workflow_root_directory: Path,
):
    # TODO: Implement
    case_keys: list[UploadKeys] = status_db.get_upload_keys_for_scout(
        workflow=analysis.workflow, scout_level=ScoutLevel.CASE
    )
    case_scout_key_by_file_type: dict[str, str] = {
        case_key.file_type: cast(str, case_key.scout_key) for case_key in case_keys
    }
    scout_load_config: dict[str, Any] = {
        case_scout_key_by_file_type[file.file_type]: file.full_path
        for file in housekeeper_api.files(
            version=analysis.housekeeper_version_id,
            file_types=list(case_scout_key_by_file_type.keys()),
        ).all()
    }
    case: Case = analysis.case
    scout_load_config["analysis_date"] = analysis.completed_at or analysis.started_at
    scout_load_config["family"] = case.internal_id
    scout_load_config["family_name"] = case.name
    scout_load_config["owner"] = case.customer.internal_id
    scout_load_config["human_genome_build"] = WORKFLOW_TO_GENOME_VERSION_MAP[analysis.workflow]
    scout_load_config["default_gene_panels"] = case.panels
    # TODO: Find the rank score from some other place!
    scout_load_config["rank_score_threshold"] = -100
    scout_load_config["synopsis"] = case.synopsis
    # TODO: Make track workflow agnostic
    scout_load_config["track"] = UploadTrack.CANCER

    sample_keys: list[UploadKeys] = status_db.get_upload_keys_for_scout(
        workflow=analysis.workflow, scout_level=ScoutLevel.SAMPLE
    )
    sample_scout_key_by_file_type: dict[str, str] = {
        sample_key.file_type: cast(str, sample_key.scout_key) for sample_key in sample_keys
    }
    scout_load_config["samples"] = []
    for case_sample in analysis.case.links:
        sample: Sample = case_sample.sample
        sample_load_config: dict = {
            sample_scout_key_by_file_type[file.file_type]: file.full_path
            for file in housekeeper_api.files(
                version=analysis.housekeeper_version_id,
                file_types=list(sample_scout_key_by_file_type.keys()),
                tags={sample.internal_id},
            ).all()
        }
        sample_load_config["analysis_type"] = MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE[
            (sample.prep_category, sample.read_type)
        ]
        sample_load_config["father"] = (
            case_sample.father.internal_id
            if case_sample.father
            else RelationshipStatus.HAS_NO_PARENT
        )
        sample_load_config["mother"] = (
            case_sample.mother.internal_id
            if case_sample.mother
            else RelationshipStatus.HAS_NO_PARENT
        )
        sample_load_config["phenotype"] = _get_phenotype(case_sample)
        sample_load_config["sample_id"] = sample.internal_id
        sample_load_config["sample_name"] = sample.name
        sample_load_config["sex"] = sample.sex
        sample_load_config["subject_id"] = cast(str, sample.subject_id)
        lims_sample_dict: dict = lims_api.sample(sample.internal_id)
        sample_load_config["tissue_type"] = lims_sample_dict.get("source") or "unknown"
        sample_load_config["tumor_purity"] = lims_sample_dict.get("tumour_purity") or 0
        scout_load_config["samples"].append(sample_load_config)

    write_yaml(
        content=scout_load_config,
        file_path=case.get_scout_load_config_path(workflow_root_directory),
    )


def _get_phenotype(case_sample: CaseSample):
    workflow: Workflow = case_sample.case.data_analysis
    match workflow:
        case Workflow.ONCOFLOW:
            if case_sample.sample.is_tumour:
                return PhenotypeStatus.AFFECTED
            else:
                return PhenotypeStatus.UNAFFECTED
        case _:
            raise NotImplementedError(f"No Phenotype status configured for workflow {workflow}")
