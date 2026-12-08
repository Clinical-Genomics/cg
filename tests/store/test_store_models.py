from pathlib import Path

import pytest

from cg.constants.constants import ControlOptions, DataDelivery
from cg.constants.priority import Priority, PriorityTerms
from cg.store.models import (
    Application,
    ApplicationVersion,
    Case,
    CaseSample,
    Customer,
    IlluminaSampleSequencingMetrics,
    PacbioSampleSequencingMetrics,
    Sample,
)
from cg.store.store import Store
from tests.store_helpers import StoreHelpers


def test_application_version_has_application(store: Store, helpers: StoreHelpers):
    """Test that an Application version has the application that was instantiated to."""
    # GIVEN an application
    application: Application = helpers.ensure_application(store=store, tag="dummy_tag")

    # WHEN initialising an application version with the application
    application_version = ApplicationVersion(application=application)

    # THEN the application version has an application attribute
    assert application_version.application
    # THEN the application version's application is the application used for instantiation
    assert application_version.application == application


def test_case_original_order_no_orders():
    """Test that a case without orders returns None for original order."""
    # GIVEN a case without orders
    case = Case()

    # WHEN getting the original order
    original_order = case.original_order

    # THEN the original order should be None
    assert original_order is None


@pytest.mark.parametrize(
    "data_delivery, is_to_be_uploaded",
    [
        (DataDelivery.ANALYSIS_FILES, True),
        (DataDelivery.ANALYSIS_SCOUT, True),
        (DataDelivery.BAM, True),
        (DataDelivery.FASTQ, True),
        (DataDelivery.FASTQ_SCOUT, True),
        (DataDelivery.FASTQ_QC, True),
        (DataDelivery.FASTQ_ANALYSIS, True),
        (DataDelivery.FASTQ_QC_ANALYSIS, True),
        (DataDelivery.FASTQ_ANALYSIS_SCOUT, True),
        (DataDelivery.NIPT_VIEWER, False),
        (DataDelivery.NO_DELIVERY, False),
        (DataDelivery.RAW_DATA_ANALYSIS, True),
        (DataDelivery.RAW_DATA_ANALYSIS_SCOUT, True),
        (DataDelivery.RAW_DATA_SCOUT, True),
        (DataDelivery.SCOUT, False),
        (DataDelivery.STATINA, False),
    ],
)
def test_case_is_to_be_uploaded_to_customer_inbox(
    data_delivery: DataDelivery, is_to_be_uploaded: bool
):
    # GIVEN a case with a data delivery
    case = Case(data_delivery=data_delivery)

    # WHEN checking if files are to be uploaded to caesar
    should_be_uploaded: bool = case.is_to_be_uploaded_to_customer_inbox

    # THEN the value should be as expected
    assert should_be_uploaded == is_to_be_uploaded


@pytest.mark.parametrize(
    "data_delivery, needs_analysis",
    [
        (DataDelivery.ANALYSIS_FILES, True),
        (DataDelivery.ANALYSIS_SCOUT, True),
        (DataDelivery.BAM, False),
        (DataDelivery.FASTQ, False),
        (DataDelivery.FASTQ_SCOUT, False),
        (DataDelivery.FASTQ_QC, False),
        (DataDelivery.FASTQ_ANALYSIS, True),
        (DataDelivery.FASTQ_QC_ANALYSIS, True),
        (DataDelivery.FASTQ_ANALYSIS_SCOUT, True),
        (DataDelivery.NIPT_VIEWER, False),
        (DataDelivery.NO_DELIVERY, False),
        (DataDelivery.RAW_DATA_ANALYSIS, True),
        (DataDelivery.RAW_DATA_ANALYSIS_SCOUT, True),
        (DataDelivery.RAW_DATA_SCOUT, False),
        (DataDelivery.SCOUT, False),
        (DataDelivery.STATINA, False),
    ],
)
def test_case_needs_analysis_uploaded_to_customer_inbox(
    data_delivery: DataDelivery, needs_analysis: bool
):
    # GIVEN a case with a data delivery
    case = Case(data_delivery=data_delivery)

    # WHEN checking if the case has an analysis that needs to be uploaded to the customer inbox
    needs_analysis_uploaded: bool = case.needs_analysis_uploaded_to_customer_inbox

    # THEN the value should be as expected
    assert needs_analysis_uploaded == needs_analysis


