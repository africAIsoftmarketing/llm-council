/**
 * The council's "seats": one small disc per model, overlapping like chairs
 * around a table. The chairman's seat wears a laurel ring. While the council
 * deliberates (`active`), the seats light up one after another.
 */

import { seatFor } from './seats';

export default function CouncilSeats({ models = [], chairman, active = false, size = 'md' }) {
  const list = Array.from(new Set(models.filter(Boolean)));
  if (list.length === 0 && !chairman) return null;

  return (
    <div
      className={`council-seats seats-${size} ${active ? 'is-active' : ''}`}
      style={{ '--seat-count': list.length }}
      aria-hidden="true"
    >
      {list.map((m, i) => {
        const { glyph, color } = seatFor(m);
        return (
          <span
            key={m}
            className={`seat ${m === chairman ? 'is-chair' : ''}`}
            style={{ '--seat-color': color, '--seat-i': i, zIndex: list.length - i }}
            title={m}
          >
            {glyph}
          </span>
        );
      })}
    </div>
  );
}
