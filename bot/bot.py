from __future__ import annotations
import asyncio
import textwrap
import logging
import os
from telegram import (
    Update,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardRemove,
    InputMediaPhoto,
    BotCommand,
    BotCommandScopeChat,
    BotCommandScopeAllPrivateChats,
    MenuButtonCommands,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    ConversationHandler,
    CallbackQueryHandler,
    filters,
)
from enum import Enum, auto
from typing import List, Optional
from models.store_state import StoreState
from models.service import Service
from services.Notification import Notifier
from services.order_management import OrderManager
from services.database import DatabaseManager
from models.order import OrderStatus, FulfillmentType


class BotStates(Enum):
    CHOOSING_SERVICES = auto()
    CHOOSING_FULFILLMENT = auto()
    ENTERING_DELIVERY_TIME = auto()
    ENTERING_DELIVERY_ADDRESS = auto()
    CHOOSING_PRODUCT = auto()
    CHOOSING_PRODUCT_QUANTITY = auto()
    CONFIRMING_PRODUCT_ORDER = auto()


class CopyHouseBot:
    def __init__(self, token: str, staff_ids: List[str]):
        self.store = StoreState(open=True)
        normalized_staff = [str(s).strip() for s in (staff_ids or []) if str(s).strip()]
        self.notifier = Notifier(normalized_staff)
        db_path = os.getenv(
            "DATABASE_PATH",
            os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'astu_bot.db')),
        )
        self.db = DatabaseManager(db_path)
        self.orders = OrderManager(self.store, self.notifier, self.db)

        # Increase request timeouts to be more tolerant of slow networks
        # Use the ApplicationBuilder API to set timeouts safely
        self.app = (
            ApplicationBuilder()
            .token(token)
            .connect_timeout(10.0)
            .read_timeout(30.0)
            .build()
        )
        self._register_handlers()
        self._shutdown_event: Optional[asyncio.Event] = None

    async def _reply_text(self, update: Update, text: str, reply_markup=None):
        """Safely reply either to a message or edit a callback_query message."""
        try:
            if update is None:
                logging.warning("_reply_text called with None update: %s", text)
                return
            if getattr(update, 'message', None) is not None and update.message is not None:
                await update.message.reply_text(text, reply_markup=reply_markup)
            elif getattr(update, 'callback_query', None) and getattr(update.callback_query, 'message', None):
                await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
            else:
                logging.warning("No message or callback to reply to: %s", text)
        except Exception:
            logging.exception("Failed to send reply: %s", text)

    def _is_staff_user(self, update: Update) -> bool:
        user = getattr(update, 'effective_user', None)
        if not user:
            return False
        return str(getattr(user, 'id', '')) in (self.notifier.staff_ids or [])

    async def initialize(self):
        await self.db.initialize()
        await self._initialize_products()
        await self._initialize_services()

    async def _configure_command_menu(self) -> None:
        commands = [
            BotCommand("order", "Place a copy or printing order"),
            BotCommand("products", "Browse available stationary"),
            BotCommand("status", "Check store availability"),
            BotCommand("help", "Learn how to use the bot"),
        ]
        try:
            await self.app.bot.set_my_commands(commands)
            await self.app.bot.set_my_commands(commands, scope=BotCommandScopeAllPrivateChats())
            await self.app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
        except Exception:
            logging.exception("Failed to set default bot commands")

        if not self.notifier.staff_ids:
            return

        staff_commands = commands + [
            # BotCommand("set_open", "Mark the store as open"),
            BotCommand("set_closed", "Mark the store as closed"),
            BotCommand("list_orders", "Show recent customer orders"),
            BotCommand("accept_order", "Approve a pending order"),
            BotCommand("reject_order", "Reject an order with reason"),
            BotCommand("confirm_payment", "Confirm a customer's payment"),
        ]
        for staff_id in self.notifier.staff_ids:
            try:
                chat_id = int(staff_id)
                await self.app.bot.set_my_commands(staff_commands, scope=BotCommandScopeChat(chat_id=chat_id))
                await self.app.bot.set_chat_menu_button(chat_id=chat_id, menu_button=MenuButtonCommands())
            except ValueError:
                logging.warning("Invalid staff chat id for commands: %s", staff_id)
            except Exception:
                logging.exception("Failed to set staff commands for %s", staff_id)

    async def _initialize_products(self):
        from models.product import Product
        try:
            await self.db.remove_duplicate_products()
        except Exception:
            logging.exception("Failed to prune duplicate products")
        seed_path = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'data', 'seed_products.json'))
        if os.path.exists(seed_path):
            import json
            try:
                with open(seed_path, 'r', encoding='utf-8') as f:
                    items = json.load(f)
                for item in items:
                    name = item.get('name')
                    price = float(item.get('price', 0))
                    stock = int(item.get('stock', 0) or 0)
                    if not name:
                        continue
                    p = Product(item.get('id', None), name, price, stock)
                    await self.orders.ensure_seed_product(p)
            except Exception:
                logging.exception("Failed to load seed products %s", seed_path)
        else:
            products = [Product(1, "Notebook A4", 15.0, 50), Product(2, "Pen Blue", 5.0, 100)]
            for product in products:
                await self.orders.ensure_seed_product(product)
        try:
            await self.orders.list_products()
        except Exception:
            logging.exception("Failed to refresh product cache")

    async def _initialize_services(self):
        seed_path = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'data', 'seed_services.json'))
        if os.path.exists(seed_path):
            import json
            try:
                with open(seed_path, 'r', encoding='utf-8') as f:
                    items = json.load(f)
                for item in items:
                    await self.db.create_service(Service(item['name'], bool(item.get('available', True))))
            except Exception:
                logging.exception("Failed to load seed services %s", seed_path)
        else:
            services = [Service("Printing", True), Service("Photocopy", True)]
            for service in services:
                await self.db.create_service(service)

    async def _service_keyboard(self) -> InlineKeyboardMarkup:
        services = await self.orders.list_services()
        buttons = [[InlineKeyboardButton(s.name + (" ✅" if s.available else " ⛔"), callback_data=f"svc:{s.name}")] for s in services]
        return InlineKeyboardMarkup(buttons)

    def _fulfillment_keyboard(self) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([[InlineKeyboardButton("🚚 Delivery", callback_data="ful:delivery")], [InlineKeyboardButton("🏬 Pickup (walk-in)", callback_data="ful:pickup")]])

    async def _product_keyboard(self) -> InlineKeyboardMarkup:
        try:
            await self.db.remove_duplicate_products()
        except Exception:
            logging.exception("Failed to clean duplicate products before listing")

        products = await self.orders.list_products()
        buttons = []
        seen_names = {}
        for product in products:
            name_key = (product.name or "").strip().lower()
            if not name_key:
                continue
            if name_key in seen_names:
                continue
            seen_names[name_key] = product.id
            if product.id is None:
                logging.warning("Skipping product without id: %s", product.name)
                continue
            status = "✅" if product.stock > 0 else "⛔"
            price_text = f"${product.price}"
            stock_text = f"({product.stock} left)"
            button_text = f"{product.name} - {price_text} {stock_text} {status}"
            callback_data = f"prod:{product.id}"
            buttons.append([InlineKeyboardButton(button_text, callback_data=callback_data)])
        buttons.append([InlineKeyboardButton("🔙 Back to Services", callback_data="back:services")])
        return InlineKeyboardMarkup(buttons)

    def _product_flow_data(self, context: ContextTypes.DEFAULT_TYPE) -> dict:
        chat_data = getattr(context, "chat_data", None)
        if isinstance(chat_data, dict):
            return chat_data.setdefault("_product_flow", {})
        return context.user_data.setdefault("_product_flow", {})

    # ---------- Commands ----------
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not getattr(update, 'message', None):
            return
        welcome = textwrap.dedent(
            """
            👋 Welcome to Hamona CopyBet Bot!

            What would you like to do?
            • /order — place an order (services)
            • /products — browse stationary products
            • /status — check if we are open and see services
            • /help — learn how this works
            """
        ).strip()
        await self._reply_text(update, welcome)

    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not getattr(update, 'message', None):
            return
        help_text = textwrap.dedent(
            """
            ℹ️ How it works

            Services (Copy House):
            1) Use /order to place service orders
            2) Choose delivery or pickup. If delivery, you'll enter time & address.
            3) Staff accepts your order → for delivery you'll be asked for payment image.
            4) You'll receive updates at each step.

            Products (Stationary):
            1) Use /products to browse available stationary items
            2) Select a product and enter quantity
            3) Confirm your order
            4) Staff will process and notify you
            """
        ).strip()
        await self._reply_text(update, help_text)

    async def status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        is_open = await self.orders.is_open()
        open_text = "🟢 OPEN" if is_open else "🔴 CLOSED"
        services = await self.orders.list_services()
        services_lines = [f"• {s.name}: {'Available' if s.available else 'Unavailable'}" for s in services]
        text = f"Store status: {open_text}\n\n" + "\n".join(services_lines)
        await self._reply_text(update, text)

    async def products(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        ud: dict = context.user_data
        # Clear any stale selections when (re)starting the flow
        for key in ("selected_product", "selected_product_id", "product_quantity"):
            ud.pop(key, None)

        flow = self._product_flow_data(context)
        flow.clear()

        is_open = await self.orders.is_open()
        if not is_open:
            flow["queue_product_order"] = False
            keyboard = InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("🕒 Queue order for when we open", callback_data="closed_products:queue")],
                    [InlineKeyboardButton("🔔 Notify me when open", callback_data="closed_products:notify")],
                    [InlineKeyboardButton("❌ Cancel", callback_data="closed_products:cancel")],
                ]
            )
            await self._reply_text(
                update,
                "🔴 We are currently closed. You can queue a stationary order to be processed when we reopen or request a notification.",
                reply_markup=keyboard,
            )
            return BotStates.CHOOSING_PRODUCT

        flow["queue_product_order"] = False
        keyboard = await self._product_keyboard()
        text = "📚 Available Stationary Products:\n\nSelect a product to order:"
        await self._reply_text(update, text, reply_markup=keyboard)
        return BotStates.CHOOSING_PRODUCT

    # ---------- Order conversation ----------
    async def order_entry(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        is_open = await self.orders.is_open()
        if not is_open:
            text = "🔴 We are currently closed. Would you like to be notified when we open?"
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("Yes, notify me", callback_data="closed:notify")], [InlineKeyboardButton("No thanks", callback_data="closed:no")]])
            await self._reply_text(update, text, reply_markup=markup)
            return BotStates.CHOOSING_SERVICES
        keyboard = await self._service_keyboard()
        await self._reply_text(update, "What service would you like?", reply_markup=keyboard)
        return BotStates.CHOOSING_SERVICES

    async def pick_service(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = getattr(update, 'callback_query', None)
        if not query:
            return
        await query.answer()
        data = getattr(query, 'data', '') or ''
        parts = data.split(":", 1)
        service_name = parts[1] if len(parts) > 1 else data
        ud: dict = context.user_data
        ud["service"] = service_name
        await self._reply_text(update, f"Service: {service_name}\n\nHow would you like to receive your order?", reply_markup=self._fulfillment_keyboard())
        return BotStates.CHOOSING_FULFILLMENT

    async def pick_fulfillment(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = getattr(update, 'callback_query', None)
        if not query:
            return
        await query.answer()
        data = getattr(query, 'data', '') or ''
        parts = data.split(":", 1)
        fulfillment_type = parts[1] if len(parts) > 1 else data
        ud: dict = context.user_data
        ud["fulfillment"] = fulfillment_type
        if fulfillment_type == "delivery":
            await self._reply_text(update, "Please enter your preferred delivery time (e.g., '2:30 PM today' or 'tomorrow 10 AM'):")
            return BotStates.ENTERING_DELIVERY_TIME
        user = getattr(update, 'effective_user', None)
        if not user:
            await self._reply_text(update, "❌ Unable to identify user.")
            return ConversationHandler.END
        service_name = ud.get("service")
        if not service_name:
            await self._reply_text(update, "❌ Service selection missing. Please try /order again.")
            return ConversationHandler.END
        order = await self.orders.create_order(user_id=str(getattr(user, 'id', '')), username=getattr(user, 'username', None), service_name=service_name, fulfillment=FulfillmentType.PICKUP)
        await self._reply_text(update, f"✅ Order #{order.id} created for pickup!\n\nService: {order.service_name}\nStatus: {order.status.name}\n\nStaff will review and accept your order shortly.")
        await self.notifier.notify_staff(context, f"🆕 New pickup order #{order.id}\nService: {order.service_name}\nUser: @{getattr(user, 'username', user.id)}")
        return ConversationHandler.END

    async def delivery_time_entered(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = getattr(update, 'message', None)
        if msg is None:
            return BotStates.ENTERING_DELIVERY_TIME
        delivery_time = getattr(msg, 'text', '')
        ud: dict = context.user_data
        ud["delivery_time"] = delivery_time
        await self._reply_text(update, "Please enter your delivery address:")
        return BotStates.ENTERING_DELIVERY_ADDRESS

    async def delivery_address_entered(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = getattr(update, 'message', None)
        if msg is None:
            return BotStates.ENTERING_DELIVERY_ADDRESS
        delivery_address = getattr(msg, 'text', '')
        ud: dict = context.user_data
        ud["delivery_address"] = delivery_address
        user = getattr(update, 'effective_user', None)
        if not user:
            await self._reply_text(update, "❌ Unable to identify user.")
            return ConversationHandler.END
        service_name = ud.get("service")
        if not service_name:
            await self._reply_text(update, "❌ Service selection missing. Please try /order again.")
            return ConversationHandler.END
        order = await self.orders.create_order(user_id=str(getattr(user, 'id', '')), username=getattr(user, 'username', None), service_name=service_name, fulfillment=FulfillmentType.DELIVERY, delivery_time=ud.get("delivery_time"), delivery_address=delivery_address)
        await self._reply_text(update, f"✅ Order #{order.id} created for delivery!\n\nService: {order.service_name}\nDelivery Time: {order.delivery_time}\nAddress: {order.delivery_address}\nStatus: {order.status.name}\n\nStaff will review and accept your order shortly.")
        await self.notifier.notify_staff(context, f"🆕 New delivery order #{order.id}\nService: {order.service_name}\nTime: {order.delivery_time}\nAddress: {order.delivery_address}\nUser: @{getattr(user, 'username', user.id)}")
        return ConversationHandler.END

    # ---------- Product conversation ----------
    async def handle_products_closed_choice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = getattr(update, "callback_query", None)
        if not query:
            return BotStates.CHOOSING_PRODUCT
        await query.answer()
        data = getattr(query, "data", "") or ""
        parts = data.split(":", 1)
        action = parts[1] if len(parts) > 1 else parts[0]
        flow = self._product_flow_data(context)

        if action == "queue":
            flow["queue_product_order"] = True
            keyboard = await self._product_keyboard()
            await self._reply_text(
                update,
                "🕒 Got it. We'll place your order in the queue and process it as soon as we open. Please choose a product:",
                reply_markup=keyboard,
            )
            return BotStates.CHOOSING_PRODUCT

        if action == "notify":
            user = getattr(update, "effective_user", None)
            if user:
                self.store.open_reminder_waitlist.add(str(getattr(user, "id", "")))
            await self._reply_text(update, "✅ We'll notify you as soon as we're open again.")
            flow.clear()
            return ConversationHandler.END

        if action == "cancel":
            flow.clear()
            await self._reply_text(update, "No problem! Reach out whenever you're ready." )
            return ConversationHandler.END

        return BotStates.CHOOSING_PRODUCT

    async def pick_product(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = getattr(update, 'callback_query', None)
        if not query:
            return ConversationHandler.END
        await query.answer()
        data = getattr(query, 'data', '') or ''
        if data.startswith("back:"):
            if data == "back:services":
                keyboard = await self._service_keyboard()
                await self._reply_text(update, "What service would you like?", reply_markup=keyboard)
                return BotStates.CHOOSING_SERVICES
            return ConversationHandler.END
        parts = data.split(":", 1)
        product_id = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        if product_id is None:
            await self._reply_text(update, "❌ Invalid product selection.")
            return ConversationHandler.END
        product = await self.db.get_product(product_id)
        if not product:
            await self._reply_text(update, "❌ Product not found.")
            return ConversationHandler.END
        if product.stock <= 0:
            await self._reply_text(update, "❌ This product is out of stock.")
            return ConversationHandler.END
        flow = self._product_flow_data(context)
        flow["selected_product"] = product
        flow["selected_product_id"] = product_id
        await self._reply_text(update, f"📦 {product.name}\n💰 Price: ${product.price}\n📊 Stock: {product.stock} available\n\nEnter the quantity you want to order:")
        return BotStates.CHOOSING_PRODUCT_QUANTITY

    async def product_quantity_entered(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not getattr(update, 'message', None):
            return BotStates.CHOOSING_PRODUCT_QUANTITY
        try:
            text = update.message.text or ""
            quantity = int(text)
            if quantity <= 0:
                await self._reply_text(update, "❌ Please enter a valid quantity (greater than 0).")
                return BotStates.CHOOSING_PRODUCT_QUANTITY
            flow = self._product_flow_data(context)
            product_id = flow.get("selected_product_id")
            if not product_id:
                await self._reply_text(update, "❌ No product selected. Please choose a product first.")
                return BotStates.CHOOSING_PRODUCT
            product = await self.db.get_product(int(product_id))
            if not product:
                await self._reply_text(update, "❌ Product not found anymore. Please choose a product again.")
                return BotStates.CHOOSING_PRODUCT
            flow["selected_product"] = product
            if quantity > product.stock:
                await self._reply_text(update, f"❌ Only {product.stock} items available. Please enter a smaller quantity.")
                return BotStates.CHOOSING_PRODUCT_QUANTITY
            flow["product_quantity"] = quantity
            total_price = product.price * quantity
            await self._reply_text(
                update,
                f"📋 Order Summary:\n\nProduct: {product.name}\nQuantity: {quantity}\nPrice per item: ${product.price}\nTotal: ${total_price}\n\nWould you like to proceed with this order?",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Confirm Order", callback_data="confirm:product")], [InlineKeyboardButton("❌ Cancel", callback_data="cancel:product")]]),
            )
            return BotStates.CONFIRMING_PRODUCT_ORDER
        except ValueError:
            await self._reply_text(update, "❌ Please enter a valid number.")
            return BotStates.CHOOSING_PRODUCT_QUANTITY

    async def confirm_product_order(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = getattr(update, 'callback_query', None)
        if not query:
            return ConversationHandler.END
        await query.answer()
        if query.data == "cancel:product":
            await self._reply_text(update, "❌ Order cancelled.")
            return ConversationHandler.END
        flow = self._product_flow_data(context)
        product_id = flow.get("selected_product_id")
        quantity = flow.get("product_quantity")
        if product_id is None or quantity is None:
            await self._reply_text(update, "❌ Product selection or quantity missing. Please start again with /products")
            return ConversationHandler.END
        product = await self.db.get_product(int(product_id))
        if not product:
            await self._reply_text(update, "❌ Product not found anymore. Please start again with /products")
            return ConversationHandler.END
        user = getattr(update, 'effective_user', None)
        if not user:
            await self._reply_text(update, "❌ Unable to identify user.")
            return ConversationHandler.END
        queued_flag = bool(flow.get("queue_product_order"))
        if queued_flag:
            # Store might have opened since the user queued the order
            is_open_now = await self.orders.is_open()
            if is_open_now:
                queued_flag = False
        order = await self.orders.create_product_order(
            user_id=str(getattr(user, 'id', '')),
            product_id=product.id,
            qty=quantity,
            username=getattr(user, 'username', None),
            queued_when_closed=queued_flag,
        )
        if not order:
            await self._reply_text(update, "❌ Failed to create order. Product may be out of stock.")
            return ConversationHandler.END
        total_price = product.price * quantity
        if flow is not None:
            flow.clear()
        # Backward compatibility cleanup for any legacy keys in user_data
        ud = context.user_data
        ud.pop("selected_product", None)
        ud.pop("selected_product_id", None)
        ud.pop("product_quantity", None)
        ud.pop("queue_product_order", None)

        status_note = (
            "🕒 We're closed right now so your order is queued. We'll message you first thing when we open."
            if order.status == OrderStatus.QUEUED_UNTIL_OPEN
            else "👥 Our staff has been notified and will confirm shortly."
        )
        await self._reply_text(
            update,
            (
                f"✅ Product Order #{order.id} created!\n\n"
                f"Product: {product.name}\nQuantity: {quantity}\nTotal: ${total_price}\nStatus: {order.status.name}\n\n{status_note}"
            ),
        )

        staff_note = (
            "⏳ Order queued until store reopens." if order.status == OrderStatus.QUEUED_UNTIL_OPEN else ""
        )
        username = getattr(user, 'username', None)
        user_ref = f"@{username}" if username else f"ID: {getattr(user, 'id', 'unknown')}"
        staff_message = (
            f"🆕 New product order #{order.id}\n"
            f"Product: {product.name}\nQuantity: {quantity}\nTotal: ${total_price}\n"
            f"User: {user_ref}"
        )
        if staff_note:
            staff_message += f"\n{staff_note}"
        await self.notifier.notify_staff(context, staff_message)
        return ConversationHandler.END

    async def closed_flow_buttons(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = getattr(update, 'callback_query', None)
        if not query:
            return ConversationHandler.END
        await query.answer()
        data = getattr(query, 'data', '') or ''
        parts = data.split(":", 1)
        action = parts[1] if len(parts) > 1 else parts[0]
        if action == "notify":
            user = getattr(update, 'effective_user', None)
            if user:
                self.store.open_reminder_waitlist.add(str(getattr(user, 'id', '')))
            await self._reply_text(update, "✅ You'll be notified when we open! You can place your order then.")
        else:
            await self._reply_text(update, "No problem! Feel free to try again when we're open.")
        return ConversationHandler.END

    async def set_open(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        await self.orders.set_open(True)
        await self._reply_text(update, "✅ Store is now OPEN")
        for user_id in list(self.store.open_reminder_waitlist):
            try:
                await self.notifier.notify_user(context, user_id, "🎉 We're now OPEN! You can place your order with /order")
            except Exception:
                logging.exception("Failed to notify user %s", user_id)
        self.store.open_reminder_waitlist.clear()

    async def set_closed(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        await self.orders.set_open(False)
        await self._reply_text(update, "🔴 Store is now CLOSED")

    async def service_on(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        args = getattr(context, 'args', None) or []
        if not args:
            await self._reply_text(update, "Usage: /service_on <service_name>")
            return
        service_name = " ".join(args)
        service = await self.orders.set_service_availablity(service_name, True)
        await self._reply_text(update, f"✅ {service.name} is now available")

    async def service_off(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        args = getattr(context, 'args', None) or []
        if not args:
            await self._reply_text(update, "Usage: /service_off <service_name>")
            return
        service_name = " ".join(args)
        service = await self.orders.set_service_availablity(service_name, False)
        await self._reply_text(update, f"⛔ {service.name} is now unavailable")

    async def list_orders(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        orders = await self.orders.list()
        if not orders:
            await self._reply_text(update, "No orders found.")
            return

        text = "📋 Orders:\n\n"
        for order in orders[:10]:  # Show last 10 orders
            text += f"#{order.id} - {order.service_name} - {order.status.name}\n"
            if order.username:
                text += f"User: @{order.username}\n"
            text += "\n"

        await self._reply_text(update, text)

    async def accept_order(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        
        args = context.args
        if not args:
            await self._reply_text(update, "Usage: /accept_order <order_id>")
            return
        
        try:
            order_id = int(args[0])
        except ValueError:
            await self._reply_text(update, "Order id must be an integer.")
            return
        
        msg = await self.orders.staff_accept(context, order_id)
        await self._reply_text(update, str(msg))

    async def reject_order(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        
        args = context.args
        if not args:
            await self._reply_text(update, "Usage: /reject_order <order_id> [reason]")
            return
        
        try:
            order_id = int(args[0])
        except ValueError:
            await self._reply_text(update, "Order id must be an integer.")
            return
        
        reason = " ".join(args[1:]) if len(args) > 1 else ""
        msg = await self.orders.staff_reject(context, order_id, reason)
        await self._reply_text(update, str(msg))

    async def confirm_payment(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        
        args = context.args
        if not args:
            await self._reply_text(update, "Usage: /confirm_payment <order_id>")
            return
        
        try:
            order_id = int(args[0])
        except ValueError:
            await self._reply_text(update, "Order id must be an integer.")
            return

        msg = await self.orders.staff_confirm_payment(context, order_id)
        await self._reply_text(update, str(msg))

    async def list_products(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """List all products with stock information"""
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return

        products = await self.orders.list_products()
        if not products:
            await self._reply_text(update, "No products found.")
            return

        text = "📦 Product Inventory:\n\n"
        for product in products:
            status = "✅" if product.stock > 0 else "⛔"
            text += f"{status} {product.name}\n"
            text += f"   Price: ${product.price}\n"
            text += f"   Stock: {product.stock}\n\n"

        await self._reply_text(update, text)

    async def add_stock(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Add stock to a product"""
        if not self._is_staff_user(update):
            await self._reply_text(update, "❌ Access denied.")
            return
        
        args = context.args or []
        if len(args) < 2:
            await self._reply_text(update, "Usage: /add_stock <product_id> <quantity>")
            return
        
        try:
            product_id = int(args[0])
            quantity = int(args[1])
        except ValueError:
            await self._reply_text(update, "Product ID and quantity must be numbers.")
            return
        
        product = await self.db.get_product(product_id)
        if not product:
            await self._reply_text(update, "Product not found.")
            return
        
        product.stock += quantity
        await self.db.update_product_stock(product_id, product.stock)
        await self._reply_text(update, f"✅ Added {quantity} to {product.name}. New stock: {product.stock}")

    # ---------- Payment image from user ----------
    async def on_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Accept payment images anytime; tie to latest awaiting order
        msg = getattr(update, 'message', None)
        if msg is None or not getattr(msg, 'photo', None):
            return

        photo = msg.photo[-1]
        file_id = getattr(photo, 'file_id', None)
        user = getattr(update, 'effective_user', None)
        user_id = getattr(user, 'id', None)
        result = await self.orders.attach_payment_photo(context, user_id, file_id)
        await self._reply_text(update, str(result))

# ---------- Handler wiring ----------
    def _register_handlers(self):
        app = self.app
        # Public commands
        app.add_handler(CommandHandler("start", self.start))
        app.add_handler(CommandHandler("help", self.help))
        app.add_handler(CommandHandler("status", self.status))

        # Conversation for service ordering
        service_conv = ConversationHandler(
            entry_points=[CommandHandler("order", self.order_entry)],
            states={
                BotStates.CHOOSING_SERVICES: [CallbackQueryHandler(self.pick_service, pattern=r"^svc:")],
                BotStates.CHOOSING_FULFILLMENT: [CallbackQueryHandler(self.pick_fulfillment, pattern=r"^ful:")],
                BotStates.ENTERING_DELIVERY_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.delivery_time_entered)],
                BotStates.ENTERING_DELIVERY_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.delivery_address_entered)],
            },
            fallbacks=[],
            allow_reentry=True,
        )
        app.add_handler(service_conv)

        # Conversation for product ordering
        product_conv = ConversationHandler(
            entry_points=[CommandHandler("products", self.products)],
            states={
                BotStates.CHOOSING_PRODUCT: [
                    CallbackQueryHandler(self.handle_products_closed_choice, pattern=r"^closed_products:"),
                    CallbackQueryHandler(self.pick_product, pattern=r"^(prod:|back:)"),
                ],
                BotStates.CHOOSING_PRODUCT_QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.product_quantity_entered)],
                BotStates.CONFIRMING_PRODUCT_ORDER: [CallbackQueryHandler(self.confirm_product_order, pattern=r"^(confirm|cancel):product")],
            },
            fallbacks=[],
            allow_reentry=True,
        )
        app.add_handler(product_conv)

        # Closed-flow callback buttons
        app.add_handler(CallbackQueryHandler(self.closed_flow_buttons, pattern=r"^closed:"))

        # Staff commands
        app.add_handler(CommandHandler("set_open", self.set_open))
        app.add_handler(CommandHandler("set_closed", self.set_closed))
        app.add_handler(CommandHandler("service_on", self.service_on))
        app.add_handler(CommandHandler("service_off", self.service_off))
        app.add_handler(CommandHandler("list_orders", self.list_orders))
        app.add_handler(CommandHandler("accept_order", self.accept_order))
        app.add_handler(CommandHandler("reject_order", self.reject_order))
        app.add_handler(CommandHandler("confirm_payment", self.confirm_payment))
        app.add_handler(CommandHandler("list_products", self.list_products))
        app.add_handler(CommandHandler("add_stock", self.add_stock))

        # Payment photo handler
        app.add_handler(MessageHandler(filters.PHOTO, self.on_photo))

    async def run(self):
        """Run the bot inside an existing asyncio event loop."""
        if not self.app.updater:
            raise RuntimeError("Application is missing an Updater; polling cannot be started.")

        # Prepare a shutdown event so other parts of the program can request a graceful exit.
        self._shutdown_event = asyncio.Event()

        try:
            await self.app.initialize()
            if self.app.post_init:
                await self.app.post_init(self.app)

            await self._configure_command_menu()

            await self.app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            await self.app.start()

            try:
                await self._shutdown_event.wait()
            except asyncio.CancelledError:
                # Propagate cancellation so asyncio.run can surface KeyboardInterrupt cleanly.
                raise
        finally:
            try:
                if self.app.updater and self.app.updater.running:
                    await self.app.updater.stop()
            finally:
                if self.app.running:
                    await self.app.stop()
                if self.app.post_stop:
                    await self.app.post_stop(self.app)
                await self.app.shutdown()
                if self.app.post_shutdown:
                    await self.app.post_shutdown(self.app)

    def request_stop(self) -> None:
        """Signal the running bot loop to shut down."""
        if self._shutdown_event and not self._shutdown_event.is_set():
            self._shutdown_event.set()

# --------------- Entrypoint ---------------
async def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "PUT-YOUR-TOKEN-HERE")
    staff_env = os.getenv("STAFF_CHAT_IDS", "")
    staff_ids = [x.strip() for x in staff_env.split(",") if x.strip()]

    bot = CopyHouseBot(token=token, staff_ids=staff_ids)
    await bot.initialize()
    await bot.run()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())