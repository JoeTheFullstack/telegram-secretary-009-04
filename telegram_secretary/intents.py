"""Deterministic intent detection (no model involved).

One definition of "this message is about listings" for both the admin and the
customer path; before, the word lists were duplicated inside core.dispatch.
"""
import re

from properties import parse_natural

# Every listing keyword lives here, once. Two strictness levels because the
# owner also talks about invoices, staff and files; a customer mostly talks about
# property. Keep this list as the single source for both routers.
LISTING_WORDS_STRICT = ('ملک', 'املاک', 'آپارتمان', 'زمین', 'ویلا', 'مغازه',
                        'واحد', 'اجاره', 'رهن', 'خوابه', 'مجرد', 'مسکونی',
                        'property', 'properties', 'listing')
LISTING_WORDS_EXTRA = ('خانه', 'listings', 'apartment', 'house', 'home', 'villa',
                       'land', 'shop', 'buy', 'rent', 'bedroom', 'bedrooms')
LISTING_WORDS_BROAD = LISTING_WORDS_STRICT + LISTING_WORDS_EXTRA

# Old names kept for any external import; they now point at the same tuples.
CORE_LISTING_WORDS = LISTING_WORDS_STRICT
EXTRA_LISTING_WORDS = LISTING_WORDS_EXTRA

HANDOFF_WORDS = ('مدیر', 'انسان', 'اپراتور', 'تماس بگیر')

# "فایل properties.xlsx را بخوان" mentions a listing word ("properties") but is a
# FILE request: routing it to the catalogue returned a raw dump and the file was
# never opened. An explicit filename or read verb therefore leaves this path.
FILE_REQUEST = re.compile(
    r"[^\s]+\.(?:xlsx|xls|csv|pdf|txt|md|docx|json)\b"
    r"|بخوان|بخوانید|بخون|باز کن|بازش کن|\bread\b|\bopen\b",
    re.IGNORECASE,
)


def admin_listing_query(text: str):
    """Admin: strict word match only (owner talks to the agent about many things)."""
    lowered = text.lower()
    if text.strip().startswith('/'):
        return None
    if FILE_REQUEST.search(text):
        return None
    if any(w in lowered for w in LISTING_WORDS_STRICT):
        return parse_natural(text)
    return None


def customer_listing_query(text: str):
    """Customer: filters parsed OR any listing word. Returns filters dict or None."""
    filters = parse_natural(text)
    lowered = text.lower()
    if filters or any(w in lowered for w in LISTING_WORDS_BROAD):
        return filters
    return None


def wants_human(text: str) -> bool:
    return any(word in text for word in HANDOFF_WORDS)
