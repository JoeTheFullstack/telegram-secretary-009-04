"""Customer-side router: register, notify the owner, hand off, then one model turn.

The customer never gets tools. The catalogue search happens in customer_flow
before the model is called, and the result is attached to the customer's message.
"""
import customer_flow
import memory_service
import system_info
from intents import wants_human


def customer_turn(question: str, messages: list, chat_fn):
    """One customer turn: plain chat, NO tools.

    Search is done deterministically before this call and its result is placed
    in `question`. Giving the model a search tool as well made it call the tool
    with empty arguments, overwrite the good result, and reply "nothing found".
    The customer path therefore stays tool-free.
    """
    convo = list(messages) + [{"role": "user", "content": question}]
    try:
        response = chat_fn(convo, None)
    except TypeError:
        response = chat_fn(convo)
    content = getattr(getattr(response, "message", response), "content", response)
    return (content or "").strip()


def handle_customer(conn, chat_id, name, text, admin_id, send, customer_answer,
                    info_path, conversation):
    if admin_id <= 0:
        send(chat_id, 'ربات هنوز توسط مدیر تنظیم نشده است. لطفاً بعداً مراجعه کنید.')
        return
    if text == '/start':
        send(chat_id, customer_flow.WELCOME)
        return
    mode = customer_flow.register(conn, chat_id, name, text)
    memory_service.log(conn, chat_id, 'user', text)
    # The owner gets every customer message; owner can take over without exposing files.
    if not customer_flow.notify_admin(send, admin_id, chat_id, name, text):
        return
    if mode == 'manual' or wants_human(text):
        send(chat_id, customer_flow.TO_MANAGER)
        return
    if system_info.is_customer_probe(text):
        memory_service.log(conn, chat_id, 'assistant', system_info.CUSTOMER_PROBE_REPLY)
        send(chat_id, system_info.CUSTOMER_PROBE_REPLY)
        return
    try:
        reply = customer_flow.answer(conn, chat_id, text, info_path, conversation,
                                     memory_service.log, customer_turn, customer_answer)
        if reply is None:
            send(chat_id, 'پیام شما به مدیر رسید؛ اطلاعات کسب‌وکار هنوز تکمیل نشده است.')
            return
        memory_service.log(conn, chat_id, 'assistant', reply)
        send(chat_id, reply)
    except Exception as exc:
        print(f'[customer model error] {exc}')
        send(chat_id, 'پیام شما به مدیر رسید؛ به‌زودی پاسخ می‌دهند.')
