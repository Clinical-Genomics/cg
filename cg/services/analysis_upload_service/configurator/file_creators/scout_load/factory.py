from typing import cast

from cg.constants import Workflow
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.creator import (
    ScoutLoadFileCreator,
)
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.oncoflow_scout_load_file_creator import (
    OncoflowScoutLoadFileCreator,
)


class ScoutLoadCreatorFactory:
    def __init__(self, cg_config: CGConfig):
        self.cg_config = cg_config

    def get_creator(self, workflow: Workflow) -> ScoutLoadFileCreator:
        match workflow:
            case Workflow.ONCOFLOW:
                oncoflow_config = cast(
                    OncoflowConfig, self.cg_config.get_pipeline_config(Workflow.ONCOFLOW)
                )
                return OncoflowScoutLoadFileCreator(
                    housekeeper_api=self.cg_config.housekeeper_api,
                    status_db=self.cg_config.status_db,
                    lims_api=self.cg_config.lims_api,
                    oncoflow_config=oncoflow_config,
                )
            case _:
                raise NotImplementedError(f"No Scout load creator for workflow {workflow}")
