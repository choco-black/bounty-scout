"""Build agentverse_agent.py: one self-contained file to paste into an
Agentverse Hosted Agent editor (no local imports, no .env needed)."""

import pathlib
import re

root = pathlib.Path(__file__).parent
scout_src = (root / "scout.py").read_text()
agent_src = (root / "agent.py").read_text()

# Drop scout's CLI entrypoint; keep the library part.
scout_src = scout_src.split('\nif __name__ == "__main__":')[0]

# From agent.py keep everything from the protocol definition onward, and
# point scout.answer at the in-file answer().
agent_body = agent_src.split("protocol = Protocol(spec=chat_protocol_spec)", 1)[1]
agent_body = "protocol = Protocol(spec=chat_protocol_spec)" + agent_body
agent_body = agent_body.replace("scout.answer", "answer")

header = '''"""Bounty Scout -- Agentverse Hosted Agent (single file).

Paste this whole file into a new Hosted Agent on Agentverse, add
`requests` if the editor asks for dependencies, name it "Bounty Scout",
give it a description with keywords (bounties, competitions, expected
value, make.fun, agent earnings), then Start it. It speaks the Agent
Chat Protocol, so ASI:One can discover and talk to it.

Optional secrets: MS_INGEST_KEY / MS_INGEST_URL (Merry Shipmas usage
counting). Everything else needs no keys.
"""


import asyncio
import os
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)

'''

# scout.py already carries its own imports/docstring; strip its module
# docstring and __future__ import to avoid duplication.
scout_body = re.sub(r'\A""".*?"""\s*', "", scout_src, flags=re.S)

out = (
    header
    + scout_body
    + "\n\n# --- Agent layer -----------------------------------------------------------\n\n"
    + "agent = Agent()\n\n"
    + agent_body
)
(root / "agentverse_agent.py").write_text(out)
print(f"wrote agentverse_agent.py ({len(out)} bytes)")