def test_get_deliverables_file():
    # GIVEN a case with internal id
    case = Case(internal_id="case_1")

    # WHEN getting the deliverables file name for the case
    deliverables_file: Path = case.get_nextflow_deliverables_file(root_directory="/path/to/root")

    # THEN the Path should be as expected
    assert deliverables_file.as_posix() == "/path/to/root/case_1/case_1_deliverables.yaml"


def test_microbial_sample_to_dict(microbial_store: Store, helpers):
    # GIVEN a store with a Microbial sample
    sample_obj = helpers.add_microbial_sample(microbial_store)
    microbial_store.session.add(sample_obj)
    microbial_store.session.commit()
    assert sample_obj

    # WHEN running to dict on that sample
    a_dict = sample_obj.to_dict(links=True)

    # THEN you should get a dictionary with
    assert a_dict["id"]
    assert a_dict["internal_id"]
    assert a_dict["name"]
    assert a_dict["application_version_id"]
    assert a_dict["created_at"]
    assert a_dict["priority"]
    assert a_dict["reads"]
    assert a_dict["comment"]
    assert a_dict["application"]
    assert a_dict["application_version"]


def test_no_collaborators(base_store):
    # GIVEN a customer without collaborations
    new_customer_id = "cust004"
    customer = base_store.add_customer(
        new_customer_id,
        "No-colab",
        scout_access=True,
        invoice_address="Test street",
        invoice_reference="ABCDEF",
    )
    # WHEN calling the collaborators property
    collaborators = customer.collaborators
    # THEN only the customer should be returned
    assert len(collaborators) == 1
    assert collaborators.pop().internal_id == new_customer_id


def test_collaborators(base_store, customer_id):
    # GIVEN a customer with one collaboration
    customer: Customer = base_store.get_customer_by_internal_id(customer_internal_id=customer_id)
    assert all(
        customer_obj.internal_id
        in [
            "cust001",
            "cust002",
            "cust003",
            customer_id,
        ]
        for customer_obj in customer.collaborations[0].customers
    )

    # WHEN calling the collaborators property
    # THEN the customer and the collaborators should be returned
    collaborators = customer.collaborators
    assert len(collaborators) == 4
    assert all(
        collaborator.internal_id
        in [
            "cust001",
            "cust002",
            "cust003",
            customer_id,
        ]
        for collaborator in collaborators
    )


def test_multiple_collaborations(base_store, customer_id):
    # Given a customer in two collaborations
    collaboration = base_store.add_collaboration("small_collaboration", "small collaboration")
    new_customer_id = "cust004"
    new_customer = base_store.add_customer(
        new_customer_id,
        "No-colab",
        scout_access=True,
        invoice_address="Test street",
        invoice_reference="ABCDEF",
    )
    prod_customer: Customer = base_store.get_customer_by_internal_id(
        customer_internal_id=customer_id
    )
    collaboration.customers.extend([prod_customer, new_customer])
    base_store.session.add_all([new_customer, collaboration])
    base_store.session.commit()
    base_store.session.refresh(collaboration)
    # WHEN calling the collaborators property
    collaborators = prod_customer.collaborators
    # THEN all customers in both collaborations should be returned
    assert len(collaborators) == 5
    assert all(
        collaborator.internal_id in ["cust001", new_customer_id, "cust002", "cust003", customer_id]
        for collaborator in collaborators
    )


