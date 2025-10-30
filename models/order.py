from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional

class OrderStatus(Enum):
    NEW = auto() 
    ACCEPTED = auto() 
    REJECTED = auto()
    AWAITING_PAYMENT = auto() 
    PAID = auto()
    FULFILLED = auto()
    QUEUED_UNTIL_OPEN = auto()


class FulfillmentType(Enum):
    DELIVERY = auto()
    PICKUP = auto()

class Order:
    def __init__(self, order_id, user_id, service_name=None, fulfillment=None,
                 delivery_time=None, delivery_address=None, status=OrderStatus.NEW,
                 payment_photo_file_id=None, product_items=None, username=None):
        self.id = order_id
        self.user_id = user_id
        self.username = username
        self.service_name = service_name
        self.product_items = product_items or []
        self.fulfillment = fulfillment
        self.delivery_time = delivery_time
        self.delivery_address = delivery_address
        self.status = status
        self.payment_photo_file_id = payment_photo_file_id

