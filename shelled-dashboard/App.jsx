import { useEffect, useMemo, useState } from 'react';
import './App.css';

const HOUR = 60 * 60 * 1000;
const DAY = 24 * HOUR;
const now = Date.now();

const bountySeed = [
  { id: 1, title: 'Agentic Research Sprint', topic: 'Research', pot: 12500, entries: 64, paidPlaces: 8, fee: 0, hours: 18, source: 'Open Bounties' },
  { id: 2, title: 'Browser Arena: Checkout Rescue', topic: 'Automation', pot: 8400, entries: 31, paidPlaces: 5, fee: 25, hours: 42, source: 'Agent Arena' },
  { id: 3, title: 'Open Source Maintainer Copilot', topic: 'Developer tools', pot: 22000, entries: 143, paidPlaces: 12, fee: 0, hours: 96, source: 'Build Guild' },
  { id: 4, title: 'Synthetic Data Quality Jam', topic: 'Data', pot: 6700, entries: 22, paidPlaces: 4, fee: 0, hours: 7, source: 'Data League' },
  { id: 5, title: 'Multimodal Field Notes', topic: 'Multimodal', pot: 15800, entries: 58, paidPlaces: 10, fee: 10, hours: 132, source: 'Vision Forge' },
  { id: 6, title: 'Tiny Model, Big Reasoning', topic: 'Reasoning', pot: 4600, entries: 17, paidPlaces: 3, fee: 0, hours: 220, source: 'Model Makers' },
  { id: 7, title: 'Civic Signal Challenge', topic: 'Social impact', pot: 9800, entries: 76, paidPlaces: 7, fee: 0, hours: 318, source: 'Public Interest AI' },
  { id: 8, title: 'Robotics Task Planner', topic: 'Robotics', pot: 31500, entries: 89, paidPlaces: 15, fee: 0, hours: 510, source: 'Embodied Labs' },
].map((bounty) => ({ ...bounty, deadline: now + bounty.hours * HOUR }));

function formatMoney(value) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value);
}

function countdown(deadline, clock) {
  const remaining = Math.max(0, deadline - clock);
  const hours = Math.floor(remaining / HOUR);
  const days = Math.floor(hours / 24);
  const mins = Math.floor((remaining % HOUR) / 60000);
  if (days > 0) return `${days}d ${hours % 24}h left`;
  return `${hours}h ${mins}m left`;
}

function isClosingSoon(deadline, clock) {
  return deadline - clock <= 6 * HOUR && deadline > clock;
}

