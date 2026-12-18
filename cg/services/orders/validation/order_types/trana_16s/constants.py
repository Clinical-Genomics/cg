from enum import StrEnum

from cg.constants import DataDelivery
from cg.models.orders.sample_base import ControlEnum


# TODO: Rethink if these constants should be defined twice
class Trana16SDeliveryType(StrEnum):
    ANALYSIS = DataDelivery.ANALYSIS_FILES
    NO_DELIVERY = DataDelivery.NO_DELIVERY


class Trana16SControlValues(StrEnum):
    NOT_CONTROL = ControlEnum.not_control  #
    NEGATIVE = ControlEnum.negative
