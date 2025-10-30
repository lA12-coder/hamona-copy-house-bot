#!/usr/bin/env python3
"""
Test script to verify bot initialization
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_bot():
    """Test bot initialization (runs the async initializer synchronously)."""
    from bot.bot import CopyHouseBot

    # Test token
    token = os.getenv("TELEGRAM_BOT_TOKEN", "test_token")
    # Create bot instance
    bot = CopyHouseBot(token=token, staff_ids=[])

    # Run async initialize() inside an event loop for testing
    asyncio.run(bot.initialize())

    # basic assertion that the database manager exists and orders manager is attached
    assert hasattr(bot, "db")
    assert hasattr(bot, "orders")

if __name__ == "__main__":
    test_bot()
