import '@fontsource/bitter/latin-500.css'
import '@fontsource/bitter/latin-700.css'
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Game, nextQueued } from './Game'
import { Marker } from './icons'
import { Book, State, store } from './model'
import { Replay } from './Replay'
import { play } from './sound'
import './style.css'

const codeFromUrl = () => { const m = location.pathname.match(/^\/r\/([A-Za-z0-9]{6})$/); return m ? m[1].toUpperCase() : null }
function App() {
  const [book, setBook] = useState<Book | null>(null), [code, setCode] = useState(codeFromUrl), [tutorial, setTutorial] = useState(false), [file, setFile] = useState<unknown>(null), [err, setErr] = useState('')
  useEffect(() => { fetch('/api/data').then(r => r.json()).then(d => setBook(new Book(d))).catch(() => setErr('The game server is not answering. Check that it is running, then reload this page.')); const f = () => setCode(codeFromUrl()); addEventListener('popstate', f); return () => removeEventListener('popstate', f) }, [])
  const open = (c: string | null) => { history.pushState(null, '', c ? `/r/${c}` : '/'); setCode(c) }
  if (err) return <div className="home"><h1>Ironwater</h1><p>{err}</p></div>
  if (!book) return <div className="home"><h1>Ironwater</h1></div>
  if (file) return <Replay book={book} file={file} close={() => setFile(null)} />
  return code ? <RoomScreen key={code} code={code} book={book} leave={() => { setTutorial(false); open(null) }} tutorial={tutorial} endTutorial={() => setTutorial(false)} /> : <Home open={open} teach={c => { setTutorial(true); open(c) }} watch={setFile} />
}
async function create(n: number) { const r = await fetch(`/api/rooms?players=${n}`, { method: 'POST' }); if (!r.ok) throw new Error((await r.json()).detail); const j = await r.json(); store.set(`iw-${j.code}`, j.token); return j.code as string }

function Home({ open, teach, watch }: { open: (c: string) => void; teach: (c: string) => void; watch: (f: unknown) => void }) {
  const [code, setCode] = useState(''), [err, setErr] = useState(''), go = (f: () => Promise<void>) => f().catch(e => setErr(e.message || 'Something went wrong. Try again.'))
  const join = async () => { const c = code.trim().toUpperCase(); const r = await fetch(`/api/rooms/${c}`); if (r.ok) open(c); else setErr('There is no room with that code. Check it with the person who made the room.') }
  return <div className="home"><svg className="delta" viewBox="0 0 600 260" preserveAspectRatio="xMidYMid slice" aria-hidden><path d="M300 -10C300 60 250 80 260 130S180 190 150 270M260 130C300 170 330 190 320 270M300 40C360 80 430 90 440 150S520 210 520 270M440 150C410 190 430 220 420 270M255 95C200 100 90 130 40 270" /></svg>
    <h1>Ironwater</h1><p className="lead">Build collieries, looms and glassworks across a flooded delta. Link them by boat, then by rail. For 2 to 4 players, and any seat can be a bot.</p>
    <div className="doors"><button className="go big" onClick={() => go(async () => open(await create(2)))}>Create a room</button><button className="big" onClick={() => go(async () => teach(await create(2)))}>Learn by playing</button></div>
    <form onSubmit={e => { e.preventDefault(); go(join) }}><label htmlFor="code">Have a room code?</label><input id="code" value={code} onChange={e => setCode(e.target.value.toUpperCase())} maxLength={6} autoComplete="off" spellCheck={false} placeholder="ABC234" /><button disabled={code.trim().length !== 6}>Join</button></form>
    {err && <p className="err" role="alert">{err}</p>}
    <p className="more"><a href="/rules.html" target="_blank">Read the rules</a> <label className="file">Open a replay file<input type="file" accept=".json" onChange={async e => { try { watch(JSON.parse(await e.target.files![0].text())) } catch { setErr('That file is not an Ironwater replay.') } }} /></label></p></div>
}

