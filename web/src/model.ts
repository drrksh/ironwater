// Shapes sent by the server, and how action codes are read. Codes match engine/ironwater.hpp.
export const BUILD = 0, LINK = 1, UPGRADE = 2, SELL = 3, BORROW = 4, SCOUT = 5, PASS = 6, SOURCE = 7, SALE = 8, SHIP = 9, FREEUP = 10, STOP = 11, END = 12
export const MARKET = 100, FLASK = 101, NOCARD = 255, WILD_TOWN = 26, WILD_IND = 27
export interface Act { t: number; a: number; b: number; c: number; code: number }
export const parse = (x: number): Act => ({ t: x & 255, a: (x >>> 8) & 255, b: (x >>> 16) & 255, c: x >>> 24, code: x })

export interface Tier { tier: number; count: number; cost: number; fuel: number; ore: number; stock?: number; tea?: number; points: number; income: number; link_value: number; river_only?: boolean }
export interface Industry { name: string; makes?: string; sells?: string; tiers: Tier[] }
export interface Raw {
  map: { canvas: [number, number]; regions: Record<string, { name: string; min_players: number }>; towns: Record<string, { name: string; region: string; at: [number, number]; sites: string[][] }>
    demand_houses: Record<string, { name: string; at: [number, number]; min_players: number }>; routes: { a: string; b: string; eras: string[]; long?: boolean; low?: boolean }[] }
  industries: Record<string, Industry>; demand: { stall_pays: number[]; bonuses: Record<string, { name: string; cash?: number; points?: number; income?: number; flasks?: number; free_upgrades?: number }> }
  economy: { market: Record<string, any>; links: any; loans: any; opponent_tea_fee: number }; cards: { hand_size: number }; levels: Record<string, { label: string; about: string }>
}
export interface Building { owner: number; ind: number; tier: number; stock: number; est: boolean }
export interface SeatView { cash: number; income: number; points: number; spent: number; flasks: number; tokens: number; cards: number; wild: number; era_links: number; era_buildings: number; net: number; tiles: number[][]; hand?: number[] }
export interface GameView { players: number; era: 'river' | 'rail'; round: number; rounds: number; turn: number; current: number; actions_left: number; phase: string; high_water: boolean; high_water_round: number; viewer: number; deck: number; count: number
  order: number[]; links: number[]; buildings: (Building | null)[]; stalls: [number, number][][]; bonuses: number[]; seats: SeatView[]; discards: number[]; market: { units: number; price: number }[]; need: number[]; porterage: number; winners?: number[] }
export interface LogEntry { id: number; seat: number; text: string; era: string; round: number; bot: boolean; actions: number[] }
export interface Room { code: string; status: 'lobby' | 'playing' | 'over'; timer: number; host: boolean; you: number; watchers: number; version: number; seats: { kind: string; name: string; level: string; online: boolean; cover: boolean }[]; levels: Raw['levels'] }
export interface State { type: 'state'; room: Room; game?: GameView; log?: LogEntry[]; legal?: number[]; can_undo?: boolean; seconds?: number | null; thinking?: boolean }

export class Book {                                      // the data files, numbered the way the engine numbers them
  towns; houses; inds; bonuses; routes; sites: { town: number; k: number; allow: number[]; x: number; y: number }[] = []
  constructor(public raw: Raw) {
    this.inds = Object.values(raw.industries); const ids = Object.keys(raw.industries)
    this.towns = Object.entries(raw.map.towns).map(([id, t]) => ({ id, ...t, min: raw.map.regions[t.region].min_players }))
    this.houses = Object.entries(raw.map.demand_houses).map(([id, h]) => ({ id, ...h })); this.bonuses = Object.values(raw.demand.bonuses)
    this.towns.forEach((t, town) => t.sites.forEach((s, k) => this.sites.push({ town, k, allow: s.map(i => ids.indexOf(i)), x: t.at[0] + (k - (t.sites.length - 1) / 2) * SITE, y: t.at[1] + 9 })))
    const at = (id: string) => { const i = this.towns.findIndex(t => t.id === id); return i >= 0 ? { node: i, at: this.towns[i].at, min: this.towns[i].min } : (() => { const j = this.houses.findIndex(h => h.id === id); return { node: 20 + j, at: this.houses[j].at, min: this.houses[j].min_players } })() }
    this.routes = raw.map.routes.map((r, i) => { const A = at(r.a), B = at(r.b), [x1, y1] = A.at, [x2, y2] = B.at, dx = x2 - x1, dy = y2 - y1, bend = ((i * 37) % 5 - 2) * .035, mx = (x1 + x2) / 2 - dy * bend, my = (y1 + y2) / 2 + dx * bend
      return { ...r, na: A.node, nb: B.node, min: Math.max(A.min, B.min), d: `M${x1} ${y1}Q${mx} ${my} ${x2} ${y2}`, mx: (x1 + x2) / 4 + mx / 2, my: (y1 + y2) / 4 + my / 2, river: r.eras.includes('river'), rail: r.eras.includes('rail') } })
  }
  place = (n: number) => n >= 20 ? this.houses[n - 20].name : this.towns[n].name
  routeName = (r: number) => `${this.place(this.routes[r].na)} to ${this.place(this.routes[r].nb)}`
  card = (c: number) => c < 20 ? this.towns[c].name : c < 26 ? this.inds[c - 20].name : c === WILD_TOWN ? 'Wild town' : 'Wild industry'
  bonus = (i: number) => { const b = this.bonuses[i]; return b.cash ? `${b.cash} cowries` : b.points ? `${b.points} points` : b.income ? `+${b.income} income` : b.flasks ? `${b.flasks} tea flasks` : 'free upgrade' }
}
export const SITE = 50
export const GOODS = ['cloth', 'pottery', 'glass', 'anything', 'nothing']
export const PLAYER = ['#f0a020', '#5cc0f2', '#e889bd', '#8fd16a']   // distinct in the common kinds of colour blindness; shapes repeat the information
export const SHAPE = ['circle', 'square', 'diamond', 'triangle']
export const store = { get(k: string) { try { return localStorage.getItem(k) } catch { return null } }, set(k: string, v: string) { try { localStorage.setItem(k, v) } catch { /* private window */ } } }
