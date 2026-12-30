// Small synthesised sounds, so there are no audio files to load.
import { store } from './model'
let ctx: AudioContext | null = null
export const sound = { on: store.get('iw-sound') !== 'off', toggle() { this.on = !this.on; store.set('iw-sound', this.on ? 'on' : 'off'); if (this.on) play('turn'); return this.on } }
const tones: Record<string, [number, number, number, OscillatorType][]> = {   // frequency, start, length, wave
  place: [[180, 0, .09, 'triangle'], [120, .04, .12, 'triangle']], link: [[320, 0, .06, 'square'], [240, .08, .06, 'square'], [320, .16, .06, 'square']],
  coin: [[880, 0, .07, 'sine'], [1320, .07, .14, 'sine']], card: [[520, 0, .03, 'triangle']], turn: [[523, 0, .12, 'sine'], [784, .13, .22, 'sine']],
  era: [[196, 0, .5, 'sine'], [294, .2, .5, 'sine'], [392, .4, .8, 'sine']], error: [[160, 0, .15, 'sawtooth']] }
export function play(name: keyof typeof tones | string) {
  if (!sound.on || !tones[name]) return
  try {
    ctx ??= new AudioContext(); if (ctx.state === 'suspended') void ctx.resume()
    for (const [f, at, len, type] of tones[name]) { const o = ctx.createOscillator(), g = ctx.createGain(), t = ctx.currentTime + at; o.type = type; o.frequency.value = f; g.gain.setValueAtTime(type === 'square' || type === 'sawtooth' ? .025 : .08, t); g.gain.exponentialRampToValueAtTime(.0001, t + len); o.connect(g).connect(ctx.destination); o.start(t); o.stop(t + len) }
  } catch { /* no audio available */ }
}
