/** Seat glyphs and colours for the council's models (see CouncilSeats.jsx). */

// Short glyph per provider, so a seat is recognisable without its full name.
const PROVIDER_GLYPH = {
  openai: 'O',
  anthropic: 'A',
  google: 'G',
  'x-ai': 'X',
  deepseek: 'D',
  'meta-llama': 'M',
  mistralai: 'Mi',
  qwen: 'Q',
  moonshotai: 'K',
  'z-ai': 'Z',
  perplexity: 'P',
  cohere: 'C',
  amazon: 'Am',
  microsoft: 'Ms',
  nvidia: 'N',
};

// Six muted seat colours, picked by provider so a provider keeps its colour.
const SEAT_COLORS = ['#13213A', '#1E9BD7', '#2E7D55', '#B07A1E', '#7A4E8C', '#B5466A'];

function hash(str) {
  let h = 0;
  for (let i = 0; i < str.length; i += 1) h = (h * 31 + str.charCodeAt(i)) >>> 0;
  return h;
}

export function seatFor(model = '') {
  const [provider, name = provider] = String(model).split('/');
  const glyph = PROVIDER_GLYPH[provider] || (name[0] || '?').toUpperCase();
  return { glyph, color: SEAT_COLORS[hash(provider) % SEAT_COLORS.length] };
}

export function shortModelName(model = '') {
  const s = String(model);
  return s.includes('/') ? s.split('/').slice(1).join('/') : s;
}
