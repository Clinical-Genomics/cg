from datetime import datetime as dt

import pytest

from cg.constants import Priority
from cg.constants.constants import Workflow
from cg.constants.devices import RevioNames
from cg.constants.subject import Sex
from cg.exc import PacbioSequencingRunAlreadyExistsError
from cg.models.deliverables_mandatory_conditions import MandatoryCondition
from cg.services.illumina.data_transfer.models import IlluminaFlowCellDTO
from cg.services.run_devices.pacbio.data_transfer_service.dto import PacBioSequencingRunDTO
from cg.services.sync_pipeline_deliverables_service.models import (
    PipelineDeliverablesEntry,
    ScoutKey,
    ScoutLevel,
)
from cg.store.exc import EntryAlreadyExistsError, EntryNotFoundError
from cg.store.models import (
    ApplicationVersion,
    Collaboration,
    Customer,
    ExternalSample,
    Order,
    Organism,
    PacbioSequencingRun,
    Pool,
    Sample,
    UploadKeys,
    User,
)
from cg.store.store import Store


def test_add_collaboration(store: Store):
    # GIVEN an empty database
    collaboration_query = store._get_query(table=Collaboration)
    assert collaboration_query.first() is None
    internal_id, name = "cust_group", "Test customer group"

    # WHEN adding a new customer group
    new_collaboration = store.add_collaboration(internal_id=internal_id, name=name)
    store.session.add(new_collaboration)
    store.session.commit()

    # THEN it should be stored in the database
    assert collaboration_query.first() == new_collaboration


def test_add_user(store: Store):
    # GIVEN a database with a customer in it that we can connect the user to
    customer = store.add_customer(
        internal_id="custtest",
        name="Test Customer",
        scout_access=False,
        invoice_address="dummy street 1",
        invoice_reference="dummy nr",
    )
    store.session.add(customer)

    # WHEN adding a new user
    name, email = "Paul T. Anderson", "paul.anderson@magnolia.com"
    new_user = store.add_user(customer=customer, email=email, name=name)

    store.session.add(new_user)
    store.session.commit()

    # THEN it should be stored in the database
    assert store._get_query(table=User).first() == new_user


def test_add_microbial_sample(base_store: Store, helpers):
    # GIVEN an empty database
    sample_query = base_store._get_query(table=Sample)
    assert sample_query.first() is None
    customer_obj = helpers.ensure_customer(base_store)
    assert customer_obj
    name = "microbial_sample"
    organism_name = "e. coli"
    internal_id = "lims-id"
    reference_genome = "ref_gen"
    priority = "research"
    application_version = base_store._get_query(table=ApplicationVersion).first()
    base_store.add_organism(organism_name, organism_name, reference_genome)
    organism = base_store._get_query(table=Organism).first()

    # WHEN adding a new microbial sample
    new_sample = base_store.add_sample(
        name=name,
        sex=Sex.UNKNOWN,
        internal_id=internal_id,
        priority=priority,
        application_version=application_version,
        organism=organism,
        reference_genome=reference_genome,
    )
    new_sample.customer = customer_obj
    base_store.session.add(new_sample)
    base_store.session.commit()

    # THEN it should be stored in the database
    assert sample_query.one() == new_sample
    stored_microbial_sample = sample_query.one()
    assert stored_microbial_sample.name == name
    assert stored_microbial_sample.internal_id == internal_id
    assert stored_microbial_sample.reference_genome == reference_genome
    assert stored_microbial_sample.application_version == application_version
    assert stored_microbial_sample.priority_human == priority
    assert stored_microbial_sample.organism == organism


def test_add_sample_connected_to_pool(store: Store):
    # GIVEN a pool
    pool = Pool(id=1)

    # WHEN adding a sample
    sample = store.add_sample(
        name="sample-name",
        sex=Sex.FEMALE,
        internal_id="sample_name",
        priority=Priority.standard,
        pool=pool,
    )

    # THEN the sample should be connected to the pool
    assert sample.pool == pool


