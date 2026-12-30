// An interactive lesson played inside a real game against an Easy bot. Each step waits for something to be true on the board.
import { useEffect, useRef, useState } from 'react'
import { Book, State } from './model'
export interface Step { title: string; text: string; done?: (s: State) => boolean; next?: boolean; n: number; of: number; advance: () => void }
const mine = (s: State) => s.game!.buildings.filter(b => b?.owner === s.room.you) as { ind: number; est: boolean }[], links = (s: State) => s.game!.links.filter(o => o === s.room.you).length
const STEPS: { title: string; text: string | ((s: State, b: Book) => string); done?: (s: State) => boolean }[] = [
  { title: 'Welcome to the delta', text: 'You and one Easy bot are building industry on this river. The highest score at the end wins. Let us play the first few turns together.' },
  { title: 'Your hand', text: 'The cards at the bottom decide where you can build. A town card works in that town. An industry card works in any town you have already reached. Every action uses up one card.' },
  { title: 'Build something', text: 'Press Build and choose Loom. The sites you can use light up. Pick one near a white demand house if you can, because that is where cloth is sold. If the loom is greyed out, any other building is fine.', done: s => mine(s).length > 0 },
  { title: 'End your turn', text: 'The first turn has only one action. If you like what you did, press End turn. Until then you can undo.', done: s => s.game!.round > 1 },
  { title: 'Reach a demand house', text: 'Now press Link and lay a boat from your town toward a white demand house. A link costs 3 cowries. Look at the stalls: each one shows what it buys and what it pays.', done: s => links(s) > 0 },
  { title: 'Sell, or build toward a sale', text: 'When a loom, kiln or glassworks is connected to a stall that wants its goods, press Sell. A sale uses 1 tea. You have one flask to start with. The building turns solid: it is established, your income rises, and it will score. If you are not connected yet, keep linking. Hint always suggests a good move.', done: s => mine(s).some(b => b.est) },
  { title: 'That is the heart of the game', text: 'Collieries, forges and teahouses become established when their stock is used up, by anyone. Links score for established buildings at both ends, even a rival\'s. So building near others pays.' },
  { title: 'Watch the river gauge', text: 'The bar at the top counts the rounds. The one with the wave is high water. After the last round the boats and all tier 1 buildings are cleared away, and the Rail era begins.' },
  { title: 'You are ready', text: 'Finish this game at your own pace. Use Hint when you are stuck, press Why? in the log to see what a bot was thinking, and open Rules for the details.' },
]
export function useTutorial(on: boolean, s: State, book: Book): Step | null {
  const [i, set] = useState(0), ok = on && s.game && i < STEPS.length, st = ok ? STEPS[i] : null, held = useRef(false)
  useEffect(() => { if (st?.done && s.game && st.done(s) && !held.current) { held.current = true; const t = setTimeout(() => { held.current = false; set(x => x + 1) }, 700); return () => { clearTimeout(t); held.current = false } } }, [s.room.version, i, on])
  return st ? { title: st.title, text: typeof st.text === 'string' ? st.text : st.text(s, book), done: st.done, next: !st.done, n: i + 1, of: STEPS.length, advance: () => set(i + 1) } : null
}
export const Lesson = ({ l, stop }: { l: Step; stop: () => void }) => <div className="lesson" role="status"><small>Step {l.n} of {l.of}</small><h3>{l.title}</h3><p>{l.text}</p><div>{l.next ? <button className="go" onClick={l.n === l.of ? stop : l.advance}>{l.n === l.of ? 'Finish the lesson' : 'Next'}</button> : <button onClick={l.advance}>Skip this step</button>}{l.n < l.of && <button onClick={stop}>Leave the lesson</button>}</div></div>
