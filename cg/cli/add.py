import logging
from pathlib import Path

import rich_click as click
from pydantic import ValidationError

from cg.cli.utils import CLICK_CONTEXT_SETTINGS, is_case_name_allowed
from cg.constants import DataDelivery, Priority, Workflow
from cg.constants.archiving import PDC_ARCHIVE_LOCATION
from cg.constants.cli_options import DRY_RUN, FORCE
from cg.constants.constants import StatusOptions
from cg.constants.lims import LimsStatus
from cg.constants.subject import Sex
from cg.io.yaml import read_yaml
from cg.meta.transfer.external_data import ExternalDataAPI
from cg.models.cg_config import CGConfig
from cg.models.upload_keys import UploadKeysEntry, UploadKeysFile
from cg.store.models import (
    Application,
    Case,
    CaseSample,
    Collaboration,
    Customer,
    Order,
    Panel,
    Sample,
    User,
)
from cg.store.store import Store
from cg.utils.click.EnumChoice import EnumChoice

LOG = logging.getLogger(__name__)


@click.group(context_settings=CLICK_CONTEXT_SETTINGS)
def add():
    """Add new things to the database."""
    pass


@add.command("customer")
@click.argument("internal_id")
@click.argument("name")
@click.option(
    "-cg",
    "--collaboration-internal-ids",
    "collaboration_internal_ids",
    multiple=True,
    help="List of internal IDs for the collaborations the customer should belong to",
)
@click.option(
    "-ia",
    "--invoice-address",
    "invoice_address",
    required=True,
    help="Street address, Post code, City",
)
@click.option(
    "-ir",
    "--invoice-reference",
    "invoice_reference",
    required=True,
    help="Invoice reference (text)",
)
@click.option(
    "-da",
    "--data-archive-location",
    "data_archive_location",
    help="Specifies where to store data for the customer.",
    default=PDC_ARCHIVE_LOCATION,
    show_default=True,
    required=False,
)
@click.option(
    "-ic",
    "--is-clinical",
    "is_clinical",
    help="Set to true to indicate that this customer is clinical"
    " and handle data storage accordingly, i.e. for 10 years instead if 2 years.",
    is_flag=True,
    default=False,
    show_default=True,
    required=False,
)
@click.pass_obj
def add_customer(
    context: CGConfig,
    internal_id: str,
    name: str,
    collaboration_internal_ids: list[str] | None,
    invoice_address: str,
    invoice_reference: str,
    data_archive_location: str,
    is_clinical: bool,
):
    """Add a new customer with a unique internal id and name."""
    collaboration_internal_ids = collaboration_internal_ids or []
    status_db: Store = context.status_db

    existing_customer: Customer = status_db.get_customer_by_internal_id(
        customer_internal_id=internal_id
    )
    if existing_customer:
        LOG.error(f"{existing_customer.name}: customer already added")
        raise click.Abort

    collaborations: list[Collaboration] = [
        status_db.get_collaboration_by_internal_id(internal_id=collaboration_internal_id)
        for collaboration_internal_id in collaboration_internal_ids
    ]

    new_customer: Customer = status_db.add_customer(
        internal_id=internal_id,
        name=name,
        invoice_address=invoice_address,
        invoice_reference=invoice_reference,
        data_archive_location=data_archive_location,
        is_clinical=is_clinical,
    )
    for collaboration in collaborations:
        new_customer.collaborations.append(collaboration)
    status_db.session.add(new_customer)
    status_db.session.commit()
    message: str = f"customer added: {new_customer.internal_id} ({new_customer.id})"
    LOG.info(message)


@add.command("user")
@click.option("-a", "--admin", is_flag=True, help="make the user an admin")
@click.option(
    "-c",
    "--customer",
    "customer_id",
    required=True,
    help="internal ID for the customer of the user",
)
@click.argument("email")
@click.argument("name")
@click.pass_obj
def add_user(context: CGConfig, admin: bool, customer_id: str, email: str, name: str):
    """Add a new user with an EMAIL (login) and a NAME (full)."""
    status_db: Store = context.status_db

    customer_obj: Customer = status_db.get_customer_by_internal_id(customer_internal_id=customer_id)
    existing_user: User = status_db.get_user_by_email(email=email)
    if existing_user:
        LOG.error(f"{existing_user.name}: user already added")
        raise click.Abort

    new_user: User = status_db.add_user(
        customer=customer_obj, email=email, name=name, is_admin=admin
    )
    status_db.session.add(new_user)
    status_db.session.commit()
    LOG.info(f"User added: {new_user.email} ({new_user.id})")


