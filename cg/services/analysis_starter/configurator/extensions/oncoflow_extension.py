from pathlib import Path

from cg.services.analysis_starter.configurator.extensions.pipeline_extension import (
    PipelineExtension,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.case_deliverables_file.case_deliverables_file_creator import (
    CaseDeliverablesFileCreator,
)
from cg.store.models import Case
from cg.store.store import Store


class OncoflowExtension(PipelineExtension):

    def __init__(
        self,
        case_deliverables_file_creator: CaseDeliverablesFileCreator,
        oncoflow_pipeline_deliverables: Path,
        oncoflow_root: str,
        status_db: Store,
    ):
        self.case_deliverables_file_creator = case_deliverables_file_creator
        self.oncoflow_pipeline_deliverables = oncoflow_pipeline_deliverables
        self.oncoflow_root = oncoflow_root
        self.status_db = status_db

    def configure(self, case: Case) -> None:
        self.case_deliverables_file_creator.create(
            case_id=case.internal_id,
            file_path=case.get_nextflow_deliverables_file(Path(self.oncoflow_root)),
            pipeline_deliverables=self.oncoflow_pipeline_deliverables,
        )
