"""The property service: decide *whether* a message is a listing question and
turn the catalogue answer into a sentence for the owner.

Where the pieces live:
  properties.py   the search engine (filters, Persian parsing, safe file access)
  intents.py      "is this about listings?" for the owner and for customers
  this module     the owner-facing step: search -> model phrasing -> fallback

The facts always come from properties.xlsx. The model only rewrites them, and if
it fails the raw rows are returned, so a broken model never loses data.
"""
from intents import admin_listing_query
from prompts import ADMIN_SYSTEM_PROMPT
from properties import search_properties

# Tells the model the rows are authoritative; without it a small local model
# happily invents a price.
CATALOGUE_DATA_MARK = (
    "\n\n[دادهٔ فهرست املاک — پاسخ را فقط بر اساس همین بده؛ "
    "عدد، متراژ یا ملک تازه نساز. جمله‌ی کوتاه فارسی بنویس.]\n"
)


def admin_listing_answer(text: str, conn, chat_id, admin_answer, conversation):
    """Answer an owner listing question, or None when it is not one."""
    filters = admin_listing_query(text)
    if filters is None:
        return None
    data = search_properties(**filters)
    return phrase(text, data, conn, chat_id, admin_answer, conversation)


def phrase(text: str, data: str, conn, chat_id, admin_answer, conversation):
    """Let the model phrase catalogue rows; fall back to the raw rows."""
    try:
        reply = admin_answer(text + CATALOGUE_DATA_MARK + data,
                             conversation(conn, chat_id, ADMIN_SYSTEM_PROMPT))
        if isinstance(reply, str) and reply.strip():
            return reply.strip()
    except Exception as exc:
        print(f'[catalogue phrasing] {exc}')
    return data


__all__ = ["admin_listing_answer", "phrase", "CATALOGUE_DATA_MARK"]
