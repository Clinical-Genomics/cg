from sqlalchemy.orm import Query

from cg.store.filters.status_lab_prep_method_filters import (
    filter_lab_prep_method_versions_by_method_entry_id,
    filter_lab_prep_methods_by_name,
    order_lab_prep_method_versions_by_major_minor_desc,
)
from cg.store.models import LabPrepMethod, LabPrepMethodVersion
from cg.store.store import Store


def test_filter_lab_prep_methods_by_name(store: Store):
    """Test that filtering by name returns only the lab prep method with a matching name."""
    # GIVEN a store with two lab prep methods
    method_1 = LabPrepMethod(name="method_1")
    method_2 = LabPrepMethod(name="method_2")
    store.add_multiple_items_to_store([method_1, method_2])
    store.commit_to_store()

    # WHEN filtering by name
    filtered_query: Query = filter_lab_prep_methods_by_name(
        name="method_1", lab_prep_methods=store._get_query(table=LabPrepMethod)
    )

    # THEN only the matching lab prep method is returned
    assert filtered_query.count() == 1
    assert filtered_query.first().name == "method_1"


def test_filter_lab_prep_methods_by_name_no_match(store: Store):
    """Test that filtering by an unknown name returns an empty query."""
    # GIVEN a store without any lab prep methods
    lab_prep_method_query: Query = store._get_query(table=LabPrepMethod)
    assert lab_prep_method_query.count() == 0

    # WHEN filtering by a name that doesn't exist
    filtered_query: Query = filter_lab_prep_methods_by_name(
        name="missing_method", lab_prep_methods=lab_prep_method_query
    )

    # THEN the filtered query is empty
    assert filtered_query.count() == 0


def test_filter_lab_prep_method_versions_by_method_entry_id(store: Store):
    """Test that filtering versions by method entry id returns only matching versions."""
    # GIVEN a store with versions belonging to two different methods
    method_1 = LabPrepMethod(name="method_1")
    method_2 = LabPrepMethod(name="method_2")
    store.add_multiple_items_to_store([method_1, method_2])
    store.commit_to_store()

    version_1 = LabPrepMethodVersion(major=1, minor=0, lab_prep_method_id=method_1.id)
    version_2 = LabPrepMethodVersion(major=1, minor=0, lab_prep_method_id=method_2.id)
    store.add_multiple_items_to_store([version_1, version_2])
    store.commit_to_store()

    # WHEN filtering versions by the first method's entry id
    filtered_query: Query = filter_lab_prep_method_versions_by_method_entry_id(
        lab_prep_method_entry_id=method_1.id,
        lab_prep_method_versions=store._get_query(table=LabPrepMethodVersion),
    )

    # THEN only the version belonging to that method is returned
    assert filtered_query.count() == 1
    assert filtered_query.first().id == version_1.id


def test_order_lab_prep_method_versions_by_major_minor_desc(store: Store):
    """Test that versions are ordered by (major, minor) descending."""
    # GIVEN a store with versions out of order
    method = LabPrepMethod(name="method")
    store.add_item_to_store(method)
    store.commit_to_store()

    version_1_0 = LabPrepMethodVersion(major=1, minor=0, lab_prep_method_id=method.id)
    version_2_1 = LabPrepMethodVersion(major=2, minor=1, lab_prep_method_id=method.id)
    version_2_0 = LabPrepMethodVersion(major=2, minor=0, lab_prep_method_id=method.id)
    store.add_multiple_items_to_store([version_1_0, version_2_1, version_2_0])
    store.commit_to_store()

    # WHEN ordering the versions by (major, minor) descending
    ordered_versions: list[LabPrepMethodVersion] = (
        order_lab_prep_method_versions_by_major_minor_desc(
            lab_prep_method_versions=store._get_query(table=LabPrepMethodVersion)
        ).all()
    )

    # THEN the highest version comes first
    assert [(version.major, version.minor) for version in ordered_versions] == [
        (2, 1),
        (2, 0),
        (1, 0),
    ]
