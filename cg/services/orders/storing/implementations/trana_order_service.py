import logging

from cg.services.orders.lims_service.service import OrderLimsService
from cg.services.orders.storing.service import StoreOrderService
from cg.services.orders.validation.models.order import Order
from cg.services.orders.validation.order_types.trana.models.order import TranaOrder
from cg.store.store import Store

LOG = logging.getLogger(__name__)


class StoreTranaOrderService(StoreOrderService):

    def __init__(self, status_db: Store, lims_service: OrderLimsService):
        self.status_db = status_db
        self.lims = lims_service

    def store_order(self, order: Order) -> dict:
        return super().store_order(order)

    def _store_order_data_in_status_db(self, order: TranaOrder):
        # TODO add the order
        # TODO create and add the cases
        # TODO create the CaseSamples
        # TODO add the samples
        pass
