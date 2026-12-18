from pathlib import Path
from typing import Any, cast

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims.api import LimsAPI
from cg.constants.constants import WORKFLOW_TO_GENOME_VERSION_MAP, Workflow
from cg.constants.scout import MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE, UploadTrack
from cg.constants.subject import PhenotypeStatus, RelationshipStatus
from cg.io.yaml import write_yaml
from cg.models.cg_config import OncoflowConfig
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.scout_load_config_creator import (
    ScoutLoadConfigCreator,
)
from cg.services.sync_pipeline_deliverables_service.models import ScoutLevel
from cg.store.models import Analysis, Case, CaseSample, Sample, UploadKeys
from cg.store.store import Store


class OncoflowScoutLoadConfigCreator(ScoutLoadConfigCreator):

    def __init__(
        self,
        housekeeper_api: HousekeeperAPI,
        lims_api: LimsAPI,
        oncoflow_config: OncoflowConfig,
        status_db: Store,
    ):
        self.housekeeper_api = housekeeper_api
        self.lims_api = lims_api
        self.oncoflow_config = oncoflow_config
        self.status_db = status_db

    def create_file(self, analysis: Analysis) -> Path:

        case_keys: list[UploadKeys] = self.status_db.get_upload_keys_for_scout(
            workflow=analysis.workflow, scout_level=ScoutLevel.CASE
        )
        case_scout_key_by_file_type: dict[str, str] = {
            case_key.file_type: cast(str, case_key.scout_key) for case_key in case_keys
        }
        scout_load_config: dict[str, Any] = {
            case_scout_key_by_file_type[file.file_type]: file.full_path
            for file in self.housekeeper_api.files(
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
        scout_load_config["rank_score_threshold"] = self.oncoflow_config.rank_score_threshold
        scout_load_config["synopsis"] = case.synopsis
        scout_load_config["track"] = UploadTrack.CANCER

        sample_keys: list[UploadKeys] = self.status_db.get_upload_keys_for_scout(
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
                for file in self.housekeeper_api.files(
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
            sample_load_config["phenotype"] = self._get_phenotype(case_sample)
            sample_load_config["sample_id"] = sample.internal_id
            sample_load_config["sample_name"] = sample.name
            sample_load_config["sex"] = sample.sex
            sample_load_config["subject_id"] = cast(str, sample.subject_id)
            lims_sample_dict: dict = self.lims_api.sample(sample.internal_id)
            sample_load_config["tissue_type"] = lims_sample_dict.get("source")
            sample_load_config["tumor_purity"] = lims_sample_dict.get("tumour_purity") or 0
            scout_load_config["samples"].append(sample_load_config)

        file_path: Path = case.get_scout_load_config_path(self.oncoflow_config.root)
        write_yaml(
            content=scout_load_config,
            file_path=file_path,
        )
        return file_path

    @staticmethod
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
