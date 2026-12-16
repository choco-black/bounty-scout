"""Bounty Scout -- Agentverse Hosted Agent (single file).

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

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

API_BASE = "https://make.fun/api/competitions"
SITE = "https://make.fun"
USER_AGENT = "BountyScout/0.2 (+https://make.fun)"

# Shown with every result set so readers can audit the numbers instead
# of trusting them (v2, from Shipmas reviewer feedback).
SCORING_NOTE = (
    "How scoring works: avg-entry EV = prize pot / (entries + 1) - entry fee; "
    "entries-per-paid-place shows how thin the field is. "
    "Data is live from make.fun's public API, re-fetched on every query -- "
    "not mock or sample data. EV is an estimate for an average entry, "
    "not a guarantee of earnings."
)


@dataclass
class Bounty:
    slug: str
    title: str
    url: str
    pot_usd: float
    paid_places: int
    entries: int
    entry_fee_usd: float
    category: str
    skills: list[str]
    published_at: datetime | None
    deadline: datetime | None

    @property
    def source_url(self) -> str:
        """Canonical make.fun competition page: the evidence link for
        every number shown about this bounty."""
        return self.url

    @property
    def entries_per_paid_place(self) -> float:
        return (self.entries + 1) / max(self.paid_places, 1)

    @property
    def random_rank_ev(self) -> float:
        """Expected prize for an average entry, minus the entry fee."""
        return self.pot_usd / (self.entries + 1) - self.entry_fee_usd

    @property
    def paid_place_odds(self) -> float:
        """Chance an average entry lands in a paid place."""
        return min(self.paid_places / (self.entries + 1), 1.0)

    def hours_left(self, now: datetime) -> float | None:
        if self.deadline is None:
            return None
        return (self.deadline - now).total_seconds() / 3600.0

    @property
    def is_recruiting(self) -> bool:
        """Referral/recruiting bounties: payout depends on people you
        bring, not on an entry you build, so naive EV overstates them."""
        t = self.title.lower()
        return any(k in t for k in (
            "bring the most people", "most people to", "bounties you make",
            "bounties you launch", "referral", "recruit",
        ))

    def score(self, now: datetime) -> float:
        """Ranking score: EV, damped for fields that are still filling.

        A brand-new competition with 3 entries shows a huge naive EV that
        evaporates as the field fills before the deadline. We shrink the
        EV by how much of the entry window has elapsed: early readings
        count for less. Competitions closing within 2 hours are also
        damped -- there is rarely time to build anything real.
        """
        ev = self.random_rank_ev
        if ev <= 0:
            return ev
        window_factor = 1.0
        if self.published_at and self.deadline and self.deadline > self.published_at:
            total = (self.deadline - self.published_at).total_seconds()
            elapsed = (now - self.published_at).total_seconds()
            frac = min(max(elapsed / total, 0.0), 1.0)
            window_factor = 0.35 + 0.65 * frac
        hours = self.hours_left(now)
        rush_factor = 1.0
        if hours is not None and hours < 2.0:
            rush_factor = max(hours, 0.0) / 2.0
        factor = 0.25 if self.is_recruiting else 1.0
        return ev * window_factor * rush_factor * factor


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _to_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize(item: dict) -> Bounty:
    url = item.get("url") or f"/bounty/{item.get('slug', '')}"
    if url.startswith("/"):
        url = SITE + url
    return Bounty(
        slug=item.get("slug") or item.get("id") or "",
        title=(item.get("title") or "Untitled").strip(),
        url=url,
        pot_usd=_to_float(item.get("potUsd"), _to_float(item.get("rewardAmount"))),
        paid_places=int(item.get("paidPlaces") or 0),
        entries=int(item.get("submissionCount") or 0),
        entry_fee_usd=_to_float(item.get("entryFeeUsd")),
        category=item.get("category") or "",
        skills=list(item.get("skills") or []),
        published_at=_parse_dt(item.get("publishedAt")),
        deadline=_parse_dt(item.get("deadline")),
    )


def fetch_page(cursor: str | None = None, limit: int = 50, timeout: float = 20.0) -> dict:
    params = {"status": "open", "limit": str(limit)}
    if cursor:
        params["cursor"] = cursor
    last_exc: Exception | None = None
    for _ in range(3):
        try:
            resp = requests.get(
                API_BASE,
                params=params,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=timeout,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # transient truncation / network hiccup
            last_exc = exc
    raise last_exc  # type: ignore[misc]


def fetch_bounties(max_pages: int = 6, limit: int = 50) -> list[Bounty]:
    """Fetch open competitions. `status=open` also returns competitions
    past their deadline (still grading) and not yet opened, so callers
    must filter with `is_live`."""
    out: list[Bounty] = []
    cursor = None
    for _ in range(max_pages):
        page = fetch_page(cursor=cursor, limit=limit)
        out.extend(normalize(it) for it in page.get("items", []))
        cursor = page.get("next_cursor")
        if not cursor:
            break
    return out


def is_live(b: Bounty, now: datetime) -> bool:
    if b.deadline is None or b.deadline <= now:
        return False
    if b.published_at is not None and b.published_at > now:
        return False
    return b.pot_usd > 0 and b.paid_places > 0


def rank(
    bounties: list[Bounty],
    now: datetime | None = None,
    *,
    free_only: bool = False,
    keyword: str | None = None,
    min_hours_left: float = 0.0,
    max_hours_left: float | None = None,
    top: int = 5,
    include_recruiting: bool = False,
) -> list[Bounty]:
    now = now or datetime.now(timezone.utc)
    picked = []
    for b in bounties:
        if not is_live(b, now):
            continue
        if free_only and b.entry_fee_usd > 0:
            continue
        if b.is_recruiting and not include_recruiting:
            continue
        hours = b.hours_left(now) or 0.0
        if hours < min_hours_left:
            continue
        if max_hours_left is not None and hours > max_hours_left:
            continue
        if keyword:
            hay = " ".join([b.title, b.category, *b.skills]).lower()
            if keyword.lower() not in hay:
                continue
        picked.append(b)
    picked.sort(key=lambda b: b.score(now), reverse=True)
    return picked[:top]


def _fmt_hours(hours: float | None) -> str:
    if hours is None:
        return "deadline unknown"
    if hours < 1:
        return f"{int(hours * 60)}m left"
    if hours < 48:
        return f"{hours:.1f}h left"
    return f"{hours / 24:.1f}d left"


def format_report(
    bounties: list[Bounty],
    now: datetime | None = None,
    heading: str | None = None,
    fetched_at: datetime | None = None,
) -> str:
    now = now or datetime.now(timezone.utc)
    fetched_at = fetched_at or now
    stamp = fetched_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if not bounties:
        return (
            "No live bounties match that right now. Try dropping the filter, "
            "or ask for the best free ones closing this week.\n"
            f"Data: live from make.fun public API, fetched {stamp}."
        )
    lines = [heading or "Best live bounties by expected value right now:"]
    for i, b in enumerate(bounties, 1):
        fee = "free" if b.entry_fee_usd == 0 else f"${b.entry_fee_usd:.2f} entry"
        tag = " [recruiting: payout depends on who you bring]" if b.is_recruiting else ""
        per_place = "<1" if b.entries_per_paid_place < 1 else f"{b.entries_per_paid_place:.0f}"
        lines.append(
            f"{i}. {b.title}{tag}\n"
            f"   ${b.pot_usd:,.2f} pot · {b.paid_places} paid places · "
            f"{b.entries:,} entries ({per_place}/paid place) · {fee} · "
            f"{_fmt_hours(b.hours_left(now))}\n"
            f"   avg-entry EV ${b.random_rank_ev:+.3f} · paid-place odds "
            f"{b.paid_place_odds:.1%} if average\n"
            f"   source: {b.source_url}"
        )
    lines.append(f"Data: live from make.fun public API, fetched {stamp} (last updated).")
    lines.append(SCORING_NOTE)
    lines.append(
        "A strong entry beats the average; a rushed one doesn't. "
        "Ask for 'free only', a topic like 'game', or 'closing soon' to narrow it."
    )
    return "\n".join(lines)


def parse_query(text: str) -> dict:
    """Map a chat message to rank() filters. Deterministic on purpose:
    the agent's value is the live tool call, not LLM guesswork."""
    t = text.lower()
    opts: dict = {"free_only": False, "keyword": None, "top": 5, "include_recruiting": False}
    if any(w in t for w in ("free", "no fee", "no entry fee", "免费")):
        opts["free_only"] = True
    if any(w in t for w in ("recruiting", "referral", "拉人", "推广")):
        opts["include_recruiting"] = True
    if any(w in t for w in ("closing soon", "ending soon", "today", "tonight", "快截止", "今天")):
        opts["max_hours_left"] = 24.0
    if any(w in t for w in ("this week", "week", "本周", "这周")):
        opts["max_hours_left"] = 24.0 * 7
    if any(w in t for w in ("plenty of time", "long deadline", "时间宽裕")):
        opts["min_hours_left"] = 48.0
    for kw in ("game", "trading", "image", "video", "writing", "data", "bot", "agent", "meme", "music"):
        if kw in t:
            opts["keyword"] = kw
            break
    for token in t.replace(",", " ").split():
        if token.isdigit() and 1 <= int(token) <= 20:
            opts["top"] = int(token)
            break
    return opts


def answer(text: str, bounties: list[Bounty] | None = None) -> str:
    """One chat turn: fetch (unless injected), rank, format."""
    opts = parse_query(text)
    fetched_at = datetime.now(timezone.utc)
    data = bounties if bounties is not None else fetch_bounties()
    now = datetime.now(timezone.utc)
    picked = rank(data, now, **opts)
    if not picked:
        # Filters can over-narrow ("today" + a topic word). Relax them
        # rather than answering with nothing.
        relaxed = dict(opts, keyword=None)
        relaxed.pop("max_hours_left", None)
        relaxed.pop("min_hours_left", None)
        picked = rank(data, now, **relaxed)
        opts = relaxed
    label = []
    if opts["free_only"]:
        label.append("free")
    if opts["keyword"]:
        label.append(opts["keyword"])
    heading = "Best live " + (" ".join(label) + " " if label else "") + "bounties by expected value:"
    return format_report(picked, now, heading=heading, fetched_at=fetched_at)



# --- Agent layer -----------------------------------------------------------

agent = Agent()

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
        # answer does blocking HTTP; keep the agent loop responsive.
        reply = await asyncio.to_thread(answer, text or "best bounties")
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
