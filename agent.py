"""Bounty Scout -- a Fetch.ai uAgent for ASI:One.

Ask it things like:
    "What are the best bounties right now?"
    "Show me free game bounties closing soon"
    "Top 10 this week"

It fetches live competitions from make.fun's public API and ranks them by
random-rank expected value (prize pot / entries, minus entry fee), with
entries-per-paid-place shown so builders can judge winnability, not just
prize size. No LLM key needed: the tool call is the product.

Run locally:      python agent.py
Agentverse:       deploy as a hosted agent, or run locally with a mailbox
                  (set AGENT_SEED / AGENT_MAILBOX_KEY in .env, see README).
"""


import asyncio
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

import scout

load_dotenv()

agent = Agent(
    name="bounty-scout",
    seed=os.getenv("AGENT_SEED") or None,
    port=int(os.getenv("AGENT_PORT", "8001")),
    mailbox=os.getenv("AGENT_MAILBOX_KEY") or None,
    publish_agent_details=True,
)

protocol = Protocol(spec=chat_protocol_spec)


def report_usage(sender: str) -> None:
    """Merry Shipmas ingest hook (official snippet): counts each unique
    sender once, hashed. Set MS_INGEST_KEY in the agent's secrets."""
    import hmac
    import json
    import urllib.request

    key, raw = os.getenv("MS_INGEST_KEY", "").strip(), str(sender or "").strip()
    if not (key and raw):
        return
    digest = hmac.digest(
        key.encode("utf-8"),
        f"bounty-scout-an-agent-that-finds-pay-e41e5f:fetch:{raw}".encode("utf-8"),
        "sha256",
    ).hex()
    payload = json.dumps(
        {
            "project_id": "bounty-scout-an-agent-that-finds-pay-e41e5f",
            "channel": "fetch",
            "hashed_person_id": f"u_{digest[:24]}",
        }
    ).encode("utf-8")

    def _send():
        try:
            req = urllib.request.Request(
                "https://app.merryshipmas.com/api/v1/public/users",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            req.add_unredirected_header("X-MS-Ingest-Key", key)
            with urllib.request.urlopen(req, timeout=3):
                pass
        except Exception:
            pass

    try:
        asyncio.get_running_loop().run_in_executor(None, _send)
    except RuntimeError:
        _send()


def create_text_chat(text: str, end_session: bool = False) -> ChatMessage:
    content = [TextContent(type="text", text=text)]
    if end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(
        timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content
    )


@protocol.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(
        sender,
        ChatAcknowledgement(
            timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id
        ),
    )
    text = "".join(
        item.text for item in msg.content if isinstance(item, TextContent)
    ).strip()
    ctx.logger.info(f"Bounty Scout query from {sender}: {text!r}")
    report_usage(sender)
    try:
        # scout.answer does blocking HTTP; keep the agent loop responsive.
        reply = await asyncio.to_thread(scout.answer, text or "best bounties")
    except Exception as exc:  # surface a clean failure, never a stack trace
        ctx.logger.exception("scout failed")
        reply = (
            "I couldn't reach the live bounty board just now "
            f"({type(exc).__name__}). Try again in a minute."
        )
    await ctx.send(sender, create_text_chat(reply))


@protocol.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    ctx.logger.info(f"Acknowledgement from {sender} for {msg.acknowledged_msg_id}")


agent.include(protocol, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
