"""Storage and long-term memory for the secretary.

Two jobs, both about remembering things:

  * history  — the SQLite tables (clients / history / processed_updates) plus the
               helpers the bot needs: recent conversation, pruning, de-duplication.
  * notes    — the owner's explicit "/remember" and memory questions, delegated to
               the shared assistant's structured memory (agent_local.memory).

The router calls `explicit_note_answer()` before anything else and
`memory_question_answer()` only near the end, so system/file/catalogue questions
keep their precedence exactly as before this module existed.
"""
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB = BASE / "secretary.sqlite3"

HISTORY_KEEP_PER_CHAT = 200
PROCESSED_KEEP = 5000


# ------------------------------------------------------------------- storage
def connect(db=DB):
    """Open the database and make sure the schema exists."""
    connection = sqlite3.connect(db)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS clients (chat_id INTEGER PRIMARY KEY, name TEXT, "
        "mode TEXT NOT NULL DEFAULT 'auto', last_text TEXT DEFAULT '')")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS history (chat_id INTEGER NOT NULL, "
        "seq INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, content TEXT NOT NULL)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS processed_updates (update_id INTEGER PRIMARY KEY)")
    connection.commit()
    return connection


def conversation(conn, chat_id, system):
    """The last 12 messages of a chat plus the system prompt."""
    rows = conn.execute(
        "SELECT role, content FROM history WHERE chat_id=? ORDER BY seq DESC LIMIT 12",
        (chat_id,)).fetchall()
    return ([{"role": "system", "content": system}]
            + [{"role": role, "content": content} for role, content in reversed(rows)])


def log(conn, chat_id, role, content):
    """Append one message to the history."""
    conn.execute("INSERT INTO history(chat_id,role,content) VALUES(?,?,?)",
                 (chat_id, role, content))
    conn.commit()


def already_processed(conn, update_id: int) -> bool:
    """True when this Telegram update was handled before (no double answers)."""
    return conn.execute("SELECT 1 FROM processed_updates WHERE update_id=?",
                        (update_id,)).fetchone() is not None


def mark_processed(conn, update_id: int) -> None:
    conn.execute("INSERT OR IGNORE INTO processed_updates(update_id) VALUES(?)",
                 (update_id,))
    conn.execute("DELETE FROM processed_updates WHERE update_id <= "
                 "(SELECT MAX(update_id) FROM processed_updates) - ?",
                 (PROCESSED_KEEP,))
    conn.commit()


def prune_history(conn, keep_per_chat: int = HISTORY_KEEP_PER_CHAT) -> int:
    """Keep only the newest `keep_per_chat` messages of every chat."""
    cursor = conn.execute(
        "DELETE FROM history WHERE seq IN ("
        " SELECT seq FROM ("
        "  SELECT seq, ROW_NUMBER() OVER (PARTITION BY chat_id ORDER BY seq DESC) AS n "
        "  FROM history"
        " ) WHERE n > ?)", (keep_per_chat,))
    conn.commit()
    return cursor.rowcount


# --------------------------------------------------------------------- notes
def explicit_note_answer(text: str):
    """Handle /remember, /notes and /search. Returns None if not one of them."""
    from agent_local import explicit_note, remember
    from agent_local import memory
    note = explicit_note(text)
    if note is not None:
        return remember(note) if note else 'Note is empty. Use: /remember your note'
    if text == '/notes':
        return memory.list_notes(limit=10)
    if text.startswith('/search '):
        return memory.recall_notes(query=text[8:].strip())
    return None


def memory_question_answer(text: str):
    """"Do you remember ...?" questions. Returns None when it is not one."""
    from agent_local import is_note_question, is_memory_question
    from agent_local import memory, show_saved_notes
    if not (is_note_question(text) or is_memory_question(text)):
        return None
    recalled = memory.answer_from_memory(text)
    return recalled if recalled != 'No matching notes found.' else show_saved_notes()
