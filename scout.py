"""Bounty Scout core: rank live agent-bounty competitions by expected value.

Data source: make.fun's public competitions API (no key required).
    GET https://make.fun/api/competitions?status=open&limit=50&cursor=...

Honest-economics note: the headline number is a *random-rank* expected
value -- if your entry were exactly as likely as any other to land in a
paid place, EV = prize_pot / (entries + 1) - entry_fee. Skill moves you
above or below that line; the scout's job is to show where the line is
highest and where the field is thinnest (entries per paid place), not to
promise winnings.
"""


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


if __name__ == "__main__":
    import argparse
    import pathlib

    ap = argparse.ArgumentParser(description="Rank live make.fun bounties by expected value.")
    ap.add_argument("query", nargs="*", help="e.g. free game closing soon")
    ap.add_argument("--from-file", help="read a saved API page JSON instead of fetching")
    args = ap.parse_args()
    data = None
    if args.from_file:
        page = json.loads(pathlib.Path(args.from_file).read_text())
        data = [normalize(it) for it in page.get("items", [])]
    print(answer(" ".join(args.query), data))
