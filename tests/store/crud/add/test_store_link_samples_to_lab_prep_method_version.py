from cg.store.models import LabPrepMethod, LabPrepMethodVersion, SampleLabPrepMethodVersion
from cg.store.store import Store
from tests.store_helpers import StoreHelpers


def test_link_samples_to_lab_prep_method_version(store: Store, helpers: StoreHelpers):
    """Test that links are created between samples and a lab prep method version."""
    # GIVEN a store with a lab prep method version and two samples
    method = LabPrepMethod(name="method_1")
    store.add_item_to_store(method)
    store.commit_to_store()
    version = LabPrepMethodVersion(major=1, minor=0, lab_prep_method_id=method.id)
    store.add_item_to_store(version)
    store.commit_to_store()

    sample_1 = helpers.add_sample(store, internal_id="sample_1", name="sample_1")
    sample_2 = helpers.add_sample(store, internal_id="sample_2", name="sample_2")

    # WHEN linking the samples to the lab prep method version
    new_links = store.link_samples_to_lab_prep_method_version(
        samples=[sample_1, sample_2], lab_prep_method_version=version
    )
    store.commit_to_store()

    # THEN two new links are returned and persisted
    assert len(new_links) == 2
    all_links = store._get_query(table=SampleLabPrepMethodVersion).all()
    assert {link.sample_id for link in all_links} == {sample_1.id, sample_2.id}
    assert all(link.lab_prep_method_version_id == version.id for link in all_links)


def test_link_samples_to_lab_prep_method_version_is_idempotent(store: Store, helpers: StoreHelpers):
    """Test that linking an already-linked sample again is a no-op, not an error."""
    # GIVEN a store with a lab prep method version and a sample already linked to it
    method = LabPrepMethod(name="method_1")
    store.add_item_to_store(method)
    store.commit_to_store()
    version = LabPrepMethodVersion(major=1, minor=0, lab_prep_method_id=method.id)
    store.add_item_to_store(version)
    store.commit_to_store()

    sample_1 = helpers.add_sample(store, internal_id="sample_1", name="sample_1")
    sample_2 = helpers.add_sample(store, internal_id="sample_2", name="sample_2")

    store.link_samples_to_lab_prep_method_version(
        samples=[sample_1], lab_prep_method_version=version
    )
    store.commit_to_store()

    # WHEN linking the same sample again alongside a new sample
    new_links = store.link_samples_to_lab_prep_method_version(
        samples=[sample_1, sample_2], lab_prep_method_version=version
    )
    store.commit_to_store()

    # THEN only the new sample's link is created
    assert len(new_links) == 1
    assert new_links[0].sample_id == sample_2.id

    # THEN there is still exactly one link per sample, no duplicates
    all_links = store._get_query(table=SampleLabPrepMethodVersion).all()
    assert len(all_links) == 2
    assert {link.sample_id for link in all_links} == {sample_1.id, sample_2.id}
