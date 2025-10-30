#!/usr/bin/env python3
"""
ASTU LEMAT Bot Startup Script
This script initializes and runs the Telegram bot.
"""

import os
import sys
import asyncio
import logging
from dotenv import load_dotenv
from telegram import Update

# Load environment variables
load_dotenv()

# Configure logging with UTF-8 encoding
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

async def main():
    """Main function to start the bot"""
    try:
        # Check if required environment variables are set
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        if not token or token == "PUT-YOUR-TOKEN-HERE":
            logger.error("TELEGRAM_BOT_TOKEN not set or invalid!")
            logger.info("Please set your bot token in the .env file")
            return
        
        staff_ids = os.getenv("STAFF_CHAT_IDS", "")
        if not staff_ids:
            logger.warning("STAFF_CHAT_IDS not set. Staff commands will not work.")
        
        logger.info("Starting ASTU LEMAT Bot...")
        
        # Import bot after environment check
        from bot.bot import CopyHouseBot
        
        # Create and initialize bot
        bot = CopyHouseBot(token=token, staff_ids=staff_ids.split(",") if staff_ids else [])
        
        # Initialize database and load data
        logger.info("Initializing database...")
        await bot.initialize()
        
        logger.info("Bot initialized successfully!")
        logger.info("Bot is now running... Press Ctrl+C to stop")
        
        # Start the bot using the bot's run method
        await bot.run()
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Error starting bot: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(main())
