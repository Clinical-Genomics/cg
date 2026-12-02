from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Annotated, cast

import sqlalchemy
from sqlalchemy import (
    BLOB,
    DECIMAL,
    VARCHAR,
    BigInteger,
    Column,
    ForeignKey,
    Numeric,
    SQLColumnExpression,
    String,
    Table,
)
from sqlalchemy import Text as SLQText
from sqlalchemy import UniqueConstraint, orm, select, types
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.orm.attributes import InstrumentedAttribute

from cg.constants import DataDelivery, Priority, SequencingRunDataAvailability, Workflow
from cg.constants.archiving import PDC_ARCHIVE_LOCATION
from cg.constants.constants import (
    BedVersionGenomeVersion,
    CaseActions,
    ControlOptions,
    SequencingQCStatus,
    SexOptions,
    StatusOptions,
)
from cg.constants.devices import DeviceType, RevioNames
from cg.constants.lims import LimsStatus
from cg.constants.priority import PriorityTerms, SlurmQos, TrailblazerPriority
from cg.constants.sequencing import ReadType, SeqLibraryPrepCategory
from cg.constants.symbols import EMPTY_STRING
from cg.exc import AnalysisDoesNotExistError
from cg.meta.workflow.utils.utils import MAP_TO_TRAILBLAZER_PRIORITY
from cg.models.orders.constants import OrderType

BigInt = Annotated[int, None]
Blob = Annotated[bytes, None]
Decimal = Annotated[float, None]
Num_6_2 = Annotated[float, 6]
Str32 = Annotated[str, 32]
Str64 = Annotated[str, 64]
Str128 = Annotated[str, 128]
Str255 = Annotated[str, 255]
Str256 = Annotated[str, 256]
Text = Annotated[str, None]
VarChar128 = Annotated[str, 128]

PrimaryKeyInt = Annotated[int, mapped_column(primary_key=True)]
UniqueStr = Annotated[str, mapped_column(String(32), unique=True)]
UniqueStr64 = Annotated[str, mapped_column(String(64), unique=True)]


class Base(DeclarativeBase):
    type_annotation_map = {
        BigInt: BigInteger,
        Blob: BLOB,
        Decimal: DECIMAL,
        Num_6_2: Numeric(6, 2),
        Str32: String(32),
        Str64: String(64),
        Str128: String(128),
        Str255: String(255),
        Str256: String(256),
        Text: SLQText,
        VarChar128: VARCHAR(128),
    }


def to_dict(model_instance):
    def serialize_value(value):
        if isinstance(value, InstrumentedAttribute):
            return None
        if isinstance(value, Enum):
            return value.name
        return value

    if hasattr(model_instance, "__table__"):
        return {
            column.name: serialize_value(getattr(model_instance, column.name))
            for column in model_instance.__table__.columns
        }
    return {}


customer_user = Table(
    "customer_user",
    Base.metadata,
    Column("customer_id", types.Integer, ForeignKey("customer.id"), nullable=False),
    Column("user_id", types.Integer, ForeignKey("user.id"), nullable=False),
    UniqueConstraint("customer_id", "user_id", name="_customer_user_uc"),
)

customer_collaboration = Table(
    "customer_collaboration",
    Base.metadata,
    Column("customer_id", types.Integer, ForeignKey("customer.id"), nullable=False),
    Column("collaboration_id", types.Integer, ForeignKey("collaboration.id"), nullable=False),
    UniqueConstraint("customer_id", "collaboration_id", name="_customer_collaboration_uc"),
)

order_case = Table(
    "order_case",
    Base.metadata,
    Column("order_id", ForeignKey("order.id", ondelete="CASCADE"), nullable=False),
    Column("case_id", ForeignKey("case.id", ondelete="CASCADE"), nullable=False),
    UniqueConstraint("order_id", "case_id", name="_order_case_uc"),
)


class PriorityMixin:
    @property
    def priority_human(self) -> PriorityTerms:
        """Humanized priority for sample."""
        return PriorityTerms(self.priority.name)

    @priority_human.setter
    def priority_human(self, priority: str) -> None:
        self.priority: Priority = Priority[priority]

    @property
    def priority_int(self) -> int:
        """Priority as integer for sample."""
        return self.priority.value

    @priority_int.setter
    def priority_int(self, priority_int: int) -> None:
        self.priority: Priority = Priority(priority_int)


class Application(Base):
    __tablename__ = "application"

    id: Mapped[PrimaryKeyInt]

    tag: Mapped[UniqueStr]
    prep_category: Mapped[SeqLibraryPrepCategory] = mapped_column(
        types.Enum(*(category.value for category in SeqLibraryPrepCategory))
    )
    read_type: Mapped[ReadType] = mapped_column(
        types.Enum(*(read_types.value for read_types in ReadType))
    )
    is_external: Mapped[bool] = mapped_column(default=False)
    description: Mapped[Str256]
    is_accredited: Mapped[bool]

    turnaround_time: Mapped[int | None]
    minimum_order: Mapped[int | None] = mapped_column(default=1)
    sequencing_depth: Mapped[int | None]
    min_sequencing_depth: Mapped[int] = mapped_column(default=0)
    target_reads: Mapped[BigInt | None] = mapped_column(default=0)
    percent_reads_guaranteed: Mapped[int]
    target_hifi_yield: Mapped[BigInt | None] = mapped_column(default=None)
    percent_hifi_yield_guaranteed: Mapped[int | None] = mapped_column(default=None)
    sample_amount: Mapped[int | None]
    sample_volume: Mapped[Text | None]
    sample_concentration: Mapped[Text | None]
    sample_concentration_minimum: Mapped[Decimal | None]
    sample_concentration_maximum: Mapped[Decimal | None]
    sample_concentration_minimum_cfdna: Mapped[Decimal | None]
    sample_concentration_maximum_cfdna: Mapped[Decimal | None]
    priority_processing: Mapped[bool] = mapped_column(default=False)
    details: Mapped[Text | None]
    limitations: Mapped[Text | None]
    percent_kth: Mapped[int]
    comment: Mapped[Text | None]
    is_archived: Mapped[bool] = mapped_column(default=False)

    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)

    versions: Mapped[list["ApplicationVersion"]] = orm.relationship(
        order_by="ApplicationVersion.version", back_populates="application"
    )
    pipeline_limitations: Mapped[list["ApplicationLimitations"]] = orm.relationship(
        back_populates="application"
    )
    order_type_applications: Mapped[list["OrderTypeApplication"]] = orm.relationship(
        "OrderTypeApplication",
        back_populates="application",
    )
    lims_workflow_id: Mapped[int | None]

    @property
    def order_types(self) -> list[OrderType]:
        return [entry.order_type for entry in self.order_type_applications]

    @order_types.setter
    def order_types(self, order_types: list[OrderType]) -> None:
        self.order_type_applications.clear()
        self.order_type_applications = [
            OrderTypeApplication(order_type=order_type, application_id=self.id)
            for order_type in order_types
        ]

    def __str__(self) -> str:
        return self.tag

    @property
    def expected_reads(self) -> float:
        return self.target_reads * self.percent_reads_guaranteed / 100

    @property
    def expected_hifi_yield(self) -> int | None:
        if self.target_hifi_yield is not None and self.percent_hifi_yield_guaranteed is not None:
            return round(self.target_hifi_yield * self.percent_hifi_yield_guaranteed / 100)
        else:
            return None

    @property
    def expected_express_hifi_yield(self) -> int | None:
        return round(self.target_hifi_yield * 0.5) if self.target_hifi_yield is not None else None

    @property
    def analysis_type(self) -> str:
        if self.prep_category == SeqLibraryPrepCategory.WHOLE_TRANSCRIPTOME_SEQUENCING.value:
            return SeqLibraryPrepCategory.WHOLE_TRANSCRIPTOME_SEQUENCING.value

        return (
            SeqLibraryPrepCategory.WHOLE_GENOME_SEQUENCING.value
            if self.prep_category == SeqLibraryPrepCategory.WHOLE_GENOME_SEQUENCING.value
            else SeqLibraryPrepCategory.WHOLE_EXOME_SEQUENCING.value
        )

    def to_dict(self):
        return to_dict(model_instance=self)


