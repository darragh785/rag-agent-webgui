from nicegui import ui, app
from dotenv import load_dotenv
import os
import uuid
import asyncio
import httpx
import json

load_dotenv()

# --- MTU-like palette ---
MTU_RED = '#d90725'
MTU_BLUE = '#00a2e1'
MTU_GOLD = '#f0af00'
MTU_BG = '#f8fafc'  # light background
MTU_INK = '#0f172a'  # dark text

PRIMARY_C = MTU_RED
ACCENT_C = MTU_BLUE
SECONDARY_C = MTU_GOLD
BACKGROUND_C = MTU_BG
INK_C = MTU_INK

GRADIENT_C = f'linear-gradient(90deg, {PRIMARY_C} 0%, {ACCENT_C} 55%, {SECONDARY_C} 100%)'

# --- Config ---
N8N_CHAT_URL = os.getenv('N8N_CHAT_URL', '').rstrip('/')
APP_TITLE = os.getenv('APP_TITLE', 'SPE4 RAG AI Assistant')

if not N8N_CHAT_URL:
    raise RuntimeError('N8N_CHAT_URL env var must be set to your Chat Trigger /chat URL')


def get_or_create_session_id() -> str:
    """Per-client session id stored in NiceGUI's client storage."""
    sid = app.storage.client.get('session_id')
    if not sid:
        sid = f'student-{uuid.uuid4()}'
        app.storage.client['session_id'] = sid
    return sid


def make_bubble(container, text: str, mine: bool = False, markdown: bool = False):
    """Render a chat bubble inside the given container.
    mine=True -> user message (right, solid red, plain text)
    mine=False -> assistant (left, white bubble, can render markdown)
    """
    bg = PRIMARY_C if mine else '#ffffff'
    fg = '#ffffff' if mine else INK_C
    align = 'flex-end' if mine else 'flex-start'

    with container:
        with ui.row().classes('w-full').style(f'justify-content:{align}; padding:2px 0;'):
            with ui.element('div').style(
                'max-width: 80%; '
                'padding: 10px 14px; '
                'border-radius: 14px; '
                f'background: {bg}; '
                f'color: {fg}; '
                'line-height: 1.35; '
                'font-size: 1rem; '
                'box-shadow: 0 2px 8px rgba(0,0,0,.08);'
            ):
                if markdown and not mine:
                    ui.markdown(text).classes('m-0').style('white-space: pre-wrap;')
                else:
                    ui.label(text).style('white-space: pre-wrap;')


async def call_n8n(prompt: str, session_id: str) -> str:
    """Send chatInput+sessionId to n8n ChatTrigger & return reply"""
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            N8N_CHAT_URL,
            headers={'Content-Type': 'application/json'},
            json={'chatInput': prompt, 'sessionId': session_id},
        )
        resp.raise_for_status()

    ct = resp.headers.get('content-type', '')

    # Try JSON response first
    if 'application/json' in ct:
        try:
            data = resp.json()
        except Exception:
            data = None

        if isinstance(data, dict):
            for k in ('text', 'message', 'reply', 'output', 'data'):
                v = data.get(k)
                if isinstance(v, str) and v.strip():
                    return v

            return json.dumps(data, ensure_ascii=False, indent=2)

    # Plain text fallback
    text = resp.text or ''
    if not text.strip():
        return f'(Empty response from n8n, HTTP {resp.status_code})'

    return text
