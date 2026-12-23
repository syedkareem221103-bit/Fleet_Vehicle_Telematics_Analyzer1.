import React from 'react';

const LIGHT_ACCENT_MAP = {
  '#00F5D4': '#0284C7',
  '#38BDF8': '#0066FF',
  '#0EA5E9': '#0284C7',
  '#FFB703': '#D97706',
  '#FF0055': '#E11D48',
  '#FF3B5C': '#E11D48',
  '#7B2CBF': '#6D28D9',
};

function contrastAccent(hex = '#0284C7') {
  return LIGHT_ACCENT_MAP[String(hex).toUpperCase()] || hex;
}

function Sparkline({ values, accent }) {
  const pts = Array.isArray(values) && values.length > 1 ? values.map(Number) : [3, 4, 4, 6, 5, 7, 8];
  const w = 180;
  const h = 38;
  const min = Math.min(...pts);
  const max = Math.max(...pts);
  const span = max - min || 1;

  const coords = pts.map((v, i) => {
    const x = (i / (pts.length - 1)) * w;
    const y = h - 4 - ((v - min) / span) * (h - 10);
    return [x, y];
  });

  const linePath = coords.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L${w},${h} L0,${h} Z`;

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height: 38, display: 'block', marginTop: 6 }} preserveAspectRatio="none">
      <path d={areaPath} fill={accent} fillOpacity="0.13" />
      <path d={linePath} fill="none" stroke={accent} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function KpiDeck({ cards = [] }) {
  if (!cards.length) return null;
  const colsStyle = {
    gridTemplateColumns: `repeat(${Math.min(cards.length, 6)}, minmax(160px, 1fr))`,
  };

  return (
    <div className="kpi-grid" style={colsStyle}>
      {cards.map((card, idx) => {
        const accent = contrastAccent(card.accent || '#0284C7');
        const dotColor = contrastAccent(card.status_dot || accent);
        return (
          <div className="spatial-perspective" key={`${card.label}-${idx}`}>
            <div className="spatial-card" style={{ borderColor: `${accent}44` }}>
              <div className="kpi-header">
                <div className="kpi-label">{card.label}</div>
                <span
                  className="kpi-dot"
                  style={{ background: dotColor, boxShadow: `0 0 6px ${dotColor}` }}
                />
              </div>
              <div className="kpi-value" style={{ color: accent }}>
                {card.value}
              </div>
              <div className="kpi-delta">{card.delta || ''}</div>
              <Sparkline values={card.spark} accent={accent} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
