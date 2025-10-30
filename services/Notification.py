from typing import List
import logging
from telegram.ext import ContextTypes


class Notifier:
    """Sends staff/user notification.

    staff_ids: stored as a list of strings but normalized on init. When sending to
    a user id, we attempt to cast to int and log a helpful message on failure.
    """
    def __init__(self, staff_ids: List[str]):
        # Normalize staff ids to strings (environment variables are strings)
        self.staff_ids: List[str] = [str(s).strip() for s in (staff_ids or []) if str(s).strip()]

    # staff notifier
    async def notify_staff(self, context: ContextTypes.DEFAULT_TYPE, text: str):
        for chat_id in self.staff_ids:
            try:
                # Telegram API accepts int or str for chat_id, but prefer int when possible
                await context.bot.send_message(chat_id=int(chat_id) if chat_id.isdigit() else chat_id, text=text)
            except Exception:
                logging.exception("Failed to notify staff %s", chat_id)

    # user notifier
    async def notify_user(self, context: ContextTypes.DEFAULT_TYPE, user_id: str, text: str):
        try:
            # user_id may be stored as string; try to convert to int first
            chat_id = int(user_id) if str(user_id).isdigit() else user_id
            await context.bot.send_message(chat_id=chat_id, text=text)
        except Exception:
            logging.exception("Failed to notify user %s", user_id)