from enum import Enum
from typing import Callable

from sqlalchemy.orm import Query

from cg.store.models import LabPrepMethod, LabPrepMethodVersion


def filter_lab_prep_methods_by_name(name: str, lab_prep_methods: Query, **kwargs) -> Query:
    """Return the lab prep method matching the given name."""
    return lab_prep_methods.filter(LabPrepMethod.name == name)


def filter_lab_prep_method_versions_by_method_entry_id(
    lab_prep_method_entry_id: int, lab_prep_method_versions: Query, **kwargs
) -> Query:
    """Return the lab prep method versions given a lab prep method entry id."""
    return lab_prep_method_versions.filter(
        LabPrepMethodVersion.lab_prep_method_id == lab_prep_method_entry_id
    )


def order_lab_prep_method_versions_by_major_minor_desc(
    lab_prep_method_versions: Query, **kwargs
) -> Query:
    """Return the lab prep method versions ordered by (major, minor) descending."""
    return lab_prep_method_versions.order_by(
        LabPrepMethodVersion.major.desc(), LabPrepMethodVersion.minor.desc()
    )


def apply_lab_prep_method_filter(
    filter_functions: list[Callable],
    lab_prep_methods: Query,
    name: str | None = None,
) -> Query:
    """Apply filtering functions to the lab prep method queries and return filtered results."""
    for filter_function in filter_functions:
        lab_prep_methods: Query = filter_function(name=name, lab_prep_methods=lab_prep_methods)
    return lab_prep_methods


def apply_lab_prep_method_version_filter(
    filter_functions: list[Callable],
    lab_prep_method_versions: Query,
    lab_prep_method_entry_id: int | None = None,
) -> Query:
    """Apply filtering functions to the lab prep method version queries and return filtered results."""
    for filter_function in filter_functions:
        lab_prep_method_versions: Query = filter_function(
            lab_prep_method_entry_id=lab_prep_method_entry_id,
            lab_prep_method_versions=lab_prep_method_versions,
        )
    return lab_prep_method_versions


class LabPrepMethodFilter(Enum):
    """Define LabPrepMethod filter functions."""

    BY_NAME: Callable = filter_lab_prep_methods_by_name


class LabPrepMethodVersionFilter(Enum):
    """Define LabPrepMethodVersion filter functions."""

    BY_METHOD_ENTRY_ID: Callable = filter_lab_prep_method_versions_by_method_entry_id
    ORDER_BY_MAJOR_MINOR_DESC: Callable = order_lab_prep_method_versions_by_major_minor_desc