@ui.page('/')
def index():
    session_id = get_or_create_session_id()

    # Global styles and meta
    ui.add_head_html(f'''
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
    body {{
        background: {BACKGROUND_C};
        color: {INK_C};
        margin: 0;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    .brand-bar {{
        background: {GRADIENT_C};
        height: 3px;
        width: 100%;
        border-radius: 2px;
    }}
    .chip {{
        padding: 6px 10px;
        border-radius: 999px;
        background: #ffffff;
        border: 1px solid #e5e7eb;
        font-size: 0.9rem;
        cursor: pointer;
    }}
    .chip:hover {{
        border-color: {PRIMARY_C};
        color: {PRIMARY_C};
    }}
    </style>
    ''')

    # --- MAIN COLUMN (header + chat + suggestions) ---
    with ui.column().classes('w-full items-stretch').style('max-width: 900px; margin: 0; padding: 0px;'):

        # Header and reset action
        with ui.row().classes('w-full items-center justify-between').style('padding: 12px 5px 8px 5px; margin: 0;'):
            with ui.column().style('gap:2px;'):
                ui.label(APP_TITLE).style('font-weight:700; font-size:1.25rem;')
                ui.label('MTU Smart Product Engineering').style('font-size:0.85rem; opacity:0.75;')

            with ui.row().style('gap:8px;'):
                reset_btn = ui.button('Reset', icon='restart_alt').props(f'color="{ACCENT_C}" text-color=white')
                reset_btn.style(
                    'min-width:70px; padding:4px 8px; font-size:0.8rem; '
                    f'border-radius:10px; background:{ACCENT_C};'
                )

        # ui.element('div').classes('brand-bar')
        ui.element('div').style(f'height:3px; width:100%; background:{GRADIENT_C}; border-radius:2px;')

        # Suggestions row
        suggestions = [
            'What is the current energy consumption of the building?',
            'Explain SPE RAG architecture.',
        ]

        suggestion_buttons = []

        with ui.row().classes('w-full').style('padding:6px 4px; flex-wrap:wrap; gap:4px; margin: 0;'):
            for s in suggestions:
                btn = ui.button(s).classes('chip').props('no-caps')
                suggestion_buttons.append((btn, s))

        # Chat area (container for bubbles)
        chat_scroll = ui.scroll_area().classes('w-full').style(
            'height: calc(100vh - 370px); padding: 8px 4px;'
        )

        # Initial message (markdown for nicer formatting)
        make_bubble(
            chat_scroll,
            "Welcome to the AI SPE assistant.\n"
            "I’m here to help you understand the Smart Product Engineering course.\n"
            "I use official information, so you can rely on the answers.",
            mine=False,
            markdown=True,
        )

    # --- FOOTER (input at the bottom, top-level) ---
    with ui.footer().classes('w-full').style(f'background:{BACKGROUND_C}; padding:4px 8px;'):
        with ui.column().classes('w-full').style('gap:4px;'):
            with ui.row().classes('w-full items-center').style('gap:8px;'):

                user_input = ui.input(
                    placeholder='Type your question…'
                ).props('clearable').classes('w-full').style(
                    f'background:white; padding: 10px 10px; font-size: 0.9rem;'
                )

                send_btn = ui.button('Send').props(f'color="{ACCENT_C}"') \
                    .style(
                        f'background:{ACCENT_C}; border-radius:10px; '
                        'padding:8px 14px; min-width:80px;'
                    )

                typing_label = (
                    ui.label('')
                    .style(f'opacity:0.6; padding: 6px; min-height:1.2em; color:{MTU_INK};')
                )

    # --- HANDLERS ---
    async def send_message(prompt: str):
        """Send a message to n8n and display reply."""
        nonlocal session_id

        if not prompt or not prompt.strip():
            return

        text = prompt.strip()
        user_input.value = ''

        make_bubble(chat_scroll, text, mine=True, markdown=False)

        await asyncio.sleep(0)
        chat_scroll.scroll_to(percent=1.0)

        typing_label.set_text('SPE assistant is thinking…')

        try:
            session_id = get_or_create_session_id()
            reply = await call_n8n(text, session_id)
            make_bubble(chat_scroll, reply, mine=False, markdown=True)

        except Exception as e:
            make_bubble(chat_scroll, f'Error contacting the server: {e}', mine=False, markdown=False)

        finally:
            typing_label.set_text('')
            await asyncio.sleep(0)
            chat_scroll.scroll_to(percent=1.0)

    async def on_send_click(_):
        await send_message(user_input.value)

    async def on_suggestion_click(_, t: str):
        await send_message(t)

    async def on_reset_click(_):
        nonlocal session_id
        session_id = f'student-{uuid.uuid4()}'
        app.storage.client['session_id'] = session_id
        chat_scroll.clear()

        make_bubble(
            chat_scroll,
            "Conversation reset.\n\n"
            "You can start a new set of questions about Smart Product Engineering.",
            mine=False,
            markdown=True,
        )

    # Wire buttons with async handlers
    send_btn.on('click', on_send_click)
    user_input.on('keydown.enter', on_send_click)
    reset_btn.on('click', on_reset_click)

    for btn, text in suggestion_buttons:
        async def handler(e, t=text):
            await on_suggestion_click(e, t)
        btn.on('click', handler)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host='0.0.0.0', port=8080, title='SPE RAG Assistant')