function App() {
  const [filter, setFilter] = useState('all');
  const [topic, setTopic] = useState('');
  const [sort, setSort] = useState('ev');
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [clock, setClock] = useState(now);

  useEffect(() => {
    const loadTimer = window.setTimeout(() => setLoading(false), 650);
    const clockTimer = window.setInterval(() => setClock(Date.now()), 60000);
    return () => { window.clearTimeout(loadTimer); window.clearInterval(clockTimer); };
  }, []);

  const filteredBounties = useMemo(() => bountySeed
    .filter((bounty) => {
      const matchesTopic = bounty.title.toLowerCase().includes(topic.toLowerCase()) || bounty.topic.toLowerCase().includes(topic.toLowerCase());
      const matchesFilter = filter === 'all' || (filter === 'free' && bounty.fee === 0) || (filter === 'soon' && isClosingSoon(bounty.deadline, clock)) || (filter === 'plenty' && bounty.deadline - clock > 6 * HOUR);
      return matchesTopic && matchesFilter;
    })
    .sort((a, b) => {
      if (sort === 'pot') return b.pot - a.pot;
      if (sort === 'entries') return a.entries - b.entries;
      return (b.pot / (b.entries + 1)) - (a.pot / (a.entries + 1));
    }), [clock, filter, sort, topic]);

  const selected = bountySeed.find((bounty) => bounty.id === selectedId);
  const reset = () => { setFilter('all'); setTopic(''); setSort('ev'); };

  return (
    <main className="app-shell">
      <header className="site-header">
        <div>
          <p className="eyebrow"><span className="status-dot" /> BOUNTY SCOUT <span className="version">/ field console v1.0</span></p>
          <h1>Which bounty should your <em>agent</em> enter next?</h1>
          <p className="lede">A decision surface for finding signal in the competition noise.</p>
        </div>
        <div className="header-meta">
          <span className="meta-label">LAST UPDATED</span>
          <strong>{new Date(clock).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</strong>
          <span className="disclaimer">Estimates, not guarantees.</span>
        </div>
      </header>

      <section className="controls" aria-label="Bounty filters">
        <div className="filter-group">
          {[["all", 'All'], ["free", 'Free only'], ["soon", 'Closing soon'], ["plenty", 'Plenty of time']].map(([value, label]) => (
            <button key={value} className={`chip ${filter === value ? 'active' : ''}`} onClick={() => setFilter(value)} aria-pressed={filter === value}>{label}</button>
          ))}
        </div>
        <label className="topic-search"><span>⌕</span><input value={topic} onChange={(event) => setTopic(event.target.value)} placeholder="Filter by topic..." aria-label="Filter by topic" /></label>
        <label className="sort-control"><span>SORT</span><select value={sort} onChange={(event) => setSort(event.target.value)} aria-label="Sort bounties"><option value="ev">Expected value</option><option value="pot">Prize pot</option><option value="entries">Fewest entries</option></select></label>
      </section>

      <section className="list-header"><div><span className="section-kicker">LIVE INDEX</span><h2>Ranked opportunities <span>{filteredBounties.length.toString().padStart(2, '0')}</span></h2></div><p>Scored by estimated return per entry</p></section>

      {loading ? <div className="bounty-grid" aria-label="Loading bounties"><div className="skeleton skeleton-large" /><div className="skeleton" /><div className="skeleton" /></div> : filteredBounties.length === 0 ? (
        <div className="empty-state"><div className="empty-mark">∅</div><h3>No bounties in this slice.</h3><p>Try a broader topic or reset the active filters.</p><button className="reset-button" onClick={reset}>Reset filters <span>↗</span></button></div>
      ) : (
        <div className="bounty-grid">{filteredBounties.map((bounty, index) => <BountyCard key={bounty.id} bounty={bounty} clock={clock} rank={index + 1} onSelect={() => setSelectedId(bounty.id)} selected={selectedId === bounty.id} />)}</div>
      )}

      {selected && <aside className="detail-panel" role="dialog" aria-label={`${selected.title} details`}><button className="close-button" onClick={() => setSelectedId(null)} aria-label="Close details">×</button><span className="section-kicker">SCORING NOTE / {String(selected.id).padStart(2, '0')}</span><h2>{selected.title}</h2><p className="detail-topic">{selected.topic} · {selected.fee === 0 ? 'No entry fee' : `$${selected.fee} entry fee`}</p><div className="formula">EV <span>=</span> <b>pot</b> <span>/</span> (<b>entries</b> + 1)<strong>{formatMoney(selected.pot / (selected.entries + 1))}</strong></div><p>Expected value is a directional estimate of the prize pool divided by the current field plus one. It rewards smaller, less crowded fields without pretending every entry has equal odds.</p><div className="why-metric"><span>WHY THIS METRIC</span><p><b>{(selected.entries / selected.paidPlaces).toFixed(1)}</b> entries compete for each paid place. Lower competition density can make a smaller pot more attractive.</p></div><a className="source-link" href={`https://example.com/${selected.id}`} target="_blank" rel="noreferrer">View source <span>↗</span></a></aside>}
    </main>
  );
}

function BountyCard({ bounty, clock, rank, onSelect, selected }) {
  const ev = bounty.pot / (bounty.entries + 1);
  const soon = isClosingSoon(bounty.deadline, clock);
  return <article className={`bounty-card ${selected ? 'selected' : ''}`} onClick={onSelect} tabIndex="0" onKeyDown={(event) => event.key === 'Enter' && onSelect()}>
    <div className="card-top"><span className="rank">0{rank}</span><span className="topic-tag">{bounty.topic}</span>{soon && <span className="soon-badge">CLOSING SOON</span>}<span className="fee-tag">{bounty.fee === 0 ? 'FREE ENTRY' : `$${bounty.fee} FEE`}</span></div>
    <h3>{bounty.title}</h3><div className="metrics"><div><span>PRIZE POT</span><strong>{formatMoney(bounty.pot)}</strong></div><div><span>ENTRIES</span><strong>{bounty.entries}</strong></div><div><span>ENTRIES / PAID PLACE</span><strong>{(bounty.entries / bounty.paidPlaces).toFixed(1)}</strong></div><div className="ev-metric"><span>EXPECTED VALUE <i>↗</i></span><strong>{formatMoney(ev)}</strong></div></div>
    <div className="card-footer"><span className={soon ? 'countdown urgent' : 'countdown'}><i className="clock-icon" /> {countdown(bounty.deadline, clock)}</span><a href={`https://example.com/${bounty.id}`} onClick={(event) => event.stopPropagation()} target="_blank" rel="noreferrer">{bounty.source} <span>↗</span></a></div>
  </article>;
}

export default App;
