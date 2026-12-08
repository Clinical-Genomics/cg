"""Handler to create data objects."""

import logging
from datetime import datetime

import petname
from sqlalchemy import Insert
from sqlalchemy.orm import Session

from cg.constants import DataDelivery, Priority, Workflow
from cg.constants.archiving import PDC_ARCHIVE_LOCATION
from cg.exc import PacbioSequencingRunAlreadyExistsError
from cg.models.orders.constants import OrderType
from cg.services.illumina.data_transfer.models import (
    IlluminaFlowCellDTO,
    IlluminaSampleSequencingMetricsDTO,
    IlluminaSequencingRunDTO,
)
from cg.services.run_devices.pacbio.data_transfer_service.dto import (
    PacBioSampleSequencingMetricsDTO,
    PacBioSequencingRunDTO,
    PacBioSMRTCellDTO,
    PacBioSMRTCellMetricsDTO,
)
from cg.store.crud.read import ReadHandler
from cg.store.database import get_session
from cg.store.exc import EntryAlreadyExistsError, EntryNotFoundError
from cg.store.models import (
    Analysis,
    Application,
    ApplicationLimitations,
    ApplicationVersion,
    Case,
    CaseSample,
    Collaboration,
    Customer,
    ExternalSample,
    IlluminaFlowCell,
    IlluminaSampleSequencingMetrics,
    IlluminaSequencingRun,
    Invoice,
    LabPrepMethodVersion,
    Order,
    OrderTypeApplication,
    Organism,
    PacbioSampleSequencingMetrics,
    PacbioSequencingRun,
    PacbioSMRTCell,
    PacbioSMRTCellMetrics,
    Panel,
    Pool,
    Sample,
    SampleLabPrepMethodVersion,
    User,
    order_case,
)

LOG = logging.getLogger(__name__)


