from pathlib import Path
from typing import cast

from cg.apps.scout.scoutapi import ScoutAPI
from cg.constants import Workflow
from cg.constants.constants import WORKFLOW_TO_GENOME_VERSION_MAP, GenomeBuild
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.services.upload.customer_inbox_uploader import CustomerInboxUploader
from cg.services.upload.scout.extensions.oncoflow_scout_extension import OncoflowScoutExtension
from cg.services.upload.scout.extensions.scout_extension import ScoutExtension
from cg.services.upload.scout.scout_config_builder import ScoutConfigBuilder
from cg.services.upload.scout.scout_uploader import ScoutUploader
from cg.services.upload.upload_service import UploadService
from cg.services.upload.uploader import Uploader

# Workflows whose uploads go through the UploadService. All others use the legacy UploadAPI.
UPLOAD_SERVICE_WORKFLOWS: set[Workflow] = {
    Workflow.ONCOFLOW,
    Workflow.TRANA_16S,
    Workflow.TRANA_ITS,
}


class UploadServiceFactory:
    """The only place that knows which destinations and Scout extension a workflow uses."""

    def __init__(self, cg_config: CGConfig):
        self.cg_config = cg_config

    def get_upload_service(self, workflow: Workflow) -> UploadService:
        return UploadService(
            status_db=self.cg_config.status_db,
            trailblazer_api=self.cg_config.trailblazer_api,
            uploaders=self._get_uploaders(workflow),
        )

    def _get_uploaders(self, workflow: Workflow) -> list[Uploader]:
        """Return the uploaders in the order they must run. Uploaders that are not required by a
        case's data delivery are skipped at upload time. The customer inbox upload goes last."""
        match workflow:
            case Workflow.ONCOFLOW:
                # Delivery report and GENS uploaders go before the customer inbox once they exist.
                return [self._get_scout_uploader(workflow), self._get_customer_inbox_uploader()]
            case Workflow.TRANA_16S | Workflow.TRANA_ITS:
                return [self._get_customer_inbox_uploader()]
            case _:
                raise NotImplementedError(f"Workflow {workflow} does not use the UploadService")

    def _get_customer_inbox_uploader(self) -> CustomerInboxUploader:
        return CustomerInboxUploader(
            base_delivery_path=Path(self.cg_config.delivery_path),
            housekeeper_api=self.cg_config.housekeeper_api,
            rsync_service=self.cg_config.delivery_rsync_service,
            status_db=self.cg_config.status_db,
            trailblazer_api=self.cg_config.trailblazer_api,
        )

    def _get_scout_uploader(self, workflow: Workflow) -> ScoutUploader:
        pipeline_config = self.cg_config.get_pipeline_config(workflow)
        return ScoutUploader(
            config_builder=ScoutConfigBuilder(
                extension=self._get_scout_extension(workflow),
                housekeeper_api=self.cg_config.housekeeper_api,
                status_db=self.cg_config.status_db,
            ),
            housekeeper_api=self.cg_config.housekeeper_api,
            root_directory=pipeline_config.root,
            scout_api=self._get_scout_api(workflow),
        )

    def _get_scout_extension(self, workflow: Workflow) -> ScoutExtension:
        match workflow:
            case Workflow.ONCOFLOW:
                oncoflow_config = cast(OncoflowConfig, self.cg_config.oncoflow)
                return OncoflowScoutExtension(
                    lims_api=self.cg_config.lims_api,
                    rank_score_threshold=oncoflow_config.rank_score_threshold,
                )
            case _:
                raise NotImplementedError(f"No Scout extension for workflow {workflow}")

    def _get_scout_api(self, workflow: Workflow) -> ScoutAPI:
        if WORKFLOW_TO_GENOME_VERSION_MAP[workflow] == GenomeBuild.hg38:
            return self.cg_config.scout_api_38
        return self.cg_config.scout_api_37
