import React from 'react';

export default function Footer({ gpsPings = '32,065' }) {
  return (
    <footer className="fleet-footer-wrap">
      <div className="fleet-footer-grid">
        <div>
          <img
            src="/assets/logo_sm.png"
            alt="Fleet Vehicle Telematics Analyzer"
            style={{ height: 90, width: 'auto', objectFit: 'contain', marginBottom: 10 }}
          />
          <div
            className="mono-font"
            style={{ fontSize: '0.72rem', letterSpacing: '0.10em', color: '#0284C7', fontWeight: 800 }}
          >
            3D SPATIAL FLEET COMMAND CENTER
          </div>
          <p style={{ margin: '8px 0 10px 0', fontSize: '0.84rem', color: '#475569', lineHeight: 1.5 }}>
            Next-generation telemetry intelligence, 3D digital twin diagnostics, and algorithmic dispatch.
          </p>
          <div style={{ display: 'flex', gap: 10, fontSize: '0.88rem', color: '#475569' }}>
            <span>⌘</span>
            <span>&gt;_</span>
            <span>◎</span>
            <span>🌐</span>
          </div>
          <div className="footer-chip">VVIET RESEARCH • DEPT OF CSE</div>
        </div>

        <div>
          <div className="footer-col-title">Tactical Command</div>
          <ul className="footer-link-list">
            <li>Command HUD</li>
            <li>Live 3D Fleet Radar</li>
            <li>3D Vehicle Digital Twin</li>
            <li>Dijkstra Route Dispatcher</li>
            <li>Driver Readiness Portal</li>
          </ul>
        </div>

        <div>
          <div className="footer-col-title">Telematics Analytics</div>
          <ul className="footer-link-list">
            <li>Idling &amp; Financial Loss</li>
            <li>Driver Scorecard</li>
            <li>Route Efficiency</li>
            <li>Anomaly Detection</li>
            <li>Universal Dataset Explorer</li>
          </ul>
        </div>

        <div>
          <div className="footer-col-title">Platform Resources</div>
          <ul className="footer-link-list">
            <li>FastAPI REST Engine</li>
            <li>React + Three.js WebGL</li>
            <li>Telemetry Schema Classifier</li>
            <li>Hardware Integration</li>
            <li>Academic Project Archive</li>
          </ul>
          <div className="footer-status-pill">
            <span
              style={{
                width: 7,
                height: 7,
                borderRadius: '50%',
                background: '#059669',
                boxShadow: '0 0 6px #059669',
              }}
            />
            ALL SYSTEMS OPERATIONAL • SQLite3 + FASTAPI
          </div>
        </div>
      </div>

      <div className="footer-bottom-bar">
        <div>
          © 2025–2026 Vidya Vikas Institute of Engineering &amp; Technology • Department of Computer Science, Mysuru
        </div>
        <div>Developed by Team Kareem • Academic Project 2025–2026</div>
        <div className="mono-font">
          LATENCY: 0.19s • BUILD: v3.9-REACT • DATA: {gpsPings} RECORDS
        </div>
      </div>
    </footer>
  );
}
