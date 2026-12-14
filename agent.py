"""
VivaBuddy Fetch.ai Agentverse + ASI:One Agent
Implements AgentChatProtocol so any student can hire VivaBuddy directly on ASI:One.
Powered by Nebius Token Factory open models with live model & response-time telemetry.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)

from engine import (
    get_active_session_for_user,
    init_db,
    start_viva_session,
    submit_viva_answer,
)

load_dotenv()
init_db()

AGENT_SEED = os.getenv("AGENT_SEED", "vivabuddy-merry-shipmas-2026-change-me")
AGENT_PORT = int(os.getenv("AGENT_PORT", "8001"))
PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", "http://localhost:8000").rstrip("/")

agent = Agent(
    name="VivaBuddy",
    seed=AGENT_SEED,
    port=AGENT_PORT,
    mailbox=True,
    publish_agent_details=True,
)

chat_proto = Protocol(spec=chat_protocol_spec)


def _make_chat_reply(text: str, end_session: bool = False) -> ChatMessage:
    content = [TextContent(type="text", text=text)]
    if end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(
        timestamp=datetime.now(timezone.utc),
        msg_id=uuid4(),
        content=content,
    )


def _format_scorecard_markdown(result: dict) -> str:
    card = result["scorecard"]
    scorecard_url = f"{PUBLIC_APP_URL}/scorecard/{result['scorecard_id']}"
    weak = "\n".join(f"- {w}" for w in card.get("weak_topics", [])[:5])
    traps = "\n".join(
        f"{i+1}. **{t.get('question', '')}**\n   - *Ideal answer:* {t.get('model_answer', '')}"
        for i, t in enumerate(card.get("examiner_traps", [])[:5])
    )
    bluff = card.get("biggest_bluff", {})
    bluff_text = (
        f'> "{bluff.get("quote", "None")}" — {bluff.get("why_it_failed", "")}'
        if bluff
        else "No major bluffs caught."
    )

    return (
        f"## VivaBuddy Scorecard: {card.get('topic_title', 'Mock Viva')}\n"
        f"**Readiness Score:** {card.get('readiness_score', 0)}/100 · **{card.get('verdict_badge', 'Evaluated')}**\n\n"
        f"{card.get('summary', '')}\n\n"
        f"### Biggest Bluff Caught\n{bluff_text}\n\n"
        f"### Weak Topics to Fix\n{weak}\n\n"
        f"### 5 Examiner Trap Questions\n{traps}\n\n"
        f"**Shareable Scorecard Link:** {scorecard_url}\n\n"
        f"_Powered by Nebius Token Factory · Model: `{result['model_id']}` · Response time: `{result['latency_sec']}s`_"
    )


@chat_proto.on_message(ChatMessage)
async def handle_chat_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))

    user_text = " ".join(
        item.text for item in msg.content if isinstance(item, TextContent)
    ).strip()

    if not user_text:
        await ctx.send(
            sender,
            _make_chat_reply(
                "Paste your study notes, project README, or a topic (e.g., `Viva me on OS Deadlocks — strict mode`) to begin your 5-question mock viva!"
            ),
        )
        return

    lower = user_text.lower()
    active = get_active_session_for_user(sender)

    try:
        # Allow explicit restart or new viva command
        if lower.startswith("new viva") or lower.startswith("restart") or active is None:
            persona = "strict"
            if "mentor" in lower or "friendly" in lower:
                persona = "mentor"
            elif "interview" in lower:
                persona = "interviewer"

            res = start_viva_session(
                notes=user_text,
                persona=persona,
                user_key=sender,
                channel="asi_one",
                max_turns=5,
            )
            reply = (
                f"**VivaBuddy ({persona.title()} Mode)** — Let's begin! *(Reply `scorecard` anytime to finish early.)*\n\n"
                f"{res['examiner_message']}\n\n"
                f"_Nebius Token Factory · Model: `{res['model_id']}` · `{res['latency_sec']}s`_"
            )
            await ctx.send(sender, _make_chat_reply(reply, end_session=False))
            return

        # Continue active viva or generate scorecard
        force_finish = lower in {"scorecard", "finish", "end", "stop", "done"}
        res = submit_viva_answer(
            session_id=active["session_id"],
            student_answer=user_text,
            force_finish=force_finish,
        )

        if res.get("completed"):
            reply = _format_scorecard_markdown(res)
            await ctx.send(sender, _make_chat_reply(reply, end_session=True))
        else:
            bluff_banner = (
                f"**Bluff Caught:** {res['bluff_reason']}\n\n"
                if res.get("bluff_detected") and res.get("bluff_reason")
                else ""
            )
            reply = (
                f"{bluff_banner}{res['examiner_message']}\n\n"
                f"_Nebius Token Factory · Model: `{res['model_id']}` · `{res['latency_sec']}s`_"
            )
            await ctx.send(sender, _make_chat_reply(reply, end_session=False))

    except Exception as exc:
        ctx.logger.exception("VivaBuddy error: %s", exc)
        await ctx.send(
            sender,
            _make_chat_reply(
                f"VivaBuddy hit a temporary error while evaluating your response: {exc}",
                end_session=False,
            ),
        )


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    print(f"Starting VivaBuddy Agentverse agent at address: {agent.address}")
    agent.run()
