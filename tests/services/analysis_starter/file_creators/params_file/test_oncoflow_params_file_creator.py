from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
import yaml
from pyfakefs.fake_filesystem import FakeFilesystem
from pytest_mock import MockerFixture

from cg.constants.constants import SexOptions
from cg.exc import CgDataError, MissingTumourSampleError
from cg.services.analysis_starter.configurator.file_creators.nextflow.params_file import (
    oncoflow_params_file_creator,
)
from cg.services.analysis_starter.configurator.file_creators.nextflow.params_file.oncoflow_params_file_creator import (
    OncoflowParamsFileCreator,
)
from cg.store.models import Case, Sample
from cg.store.store import Store


@pytest.fixture
def expected_tumor_normal_contents(fs: FakeFilesystem) -> dict:
    return {
        "case_id": "updog",
        "oncoanalyser_config": Path("some", "config", "file", "path"),
        "oncoanalyser_nextflow_opts": '"-resume -revision 3.0.0-with-linx-cobalt-amber-stub-fix  -profile singularity -with-tower https://cg-tower-stage.scilifelab.se/api -name updog_oncoanalyser " Semi Fixed',
        "oncoanalyser_samplesheet": Path("some", "sample", "sheet", "path"),
        "oncorefiner_config": Path("some", "config", "file", "path"),
        "oncorefiner_nextflow_opts": '"-resume -revision d876cc0b576892210bc52c1486c3eec3d3aaa1de -profile singularity -with-tower https://cg-tower-stage.scilifelab.se/api -name updog_oncorefiner " Semi Fixed',
        "outdir": Path("path", "to", "analysis", "directory"),
        "sample_id_normal": "norman",
        "sample_id_tumor": "truman",
        "sex": SexOptions.FEMALE,
        "some": "content",
    }


@pytest.fixture
def expected_tumor_only_contents(fs: FakeFilesystem) -> dict:
    return {
        "case_id": "updog",
        "oncoanalyser_config": Path("some", "config", "file", "path"),
        "oncoanalyser_nextflow_opts": '"-resume -revision 3.0.0-with-linx-cobalt-amber-stub-fix  -profile singularity -with-tower https://cg-tower-stage.scilifelab.se/api -name updog_oncoanalyser " Semi Fixed',
        "oncoanalyser_samplesheet": Path("some", "sample", "sheet", "path"),
        "oncorefiner_config": Path("some", "config", "file", "path"),
        "oncorefiner_nextflow_opts": '"-resume -revision d876cc0b576892210bc52c1486c3eec3d3aaa1de -profile singularity -with-tower https://cg-tower-stage.scilifelab.se/api -name updog_oncorefiner " Semi Fixed',
        "outdir": Path("path", "to", "analysis", "directory"),
        "sample_id_tumor": "truman",
        "sex": SexOptions.FEMALE,
        "some": "content",
    }


def test_create_tumor_normal_success(
    expected_tumor_normal_contents: dict, fs: FakeFilesystem, mocker: MockerFixture
):
    # GIVEN a tumor normal case
    status_db: Store = create_autospec(Store)
    normal_sample: Sample = create_autospec(Sample, internal_id="norman", is_tumour=False)
    abnormal_sample: Sample = create_autospec(
        Sample, internal_id="truman", is_tumour=True, sex=SexOptions.FEMALE
    )
    case: Case = create_autospec(Case, samples=[abnormal_sample, normal_sample])
    case.get_nextflow_config_file_path = Mock(return_value=Path("some", "config", "file", "path"))
    case.get_nextflow_analysis_directory = Mock(
        return_value=Path("path", "to", "analysis", "directory")
    )
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN some workflow parameters
    params_path = Path("path", "to", "servers")
    contents = {"some": "content"}
    fs.create_file(contents=yaml.dump(contents), file_path=params_path)

    write_yaml_spy = mocker.spy(oncoflow_params_file_creator, "write_yaml_nextflow_style")
    fs.create_dir("some")

    # WHEN creating the oncoflow params file
    params_file_creator = OncoflowParamsFileCreator(
        params=params_path, root="peppar", status_db=status_db
    )
    params_file_creator.create(
        case_id="updog",
        file_path=Path("some", "path"),
        sample_sheet_path=Path("some", "sample", "sheet", "path"),
    )

    # THEN the case params file was created with the expected values
    write_yaml_spy.assert_called_once_with(
        file_path=Path("some", "path"), content=expected_tumor_normal_contents
    )


