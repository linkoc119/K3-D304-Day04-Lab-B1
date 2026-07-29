from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

from chat import run_model_tool_loop, trim_history, write_transcript
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from versioning import artifact_version_dict, build_artifact_version


ROOT = Path(__file__).parent
ARTIFACTS_DIR = ROOT / "artifacts"
TRANSCRIPTS_DIR = ROOT / "transcripts"

load_lab_env(ROOT)

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,650&family=Source+Sans+3:wght@400;500;600;700&display=swap');

:root {
  --bg: #f7f3ec;
  --bg-panel: #fffcf7;
  --bg-assistant: #efe8dc;
  --bg-user: #6b4423;
  --bg-chip: #e8dfd2;
  --text: #2c241c;
  --text-muted: #5c5147;
  --border: #e4d9cb;
  --ok: #3d6b4f;
  --err: #8b3a2f;
}

html, body, [data-testid="stAppViewContainer"], .stApp {
  background: var(--bg) !important;
  color: var(--text) !important;
  font-family: "Source Sans 3", "Segoe UI", sans-serif;
}
[data-testid="stHeader"] { background: transparent; }
.block-container {
  padding-top: 1rem !important;
  padding-bottom: 1.5rem !important;
  max-width: 1400px;
}

/* Sidebar: force readable dark text on cream */
section[data-testid="stSidebar"] {
  background: #f1ebe2 !important;
  border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
section[data-testid="stSidebar"] [data-testid="stCaption"],
section[data-testid="stSidebar"] small {
  color: var(--text) !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
  color: var(--text) !important;
  font-family: "Fraunces", Georgia, serif !important;
}
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea,
section[data-testid="stSidebar"] [data-baseweb="select"] > div,
section[data-testid="stSidebar"] [data-baseweb="input"] {
  background: #fff !important;
  color: var(--text) !important;
  border: 1px solid var(--border) !important;
  border-radius: 10px !important;
}
section[data-testid="stSidebar"] code {
  background: #efe8dc !important;
  color: var(--text) !important;
}

h1, h2, h3, .brand-title, .panel-title {
  font-family: "Fraunces", Georgia, serif !important;
  color: var(--text) !important;
  letter-spacing: -0.02em;
}
.topbar {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 0.85rem;
}
.brand-title { font-size: 1.55rem; font-weight: 650; margin: 0; }
.brand-sub { color: var(--text-muted); font-size: 0.92rem; margin: 0.15rem 0 0; }
.pill {
  display: inline-flex;
  background: var(--bg-chip);
  border: 1px solid var(--border);
  color: var(--text-muted);
  border-radius: 999px;
  padding: 0.28rem 0.75rem;
  font-size: 0.82rem;
}
.panel-title {
  font-size: 1.15rem;
  font-weight: 650;
  margin: 0 0 0.55rem;
}
.stButton > button {
  border-radius: 999px !important;
  border: 1px solid var(--border) !important;
  background: #fff !important;
  color: var(--text) !important;
}
/* Compose bar above chat */
.compose-wrap input {
  background: #fff !important;
  color: var(--text) !important;
  border: 1px solid var(--border) !important;
  border-radius: 14px !important;
}
div[data-testid="stExpander"] {
  background: var(--bg-panel);
  border: 1px solid var(--border);
  border-radius: 12px;
}
/* Hide default bottom chat chrome if any leftover */
[data-testid="stBottomBlockContainer"],
[data-testid="stChatInput"] {
  display: none !important;
}
</style>
"""


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load_artifacts(version_label: str) -> dict[str, Any]:
    system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
    tools_path = ARTIFACTS_DIR / "tools.yaml"
    system_prompt = system_prompt_path.read_text(encoding="utf-8")
    declarations = load_tool_declarations(tools_path)
    artifact = build_artifact_version(version_label, system_prompt_path, tools_path)
    return {
        "system_prompt": system_prompt,
        "openai_tools": to_openai_tools(declarations),
        "tool_names": [item["name"] for item in declarations],
        "artifact": artifact,
    }


def ensure_session() -> None:
    defaults: dict[str, Any] = {
        "history": [],
        "display_messages": [],
        "last_result": None,
        "transcript_path": None,
        "transcript": None,
        "turn_index": 0,
        "pending_prompt": None,
        "pending_append_user": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def init_transcript(provider_name: str, model: str | None, version_label: str, artifact: Any) -> None:
    if st.session_state.transcript is not None:
        return
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    transcript_id = f"{version_label}_{provider_name}_{timestamp}"
    path = TRANSCRIPTS_DIR / f"{transcript_id}.transcript.json"
    st.session_state.transcript_path = path
    st.session_state.transcript = {
        "transcript_id": transcript_id,
        **artifact_version_dict(artifact),
        "provider": provider_name,
        "model": model,
        "source": "streamlit_app",
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "turns": [],
    }


def escape_keep_breaks(text: str) -> str:
    return html.escape(text or "").replace("\n", "<br>")


def chat_panel_html(messages: list[dict[str, str]]) -> str:
    rows: list[str] = []
    if not messages:
        rows.append(
            '<div class="row assistant"><div class="bubble hint">'
            "Gửi một request research để bắt đầu…"
            "<br><span>Ví dụ: Tin AI hôm nay có gì nổi bật?</span>"
            "</div></div>"
        )
    else:
        for message in messages:
            role = "user" if message.get("role") == "user" else "assistant"
            rows.append(
                f'<div class="row {role}"><div class="bubble {role}">'
                f'{escape_keep_breaks(message.get("content") or "")}</div></div>'
            )

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  body {{
    margin: 0;
    background: #fffcf7;
    font-family: "Source Sans 3", "Segoe UI", sans-serif;
    color: #2c241c;
  }}
  .shell {{
    border: 1px solid #e4d9cb;
    border-radius: 18px;
    background: #fffcf7;
    min-height: 520px;
    max-height: 62vh;
    overflow-y: auto;
    padding: 1rem;
    box-sizing: border-box;
  }}
  .row {{ display: flex; margin: 0.55rem 0; }}
  .row.user {{ justify-content: flex-end; }}
  .row.assistant {{ justify-content: flex-start; }}
  .bubble {{
    max-width: 88%;
    padding: 0.8rem 0.95rem;
    border-radius: 14px;
    line-height: 1.5;
    font-size: 0.95rem;
    word-break: break-word;
  }}
  .bubble.user {{
    background: #6b4423;
    color: #fff;
    border-bottom-right-radius: 5px;
  }}
  .bubble.assistant {{
    background: #efe8dc;
    color: #2c241c;
    border-bottom-left-radius: 5px;
  }}
  .bubble.hint {{
    width: 100%;
    max-width: 100%;
    text-align: center;
    background: transparent;
    border: 1px dashed #e4d9cb;
    color: #6f6256;
  }}
  .bubble.hint span {{ font-size: 0.85em; }}
</style>
</head>
<body>
  <div class="shell">{''.join(rows)}</div>
</body>
</html>
"""


def tool_panel_html(result: dict[str, Any] | None, transcript_name: str) -> str:
    if not result:
        body = (
            '<div class="empty">Chưa có tool trace.<br>'
            "Gửi request để xem rounds, args và result/error.</div>"
        )
    else:
        status = html.escape(str(result.get("status") or "—"))
        chips: list[str] = []
        rounds_html: list[str] = []
        for round_record in result.get("rounds") or []:
            round_no = round_record.get("round")
            calls = round_record.get("tool_calls") or []
            results = round_record.get("tool_results") or []
            if not calls:
                chips.append(f'<div class="nav"><strong>R{html.escape(str(round_no))}</strong>no tool</div>')
                rounds_html.append(
                    f'<div class="round"><div class="round-title">Round {html.escape(str(round_no))}</div>'
                    '<span class="chip">no tool call</span></div>'
                )
                continue

            for call in calls:
                name = html.escape(str(call.get("name") or "tool"))
                chips.append(f'<div class="nav"><strong>{name}</strong>round {html.escape(str(round_no))}</div>')

            call_bits = []
            for call in calls:
                args = html.escape(json.dumps(call.get("args") or {}, ensure_ascii=False))
                call_bits.append(
                    f'<span class="chip">{html.escape(str(call.get("name")))}({args})</span>'
                )
            result_bits = []
            for event in results:
                tool_name = html.escape(str(event.get("tool") or "tool"))
                payload = event.get("result") or {}
                err = payload.get("error") if isinstance(payload, dict) else None
                klass = "bad" if err else "ok"
                label = f"{tool_name} — ERROR" if err else f"{tool_name} — OK"
                pretty = html.escape(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
                result_bits.append(
                    f'<div class="result"><div class="{klass}">{label}</div>'
                    f"<pre>{pretty}</pre></div>"
                )
            rounds_html.append(
                f'<div class="round"><div class="round-title">Round {html.escape(str(round_no))}</div>'
                f'{"".join(call_bits)}{"".join(result_bits)}</div>'
            )

        body = (
            f'<div class="meta">Status: <strong>{status}</strong></div>'
            f'<div class="rail">{"".join(chips)}</div>'
            f'{"".join(rounds_html)}'
        )

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  body {{
    margin: 0;
    background: #fffcf7;
    font-family: "Source Sans 3", "Segoe UI", sans-serif;
    color: #2c241c;
  }}
  .shell {{
    border: 1px solid #e4d9cb;
    border-radius: 18px;
    background: #fffcf7;
    min-height: 520px;
    max-height: 62vh;
    overflow-y: auto;
    padding: 1rem;
    box-sizing: border-box;
  }}
  .meta {{ color: #6f6256; font-size: 0.82rem; margin-bottom: 0.65rem; }}
  .empty {{
    color: #6f6256;
    text-align: center;
    padding: 3rem 1rem;
    line-height: 1.5;
  }}
  .rail {{ display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.75rem; }}
  .nav {{
    background: #e8dfd2;
    border: 1px solid #e4d9cb;
    border-radius: 10px;
    padding: 0.45rem 0.6rem;
    font-size: 0.78rem;
    color: #6f6256;
    min-width: 5.2rem;
  }}
  .nav strong {{ display: block; color: #2c241c; font-size: 0.8rem; }}
  .round {{
    background: #f7f3ec;
    border: 1px solid #e4d9cb;
    border-radius: 12px;
    padding: 0.7rem 0.8rem;
    margin-bottom: 0.55rem;
  }}
  .round-title {{ font-weight: 600; font-size: 0.88rem; margin-bottom: 0.4rem; }}
  .chip {{
    display: inline-block;
    background: #efe8dc;
    border: 1px solid #e4d9cb;
    border-radius: 8px;
    padding: 0.2rem 0.5rem;
    margin: 0.12rem 0.18rem 0.12rem 0;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 0.74rem;
    color: #6b4423;
  }}
  .result {{ margin-top: 0.55rem; }}
  .ok {{ color: #3d6b4f; font-weight: 600; font-size: 0.82rem; }}
  .bad {{ color: #8b3a2f; font-weight: 600; font-size: 0.82rem; }}
  pre {{
    margin: 0.35rem 0 0;
    background: #fffcf7;
    border: 1px solid #e4d9cb;
    border-radius: 10px;
    padding: 0.55rem 0.65rem;
    overflow-x: auto;
    font-size: 0.72rem;
    line-height: 1.4;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  .file {{
    color: #6f6256;
    font-size: 0.75rem;
    margin-bottom: 0.55rem;
    word-break: break-all;
  }}
</style>
</head>
<body>
  <div class="shell">
    <div class="file">transcript: {html.escape(transcript_name)}</div>
    {body}
  </div>
</body>
</html>
"""


def run_turn(
    *,
    pending: str,
    artifacts: dict[str, Any],
    provider_name: str,
    selected_model: str | None,
    max_tool_rounds: int,
    history_window: int,
    append_user_bubble: bool,
) -> None:
    if append_user_bubble:
        st.session_state.display_messages.append({"role": "user", "content": pending})

    provider = make_provider(provider_name)
    messages = [
        {"role": "system", "content": artifacts["system_prompt"]},
        *trim_history(st.session_state.history, int(history_window)),
        {"role": "user", "content": pending},
    ]

    turn_index = int(st.session_state.turn_index) + 1
    st.session_state.turn_index = turn_index
    turn_record: dict[str, Any] = {
        "turn_index": turn_index,
        "started_at": now_iso(),
        "user": pending,
    }

    try:
        with st.spinner("Agent đang chạy tool loop…"):
            result = run_model_tool_loop(
                provider=provider,
                messages=messages,
                tools=artifacts["openai_tools"],
                model=selected_model,
                max_tool_rounds=int(max_tool_rounds),
            )
        assistant_text = result.get("assistant_text") or ""
        turn_record.update(result)
        st.session_state.last_result = result
        st.session_state.history.append({"role": "user", "content": pending})
        st.session_state.history.append({"role": "assistant", "content": assistant_text})
        st.session_state.display_messages.append({"role": "assistant", "content": assistant_text})
    except Exception as exc:
        err_text = f"{type(exc).__name__}: {exc}"
        turn_record.update({"status": "provider_error", "error": err_text, "assistant_text": err_text})
        st.session_state.last_result = turn_record
        st.session_state.display_messages.append({"role": "assistant", "content": err_text})

    turn_record["ended_at"] = now_iso()
    st.session_state.transcript["turns"].append(turn_record)
    write_transcript(st.session_state.transcript_path, st.session_state.transcript)


def main() -> None:
    st.set_page_config(page_title="Research Agent", layout="wide", initial_sidebar_state="expanded")
    ensure_session()
    st.markdown(THEME_CSS, unsafe_allow_html=True)

    with st.sidebar:
        st.markdown("### Cấu hình")
        provider_name = st.selectbox("Provider", ["openrouter", "openai", "anthropic", "gemini"], index=0)
        version_label = st.text_input("Artifact version", value="v3")
        model_choices = {
            "openrouter": [
                "(default) openai/gpt-4o-mini",
                "openai/gpt-4o-mini",
                "openai/gpt-4o",
                "anthropic/claude-3.5-sonnet",
                "google/gemini-2.0-flash-001",
                "meta-llama/llama-3.3-70b-instruct",
                "openrouter/free",
            ],
            "openai": [
                "(default) gpt-4o-mini",
                "gpt-4o-mini",
                "gpt-4o",
                "gpt-4.1-mini",
            ],
            "anthropic": [
                "(default) claude-3-5-sonnet-latest",
                "claude-3-5-sonnet-latest",
                "claude-3-5-haiku-latest",
            ],
            "gemini": [
                "(default) gemini-2.0-flash",
                "gemini-2.0-flash",
                "gemini-1.5-pro",
            ],
        }
        model_pick = st.selectbox(
            "Model override",
            model_choices.get(provider_name, ["(default)"]),
            index=0,
            key=f"model_override_{provider_name}",
            help="Chọn model. Mục (default) = dùng default của provider trong code.",
        )
        selected_model = None if model_pick.startswith("(default)") else model_pick
        max_tool_rounds = st.number_input("Max tool rounds", min_value=1, max_value=8, value=4)
        history_window = st.number_input("History window", min_value=0, max_value=20, value=5)

        artifacts = load_artifacts(version_label)
        artifact = artifacts["artifact"]

        st.markdown("**Artifact**")
        st.code(artifact.artifact_version, language="text")
        st.markdown("**Tools**")
        st.caption(", ".join(artifacts["tool_names"]))

        if st.button("Reset conversation", use_container_width=True):
            for key in [
                "history",
                "display_messages",
                "last_result",
                "transcript",
                "transcript_path",
                "turn_index",
                "pending_prompt",
                "pending_append_user",
            ]:
                if key in {"history", "display_messages"}:
                    st.session_state[key] = []
                elif key == "turn_index":
                    st.session_state[key] = 0
                elif key == "pending_append_user":
                    st.session_state[key] = False
                else:
                    st.session_state[key] = None
            st.rerun()

    init_transcript(
        provider_name,
        selected_model or getattr(make_provider(provider_name), "default_model", None),
        version_label,
        artifact,
    )

    st.markdown(
        f"""
        <div class="topbar">
          <div>
            <p class="brand-title">Research Agent</p>
            <p class="brand-sub">Chat + tool trace · cùng agent loop với eval</p>
          </div>
          <div class="pill">{html.escape(artifact.artifact_version)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_chat, col_tool = st.columns([1.05, 1], gap="large")
    transcript_name = st.session_state.transcript_path.name if st.session_state.transcript_path else "—"
    is_generating = bool(st.session_state.pending_prompt)

    with col_chat:
        st.markdown('<p class="panel-title">Chat</p>', unsafe_allow_html=True)
        components.html(chat_panel_html(st.session_state.display_messages), height=520, scrolling=False)
        if is_generating:
            st.caption("Đang generate câu trả lời…")
        regen = st.button(
            "Regenerate response",
            disabled=not bool(st.session_state.history) or is_generating,
        )
        with st.form("chat_compose", clear_on_submit=True):
            compose_cols = st.columns([5.2, 1])
            with compose_cols[0]:
                user_text = st.text_input(
                    "Message",
                    placeholder="Nhập câu hỏi research…",
                    label_visibility="collapsed",
                    key="compose_input",
                    disabled=is_generating,
                )
            with compose_cols[1]:
                submitted = st.form_submit_button("Gửi", use_container_width=True, disabled=is_generating)

    with col_tool:
        st.markdown('<p class="panel-title">Tool</p>', unsafe_allow_html=True)
        components.html(
            tool_panel_html(st.session_state.last_result, transcript_name),
            height=580,
            scrolling=False,
        )
        if st.session_state.last_result:
            with st.expander("Raw tool JSON", expanded=False):
                st.json({
                    "status": st.session_state.last_result.get("status"),
                    "assistant_text": st.session_state.last_result.get("assistant_text"),
                    "rounds": st.session_state.last_result.get("rounds"),
                    "tool_events": st.session_state.last_result.get("tool_events"),
                })

    # 1) Submit / regenerate: hiện câu hỏi ngay, rồi rerun để generate ở bước 2
    if submitted and user_text and user_text.strip() and not is_generating:
        prompt = user_text.strip()
        st.session_state.display_messages.append({"role": "user", "content": prompt})
        st.session_state.pending_prompt = prompt
        st.session_state.pending_append_user = False
        st.rerun()

    if regen and st.session_state.history and not is_generating:
        last_user = None
        if st.session_state.display_messages and st.session_state.display_messages[-1].get("role") == "assistant":
            st.session_state.display_messages.pop()
        if len(st.session_state.history) >= 2 and st.session_state.history[-1].get("role") == "assistant":
            st.session_state.history.pop()
            last_user = st.session_state.history.pop().get("content")
        if last_user:
            # Câu hỏi vẫn còn trên khung chat; chỉ generate lại câu trả lời
            st.session_state.pending_prompt = last_user
            st.session_state.pending_append_user = False
            st.rerun()

    # 2) Sau khi UI đã render câu hỏi → generate rồi hiện trả lời
    if st.session_state.pending_prompt:
        prompt = st.session_state.pending_prompt
        run_turn(
            pending=prompt,
            artifacts=artifacts,
            provider_name=provider_name,
            selected_model=selected_model,
            max_tool_rounds=int(max_tool_rounds),
            history_window=int(history_window),
            append_user_bubble=bool(st.session_state.pending_append_user),
        )
        st.session_state.pending_prompt = None
        st.session_state.pending_append_user = False
        st.rerun()


if __name__ == "__main__":
    main()
