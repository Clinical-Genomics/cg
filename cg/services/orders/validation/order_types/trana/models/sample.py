from cg.models.orders.sample_base import PriorityEnum
from cg.services.orders.validation.models.sample import Sample


class TranaSample(Sample):
    negative_control: bool
    priority: PriorityEnum
