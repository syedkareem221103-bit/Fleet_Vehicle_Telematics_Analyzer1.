import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useDatasets } from '../context/DatasetContext';

export default function TelematicsGuard({ dataset }) {
  const navigate = useNavigate();
  const { selectDataset } = useDatasets();

  return (
    <div className="glass-section" style={{ borderColor: '#D97706', borderLeft: '4px solid #D97706', padding: 20 }}>
      <h3 style={{ margin: '0 0 8px 0', color: '#0F172A' }}>
        📊 General Tabular Dataset Active: <code>{dataset?.name}</code>
      </h3>
      <p style={{ margin: '0 0 14px 0', color: '#475569', fontSize: '0.92rem' }}>
        {dataset?.reason} Vehicle idling, driver scorecard, and fuel route formulas were paused so non-vehicle data is not distorted as truck telemetry.
      </p>
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/explorer')}>
          🔬 Open Universal Dataset Explorer
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => selectDataset('__default__')}
        >
          🚛 Switch to Default Telematics Dataset
        </button>
      </div>
    </div>
  );
}
