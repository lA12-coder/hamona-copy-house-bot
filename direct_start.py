#!/usr/bin/env python3
"""
Direct ASTU LEMAT Bot Startup Script
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def main():
    """Main function to start the bot"""
    try:
        # Check if required environment variables are set
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        if not token or token == "PUT-YOUR-TOKEN-HERE":
            print("TELEGRAM_BOT_TOKEN not set or invalid!")
            print("Please set your bot token in the .env file")
            return
        
        staff_ids = os.getenv("STAFF_CHAT_IDS", "")
        if not staff_ids:
            print("STAFF_CHAT_IDS not set. Staff commands will not work.")
        
        print("Starting ASTU LEMAT Bot...")
        
        # Import and create bot
        from bot.bot import CopyHouseBot
        bot = CopyHouseBot(token=token, staff_ids=staff_ids.split(",") if staff_ids else [])
        
        print("Bot created successfully!")
        print("Bot is now running... Press Ctrl+C to stop")
        
        # Run the bot directly
        from telegram import Update
        bot.app.run_polling(allowed_updates=Update.ALL_TYPES)
        
    except KeyboardInterrupt:
        print("Bot stopped by user")
    except Exception as e:
        print(f"Error starting bot: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