@add.command("sample")
@click.option("-l", "--lims", "lims_id", help="LIMS id for the sample")
@click.option(
    "-d", "--down-sampled", type=int, help="How many reads is the sample down sampled to?"
)
@click.option(
    "-s",
    "--sex",
    type=EnumChoice(Sex, use_value=False),
    required=True,
    help="Sample pedigree sex",
)
@click.option("-a", "--application-tag", required=True, help="application tag name")
@click.option(
    "-p",
    "--priority",
    type=EnumChoice(Priority, use_value=False),
    default="standard",
    help="Set the priority for the samples",
)
@click.option(
    "-t", "--original-ticket", required=True, help="Original ticket this sample is associated to."
)
@click.option(
    "-ls",
    "--lims-status",
    required=True,
    type=EnumChoice(LimsStatus),
    help="Lab status for the sample",
)
@click.argument("customer_id")
@click.argument("name")
@click.pass_obj
def add_sample(
    context: CGConfig,
    application_tag: str,
    customer_id: str,
    down_sampled: int | None,
    lims_id: str | None,
    lims_status: LimsStatus,
    name: str,
    original_ticket: str,
    priority: Priority,
    sex: Sex,
):
    """Add a sample for CUSTOMER_ID with a NAME (display)."""
    status_db: Store = context.status_db

    customer: Customer | None = status_db.get_customer_by_internal_id(
        customer_internal_id=customer_id
    )
    if not customer:
        LOG.error(f"Customer: {customer_id} not found")
        raise click.Abort
    application: Application | None = status_db.get_application_by_tag(tag=application_tag)
    if not application:
        LOG.error(f"Application: {application_tag} not found")
        raise click.Abort

    new_record: Sample = status_db.add_sample(
        downsampled_to=down_sampled,
        internal_id=lims_id,
        lims_status=lims_status,
        name=name,
        original_ticket=original_ticket,
        priority=priority,
        sex=sex,
    )
    new_record.application_version = status_db.get_current_application_version_by_tag(
        tag=application_tag
    )
    new_record.customer = customer
    status_db.add_item_to_store(new_record)
    status_db.commit_to_store()
    LOG.info(f"{new_record.internal_id}: new sample added")


@add.command("case")
@click.option(
    "--priority",
    type=EnumChoice(Priority, use_value=False),
    default="standard",
    help="analysis priority",
)
@click.option("-p", "--panel", "panel_abbreviations", multiple=True, help="default gene panels")
@click.option(
    "-a",
    "--analysis",
    "data_analysis",
    help="Analysis workflow",
    required=True,
    type=EnumChoice(Workflow),
)
@click.option(
    "-dd",
    "--data-delivery",
    "data_delivery",
    help="Update case data delivery",
    required=True,
    type=EnumChoice(DataDelivery),
)
@click.option("-t", "--ticket", help="Ticket number", required=True)
@click.argument("customer_id")
@click.argument("name")
@click.pass_obj
def add_case(
    context: CGConfig,
    priority: Priority,
    panel_abbreviations: tuple[str],
    data_analysis: Workflow,
    data_delivery: DataDelivery,
    customer_id: str,
    name: str,
    ticket: str,
):
    """Add a case with the given name and associated with the given customer"""
    status_db: Store = context.status_db

    customer: Customer | None = status_db.get_customer_by_internal_id(
        customer_internal_id=customer_id
    )
    if customer is None:
        LOG.error(f"{customer_id}: customer not found")
        raise click.Abort

    for panel_abbreviation in panel_abbreviations:
        panel: Panel | None = status_db.get_panel_by_abbreviation(abbreviation=panel_abbreviation)

        if panel is None:
            LOG.error(f"{panel_abbreviation}: panel not found")
            raise click.Abort

    if not is_case_name_allowed(name):
        LOG.error(f"Case name {name} is only allowed to contain letters, digits and dashes.")
        raise click.Abort

    new_case: Case = status_db.add_case(
        data_analysis=data_analysis,
        data_delivery=data_delivery,
        name=name,
        panels=list(panel_abbreviations),
        priority=priority,
        ticket=ticket,
    )
    order: Order | None = status_db.get_order_by_ticket_id(int(ticket))
    if not order:
        LOG.warning(f"No order found with ticket_id {ticket}")
        click.confirm("No order found for the given ticket, proceed?", default=False, abort=True)
        order_name: str = click.prompt("What should the new order's name be?")
        order = Order(
            customer_id=customer.id,
            name=order_name,
            ticket_id=int(ticket),
        )
    new_case.orders.append(order)

    new_case.customer = customer
    status_db.session.add(new_case)
    status_db.session.commit()
    LOG.info(f"{new_case.internal_id}: new case added")


