from pathlib import Path
from textwrap import dedent

import pytest
from mock import Mock, create_autospec
from pyfakefs.fake_filesystem import FakeFilesystem

from cg.services.analysis_starter.configurator.file_creators.nextflow.case_deliverables_file.case_deliverables_file_creator import (
    CaseDeliverablesFileCreator,
)
from cg.store.models import Case, Sample
from cg.store.store import Store


@pytest.fixture
def pipeline_deliverables_content() -> str:
    return dedent("""
    - file_type: non-mandatory-sample-type
      id: SAMPLEID
      mandatory:
      - NEVER
      paths:
        - PATHTOCASE/outputs/SAMPLENAME_sorted_md.cram
    - file_type: mandatory-case-multipath-type
      id: CASEID
      mandatory:
      - ALWAYS
      paths:
        - PATHTOCASE/output1/CASEID.json
        - PATHTOCASE/output2/CASEID.json
      scout:
        key: mandatory_file_section
        level: case
    """)


@pytest.fixture
def expected_case_deliverables_content() -> str:
    return dedent("""    ---
    - file_type: non-mandatory-sample-type
      id: sample_id_1
      mandatory: false
      paths:
      - path/to/case/outputs/sample-name-1_sorted_md.cram
    - file_type: non-mandatory-sample-type
      id: sample_id_2
      mandatory: false
      paths:
      - path/to/case/outputs/sample-name-2_sorted_md.cram
    - file_type: mandatory-case-multipath-type
      id: case_id
      mandatory: true
      paths:
      - path/to/case/output1/case_id.json
      - path/to/case/output2/case_id.json
      scout:
        key: mandatory_file_section
        level: case
    """)


def test_create(
    expected_case_deliverables_content: str, pipeline_deliverables_content: str, fs: FakeFilesystem
):
    # GIVEN a pipeline deliverables file
    fs.create_file(
        file_path=Path("trana_deliverables.yaml"), contents=pipeline_deliverables_content
    )

    # GIVEN a case dir
    fs.create_dir("path/to/case")

    # GIVEN a case with samples in StatusDB
    sample_1 = create_autospec(Sample, internal_id="sample_id_1")
    sample_1.name = "sample-name-1"
    sample_2 = create_autospec(Sample, internal_id="sample_id_2")
    sample_2.name = "sample-name-2"
    case = create_autospec(Case, internal_id="case_id", samples=[sample_1, sample_2])
    status_db = create_autospec(Store)
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a CaseDeliverablesFileCreator
    file_creator = CaseDeliverablesFileCreator(status_db)

    # WHEN creating the case_deliverables file
    file_creator.create(
        case_id="case_id",
        file_path=Path("path/to/case/case_id_deliverables.yaml"),
        pipeline_deliverables=Path("trana_deliverables.yaml"),
    )

    # THEN a file will be written with the correct content
    assert (
        Path("path/to/case/case_id_deliverables.yaml").read_text()
        == expected_case_deliverables_content
    )


def test_create_tumour_normal_rules(fs: FakeFilesystem):
    # GIVEN a pipeline deliverables file with tumour and normal sample rules
    fs.create_file(
        file_path=Path("oncoflow_deliverables.yaml"),
        contents=dedent("""
        - file_type: alignment_tumor
          id: SAMPLEID
          mandatory:
          - TUMOUR_SAMPLE
          paths:
            - PATHTOCASE/alignments/SAMPLEID_tumor.cram
        - file_type: alignment_normal
          id: SAMPLEID
          mandatory:
          - NORMAL_SAMPLE
          paths:
            - PATHTOCASE/alignments/SAMPLEID_normal.cram
        """),
    )

    # GIVEN a case dir
    fs.create_dir("path/to/case")

    # GIVEN a case with a tumour sample, a normal sample and a sample without tumour status
    tumour_sample = create_autospec(Sample, internal_id="tumour_id", is_tumour=True)
    tumour_sample.name = "tumour-name"
    normal_sample = create_autospec(Sample, internal_id="normal_id", is_tumour=False)
    normal_sample.name = "normal-name"
    unset_sample = create_autospec(Sample, internal_id="unset_id", is_tumour=None)
    unset_sample.name = "unset-name"
    case = create_autospec(
        Case, internal_id="case_id", samples=[tumour_sample, normal_sample, unset_sample]
    )
    samples_by_id: dict[str, Sample] = {
        "tumour_id": tumour_sample,
        "normal_id": normal_sample,
        "unset_id": unset_sample,
    }
    status_db = create_autospec(Store)
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)
    status_db.get_sample_by_internal_id_strict = Mock(side_effect=samples_by_id.get)

    # GIVEN a CaseDeliverablesFileCreator
    file_creator = CaseDeliverablesFileCreator(status_db)

    # WHEN creating the case_deliverables file
    file_creator.create(
        case_id="case_id",
        file_path=Path("path/to/case/case_id_deliverables.yaml"),
        pipeline_deliverables=Path("oncoflow_deliverables.yaml"),
    )

    # THEN tumour files should only be mandatory for the tumour sample and normal files only for
    # the normal sample, where a sample without tumour status counts as normal
    assert Path("path/to/case/case_id_deliverables.yaml").read_text() == dedent("""\
        ---
        - file_type: alignment_tumor
          id: tumour_id
          mandatory: true
          paths:
          - path/to/case/alignments/tumour_id_tumor.cram
        - file_type: alignment_tumor
          id: normal_id
          mandatory: false
          paths:
          - path/to/case/alignments/normal_id_tumor.cram
        - file_type: alignment_tumor
          id: unset_id
          mandatory: false
          paths:
          - path/to/case/alignments/unset_id_tumor.cram
        - file_type: alignment_normal
          id: tumour_id
          mandatory: false
          paths:
          - path/to/case/alignments/tumour_id_normal.cram
        - file_type: alignment_normal
          id: normal_id
          mandatory: true
          paths:
          - path/to/case/alignments/normal_id_normal.cram
        - file_type: alignment_normal
          id: unset_id
          mandatory: true
          paths:
          - path/to/case/alignments/unset_id_normal.cram
        """)
