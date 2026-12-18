from cg.models.orders.sample_base import PriorityEnum
from cg.services.orders.validation.models.sample import Sample
from cg.services.orders.validation.order_types.trana.constants import TranaControlValues


class TranaSample(Sample):
    # TODO: We should validate (negative=negative, positive/typo=error, empty/null=not control)
    control: TranaControlValues  # TODO: adjust the logic so that it works with this new StrEnum
    priority: PriorityEnum
    # TODO: Application tag will be a constant filled in the back-end: LXOCUSB000
    # TODO: same for container: should be No container
