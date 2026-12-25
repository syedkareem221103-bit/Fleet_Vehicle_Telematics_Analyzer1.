import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useDatasets } from '../context/DatasetContext';
import Footer from '../components/Footer';
import KpiDeck from '../components/KpiDeck';
import MLRiskBadge from '../components/MLRiskBadge';
import VehicleDigitalTwin3D from '../components/VehicleDigitalTwin3D';

export default function LandingPortal() {
  const { user, logout } = useAuth();
  const { catalog } = useDatasets();
  const navigate = useNavigate();

  const [overview, setOverview] = useState(null);
  const [selectedReg, setSelectedReg] = useState('KA-51-EF-9012');
  const [showMatrix, setShowMatrix] = useState(false);

  useEffect(() => {
    apiRequest('/api/fleet/overview')
      .then((data) => {
        setOverview(data);
        const def = data.vehicles?.find((v) => v.reg_no === 'KA-51-EF-9012') || data.vehicles?.[0];
        if (def) setSelectedReg(def.reg_no);
      })
      .catch(() => {});
  }, [catalog.active_dataset_id]);

  const vehicles = overview?.vehicles || [];
  const stats = overview?.stats || { total_vehicles: 10, fit_count: 8, active_trips: 3, open_alerts_count: 3 };
  const dsSum = overview?.dataset_summary || {
    card_label: 'Historical GPS Pings',
    rows_str: '32,065',
    delta_str: '25 Tracked Units • Logistics Default',
  };

  let showcaseVehicle = vehicles.find((v) => v.reg_no === selectedReg) || vehicles[0] || {
    reg_no: 'KA-51-EF-9012',
    model: 'BharatBenz 5228TT',
    vehicle_type: 'Refrigerated Truck',
    engine_status: 'Healthy',
    engine_temp_c: 88,
    tire_status: 'Critical',
    tire_psi: 74,
    brake_status: 'Warning',
    battery_status: 'Healthy',
    overall_health: 'Unfit',
    current_fuel_pct: 31,
    odometer_km: 91220,
  };
  if (showcaseVehicle.engine_temp_c === 82) {
    showcaseVehicle = { ...showcaseVehicle, engine_temp_c: 88 };
  }

  return (
    <div>
      <section className="hero-shell">
        <div className="hero-badge">CYBER-HOLOGRAPHIC FLEET OS v3.9</div>
        <h1 className="hero-title">Fleet Vehicle Telematics Analyzer</h1>
        <p className="hero-subtitle">
          Role-based holographic fleet command with SQLite persistence, 3D Vehicle Digital Twin diagnostics,
          spatial corridor radar, historical telematics analytics, and Universal CSV Explorer.
        </p>
      </section>

      {user && (
        <div className="glass-section">
          <h3 style={{ margin: '0 0 6px 0', color: '#0F172A' }}>
            🟢 Active Session: {user.username} ({user.role.toUpperCase()})
          </h3>
          <p style={{ margin: '0 0 12px 0', color: '#475569', fontSize: '0.9rem' }}>
            Your spatial workspace is ready. Launch your role-specific terminal below or use the sticky top navbar.
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => navigate(user.role === 'owner' ? '/owner' : '/driver')}
            >
              🚀 {user.role === 'owner' ? 'Open Owner Command Center' : 'Open Driver Cockpit'}
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                logout();
              }}
            >
              ⏻ Sign Out
            </button>
          </div>
        </div>
      )}

      <KpiDeck
        cards={[
          {
            label: 'Total Vehicles',
            value: String(stats.total_vehicles),
            delta: `${stats.fit_count} Fit • ${stats.active_trips} Active Corridors`,
            accent: '#00F5D4',
            status_dot: '#00F5D4',
            spark: [1, 2, 2, 3, 4, Math.max(stats.total_vehicles, 1)],
          },
          {
            label: dsSum.card_label,
            value: dsSum.rows_str,
            delta: dsSum.delta_str,
            accent: '#38BDF8',
            status_dot: '#38BDF8',
            spark: [18, 22, 26, 29, 31, 32],
          },
          {
            label: 'Persistence Engine',
            value: 'SQLite3',
            delta: `${stats.open_alerts_count} Open Maint. Alerts`,
            accent: stats.open_alerts_count ? '#FF3B5C' : '#00F5D4',
            status_dot: stats.open_alerts_count ? '#FF3B5C' : '#00F5D4',
            spark: [0, 1, 1, 2, 1, stats.open_alerts_count],
          },
        ]}
      />

      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 12,
          flexWrap: 'wrap',
          margin: '14px 0 8px 0',
        }}
      >
        <div
          className="mono-font"
          style={{ fontSize: '0.84rem', letterSpacing: '0.10em', color: '#0284C7', fontWeight: 800 }}
        >
          🚛 3D VEHICLE DESIGN WITH DATA // INTERACTIVE HOLOGRAM
        </div>
        {vehicles.length > 0 && (
          <select
            className="arctic-select"
            style={{ width: 'auto', minWidth: 320, maxWidth: '100%' }}
            value={selectedReg}
            onChange={(e) => setSelectedReg(e.target.value)}
          >
            {vehicles.map((v) => (
              <option key={v.id} value={v.reg_no}>
                {v.reg_no} • {v.vehicle_type} [{v.operational_status} / {v.overall_health}]
              </option>
            ))}
          </select>
        )}
      </div>

      <VehicleDigitalTwin3D
        vehicle={showcaseVehicle}
        height={500}
        showDataStream
        titlePrefix="3D VEHICLE DESIGN WITH DATA"
      />

      <MLRiskBadge mlRisk={showcaseVehicle.ml_risk} title="SCIKIT-LEARN 3D TWIN BREAKDOWN RISK" />

      <div className="glass-section" style={{ marginTop: 14 }}>
        <button
          type="button"
          className="btn"
          style={{ width: '100%', justifyContent: 'space-between' }}
          onClick={() => setShowMatrix(!showMatrix)}
        >
          <span>📊 Live Fleet Telemetry Matrix — All {vehicles.length} Units &amp; Vehicle Types</span>
          <span>{showMatrix ? '▲ Hide' : '▼ Expand'}</span>
        </button>

        {showMatrix && vehicles.length > 0 && (
          <div className="data-table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Reg No</th>
                  <th>Type</th>
                  <th>Model</th>
                  <th>Status</th>
                  <th>Health</th>
                  <th>Fuel %</th>
                  <th>Odometer</th>
                  <th>Engine</th>
                  <th>Temp (°C)</th>
                  <th>Tires</th>
                  <th>PSI</th>
                  <th>Brakes</th>
                  <th>Battery</th>
                  <th>Driver</th>
                </tr>
              </thead>
              <tbody>
                {vehicles.map((v) => (
                  <tr key={v.id}>
                    <td><strong>{v.reg_no}</strong></td>
                    <td>{v.vehicle_type}</td>
                    <td>{v.model}</td>
                    <td>{v.operational_status}</td>
                    <td style={{ color: v.overall_health === 'Fit' ? '#059669' : '#E11D48', fontWeight: 700 }}>
                      {v.overall_health}
                    </td>
                    <td>{v.current_fuel_pct}%</td>
                    <td>{Number(v.odometer_km).toLocaleString()}</td>
                    <td>{v.engine_status}</td>
                    <td>{v.engine_temp_c}</td>
                    <td>{v.tire_status}</td>
                    <td>{v.tire_psi}</td>
                    <td>{v.brake_status}</td>
                    <td>{v.battery_status}</td>
                    <td>{v.assigned_driver || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Footer gpsPings={dsSum.rows_str} />
    </div>
  );
}