def test_add_pool(rml_pool_store: Store):
    """Tests whether new pools are invoiced as default."""
    # GIVEN a customer, an application_version and an order
    customer: Customer = rml_pool_store.get_customers()[0]
    application = rml_pool_store.get_application_by_tag(tag="RMLP05R800")
    app_version = (
        rml_pool_store._get_query(table=ApplicationVersion)
        .filter(ApplicationVersion.application_id == application.id)
        .first()
    )
    order: Order = rml_pool_store.get_order_by_ticket_id_strict(123456)

    # WHEN adding a new pool
    new_pool = rml_pool_store.add_pool(
        customer=customer,
        name="pool2",
        ordered=dt.now(),
        application_version=app_version,
        order=order,
    )

    rml_pool_store.session.add(new_pool)
    rml_pool_store.session.commit()
    # THEN the new pool should have no_invoice = False
    pool = rml_pool_store.get_pool_by_entry_id(entry_id=2)
    assert pool.no_invoice is False


def test_add_illumina_flow_cell(
    illumina_flow_cell_dto: IlluminaFlowCellDTO,
    illumina_flow_cell_internal_id: str,
    store: Store,
):
    # GIVEN an Illumina flow cell not in store
    with pytest.raises(EntryNotFoundError):
        store.get_illumina_flow_cell_by_internal_id(illumina_flow_cell_internal_id)

    # WHEN adding the flow cell to the store
    store.add_illumina_flow_cell(illumina_flow_cell_dto)

    # THEN it should be stored in the database
    assert (
        store.get_illumina_flow_cell_by_internal_id(illumina_flow_cell_internal_id).internal_id
        == illumina_flow_cell_dto.internal_id
    )


def test_add_illumina_flow_cell_already_exists(
    illumina_flow_cell_dto: IlluminaFlowCellDTO, illumina_flow_cell_internal_id: str, store: Store
):
    # GIVEN an Illumina flow cell not in store
    store.add_illumina_flow_cell(illumina_flow_cell_dto)
    assert store.get_illumina_flow_cell_by_internal_id(illumina_flow_cell_internal_id)

    # WHEN adding the flow cell to the store

    # THEN a EntryAlreadyExistsError should be raised
    with pytest.raises(EntryAlreadyExistsError):
        store.add_illumina_flow_cell(illumina_flow_cell_dto)


def test_create_pacbio_sequencing_run(store: Store):
    # GIVEN a Store without Pacbio sequencing runs
    assert not store._get_query(table=PacbioSequencingRun).all()

    # GIVEN a PacBioSequencingRunDTO
    pacbio_sequencing_run_dto = PacBioSequencingRunDTO(
        instrument_name=RevioNames.WILMA,
        run_id="r123_123_123",
        run_name="run-name",
        unique_id="unique-id",
    )

    # WHEN creating a Pacbio sequencing run in Store
    store.create_pacbio_sequencing_run(pacbio_sequencing_run_dto)

    # THEN the PacbioSequencingRun exists and has the correct attributes
    pacbio_sequencing_run: PacbioSequencingRun = store._get_query(table=PacbioSequencingRun).one()
    assert pacbio_sequencing_run.instrument_name == RevioNames.WILMA
    assert pacbio_sequencing_run.run_id == "r123_123_123"


def test_create_pacbio_sequencing_run_already_exists(store: Store):
    # GIVEN a Store with a Pacbio sequencing run
    pacbio_sequencing_run_dto = PacBioSequencingRunDTO(
        instrument_name=RevioNames.WILMA,
        run_id="r123_123_123",
        run_name="run-name",
        unique_id="unique-id",
    )
    store.create_pacbio_sequencing_run(pacbio_sequencing_run_dto)
    store.commit_to_store()
    assert store._get_query(table=PacbioSequencingRun).one()

    # GIVEN a PacBioSequencingRunDTO
    pacbio_sequencing_run_dto = PacBioSequencingRunDTO(
        instrument_name=RevioNames.WILMA,
        run_id="r123_123_123",
        run_name="run-name",
        unique_id="unique-id",
    )

    # WHEN creating the same Pacbio sequencing run in Store
    # THEN a PacbioSequencingRunAlreadyExistsError should be raised
    with pytest.raises(PacbioSequencingRunAlreadyExistsError):
        store.create_pacbio_sequencing_run(pacbio_sequencing_run_dto)


