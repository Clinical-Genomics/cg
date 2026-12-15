from pathlib import Path
from unittest.mock import Mock, create_autospec

from cg.models.cg_config import TranaConfig
from cg.services.analysis_starter.configurator.extensions.trana_extension import TranaExtension
from cg.services.analysis_starter.configurator.file_creators.nextflow.case_deliverables_file.case_deliverables_file_creator import (
    CaseDeliverablesFileCreator,
)
from cg.store.models import Case
from tests.typed_mock import TypedMock, create_typed_mock


def test_configure():
    # GIVEN a CaseDeliverablesFileCreator
    case_deliverables_file_creator: TypedMock[CaseDeliverablesFileCreator] = create_typed_mock(
        CaseDeliverablesFileCreator
    )

    # GIVEN a Trana config
    trana_config = create_autospec(TranaConfig, pipeline_deliverables=Path("path/to/template.yaml"))

    # GIVEN a Trana extension
    trana_extension = TranaExtension(
        case_deliverables_file_creator=case_deliverables_file_creator.as_type,
        trana_pipeline_deliverables=trana_config.pipeline_deliverables,
        trana_root_dir="trana/root",
    )

    # GIVEN a Trana case
    case: Case = create_autospec(Case, internal_id="case_id")
    case.get_nextflow_deliverables_file = Mock(
        return_value=Path("path/to/case/case_id_deliverables.yaml")
    )

    # WHEN configure is called
    trana_extension.configure(case)

    # THEN the case deliverables file should have been created
    case_deliverables_file_creator.as_mock.create.assert_called_once_with(
        case_id="case_id",
        file_path=Path("path/to/case/case_id_deliverables.yaml"),
        pipeline_deliverables=Path("path/to/template.yaml"),
    )