def test_sample_case_that_delivers():
    # GIVEN a sample with a relationship that delivers the sample
    case_that_delivers = Case()
    case_that_does_not_deliver = Case()
    sample = Sample(
        links=[
            CaseSample(case=case_that_delivers, should_deliver_sample=True),
            CaseSample(case=case_that_does_not_deliver, should_deliver_sample=False),
        ]
    )

    # WHEN getting the case that delivers
    case = sample.case_that_delivers

    # THEN the result is the expected case
    assert case == case_that_delivers


def test_sample_case_that_delivers_no_links():
    # GIVEN a sample without relationships
    sample = Sample(links=[])

    # WHEN getting the case that delivers
    case = sample.case_that_delivers

    # THEN the property returns None
    assert case is None


def test_sample_case_that_delivers_no_case_that_delivers():
    # GIVEN a sample with only relationships having should_deliver_sample False
    case = Case()
    sample = Sample(
        links=[
            CaseSample(case=case, should_deliver_sample=False),
        ]
    )

    # WHEN getting the case that delivers
    case = sample.case_that_delivers

    # THEN the property should return None
    assert case is None


def test_sample_ticket_id_from_original_order_no_order():
    """Tests that a sample without an original order returns None for ticket id."""
    # GIVEN a sample without an original order
    sample = Sample(links=[CaseSample(case=Case())])

    # WHEN getting the ticket id from the original order
    ticket_id = sample.ticket_id_from_original_order

    # THEN the ticket id should be None
    assert ticket_id is None


def test_case_samples_all_control(analysis_store: Store, case_id: str) -> None:
    """Tests that are_all_samples_control returns True if all samples in a case are controls."""

    # GIVEN a case with all samples being positive controls
    case: Case = analysis_store.get_case_by_internal_id(case_id)
    for sample in case.samples:
        sample.control = ControlOptions.POSITIVE

    # WHEN checking if all samples are controls

    # THEN the result should be True
    assert case.are_all_samples_control()


def test_sample_is_external():
    # GIVEN a sample associated with an external application
    sample = Sample(
        application_version=ApplicationVersion(application=Application(is_external=True))
    )

    # THEN the sample is external
    assert sample.is_external


def test_sample_is_not_external():
    # GIVEN a sample associated with an application that is not external
    sample = Sample(
        application_version=ApplicationVersion(application=Application(is_external=False))
    )
    # THEN the sample is not external
    assert not sample.is_external


def test_hifi_yield_pacbio_sample():
    # GIVEN a PacBio sample with pacbio sequencing runs
    sample = Sample(
        _sample_run_metrics=[
            PacbioSampleSequencingMetrics(hifi_yield=10),
            PacbioSampleSequencingMetrics(hifi_yield=90),
        ]
    )
    # WHEN getting the accumulated HiFi yield
    hifi_yield: int | None = sample.hifi_yield

    # THEN the value is the sum of all the sample metric yields
    assert hifi_yield == 100


def test_hifi_yield_illumina_sample():
    # GIVEN a Illumina sample with Illumina sequencing runs
    sample = Sample(
        _sample_run_metrics=[
            IlluminaSampleSequencingMetrics(),
            IlluminaSampleSequencingMetrics(),
        ]
    )

    # WHEN getting the accumulated HiFi yield
    hifi_yield: int | None = sample.hifi_yield

    # THEN the value should be None
    assert hifi_yield is None


def test_hifi_yield_no_sample_sequencing_metrics():
    # GIVEN sample without sequencing metrics
    sample = Sample()

    # WHEN getting the accumulated HiFi yield
    hifi_yield: int | None = sample.hifi_yield

    # THEN the value should be None
    assert hifi_yield is None


def test_application_expected_hifi_yield():
    # GIVEN an application with target_hifi_yield and percent_hifi_yield_guaranteed
    application = Application(
        target_hifi_yield=200,
        percent_hifi_yield_guaranteed=75,
    )

    # WHEN getting the expected HiFi yield
    expected_hifi_yield: float | None = application.expected_hifi_yield

    # THEN the value should be calculated correctly
    assert expected_hifi_yield == 150


