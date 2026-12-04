"""Tests for the scout upload API"""

from datetime import datetime
from pathlib import Path

import pytest
from housekeeper.store.models import File, Version

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.io.yaml import read_yaml
from cg.meta.upload.scout.scout_config_builder import ScoutConfigBuilder
from cg.meta.upload.scout.uploadscoutapi import SCOUT_LOAD_CONFIG_FILE_NAME, UploadScoutAPI
from cg.models.scout.scout_load_config import ScoutLoadConfig
from tests.store_helpers import StoreHelpers


def test_unlinked_family_is_linked(
    raredisease_config_builder: ScoutConfigBuilder, delivery_report_html: Path
):
    """Test that is_family check fails when samples are not linked"""
    # GIVEN a upload scout api and case data for a case without linked individuals
    family_data: ScoutLoadConfig = ScoutLoadConfig(
        **{
            "samples": [
                {"sample_id": "ADM2", "father": "0", "mother": "0"},
                {"sample_id": "ADM3", "father": "0", "mother": "0"},
            ],
            "delivery_report": delivery_report_html.as_posix(),
        }
    )
    # WHEN running the check if case is linked
    res = raredisease_config_builder.is_family_case(load_config=family_data)
    # THEN assert that the test returns False
    assert res is False


def test_family_is_linked(
    raredisease_config_builder: ScoutConfigBuilder, delivery_report_html: Path
):
    """Test that is_family returns true when samples are linked"""
    # GIVEN a upload scout api and case data for a linked case

    family_data: ScoutLoadConfig = ScoutLoadConfig(
        **{
            "samples": [
                {"sample_id": "ADM1", "father": "ADM2", "mother": "ADM3"},
                {"sample_id": "ADM2", "father": "0", "mother": "0"},
                {"sample_id": "ADM3", "father": "0", "mother": "0"},
            ],
            "delivery_report": delivery_report_html.as_posix(),
        }
    )
    # WHEN running the check if case is linked
    res = raredisease_config_builder.is_family_case(family_data)
    # THEN assert that the test returns True
    assert res is True


def test_save_config_creates_file(
    upload_scout_api: UploadScoutAPI, mip_load_config: ScoutLoadConfig, tmp_file
):
    """ "Tests that save config creates a file"""

    # GIVEN a scout_config object and a path to save it on

    # WHEN calling method to save config
    upload_scout_api.save_config_file(upload_config=mip_load_config, file_path=tmp_file)

    # THEN the config should exist on disk
    assert tmp_file.exists()


def test_save_config_creates_yaml(
    upload_scout_api: UploadScoutAPI, mip_load_config: ScoutLoadConfig, tmp_file: Path
):
    """Tests that the file created by save_config_file create a yaml"""

    # GIVEN a scout_config dict and a path to save it on

    # WHEN calling method to save config
    upload_scout_api.save_config_file(upload_config=mip_load_config, file_path=tmp_file)

    # THEN it is possible to read the file as yaml
    assert read_yaml(file_path=tmp_file)


@pytest.fixture
def upload_scout_api_real_hk(
    upload_scout_api: UploadScoutAPI, real_housekeeper_api: HousekeeperAPI
) -> UploadScoutAPI:
    """Return an upload Scout API backed by a real Housekeeper API."""
    upload_scout_api.housekeeper = real_housekeeper_api
    return upload_scout_api


@pytest.fixture
def scout_bundle_version(
    real_housekeeper_api: HousekeeperAPI, case_id: str, helpers: StoreHelpers
) -> Version:
    """Return an empty Housekeeper bundle version for a case."""
    return helpers.ensure_hk_version(
        store=real_housekeeper_api,
        bundle_data={"name": case_id, "created_at": datetime.now(), "files": []},
    )


