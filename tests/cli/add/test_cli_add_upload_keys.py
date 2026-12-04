"""Tests for the add upload-keys CLI command."""

from pathlib import Path

from click.testing import CliRunner

from cg.cli.add import add
from cg.constants import EXIT_SUCCESS, Workflow
from cg.models.cg_config import CGConfig
from cg.store.models import UploadKeys
from cg.store.store import Store

UPLOAD_KEYS_YAML: str = """
raredisease_snv:
  file_type: vcf-snv-clinical
  workflow: raredisease
  upload_to_customer_inbox: true
  scout_key: vcf_snv
raredisease_sv:
  file_type: vcf-sv-clinical
  workflow: raredisease
  upload_to_customer_inbox: false
  scout_key: vcf_sv
  loqusdb_key: sv
"""


def _write_yaml(tmp_path: Path, content: str) -> Path:
    yaml_file: Path = Path(tmp_path, "upload_keys.yaml")
    yaml_file.write_text(content)
    return yaml_file


def test_add_upload_keys(base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path):
    # GIVEN a YAML file with two sections
    yaml_file: Path = _write_yaml(tmp_path, UPLOAD_KEYS_YAML)
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding the upload keys
    result = cli_runner.invoke(add, ["upload-keys", str(yaml_file)], obj=base_context)

    # THEN the command succeeds and one entry per section is stored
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
    cli_runner.invoke(add, ["upload-keys", str(yaml_file)], obj=base_context)
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding them again
    result = cli_runner.invoke(add, ["upload-keys", str(yaml_file)], obj=base_context)

    # THEN the command succeeds without adding duplicates
    assert result.exit_code == EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries


def test_add_upload_keys_dry_run(base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path):
    # GIVEN a YAML file with sections
    yaml_file: Path = _write_yaml(tmp_path, UPLOAD_KEYS_YAML)
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN running in dry-run mode
    result = cli_runner.invoke(add, ["upload-keys", str(yaml_file), "--dry-run"], obj=base_context)

    # THEN nothing is stored
    assert result.exit_code == EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries


def test_add_upload_keys_invalid_section(
    base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path
):
    # GIVEN a YAML file with an unknown workflow
    yaml_file: Path = _write_yaml(
        tmp_path,
        "bad:\n  file_type: x\n  workflow: not-a-workflow\n  upload_to_customer_inbox: true\n",
    )
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding the upload keys
    result = cli_runner.invoke(add, ["upload-keys", str(yaml_file)], obj=base_context)

    # THEN the command aborts and nothing is stored
    assert result.exit_code != EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries


def test_add_upload_keys_duplicate_in_file(
    base_context: CGConfig, cli_runner: CliRunner, tmp_path: Path
):
    # GIVEN a YAML file with two sections for the same file_type and workflow
    section: str = "  file_type: x\n  workflow: raredisease\n  upload_to_customer_inbox: true\n"
    yaml_file: Path = _write_yaml(tmp_path, f"a:\n{section}b:\n{section}")
    status_db: Store = base_context.status_db
    nr_entries: int = status_db._get_query(table=UploadKeys).count()

    # WHEN adding the upload keys
    result = cli_runner.invoke(add, ["upload-keys", str(yaml_file)], obj=base_context)

    # THEN the command aborts and nothing is stored
    assert result.exit_code != EXIT_SUCCESS
    assert status_db._get_query(table=UploadKeys).count() == nr_entries
