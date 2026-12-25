import React from 'react';
import { BrainCircuit } from 'lucide-react';

export default function MLRiskBadge({ mlRisk, title = '3D TWIN ML BREAKDOWN RISK', compact = false }) {
  if (!mlRisk) return null;

  const pct = Number(mlRisk.risk_score_pct ?? 0).toFixed(1);
  const accent = mlRisk.accent || '#0284C7';

  return (
    <div
      className="glass-section"
      style={{
        marginTop: 10,
        marginBottom: 10,
        borderLeft: `4px solid ${accent}`,
        background: 'rgba(248, 250, 252, 0.92)',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
        <div className="mono-font" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.73rem', fontWeight: 800, color: '#0F172A' }}>
          <BrainCircuit size={15} color={accent} /> {title}
        </div>
        <div
          className="mono-font"
          style={{
            padding: '3px 9px',
            borderRadius: 999,
            fontSize: '0.74rem',
            fontWeight: 800,
            color: accent,
            border: `1px solid ${accent}`,
            background: '#FFFFFF',
          }}
        >
          {pct}% • {String(mlRisk.risk_tier || 'Moderate').toUpperCase()} RISK
        </div>
      </div>

      <div style={{ marginTop: 8, height: 7, borderRadius: 999, background: '#E2E8F0', overflow: 'hidden' }}>
        <div
          style={{
            width: `${Math.min(100, Math.max(2, Number(pct)))}%`,
            height: '100%',
            background: accent,
            transition: 'width 0.25s ease',
          }}
        />
      </div>

      <div style={{ marginTop: 8, fontSize: '0.82rem', color: '#334155', lineHeight: 1.45 }}>
        <strong>Advisory:</strong> {mlRisk.recommendation}
      </div>

      {!compact && mlRisk.top_drivers?.length > 0 && (
        <div style={{ marginTop: 6, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {mlRisk.top_drivers.map((drv, i) => (
            <span
              key={i}
              style={{
                fontSize: '0.74rem',
                background: '#FFFFFF',
                border: '1px solid #CBD5E1',
                borderRadius: 999,
                padding: '2px 8px',
                color: '#475569',
              }}
            >
              {drv}
            </span>
          ))}
          <span style={{ fontSize: '0.73rem', color: '#64748B', alignSelf: 'center', marginLeft: 'auto' }}>
            Est. Service: ~{mlRisk.predicted_service_days}d • Conf {mlRisk.confidence_pct}%
          </span>
        </div>
      )}
    </div>
  );
}
