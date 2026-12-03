from pathlib import Path
from unittest.mock import Mock, create_autospec

from cg.services.analysis_starter.configurator.extensions.oncoflow_extension import (
    OncoflowExtension,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.case_deliverables_file_creator import (
    CaseDeliverablesFileCreator,
)
from cg.store.models import Case
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def test_configure():
    # GIVEN a CaseDeliverablesFileCreator
    case_deliverables_file_creator: TypedMock[CaseDeliverablesFileCreator] = create_typed_mock(
        CaseDeliverablesFileCreator
    )

    status_db: Store = create_autospec(Store)
    case: Case = create_autospec(Case)
    case.get_nextflow_deliverables_file = Mock(
        return_value=Path("path", "to", "your", "case_id_deliverables.yaml")
    )
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a oncoflow extension
    oncoflow_extension = OncoflowExtension(
        case_deliverables_file_creator=case_deliverables_file_creator.as_type,
        oncoflow_pipeline_deliverables=Path("to", "the", "sky"),
        oncoflow_root=Path("to", "the", "ground"),
        status_db=status_db,
    )

    # WHEN configure is called
    oncoflow_extension.configure(case_id="case_id", case_run_directory=Path("path/to/case"))

    # THEN the case deliverables file should have been created
    case_deliverables_file_creator.as_mock.create.assert_called_once_with(
        case_id="case_id",
        file_path=Path("path/to/your/case_id_deliverables.yaml"),
        pipeline_deliverables=Path("to", "the", "sky"),
    )