class ApplicationVersion(Base):
    __tablename__ = "application_version"
    __table_args__ = (UniqueConstraint("application_id", "version", name="_app_version_uc"),)

    id: Mapped[PrimaryKeyInt]
    version: Mapped[int]

    valid_from: Mapped[datetime | None] = mapped_column(default=datetime.now)
    price_standard: Mapped[int | None]
    price_priority: Mapped[int | None]
    price_express: Mapped[int | None]
    price_research: Mapped[int | None]
    price_clinical_trials: Mapped[int | None]
    comment: Mapped[Text | None]

    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)
    application_id: Mapped[int] = mapped_column(ForeignKey(Application.id))

    application: Mapped[Application] = orm.relationship(back_populates="versions")

    def __str__(self) -> str:
        return f"{self.application.tag} ({self.version})"

    @hybrid_property
    def application_tag(self):
        return self.application.tag

    @application_tag.expression
    @classmethod
    def application_tag(cls):
        return (
            select(Application.tag)
            .where(Application.id == cls.application_id)
            .label("application_tag")
        )

    def to_dict(self, application: bool = True):
        """Represent as dictionary"""
        data = to_dict(model_instance=self)
        if application:
            data["application"] = self.application.to_dict()
        return data


class ApplicationLimitations(Base):
    __tablename__ = "application_limitations"

    id: Mapped[PrimaryKeyInt]
    application_id: Mapped[int] = mapped_column(ForeignKey(Application.id))
    workflow: Mapped[str] = mapped_column(types.Enum(*(workflow.value for workflow in Workflow)))
    limitations: Mapped[Text | None]
    comment: Mapped[Text | None]
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)

    application: Mapped[Application] = orm.relationship(back_populates="pipeline_limitations")

    def __str__(self):
        return f"{self.application.tag} – {self.workflow}"

    def to_dict(self):
        return to_dict(model_instance=self)


class Analysis(Base):
    __tablename__ = "analysis"

    id: Mapped[PrimaryKeyInt]
    workflow: Mapped[Workflow] = mapped_column(
        types.Enum(*(workflow.value for workflow in Workflow))
    )
    workflow_version: Mapped[Str64 | None]
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    delivery_report_created_at: Mapped[datetime | None]
    upload_started_at: Mapped[datetime | None]
    uploaded_at: Mapped[datetime | None]
    cleaned_at: Mapped[datetime | None]
    # primary analysis is the one originally delivered to the customer
    is_primary: Mapped[bool | None] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    comment: Mapped[Text | None]
    case_id: Mapped[int] = mapped_column(ForeignKey("case.id", ondelete="CASCADE"))
    case: Mapped["Case"] = orm.relationship(back_populates="analyses")
    trailblazer_id: Mapped[int | None]
    housekeeper_version_id: Mapped[int | None]
    session_id: Mapped[str | None]
    order_id: Mapped[int | None] = mapped_column(ForeignKey("order.id"))
    order: Mapped["Order"] = orm.relationship(back_populates="analyses")

    @hybrid_property
    def case_internal_id(self) -> str:
        return self.case.internal_id

    @case_internal_id.expression
    @classmethod
    def case_internal_id(cls):
        return select(Case.internal_id).where(Case.id == cls.case_id).label("case_internal_id")

    def __str__(self):
        return f"{self.case.internal_id} | {self.completed_at.date()}"

    def to_dict(self, family: bool = True):
        """Represent as dictionary"""
        data = to_dict(model_instance=self)
        if family:
            data["family"] = self.case.to_dict()
        return data


class Bed(Base):
    """Model for bed target captures"""

    __tablename__ = "bed"
    id: Mapped[PrimaryKeyInt]
    name: Mapped[UniqueStr]
    comment: Mapped[Text | None]
    is_archived: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)

    versions: Mapped[list["BedVersion"]] = orm.relationship(
        order_by="BedVersion.version", back_populates="bed"
    )

    def __str__(self) -> str:
        return self.name

    def to_dict(self):
        return to_dict(model_instance=self)


class BedVersion(Base):
    """Model for bed target captures versions"""

    __tablename__ = "bed_version"
    __table_args__ = (
        UniqueConstraint("bed_id", "version", name="_app_version_uc"),
        UniqueConstraint(
            "shortname", "version", "genome_version", name="shortname_version_genome_version_uc"
        ),
    )

    id: Mapped[PrimaryKeyInt]
    shortname: Mapped[Str64]
    version: Mapped[int]
    filename: Mapped[Str256]
    checksum: Mapped[Str32 | None]
    panel_size: Mapped[int | None]
    genome_version: Mapped[BedVersionGenomeVersion] = mapped_column(
        types.Enum(*(genome_version.value for genome_version in BedVersionGenomeVersion))
    )
    designer: Mapped[Str256 | None]
    comment: Mapped[Text | None]
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)
    bed_id: Mapped[int] = mapped_column(ForeignKey(Bed.id))

    bed: Mapped[Bed] = orm.relationship(back_populates="versions")

    @property
    def bed_name(self) -> str:
        return self.bed.name

    def __str__(self) -> str:
        return f"{self.bed.name} ({self.version})"

    def to_dict(self, bed: bool = True):
        """Represent as dictionary"""
        data = to_dict(model_instance=self)
        if bed:
            data["bed"] = self.bed.to_dict()
        return data


class LabPrepMethod(Base):
    """Model for lab preparation methods"""

    __tablename__ = "lab_prep_method"
    id: Mapped[PrimaryKeyInt]
    name: Mapped[UniqueStr]

    versions: Mapped[list["LabPrepMethodVersion"]] = orm.relationship(
        order_by="LabPrepMethodVersion.major, LabPrepMethodVersion.minor",
        back_populates="lab_prep_method",
    )

    def __str__(self) -> str:
        return self.name

    def to_dict(self):
        return to_dict(model_instance=self)