@add.command("relationship")
@click.option("-m", "--mother-id", help="Sample ID for mother of sample")
@click.option("-f", "--father-id", help="Sample ID for father of sample")
@click.option("-s", "--status", type=EnumChoice(StatusOptions), required=True)
@click.option(
    "-d/-nd",
    "--delivery/--no-delivery",
    "should_deliver_sample",
    is_flag=True,
    required=True,
    help="Toggle whether case delivery should trigger sample delivery.",
)
@click.argument("case-id")
@click.argument("sample-id")
@click.pass_obj
def link_sample_to_case(
    context: CGConfig,
    mother_id: str | None,
    father_id: str | None,
    status: str,
    case_id: str,
    sample_id: str,
    should_deliver_sample: bool,
):
    """Create a link between a case id and a sample id."""
    status_db: Store = context.status_db
    mother: Sample | None = None
    father: Sample | None = None
    case_obj: Case = status_db.get_case_by_internal_id(internal_id=case_id)
    if case_obj is None:
        LOG.error(f"{case_id}: family not found")
        raise click.Abort

    sample: Sample = status_db.get_sample_by_internal_id(internal_id=sample_id)
    if sample is None:
        LOG.error(f"{sample_id}: sample not found")
        raise click.Abort

    if mother_id:
        mother: Sample = status_db.get_sample_by_internal_id(internal_id=mother_id)
        if mother is None:
            LOG.error(f"{mother_id}: mother not found")
            raise click.Abort

        if mother.sex != Sex.FEMALE:
            LOG.error(f"{mother_id}: mother is not {Sex.FEMALE}")
            raise click.Abort

    if father_id:
        father: Sample = status_db.get_sample_by_internal_id(internal_id=father_id)
        if father is None:
            LOG.error(f"{father_id}: father not found")
            raise click.Abort

        if father.sex != Sex.MALE:
            LOG.error(f"{father_id}: father is not {Sex.MALE}")
            raise click.Abort

    new_record: CaseSample = status_db.relate_sample(
        case=case_obj,
        sample=sample,
        status=status,
        mother=mother,
        father=father,
        should_deliver_sample=should_deliver_sample,
    )
    status_db.session.add(new_record)
    status_db.session.commit()
    LOG.info(f"related {case_id} to {sample_id}")


@add.command("upload-keys")
@click.argument("yaml_file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@DRY_RUN
@click.pass_obj
def add_upload_keys(context: CGConfig, yaml_file: Path, dry_run: bool):
    """Add one UploadKeys entry per section in YAML_FILE.

    \b
    Each top-level section is one entry, e.g.:
    raredisease_snv_vcf:
      file_type: vcf-snv-clinical
      workflow: raredisease
      upload_to_customer_inbox: true
      scout_key: vcf_snv          # optional
      loqusdb_key: null           # optional
      chanjo_key: null            # optional
      is_archived: false          # optional, default false

    Sections whose (file_type, workflow) already exist in the database are skipped.
    """
    status_db: Store = context.status_db
    try:
        upload_keys_file = UploadKeysFile.model_validate(read_yaml(yaml_file))
    except ValidationError as error:
        LOG.error(f"Invalid upload keys file {yaml_file}:\n{error}")
        raise click.Abort
    sections: dict[str, UploadKeysEntry] = upload_keys_file.root
    if not sections:
        LOG.warning(f"No sections found in {yaml_file}")
        return

    seen: set[tuple[str, Workflow]] = set()
    added_sections: list[str] = []
    for section_name, entry in sections.items():
        key: tuple[str, Workflow] = (entry.file_type, entry.workflow)
        if key in seen:
            LOG.error(
                f"Section {section_name}: duplicate file_type {entry.file_type} "
                f"for workflow {entry.workflow} in {yaml_file}"
            )
            raise click.Abort
        seen.add(key)
        if status_db.get_upload_keys_by_file_type_and_workflow(
            file_type=entry.file_type, workflow=entry.workflow
        ):
            LOG.warning(
                f"Section {section_name}: upload keys for file_type {entry.file_type} "
                f"and workflow {entry.workflow} already exist, skipping"
            )
            continue
        if not dry_run:
            status_db.add_upload_keys(**entry.model_dump())
        added_sections.append(section_name)
        LOG.info(
            f"Section {section_name}: adding upload keys for {entry.file_type} ({entry.workflow})"
        )

    if dry_run:
        LOG.info(f"Dry run: would have added {len(added_sections)} upload keys entries")
        return
    status_db.commit_to_store()
    LOG.info(f"Added {len(added_sections)} upload keys entries from {yaml_file}")


@add.command("external")
@click.option(
    "-t",
    "--ticket",
    type=str,
    help="Ticket id",
    required=True,
)
@DRY_RUN
@click.pass_obj
def download_external_delivery_data_to_hpc(context: CGConfig, ticket: str, dry_run: bool):
    """Downloads external data from the delivery server and places it in appropriate folder on
    the HPC"""
    external_data_api = ExternalDataAPI(config=context)
    external_data_api.transfer_sample_files_from_source(ticket=ticket, dry_run=dry_run)


@add.command("external-hk")
@click.option(
    "-t",
    "--ticket",
    type=str,
    help="Ticket id",
    required=True,
)
@DRY_RUN
@FORCE
@click.pass_obj
def add_external_data_to_hk(context: CGConfig, ticket: str, dry_run: bool, force: bool):
    """Adds external data to Housekeeper"""
    external_data_api = ExternalDataAPI(config=context)
    external_data_api.add_external_data_to_housekeeper(ticket=ticket, dry_run=dry_run, force=force)
