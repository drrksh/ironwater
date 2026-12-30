// Hand-drawn 24x24 line icons. Industry order matches the engine.
import { PLAYER, SHAPE } from './model'
const IND = [
  'M4 21h16M7 21l3-13M17 21l-3-13M12 8V3M8.5 14h7M9 5.5a3 3 0 1 0 6 0 3 3 0 1 0-6 0',                  // colliery: winding tower
  'M3 9h12c0 3 2 4 6 4v2h-6c-1 0-2 1-2 3h2v3H7v-3h2c0-3-1-4-3-4-2-1-3-3-3-5z',                          // forge: anvil
  'M4 10h12v4a6 6 0 0 1-12 0zM16 11h2a2.500 2.500 0 0 1 0 5h-2.500M3 21h14M8 7c-1-1.500 1-2 0-4M12 7c-1-1.500 1-2 0-4', // teahouse: cup
  'M4 4v16M20 4v16M4 6h16M4 18h16M8 6v12M12 6v12M16 6v12M4 12h16',                                    // loom
  'M4 21V13a8 8 0 0 1 16 0v8zM9 21v-5a3 3 0 0 1 6 0v5M12 5V2',                                         // kiln
  'M10 3h4M10.500 3v5.500L7 13v6a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2v-6l-3.500-4.500V3M7 15h10',             // glassworks: bottle
]
export const IndPath = ({ i, w = 1.9 }: { i: number; w?: number }) => <path d={IND[i]} fill="none" stroke="currentColor" strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />
export const Icon = ({ i, size = 20 }: { i: number; size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden><IndPath i={i} /></svg>
const GOOD = [3, 4, 5]
export const GoodPath = ({ g }: { g: number }) => g < 3 ? <IndPath i={GOOD[g]} /> : g === 3 ? <path d="M12 3v18M4.200 7.500l15.600 9M19.800 7.500l-15.600 9" stroke="currentColor" strokeWidth="2.200" strokeLinecap="round" fill="none" /> : <path d="M5 12h14" stroke="currentColor" strokeWidth="2.200" strokeLinecap="round" fill="none" />
export const Good = ({ g, size = 18 }: { g: number; size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden><GoodPath g={g} /></svg>
const S: Record<string, string> = { circle: 'M12 3a9 9 0 1 0 .01 0z', square: 'M4 4h16v16H4z', diamond: 'M12 1.500 22.500 12 12 22.500 1.500 12z', triangle: 'M12 2.500 22.500 21h-21z' }
export const shapePath = (p: number) => S[SHAPE[p]]
export const Marker = ({ p, size = 16 }: { p: number; size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-label={SHAPE[p]}><path d={S[SHAPE[p]]} fill={PLAYER[p]} /></svg>
export const Coin = ({ size = 15 }: { size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-label="cowries"><path d="M12 3c5 0 7 4 7 9s-2 9-7 9-7-4-7-9 2-9 7-9zM12 6v12M10 8h2M10 12h2M10 16h2" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
export const Flask = ({ size = 15 }: { size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-label="tea flask"><path d="M9 3h6v4l2 3v10H7V10l2-3zM7 14h10" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" /></svg>
export const Res = ({ r, size = 15 }: { r: number; size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden><path fill={['#1a1a1a', '#c9744f', '#b8cf7a'][r]} stroke="#e9ecdf" strokeWidth="1.500" d={['M5 8l6-4 8 3 1 9-7 5-8-4z', 'M4 9l8-4 8 4v7l-8 4-8-4z', 'M5 20C4 9 10 4 20 4c0 10-5 16-15 16z'][r]} /></svg>