def test_add_external_sample(store: Store):
    # GIVEN a store with a customer
    customer: Customer = Customer(id=1)
    store.add_item_to_store(customer)

    # GIVEN customer_id, sample_name and customer_uploaded_at
    customer_id, sample_name, customer_uploaded_at = 1, "sample-name", dt.now()

    # WHEN calling add_external_sample
    external_sample: ExternalSample = store.add_external_sample(
        customer_id=customer_id, sample_name=sample_name, customer_uploaded_at=customer_uploaded_at
    )

    # THEN the external sample will have the correct fields
    assert external_sample.customer_id == customer.id
    assert external_sample.sample_name == sample_name
    assert external_sample.customer_uploaded_at == customer_uploaded_at

    # THEN an external sample should have been added to the session
    assert external_sample in store.session


def test_add_upload_keys(store: Store):
    # GIVEN an empty store
    # GIVEN a pipeline delivery entry
    pipeline_deliverables_entry = PipelineDeliverablesEntry(
        file_type="multiqc",
        upload_to_customer_inbox=True,
        mandatory=[MandatoryCondition.ALWAYS],
        scout=ScoutKey(key="multiqc_key", level=ScoutLevel.CASE),
        loqusdb_key="loqusdb_key",
        chanjo_key="chanjo_key",
    )

    # WHEN adding the upload key to the database
    added_key: UploadKeys = store.add_upload_keys(
        workflow=Workflow.TRANA_16S, pipeline_deliverables_entry=pipeline_deliverables_entry
    )

    # THEN the upload keys should be stored in the database
    assert added_key.file_type == pipeline_deliverables_entry.file_type
    assert added_key.workflow == Workflow.TRANA_16S
    assert added_key.scout_key == pipeline_deliverables_entry.scout.key  # type: ignore
    assert added_key.scout_level == pipeline_deliverables_entry.scout.level  # type: ignore
    assert added_key.chanjo_key == pipeline_deliverables_entry.chanjo_key
    assert added_key.loqusdb_key == pipeline_deliverables_entry.loqusdb_key
    assert (
        added_key.upload_to_customer_inbox == pipeline_deliverables_entry.upload_to_customer_inbox
    )
    assert added_key.is_archived is False


def test_add_upload_keys_no_scout_fields(store: Store):
    # GIVEN an empty store
    ## GIVEN a pipeline delivery entry without scout fields
    pipeline_deliverables_entry = PipelineDeliverablesEntry(
        file_type="multiqc",
        upload_to_customer_inbox=True,
        mandatory=[MandatoryCondition.ALWAYS],
        scout=None,
        loqusdb_key="loqusdb_key",
        chanjo_key="chanjo_key",
    )

    # WHEN adding the upload key to the database
    added_key: UploadKeys = store.add_upload_keys(
        workflow=Workflow.TRANA_16S, pipeline_deliverables_entry=pipeline_deliverables_entry
    )

    # THEN the upload keys should be stored in the database with None for scout fields
    assert added_key.file_type == pipeline_deliverables_entry.file_type
    assert added_key.workflow == Workflow.TRANA_16S
    assert added_key.scout_key is None
    assert added_key.scout_level is None
    assert added_key.chanjo_key == pipeline_deliverables_entry.chanjo_key
    assert added_key.loqusdb_key == pipeline_deliverables_entry.loqusdb_key
    assert (
        added_key.upload_to_customer_inbox == pipeline_deliverables_entry.upload_to_customer_inbox
    )
    assert added_key.is_archived is False
