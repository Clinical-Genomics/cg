import logging
from pathlib import Path

from cg.apps.tb.api import TrailblazerAPI
from cg.constants.tb import AnalysisStatus
from cg.exc import MandatoryFileMissingError
from cg.io.yaml import read_yaml
from cg.store.models import Analysis
from cg.store.store import Store

LOG = logging.getLogger(__name__)


def perform_qc(
    analysis_id: int, root_directory: Path, status_db: Store, trailblazer_api: TrailblazerAPI
) -> None:
    analysis: Analysis = status_db.get_analysis_by_entry_id_strict(analysis_id)
    LOG.debug(f"Performing QC check for analysis {analysis_id} of case {analysis.case_internal_id}")
    case_deliverables: list[dict] = read_yaml(
        analysis.case.get_nextflow_deliverables_file(root_directory)
    )
    missing_files = []
    for deliverable in case_deliverables:
        for file in deliverable["paths"]:
            if deliverable["mandatory"] and not Path(file).is_file():
                missing_files.append(file)

    if missing_files:
        trailblazer_api.set_analysis_status(analysis_id=analysis_id, status=AnalysisStatus.FAILED)
        trailblazer_api.add_comment(
            analysis_id=analysis_id,
            comment="Mandatory files missing from case directory",
        )
        raise MandatoryFileMissingError(f"Missing files: {missing_files}")
    else:
        trailblazer_api.set_analysis_status(
            analysis_id=analysis_id, status=AnalysisStatus.COMPLETED
        )
        LOG.info(f"Analysis {analysis_id} of case {analysis.case_internal_id} passed QC check")
