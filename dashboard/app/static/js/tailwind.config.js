// Naršyklėje veikiančio Tailwind CSS v4 (tailwind.min.js, paketas @tailwindcss/browser) konfigūracija.
// Ji skaitoma tik iš <style type="text/tailwindcss">. Įterptųjų scenarijų ir stilių puslapiuose
// nenaudojame, todėl šis failas įkeliamas prieš tailwind.min.js ir pats įdeda tokį elementą į <head>.
//
// Spalvos rodo į css/theme.css kintamuosius, todėl ta pati klasė tinka abiem temoms. „inline“: klasė
// gauna pačią reikšmę (bg-hover -> background-color: var(--hover)).
//
// Preflight ir klasės importuojami be kaskados sluoksnių: vienodo specifiškumo konflikte laimi vėliau
// įdėta Tailwind klasė (pvz., h-9 prieš .btn aukštį, hidden prieš .banner rodymą). Sluoksniuose už jas būtų
// stipresnė bet kuri theme.css taisyklė.
//
// Paskutinės dvi taisyklės: body paveldi Preflight eilutės aukštį (1.5, ne theme.css „13px/1.4“), o
// mygtukai rodomi su cursor: pointer, kurio Preflight nenustato.
// Tarpams tarp vaikų HTML naudoja *:not-first:mt-*, nes space-y-* palieka paraštę ir tada, kai paskutinis
// vaikas paslėptas.

(() => {
  const config = document.createElement("style");
  config.setAttribute("type", "text/tailwindcss");
  config.textContent = `
@import "tailwindcss/theme.css" layer(theme);
@import "tailwindcss/preflight.css";
@import "tailwindcss/utilities.css";

@theme inline {
  --color-bg: var(--bg);
  --color-line: var(--line);
  --color-hover: var(--hover);
  --color-strong: var(--text-strong);
  --color-muted: var(--text-muted);
  --color-dim: var(--text-dim);
  --color-accent: var(--accent);
  --color-ok: var(--ok);
  --color-warn: var(--warn);
  --color-crit: var(--crit);
  --font-sans: Inter, system-ui, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
}

body { line-height: inherit; }
button:not(:disabled) { cursor: pointer; }
`;
  document.head.append(config);
})();