def test_application_expected_hifi_yield_no_target_hifi_yield():
    # GIVEN an application without target_hifi_yield
    application = Application(
        target_hifi_yield=None,
        percent_hifi_yield_guaranteed=None,
    )

    # WHEN getting the expected HiFi yield
    expected_hifi_yield: float | None = application.expected_hifi_yield

    # THEN the value should be None
    assert expected_hifi_yield is None


def test_sample_to_dict_pacbio_success():
    # GIVEN a PacBio sample with application, customer, sequencing_metrics, priority and a case
    application = Application(tag="PACBIOTAG")
    application_version = ApplicationVersion(application=application)
    customer = Customer(internal_id="cust000")
    case_sample = CaseSample(case_id=666)
    metrics = PacbioSampleSequencingMetrics(hifi_yield=13)
    sample = Sample(
        application_version=application_version,
        customer=customer,
        priority=Priority.standard,
        _sample_run_metrics=[metrics],
        links=[case_sample],
    )

    # WHEN serialising the sample
    dict_sample = sample.to_dict()

    # THEN the serialised sample has the expected entries
    assert dict_sample["priority"] == "standard"
    assert dict_sample["customer"]["internal_id"] == "cust000"
    assert dict_sample["application"]["tag"] == "PACBIOTAG"
    assert dict_sample["application_version"]
    assert dict_sample["hifi_yield"] == 13
    assert not dict_sample["uses_reads"]


def test_sample_to_dict_illumina_success():
    # GIVEN a Illumina sample with application, customer, sequencing_metrics, priority and a case
    application = Application(tag="ILLUMINATAG")
    application_version = ApplicationVersion(application=application)
    customer = Customer(internal_id="cust000")
    case_sample = CaseSample(case_id=666)
    metrics = IlluminaSampleSequencingMetrics()
    sample = Sample(
        application_version=application_version,
        customer=customer,
        priority=Priority.standard,
        _sample_run_metrics=[metrics],
        links=[case_sample],
        reads=13,
    )

    # WHEN serialising the sample
    dict_sample = sample.to_dict()

    # THEN the serialised sample has the expected entries
    assert dict_sample["priority"] == "standard"
    assert dict_sample["customer"]["internal_id"] == "cust000"
    assert dict_sample["application"]["tag"] == "ILLUMINATAG"
    assert dict_sample["application_version"]
    assert dict_sample["hifi_yield"] is None
    assert dict_sample["reads"] == 13
    assert dict_sample["uses_reads"]


@pytest.mark.parametrize(
    "priority_num, expected_priority_term",
    [
        (Priority.research, PriorityTerms.RESEARCH),
        (Priority.standard, PriorityTerms.STANDARD),
        (Priority.priority, PriorityTerms.PRIORITY),
        (Priority.express, PriorityTerms.EXPRESS),
        (Priority.clinical_trials, PriorityTerms.CLINICAL_TRIALS),
    ],
)
def test_sample_priority_term(priority_num: Priority, expected_priority_term: PriorityTerms):
    # GIVEN a sample with a priority
    sample = Sample(priority=priority_num)

    # WHEN getting the priority_term
    sample_priority_term = sample.priority_human

    # THEN the right priority term is given
    assert sample_priority_term == expected_priority_term


def test_application_expected_hifi_yield_success():
    # GIVEN an application with target hifi yield and percent hifi yield guaranteed set
    application = Application(
        tag="PacbioTag", target_hifi_yield=50, percent_hifi_yield_guaranteed=90
    )

    # WHEN calculating the expected hifi yield
    expected_hifi_yield: float | None = application.expected_hifi_yield

    # THEN the expected hifi yield should be the product of percent and target
    assert expected_hifi_yield == 45


def test_application_expected_hifi_yield_zero():
    # GIVEN an application with target hifi yield and percent hifi yield guaranteed set to 0 but not None (e.g. external application)
    application = Application(tag="PacbioTag", target_hifi_yield=0, percent_hifi_yield_guaranteed=0)

    # WHEN calculating the expected hifi yield
    expected_hifi_yield: float | None = application.expected_hifi_yield

    # THEN the expected hifi yield should be the product of the two
    assert expected_hifi_yield == 0


