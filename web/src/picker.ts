// Turns the server's list of legal codes into one choice at a time.
// Each kind of action asks for its fields in a fixed order; whenever only one value is left, it is filled in.
import { useMemo, useState, useEffect } from 'react'
import { Act, BORROW, BUILD, FREEUP, LINK, PASS, SALE, SCOUT, SELL, SHIP, SOURCE, UPGRADE, parse } from './model'
type F = 'a' | 'b' | 'c'
const ORDER: Record<number, F[]> = { [BUILD]: ['b', 'a', 'c'], [LINK]: ['a', 'c'], [UPGRADE]: ['a', 'c'], [SELL]: ['c'], [BORROW]: ['a', 'c'], [SCOUT]: ['b', 'c', 'a'], [PASS]: ['c'], [SOURCE]: ['a'], [SALE]: ['a', 'b'], [SHIP]: ['a', 'b'], [FREEUP]: ['a'] }
export interface Sel { t?: number; a?: number; b?: number; c?: number }
export function usePicker(legal: number[], phase: string, version: number, send: (code: number) => void) {
  const [sel, setSel] = useState<Sel>({})
  useEffect(() => setSel({}), [version])
  const acts = useMemo(() => legal.map(parse).flatMap(x => x.t === SCOUT && x.a !== x.c ? [x, { ...x, a: x.c, c: x.a }] : [x]), [legal])
  const main = phase === 'main', match = (x: Act, s: Sel) => (s.t === undefined || x.t === s.t) && (s.a === undefined || x.a === s.a) && (s.b === undefined || x.b === s.b) && (s.c === undefined || x.c === s.c)
  const left = acts.filter(x => match(x, sel)), kinds = new Set(acts.filter(x => sel.c === undefined || x.c === sel.c).map(x => x.t))
  const values = (f: F, s = sel) => new Set(acts.filter(x => match(x, { ...s, [f]: undefined })).map(x => x[f]))
  const need: F | null = sel.t === undefined ? null : ORDER[sel.t]?.find(f => sel[f] === undefined) ?? null
  function pick(p: Sel) {
    let s: Sel = { ...sel, ...p }
    if (!acts.some(x => match(x, s))) s = p                        // a fresh start when the choices do not fit together
    for (;;) {
      const rest = acts.filter(x => match(x, s)); if (s.t === undefined) { const ts = new Set(rest.map(x => x.t)); if (ts.size !== 1 || main) break; s.t = [...ts][0] }
      const f = ORDER[s.t]?.find(k => s[k] === undefined); if (!f) { if (rest.length) { send(rest[0].code); s = {} } break }
      const vs = new Set(rest.map(x => x[f])); if (vs.size !== 1 || (main && s.t !== BUILD && f === 'c' && Object.keys(p).length === 1 && p.t !== undefined)) break
      s[f] = [...vs][0]
    }
    setSel(s)
  }
  return { sel, pick, clear: () => setSel({}), left, kinds, values, need, acts }
}
export type Picker = ReturnType<typeof usePicker>
