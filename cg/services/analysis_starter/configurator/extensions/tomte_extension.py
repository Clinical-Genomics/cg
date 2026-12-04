from os.path import isfile
from pathlib import Path

from cg.constants.scout import ScoutExportFileName
from cg.services.analysis_starter.configurator.extensions.pipeline_extension import (
    PipelineExtension,
)
from cg.services.analysis_starter.configurator.file_creators.gene_panel import GenePanelFileCreator
from cg.store.models import Case


class TomteExtension(PipelineExtension):
    def __init__(self, gene_panel_file_creator: GenePanelFileCreator, tomte_root_dir: str):
        self.gene_panel_file_creator = gene_panel_file_creator
        self.tomte_root_dir = tomte_root_dir

    def configure(self, case: Case) -> None:
        case_run_directory: Path = case.get_nextflow_analysis_directory(self.tomte_root_dir)
        self.gene_panel_file_creator.create(
            case_id=case.internal_id,
            file_path=self._get_gene_panel_file_path(case_run_directory),
            double_hashtag_filtering=False,
        )

    def do_required_files_exist(self, case_run_directory: Path) -> bool:
        gene_panel_file_path: Path = self._get_gene_panel_file_path(case_run_directory)
        return isfile(gene_panel_file_path)

    @staticmethod
    def _get_gene_panel_file_path(case_run_directory: Path) -> Path:
        return case_run_directory.joinpath(ScoutExportFileName.PANELS)
