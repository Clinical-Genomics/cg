from cg.services.orders.validation.models.order_with_samples import OrderWithSamples
from cg.services.orders.validation.order_types.trana_its.constants import TranaITSDeliveryType
from cg.services.orders.validation.order_types.trana_its.models.sample import TranaITSSample


class TranaITSOrder(OrderWithSamples[TranaITSSample]):
    delivery_type: TranaITSDeliveryType
