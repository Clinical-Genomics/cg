from cg.store.store import Store


def always_mandatory(entry: dict, status_db: Store) -> bool:
    return True


def never_mandatory(entry: dict, status_db: Store) -> bool:
    return False
