#!/usr/bin/env python3
"""
Test script to verify all modules can be imported correctly.
"""

def test_imports():
    """Test importing all modules using assertions."""
    # Models
    from models.store_state import StoreState
    from models.service import Service
    from models.order import Order, OrderStatus, FulfillmentType
    from models.product import Product

    # Services
    from services.Notification import Notifier
    from services.order_management import OrderManager

    # Bot
    from bot.bot import CopyHouseBot, BotStates

    # Simple assertions that classes are available
    assert StoreState is not None
    assert Service is not None
    assert Order is not None
    assert Product is not None
    assert Notifier is not None
    assert OrderManager is not None
    assert CopyHouseBot is not None

if __name__ == "__main__":
    test_imports()
