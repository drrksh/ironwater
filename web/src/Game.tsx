import { ReactNode, useEffect, useMemo, useRef, useState } from 'react'
import { Coin, Flask, Icon, IndPath, Marker, Res } from './icons'
import { RiverMap } from './Map'
import { BORROW, BUILD, Book, FLASK, FREEUP, GOODS, GameView, LINK, LogEntry, MARKET, PASS, SALE, SCOUT, SELL, SHIP, SOURCE, STOP, State, UPGRADE, parse } from './model'
import { Picker, usePicker } from './picker'
import { play, sound } from './sound'
import { Lesson, useTutorial } from './tutorial'
import { Analysis } from './Replay'

export type Send = (m: object) => void
const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`

export function Game({ s, book, send, hint, clearHint, explain, tutorial, endTutorial, onReplay }: { s: State; book: Book; send: Send; hint: any; clearHint: () => void; explain: Record<number, { text: string; why: string }>; tutorial: boolean; endTutorial: () => void; onReplay: () => void }) {
  const g = s.game!, me = s.room.you, my = me >= 0 ? g.seats[me] : null, turn = (s.legal?.length ?? 0) > 0
  const p = usePicker(s.legal ?? [], g.phase, s.room.version, code => { play(parse(code).t === LINK ? 'link' : parse(code).t === BUILD ? 'place' : 'card'); send({ type: 'act', code, version: s.room.version }) })
  const [tab, setTab] = useState<'play' | 'players' | 'log'>('play'), [modal, setModal] = useState<null | 'tiles' | 'help' | 'end'>(null), [look, setLook] = useState<number | null>(null), [snd, setSnd] = useState(sound.on)
  const flash = useFlash(s, g), wasTurn = useRef(false), era = useRef(g.era), banner = useBanner(g)
  useEffect(() => { if (turn && !wasTurn.current) { play('turn'); setTab('play') } wasTurn.current = turn; document.title = turn ? 'Your turn, Ironwater' : 'Ironwater' }, [turn])
  useEffect(() => { if (era.current !== g.era) { play('era'); era.current = g.era } if (g.phase === 'over') { play('era'); setModal('end') } }, [g.era, g.phase])
  useEffect(() => { clearHint(); setLook(null) }, [s.room.version])
  const lesson = useTutorial(tutorial, s, book)
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') { p.clear(); setModal(null) } }; addEventListener('keydown', k); return () => removeEventListener('keydown', k) })

  // What can be clicked on the map right now
  const { sites, routes } = useMemo(() => {
    const sites = new Set<number>(), routes = new Set<number>()
    if (turn) for (const x of p.left) {
      if (x.t === LINK && p.sel.a === undefined && (p.sel.t === LINK || g.phase === 'more_link')) routes.add(x.a)
      if (x.t === BUILD && p.sel.t === BUILD && p.sel.b !== undefined && p.sel.a === undefined) sites.add(x.a)
      if ((x.t === SALE || x.t === SHIP) && p.sel.a === undefined) sites.add(x.a)
      if (x.t === SOURCE && x.a < MARKET) sites.add(x.a)
    }
    if (hint) for (const c of hint.actions) { const x = parse(c); if (x.t === LINK) routes.add(x.a); if (x.t === BUILD || x.t === SALE) sites.add(x.a) }
    return { sites, routes }
  }, [p.left, p.sel, hint, turn, g.phase])
  const onSite = (a: number) => p.pick(g.phase === 'main' ? { a } : { a, t: p.left.find(x => x.a === a)?.t })

  return <div className="game">
    <header className="top">
      <Gauge g={g} /><div className="tools">
        {s.seconds != null && <Clock key={`${s.room.version}`} from={s.seconds} />}
        <button onClick={() => setModal('tiles')}>Tiles</button><button onClick={() => setModal('help')}>Rules</button>
        <button aria-pressed={snd} aria-label={snd ? 'Turn sound off' : 'Turn sound on'} onClick={() => setSnd(sound.toggle())}>{snd ? 'Sound on' : 'Sound off'}</button></div>
    </header>
    <main className="board"><RiverMap book={book} g={g} sites={sites} routes={routes} onSite={onSite} onRoute={a => p.pick(g.phase === 'main' ? { t: LINK, a } : { a, t: LINK })} onLook={i => setLook(i === look ? null : i)} flash={flash} />
      {banner && <div className="banner" role="status">{banner}</div>}
      {look !== null && <Look i={look} book={book} g={g} s={s} close={() => setLook(null)} />}
      {lesson && <Lesson l={lesson} stop={endTutorial} />}
    </main>
    <aside className={`side show-${tab}`}>
      <nav className="tabs">{(['play', 'players', 'log'] as const).map(t => <button key={t} aria-selected={tab === t} onClick={() => setTab(t)}>{{ play: turn ? 'Your turn' : 'Play', players: 'Players', log: 'Log' }[t]}</button>)}</nav>
      <section className="players" aria-label="Players">{g.order.map((q, k) => <Seat key={q} q={q} k={k} s={s} g={g} send={send} />)}<Markets book={book} g={g} /></section>
      <section className="act" aria-label="Your move">
        {turn ? <Turn p={p} s={s} g={g} book={book} send={send} hint={hint} clearHint={clearHint} /> : <Waiting s={s} g={g} send={send} openEnd={() => setModal('end')} />}
        {my?.hand && <Hand p={p} g={g} book={book} turn={turn} hand={my.hand} hint={hint} />}
      </section>
      <Log s={s} explain={explain} send={send} />
    </aside>
    {modal === 'tiles' && <Modal title="Building tiles" close={() => setModal(null)}><Tiles book={book} g={g} me={Math.max(0, me)} s={s} /></Modal>}
    {modal === 'help' && <Modal title="Rules" close={() => setModal(null)}><iframe className="rules" src="/rules.html" title="Rules" /></Modal>}
    {modal === 'end' && <Modal title={endTitle(s, g)} close={() => setModal(null)}><End s={s} g={g} send={send} onReplay={onReplay} /></Modal>}
  </div>
}

// ---- the tide gauge doubles as the round counter
function Gauge({ g }: { g: GameView }) {
  return <div className="gauge" aria-label={`${g.era === 'rail' ? 'Rail' : 'River'} era, round ${g.round} of ${g.rounds}`}><strong>{g.era === 'rail' ? 'Rail era' : 'River era'}</strong>
    <ol>{Array.from({ length: g.rounds }, (_, i) => i + 1).map(r => <li key={r} className={`${r < g.round ? 'past' : r === g.round ? 'now' : ''} ${r === g.high_water_round ? 'high' : ''}`} title={r === g.high_water_round ? (g.era === 'rail' ? 'High water: no new rail on low ground' : 'High water: two boat links per action') : `Round ${r}`}>{r}</li>)}</ol>
    {g.high_water && <span className="hw">{g.era === 'rail' ? 'High water. Low ground is flooded.' : 'High water. Lay two boat links per action.'}</span>}</div>
}
function Clock({ from }: { from: number }) { const [t, set] = useState(from); useEffect(() => { const i = setInterval(() => set(x => Math.max(0, x - 1)), 1000); return () => clearInterval(i) }, []); return <span className={t < 15 ? 'clock low' : 'clock'} role="timer">{Math.floor(t / 60)}:{String(t % 60).padStart(2, '0')}</span> }

function Seat({ q, k, s, g, send }: { q: number; k: number; s: State; g: GameView; send: Send }) {
  const v = g.seats[q], r = s.room.seats[q], now = g.current === q
  return <article className={`seat ${now ? 'now' : ''}`} aria-current={now || undefined}>
    <div className="who"><Marker p={q} size={18} /><b>{r.name}{s.room.you === q && r.name !== 'You' ? ' (you)' : ''}</b><small>{r.kind === 'bot' ? s.room.levels[r.level]?.label + ' bot' : r.cover ? 'bot playing for them' : r.online ? '' : 'away'}</small><span className="pts" title="Points so far. In brackets: what this era would add if it ended now.">{v.points}{g.phase !== 'over' && <i>+{v.era_links + v.era_buildings}</i>}</span></div>
    <div className="nums"><span title="Cowries"><Coin /> {v.cash}</span><span title="Income each round">{v.income >= 0 ? '+' : ''}{v.income} a round</span><span title="Cards in hand">{v.cards} cards{v.wild ? ', 1 wild' : ''}</span><span title="Tea flasks"><Flask /> {v.flasks}</span><span title="Spent this round. The lowest spender goes first next round.">spent {v.spent}</span></div>
    {r.kind === 'human' && !r.online && !r.cover && s.room.you >= 0 && s.room.status === 'playing' && <button className="small" onClick={() => send({ type: 'cover', seat: q, on: true })}>Let a bot play for {r.name}</button>}
  </article>
}
function Markets({ book, g }: { book: Book; g: GameView }) {
  return <div className="markets">{['fuel', 'ore'].map((n, r) => { const m = book.raw.economy.market[n], len = m.prices.length, gone = len - g.market[r].units
    return <div key={n}><b><Res r={r} /> {n[0].toUpperCase() + n.slice(1)} market</b><ol aria-label={`${g.market[r].units} left, next costs ${g.market[r].price}`}>{m.prices.map((c: number, i: number) => <li key={i} className={i < gone ? 'gone' : i === gone ? 'next' : ''}>{c}</li>)}<li className={gone === len ? 'next empty' : 'empty'} title="Price when the market is empty">{m.empty}</li></ol></div> })}</div>
}

// ---- choosing a move
const MAIN: [number, string, string][] = [[BUILD, 'Build', 'Nothing you can afford fits your cards'], [LINK, 'Link', 'No open route you can reach and pay for'], [UPGRADE, 'Upgrade', 'No ore you can pay for'], [SELL, 'Sell', 'Nothing to sell: goods need a connected stall and tea'], [BORROW, 'Borrow', 'The bank will not lend now'], [SCOUT, 'Scout', 'You need two cards and no wildcard'], [PASS, 'Pass', '']]
function Turn({ p, s, g, book, send, hint, clearHint }: { p: Picker; s: State; g: GameView; book: Book; send: Send; hint: any; clearHint: () => void }) {
  const { sel } = p, my = g.seats[g.current], main = g.phase === 'main', [asking, setAsking] = useState(false)
  useEffect(() => { setAsking(false) }, [hint, s.room.version])
  const top = (i: number) => { const t = my.tiles[i].findIndex(n => n > 0); return t < 0 ? null : book.inds[i].tiers[t] }
  const foot = <div className="foot">{s.can_undo && <button onClick={() => send({ type: 'undo' })}>Undo</button>}{main && sel.t !== undefined && <button onClick={p.clear}>Back</button>}
    {g.phase !== 'end' && <button disabled={asking} onClick={() => { setAsking(true); send({ type: 'hint' }) }}>{asking ? 'Thinking' : 'Hint'}</button>}</div>
  const hinted = hint && <div className="hint" role="status"><p>{hint.text} {hint.why}</p><button className="go" onClick={() => { runAll(hint.actions, send, s); clearHint() }}>Do this</button><button onClick={clearHint}>Close</button></div>
  let ask: ReactNode, body: ReactNode = null
  if (g.phase === 'end') return <div className="turn"><h2>Turn finished</h2><p>You can still undo. Ending your turn draws new cards.</p><button className="go big" autoFocus onClick={() => send({ type: 'act', code: s.legal![0], version: s.room.version })}>End turn</button>{foot}</div>
  if (main && sel.t === undefined) {
    ask = sel.c !== undefined ? <>What will you do with the {book.card(sel.c)} card?</> : <>{plural(g.actions_left, 'action')} left. Choose one.</>
    body = <div className="kinds">{MAIN.map(([t, n, why]) => <button key={t} disabled={!p.kinds.has(t)} title={p.kinds.has(t) ? '' : why} onClick={() => p.pick({ t })}>{n}</button>)}</div>
  } else if (sel.t === BUILD && p.need === 'b') {
    ask = 'Which industry?'; const ok = p.values('b')
    body = <div className="inds">{book.inds.map((d, i) => { const t = top(i); return <button key={i} disabled={!ok.has(i)} onClick={() => p.pick({ b: i })}><Icon i={i} size={26} /><b>{d.name}</b>{t ? <Cost t={t} /> : <small>none left</small>}</button> })}</div>
  } else if (sel.t === BUILD && p.need === 'a') ask = <>Choose a marked site for the {book.inds[sel.b!].name.toLowerCase()}.</>
  else if (sel.t === LINK && p.need === 'a') ask = main ? 'Choose a marked route.' : <>Lay a second link{g.era === 'rail' ? ` for ${book.raw.economy.links.rail.cost[1]} cowries and 1 fuel` : ''}, or stop.</>
  else if (g.phase === 'more_link') ask = <>Lay a second link{g.era === 'rail' ? ` for ${book.raw.economy.links.rail.cost[1]} cowries and 1 fuel` : ''}, or stop.</>
  else if ((sel.t === UPGRADE && p.need === 'a') || g.phase === 'more_upgrade' || g.phase === 'workshop') {
    ask = g.phase === 'main' ? 'Which tile will you clear away?' : g.phase === 'workshop' ? 'The workshop lets you clear one tile for free.' : 'Clear a second tile, or stop.'; const ok = new Set(p.left.filter(x => x.t === UPGRADE || x.t === FREEUP).map(x => x.a))
    body = <div className="inds">{book.inds.map((d, i) => { const t = top(i); return <button key={i} disabled={!ok.has(i)} onClick={() => p.pick(main ? { a: i } : { t: g.phase === 'workshop' ? FREEUP : UPGRADE, a: i })}><Icon i={i} size={26} /><b>{d.name}</b><small>{t ? `tier ${t.tier}` : 'none left'}</small></button> })}</div>
  } else if (sel.t === BORROW && p.need === 'a') {
    const L = book.raw.economy.loans; ask = 'How much? Your income drops for the rest of the game.'
    body = <div className="kinds">{[...p.values('a')].sort().map(k => <button key={k} onClick={() => p.pick({ a: k })}>{k * L.cash_per_note} cowries, {k * L.income_per_note} income</button>)}</div>
  } else if (sel.t === SCOUT && p.need === 'b') { ask = 'Trade two cards for which wildcard?'; body = <div className="kinds"><button onClick={() => p.pick({ b: 0 })}>Wild town</button><button onClick={() => p.pick({ b: 1 })}>Wild industry</button></div> }
  else if (main && p.need === 'c') ask = sel.t === BUILD ? 'Which card will you use?' : sel.t === SCOUT ? 'Choose the first card to give up.' : 'Choose a card to discard.'
  else if (main && p.need === 'a') ask = 'Choose the second card to give up.'
  else if (g.phase === 'sell') {
    if (sel.a === undefined) ask = g.count ? 'Sell something else, or stop.' : 'Choose a marked building to sell from.'
    else { const b = g.buildings[sel.a]!; ask = p.sel.t === SHIP ? <>How much {book.inds[b.ind].makes} will you ship?</> : 'Which stall?'
      body = <div className="kinds">{p.left.map(x => <button key={x.code} onClick={() => p.pick({ b: x.b })}>{x.t === SHIP ? `Ship ${x.b} for ${shipPay(book, g, b.ind, x.b)}` : `${book.houses[x.b >> 1].name}, pays ${book.raw.demand.stall_pays[g.stalls[x.b >> 1][x.b & 1][1]]}${g.stalls[x.b >> 1][x.b & 1][0] === 3 ? ' (buys anything)' : ''}`}</button>)}</div> }
  } else if (g.phase === 'source') {
    const r = g.need.findIndex(n => n > 0), name = ['fuel', 'ore', 'tea'][r]; ask = <>Where will the {name} come from?{g.need[r] > 1 ? ` ${g.need[r]} needed.` : ''} {p.left.some(x => x.a < MARKET) ? 'Choose a marked building' : 'Choose'} or use a button.</>
    body = <div className="kinds">{p.left.map(x => x.a === MARKET ? <button key="m" onClick={() => p.pick({ a: x.a })}>Market, {g.market[r].price + g.porterage} cowries{g.porterage ? ' with porters' : ''}</button> : x.a === FLASK ? <button key="f" onClick={() => p.pick({ a: x.a })}>Your tea flask</button> :
      <button key={x.a} onClick={() => p.pick({ a: x.a })}><Marker p={g.buildings[x.a]!.owner} size={13} /> {book.towns[book.sites[x.a].town].name}{r === 2 && g.buildings[x.a]!.owner !== g.current ? `, ${book.raw.economy.opponent_tea_fee} cowries` : ''}</button>)}</div>
  }
  const stop = p.acts.find(x => x.t === STOP)
  return <div className="turn"><h2>{ask}</h2>{hinted}{!hint && body}{!hint && stop && sel.a === undefined && <button className="go" onClick={() => send({ type: 'act', code: stop.code, version: s.room.version })}>Stop here</button>}{foot}</div>
}
const Cost = ({ t }: { t: { tier: number; cost: number; fuel: number; ore: number } }) => <small>tier {t.tier}, {t.cost}{t.fuel ? <> <Res r={0} size={12} />{t.fuel}</> : ''}{t.ore ? <> <Res r={1} size={12} />{t.ore}</> : ''}</small>
function shipPay(book: Book, g: GameView, ind: number, n: number) { const r = book.inds[ind].makes === 'fuel' ? 0 : 1, pr = book.raw.economy.market[r ? 'ore' : 'fuel'].prices; let c = 0; for (let k = 1; k <= n; k++) c += pr[pr.length - g.market[r].units - k]; return c }
let queue: number[] = []
/** A hint can be several steps. The server checks each one, so they are sent one after another. */
export function runAll(codes: number[], send: Send, s: State) { queue = codes.slice(1); send({ type: 'act', code: codes[0], version: s.room.version }) }
export function nextQueued(s: State) { if (!queue.length) return null; const c = queue[0]; if (!s.legal?.includes(c)) { queue = []; return null } queue = queue.slice(1); return c }

function Hand({ p, g, book, turn, hand, hint }: { p: Picker; g: GameView; book: Book; turn: boolean; hand: number[]; hint: any }) {
  const main = turn && g.phase === 'main', need = p.need === 'c' || (p.sel.t === SCOUT && p.need === 'a'), field = p.sel.t === SCOUT && p.need === 'a' ? 'a' : 'c'
  const ok = main && need ? p.values(field) : null, h = hint ? parse(hint.actions[0]) : null; let hinted = false, held = false
  return <div className="hand" aria-label="Your hand">{hand.map((c, i) => {
    const kind = c >= 26 ? 'wild' : c >= 20 ? 'ind' : 'town', off = ok ? !ok.has(c) : false, isHint = !!h && !hinted && h.c === c, isSel = !held && p.sel.c === c; if (isHint) hinted = true; if (isSel) held = true
    return <button key={i} className={`card ${kind} ${ok?.has(c) ? 'can' : ''} ${isSel ? 'sel' : ''} ${isHint ? 'hinted' : ''}`} disabled={!main || off} aria-pressed={isSel} onClick={() => need ? p.pick(field === 'a' ? { a: c } : { c }) : isSel ? p.clear() : p.pick({ c, t: undefined, a: undefined, b: undefined })}>
      {kind === 'ind' ? <Icon i={c - 20} size={24} /> : <span className={`dot ${kind === 'town' ? book.towns[c].region : ''}`} />}<span>{book.card(c)}</span></button> })}</div>
}
function Waiting({ s, g, send, openEnd }: { s: State; g: GameView; send: Send; openEnd: () => void }) {
  if (g.phase === 'over') return <div className="turn"><h2>{endTitle(s, g)}</h2><button className="go" onClick={openEnd}>See the results</button></div>
  const q = s.room.seats[g.current], me = s.room.you
  if (me >= 0 && s.room.seats[me].cover) return <div className="turn"><h2>A bot is playing for you.</h2><button className="go" onClick={() => send({ type: 'cover', seat: me, on: false })}>Take my seat back</button></div>
  return <div className="turn wait"><h2><Marker p={g.current} /> {q.name} {s.thinking ? 'is thinking' : 'is playing'}</h2>{me < 0 && <p>You are watching. Hands stay hidden.</p>}{me >= 0 && <button className="small" onClick={() => send({ type: 'cover', seat: me, on: true })}>Step away and let a bot play for me</button>}</div>
}
function Log({ s, explain, send }: { s: State; explain: Record<number, { why: string }>; send: Send }) {
  const box = useRef<HTMLOListElement>(null), log = s.log ?? []; useEffect(() => { box.current?.scrollTo(0, 1e9) }, [log.length])
  return <section className="log" aria-label="What has happened"><ol ref={box}>{log.map((e, i) => e.seat < 0 ? <li key={e.id} className="note">{e.text}</li> : <li key={e.id}>{(!log[i - 1] || log[i - 1].round !== e.round || log[i - 1].era !== e.era) && <h3>{e.era === 'rail' ? 'Rail' : 'River'}, round {e.round}</h3>}
    <Marker p={e.seat} size={12} /> <b>{s.room.seats[e.seat]?.name}</b> {e.text}. {e.bot && !explain[e.id] && <button className="link" onClick={() => send({ type: 'explain', id: e.id })}>Why?</button>}{explain[e.id] && <em>{explain[e.id].why}</em>}</li>)}</ol></section>
}
function Look({ i, book, g, s, close }: { i: number; book: Book; g: GameView; s: State; close: () => void }) {
  const site = book.sites[i], b = g.buildings[i], t = book.towns[site.town], d = b && book.inds[b.ind].tiers[b.tier - 1]
  return <div className="look"><button className="x" onClick={close} aria-label="Close">×</button><h3>{t.name}</h3>
    {b && d ? <p>{s.room.seats[b.owner].name}'s tier {b.tier} {book.inds[b.ind].name.toLowerCase()}. {b.est ? `Established. Scores ${d.points} at the end of the era.` : book.inds[b.ind].makes ? `Holds ${b.stock} ${book.inds[b.ind].makes}. Established when that is used up: then ${d.points} points and +${d.income} income.` : `Not sold yet. Selling needs ${d.tea} tea and brings ${d.points} points and +${d.income} income.`} Link value {d.link_value}.{d.river_only ? ' Removed when the River era ends.' : ''}</p>
      : <p>Empty site for {site.allow.map(k => /^[aeiou]/i.test(book.inds[k].name) ? 'an ' : 'a ' + book.inds[k].name.toLowerCase()).join(' or ')}.</p>}</div>
}
function Tiles({ book, g, me, s }: { book: Book; g: GameView; me: number; s: State }) {
  const [q, setQ] = useState(me)
  return <div className="tiles"><div className="kinds">{g.seats.map((_, i) => <button key={i} aria-pressed={q === i} onClick={() => setQ(i)}><Marker p={i} /> {s.room.seats[i].name}</button>)}</div>
    <table><thead><tr><th>Industry</th><th>Tier</th><th>Left</th><th>Cost</th><th>Fuel</th><th>Ore</th><th>Holds or needs</th><th>Points</th><th>Income</th><th>Link value</th></tr></thead><tbody>
      {book.inds.map((d, i) => d.tiers.map((t, k) => <tr key={`${i}${k}`} className={`${g.seats[q].tiles[i][k] ? '' : 'none'} ${k ? '' : 'first'} ${g.seats[q].tiles[i].findIndex(n => n > 0) === k ? 'nextup' : ''}`}>{k === 0 && <th rowSpan={3} scope="rowgroup"><Icon i={i} /> {d.name}</th>}<td>{t.tier}{t.river_only ? ' (River only)' : ''}</td><td>{g.seats[q].tiles[i][k]} of {t.count}</td><td>{t.cost}</td><td>{t.fuel || ''}</td><td>{t.ore || ''}</td><td>{t.stock ? `holds ${t.stock} ${d.makes}` : `${t.tea} tea to sell ${d.sells}`}</td><td>{t.points}</td><td>+{t.income}</td><td>{t.link_value}</td></tr>))}</tbody></table></div>
}
const endTitle = (s: State, g: GameView) => { const w = g.winners ?? []; return w.length > 1 ? `${w.map(i => s.room.seats[i].name).join(' and ')} share the win` : w.length ? (w[0] === s.room.you ? 'You win' : `${s.room.seats[w[0]].name} wins`) : 'Game over' }
function End({ s, g, send, onReplay }: { s: State; g: GameView; send: Send; onReplay: () => void }) {
  const list = g.seats.map((v, i) => ({ v, i })).sort((a, b) => b.v.points - a.v.points || b.v.income - a.v.income || b.v.cash - a.v.cash)
  return <div className="end"><table><thead><tr><th>Player</th><th>Points</th><th>Income</th><th>Cowries</th></tr></thead><tbody>{list.map(({ v, i }) => <tr key={i}><th><Marker p={i} /> {s.room.seats[i].name}</th><td>{v.points}</td><td>{v.income}</td><td>{v.cash}</td></tr>)}</tbody></table>
    <div className="kinds"><button className="go" onClick={onReplay}>Watch the replay</button><a className="button" href={`/api/rooms/${s.room.code}/replay`} download>Save the replay file</a>{s.room.host && <button onClick={() => send({ type: 'again' })}>Play again</button>}</div>
    <Analysis code={s.room.code} names={s.room.seats.map(x => x.name)} /></div>
}
export function Modal({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null); useEffect(() => { const old = document.activeElement as HTMLElement | null; box.current?.focus(); return () => old?.focus?.() }, [])
  return <div className="veil" onClick={e => e.target === e.currentTarget && close()}><div className="modal" role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={box}><header><h2>{title}</h2><button onClick={close}>Close</button></header>{children}</div></div>
}
// ---- short-lived effects
function useFlash(s: State, g: GameView) {
  const [f, set] = useState<{ sites: number[]; routes: number[] }>({ sites: [], routes: [] }), n = useRef(s.log?.length ?? 0)
  useEffect(() => { const log = s.log ?? [], fresh: LogEntry[] = log.slice(n.current); n.current = log.length; if (!fresh.length) return
    const xs = fresh.flatMap(e => e.actions.map(parse)); set({ sites: xs.filter(x => [BUILD, SALE, SHIP].includes(x.t) || (x.t === SOURCE && x.a < MARKET)).map(x => x.a), routes: xs.filter(x => x.t === LINK).map(x => x.a) })
    if (fresh.some(e => e.bot)) play(xs.some(x => x.t === SALE || x.t === SHIP) ? 'coin' : xs.some(x => x.t === LINK) ? 'link' : xs.some(x => x.t === BUILD) ? 'place' : 'card')
    const t = setTimeout(() => set({ sites: [], routes: [] }), 1600); return () => clearTimeout(t) }, [s.room.version])
  return f
}
function useBanner(g: GameView) {
  const [b, set] = useState<string | null>(null), key = `${g.era}${g.round}`, old = useRef(key), era = useRef(g.era)
  useEffect(() => { if (old.current === key) return; old.current = key; const t = era.current !== g.era ? 'The boats are gone. The Rail era begins.' : g.high_water ? (g.era === 'rail' ? 'High water. No new rail on low ground this round.' : 'High water. Two boat links per action this round.') : null; era.current = g.era
    set(t); if (!t) return; const i = setTimeout(() => set(null), 4500); return () => clearTimeout(i) }, [key]); return b
}