class LabPrepMethodVersion(Base):
    """Model for lab preparation method versions"""

    __tablename__ = "lab_prep_method_version"
    __table_args__ = (
        UniqueConstraint(
            "lab_prep_method_id", "major", "minor", name="_lab_prep_method_version_uc"
        ),
    )

    id: Mapped[PrimaryKeyInt]
    major: Mapped[int]
    minor: Mapped[int]
    validation_link: Mapped[Text | None]
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)

    lab_prep_method_id: Mapped[int] = mapped_column(ForeignKey(LabPrepMethod.id))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))

    lab_prep_method: Mapped[LabPrepMethod] = orm.relationship(back_populates="versions")
    created_by: Mapped["User | None"] = orm.relationship(foreign_keys=[created_by_id])

    sample_links: Mapped[list["SampleLabPrepMethodVersion"]] = orm.relationship(
        back_populates="lab_prep_method_version"
    )

    def __str__(self) -> str:
        return f"{self.lab_prep_method.name} ({self.major}.{self.minor})"

    def to_dict(self, lab_prep_method: bool = True):
        """Represent as dictionary"""
        data = to_dict(model_instance=self)
        if lab_prep_method:
            data["lab_prep_method"] = self.lab_prep_method.to_dict()
        return data


class SampleLabPrepMethodVersion(Base):
    """Model linking a sample to a lab preparation method version it was prepared with"""

    __tablename__ = "sample_lab_prep_method_version"
    __table_args__ = (
        UniqueConstraint(
            "sample_id", "lab_prep_method_version_id", name="_sample_lab_prep_method_version_uc"
        ),
    )

    id: Mapped[PrimaryKeyInt]
    sample_id: Mapped[int] = mapped_column(
        ForeignKey("sample.id", ondelete="CASCADE"), nullable=False
    )
    lab_prep_method_version_id: Mapped[int] = mapped_column(
        ForeignKey("lab_prep_method_version.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)

    sample: Mapped["Sample"] = orm.relationship(back_populates="lab_prep_method_links")
    lab_prep_method_version: Mapped[LabPrepMethodVersion] = orm.relationship(
        back_populates="sample_links"
    )

    def __str__(self) -> str:
        return f"{self.sample_id} <-> {self.lab_prep_method_version_id}"


class Customer(Base):
    __tablename__ = "customer"
    agreement_date: Mapped[datetime | None]
    agreement_registration: Mapped[Str32 | None]
    comment: Mapped[Text | None]
    id: Mapped[PrimaryKeyInt]
    internal_id: Mapped[UniqueStr]
    invoice_address: Mapped[Text]
    invoice_reference: Mapped[Str32]
    is_trusted: Mapped[bool] = mapped_column(default=False)
    label: Mapped[Str64 | None]
    lab_contact_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    lab_contact: Mapped["User | None"] = orm.relationship(foreign_keys=[lab_contact_id])
    loqus_upload: Mapped[bool] = mapped_column(default=False)
    name: Mapped[Str128]
    organisation_number: Mapped[Str32 | None]
    priority: Mapped[str | None] = mapped_column(types.Enum("diagnostic", "research"))
    project_account_ki: Mapped[Str32 | None]
    project_account_kth: Mapped[Str32 | None]
    return_samples: Mapped[bool] = mapped_column(default=False)
    scout_access: Mapped[bool] = mapped_column(default=False)
    uppmax_account: Mapped[Str32 | None]
    data_archive_location: Mapped[Str32] = mapped_column(default=PDC_ARCHIVE_LOCATION)
    is_clinical: Mapped[bool] = mapped_column(default=False)

    collaborations: Mapped[list["Collaboration"]] = orm.relationship(
        secondary="customer_collaboration", back_populates="customers"
    )

    delivery_contact_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    delivery_contact: Mapped["User | None"] = orm.relationship(foreign_keys=[delivery_contact_id])
    invoice_contact_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    invoice_contact: Mapped["User | None"] = orm.relationship(foreign_keys=[invoice_contact_id])
    primary_contact_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    primary_contact: Mapped["User | None"] = orm.relationship(foreign_keys=[primary_contact_id])

    panels: Mapped[list["Panel"]] = orm.relationship(back_populates="customer")
    users: Mapped[list["User"]] = orm.relationship(
        secondary=customer_user, back_populates="customers"
    )

    def __str__(self) -> str:
        return f"{self.internal_id} ({self.name})"

    @property
    def collaborators(self) -> set["Customer"]:
        """All customers that the current customer collaborates with (including itself)"""
        customers = {
            customer
            for collaboration in self.collaborations
            for customer in collaboration.customers
        }
        customers.add(self)
        return customers

    def to_dict(self):
        return to_dict(model_instance=self)


class Collaboration(Base):
    __tablename__ = "collaboration"
    id: Mapped[PrimaryKeyInt]
    internal_id: Mapped[Str32] = mapped_column(unique=True)
    name: Mapped[Str128]
    customers: Mapped[list[Customer]] = orm.relationship(
        secondary="customer_collaboration", back_populates="collaborations"
    )

    def __str__(self) -> str:
        return f"{self.internal_id} ({self.name})"

    def to_dict(self):
        """Represent as dictionary"""
        return {
            "customers": [customer.internal_id for customer in self.customers],
            "id": self.id,
            "name": self.name,
            "internal_id": self.internal_id,
        }


class Case(Base, PriorityMixin):
    __tablename__ = "case"
    __table_args__ = (UniqueConstraint("customer_id", "name", name="_customer_name_uc"),)

    action: Mapped[str | None] = mapped_column(
        types.Enum(*(action.value for action in CaseActions))
    )
    _cohorts: Mapped[Text | None]
    comment: Mapped[Text | None]
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id", ondelete="CASCADE"))
    customer: Mapped["Customer"] = orm.relationship(foreign_keys=[customer_id])
    data_analysis: Mapped[Workflow] = mapped_column(
        types.Enum(*(workflow.value for workflow in Workflow))
    )
    data_delivery: Mapped[DataDelivery] = mapped_column(
        types.Enum(*(delivery.value for delivery in DataDelivery))
    )
    id: Mapped[PrimaryKeyInt]
    internal_id: Mapped[UniqueStr]
    name: Mapped[Str128]
    ordered_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    _panels: Mapped[Text | None]

    priority: Mapped[Priority] = mapped_column(
        default=Priority.standard,
    )

    aggregated_sequencing_qc: Mapped[SequencingQCStatus] = mapped_column(
        types.Enum(SequencingQCStatus), default=SequencingQCStatus.PENDING
    )
    synopsis: Mapped[Text | None]
    tickets: Mapped[VarChar128 | None]

    analyses: Mapped[list[Analysis]] = orm.relationship(
        back_populates="case", order_by="-Analysis.created_at"
    )
    links: Mapped[list["CaseSample"]] = orm.relationship(back_populates="case")
    orders: Mapped[list["Order"]] = orm.relationship(secondary=order_case, back_populates="cases")

    @property
    def cohorts(self) -> list[str]:
        """Return a list of cohorts."""
        return self._cohorts.split(",") if self._cohorts else []

    @cohorts.setter
    def cohorts(self, cohort_list: list[str]):
        self._cohorts = ",".join(cohort_list) if cohort_list else None

    @property
    def panels(self) -> list[str]:
        """Return a list of panels."""
        return self._panels.split(",") if self._panels else []

    @panels.setter
    def panels(self, panel_list: list[str]):
        self._panels = ",".join(panel_list) if panel_list else None

    @property
    def latest_ticket(self) -> str | None:
        """Returns the last ticket the family was ordered in"""
        return self.tickets.split(sep=",")[-1] if self.tickets else None

    @property
    def is_to_be_uploaded_to_customer_inbox(self) -> bool:
        return not DataDelivery(self.data_delivery).excludes_customer_inbox_delivery

    @property
    def needs_analysis_uploaded_to_customer_inbox(self) -> bool:
        """Returns True if the case has an analysis that needs to be uploaded to the customer inbox."""
        return "analysis" in self.data_delivery

    @property
    def original_order(self) -> "Order | None":
        if not self.orders:
            return None
        else:
            return min(self.orders, key=lambda order: order.order_date)

    @property
    def latest_order(self) -> "Order":
        """Returns the latest order this case was included in."""
        sorted_orders: list[Order] = sorted(
            self.orders, key=lambda order: order.order_date, reverse=True
        )
        return sorted_orders[0]

    @property
    def latest_completed_analysis(self) -> Analysis | None:
        """Returns the latest completed analysis for this case."""
        valid_analyses: list[Analysis] = [a for a in self.analyses if a.completed_at is not None]
        if not valid_analyses:
            return None
        sorted_analyses: list[Analysis] = sorted(
            valid_analyses, key=lambda analysis: analysis.completed_at, reverse=True
        )
        return sorted_analyses[0]

    def get_latest_analysis_strict(self) -> Analysis:
        if not self.analyses:
            raise AnalysisDoesNotExistError(f"No analyses for case {self.internal_id}")
        else:
            return self.analyses[0]

    def get_nextflow_deliverables_file(self, root_directory: Path) -> Path:
        return Path(root_directory, self.internal_id, f"{self.internal_id}_deliverables.yaml")

    def are_all_samples_control(self) -> bool:
        """Return True if all case samples are controls."""
        return all(
            sample.control in [ControlOptions.NEGATIVE, ControlOptions.POSITIVE]
            for sample in self.samples
        )

    def __str__(self) -> str:
        return f"{self.internal_id} ({self.name})"

    @property
    def samples(self) -> list["Sample"]:
        """Return case samples."""
        return [link.sample for link in self.links]

    @property
    def sample_ids(self) -> list[str]:
        """Return a list of internal ids of the case samples."""
        return [sample.internal_id for sample in self.samples]

    @property
    def tumour_samples(self) -> list["Sample"]:
        """Return tumour samples."""
        return [link.sample for link in self.links if link.sample.is_tumour]

    @property
    def non_tumour_samples(self) -> list["Sample"]:
        """Return non-tumour samples."""
        return [link.sample for link in self.links if not link.sample.is_tumour]

    @property
    def loqusdb_uploaded_samples(self) -> list["Sample"]:
        """Return uploaded samples to Loqusdb."""
        return [link.sample for link in self.links if link.sample.loqusdb_id]

    @property
    def slurm_priority(self) -> SlurmQos:
        """Get Quality of service (SLURM QOS) for the case."""
        if self.are_all_samples_control():
            return SlurmQos.EXPRESS
        return cast(SlurmQos, Priority.priority_to_slurm_qos().get(self.priority))

    def to_dict(self, links: bool = False, analyses: bool = False) -> dict:
        """Represent as dictionary."""
        data = to_dict(model_instance=self)
        data["panels"] = self.panels
        data["priority"] = self.priority_human
        data["customer"] = self.customer.to_dict()
        if links:
            data["links"] = [link_obj.to_dict(samples=True) for link_obj in self.links]
        if analyses:
            data["analyses"] = [analysis.to_dict(family=False) for analysis in self.analyses]
        return data


class CaseSample(Base):
    __tablename__ = "case_sample"
    __table_args__ = (UniqueConstraint("case_id", "sample_id", name="_case_sample_uc"),)

    id: Mapped[PrimaryKeyInt]
    case_id: Mapped[str] = mapped_column(ForeignKey("case.id", ondelete="CASCADE"), nullable=False)
    sample_id: Mapped[int] = mapped_column(
        ForeignKey("sample.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        types.Enum(*(status.value for status in StatusOptions)), default=StatusOptions.UNKNOWN.value
    )

    created_at: Mapped[datetime | None]
    updated_at: Mapped[datetime | None]

    mother_id: Mapped[int | None] = mapped_column(ForeignKey("sample.id"))
    father_id: Mapped[int | None] = mapped_column(ForeignKey("sample.id"))
    should_deliver_sample: Mapped[bool]

    case: Mapped[Case] = orm.relationship(back_populates="links")
    sample: Mapped["Sample"] = orm.relationship(foreign_keys=[sample_id], back_populates="links")
    mother: Mapped["Sample | None"] = orm.relationship(
        foreign_keys=[mother_id], back_populates="mother_links"
    )
    father: Mapped["Sample | None"] = orm.relationship(
        foreign_keys=[father_id], back_populates="father_links"
    )

    def to_dict(self, parents: bool = False, samples: bool = False, family: bool = False) -> dict:
        """Represent as dictionary"""
        data = to_dict(model_instance=self)
        if samples:
            data["sample"] = self.sample.to_dict()
            data["mother"] = self.mother.to_dict() if self.mother else None
            data["father"] = self.father.to_dict() if self.father else None
        elif parents:
            data["mother"] = self.mother.to_dict() if self.mother else None
            data["father"] = self.father.to_dict() if self.father else None
        if family:
            data["family"] = self.case.to_dict()
        return data

    def __str__(self) -> str:
        return f"{self.case.internal_id} | {self.sample.internal_id}"

    @property
    def get_maternal_sample_id(self) -> str:
        """Return parental id."""
        return self.mother.internal_id if self.mother else EMPTY_STRING

    @property
    def get_paternal_sample_id(self) -> str:
        """Return parental id."""
        return self.father.internal_id if self.father else EMPTY_STRING


class Organism(Base):
    __tablename__ = "organism"
    id: Mapped[PrimaryKeyInt]
    internal_id: Mapped[UniqueStr]
    name: Mapped[Str255] = mapped_column(unique=True)
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)
    reference_genome: Mapped[Str255 | None]
    verified: Mapped[bool | None] = mapped_column(default=False)
    comment: Mapped[Text | None]

    def __str__(self) -> str:
        return f"{self.internal_id} ({self.name})"

    def to_dict(self) -> dict:
        """Represent as dictionary"""
        return to_dict(model_instance=self)


class Panel(Base):
    __tablename__ = "panel"
    abbrev: Mapped[UniqueStr | None]
    current_version: Mapped[float]
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id", ondelete="CASCADE"))
    customer: Mapped[Customer] = orm.relationship(back_populates="panels")
    date: Mapped[datetime]
    gene_count: Mapped[int | None]
    id: Mapped[PrimaryKeyInt]
    name: Mapped[Str64 | None] = mapped_column(unique=True)

    def __str__(self):
        return f"{self.abbrev} ({self.current_version})"

    def to_dict(self):
        return to_dict(model_instance=self)


class Pool(Base):
    __tablename__ = "pool"
    __table_args__ = (UniqueConstraint("order_id", "name", name="_order_name_uc"),)

    def __str__(self):
        return self.name

    application_version_id: Mapped[int] = mapped_column(ForeignKey("application_version.id"))
    application_version: Mapped["ApplicationVersion"] = orm.relationship(
        foreign_keys=[application_version_id]
    )
    comment: Mapped[Text | None]
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id", ondelete="CASCADE"))
    customer: Mapped[Customer] = orm.relationship(foreign_keys=[customer_id])
    delivered_at: Mapped[datetime | None]
    id: Mapped[PrimaryKeyInt]
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoice.id"))
    name: Mapped[Str32]
    no_invoice: Mapped[bool | None] = mapped_column(default=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("order.id"))
    order: Mapped["Order"] = orm.relationship(foreign_keys=[order_id])
    ordered_at: Mapped[datetime]
    received_at: Mapped[datetime | None]

    invoice: Mapped["Invoice | None"] = orm.relationship(back_populates="pools")
    samples: Mapped[list["Sample"]] = orm.relationship(back_populates="pool")

    @property
    def order_name(self):
        return self.order.name

    @property
    def ticket(self) -> str | None:
        return str(self.order.ticket_id) if self.order else None

    def to_dict(self):
        pool_dict = to_dict(model_instance=self)
        pool_dict["order"] = self.order_name
        return pool_dict


SAMPLE_NAME_PATTERN = r"^[A-Za-z0-9-]*$"
SAMPLE_NAME_MINIMUM_LENGTH = 2
SAMPLE_NAME_MAXIMUM_LENGTH = 128


class Sample(Base, PriorityMixin):
    __tablename__ = "sample"
    age_at_sampling: Mapped[float | None]
    application_version_id: Mapped[int] = mapped_column(ForeignKey("application_version.id"))
    application_version: Mapped[ApplicationVersion] = orm.relationship(
        foreign_keys=[application_version_id]
    )
    is_cancelled: Mapped[bool] = mapped_column(default=False, nullable=False)
    capture_kit: Mapped[Str64 | None]
    comment: Mapped[Text | None]
    control: Mapped[str | None] = mapped_column(
        types.Enum(*(option.value for option in ControlOptions))
    )
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id", ondelete="CASCADE"))
    customer: Mapped[Customer] = orm.relationship(foreign_keys=[customer_id])
    delivered_at: Mapped[datetime | None]
    downsampled_to: Mapped[BigInt | None]
    from_sample: Mapped[Str128 | None]
    id: Mapped[PrimaryKeyInt]
    internal_id: Mapped[UniqueStr]
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoice.id"))
    is_tumour: Mapped[bool | None] = mapped_column(default=False)
    lims_status: Mapped[LimsStatus] = mapped_column(
        types.Enum(*(status.value for status in LimsStatus)), default=LimsStatus.PENDING
    )
    loqusdb_id: Mapped[Str64 | None]
    name: Mapped[Str128]
    no_invoice: Mapped[bool] = mapped_column(default=False)
    ordered_at: Mapped[datetime]
    organism_id: Mapped[int | None] = mapped_column(ForeignKey("organism.id"))
    organism: Mapped["Organism | None"] = orm.relationship(foreign_keys=[organism_id])
    original_ticket: Mapped[Str32 | None]
    _phenotype_groups: Mapped[str | None] = mapped_column(types.Text)
    _phenotype_terms: Mapped[str | None] = mapped_column(types.Text)
    prepared_at: Mapped[datetime | None]
    pool_id: Mapped[int | None] = mapped_column(ForeignKey("pool.id"))
    priority: Mapped[Priority] = mapped_column(default=Priority.standard)
    reads: Mapped[BigInt] = mapped_column(default=0)
    skip_compression: Mapped[bool] = mapped_column(default=False, nullable=False)
    last_sequenced_at: Mapped[datetime | None]
    received_at: Mapped[datetime | None]
    reference_genome: Mapped[Str255 | None]
    sex: Mapped[str] = mapped_column(types.Enum(*(option.value for option in SexOptions)))
    subject_id: Mapped[Str128 | None]

    links: Mapped[list[CaseSample]] = orm.relationship(
        foreign_keys=[CaseSample.sample_id], back_populates="sample"
    )
    mother_links: Mapped[list[CaseSample]] = orm.relationship(
        foreign_keys=[CaseSample.mother_id], back_populates="mother"
    )
    father_links: Mapped[list[CaseSample]] = orm.relationship(
        foreign_keys=[CaseSample.father_id], back_populates="father"
    )
    invoice: Mapped["Invoice | None"] = orm.relationship(back_populates="samples")
    pool: Mapped[Pool] = orm.relationship(foreign_keys=[pool_id], back_populates="samples")
    lab_prep_method_links: Mapped[list["SampleLabPrepMethodVersion"]] = orm.relationship(
        back_populates="sample"
    )

    _sample_run_metrics: Mapped[list["SampleRunMetrics"]] = orm.relationship(
        back_populates="sample", cascade="all, delete"
    )

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def __str__(self) -> str:
        return f"{self.internal_id} ({self.name})"

    @property
    def hifi_yield(self) -> int | None:
        if self._sample_run_metrics and getattr(self._sample_run_metrics[0], "hifi_yield", False):
            return sum(metric.hifi_yield for metric in self._sample_run_metrics)  # type: ignore
        else:
            return None

    @property
    def archive_location(self) -> str:
        """Returns the data_archive_location if the customer linked to the sample."""
        return self.customer.data_archive_location

    @property
    def expected_reads_for_sample(self) -> float | None:
        """Return the expected reads of the sample."""
        return self.application_version.application.expected_reads

    @property
    def expected_hifi_yield(self) -> int | None:
        """Return the expected HiFi yield of the sample."""
        return self.application_version.application.expected_hifi_yield

    @property
    def has_reads(self) -> bool:
        return bool(self.reads)

    @property
    def is_negative_control(self) -> bool:
        return self.control == ControlOptions.NEGATIVE

    @property
    def is_external(self) -> bool:
        return self.application_version.application.is_external

    @property
    def phenotype_groups(self) -> list[str]:
        """Return a list of phenotype_groups."""
        return self._phenotype_groups.split(",") if self._phenotype_groups else []

    @phenotype_groups.setter
    def phenotype_groups(self, phenotype_term_list: list[str]):
        self._phenotype_groups = ",".join(phenotype_term_list) if phenotype_term_list else None

    @property
    def phenotype_terms(self) -> list[str]:
        """Return a list of phenotype_terms."""
        return self._phenotype_terms.split(",") if self._phenotype_terms else []

    @phenotype_terms.setter
    def phenotype_terms(self, phenotype_term_list: list[str]):
        self._phenotype_terms = ",".join(phenotype_term_list) if phenotype_term_list else None

    @property
    def application_tag(self) -> str:
        """Return the application tag of the application related to the sample."""
        return self.application_version.application.tag

    @property
    def prep_category(self) -> SeqLibraryPrepCategory:
        """Return the preparation category of the sample."""
        return self.application_version.application.prep_category

    @property
    def state(self) -> str:
        """Get the current sample state."""
        if self.delivered_at:
            return f"Delivered {self.delivered_at.date()}"
        if self.last_sequenced_at:
            return f"Sequenced {self.last_sequenced_at.date()}"
        if self.received_at:
            return f"Received {self.received_at.date()}"

        return f"Ordered {self.ordered_at.date()}"

    @property
    def run_devices(self) -> list["RunDevice"]:
        """Return the run_devices a sample has been sequenced on."""
        return list({metric.instrument_run.device for metric in self._sample_run_metrics})

    @property
    def sample_run_metrics(self) -> list["SampleRunMetrics"]:
        """Return the sample run metrics for the sample."""
        return self._sample_run_metrics

    @property
    def device_type(self) -> DeviceType | None:
        """Return the device type the sample was sequenced on."""
        if self._sample_run_metrics:
            return self._sample_run_metrics[0].type
        return None

    @property
    def case_that_delivers(self) -> Case | None:
        """Returns the case that should deliver this sample."""
        if case_samples_that_deliver := [link for link in self.links if link.should_deliver_sample]:
            # we only expect one of these
            return case_samples_that_deliver[0].case
        else:
            return None

    @hybrid_property
    def priority_of_case_that_delivers(
        self,
    ) -> Priority | None:  # pyright: ignore [reportRedeclaration]
        if case := self.case_that_delivers:
            return case.priority
        else:
            return None

    @priority_of_case_that_delivers.expression
    @classmethod
    def priority_of_case_that_delivers(cls) -> SQLColumnExpression[Priority]:
        return (
            select(Case.priority)
            .join(Case.links)
            .where(
                CaseSample.sample_id == cls.id,
                CaseSample.should_deliver_sample.is_(True),
            )
            .limit(1)
            .label("priority_of_case_that_delivers")
        )

    @property
    def trailblazer_priority_of_case_that_delivers(self) -> TrailblazerPriority | None:
        if case := self.case_that_delivers:
            return MAP_TO_TRAILBLAZER_PRIORITY[case.priority]
        else:
            return None

    @hybrid_property
    def delivering_case_internal_id(self) -> str | None:  # pyright: ignore [reportRedeclaration]
        if case := self.case_that_delivers:
            return case.internal_id
        return None

    # noinspection PyNestedDecorators
    @delivering_case_internal_id.expression
    @classmethod
    def delivering_case_internal_id(cls) -> SQLColumnExpression[str]:
        return (
            select(Case.internal_id)
            .join(Case.links)
            .where(
                CaseSample.sample_id == cls.id,
                CaseSample.should_deliver_sample.is_(True),
            )
            .limit(1)
            .label("delivering_case_internal_id")
        )

    @hybrid_property
    def workflow_of_case_that_delivers(  # pyright: ignore [reportRedeclaration]
        self,
    ) -> Workflow | None:
        """Return the workflow of the original case if the case exists."""
        if case := self.case_that_delivers:
            return case.data_analysis
        else:
            return None

    # noinspection PyNestedDecorators
    @workflow_of_case_that_delivers.expression
    @classmethod
    def workflow_of_case_that_delivers(cls) -> SQLColumnExpression[Workflow]:
        return (
            select(Case.data_analysis)
            .join(Case.links)
            .where(
                CaseSample.sample_id == cls.id,
                CaseSample.should_deliver_sample.is_(True),
            )
            .limit(1)
            .label("workflow_of_case_that_delivers")
        )

    @hybrid_property
    def ticket_id_from_original_order(self) -> int | None:  # pyright: ignore [reportRedeclaration]
        if self.case_that_delivers and self.case_that_delivers.original_order:
            return self.case_that_delivers.original_order.ticket_id
        return None

    # noinspection PyNestedDecorators
    @ticket_id_from_original_order.expression
    @classmethod
    def ticket_id_from_original_order(cls) -> SQLColumnExpression[int]:
        return (
            select(Order.ticket_id)
            .join(Order.cases)
            .join(CaseSample, CaseSample.case_id == Case.id)
            .where(
                CaseSample.sample_id == cls.id,
                CaseSample.should_deliver_sample.is_(True),
            )
            .order_by(Order.order_date.asc())
            .limit(1)
            .label("ticket_id_from_original_order")
        )

    @hybrid_property
    def order(self) -> str | None:
        if case := self.case_that_delivers:
            if order := case.original_order:
                return order.name
        return None

    @order.expression
    @classmethod
    def order(cls) -> SQLColumnExpression[int]:
        return (
            select(Order.name)
            .join(Order.cases)
            .join(Case.links)
            .where(
                CaseSample.sample_id == cls.id,
                CaseSample.should_deliver_sample.is_(True),
            )
            .order_by(Order.order_date.asc())
            .limit(1)
            .label("order")
        )

    def to_dict(self, links: bool = False) -> dict:
        """Represent as dictionary"""
        data = to_dict(model_instance=self)
        data["priority"] = self.priority_human
        data["customer"] = self.customer.to_dict()
        data["application_version"] = self.application_version.to_dict()
        data["application"] = self.application_version.application.to_dict()
        data["hifi_yield"] = self.hifi_yield
        data["uses_reads"] = True
        data["order"] = self.order
        if self.device_type == DeviceType.PACBIO:
            data["uses_reads"] = False
        if links:
            data["links"] = [link_obj.to_dict(family=True, parents=True) for link_obj in self.links]
        return data


class ExternalSample(Base):
    __tablename__ = "external_sample"
    id: Mapped[PrimaryKeyInt]
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id"))
    sample_name: Mapped[Str128]
    customer_uploaded_at: Mapped[datetime]
    transferred_at: Mapped[datetime | None] = mapped_column(default=None)

    customer: Mapped[Customer] = orm.relationship(foreign_keys=[customer_id])


class Invoice(Base):
    __tablename__ = "invoice"
    id: Mapped[PrimaryKeyInt]
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id"))
    customer: Mapped[Customer] = orm.relationship(foreign_keys=[customer_id])
    created_at: Mapped[datetime | None] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=datetime.now)
    invoiced_at: Mapped[datetime | None]
    comment: Mapped[Text | None]
    discount: Mapped[int | None] = mapped_column(default=0)
    excel_kth: Mapped[Blob | None]
    excel_ki: Mapped[Blob | None]
    price: Mapped[int | None]
    record_type: Mapped[Text | None]

    samples: Mapped[list["Sample"]] = orm.relationship(back_populates="invoice")
    pools: Mapped[list["Pool"]] = orm.relationship(back_populates="invoice")

    def __str__(self):
        return f"{self.customer_id} ({self.invoiced_at})"

    def to_dict(self) -> dict:
        """Represent as dictionary"""
        return to_dict(model_instance=self)


class User(Base):
    __tablename__ = "user"
    id: Mapped[PrimaryKeyInt]
    name: Mapped[Str128]
    email: Mapped[Str128] = mapped_column(unique=True)
    is_admin: Mapped[bool | None] = mapped_column(default=False)
    order_portal_login: Mapped[bool | None] = mapped_column(default=False)

    customers: Mapped[list[Customer]] = orm.relationship(
        secondary=customer_user, back_populates="users"
    )

    def to_dict(self) -> dict:
        """Represent as dictionary."""
        dict_representation: dict = to_dict(model_instance=self)
        dict_representation["customers"] = [customer.to_dict() for customer in self.customers]
        return dict_representation

    def __str__(self) -> str:
        return self.name


class Order(Base):
    """Model for storing orders."""

    __tablename__ = "order"

    def __str__(self) -> str:
        return f"{self.id} (ticket {self.ticket_id})"

    id: Mapped[PrimaryKeyInt]
    cases: Mapped[list[Case]] = orm.relationship(secondary=order_case, back_populates="orders")
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id"))
    customer: Mapped[Customer] = orm.relationship(foreign_keys=[customer_id])
    name: Mapped[str]
    order_date: Mapped[datetime] = mapped_column(default=datetime.now)
    ticket_id: Mapped[int] = mapped_column(unique=True, index=True)
    is_open: Mapped[bool] = mapped_column(default=True)
    analyses: Mapped[list[Analysis]] = orm.relationship(
        back_populates="order", order_by="Analysis.created_at"
    )
    pools: Mapped[list[Pool]] = orm.relationship(back_populates="order", order_by="Pool.ordered_at")

    @property
    def workflow(self) -> Workflow:
        return self.cases[0].data_analysis

    def to_dict(self):
        return to_dict(model_instance=self)


class RunDevice(Base):
    """Parent model for the different types of run run_devices."""

    __tablename__ = "run_device"

    id: Mapped[PrimaryKeyInt]
    type: Mapped[DeviceType]
    internal_id: Mapped[UniqueStr64]

    instrument_runs: Mapped[list["InstrumentRun"]] = orm.relationship(
        back_populates="device", cascade="all, delete"
    )

    @property
    def samples(self) -> list[Sample]:
        """Return the samples sequenced in this device."""
        return list(
            {
                sample_run_metric.sample
                for run in self.instrument_runs
                for sample_run_metric in run.sample_metrics
            }
        )

    __mapper_args__ = {
        "polymorphic_on": "type",
    }


class IlluminaFlowCell(RunDevice):
    """Model for storing Illumina flow cells."""

    __tablename__ = "illumina_flow_cell"

    id: Mapped[int] = mapped_column(
        ForeignKey("run_device.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[str | None] = mapped_column(
        types.Enum("5B", "10B", "25B", "1.5B", "S1", "S2", "S4", "SP")
    )

    __mapper_args__ = {"polymorphic_identity": DeviceType.ILLUMINA}


class PacbioSMRTCell(RunDevice):
    """Model for storing PacBio SMRT cells."""

    __tablename__ = "pacbio_smrt_cell"

    id: Mapped[int] = mapped_column(
        ForeignKey("run_device.id", ondelete="CASCADE"), primary_key=True
    )

    __mapper_args__ = {"polymorphic_identity": DeviceType.PACBIO}


class InstrumentRun(Base):
    """Parent model for the different types of instrument runs."""

    __tablename__ = "instrument_run"

    id: Mapped[PrimaryKeyInt]
    type: Mapped[DeviceType]
    device_id: Mapped[int] = mapped_column(ForeignKey("run_device.id", ondelete="CASCADE"))

    device: Mapped[RunDevice] = orm.relationship(back_populates="instrument_runs")
    sample_metrics: Mapped[list["SampleRunMetrics"]] = orm.relationship(
        back_populates="instrument_run", cascade="all, delete"
    )

    __mapper_args__ = {
        "polymorphic_on": "type",
    }


class IlluminaSequencingRun(InstrumentRun):
    __tablename__ = "illumina_sequencing_run"

    id: Mapped[int] = mapped_column(
        ForeignKey("instrument_run.id", ondelete="CASCADE"), primary_key=True
    )
    sequencer_type: Mapped[str | None] = mapped_column(
        types.Enum("hiseqga", "hiseqx", "novaseq", "novaseqx")
    )
    sequencer_name: Mapped[Str32 | None]
    data_availability: Mapped[str | None] = mapped_column(
        types.Enum(*(status.value for status in SequencingRunDataAvailability)), default="ondisk"
    )
    archived_at: Mapped[datetime | None]
    has_backup: Mapped[bool] = mapped_column(default=False)
    total_reads: Mapped[BigInt | None]
    total_undetermined_reads: Mapped[BigInt | None]
    percent_undetermined_reads: Mapped[Num_6_2 | None]
    percent_q30: Mapped[Num_6_2 | None]
    mean_quality_score: Mapped[Num_6_2 | None]
    total_yield: Mapped[BigInt | None]
    yield_q30: Mapped[BigInt | None]
    cycles: Mapped[int | None]
    demultiplexing_software: Mapped[Str32 | None]
    demultiplexing_software_version: Mapped[Str32 | None]
    sequencing_started_at: Mapped[datetime | None]
    sequencing_completed_at: Mapped[datetime | None]
    demultiplexing_started_at: Mapped[datetime | None]
    demultiplexing_completed_at: Mapped[datetime | None]

    __mapper_args__ = {"polymorphic_identity": DeviceType.ILLUMINA}

    def to_dict(self):
        """Represent as dictionary"""
        data = to_dict(model_instance=IlluminaSequencingRun)
        return data


class PacbioSMRTCellMetrics(InstrumentRun):
    __tablename__ = "pacbio_smrt_cell_metrics"

    id: Mapped[int] = mapped_column(
        ForeignKey("instrument_run.id", ondelete="CASCADE"), primary_key=True
    )
    barcoded_hifi_mean_read_length: Mapped[BigInt]
    barcoded_hifi_reads_percentage: Mapped[Num_6_2]
    barcoded_hifi_reads: Mapped[BigInt]
    barcoded_hifi_yield_percentage: Mapped[Num_6_2]
    barcoded_hifi_yield: Mapped[BigInt]
    completed_at: Mapped[datetime]
    control_mean_read_concordance: Mapped[Num_6_2]
    control_mean_read_length: Mapped[BigInt]
    control_mode_read_concordance: Mapped[Num_6_2]
    control_reads: Mapped[BigInt]
    failed_mean_read_length: Mapped[BigInt]
    failed_reads: Mapped[BigInt]
    failed_yield: Mapped[BigInt]
    hifi_mean_read_length: Mapped[BigInt]
    hifi_median_read_quality: Mapped[Str32]
    hifi_reads: Mapped[BigInt]
    hifi_yield: Mapped[BigInt]
    movie_name: Mapped[Str32]
    p0_percent: Mapped[Num_6_2]
    p1_percent: Mapped[Num_6_2]
    p2_percent: Mapped[Num_6_2]
    pacbio_sequencing_run_id: Mapped[int] = mapped_column(
        ForeignKey(
            "pacbio_sequencing_run.id",
            ondelete="CASCADE",
            name="pacbio_smrt_cell_metrics_pacbio_sequencing_run_fk",
        )
    )
    percent_reads_passing_q30: Mapped[Num_6_2]
    plate: Mapped[int]
    polymerase_longest_subread_n50: Mapped[BigInt]
    polymerase_mean_longest_subread: Mapped[BigInt]
    polymerase_mean_read_length: Mapped[BigInt]
    polymerase_read_length_n50: Mapped[BigInt]
    productive_zmws: Mapped[BigInt]
    started_at: Mapped[datetime]
    unbarcoded_hifi_mean_read_length: Mapped[BigInt]
    unbarcoded_hifi_reads: Mapped[BigInt]
    unbarcoded_hifi_yield: Mapped[BigInt]
    well: Mapped[Str32]

    sequencing_run: Mapped["PacbioSequencingRun"] = orm.relationship(
        back_populates="smrt_cell_metrics"
    )

    __mapper_args__ = {"polymorphic_identity": DeviceType.PACBIO}

    @property
    def run_id(self) -> str:
        return self.sequencing_run.run_id

    def to_dict(self):
        return to_dict(self)


class SampleRunMetrics(Base):
    """Parent model for the different types of sample run metrics."""

    __tablename__ = "sample_run_metrics"
    id: Mapped[PrimaryKeyInt]
    sample_id: Mapped[int] = mapped_column(ForeignKey("sample.id"))
    instrument_run_id: Mapped[int] = mapped_column(
        ForeignKey("instrument_run.id", ondelete="CASCADE")
    )
    type: Mapped[DeviceType]

    instrument_run: Mapped[InstrumentRun] = orm.relationship(back_populates="sample_metrics")
    sample: Mapped[Sample] = orm.relationship(back_populates="_sample_run_metrics")

    __mapper_args__ = {
        "polymorphic_on": "type",
    }


class IlluminaSampleSequencingMetrics(SampleRunMetrics):
    """Sequencing metrics for a sample sequenced on an Illumina instrument. The metrics are per sample, per lane, per flow cell."""

    __tablename__ = "illumina_sample_sequencing_metrics"

    id: Mapped[int] = mapped_column(
        ForeignKey("sample_run_metrics.id", ondelete="CASCADE"), primary_key=True
    )
    flow_cell_lane: Mapped[int | None]
    total_reads_in_lane: Mapped[BigInt | None]
    base_passing_q30_percent: Mapped[Num_6_2 | None]
    base_mean_quality_score: Mapped[Num_6_2 | None]
    yield_: Mapped[BigInt | None] = mapped_column("yield", quote=True)
    yield_q30: Mapped[Num_6_2 | None]
    created_at: Mapped[datetime | None]
    __mapper_args__ = {"polymorphic_identity": DeviceType.ILLUMINA}


class PacbioSampleSequencingMetrics(SampleRunMetrics):
    """Sequencing metrics for a sample sequenced on a PacBio instrument. The metrics are per sample, per cell."""

    __tablename__ = "pacbio_sample_run_metrics"

    id: Mapped[int] = mapped_column(
        ForeignKey("sample_run_metrics.id", ondelete="CASCADE"), primary_key=True
    )
    hifi_reads: Mapped[BigInt]
    hifi_yield: Mapped[BigInt]
    hifi_mean_read_length: Mapped[BigInt]
    hifi_median_read_quality: Mapped[Str32]
    polymerase_mean_read_length: Mapped[BigInt | None]

    __mapper_args__ = {"polymorphic_identity": DeviceType.PACBIO}
    instrument_run = orm.relationship(PacbioSMRTCellMetrics, back_populates="sample_metrics")

    def to_dict(self) -> dict:
        """Represent as dictionary"""
        return to_dict(self)


class PacbioSequencingRun(Base):
    """PacBio sequencing run, consisting of a set of SMRT-cells sequenced simultaneously."""

    __tablename__ = "pacbio_sequencing_run"

    id: Mapped[PrimaryKeyInt]
    run_id: Mapped[Str64] = mapped_column(unique=True)
    run_name: Mapped[Str64]
    processed: Mapped[bool] = mapped_column(default=False)
    comment: Mapped[Text] = mapped_column(default="")
    instrument_name: Mapped[RevioNames] = mapped_column(
        types.Enum(*(revio_name.value for revio_name in RevioNames))
    )
    unique_id: Mapped[Str64] = mapped_column(unique=True)

    smrt_cell_metrics: Mapped[list[PacbioSMRTCellMetrics]] = orm.relationship(
        back_populates="sequencing_run"
    )


class OrderTypeApplication(Base):
    """Maps an order type to its allowed applications"""

    __tablename__ = "order_type_application"

    order_type: Mapped[OrderType] = mapped_column(sqlalchemy.Enum(OrderType), primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("application.id", ondelete="CASCADE"), primary_key=True
    )
    application: Mapped[Application] = orm.relationship(
        "Application", back_populates="order_type_applications"
    )


class UploadKeys(Base):
    __tablename__ = "upload_keys"
    id: Mapped[PrimaryKeyInt]
    file_type: Mapped[str]
    workflow: Mapped[Workflow] = mapped_column(
        types.Enum(*(workflow.value for workflow in Workflow))
    )
    is_archived: Mapped[bool]
    scout_key: Mapped[str | None]
    loqusdb_key: Mapped[str | None]
    upload_to_customer_inbox: Mapped[bool]
    chanjo_key: Mapped[str | None]

    __table_args__ = (
        UniqueConstraint("file_type", "workflow", name="uq_upload_keys_file_type_workflow"),
    )