class CreateMixin(ReadHandler):
    """Methods related to adding new data to the store."""

    def generate_readable_sample_id(self) -> str:
        """Generates a petname as sample internal id for development purposes. Not used in normal production flow."""
        while True:
            random_id: str = petname.Generate(3, separator="")
            if not self.get_sample_by_internal_id(random_id):
                return random_id

    def generate_readable_case_id(self) -> str:
        while True:
            random_id: str = petname.Generate(2, separator="", letters=10)
            if not self.get_case_by_internal_id(random_id):
                return random_id

    def add_customer(
        self,
        internal_id: str,
        name: str,
        invoice_address: str,
        invoice_reference: str,
        data_archive_location: str = PDC_ARCHIVE_LOCATION,
        scout_access: bool = False,
        is_clinical: bool = False,
        *args,
        **kwargs,
    ) -> Customer:
        """Build a new customer record."""

        return Customer(
            internal_id=internal_id,
            name=name,
            scout_access=scout_access,
            invoice_address=invoice_address,
            invoice_reference=invoice_reference,
            data_archive_location=data_archive_location,
            is_clinical=is_clinical,
            **kwargs,
        )

    def add_collaboration(self, internal_id: str, name: str, **kwargs) -> Collaboration:
        """Build a new customer group record."""

        return Collaboration(internal_id=internal_id, name=name, **kwargs)

    def add_user(self, customer: Customer, email: str, name: str, is_admin: bool = False) -> User:
        """Build a new user record."""

        new_user = User(name=name, email=email, is_admin=is_admin)
        new_user.customers.append(customer)
        return new_user

    def add_application(
        self,
        tag: str,
        prep_category: str,
        description: str,
        percent_kth: int,
        percent_reads_guaranteed: int,
        read_type: str,
        is_accredited: bool = False,
        min_sequencing_depth: int = 0,
        **kwargs,
    ) -> Application:
        """Build a new application record."""

        return Application(
            tag=tag,
            prep_category=prep_category,
            description=description,
            is_accredited=is_accredited,
            min_sequencing_depth=min_sequencing_depth,
            percent_kth=percent_kth,
            percent_reads_guaranteed=percent_reads_guaranteed,
            read_type=read_type,
            **kwargs,
        )

    def link_order_types_to_application(
        self, application: Application, order_types: list[OrderType]
    ) -> list[OrderTypeApplication]:
        new_orders: list = []
        for order_type in order_types:
            new_record = OrderTypeApplication(application=application, order_type=order_type)
            new_orders.append(new_record)
        return new_orders

    def add_application_version(
        self,
        application: Application,
        version: int,
        valid_from: datetime,
        prices: dict,
        **kwargs,
    ) -> ApplicationVersion:
        """Build a new application version record."""

        new_record = ApplicationVersion(version=version, valid_from=valid_from, **kwargs)
        for price_key in [
            Priority.standard.name,
            Priority.priority.name,
            Priority.express.name,
            Priority.research.name,
        ]:
            setattr(new_record, f"price_{price_key}", prices[price_key])
        new_record.application = application
        return new_record

    @staticmethod
    def add_application_limitation(
        application: Application,
        workflow: str,
        limitations: str,
        comment: str = "Dummy comment",
        created_at: datetime = datetime.now(),
        updated_at: datetime = datetime.now(),
        **kwargs,
    ) -> ApplicationLimitations:
        """Build a new application limitations record."""
        return ApplicationLimitations(
            application=application,
            workflow=workflow,
            limitations=limitations,
            comment=comment,
            created_at=created_at,
            updated_at=updated_at,
            **kwargs,
        )

    def add_sample(
        self,
        name: str,
        sex: str,
        comment: str = None,
        control: str = None,
        downsampled_to: int = None,
        internal_id: str = None,
        last_sequenced_at: datetime = None,
        ordered: datetime = None,
        pool: Pool | None = None,
        prepared_at: datetime = None,
        priority: Priority = None,
        received: datetime = None,
        original_ticket: str = None,
        tumour: bool = False,
        subject_id: str = None,
        **kwargs,
    ) -> Sample:
        """Build a new Sample record."""

        internal_id = internal_id or self.generate_readable_sample_id()
        priority = priority or (Priority.research if downsampled_to else Priority.standard)
        return Sample(
            comment=comment,
            control=control,
            downsampled_to=downsampled_to,
            internal_id=internal_id,
            is_tumour=tumour,
            last_sequenced_at=last_sequenced_at,
            name=name,
            ordered_at=ordered or datetime.now(),
            original_ticket=original_ticket,
            pool=pool,
            prepared_at=prepared_at,
            priority=priority,
            received_at=received,
            sex=sex,
            subject_id=subject_id,
            **kwargs,
        )

    def add_case(
        self,
        data_analysis: Workflow,
        data_delivery: DataDelivery,
        name: str,
        ticket: str,
        panels: list[str] | None = None,
        cohorts: list[str] | None = None,
        priority: Priority | None = Priority.standard,
        synopsis: str | None = None,
        customer_id: int | None = None,
        comment: str | None = None,
    ) -> Case:
        """Build a new Case record."""

        internal_id: str = self.generate_readable_case_id()
        return Case(
            comment=comment,
            cohorts=cohorts,
            data_analysis=str(data_analysis),
            data_delivery=str(data_delivery),
            internal_id=internal_id,
            name=name,
            panels=panels,
            priority=priority,
            synopsis=synopsis,
            tickets=ticket,
            customer_id=customer_id,
        )

    def relate_sample(
        self,
        case: Case,
        sample: Sample,
        status: str,
        should_deliver_sample: bool,
        mother: Sample = None,
        father: Sample = None,
    ) -> CaseSample:
        """Relate a sample record to a family record."""

        new_record: CaseSample = CaseSample(
            status=status, should_deliver_sample=should_deliver_sample
        )
        new_record.case = case
        new_record.sample = sample
        new_record.mother = mother
        new_record.father = father
        return new_record

    def add_analysis(
        self,
        workflow: Workflow,
        version: str | None = None,
        completed_at: datetime | None = None,
        primary: bool = False,
        uploaded: datetime | None = None,
        started_at: datetime | None = None,
        comment: str | None = None,
        **kwargs,
    ) -> Analysis:
        """Build a new Analysis record."""
        return Analysis(
            workflow=workflow,
            workflow_version=version,
            completed_at=completed_at,
            is_primary=primary,
            uploaded_at=uploaded,
            started_at=started_at,
            comment=comment,
            **kwargs,
        )

    def add_panel(
        self,
        customer: Customer,
        name: str,
        abbrev: str,
        version: float,
        date: datetime = None,
        genes: int = None,
    ) -> Panel:
        """Build a new panel record."""

        new_record = Panel(
            name=name, abbrev=abbrev, current_version=version, date=date, gene_count=genes
        )
        new_record.customer = customer
        return new_record

    def add_pool(
        self,
        customer: Customer,
        name: str,
        ordered: datetime,
        application_version: ApplicationVersion,
        order: Order,
        comment: str = None,
        received_at: datetime = None,
        invoice_id: int = None,
        no_invoice: bool = None,
        delivered_at: datetime = None,
        samples: list[Sample] | None = None,
    ) -> Pool:
        """Build a new Pool record."""

        new_record: Pool = Pool(
            name=name,
            ordered_at=ordered or datetime.now(),
            order=order,
            received_at=received_at,
            comment=comment,
            delivered_at=delivered_at,
            invoice_id=invoice_id,
            no_invoice=no_invoice,
            samples=samples or [],
        )
        new_record.customer = customer
        new_record.application_version = application_version
        return new_record

    def add_invoice(
        self,
        customer: Customer,
        samples: list[Sample] = None,
        microbial_samples: list[Sample] = None,
        pools: list[Pool] = None,
        comment: str = None,
        discount: int = 0,
        record_type: str = None,
        invoiced_at: datetime | None = None,
    ):
        """Build a new Invoice record."""

        new_id = self.new_invoice_id()
        new_invoice: Invoice = Invoice(
            comment=comment,
            discount=discount,
            id=new_id,
            record_type=record_type,
            invoiced_at=invoiced_at,
        )
        new_invoice.customer = customer
        for sample in samples or []:
            new_invoice.samples.append(sample)
        for microbial_sample in microbial_samples or []:
            new_invoice.samples.append(microbial_sample)
        for pool in pools or []:
            new_invoice.pools.append(pool)
        return new_invoice

    def add_organism(
        self,
        internal_id: str,
        name: str,
        reference_genome: str = None,
        verified: bool = False,
        **kwargs,
    ) -> Organism:
        """Build a new Organism record."""
        return Organism(
            internal_id=internal_id,
            name=name,
            reference_genome=reference_genome,
            verified=verified,
            **kwargs,
        )

    def add_order(self, customer: Customer, name: str, ticket_id: int, **kwargs) -> Order:
        """Build a new Order record."""
        order = Order(
            customer=customer,
            name=name,
            order_date=datetime.now(),
            ticket_id=ticket_id,
            **kwargs,
        )
        return order

    @staticmethod
    def link_case_to_order(order_id: int, case_id: int):
        insert_statement: Insert = order_case.insert().values(order_id=order_id, case_id=case_id)
        session: Session = get_session()
        session.execute(insert_statement)
        session.commit()

    def add_illumina_flow_cell(self, flow_cell_dto: IlluminaFlowCellDTO) -> IlluminaFlowCell:
        """Add a new Illumina flow cell to the status database as a pending transaction."""
        try:
            self.get_illumina_flow_cell_by_internal_id(flow_cell_dto.internal_id)
        except EntryNotFoundError:
            new_flow_cell = IlluminaFlowCell(
                internal_id=flow_cell_dto.internal_id,
                type=flow_cell_dto.type,
                model=flow_cell_dto.model,
            )
            self.add_item_to_store(new_flow_cell)
            LOG.debug(f"Flow cell added to status db: {new_flow_cell.internal_id}.")
            return new_flow_cell
        raise EntryAlreadyExistsError(f"Flow cell already exists: {flow_cell_dto.internal_id}")

    def add_illumina_sequencing_run(
        self, sequencing_run_dto: IlluminaSequencingRunDTO, flow_cell: IlluminaFlowCell
    ) -> IlluminaSequencingRun:
        """Add a new Illumina flow cell to the status database as a pending transaction."""
        new_sequencing_run = IlluminaSequencingRun(
            type=sequencing_run_dto.type,
            device=flow_cell,
            sequencer_type=sequencing_run_dto.sequencer_type,
            sequencer_name=sequencing_run_dto.sequencer_name,
            data_availability=sequencing_run_dto.data_availability,
            archived_at=sequencing_run_dto.archived_at,
            has_backup=sequencing_run_dto.has_backup,
            total_reads=sequencing_run_dto.total_reads,
            total_undetermined_reads=sequencing_run_dto.total_undetermined_reads,
            percent_undetermined_reads=sequencing_run_dto.percent_undetermined_reads,
            percent_q30=sequencing_run_dto.percent_q30,
            mean_quality_score=sequencing_run_dto.mean_quality_score,
            total_yield=sequencing_run_dto.total_yield,
            yield_q30=sequencing_run_dto.yield_q30,
            cycles=sequencing_run_dto.cycles,
            demultiplexing_software=sequencing_run_dto.demultiplexing_software,
            demultiplexing_software_version=sequencing_run_dto.demultiplexing_software_version,
            sequencing_started_at=sequencing_run_dto.sequencing_started_at,
            sequencing_completed_at=sequencing_run_dto.sequencing_completed_at,
            demultiplexing_started_at=sequencing_run_dto.demultiplexing_started_at,
            demultiplexing_completed_at=sequencing_run_dto.demultiplexing_completed_at,
        )
        self.add_item_to_store(new_sequencing_run)
        LOG.debug(f"Sequencing run added to status db: {new_sequencing_run.device.internal_id}.")
        return new_sequencing_run

    def add_illumina_sample_metrics_entry(
        self, metrics_dto: IlluminaSampleSequencingMetricsDTO, sequencing_run: IlluminaSequencingRun
    ) -> IlluminaSampleSequencingMetrics:
        """
        Add a new Illumina Sample Sequencing Metrics entry to the status database as a pending
        transaction.
        """
        sample: Sample = self.get_sample_by_internal_id(metrics_dto.sample_id)
        if not sample:
            self.rollback()
            raise EntryNotFoundError(f"Sample not found: {metrics_dto.sample_id}")
        new_metric = IlluminaSampleSequencingMetrics(
            sample=sample,
            instrument_run=sequencing_run,
            type=metrics_dto.type,
            flow_cell_lane=metrics_dto.flow_cell_lane,
            total_reads_in_lane=metrics_dto.total_reads_in_lane,
            base_passing_q30_percent=metrics_dto.base_passing_q30_percent,
            base_mean_quality_score=metrics_dto.base_mean_quality_score,
            yield_=metrics_dto.yield_,
            yield_q30=metrics_dto.yield_q30,
            created_at=metrics_dto.created_at,
        )
        self.add_item_to_store(new_metric)
        return new_metric

    def create_pac_bio_smrt_cell(self, run_device_dto: PacBioSMRTCellDTO) -> PacbioSMRTCell:
        LOG.debug(f"Creating Pacbio SMRT cell for {run_device_dto.internal_id}")
        if self.get_pac_bio_smrt_cell_by_internal_id(run_device_dto.internal_id):
            raise ValueError(f"SMRT cell with {run_device_dto.internal_id} already exists.")
        new_smrt_cell = PacbioSMRTCell(
            type=run_device_dto.type, internal_id=run_device_dto.internal_id
        )
        self.add_item_to_store(new_smrt_cell)
        return new_smrt_cell

    def create_pacbio_sequencing_run(
        self, pacbio_sequencing_run_dto: PacBioSequencingRunDTO
    ) -> PacbioSequencingRun:
        """Create a new PacBio sequencing run

        Raises PacbioSequencingRunAlreadyExistsError:
        - When run name already exists in the database
        """
        if (
            self._get_query(table=PacbioSequencingRun)
            .filter(PacbioSequencingRun.run_id == pacbio_sequencing_run_dto.run_id)
            .first()
        ):
            raise PacbioSequencingRunAlreadyExistsError(
                message=f"{pacbio_sequencing_run_dto.run_id} already exists."
            )
        else:
            LOG.debug(f"Creating Pacbio Sequencing Run for {pacbio_sequencing_run_dto.run_id}")
            sequencing_run = PacbioSequencingRun(
                instrument_name=pacbio_sequencing_run_dto.instrument_name,
                run_id=pacbio_sequencing_run_dto.run_id,
                run_name=pacbio_sequencing_run_dto.run_name,
                unique_id=pacbio_sequencing_run_dto.unique_id,
            )
            self.add_item_to_store(sequencing_run)
            return sequencing_run

    def create_pacbio_smrt_cell_metrics(
        self,
        sequencing_run: PacbioSequencingRun,
        smrt_cell_metrics_dto: PacBioSMRTCellMetricsDTO,
        smrt_cell: PacbioSMRTCell,
    ) -> PacbioSMRTCellMetrics:
        LOG.debug(f"Creating Pacbio SMRT cell metrics for SMRT cell {smrt_cell.internal_id}")
        new_sequencing_run = PacbioSMRTCellMetrics(
            barcoded_hifi_mean_read_length=smrt_cell_metrics_dto.barcoded_hifi_mean_read_length,
            barcoded_hifi_reads=smrt_cell_metrics_dto.barcoded_hifi_reads,
            barcoded_hifi_reads_percentage=smrt_cell_metrics_dto.barcoded_hifi_reads_percentage,
            barcoded_hifi_yield=smrt_cell_metrics_dto.barcoded_hifi_yield,
            barcoded_hifi_yield_percentage=smrt_cell_metrics_dto.barcoded_hifi_yield_percentage,
            completed_at=smrt_cell_metrics_dto.completed_at,
            control_mean_read_concordance=smrt_cell_metrics_dto.control_mean_read_concordance,
            control_mean_read_length=smrt_cell_metrics_dto.control_mean_read_length,
            control_mode_read_concordance=smrt_cell_metrics_dto.control_mode_read_concordance,
            control_reads=smrt_cell_metrics_dto.control_reads,
            device=smrt_cell,
            failed_mean_read_length=smrt_cell_metrics_dto.failed_mean_read_length,
            failed_reads=smrt_cell_metrics_dto.failed_reads,
            failed_yield=smrt_cell_metrics_dto.failed_yield,
            hifi_mean_read_length=smrt_cell_metrics_dto.hifi_mean_read_length,
            hifi_median_read_quality=smrt_cell_metrics_dto.hifi_median_read_quality,
            hifi_reads=smrt_cell_metrics_dto.hifi_reads,
            hifi_yield=smrt_cell_metrics_dto.hifi_yield,
            movie_name=smrt_cell_metrics_dto.movie_name,
            p0_percent=smrt_cell_metrics_dto.p0_percent,
            p1_percent=smrt_cell_metrics_dto.p1_percent,
            p2_percent=smrt_cell_metrics_dto.p2_percent,
            percent_reads_passing_q30=smrt_cell_metrics_dto.percent_reads_passing_q30,
            plate=smrt_cell_metrics_dto.plate,
            polymerase_longest_subread_n50=smrt_cell_metrics_dto.polymerase_longest_subread_n50,
            polymerase_mean_longest_subread=smrt_cell_metrics_dto.polymerase_mean_longest_subread,
            polymerase_mean_read_length=smrt_cell_metrics_dto.polymerase_mean_read_length,
            polymerase_read_length_n50=smrt_cell_metrics_dto.polymerase_read_length_n50,
            productive_zmws=smrt_cell_metrics_dto.productive_zmws,
            sequencing_run=sequencing_run,
            started_at=smrt_cell_metrics_dto.started_at,
            type=smrt_cell_metrics_dto.type,
            unbarcoded_hifi_mean_read_length=smrt_cell_metrics_dto.unbarcoded_hifi_mean_read_length,
            unbarcoded_hifi_reads=smrt_cell_metrics_dto.unbarcoded_hifi_reads,
            unbarcoded_hifi_yield=smrt_cell_metrics_dto.unbarcoded_hifi_yield,
            well=smrt_cell_metrics_dto.well,
        )
        self.add_item_to_store(new_sequencing_run)
        return new_sequencing_run

    def create_pac_bio_sample_sequencing_run(
        self,
        sample_run_metrics_dto: PacBioSampleSequencingMetricsDTO,
        smrt_cell_metrics: PacbioSMRTCellMetrics,
    ) -> PacbioSampleSequencingMetrics:
        sample_id: str = sample_run_metrics_dto.sample_internal_id
        LOG.debug(f"Creating Pacbio sample sequencing metric for sample {sample_id}")
        sample: Sample = self.get_sample_by_internal_id_strict(sample_id)
        if not sample:
            self.rollback()
            raise EntryNotFoundError(f"Sample not found: {sample_id}")
        new_sample_sequencing_run = PacbioSampleSequencingMetrics(
            sample=sample,
            hifi_reads=sample_run_metrics_dto.hifi_reads,
            hifi_yield=sample_run_metrics_dto.hifi_yield,
            hifi_mean_read_length=sample_run_metrics_dto.hifi_mean_read_length,
            hifi_median_read_quality=sample_run_metrics_dto.hifi_median_read_quality,
            instrument_run=smrt_cell_metrics,
            polymerase_mean_read_length=sample_run_metrics_dto.polymerase_mean_read_length,
        )
        self.add_item_to_store(new_sample_sequencing_run)
        return new_sample_sequencing_run

    def add_external_sample(
        self, customer_id: int, sample_name: str, customer_uploaded_at: datetime
    ) -> ExternalSample:

        external_sample = ExternalSample(
            customer_id=customer_id,
            sample_name=sample_name,
            customer_uploaded_at=customer_uploaded_at,
        )

        self.add_item_to_store(external_sample)
        return external_sample

    def link_samples_to_lab_prep_method_version(
        self, samples: list[Sample], lab_prep_method_version: LabPrepMethodVersion
    ) -> list[SampleLabPrepMethodVersion]:
        """
        Create sample <-> lab prep method version links, skipping pairs that already exist.
        Returns the newly created links; existing links are left untouched.
        """
        existing_sample_ids: set[int] = {
            link.sample_id
            for link in self._get_query(table=SampleLabPrepMethodVersion).filter(
                SampleLabPrepMethodVersion.lab_prep_method_version_id == lab_prep_method_version.id,
                SampleLabPrepMethodVersion.sample_id.in_([sample.id for sample in samples]),
            )
        }
        new_links = [
            SampleLabPrepMethodVersion(
                sample_id=sample.id, lab_prep_method_version_id=lab_prep_method_version.id
            )
            for sample in samples
            if sample.id not in existing_sample_ids
        ]
        self.add_multiple_items_to_store(new_links)
        return new_links
