// Atnaujinimų ribojimas: fn() ne dažniau kaip kas `ms`, bet paskutinis prašymas neprarandamas.
//   request() — iš karto, jei nuo paskutinio paleidimo praėjo ≥ ms; kitaip vieną kartą lango pabaigoje;
//   run()     — iš karto (pvz., atidarius puslapį); laukiantį atidėtą paleidimą atšaukia.
// Laikrodį galima pakeisti testuose.

// SSE įvykis siunčiamas tik pasikeitus duomenims, todėl lango viduje gautas įvykis atidedamas, o ne
// atmetamas: pakeitimas matomas maždaug per 15 s (SSE ciklas – 5 s, įrenginių – 15 s, langas – 10 s).
export const REFRESH_MS = 10 * 1000;

export function trailingThrottle(fn, ms, {
  now = () => Date.now(),
  setTimer = (cb, delay) => setTimeout(cb, delay),
  clearTimer = id => clearTimeout(id),
} = {}) {
  let last = -Infinity;
  let timer = null;

  function run() {
    if (timer !== null) { clearTimer(timer); timer = null; }
    last = now();
    fn();
  }

  function request() {
    if (timer !== null) return;   // jau laukia lango pabaigos
    const wait = last + ms - now();
    if (wait <= 0) run();
    else timer = setTimer(() => { timer = null; run(); }, wait);
  }

  return { request, run };
}