def test_create_tumor_only_success(
    expected_tumor_only_contents: dict, fs: FakeFilesystem, mocker: MockerFixture
):
    # GIVEN a tumor normal case
    status_db: Store = create_autospec(Store)
    tumor_sample: Sample = create_autospec(
        Sample, internal_id="truman", is_tumour=True, sex=SexOptions.FEMALE
    )
    case: Case = create_autospec(Case, samples=[tumor_sample])
    case.get_nextflow_config_file_path = Mock(return_value=Path("some", "config", "file", "path"))
    case.get_nextflow_analysis_directory = Mock(
        return_value=Path("path", "to", "analysis", "directory")
    )
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN some workflow parameters
    params_path = Path("path", "to", "servers")
    contents = {"some": "content"}
    fs.create_file(contents=yaml.dump(contents), file_path=params_path)

    write_yaml_spy = mocker.spy(oncoflow_params_file_creator, "write_yaml_nextflow_style")
    fs.create_dir("some")

    # WHEN creating the oncoflow params file
    params_file_creator = OncoflowParamsFileCreator(
        params=params_path, root="peppar", status_db=status_db
    )
    params_file_creator.create(
        case_id="updog",
        file_path=Path("some", "path"),
        sample_sheet_path=Path("some", "sample", "sheet", "path"),
    )

    # THEN the case params file was created with the expected values
    write_yaml_spy.assert_called_once_with(
        file_path=Path("some", "path"), content=expected_tumor_only_contents
    )


def test_create_tumor_only_duplicated_values(fs: FakeFilesystem, mocker: MockerFixture):
    # GIVEN a tumor normal case
    status_db: Store = create_autospec(Store)
    tumor_sample: Sample = create_autospec(
        Sample, internal_id="truman", is_tumour=True, sex=SexOptions.FEMALE
    )
    case: Case = create_autospec(Case, samples=[tumor_sample])
    case.get_nextflow_config_file_path = Mock(return_value=Path("some", "config", "file", "path"))
    case.get_nextflow_analysis_directory = Mock(
        return_value=Path("path", "to", "analysis", "directory")
    )
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN some workflow parameters with value that already exist in the case parameters
    params_path = Path("path", "to", "servers")
    contents = {"some": "content", "case_id": "shittycow"}
    fs.create_file(contents=yaml.dump(contents), file_path=params_path)

    write_yaml_spy = mocker.spy(oncoflow_params_file_creator, "write_yaml_nextflow_style")
    fs.create_dir("some")

    # GIVEN a params file creator
    params_file_creator = OncoflowParamsFileCreator(
        params=params_path, root="peppar", status_db=status_db
    )

    # WHEN creating the oncoflow params file
    # THEN a CgDataError is raised
    with pytest.raises(CgDataError):
        params_file_creator.create(
            case_id="updog",
            file_path=Path("some", "path"),
            sample_sheet_path=Path("some", "sample", "sheet", "path"),
        )

    # THEN the case params file was not created
    write_yaml_spy.assert_not_called()


def test_create_normal_only_raises(fs: FakeFilesystem, mocker: MockerFixture):
    # GIVEN a tumor normal case
    status_db: Store = create_autospec(Store)
    normal_sample: Sample = create_autospec(
        Sample, internal_id="norman", is_tumour=False, sex=SexOptions.FEMALE
    )
    case: Case = create_autospec(Case, samples=[normal_sample])
    case.get_nextflow_config_file_path = Mock(return_value=Path("some", "config", "file", "path"))
    case.get_nextflow_analysis_directory = Mock(
        return_value=Path("path", "to", "analysis", "directory")
    )
    status_db.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN some workflow parameters with value that already exist in the case parameters
    params_path = Path("path", "to", "servers")
    contents = {"some": "content"}
    fs.create_file(contents=yaml.dump(contents), file_path=params_path)

    write_yaml_spy = mocker.spy(oncoflow_params_file_creator, "write_yaml_nextflow_style")
    fs.create_dir("some")

    # GIVEN a params file creator
    params_file_creator = OncoflowParamsFileCreator(
        params=params_path, root="peppar", status_db=status_db
    )

    # WHEN creating the oncoflow params file
    # THEN a MissingTumorSampleError is raised
    with pytest.raises(MissingTumourSampleError):
        params_file_creator.create(
            case_id="updog",
            file_path=Path("some", "path"),
            sample_sheet_path=Path("some", "sample", "sheet", "path"),
        )

    # THEN the case params file was not created
    write_yaml_spy.assert_not_called()
