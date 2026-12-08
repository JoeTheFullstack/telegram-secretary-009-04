"""Owner-side router: commands, then system/file/catalogue/memory, then the agent.

One job: decide which owner handler answers a message. The actual work lives in
admin_commands (slash commands), system_info (questions about the bot itself),
property_service (listing questions) and memory_service (notes + history).
"""
import admin_commands
import memory_service
import property_service
import system_info
from admin_commands import ADMIN_COMMANDS, ADMIN_HELP  # noqa: F401  (re-exported)
from prompts import ADMIN_SYSTEM_PROMPT  # noqa: F401  (re-exported)


def handle_admin(conn, chat_id, text, send, admin_answer, conversation):
    handler = admin_commands.find_handler(text)
    if handler:
        handler(conn, chat_id, text, send, log=memory_service.log)
        return
    if text.startswith('/') and text.split()[0] not in ADMIN_COMMANDS:
        send(chat_id, 'Unknown command: ' + text.split()[0]
             + '\nSend /help to see the available commands.')
        return
    try:
        _free_text(conn, chat_id, text, send, admin_answer, conversation)
    except Exception as exc:
        message = str(exc) or type(exc).__name__
        print(f'[admin error] {message}')
        send(chat_id, 'Agent error: ' + message[:900])


def _free_text(conn, chat_id, text, send, admin_answer, conversation):
    """Order matters: an explicit note wins, then files, then the catalogue."""
    from agent_local import run_tool

    answer = memory_service.explicit_note_answer(text)
    if answer is None:
        file_call = system_info.file_read_request(text)
        if file_call is not None:
            answer = run_tool(file_call["name"], file_call["args"])
        elif system_info.is_file_list_question(text):
            answer = run_tool('list_files', {})
        else:
            answer = system_info.answer(text)
        if answer is None:
            answer = property_service.admin_listing_answer(
                text, conn, chat_id, admin_answer, conversation)
        if answer is None:
            answer = memory_service.memory_question_answer(text)
        if answer is None:
            answer = admin_answer(text,
                                  conversation(conn, chat_id, ADMIN_SYSTEM_PROMPT))
    memory_service.log(conn, chat_id, 'user', text)
    memory_service.log(conn, chat_id, 'assistant', answer)
    send(chat_id, answer)
