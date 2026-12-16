import asyncio, uuid
from datetime import datetime, timezone
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatMessage, TextContent, chat_protocol_spec

TARGET = "agent1qdgeglv58zkfjew7lupqk4zsrctvtadhkznmuv4npaycwdjlj8hg2ryrn2w"
agent = Agent(name="probe", seed="bounty-scout-probe-seed-1216", mailbox=False)
proto = Protocol(spec=chat_protocol_spec)
done = asyncio.Event()

@proto.on_message(ChatMessage)
async def on_reply(ctx: Context, sender: str, msg: ChatMessage):
    for item in msg.content:
        if isinstance(item, TextContent):
            print("REPLY:", item.text[:1500])
    done.set()

agent.include(proto)

@agent.on_event("startup")
async def ask(ctx: Context):
    msg = ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid.uuid4(),
                      content=[TextContent(type="text", text="top 3 free bounties closing soon")])
    await ctx.send(TARGET, msg)
    try:
        await asyncio.wait_for(done.wait(), timeout=45)
    except asyncio.TimeoutError:
        print("NO REPLY in 45s")
    raise SystemExit(0)

agent.run()
