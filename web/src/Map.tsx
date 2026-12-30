import { useEffect, useMemo, useRef, useState } from 'react'
import { GoodPath, IndPath, shapePath } from './icons'
import { Book, GameView, GOODS, PLAYER, SITE } from './model'

interface Props { book: Book; g: GameView; sites?: Set<number>; routes?: Set<number>; onSite?: (i: number) => void; onRoute?: (r: number) => void; onLook?: (i: number) => void; focus?: number | null; flash?: { sites: number[]; routes: number[] } }
type Box = [number, number, number, number]

export function RiverMap({ book, g, sites, routes, onSite, onRoute, onLook, flash }: Props) {
  const FULL = useMemo<Box>(() => {                       // frame only the part of the map that is open
    const at = [...book.towns.filter(t => t.min <= g.players), ...book.houses.filter(h => h.min_players <= g.players)].map(t => t.at), xs = at.map(a => a[0]), ys = at.map(a => a[1]), x = Math.min(...xs) - 100, y = Math.min(...ys) - 55
    return [x, y, Math.max(...xs) + 100 - x, Math.max(...ys) + 55 - y]
  }, [book, g.players])
  const svg = useRef<SVGSVGElement>(null), [box, setBox] = useState<Box>(FULL), pts = useRef(new Map<number, { x: number; y: number }>()), moved = useRef(false)
  const pays = book.raw.demand.stall_pays, open = (min: number) => min <= g.players, rail = g.era === 'rail'
  const zoom = (f: number, cx?: number, cy?: number) => setBox(([x, y, w, h]) => {
    const nw = Math.min(FULL[2] * 1.05, Math.max(320, w * f)), k = nw / w, px = cx ?? x + w / 2, py = cy ?? y + h / 2
    return clampBox([px - (px - x) * k, py - (py - y) * k, nw, h * k])
  })
  const toMap = (cx: number, cy: number): [number, number] => { const m = svg.current!.getScreenCTM()!; return [(cx - m.e) / m.a, (cy - m.f) / m.d] }
  useEffect(() => {
    const el = svg.current!, wheel = (e: WheelEvent) => { e.preventDefault(); const [x, y] = toMap(e.clientX, e.clientY); zoom(e.deltaY > 0 ? 1.12 : .89, x, y) }
    el.addEventListener('wheel', wheel, { passive: false }); return () => el.removeEventListener('wheel', wheel)
  }, [])
  const down = (e: React.PointerEvent) => { if (!pts.current.size) moved.current = false; pts.current.set(e.pointerId, { x: e.clientX, y: e.clientY }) }
  const move = (e: React.PointerEvent) => {
    const old = pts.current.get(e.pointerId); if (!old) return
    const all = [...pts.current.values()], k = 1 / svg.current!.getScreenCTM()!.a
    if (all.length === 1) {
      if (!moved.current && Math.hypot(e.clientX - old.x, e.clientY - old.y) < 6) return
      moved.current = true; setBox(([x, y, w, h]) => clampBox([x - (e.clientX - old.x) * k, y - (e.clientY - old.y) * k, w, h]))
    } else if (all.length === 2) {
      moved.current = true; const o = all.find(p => p !== old)!, d0 = Math.hypot(old.x - o.x, old.y - o.y), d1 = Math.hypot(e.clientX - o.x, e.clientY - o.y), [x, y] = toMap((e.clientX + o.x) / 2, (e.clientY + o.y) / 2)
      if (d0 > 10 && d1 > 10) zoom(d0 / d1, x, y)
    }
    pts.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
  }
  const up = (e: React.PointerEvent) => pts.current.delete(e.pointerId)
  const tap = (f?: () => void) => () => { if (!moved.current) f?.() }
  const key = (f?: () => void) => (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); f?.() } }
  const picking = !!(sites?.size || routes?.size)
  return <div className="map">
    <svg ref={svg} viewBox={box.join(' ')} role="group" aria-label="Map of the delta" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onPointerLeave={up} className={(g.high_water ? 'flood ' : '') + (picking ? 'picking' : '')}>
      <g className="water">{book.routes.map((r, i) => open(r.min) && r.river && <path key={i} d={r.d} />)}</g>
      {book.routes.map((r, i) => {
        if (!open(r.min) || !(rail ? r.rail : r.river)) return null
        const o = g.links[i], can = routes?.has(i), shut = rail && g.high_water && r.low && o < 0
        return <g key={i} className={`route ${rail ? 'rail' : 'boat'} ${can ? 'can' : ''} ${shut ? 'shut' : ''} ${flash?.routes.includes(i) ? 'flash' : ''}`}>
          <path d={r.d} className="bed" />
          {o >= 0 && <><path d={r.d} className="laid" stroke={PLAYER[o]} pathLength={rail ? undefined : 1} key={`${g.era}${o}`} />{rail && <path d={r.d} className="ties" />}
            <g transform={`translate(${r.mx - 9} ${r.my - 9}) scale(.75)`}><path d={shapePath(o)} fill={PLAYER[o]} stroke="#0c2530" strokeWidth="3" /></g></>}
          {o < 0 && rail && r.long && <Tag x={r.mx} y={r.my} text="1 tea" />}{o < 0 && rail && r.low && <Tag x={r.mx} y={r.my} text={shut ? 'flooded' : 'low'} low />}
          {can && <path d={r.d} className="hit" tabIndex={0} role="button" aria-label={`Lay a link from ${book.routeName(i)}`} onClick={tap(() => onRoute?.(i))} onKeyDown={key(() => onRoute?.(i))} />}
        </g>
      })}
      {book.houses.map((h, i) => {
        if (!open(h.min_players)) return null
        const [x, y] = h.at, b = g.bonuses[i]
        return <g key={i} className="house" transform={`translate(${x} ${y})`} data-house={i}>
          <path d="M-84 -26h168v58h-168z" /><text className="name" y="-8">{h.name}</text>
          {g.stalls[i].map(([good, sold], j) => <g key={j} transform={`translate(${-74 + j * 50} 0)`} className={good === 4 || sold >= pays.length ? 'gone' : ''}><title>{good === 4 ? 'This stall is shut' : sold >= pays.length ? `Buys ${GOODS[good]}, full` : `Buys ${GOODS[good]}, pays ${pays[sold]}`}</title>
            <g transform="scale(.95)" color="#0c2530"><GoodPath g={good} /></g><text x="25" y="18" className="pay">{good === 4 ? '' : sold >= pays.length ? 'full' : pays[sold]}</text></g>)}
          {b >= 0 && <g transform="translate(53 12)"><title>First sale here: {book.bonus(b)}</title><rect x="-27" y="-12" width="56" height="24" rx="3" className="bonus" /><text className="btext" y="5" x="1">{shortBonus(book, b)}</text></g>}
        </g>
      })}
      {book.towns.map((t, i) => {
        if (!open(t.min)) return null
        const [x, y] = t.at, w = Math.max(t.sites.length * SITE + 10, t.name.length * 10 + 10), mine = g.viewer >= 0 && (g.seats[g.viewer].net >> i) & 1
        return <g key={i} className={`town ${t.region} ${mine ? 'mine' : ''}`}><rect x={x - w / 2} y={y - 38} width={w} height="76" rx="5" /><text x={x} y={y - 20}>{t.name}</text></g>
      })}
      {book.sites.map((s, i) => {
        if (!open(book.towns[s.town].min)) return null
        const b = g.buildings[i], can = sites?.has(i), f = can ? () => onSite?.(i) : () => onLook?.(i), name = b ? `${book.inds[b.ind].name} at ${book.towns[s.town].name}` : `Empty site at ${book.towns[s.town].name}`
        return <g key={i} transform={`translate(${s.x} ${s.y})`} className={`site ${can ? 'can' : ''} ${b ? 'built' : ''} ${flash?.sites.includes(i) ? 'flash' : ''}`} role="button" tabIndex={can ? 0 : -1} aria-label={(can ? 'Choose ' : '') + name} onClick={tap(f)} onKeyDown={key(f)} data-site={i}>
          <title>{b ? `${name}, tier ${b.tier}, ${b.est ? 'established' : 'not established yet'}` : `${book.towns[s.town].name}: ${s.allow.map(k => book.inds[k].name.toLowerCase()).join(' or ')}`}</title>
          <rect x="-22" y="-20" width="44" height="44" rx="3" className="plot" />
          {!b && s.allow.map((k, j) => <g key={k} className="ghost" transform={s.allow.length === 1 ? 'translate(-13 -11) scale(1.08)' : `translate(${j ? 1 : -20} ${j ? 1 : -18}) scale(.8)`}><IndPath i={k} /></g>)}
          {b && <g className="tile" key={`${b.owner}${b.ind}${b.tier}`} color={b.est ? '#0c2530' : PLAYER[b.owner]}>
            <rect x="-22" y="-20" width="44" height="44" rx="3" fill={b.est ? PLAYER[b.owner] : '#0c2530'} stroke={PLAYER[b.owner]} strokeWidth="3.500" />
            <g transform="translate(-14 -17) scale(1.02)"><IndPath i={b.ind} w={2.1} /></g>
            <g transform="translate(-19 11) scale(.42)"><path d={shapePath(b.owner)} fill={b.est ? '#0c2530' : PLAYER[b.owner]} /></g>
            <text x="16" y="21" className="tier">{'I'.repeat(b.tier)}</text>
            {b.stock > 0 && <g transform="translate(18 -17)"><circle r="10" className={`stock s${b.ind}`} /><text y="5" className="count">{b.stock}</text></g>}
          </g>}
          {can && <rect x="-26" y="-24" width="52" height="52" rx="5" className="ring" />}
        </g>
      })}
    </svg>
    <div className="zoom"><button onClick={() => zoom(.75)} aria-label="Zoom in">+</button><button onClick={() => zoom(1.33)} aria-label="Zoom out">−</button><button onClick={() => setBox(FULL)} aria-label="Show the whole map" className="fit">Fit</button></div>
  </div>
}
const clampBox = ([x, y, w, h]: Box): Box => [Math.max(-w * .3, Math.min(1200 - w * .7, x)), Math.max(-h * .3, Math.min(900 - h * .7, y)), w, h]
const Tag = ({ x, y, text, low }: { x: number; y: number; text: string; low?: boolean }) => <g className={low ? 'tag low' : 'tag'} transform={`translate(${x} ${y})`}><rect x={-text.length * 4 - 6} y="-10" width={text.length * 8 + 12} height="20" rx="3" /><text y="5">{text}</text></g>
const shortBonus = (book: Book, i: number) => { const b = book.bonuses[i]; return b.cash ? `${b.cash} cash` : b.points ? `${b.points} pts` : b.income ? `+${b.income} inc` : b.flasks ? `${b.flasks} tea` : 'clear 1' }