def test_add_scout_config_to_hk(
    upload_scout_api_real_hk: UploadScoutAPI,
    mip_load_config: ScoutLoadConfig,
    scout_bundle_version: Version,
    case_id: str,
):
    """Test that the Scout load config is written directly into the Housekeeper bundle."""
    # GIVEN a case with a Housekeeper bundle without a Scout load config
    housekeeper_api: HousekeeperAPI = upload_scout_api_real_hk.housekeeper

    # WHEN adding the Scout load config to Housekeeper
    hk_file: File = upload_scout_api_real_hk.add_scout_config_to_hk(
        upload_config=mip_load_config, case_id=case_id
    )

    # THEN the file is written to the bundle version directory and is included in Housekeeper
    expected_path = Path(
        housekeeper_api.get_version_root_dir(scout_bundle_version), SCOUT_LOAD_CONFIG_FILE_NAME
    )
    assert Path(hk_file.full_path) == expected_path
    assert hk_file.is_included
    assert read_yaml(file_path=expected_path)

    # THEN the file is tagged as a Scout load config
    assert UploadScoutAPI.get_load_config_tag() in housekeeper_api.get_tag_names_from_file(hk_file)


def test_add_scout_config_to_hk_existing_file(
    upload_scout_api_real_hk: UploadScoutAPI,
    mip_load_config: ScoutLoadConfig,
    scout_bundle_version: Version,
    case_id: str,
):
    """Test that an existing Scout load config is not replaced without the delete flag."""
    # GIVEN a case with a Scout load config in Housekeeper
    upload_scout_api_real_hk.add_scout_config_to_hk(upload_config=mip_load_config, case_id=case_id)

    # WHEN adding the Scout load config again without the delete flag
    # THEN a FileExistsError is raised
    with pytest.raises(FileExistsError):
        upload_scout_api_real_hk.add_scout_config_to_hk(
            upload_config=mip_load_config, case_id=case_id
        )


def test_add_scout_config_to_hk_replaces_existing_file(
    upload_scout_api_real_hk: UploadScoutAPI,
    mip_load_config: ScoutLoadConfig,
    scout_bundle_version: Version,
    case_id: str,
):
    """Test that an existing Scout load config is replaced when using the delete flag."""
    # GIVEN a case with a Scout load config in Housekeeper
    housekeeper_api: HousekeeperAPI = upload_scout_api_real_hk.housekeeper
    upload_scout_api_real_hk.add_scout_config_to_hk(upload_config=mip_load_config, case_id=case_id)

    # WHEN adding the Scout load config again with the delete flag
    hk_file: File = upload_scout_api_real_hk.add_scout_config_to_hk(
        upload_config=mip_load_config, case_id=case_id, delete=True
    )

    # THEN the new file exists on disk and is the only load config in the bundle
    assert Path(hk_file.full_path).exists()
    config_files: list[File] = housekeeper_api.get_files(
        bundle=case_id, tags=[UploadScoutAPI.get_load_config_tag()]
    ).all()
    assert config_files == [hk_file]


@pytest.mark.parametrize("delete", [False, True])
def test_add_scout_config_to_hk_untracked_file_on_disk(
    upload_scout_api_real_hk: UploadScoutAPI,
    mip_load_config: ScoutLoadConfig,
    scout_bundle_version: Version,
    case_id: str,
    delete: bool,
):
    """Test that a Scout load config on disk that is not in Housekeeper is never overwritten."""
    # GIVEN a Scout load config in the bundle version directory that is not in Housekeeper
    config_file_path: Path = upload_scout_api_real_hk.get_config_file_path(scout_bundle_version)
    config_file_path.parent.mkdir(parents=True, exist_ok=True)
    config_file_path.write_text("existing content")

    # WHEN adding the Scout load config to Housekeeper
    # THEN a FileExistsError is raised
    with pytest.raises(FileExistsError):
        upload_scout_api_real_hk.add_scout_config_to_hk(
            upload_config=mip_load_config, case_id=case_id, delete=delete
        )

    # THEN the existing file is untouched and nothing is added to Housekeeper
    assert config_file_path.read_text() == "existing content"
    assert not upload_scout_api_real_hk.housekeeper.get_files(
        bundle=case_id, tags=[UploadScoutAPI.get_load_config_tag()]
    ).all()
