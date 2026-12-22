from cg.store.models import Sample
from cg.store.store import Store


def always_mandatory(entry: dict, status_db: Store) -> bool:
    return True


def never_mandatory(entry: dict, status_db: Store) -> bool:
    return False


def tumour_sample_mandatory(entry: dict, status_db: Store) -> bool:
    sample: Sample = status_db.get_sample_by_internal_id_strict(entry["id"])
    return bool(sample.is_tumour)


def normal_sample_mandatory(entry: dict, status_db: Store) -> bool:
    sample: Sample = status_db.get_sample_by_internal_id_strict(entry["id"])
    return not bool(sample.is_tumour)
