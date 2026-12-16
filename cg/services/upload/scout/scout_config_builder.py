import logging
from typing import Any

from housekeeper.store.models import File

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.constants import Priority
from cg.constants.scout import MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE
from cg.constants.subject import SCOUT_PRIORITIZED_STATUS, RelationshipStatus
from cg.exc import CgError
from cg.models.scout.scout_load_config import ScoutLoadConfig
from cg.services.upload.scout.extensions.scout_extension import ScoutExtension
from cg.store.models import Analysis, Case, CaseSample, Sample, ScoutLevel, UploadKeys
from cg.store.store import Store

LOG = logging.getLogger(__name__)


class DuplicateScoutFileError(CgError):
    """Raised when more than one file matches a Scout key."""


class ScoutConfigBuilder:
    """Build a validated Scout load config for an analysis.

    Three sources make up the config, merged in this order:
      1. fields common to all workflows,
      2. workflow-specific fields from the extension,
      3. file paths, mapped from Housekeeper file types to Scout keys by the UploadKeys table.
    The result is validated against the extension's strict load config model.
    """

    def __init__(
        self, extension: ScoutExtension, housekeeper_api: HousekeeperAPI, status_db: Store
    ):
        self.extension = extension
        self.housekeeper_api = housekeeper_api
        self.status_db = status_db

    def build(self, analysis: Analysis) -> ScoutLoadConfig:
        case_scout_keys: dict[str, str] = self._get_scout_keys(analysis, ScoutLevel.CASE)
        sample_scout_keys: dict[str, str] = self._get_scout_keys(analysis, ScoutLevel.SAMPLE)
        load_config: dict[str, Any] = {
            **self._get_common_case_fields(analysis),
            **self.extension.get_case_fields(analysis),
            **self._get_files(analysis=analysis, scout_key_by_file_type=case_scout_keys),
            "samples": [
                {
                    **self._get_common_sample_fields(case_sample),
                    **self.extension.get_sample_fields(case_sample),
                    **self._get_files(
                        analysis=analysis,
                        scout_key_by_file_type=sample_scout_keys,
                        sample=case_sample.sample,
                    ),
                }
                for case_sample in analysis.case.links
            ],
        }
        return self.extension.load_config_model.model_validate(load_config)

    def _get_scout_keys(self, analysis: Analysis, scout_level: ScoutLevel) -> dict[str, str]:
        upload_keys: list[UploadKeys] = self.status_db.get_upload_keys_for_scout(
            workflow=analysis.workflow, scout_level=scout_level
        )
        return {keys.file_type: str(keys.scout_key) for keys in upload_keys}

    def _get_files(
        self,
        analysis: Analysis,
        scout_key_by_file_type: dict[str, str],
        sample: Sample | None = None,
    ) -> dict[str, str]:
        """Return the paths of the analysis files to load, keyed by Scout key.
        Sample-level files are tagged with the sample's internal ID in Housekeeper."""
        if not scout_key_by_file_type:
            return {}
        files: list[File] = self.housekeeper_api.files(
            version=analysis.housekeeper_version_id,
            file_types=list(scout_key_by_file_type),
            tags={sample.internal_id} if sample else None,
        ).all()
        paths: dict[str, str] = {}
        for file in files:
            scout_key: str = scout_key_by_file_type[file.file_type]
            if scout_key in paths:
                raise DuplicateScoutFileError(
                    f"More than one file for Scout key {scout_key} in case "
                    f"{analysis.case_internal_id}: {paths[scout_key]}, {file.full_path}"
                )
            paths[scout_key] = file.full_path
        return paths

    @staticmethod
    def _get_common_case_fields(analysis: Analysis) -> dict[str, Any]:
        case: Case = analysis.case
        return {
            "analysis_date": analysis.completed_at or analysis.started_at,
            "default_gene_panels": case.panels,
            "family": case.internal_id,
            "family_name": case.name,
            "owner": case.customer.internal_id,
            "status": SCOUT_PRIORITIZED_STATUS if case.priority >= Priority.priority else None,
            "synopsis": case.synopsis,
        }

    @staticmethod
    def _get_common_sample_fields(case_sample: CaseSample) -> dict[str, Any]:
        sample: Sample = case_sample.sample
        return {
            "analysis_type": MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE.get(
                (sample.prep_category, sample.read_type)
            ),
            "father": (
                case_sample.father.internal_id
                if case_sample.father
                else RelationshipStatus.HAS_NO_PARENT
            ),
            "mother": (
                case_sample.mother.internal_id
                if case_sample.mother
                else RelationshipStatus.HAS_NO_PARENT
            ),
            "sample_id": sample.internal_id,
            "sample_name": sample.name,
            "sex": sample.sex,
            "subject_id": sample.subject_id,
        }