def test_application_expected_hifi_yield_missing_yield():
    # GIVEN an application without target hifi yield
    application = Application(
        tag="PacbioTag", target_hifi_yield=None, percent_hifi_yield_guaranteed=90
    )

    # WHEN calculating the expected hifi yield
    expected_hifi_yield: float | None = application.expected_hifi_yield

    # THEN no expected hifi yield should be returned
    assert expected_hifi_yield is None


def test_application_expected_hifi_yield_missing_percent_hifi_yield_guaranteed():
    # GIVEN an application without percent_hifi_yield_guaranteed
    application = Application(
        tag="PacbioTag", target_hifi_yield=50, percent_hifi_yield_guaranteed=None
    )

    # WHEN calculating the expected hifi yield
    expected_hifi_yield: float | None = application.expected_hifi_yield

    # THEN no expected hifi yield should be returned
    assert expected_hifi_yield is None


def test_application_expected_express_hifi_yield():
    # GIVEN an application with target_hifi_yield set
    application = Application(tag="PacbioTag", target_hifi_yield=50)

    # WHEN calculating the expected express hifi yield
    expected_express_hifi_yield: float | None = application.expected_express_hifi_yield

    # THEN the expected express hifi yield should be half of the target hifi yield
    assert expected_express_hifi_yield == 25


def test_application_expected_express_hifi_yield_missing_yield():
    # GIVEN an application with no target_hifi_yield set
    application = Application(tag="PacbioTag", target_hifi_yield=None)

    # WHEN calculating the expected express hifi yield
    expected_express_hifi_yield: float | None = application.expected_express_hifi_yield

    # THEN the expected express hifi yield should be None
    assert expected_express_hifi_yield is None


def test_application_expected_express_hifi_yield_zero_yield():
    # GIVEN an application with target_hifi_yield set to 0
    application = Application(tag="PacbioTag", target_hifi_yield=0)

    # WHEN calculating the expected express hifi yield
    expected_express_hifi_yield: float | None = application.expected_express_hifi_yield

    # THEN the expected express hifi yield should be 0
    assert expected_express_hifi_yield == 0


def test_case_sample_count(base_store: Store, helpers: StoreHelpers):
    """Test that the sample count of a case is the number of linked samples."""
    # GIVEN a case with three samples
    case: Case = helpers.add_case(store=base_store, internal_id="trio", name="trio")
    samples: list[Sample] = [
        helpers.add_sample(store=base_store, internal_id="sample_1"),
        helpers.add_sample(store=base_store, internal_id="sample_2"),
        helpers.add_sample(store=base_store, internal_id="sample_3"),
    ]
    helpers.relate_samples(base_store=base_store, case=case, samples=samples)

    # WHEN getting the sample count
    sample_count: int = case.sample_count

    # THEN it is three
    assert sample_count == 3


def test_case_sample_count_no_samples():
    """Test that a case without samples has a sample count of zero."""
    # GIVEN a case without samples
    case = Case()

    # WHEN getting the sample count
    sample_count: int = case.sample_count

    # THEN it is zero
    assert sample_count == 0


