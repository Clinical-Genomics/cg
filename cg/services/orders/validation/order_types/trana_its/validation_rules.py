from typing import Callable

from cg.services.orders.validation.order_types.trana_16s.validation_rules import (
    TRANA_16S_ORDER_RULES,
    TRANA_16S_SAMPLE_RULES,
)

TRANA_ITS_SAMPLE_RULES: list[Callable] = TRANA_16S_SAMPLE_RULES.copy()
TRANA_ITS_ORDER_RULES: list[Callable] = TRANA_16S_ORDER_RULES.copy()
