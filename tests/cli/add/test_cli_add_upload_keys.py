"""Tests for the add upload-keys CLI command."""

import logging
from pathlib import Path

import pytest
from click.testing import CliRunner

from cg.cli.add import add
from cg.constants import EXIT_SUCCESS, Workflow
from cg.models.cg_config import CGConfig
from cg.store.models import UploadKeys
from cg.store.store import Store

UPLOAD_KEYS_YAML: str = """
- file_type: vcf-snv-clinical
  upload_to_customer_inbox: true
  scout_key: vcf_snv
- file_type: vcf-sv-clinical
  upload_to_customer_inbox: false
  scout_key: vcf_sv
  loqusdb_key: sv
"""


def _write_yaml(tmp_path: Path, content: str) -> Path:
    yaml_file: Path = Path(tmp_path, "upload_keys.yaml")
    yaml_file.write_text(content)
    return yaml_file


def test_add_upload_keys(base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path):
    # GIVEN a YAML file with two entries
    yaml_file: Path = _write_yaml(tmp_path, UPLOAD_KEYS_YAML)
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding the upload keys
    result = cli_runner.invoke(
        add, ["upload-keys", str(yaml_file), "--workflow", "raredisease"], obj=base_context
    )

    # THEN the command succeeds and one row per entry is stored
    assert result.exit_code == EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries + 2
    entry: UploadKeys = status_db.get_upload_keys_by_file_type_and_workflow(
        file_type="vcf-sv-clinical", workflow=Workflow.RAREDISEASE
    )
    assert entry.scout_key == "vcf_sv"
    assert entry.loqusdb_key == "sv"
    assert entry.chanjo_key is None
    assert entry.upload_to_customer_inbox is False
    assert entry.is_archived is False


def test_add_upload_keys_skips_existing(
    base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path
):
    # GIVEN a YAML file whose entries have already been added
    yaml_file: Path = _write_yaml(tmp_path, UPLOAD_KEYS_YAML)
    status_db: Store = base_context.status_db
    cli_runner.invoke(
        add, ["upload-keys", str(yaml_file), "--workflow", "raredisease"], obj=base_context
    )
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding them again
    result = cli_runner.invoke(
        add, ["upload-keys", str(yaml_file), "--workflow", "raredisease"], obj=base_context
    )

    # THEN the command succeeds without adding duplicates
    assert result.exit_code == EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries


def test_add_upload_keys_dry_run(base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path):
    # GIVEN a YAML file with entries
    yaml_file: Path = _write_yaml(tmp_path, UPLOAD_KEYS_YAML)
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN running in dry-run mode
    result = cli_runner.invoke(
        add,
        ["upload-keys", str(yaml_file), "--workflow", "raredisease", "--dry-run"],
        obj=base_context,
    )

    # THEN nothing is stored
    assert result.exit_code == EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries


def test_add_upload_keys_invalid_entry(
    base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path
):
    # GIVEN a YAML file with an entry missing a mandatory field
    yaml_file: Path = _write_yaml(tmp_path, "- file_type: x\n")
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding the upload keys
    result = cli_runner.invoke(
        add, ["upload-keys", str(yaml_file), "--workflow", "raredisease"], obj=base_context
    )

    # THEN the command aborts and nothing is stored
    assert result.exit_code != EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries


def test_add_upload_keys_ignores_extra_fields(
    base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path, caplog: pytest.LogCaptureFixture
):
    # GIVEN a YAML file with an entry containing unknown fields
    yaml_file: Path = _write_yaml(
        tmp_path,
        "- file_type: krona_report\n  upload_to_customer_inbox: true\n"
        "  id: SAMPLEID\n  paths:\n  - some/path.html\n  mandatory: true\n",
    )
    status_db: Store = base_context.status_db
    caplog.set_level(logging.WARNING)

    # WHEN adding the upload keys
    result = cli_runner.invoke(
        add, ["upload-keys", str(yaml_file), "--workflow", "taxprofiler"], obj=base_context
    )

    # THEN the command succeeds and the entry is stored
    assert result.exit_code == EXIT_SUCCESS
    assert status_db.get_upload_keys_by_file_type_and_workflow(
        file_type="krona_report", workflow=Workflow.TAXPROFILER
    )

    # THEN a warning about the ignored fields is logged
    assert "Ignoring unexpected fields id, paths, mandatory" in caplog.text


def test_add_upload_keys_duplicate_in_file(
    base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path
):
    # GIVEN a YAML file with two entries for the same file_type
    entry: str = "- file_type: x\n  upload_to_customer_inbox: true\n"
    yaml_file: Path = _write_yaml(tmp_path, entry + entry)
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding the upload keys
    result = cli_runner.invoke(
        add, ["upload-keys", str(yaml_file), "--workflow", "raredisease"], obj=base_context
    )

    # THEN the command aborts and nothing is stored
    assert result.exit_code != EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries
