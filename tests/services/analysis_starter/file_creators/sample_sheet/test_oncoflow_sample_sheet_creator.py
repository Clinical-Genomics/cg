from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from pyfakefs.fake_filesystem import FakeFilesystem
from pytest_mock import MockerFixture

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.exc import SampleSheetContentError
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet import creator
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.oncoflow_sample_sheet_creator import (
    OncoflowSampleSheetCreator,
)
from cg.store.models import Case, CaseSample, Sample
from cg.store.store import Store


@pytest.fixture
def oncoflow_sample_sheet_expected_content() -> list[list[str]]:
    """Return the expected sample sheet content for oncoflow."""
    entry_1: list[str] = [
        "hotdog",
        "hotdog",
        "norman",
        "normal",
        "dna",
        "fastq",
        "library_id:norman;flowcell:HCLCGALXX;lane:1",
        "normal_forward_read.fastq.gz;normal_reverse_read.fastq.gz",
    ]
    entry_2: list[str] = [
        "hotdog",
        "hotdog",
        "truman",
        "tumor",
        "dna",
        "fastq",
        "library_id:truman;flowcell:HCLCGALXX;lane:1",
        "tumour_forward_read.fastq.gz;tumour_reverse_read.fastq.gz",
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
        entry_2,
    ]


def test_create_success(
    oncoflow_sample_sheet_expected_content: list[list[str]],
    fs: FakeFilesystem,
    mocker: MockerFixture,
):
    # GIVEN an instance of status db
    status_db: Store = create_autospec(Store)

    # GIVEN a tumour-normal case
    tumour_sample: Sample = create_autospec(Sample, internal_id="truman", is_tumour=True)
    normal_sample: Sample = create_autospec(Sample, internal_id="norman", is_tumour=False)
    case_sample_tumour: CaseSample = create_autospec(CaseSample, sample=tumour_sample)
    case_sample_normal: CaseSample = create_autospec(CaseSample, sample=normal_sample)
    case: Case = create_autospec(
        Case, internal_id="hotdog", links=[case_sample_normal, case_sample_tumour]
    )
    case_sample_normal.case = case
    case_sample_tumour.case = case

    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a HousekeeperAPI returning normal and tumour read pairs
    housekeeper_api: HousekeeperAPI = create_autospec(HousekeeperAPI)
    housekeeper_api.files = Mock(
        side_effect=[
            [
                create_autospec(File, full_path="normal_forward_read.fastq.gz"),
                create_autospec(File, full_path="normal_reverse_read.fastq.gz"),
            ],
            [
                create_autospec(File, full_path="tumour_forward_read.fastq.gz"),
                create_autospec(File, full_path="tumour_reverse_read.fastq.gz"),
            ],
        ]
    )

    # GIVEN FASTQ headers for all files
    mocker.patch.object(
        creator,
        "read_gzip_first_line",
        side_effect=[
            "@ST-E00201:173:HCLCGALXX:1:2106:22516:34834/1",
            "@ST-E00201:173:HCLCGALXX:1:2106:22516:34834/2",
            "@ST-E00201:173:HCLCGALXX:1:2106:22516:34834/1",
            "@ST-E00201:173:HCLCGALXX:1:2106:22516:34834/2",
        ],
    )

    # GIVEN a spy
    write_csv_spy = mocker.spy(creator, "write_csv")

    # GIVEN a directory where the sample sheet should be placed
    fs.create_dir(Path("path/to/Isaks"))

    # WHEN creating the oncoflow sample sheet
    oncoflow_sample_sheet_creator = OncoflowSampleSheetCreator(
        store=status_db, housekeeper_api=housekeeper_api
    )
    oncoflow_sample_sheet_creator.create(case_id="hotdog", file_path=Path("path/to/Isaks/heart"))

    # THEN the file is as expected and placed in the given directory
    write_csv_spy.assert_called_once_with(
        content=oncoflow_sample_sheet_expected_content, file_path=Path("path/to/Isaks/heart")
    )


def test_create_no_rows_raises():
    # GIVEN a status db
    status_db: Store = create_autospec(Store)

    # GIVEN a case linked to zero samples
    case: Case = create_autospec(Case, links=[])
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # WHEN creating an oncoflow sample sheet
    # THEN a SampleSheetContentError is raised
    oncoflow_sample_sheet_creator = OncoflowSampleSheetCreator(
        store=status_db, housekeeper_api=create_autospec(HousekeeperAPI)
    )
    with pytest.raises(SampleSheetContentError):
        oncoflow_sample_sheet_creator.create(case_id="case_1", file_path=Path("path/to/file"))
