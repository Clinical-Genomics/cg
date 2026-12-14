from typing import Any

import pytest
from pydantic import ValidationError
from pytest import param

from cg.services.sync_pipeline_deliverables_service.models import PipelineDeliverablesFile


@pytest.fixture
def valid_entry() -> dict[str, Any]:
    return {
        "file_type": "krona_report",
        "upload_to_customer_inbox": True,
        "mandatory": ["NEVER"],
        "scout": {"key": "multiqc", "level": "case"},
        "loqusdb_key": "loqusdb",
        "chanjo_key": "chanjo",
    }


def test_upload_keys_file_valid_entry(valid_entry: dict[str, Any]):
    # GIVEN upload keys content with a valid entry

    # WHEN validating the content
    pipeline_deliverables_file = PipelineDeliverablesFile.model_validate([valid_entry])

    # THEN the entry is parsed
    assert pipeline_deliverables_file.root[0].file_type == "krona_report"


@pytest.mark.parametrize(
    "missing_field",
    [
        param("file_type", id="missing_file_type"),
        param("upload_to_customer_inbox", id="missing_upload_to_customer_inbox"),
        param("mandatory", id="missing_mandatory"),
    ],
)
def test_upload_keys_file_missing_required_field(valid_entry: dict[str, Any], missing_field: str):
    # GIVEN an entry missing a required field
    valid_entry.pop(missing_field)

    # WHEN validating the content
    # THEN a validation error is raised
    with pytest.raises(ValidationError):
        PipelineDeliverablesFile.model_validate([valid_entry])


def test_upload_keys_file_empty_mandatory(valid_entry: dict[str, Any]):
    # GIVEN an entry with an empty mandatory list
    valid_entry["mandatory"] = []

    # WHEN validating the content
    # THEN a validation error is raised
    with pytest.raises(ValidationError):
        PipelineDeliverablesFile.model_validate([valid_entry])


def test_upload_keys_file_invalid_mandatory_condition(valid_entry: dict[str, Any]):
    # GIVEN an entry with a mandatory value that is not a MandatoryCondition
    valid_entry["mandatory"] = ["UNEXISTENT_RULE"]

    # WHEN validating the content
    # THEN a validation error is raised
    with pytest.raises(ValidationError):
        PipelineDeliverablesFile.model_validate([valid_entry])


@pytest.mark.parametrize(
    "scout",
    [
        param({"level": "case"}, id="missing_key"),
        param({"key": "multiqc"}, id="missing_level"),
        param({"key": "multiqc", "level": "invalid_level"}, id="invalid_level"),
    ],
)
def test_upload_keys_file_invalid_scout(valid_entry: dict[str, Any], scout: dict[str, str]):
    # GIVEN an entry with an invalid scout field
    valid_entry["scout"] = scout

    # WHEN validating the content
    # THEN a validation error is raised
    with pytest.raises(ValidationError):
        PipelineDeliverablesFile.model_validate([valid_entry])