function RoomScreen({ code, book, leave, tutorial, endTutorial }: { code: string; book: Book; leave: () => void; tutorial: boolean; endTutorial: () => void }) {
  const [s, setS] = useState<State | null>(null), [status, setStatus] = useState<'connecting' | 'on' | 'lost' | 'gone'>('connecting'), [toast, setToast] = useState(''), [hint, setHint] = useState<any>(null), [why, setWhy] = useState<Record<number, any>>({}), [replay, setReplay] = useState(false)
  const ws = useRef<WebSocket | null>(null), send = useCallback((m: object) => { if (ws.current?.readyState === 1) ws.current.send(JSON.stringify(m)) }, [])
  useEffect(() => {
    let stop = false, tries = 0, timer = 0, ping = 0
    const connect = () => {
      const w = ws.current = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/${code}`)
      w.onopen = () => { tries = 0; setStatus('on'); w.send(JSON.stringify({ type: 'hello', token: store.get(`iw-${code}`) ?? '', name: store.get('iw-name') ?? 'Guest' })); ping = window.setInterval(() => send({ type: 'ping' }), 25000) }
      w.onmessage = e => { const m = JSON.parse(e.data)
        if (m.type === 'welcome') store.set(`iw-${code}`, m.token)
        else if (m.type === 'state') { setS(m); const c = nextQueued(m); if (c !== null) send({ type: 'act', code: c, version: m.room.version }) }
        else if (m.type === 'error') { setToast(m.text); play('error'); setTimeout(() => setToast(''), 4000) }
        else if (m.type === 'hint') setHint(m); else if (m.type === 'explain') setWhy(x => ({ ...x, [m.id]: m })); else if (m.type === 'gone') { stop = true; setStatus('gone') } }
      w.onclose = () => { clearInterval(ping); if (stop) return; setStatus('lost'); timer = window.setTimeout(connect, Math.min(8000, 500 * 2 ** tries++)) }
    }
    connect(); return () => { stop = true; clearTimeout(timer); clearInterval(ping); ws.current?.close() }
  }, [code])
  useEffect(() => {                                                  // the lesson sets up its own table
    if (!tutorial || !s || s.room.status !== 'lobby' || !s.room.host) return
    if (s.room.you < 0) send({ type: 'sit', seat: 0, name: store.get('iw-name') ?? 'You' }); else if (s.room.seats[1].kind === 'open') send({ type: 'seat', seat: 1, kind: 'bot', level: 'easy' }); else send({ type: 'start' })
  }, [tutorial, s])
  useEffect(() => { if (s?.room.status === 'lobby') { setWhy({}); setReplay(false) } }, [s?.room.status])
  if (status === 'gone') return <div className="home"><h1>Ironwater</h1><p>There is no room with the code {code}. It may have closed.</p><button className="go" onClick={leave}>Back to the start</button></div>
  if (!s) return <div className="home"><h1>Ironwater</h1><p>Joining room {code}</p></div>
  if (replay) return <Replay book={book} code={code} close={() => setReplay(false)} />
  return <>{s.room.status === 'lobby' ? <Lobby s={s} send={send} leave={leave} /> : <Game s={s} book={book} send={send} hint={hint?.version === s.room.version ? hint : null} clearHint={() => setHint(null)} explain={why} tutorial={tutorial} endTutorial={endTutorial} onReplay={() => setReplay(true)} />}
    {status === 'lost' && <div className="toast" role="alert">Connection lost. Reconnecting, your seat is safe.</div>}{toast && <div className="toast" role="alert">{toast}</div>}</>
}

function Lobby({ s, send, leave }: { s: State; send: (m: object) => void; leave: () => void }) {
  const r = s.room, [name, setName] = useState(store.get('iw-name') ?? ''), [copied, setCopied] = useState(false), link = `${location.origin}/r/${r.code}`
  const sit = (seat: number) => { store.set('iw-name', name); send({ type: 'sit', seat, name: name || 'Guest' }) }
  const copy = async () => { try { await navigator.clipboard.writeText(link); setCopied(true); setTimeout(() => setCopied(false), 2000) } catch { prompt('Copy this link', link) } }
  return <div className="lobby"><header><button onClick={leave}>Leave</button><h1>Room {r.code}</h1></header>
    <p className="invite"><span>{link}</span><button onClick={copy}>{copied ? 'Copied' : 'Copy invite link'}</button></p>
    <label className="name">Your name <input value={name} maxLength={18} placeholder="Guest" onChange={e => setName(e.target.value)} /></label>
    <ul className="seats">{r.seats.map((x, i) => <li key={i}><Marker p={i} size={26} /><div><b>{x.kind === 'open' ? 'Empty seat' : x.name}</b><small>{x.kind === 'bot' ? r.levels[x.level].about : x.kind === 'human' ? (r.you === i ? 'This is you' : x.online ? 'Ready' : 'Away') : ''}</small></div>
      <div className="do">{x.kind === 'open' && <button className="go" onClick={() => sit(i)}>Sit here</button>}{r.you === i && <button onClick={() => send({ type: 'stand' })}>Stand up</button>}
        {r.host && x.kind !== 'human' && <select aria-label={`Seat ${i + 1}`} value={x.kind === 'bot' ? x.level : 'open'} onChange={e => send(e.target.value === 'open' ? { type: 'seat', seat: i, kind: 'open' } : { type: 'seat', seat: i, kind: 'bot', level: e.target.value })}><option value="open">For a person</option>{Object.entries(r.levels).map(([k, v]) => <option key={k} value={k}>{v.label} bot</option>)}</select>}</div></li>)}</ul>
    {r.host ? <div className="setup"><label>Players <select value={r.seats.length} onChange={e => send({ type: 'players', n: +e.target.value })}><option>2</option><option>3</option><option>4</option></select></label>
      <label>Turn timer <select value={r.timer} onChange={e => send({ type: 'timer', seconds: +e.target.value })}><option value={0}>None</option><option value={60}>1 minute</option><option value={120}>2 minutes</option><option value={300}>5 minutes</option></select></label>
      <button className="go big" disabled={r.seats.some(x => x.kind === 'open')} onClick={() => send({ type: 'start' })}>{r.seats.some(x => x.kind === 'open') ? 'Fill every seat to start' : 'Start the game'}</button></div> : <p>Waiting for the host to start the game.</p>}
    {r.watchers > 0 && <p className="dim">{r.watchers} watching</p>}</div>
}
createRoot(document.getElementById('root')!).render(<App />)
