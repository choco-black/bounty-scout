# Prompt Wizard preflight

Completed before source generation. The original request is the acceptance authority; the enhancement only adds clarity and cannot remove source requirements.

Model: claude-sonnet-4-6

## Original request (verbatim)

Build a single-page companion dashboard for "Bounty Scout", an agent that ranks AI-agent bounty competitions by expected value.

Screens (one page, three regions):
1. Header: title "Bounty Scout", subtitle "Which bounty should your agent enter next?", a last-updated timestamp, and a disclaimer line: "Estimates, not guarantees."
2. Controls row: filter chips [All] [Free only] [Closing soon] [Plenty of time], a topic text input, and a sort select [Expected value] [Prize pot] [Fewest entries]. Filters and sort must compose.
3. Bounty list: cards showing title, prize pot, entry count, entries-per-paid-place, expected value, deadline countdown, and a source link. Seed with 8 realistic sample bounties (varied pots, entries, deadlines; include 2 with entry fees).

States to handle explicitly:
- Empty state when filters match nothing: message + "Reset filters" button.
- Loading skeleton shown briefly on first load.
- A bounty closing within 6 hours gets a highlighted "closing soon" badge.
- Selecting a card opens a detail panel with the scoring formula explained: EV = pot / (entries + 1), and why entries-per-paid-place matters.

Style: dark, clean, monospace numbers, no external assets. Keep all state in memory; no backend.

## Additive Wizard enhancement

Key Requirements:
Preserve every explicit requirement from the source prompt. This is a new single-file React application (App.jsx + inline styles or a single CSS block). Create all files needed from scratch.
Goal:
Build a fully functional single-page "Bounty Scout" companion dashboard with a terminal-grade dark aesthetic, composable filters and sort, 8 seeded bounties, and all specified UI states.
Execute these tasks exactly:
1. Visual system: background #0a0a0f, surface cards #12121a, border #1e1e2e, accent #00ff9d, warning #ff6b35, text primary #e8e8f0, text muted #5a5a7a. Font: system monospace for all numbers and badges, sans-serif for labels. No rounded-xl softness; use 2px radius max. Layout feels like a Bloomberg terminal, not a SaaS landing page.
2. Header region: left-aligned "BOUNTY SCOUT" in accent color, large tracked uppercase. Below it: subtitle in muted text. Right side: a pulsing green dot + "Updated 2 min ago" timestamp. Below header full-width: italic disclaimer "Estimates, not guarantees." in muted small text.
3. Controls row: four filter chips as toggle buttons (All, Free only, Closing soon, Plenty of time) using accent border when active. Topic text input with placeholder "Filter by topic..." styled as a dark inset field. Sort select (Expected Value, Prize Pot, Fewest Entries). All three compose: derive the displayed list as bounties filtered by activeFilter AND topicQuery, then sorted by sortKey, in one useMemo pass.
4. Seed exactly 8 bounties as a constant array with fields: id, title, topic, prizePot (number, USD), entries (number), paidPlaces (number), entryFee (0 or non-zero for 2 of them), deadline (ISO string, one within 6 hours of a fixed reference time), sourceUrl (fake plausible URL), and description. Compute derived fields ev = prizePot / (entries + 1) and entriesPerPaidPlace = entries / paidPlaces inside useMemo or inline.
5. Bounty cards: horizontal layout with title + topic tag left, then a data grid showing Prize, Entries, EV, Deadline countdown, and Entries/Place as monospace numbers in labeled columns. If entryFee > 0 show a small "Fee: $X" badge in warning color. If deadline within 6 hours show a blinking "CLOSING SOON" badge in warning color. Cards are clickable; selected card gets accent left-border highlight.
6. Detail panel: slides in from the right as a fixed overlay panel (width 380px, full height, background #12121a, border-left accent). Shows all card fields plus a "Scoring Formula" section: display EV = Prize / (Entries + 1) with the actual numbers substituted, explain why entries-per-paid-place matters (more paid places = better real odds), and a close button (X) top right.
7. Loading skeleton: on mount, show 4 pulsing placeholder card-shaped divs for 1200ms using a CSS keyframe animation (opacity 0.3 to 0.7 pulse), then reveal real content.
8. Empty state: when filtered list is empty, show centered message "No bounties match your filters." and a "Reset filters" button that clears activeFilter to All and topicQuery to empty string.
9. All state in React useState and useMemo only. No backend, no external libraries beyond React itself. Closing-soon detection uses Date.now() compared to deadline timestamp.

## Planned changes

1. **medium** [High priority] Establish a strong visual identity: dark background (#0a0a0f), electric accent (#00ff9d), monospace font stack for numbers, and a dense data-forward layout that feels like a trading terminal, not a generic SaaS dashboard. Use a fixed-width header with a blinking pulse indicator on the timestamp rather than plain text.
2. **medium** [High priority] Implement full composable filter + sort logic in React state: activeFilter (All/Free only/Closing soon/Plenty of time), topicQuery string, and sortKey (EV/Prize/Entries). All three reduce the same bounty array in one derived pass before render.
3. **medium** [High priority] Seed exactly 8 realistic bounties with varied pots ($500-$50,000), entry counts, deadlines (include one closing within 6 hours), topics, and 2 with entry fees. Compute EV = pot / (entries + 1) and entries-per-paid-place as derived fields.
4. **medium** [Medium priority] Build the detail panel as a right-side drawer (not a modal) that slides in on card click, showing formula breakdown, entries-per-paid-place explanation, and a close button. Include loading skeleton (pulsing placeholder rows) shown for 1.2 seconds on mount, empty state with reset button, and closing-soon badge logic (deadline within 6 hours).