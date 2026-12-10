from typing import Callable

from cg.models.deliverables_mandatory_conditions import MandatoryCondition
from cg.store.store import Store


def always_mandatory(entry: dict, status_db: Store) -> bool:
    return True


def never_mandatory(entry: dict, status_db: Store) -> bool:
    return False


RULES: dict[MandatoryCondition, Callable[[dict, Store], bool]] = {
    MandatoryCondition.ALWAYS: always_mandatory,
    MandatoryCondition.NEVER: never_mandatory,
}
