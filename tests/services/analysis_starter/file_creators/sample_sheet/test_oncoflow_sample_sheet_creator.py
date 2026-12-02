from pathlib import Path
from unittest.mock import create_autospec, Mock

import pytest

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.exc import SampleSheetContentError
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.oncoflow_sample_sheet_creator import (
    OncoflowSampleSheetCreator,
)
from cg.store.models import Case, Sample, CaseSample
from cg.store.store import Store


@pytest.fixture
def oncoflow_sample_sheet_expected_content() -> list[list[str]]:
    """Return the expected sample sheet content for oncoflow."""
    entry_1: list[str] = [
        "hotdog",
        "hotdog",
        "sample-name-1",
        "tumor",
        "dna",
        "fastq",
        f"library_id:2XXXXXX;lane:1",
        "read1.fastq.gz;read2.fastq.gz",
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


def test_create_success():
    # GIVEN a status db
    status_db: Store = create_autospec(Store)

    # GIVEN a case linked to samples
    tumour_sample: Sample = create_autospec(Sample, is_tumour=True)
    tumour_sample.name = "sample-name-1"
    normal_sample: Sample = create_autospec(Sample, is_tumour=False)
    normal_sample.name = "norm-macdonald"
    case_sample: CaseSample = create_autospec(CaseSample, sample=tumour_sample)
    case: Case = create_autospec(Case, internal_id="hotdog", links=[case_sample])

    status_db.get_case_by_internal_id_strict = Mock(return_value=case)


def test_create_no_rows_raises():
    # GIVEN a status db
    status_db: Store = create_autospec(Store)

    # GIVEN a case linked to zero samples
    case: Case = create_autospec(Case, links=[])
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # WHEN creating an Oncoflow sample sheet
    # THEN a SampleSheetContentError is raised
    oncoflow_sample_sheet_creator = OncoflowSampleSheetCreator(
        store=status_db, housekeeper_api=create_autospec(HousekeeperAPI)
    )
    with pytest.raises(SampleSheetContentError):
        oncoflow_sample_sheet_creator.create(case_id="case_1", file_path=Path("path/to/file"))
