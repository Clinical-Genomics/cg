from pathlib import Path
from unittest.mock import create_autospec

import pytest

from cg.store.models import Case
from cg.store.store import Store


@pytest.fixture
def oncoflow_sample_sheet_expected_content(
    nextflow_case_id: str,
    fastq_path_1: Path,
    fastq_path_2: Path,
) -> list[list[str]]:
    """Return the expected sample sheet content for oncoflow."""
    entry_1: list[str] = [
        nextflow_case_id,
        nextflow_case_id,
        "sample-1",
        "tumor",
        "dna",
        "fastq",
        f"library_id:2XXXXXX;lane:1",
        f"{fastq_path_1.as_posix()};{fastq_path_2.as_posix()}",
    ]
    return [
        [
            "group_id",
            "subject_id",
            "sample_id",
            "sample_type",
            "sequence_type",
            "filetype",
            "info",
            "filepath",
        ],
        entry_1,
    ]


def test_create_no_rows_raises():

    # GIVEN a status db
    status_db: Store = create_autospec(Store)

    # GIVEN a case linked to zero samples
    case: Case = create_autospec(Case)

    # WHEN creating an oncoflow sample sheet

    # THEN a SampleSheetContentError is raised

    pass
