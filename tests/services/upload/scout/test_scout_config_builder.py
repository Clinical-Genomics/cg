from unittest.mock import Mock, create_autospec

import pytest
from housekeeper.store.models import File
from pydantic import ValidationError

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims import LimsAPI
from cg.models.scout.scout_load_config import OncoflowLoadConfig
from cg.services.upload.scout.extensions.oncoflow_scout_extension import OncoflowScoutExtension
from cg.services.upload.scout.scout_config_builder import (
    DuplicateScoutFileError,
    ScoutConfigBuilder,
)
from cg.store.models import Analysis, ScoutLevel, UploadKeys
from cg.store.store import Store
from tests.services.upload.scout.conftest import create_query
from tests.typed_mock import TypedMock


def test_build_oncoflow_load_config(
    oncoflow_analysis: Analysis,
    oncoflow_housekeeper_api: TypedMock[HousekeeperAPI],
    oncoflow_lims_api: LimsAPI,
    scout_upload_keys_store: TypedMock[Store],
):
    # GIVEN a Scout config builder with the Oncoflow extension
    builder = ScoutConfigBuilder(
        extension=OncoflowScoutExtension(lims_api=oncoflow_lims_api, rank_score_threshold=-100),
        housekeeper_api=oncoflow_housekeeper_api.as_type,
        status_db=scout_upload_keys_store.as_type,
    )

    # WHEN building the load config
    load_config = builder.build(oncoflow_analysis)

    # THEN an Oncoflow load config is returned
    assert isinstance(load_config, OncoflowLoadConfig)

    # THEN sample files were fetched from the analysis version, tagged with the sample ID
    oncoflow_housekeeper_api.as_mock.files.assert_any_call(
        version=12, file_types=["cram"], tags={"ACC1A1"}
    )

    # THEN it dumps to plain values matching the Oncoflow Scout config
    assert load_config.model_dump(mode="json", exclude_none=True) == {
        "analysis_date": "2026-11-01T23:04:56",
        "default_gene_panels": [],
        "family": "case_id",
        "family_name": "case_name",
        "human_genome_build": "38",
        "oncoanalyser_orange_report": "/orange.pdf",
        "owner": "cust000",
        "rank_score_threshold": -100,
        "synopsis": "Synopsis",
        "track": "cancer",
        "vcf_cancer": "/snv.vcf.gz",
        "samples": [
            {
                "alignment_path": "/tumour.cram",
                "analysis_type": "wgs",
                "father": "0",
                "mother": "0",
                "phenotype": "affected",
                "sample_id": "ACC1A1",
                "sample_name": "tumour",
                "sex": "male",
                "subject_id": "patient0",
                "tissue_type": "tissue (FFPE)",
                "tumor_purity": 0.5,
            },
            {
                "alignment_path": "/normal.cram",
                "analysis_type": "wgs",
                "father": "0",
                "mother": "0",
                "phenotype": "unaffected",
                "sample_id": "ACC1A2",
                "sample_name": "normal",
                "sex": "male",
                "subject_id": "patient0",
                "tissue_type": "blood",
                "tumor_purity": 0.0,
            },
        ],
    }


def test_build_with_unknown_scout_key_fails(
    oncoflow_analysis: Analysis,
    oncoflow_housekeeper_api: TypedMock[HousekeeperAPI],
    oncoflow_lims_api: LimsAPI,
    scout_upload_keys_store: TypedMock[Store],
):
    # GIVEN an upload key with a mistyped Scout key
    scout_upload_keys_store.as_type.get_upload_keys_for_scout = Mock(
        side_effect=lambda workflow, scout_level: (
            [
                create_autospec(UploadKeys, file_type="snv-vcf", scout_key="vcf_cancer"),
                create_autospec(
                    UploadKeys, file_type="orange-report", scout_key="orange_report_typo"
                ),
            ]
            if scout_level == ScoutLevel.CASE
            else [create_autospec(UploadKeys, file_type="cram", scout_key="alignment_path")]
        )
    )
    builder = ScoutConfigBuilder(
        extension=OncoflowScoutExtension(lims_api=oncoflow_lims_api, rank_score_threshold=-100),
        housekeeper_api=oncoflow_housekeeper_api.as_type,
        status_db=scout_upload_keys_store.as_type,
    )

    # WHEN building the load config
    # THEN validation fails on the unknown key
    with pytest.raises(ValidationError, match="orange_report_typo"):
        builder.build(oncoflow_analysis)


def test_build_with_missing_mandatory_file_fails(
    oncoflow_analysis: Analysis,
    oncoflow_lims_api: LimsAPI,
    scout_upload_keys_store: TypedMock[Store],
):
    # GIVEN a Housekeeper bundle without the SNV VCF
    housekeeper_api: HousekeeperAPI = create_autospec(HousekeeperAPI)
    housekeeper_api.files = Mock(
        side_effect=[
            create_query([create_autospec(File, file_type="orange-report", full_path="/o.pdf")]),
            create_query([create_autospec(File, file_type="cram", full_path="/tumour.cram")]),
            create_query([create_autospec(File, file_type="cram", full_path="/normal.cram")]),
        ]
    )
    builder = ScoutConfigBuilder(
        extension=OncoflowScoutExtension(lims_api=oncoflow_lims_api, rank_score_threshold=-100),
        housekeeper_api=housekeeper_api,
        status_db=scout_upload_keys_store.as_type,
    )

    # WHEN building the load config
    # THEN validation fails on the missing VCF
    with pytest.raises(ValidationError, match="vcf_cancer"):
        builder.build(oncoflow_analysis)


def test_build_with_duplicate_files_fails(
    oncoflow_analysis: Analysis,
    oncoflow_lims_api: LimsAPI,
    scout_upload_keys_store: TypedMock[Store],
):
    # GIVEN a Housekeeper bundle with two files of the same file type
    housekeeper_api: HousekeeperAPI = create_autospec(HousekeeperAPI)
    housekeeper_api.files = Mock(
        return_value=create_query(
            [
                create_autospec(File, file_type="snv-vcf", full_path="/a.vcf.gz"),
                create_autospec(File, file_type="snv-vcf", full_path="/b.vcf.gz"),
            ]
        )
    )
    builder = ScoutConfigBuilder(
        extension=OncoflowScoutExtension(lims_api=oncoflow_lims_api, rank_score_threshold=-100),
        housekeeper_api=housekeeper_api,
        status_db=scout_upload_keys_store.as_type,
    )

    # WHEN building the load config
    # THEN an error is raised instead of silently picking one file
    with pytest.raises(DuplicateScoutFileError):
        builder.build(oncoflow_analysis)
