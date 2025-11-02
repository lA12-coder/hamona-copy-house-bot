import pytest

from models.product import Product
from models.store_state import StoreState
from models.order import OrderStatus
from services.Notification import Notifier
from services.database import DatabaseManager
from services.order_management import OrderManager


@pytest.mark.asyncio
async def test_create_product_order_queue(tmp_path):
    db_path = tmp_path / "orders.db"
    db = DatabaseManager(str(db_path))
    await db.initialize()

    store = StoreState(open=False)
    notifier = Notifier([])
    manager = OrderManager(store, notifier, db)

    product = Product(0, "Queued Notebook", 10.0, 5)
    await manager.add_product(product)

    order = await manager.create_product_order(
        user_id="user-123",
        product_id=product.id,
        qty=2,
        username="tester",
        queued_when_closed=True,
    )

    assert order is not None
    assert order.status == OrderStatus.QUEUED_UNTIL_OPEN

    stored_product = await db.get_product(product.id)
    assert stored_product is not None
    assert stored_product.stock == 3


@pytest.mark.asyncio
async def test_create_product_order_open_store(tmp_path):
    db_path = tmp_path / "orders_open.db"
    db = DatabaseManager(str(db_path))
    await db.initialize()

    store = StoreState(open=True)
    notifier = Notifier([])
    manager = OrderManager(store, notifier, db)

    product = Product(0, "Open Notebook", 12.5, 4)
    await manager.add_product(product)

    order = await manager.create_product_order(
        user_id="user-456",
        product_id=product.id,
        qty=1,
        username="tester",
        queued_when_closed=False,
    )

    assert order is not None
    assert order.status == OrderStatus.NEW

    stored_product = await db.get_product(product.id)
    assert stored_product is not None
    assert stored_product.stock == 3
