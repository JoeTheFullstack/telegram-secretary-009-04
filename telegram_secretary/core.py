"""Secretary core: database paths + dispatch. Nothing else.

dispatch() reads as three lines of decision; every piece of work belongs to a
module with one job:

  admin_router.py     owner messages  (commands, files, catalogue, notes, agent)
  customer_router.py  customer messages (register, notify, hand-off, one model turn)
  property_service.py listing questions -> catalogue rows -> model sentence
  memory_service.py   SQLite history, de-duplication and long-term notes
  intents.py          deterministic intent detection (one word list per strictness)
  prompts.py          every model-facing prompt
  system_info.py      deterministic answers about the bot itself
  customer_flow.py    the customer steps shared with the router
  properties.py       the catalogue search engine

The names below (connect/log/conversation/prune_history/…) are re-exported from
memory_service so existing imports and tests keep working.
"""
from pathlib import Path

import admin_router
import customer_router
import memory_service
from memory_service import (  # noqa: F401  (public API kept for bot.py and tests)
    HISTORY_KEEP_PER_CHAT,
    PROCESSED_KEEP,
    already_processed,
    connect,
    conversation,
    log,
    mark_processed,
    prune_history,
)

BASE = Path(__file__).resolve().parent
DB = BASE / "secretary.sqlite3"
INFO = BASE / "business_info.txt"


def dispatch(conn, chat_id, name, text, admin_id, send, customer_answer, admin_answer):
    """Route one Telegram message. Callbacks are injectable for offline tests."""
    text = (text or '').strip()
    if not text:
        return
    if chat_id == admin_id:
        admin_router.handle_admin(conn, chat_id, text, send, admin_answer,
                                  conversation=conversation)
    else:
        customer_router.handle_customer(conn, chat_id, name, text, admin_id, send,
                                        customer_answer, info_path=INFO,
                                        conversation=conversation)
