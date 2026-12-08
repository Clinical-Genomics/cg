from cg.store.models import LabPrepMethod, LabPrepMethodVersion, Sample
from cg.store.store import Store
from tests.store_helpers import StoreHelpers


def test_get_lab_prep_method_by_name(store: Store):
    """Test that a lab prep method can be retrieved by its name."""
    # GIVEN a store with a lab prep method
    method = LabPrepMethod(name="method_1")
    store.add_item_to_store(method)
    store.commit_to_store()

    # WHEN getting the lab prep method by name
    retrieved_method = store.get_lab_prep_method_by_name(name="method_1")

    # THEN the correct method is returned
    assert retrieved_method is not None
    assert retrieved_method.id == method.id


def test_get_lab_prep_method_by_name_no_match(store: Store):
    """Test that getting a lab prep method by an unknown name returns None."""
    # GIVEN a store without any lab prep methods

    # WHEN getting a lab prep method by a name that doesn't exist
    retrieved_method = store.get_lab_prep_method_by_name(name="missing_method")

    # THEN None is returned
    assert retrieved_method is None


def test_get_latest_lab_prep_method_version_by_name(store: Store):
    """Test that the version with the highest (major, minor) is returned."""
    # GIVEN a store with a lab prep method with versions out of order
    method = LabPrepMethod(name="method_1")
    store.add_item_to_store(method)
    store.commit_to_store()

    version_1_0 = LabPrepMethodVersion(major=1, minor=0, lab_prep_method_id=method.id)
    version_2_1 = LabPrepMethodVersion(major=2, minor=1, lab_prep_method_id=method.id)
    version_2_0 = LabPrepMethodVersion(major=2, minor=0, lab_prep_method_id=method.id)
    store.add_multiple_items_to_store([version_1_0, version_2_1, version_2_0])
    store.commit_to_store()

    # WHEN getting the latest version by the method's name
    latest_version = store.get_latest_lab_prep_method_version_by_name(name="method_1")

    # THEN the version with the highest (major, minor) is returned
    assert latest_version is not None
    assert (latest_version.major, latest_version.minor) == (2, 1)


def test_get_latest_lab_prep_method_version_by_name_no_method(store: Store):
    """Test that getting the latest version for an unknown method returns None."""
    # GIVEN a store without any lab prep methods

    # WHEN getting the latest version for a name that doesn't exist
    latest_version = store.get_latest_lab_prep_method_version_by_name(name="missing_method")

    # THEN None is returned
    assert latest_version is None


def test_get_samples_by_internal_ids(store: Store, helpers: StoreHelpers):
    """Test that samples matching any of the given internal ids are returned."""
    # GIVEN a store with three samples
    sample_1 = helpers.add_sample(store, internal_id="sample_1", name="sample_1")
    sample_2 = helpers.add_sample(store, internal_id="sample_2", name="sample_2")
    helpers.add_sample(store, internal_id="sample_3", name="sample_3")

    # WHEN getting samples by a subset of internal ids
    samples: list[Sample] = store.get_samples_by_internal_ids(internal_ids=["sample_1", "sample_2"])

    # THEN only the matching samples are returned
    assert {sample.id for sample in samples} == {sample_1.id, sample_2.id}


def test_get_samples_by_internal_ids_no_match(store: Store, helpers: StoreHelpers):
    """Test that getting samples by unknown internal ids returns an empty list."""
    # GIVEN a store with a sample
    helpers.add_sample(store, internal_id="sample_1", name="sample_1")

    # WHEN getting samples by an internal id that doesn't exist
    samples: list[Sample] = store.get_samples_by_internal_ids(internal_ids=["missing_sample"])

    # THEN no samples are returned
    assert samples == []