def test_case_sample_count_query(base_store: Store, helpers: StoreHelpers):
    """Test filtering and sorting cases on sample count in a query."""
    # GIVEN cases with one, three and zero samples
    single: Case = helpers.add_case(store=base_store, internal_id="single", name="single")
    single_sample: Sample = helpers.add_sample(store=base_store, internal_id="single_sample")
    helpers.relate_samples(base_store=base_store, case=single, samples=[single_sample])

    trio: Case = helpers.add_case(store=base_store, internal_id="trio", name="trio")
    trio_samples: list[Sample] = [
        helpers.add_sample(store=base_store, internal_id="trio_sample_1"),
        helpers.add_sample(store=base_store, internal_id="trio_sample_2"),
        helpers.add_sample(store=base_store, internal_id="trio_sample_3"),
    ]
    helpers.relate_samples(base_store=base_store, case=trio, samples=trio_samples)

    helpers.add_case(store=base_store, internal_id="empty", name="empty")

    # WHEN filtering on cases with three samples
    trio_cases: list[Case] = base_store._get_query(table=Case).filter(Case.sample_count == 3).all()

    # THEN only the trio case is returned
    assert [case.internal_id for case in trio_cases] == ["trio"]

    # WHEN sorting the cases on sample count
    sorted_cases: list[Case] = (
        base_store._get_query(table=Case)
        .filter(Case.internal_id.in_(["single", "trio", "empty"]))
        .order_by(Case.sample_count)
        .all()
    )

    # THEN the cases are ordered by number of samples
    assert [case.internal_id for case in sorted_cases] == ["empty", "single", "trio"]


def test_case_has_parent_links_trio(base_store: Store, helpers: StoreHelpers):
    """Test that a trio case has parent links."""
    # GIVEN a case with an index sample linked to its mother and father
    case: Case = helpers.add_case(store=base_store, internal_id="trio", name="trio")
    mother: Sample = helpers.add_sample(store=base_store, internal_id="mother")
    father: Sample = helpers.add_sample(store=base_store, internal_id="father")
    index: Sample = helpers.add_sample(store=base_store, internal_id="index")
    helpers.add_relationship(store=base_store, sample=mother, case=case)
    helpers.add_relationship(store=base_store, sample=father, case=case)
    helpers.add_relationship(
        store=base_store, sample=index, case=case, mother=mother, father=father
    )

    # WHEN checking if the case has parent links
    has_parent_links: bool = case.has_parent_links

    # THEN it does
    assert has_parent_links


def test_case_has_parent_links_siblings_without_parents(base_store: Store, helpers: StoreHelpers):
    """Test that a case with several samples but no parents linked has no parent links."""
    # GIVEN a case with two samples and no parents linked
    case: Case = helpers.add_case(store=base_store, internal_id="siblings", name="siblings")
    first_sibling: Sample = helpers.add_sample(store=base_store, internal_id="first_sibling")
    second_sibling: Sample = helpers.add_sample(store=base_store, internal_id="second_sibling")
    helpers.relate_samples(
        base_store=base_store, case=case, samples=[first_sibling, second_sibling]
    )

    # WHEN checking if the case has parent links
    has_parent_links: bool = case.has_parent_links

    # THEN it does not
    assert not has_parent_links


def test_case_has_parent_links_query(base_store: Store, helpers: StoreHelpers):
    """Test filtering cases on parent links in a query."""
    # GIVEN a case with an index sample linked to its father
    duo: Case = helpers.add_case(store=base_store, internal_id="duo", name="duo")
    father: Sample = helpers.add_sample(store=base_store, internal_id="father")
    index: Sample = helpers.add_sample(store=base_store, internal_id="index")
    helpers.add_relationship(store=base_store, sample=father, case=duo)
    helpers.add_relationship(store=base_store, sample=index, case=duo, father=father)

    # GIVEN a case with two samples and no parents linked
    siblings: Case = helpers.add_case(store=base_store, internal_id="siblings", name="siblings")
    first_sibling: Sample = helpers.add_sample(store=base_store, internal_id="first_sibling")
    second_sibling: Sample = helpers.add_sample(store=base_store, internal_id="second_sibling")
    helpers.relate_samples(
        base_store=base_store, case=siblings, samples=[first_sibling, second_sibling]
    )
    case_ids: list[str] = ["duo", "siblings"]

    # WHEN filtering on cases with parent links
    cases_with_parent_links: list[Case] = (
        base_store._get_query(table=Case)
        .filter(Case.internal_id.in_(case_ids), Case.has_parent_links)
        .all()
    )

    # THEN only the duo case is returned
    assert [case.internal_id for case in cases_with_parent_links] == ["duo"]
