import { useEffect, useMemo, useState } from 'react'
import { Coin, Marker } from './icons'
import { RiverMap } from './Map'
import { Book, BUILD, GameView, LINK, parse } from './model'
interface Frames { names: string[]; frames: { game: GameView; text: string; actions?: number[] }[] }
export function Replay({ book, code, file, close }: { book: Book; code?: string; file?: unknown; close: () => void }) {
  const [r, set] = useState<Frames | null>(null), [i, go] = useState(0), [run, setRun] = useState(false), [err, setErr] = useState('')
  useEffect(() => { (code ? fetch(`/api/rooms/${code}/frames`) : fetch('/api/replay', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(file) })).then(async x => x.ok ? set(await x.json()) : setErr((await x.json()).detail)).catch(() => setErr('The replay could not be loaded. Check your connection and try again.')) }, [])
  useEffect(() => { if (!run || !r) return; const t = setInterval(() => go(x => { if (x >= r.frames.length - 1) { setRun(false); return x } return x + 1 }), 900); return () => clearInterval(t) }, [run, r])
  const f = r?.frames[i], flash = useMemo(() => { const xs = (f?.actions ?? []).map(parse); return { sites: xs.filter(x => x.t === BUILD).map(x => x.a), routes: xs.filter(x => x.t === LINK).map(x => x.a) } }, [f])
  if (err || !r || !f) return <div className="home"><p>{err || 'Loading the replay'}</p><button onClick={close}>Close</button></div>
  return <div className="replay"><header><b>{f.game.era === 'rail' ? 'Rail' : 'River'} era, round {f.game.round}</b><p>{f.text}</p><button onClick={close}>Close</button></header>
    <RiverMap book={book} g={f.game} flash={flash} />
    <footer><div className="scores">{f.game.seats.map((v, k) => <span key={k}><Marker p={k} size={13} /> {r.names[k]} <b>{v.points}</b> <Coin size={12} />{v.cash} ({v.income >= 0 ? '+' : ''}{v.income})</span>)}</div>
      <div className="bar"><button onClick={() => go(Math.max(0, i - 1))} aria-label="Back one move">Back</button><button className="go" onClick={() => setRun(!run)}>{run ? 'Pause' : 'Play'}</button><button onClick={() => go(Math.min(r.frames.length - 1, i + 1))} aria-label="Forward one move">Next</button><input type="range" min={0} max={r.frames.length - 1} value={i} onChange={e => go(+e.target.value)} aria-label="Move number" /><span>{i} of {r.frames.length - 1}</span></div></footer></div>
}
interface Missed { round: number; era: string; loss: number; did: string[]; better: string[]; why: string }
export function Analysis({ code, names }: { code: string; names: string[] }) {
  const [a, set] = useState<{ player: number; turns: number; average_loss: number; missed: Missed[] }[] | null>(null), [err, setErr] = useState(false)
  useEffect(() => { fetch(`/api/rooms/${code}/analysis`).then(r => r.ok ? r.json() : Promise.reject()).then(set).catch(() => setErr(true)) }, [code])
  if (err) return <p>The analysis could not be loaded.</p>
  if (!a) return <p>Looking back over the game</p>
  const cap = (t: string) => t[0].toUpperCase() + t.slice(1)
  return <div className="analysis"><h3>Biggest missed chances</h3><p className="dim">Judged by the Planner bot, which only knew what that player knew at the time. The sizes are estimates in points.</p>
    {a.map(x => <details key={x.player} open={x.player === 0}><summary><Marker p={x.player} size={14} /> {names[x.player]}, about {x.average_loss} points lost per turn</summary>{x.missed.length === 0 && <p>No big misses.</p>}{x.missed.map((m, i) => <div key={i} className="miss"><b>{m.era === 'rail' ? 'Rail' : 'River'}, round {m.round}: about {Math.round(m.loss)} points</b><p>Played: {m.did.map(cap).join('. ')}.</p><p>Better: {m.better.map(cap).join('. ')}. {m.why}</p></div>)}</details>)}</div>
}
