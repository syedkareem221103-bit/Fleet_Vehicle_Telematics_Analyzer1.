import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-dist-min';

export default function PlotlyChart({ data = [], layout = {}, height = 340 }) {
  const containerRef = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return undefined;

    const mergedLayout = {
      autosize: true,
      height,
      paper_bgcolor: 'rgba(255, 255, 255, 0.94)',
      plot_bgcolor: 'rgba(248, 250, 252, 0.96)',
      font: { color: '#0F172A', family: 'Inter, sans-serif', size: 12 },
      margin: { l: 46, r: 22, t: 48, b: 42 },
      colorway: ['#0284C7', '#0066FF', '#D97706', '#E11D48', '#6D28D9', '#059669'],
      ...layout,
      title:
        typeof layout.title === 'string'
          ? { text: layout.title, font: { size: 14, color: '#0F172A' } }
          : layout.title,
    };

    Plotly.react(el, data, mergedLayout, {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d'],
    });

    const ro = new ResizeObserver(() => {
      if (el) Plotly.Plots.resize(el);
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      try {
        Plotly.purge(el);
      } catch {
        // ignore cleanup error
      }
    };
  }, [data, layout, height]);

  return (
    <div
      className="glass-section"
      style={{ padding: '8px 10px', marginBottom: 0, overflow: 'hidden' }}
    >
      <div ref={containerRef} style={{ width: '100%', minHeight: height }} />
    </div>
  );
}
