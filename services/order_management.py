from models.store_state import StoreState
from services.Notification import Notifier
from services.database import DatabaseManager
from models.order import *
from typing import Dict,List,Set,Optional
from models.service import Service
from models.product import Product
import textwrap
import os
from telegram.ext import (
ContextTypes,
)

class OrderManager:
    """Database-based order management"""
    def __init__(self, store: StoreState, notifier: Notifier, db_manager: DatabaseManager):
        self.store = store
        self.notifier = notifier
        self.db = db_manager
        self.products = {}
    
    def create_service_if_missing(self, name:str):
        if name not in self.store.services:
            self.store.services[name] = Service(name=name, available=True)
            
    async def list_services(self) -> List[Service]:
        return await self.db.list_services()
    
    async def set_service_availablity(self, name: str, available: bool) -> Service:
        await self.db.update_service_availability(name, available)
        return Service(name, available)
    
    async def add_product(self, product: Product):
        await self.db.create_product(product)
        self.products[product.id] = product

    async def ensure_seed_product(self, product: Product) -> Product:
        """Insert seed products without duplicating existing rows."""
        existing = await self.db.get_product_by_name(product.name)
        if existing:
            # Preserve live stock counts when available, but refresh price metadata.
            desired_stock = existing.stock if existing.stock and existing.stock > 0 else product.stock
            stock_update = desired_stock if desired_stock != existing.stock else None
            await self.db.update_product_fields(existing.id, price=product.price, stock=stock_update)
            refreshed = await self.db.get_product(existing.id)
            final_product = refreshed or existing
            self.products[final_product.id] = final_product
            product.id = final_product.id
            product.price = final_product.price
            product.stock = final_product.stock
            return final_product

        created = await self.db.create_product(product)
        self.products[created.id] = created
        return created

    async def list_products(self):
        products = await self.db.list_products()
        # Update local cache
        for product in products:
            self.products[product.id] = product
        return products

    async def create_product_order(
        self,
        *,
        user_id,
        product_id: int,
        qty: int,
        username: Optional[str] = None,
        queued_when_closed: bool = False,
    ) -> Optional[Order]:
        status = OrderStatus.QUEUED_UNTIL_OPEN if queued_when_closed else OrderStatus.NEW

        if hasattr(self.db, 'create_product_order_transaction'):
            order = await self.db.create_product_order_transaction(
                user_id=str(user_id),
                product_id=product_id,
                qty=qty,
                status=status,
                username=username,
            )
            if order:
                return order
            return None

        product = await self.db.get_product(product_id)
        if not product or product.stock < qty:
            return None

        new_stock = product.stock - qty
        await self.db.update_product_stock(product_id, new_stock)
        product.stock = new_stock
        self.products[product_id] = product

        order_data = {
            'user_id': str(user_id),
            'username': username,
            'product_items': [(product_id, qty)],
            'status': status.name,
        }

        return await self.db.create_order(order_data)
    
    # delete products (safe)
    async def delete_product(self, product_name: str) -> bool:
        """Delete product by name from DB and local cache.

        Returns True if deleted, False if the product was not found.
        """
        # Try database deletion first
        try:
            deleted = False
            if hasattr(self.db, 'delete_product_by_name'):
                deleted = await self.db.delete_product_by_name(product_name)
            else:
                # No DB helper available: attempt to find product id and delete
                products = await self.db.list_products()
                target = next((p for p in products if p.name == product_name), None)
                if target:
                    # delete by id
                    await self.db.update_product_stock(target.id, 0)
                    deleted = True

            # Remove from local caches if present
            # StoreState.products uses product name keys; remove safely
            if product_name in self.store.products:
                try:
                    del self.store.products[product_name]
                except KeyError:
                    pass

            # Also remove from local products by id cache
            to_remove = [pid for pid, p in self.products.items() if p.name == product_name]
            for pid in to_remove:
                del self.products[pid]

            return bool(deleted)
        except Exception:
            return False
    
    #checking if the store is open or close
    
    async def is_open(self) -> bool:
        return await self.db.get_store_state()
    
    async def set_open(self, open_state: bool):
        await self.db.set_store_state(open_state)
        
    #creating an order
    async def create_order(
        self,
        *,
        user_id: str,
        username: Optional[str],
        service_name: str,
        fulfillment: FulfillmentType,
        delivery_time: Optional[str] = None,
        delivery_address: Optional[str] = None,
        queued_when_closed: bool = False,
        ) -> Order:
        status = OrderStatus.QUEUED_UNTIL_OPEN if queued_when_closed else OrderStatus.NEW
        
        order_data = {
            'user_id': user_id,
            'username': username,
            'service_name': service_name,
            'fulfillment': fulfillment.name if fulfillment else None,
            'delivery_time': delivery_time,
            'delivery_address': delivery_address,
            'status': status.name
        }
        
        return await self.db.create_order(order_data)
    
    #get specific order
    async def get(self, order_id: int) -> Optional[Order]:
        return await self.db.get_order(order_id)
    
    #List all orders
    async def list(self) -> List[Order]:
        return await self.db.list_orders()
    
    async def staff_accept(self, context: ContextTypes.DEFAULT_TYPE, order_id: int):
        order = await self.get(order_id)
        if not order:
            return "Order not found."
        if order.status not in (OrderStatus.NEW, OrderStatus.QUEUED_UNTIL_OPEN):
           return f"Order #{order_id} is not pending. Current status: {order.status.name}"
        
        await self.db.update_order_status(order_id, OrderStatus.ACCEPTED)
        order.status = OrderStatus.ACCEPTED
        
        
        # For delivery, request payment proof; for pickup, allow pay in person
        if order.fulfillment == FulfillmentType.DELIVERY:
            order.status = OrderStatus.AWAITING_PAYMENT   
            await self.notifier.notify_user(context, order.user_id, textwrap.dedent(
            f"""
            ✅ Your order #{order.id} was accepted!\n\n
            Please pay via bank transfer and upload a payment image here.\n
            Bank details:\n• Bank: CBE Bank\n• Account: 1000616637545\n• Name: Lidet Admassu\n
            After uploading a clear receipt photo, our staff will verify it.
            """
            ).strip(),
            )
        
        
        else:
            # Pickup: no pre-payment required
            await self.notifier.notify_user(
            context,
            order.user_id,
            f"✅ Your pickup order #{order.id} was accepted! You can pay in person at the counter.",
            )
            return f"Order #{order.id} accepted. User has been notified."




    async def staff_reject(self, context: ContextTypes.DEFAULT_TYPE, order_id: int, reason: str = "") -> str:
        order = await self.get(order_id)
        if not order:
            return "Order not found."
        if order.status in (OrderStatus.REJECTED, OrderStatus.FULFILLED):
            return f"Order #{order_id} cannot be rejected. Status: {order.status.name}"
        
        await self.db.update_order_status(order_id, OrderStatus.REJECTED)
        order.status = OrderStatus.REJECTED
        await self.notifier.notify_user(
            context,
            order.user_id,
            f"❌ Unfortunately, your order #{order.id} was rejected. {('Reason: ' + reason) if reason else ''}",
        )
        return f"Order #{order.id} rejected."


    async def attach_payment_photo(self, context: ContextTypes.DEFAULT_TYPE, user_id: int, photo_file_id: str) -> str:
        # Find the latest order from this user awaiting payment
        user_orders = await self.db.get_orders_by_user(str(user_id))
        candidates = [o for o in user_orders if o.status == OrderStatus.AWAITING_PAYMENT]
        if not candidates:
            return "No order awaiting payment was found."
        # Pick the newest
        order = sorted(candidates, key=lambda o: o.id)[-1]
        await self.db.update_payment_photo(order.id, photo_file_id)
        order.payment_photo_file_id = photo_file_id
        await self.notifier.notify_staff(
            context,
            textwrap.dedent(
                f"""
                📥 Payment image uploaded for order #{order.id}\n
                Service: {order.service_name}\nFulfillment: {(order.fulfillment.name if order.fulfillment else "N/A")}\nUser: @{order.username or order.user_id}
                """
            ).strip(),
        )
        return f"Thanks! Payment image received for order #{order.id}. We will verify it shortly."


    async def staff_confirm_payment(self, context: ContextTypes.DEFAULT_TYPE, order_id: int) -> str:
        order = await self.get(order_id)
        if not order:
            return "Order not found."
        if order.status != OrderStatus.AWAITING_PAYMENT:
            return f"Order #{order_id} is not awaiting payment. Status: {order.status.name}"
        
        await self.db.update_order_status(order_id, OrderStatus.PAID)
        order.status = OrderStatus.PAID
        await self.notifier.notify_user(
            context,
            order.user_id,
            f"💳 Payment confirmed for order #{order.id}. We are now processing your order!",
        )
        return f"Order #{order.id}: payment confirmed."
                
            