"""Telegram long-polling runner. Standard library HTTP; ollama package required.

One update at a time, but a single stuck model call can no longer freeze the
whole bot: the model client has a timeout (MODEL_TIMEOUT, default 180s) and every
update is marked processed in a `finally`, so a failure does not replay it.
"""
import json
import os
import time
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from core import already_processed, connect, dispatch, mark_processed, prune_history

BASE = Path(__file__).resolve().parent

# Localhost must never go through a system proxy (VPN tools break Ollama this way).
PROJECT_ROOT = BASE.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from assistant_sandbox import netenv  # noqa: E402,F401


def settings():
    path = BASE / 'config.env'
    if not path.exists():
        raise RuntimeError('config.env پیدا نشد؛ config.example.env را کپی و تکمیل کنید.')
    config = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            config[key.strip()] = value.strip().strip('"')
    token = config.get('TELEGRAM_BOT_TOKEN', '')
    if not token or token == 'PASTE_BOTFATHER_TOKEN_HERE' or ':' not in token:
        raise RuntimeError('TELEGRAM_BOT_TOKEN را در config.env وارد کنید.')
    try:
        admin = int(config.get('ADMIN_CHAT_ID', '0'))
    except ValueError as exc:
        raise RuntimeError('ADMIN_CHAT_ID باید یک عدد باشد.') from exc
    # The model client reads this at import time, so set it before importing it.
    timeout = config.get('MODEL_TIMEOUT', '').strip()
    if timeout:
        os.environ.setdefault('MODEL_TIMEOUT', timeout)
    # OLLAMA_MODEL in config.env overrides the shared config.py profile.
    return token, admin, config.get('OLLAMA_MODEL', '').strip()


def select_model_profile(agent, env_model: str) -> dict:
    """Activate the model pinned in config.env, reusing its real profile.

    Pinning a name used to create a generic "_env" profile, which silently threw
    away the tuned num_ctx/think/keep_alive of that model. Now the matching
    profile is activated; a name with no profile still works with defaults.
    """
    if not env_model:
        print('using profile from assistant_sandbox/config.json')
        return agent.config.resolve('assistant')
    key = agent.config.profile_key_for_model(env_model)
    if key:
        agent.config.set_active(key)
        print(f'pinned model {env_model} -> profile "{key}"')
    else:
        agent.config.add_runtime_profile('_env', env_model)
        agent.config.set_active('_env')
        print(f'no profile matches "{env_model}"; using defaults '
              f'(ctx=8192, thinking=model default). Add a profile in config.py for speed.')
    return agent.config.resolve('assistant')


def api(token, method, data=None, timeout=45):
    url = 'https://api.telegram.org/bot' + token + '/' + method
    body = urllib.parse.urlencode(data or {}).encode('utf-8') if data is not None else None
    req = urllib.request.Request(url, data=body)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        result = json.load(response)
    if not result.get('ok'):
        raise RuntimeError(method + ' failed: ' + str(result.get('description', 'unknown')))
    return result['result']


def send(token, chat_id, text):
    text = str(text).strip() or '(بدون متن)'
    for i in range(0, len(text), 3500):
        api(token, 'sendMessage', {'chat_id': chat_id, 'text': text[i:i+3500]}, timeout=15)


def dispatch_update(conn, update, admin, send_fn, customer_answer, admin_answer):
    """Route one update's message. Returns after handling or skipping it."""
    msg = update.get('message', {})
    chat_info = msg.get('chat', {})
    if chat_info.get('type') != 'private' or not isinstance(msg.get('text'), str):
        return
    chat_id = chat_info['id']
    who = msg.get('from', {})
    name = (who.get('first_name', '') + ' ' + who.get('last_name', '')).strip() \
        or who.get('username', 'مشتری')
    text = msg['text']
    if text.startswith('/id') and admin == 0:
        send_fn(chat_id, f'شناسه چت شما: {chat_id}\n'
                         'این عدد را در ADMIN_CHAT_ID قرار دهید و برنامه را دوباره اجرا کنید.')
        return
    # Do not let a customer use internal commands or see the local agent.
    dispatch(conn, chat_id, name, text, admin, send_fn, customer_answer, admin_answer)


def process_update(conn, update, token, admin, send_fn, customer_answer, admin_answer):
    """Handle one update and ALWAYS mark it processed.

    Without the `finally`, a crashed/slow handler left the Telegram offset
    unconfirmed: after a restart the same message arrived again (we saw one
    customer message stored three times with no answer).
    """
    update_id = update.get('update_id')
    if update_id is None:
        return
    if already_processed(conn, update_id):
        return
    try:
        dispatch_update(conn, update, admin, send_fn, customer_answer, admin_answer)
    except Exception as exc:
        message = (str(exc) or type(exc).__name__).replace(token, '[REDACTED]')
        print(f'[update {update_id}] {message}')
    finally:
        mark_processed(conn, update_id)


def main():
    token, admin, env_model = settings()
    # Import only after config validation, for clearer errors when first installing.
    import agent_local as agent
    profile = select_model_profile(agent, env_model)
    model = profile["name"]
    agent.MODEL = model
    print(f'agent profile: {profile["profile"]} '
          f'(ctx={profile["num_ctx"]}, keep_alive={profile["keep_alive"]}, '
          f'think={profile.get("think")}, timeout={agent.MODEL_TIMEOUT_SECONDS:.0f}s)')
    send_fn = lambda cid, text: send(token, cid, text)
    customer_answer = lambda messages, tools=None: agent.chat(
        messages=messages, tools=tools or None, **agent.config.chat_kwargs('assistant'))
    admin_answer = lambda question, messages: agent.run_turn(
        messages + [{'role': 'user', 'content': question}])
    if len(sys.argv) == 2 and sys.argv[1] == '--remove-webhook':
        api(token, 'deleteWebhook', {'drop_pending_updates': 'false'})
        print('Webhook disabled. Start the bot normally for long polling.')
        return
    webhook = api(token, 'getWebhookInfo')
    if webhook.get('url'):
        raise RuntimeError('This bot already has a webhook. Stopped without changing it. '
                           'If you intend to switch to polling, run: python bot.py --remove-webhook')
    conn = connect()
    pruned = prune_history(conn)
    if pruned:
        print(f'pruned {pruned} old history rows')
    me = api(token, 'getMe')
    print(f'Connected to @{me["username"]} | model={model} | admin={admin or "unset"}')
    if not admin:
        print('ADMIN_CHAT_ID=0: send /id from your private Telegram chat; customers are '
              'disabled until you set admin ID and restart.')
    offset = None
    while True:
        try:
            updates = api(token, 'getUpdates',
                          {'offset': offset or 0, 'timeout': 25,
                           'allowed_updates': '["message"]'}, timeout=35)
            for update in updates:
                offset = update['update_id'] + 1
                process_update(conn, update, token, admin, send_fn,
                               customer_answer, admin_answer)
        except KeyboardInterrupt:
            print('\nStopped.')
            break
        except Exception as exc:
            print(f'[polling] {str(exc).replace(token, "[REDACTED]")}')
            time.sleep(5)


if __name__ == '__main__':
    main()
