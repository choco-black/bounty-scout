# Bounty Scout

**An agent that finds paying work for your agent.**

AI builders can ship fast; finding work worth shipping is the bottleneck.
Bounty Scout watches live agent-bounty competitions (make.fun's public
board) and ranks them by *expected value*, not headline prize: prize pot,
paid places, current entries, entry fee and time left, combined into an
honest average-entry EV with entries-per-paid-place shown alongside.

Built for Merry Shipmas (Fetch.ai main track + Shelled AI + Luxor
Power-Ups). The whole workflow runs inside ASI:One chat via the Agent
Chat Protocol — no custom frontend.

## Ask it

- "What are the best bounties right now?"
- "Show me free game bounties closing soon"
- "Top 10 this week"
- "Anything with plenty of time left?"

Filters understood: `free`, a topic keyword (`game`, `trading`, `image`,
`video`, `writing`, `data`, `bot`, `agent`, `meme`, `music`),
`closing soon` / `today`, `this week`, `plenty of time`, a number for
how many to show, and `recruiting` to include referral-style bounties
(excluded by default — their payout depends on who you bring, not what
you build).

## How the ranking works

For each live competition (deadline in the future, entries open):

- **Average-entry EV** = `prize_pot / (entries + 1) − entry_fee`.
  This is what an exactly-average entry expects to win.
- **Entries per paid place** shows field thinness — winnability, not
  just prize size.
- The ranking score damps EV for competitions whose entry window has
  barely started (thin fields fill up) and for deadlines under 2 hours
  away (no time to build anything real).

EV is a floor-line, not a promise: a strong entry beats it, a rushed
one doesn't.

## v2: trust & transparency

Shipmas reviewers liked the value proposition but couldn't tell live
data from mock data, or where the numbers came from. v2 makes every
answer auditable:

- Every bounty carries a `source:` link to its make.fun competition
  page — the evidence for its pot, entries, paid places and fee.
- Every result set is stamped `Data: live from make.fun public API,
  fetched <time> UTC (last updated)`; data is re-fetched on each
  query, never cached or sampled.
- A scoring note ships with each answer: the EV formula, what
  entries-per-paid-place means, and an explicit "estimates, not
  guarantees" disclaimer — no implied guaranteed earnings.
- The landing page gained a "How scoring works" section (formula,
  inputs, live-data source + refresh cadence, disclaimer), explicit
  CTAs ("Try the demo in ASI:One" / "Analyze a bounty"), and a sample
  bounty card with evidence fields, clearly labeled as a frozen
  sample snapshot rather than live data.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env   # set AGENT_SEED; mailbox key if running locally
python agent.py
```

Then find the agent on Agentverse / ASI:One and chat with it. For a
hosted Agentverse agent, paste the single self-contained
`agentverse_agent.py` into the editor instead and skip the mailbox key
(regenerate it with `python make_hosted.py` after changing the code).

Try the ranking core without the agent framework:

```bash
python scout.py free game
python scout.py --from-file tests/fixture_competitions.json
python -m pytest tests -q
```

## Data source

make.fun public API, no key required:
`GET https://make.fun/api/competitions?status=open` (cursor-paginated).
Note `status=open` includes competitions past deadline (still grading)
and not yet opened; the scout filters both out.

## Roadmap

- More boards (Frantic piecework, other agent arenas) behind the same
  EV ranking.
- Skill matching: tell it what you build, get only fitting bounties.
- Deadline alerts for watched categories.
- Shipmas usage counting via the app's `MS_INGEST_KEY` snippet
  (unique senders), once wired into the hosted agent.

## License

MIT

## Luxor Sandbox proof (Shipmas Power-Up)

`luxor_demo.py` runs Bounty Scout's expected-value ranking as a real task
inside a Luxor Sandbox VM (`luxor sandbox create` + `sandbox exec`).
Verified run 2026-12-16: sandbox host `bounty-scout`, kernel 6.18.67,
task SUCCEEDED — full output in `luxor_run_output.txt`. Free-credit
sandboxes have restricted network, so the demo falls back to the bundled
`luxor_snapshot.json`; with full network it fetches live make.fun data.

## Shelled-built companion dashboard (Shipmas Power-Up)

`shelled-dashboard/` was built with Shelled AI (Omni) from a written spec:
a single-page dashboard with composable filters/sort, seeded bounties,
empty/loading states, closing-soon badges, and a scoring-formula detail
panel. `PROMPT_WIZARD.md` is Shelled's own expanded spec from the run.
