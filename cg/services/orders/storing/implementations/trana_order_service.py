import logging

from cg.services.orders.storing.service import StoreOrderService
from cg.services.orders.validation.models.order import Order

LOG = logging.getLogger(__name__)


class StoreTranaOrderService(StoreOrderService):

    def __init__(self, status_db: Store, lims_service: OrderLimsService):
        self.status_db = status_db
        self.lims = lims_service

    def store_order(self, order: Order) -> dict:
        return super().store_order(order)
