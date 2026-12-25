import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import FleetMap from '../components/FleetMap';
import Footer from '../components/Footer';
import KpiDeck from '../components/KpiDeck';
import MLRiskBadge from '../components/MLRiskBadge';
import VehicleDigitalTwin3D from '../components/VehicleDigitalTwin3D';

export default function DriverDashboard() {
  const { user, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [dockTab, setDockTab] = useState('diagnostics');

  const [issueForm, setIssueForm] = useState({
    subsystem: 'Tires',
    severity: 'Critical',
    issue_description: '',
    mark_unfit: true,
  });

  const loadDashboard = useCallback(async () => {
    try {
      const res = await apiRequest('/api/fleet/driver/dashboard');
      setData(res);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && user?.role === 'driver') {
      loadDashboard();
    }
  }, [authLoading, user, loadDashboard]);

  if (authLoading) return <div className="glass-section">Loading Driver Cockpit...</div>;

  if (!user) {
    return (
      <div className="glass-section" style={{ borderColor: '#E11D48' }}>
        <h3>🔒 Authentication Required</h3>
        <p>Use <strong>🔑 Sign In → Driver Login</strong> in the top navbar to access your cockpit.</p>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/')}>Go to Command Portal</button>
      </div>
    );
  }

  if (user.role !== 'driver') {
    return (
      <div className="glass-section" style={{ borderColor: '#D97706' }}>
        <h3>⛔ Access Restricted: Driver Clearance Required</h3>
        <p>You are signed in as <strong>{user.username}</strong> (<code>{user.role}</code>).</p>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/owner')}>Return to Owner HUD</button>
      </div>
    );
  }

  if (!data) return <div className="glass-section">{error || 'Loading driver cockpit...'}</div>;

  const {
    driver,
    assigned_vehicle: vehicle,
    active_trip: activeTrip,
    route_info: routeInfo,
    telemetry_summary: tel,
    trips,
    vehicle_alerts: vehAlerts,
    blockers,
    is_ready: isReady,
    license_status: lic,
  } = data;

  const handleTripAction = async (newStatus) => {
    if (!activeTrip) return;
    try {
      await apiRequest(`/api/fleet/trips/${activeTrip.id}/status`, {
        method: 'PUT',
        body: JSON.stringify({ new_status: newStatus }),
      });
      setStatusMsg(`Trip #${activeTrip.id} updated to ${newStatus}!`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReportIssue = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/api/fleet/driver/report-issue', {
        method: 'POST',
        body: JSON.stringify(issueForm),
      });
      setStatusMsg('Maintenance alert logged & transmitted to Owner Command Center!');
      setIssueForm({ ...issueForm, issue_description: '' });
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <section className="hero-shell">
        <div className="hero-badge">DRIVER TERMINAL // TACTICAL HUD</div>
        <h1 className="hero-title">Driver Cockpit // Pilot {driver.username}</h1>
        <p className="hero-subtitle">
          License: {driver.license_no || 'N/A'} ({driver.license_type || 'N/A'}) | Region: {driver.state}, {driver.country}
        </p>
      </section>

      {statusMsg && (
        <div className="glass-section" style={{ background: '#ECFDF5', borderColor: '#059669', color: '#065F46' }}>
          ✅ {statusMsg}
        </div>
      )}
      {error && (
        <div className="glass-section" style={{ background: '#FFF1F2', borderColor: '#E11D48', color: '#9F1239' }}>
          ❌ {error}
        </div>
      )}

      {/* Pre-Trip Readiness Shield */}
      <div className={`shield-banner ${isReady ? 'shield-ready' : 'shield-hold'}`}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <div className="mono-font" style={{ fontSize: '0.74rem', letterSpacing: '0.12em', fontWeight: 700, color: isReady ? '#059669' : '#E11D48' }}>
              PRE-TRIP READINESS SHIELD
            </div>
            <h2 style={{ margin: '4px 0 2px 0', fontSize: '1.38rem', color: '#0F172A' }}>
              {isReady
                ? `🟢 READY TO GO — ${activeTrip.origin_name} → ${activeTrip.dest_name}`
                : '🔴 NOT READY / HOLD — Dispatch Clearance Blocked'}
            </h2>
            <div style={{ color: '#475569', fontSize: '0.92rem' }}>
              {isReady
                ? `Vehicle ${vehicle.reg_no} (${vehicle.model}) cleared for dispatch | Status: ${activeTrip.trip_status}`
                : 'Resolve all blockers below with Fleet Command before departing.'}
            </div>
          </div>
          <div
            className="mono-font"
            style={{
              padding: '7px 14px',
              borderRadius: 8,
              border: `1.5px solid ${isReady ? '#059669' : '#E11D48'}`,
              color: isReady ? '#059669' : '#E11D48',
              fontWeight: 700,
              fontSize: '0.78rem',
              background: '#FFFFFF',
            }}
          >
            {isReady ? 'READY TO GO (VERIFIED)' : 'NOT READY / HOLD'}
          </div>
        </div>
        <ul style={{ margin: '10px 0 0 18px', padding: 0, color: '#334155', fontSize: '0.9rem' }}>
          {isReady ? (
            <>
              <li>
                <strong>Assigned Cargo to Transport:</strong>{' '}
                {activeTrip.cargo_item || 'General Commercial Freight'}
                {Number(activeTrip.cargo_weight_tons) > 0
                  ? ` (${Number(activeTrip.cargo_weight_tons).toFixed(1)} Tons)`
                  : ''}
              </li>
              <li>Optimal Shortest Path: {activeTrip.shortest_distance_km} km</li>
              <li>Allocated Fuel Budget: {activeTrip.estimated_fuel_l} L (Tank at {vehicle.current_fuel_pct}%)</li>
              <li>Dispatch Briefing: {activeTrip.dispatch_note || 'Standard highway corridor'}</li>
            </>
          ) : (
            blockers.map((b, i) => <li key={i}>{b}</li>)
          )}
        </ul>
        {isReady && (
          <div style={{ display: 'flex', gap: 10, marginTop: 12, flexWrap: 'wrap' }}>
            {activeTrip.trip_status === 'Assigned' && (
              <button type="button" className="btn btn-primary" onClick={() => handleTripAction('In_Progress')}>
                ▶ Start Dispatched Trip
              </button>
            )}
            <button type="button" className="btn" onClick={() => handleTripAction('Completed')}>
              ✅ Mark Trip Completed
            </button>
          </div>
        )}
      </div>

      <KpiDeck
        cards={[
          { label: 'Distance Travelled', value: `${tel.total_distance_km.toLocaleString()} km`, delta: `${tel.total_trips} Logged Trips`, accent: '#00F5D4', status_dot: '#00F5D4' },
          { label: 'Fuel Consumed', value: `${tel.total_fuel_l.toLocaleString()} L`, delta: `Efficiency: ${tel.fuel_efficiency_km_l} km/L`, accent: '#0EA5E9', status_dot: '#0EA5E9' },
          { label: 'Safety Score', value: `${Number(driver.safety_score || 90).toFixed(1)}/100`, delta: `Experience: ${driver.experience_years || 0} yrs`, accent: '#00F5D4', status_dot: '#00F5D4' },
          { label: 'License Countdown', value: lic.days_left_label, delta: `${driver.license_no || 'N/A'} (${driver.license_type || 'LMV'})`, accent: lic.accent, status_dot: lic.accent },
        ]}
      />

      {lic.warning_msg && (
        <div className="glass-section" style={{ borderColor: '#D97706', background: '#FFFBEB', color: '#92400E' }}>
          ⚠️ {lic.warning_msg}
        </div>
      )}

      <div className="split-hud" style={{ marginTop: 12 }}>
        <div>
          <div className="mono-font" style={{ fontSize: '0.80rem', letterSpacing: '0.10em', color: '#0284C7', fontWeight: 800, marginBottom: 6 }}>
            🧭 3D SHORTEST-PATH NAVIGATION &amp; VEHICLE TWIN
          </div>
          {activeTrip ? (
            <>
              <FleetMap
                mode="route"
                height={290}
                routeArc={{
                  origin_name: activeTrip.origin_name,
                  origin_lat: activeTrip.origin_lat,
                  origin_lon: activeTrip.origin_lon,
                  dest_name: activeTrip.dest_name,
                  dest_lat: activeTrip.dest_lat,
                  dest_lon: activeTrip.dest_lon,
                  waypoints: routeInfo?.waypoints,
                }}
              />
              <div className="corridor-strip">
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div>
                    <div className="mono-font" style={{ fontSize: '0.72rem', color: '#0284C7', fontWeight: 700 }}>
                      📦 ASSIGNED CARGO MANIFEST
                    </div>
                    <div style={{ fontWeight: 700, fontSize: '0.95rem', marginTop: 2 }}>
                      {activeTrip.cargo_item || 'General Commercial Freight'}
                    </div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div className="mono-font" style={{ fontSize: '0.72rem', color: '#64748B', fontWeight: 700 }}>
                      PAYLOAD WEIGHT
                    </div>
                    <div className="mono-font" style={{ fontWeight: 800, color: '#0F172A', fontSize: '0.95rem', marginTop: 2 }}>
                      {Number(activeTrip.cargo_weight_tons || 0).toFixed(1)} Tons
                    </div>
                  </div>
                </div>
              </div>
              {routeInfo?.ml_prediction && (
                <div className="glass-section" style={{ marginTop: 10, background: '#F8FAFC', borderLeft: '4px solid #0284C7' }}>
                  <div className="mono-font" style={{ fontSize: '0.73rem', fontWeight: 800, color: '#0284C7' }}>
                    🤖 AI CORRIDOR FORECAST // {routeInfo.ml_prediction.dispatch_risk_level.toUpperCase()}
                  </div>
                  <div style={{ fontSize: '0.84rem', color: '#0F172A', marginTop: 4 }}>
                    Est. ML Fuel: <strong>{routeInfo.ml_prediction.ml_predicted_fuel_l} L</strong> •{' '}
                    Adjusted ETA: <strong>{routeInfo.ml_prediction.adjusted_eta_hours} h</strong> •{' '}
                    Delay Risk: <strong>{routeInfo.ml_prediction.delay_probability_pct}%</strong>
                  </div>
                  <div style={{ fontSize: '0.79rem', color: '#475569', marginTop: 3 }}>
                    {routeInfo.ml_prediction.safety_advisory}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="glass-section">No active route assigned. When the Owner dispatches a trip, your optimal route will render here.</div>
          )}

          <div style={{ height: 12 }} />
          {vehicle ? (
            <VehicleDigitalTwin3D vehicle={vehicle} height={380} />
          ) : (
            <div className="glass-section">No vehicle assigned yet.</div>
          )}
        </div>

        <div>
          <div className="mono-font" style={{ fontSize: '0.80rem', letterSpacing: '0.10em', color: '#0066FF', fontWeight: 800, marginBottom: 6 }}>
            🎛️ PILOT DIAGNOSTICS &amp; ISSUE DOCK
          </div>

          <div className="segmented-pills" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr 1fr' }}>
            <button type="button" className={`segmented-pill ${dockTab === 'diagnostics' ? 'active' : ''}`} onClick={() => setDockTab('diagnostics')}>
              Diagnostics
            </button>
            <button type="button" className={`segmented-pill ${dockTab === 'report' ? 'active' : ''}`} onClick={() => setDockTab('report')}>
              Report Issue
            </button>
            <button type="button" className={`segmented-pill ${dockTab === 'trips' ? 'active' : ''}`} onClick={() => setDockTab('trips')}>
              Trip Log
            </button>
          </div>

          {dockTab === 'diagnostics' && (
            <div className="glass-section">
              {vehicle ? (
                <>
                  <div className="two-col-grid" style={{ gap: 10 }}>
                    <div className="glass-section" style={{ marginBottom: 0 }}>
                      <div style={{ fontSize: '0.75rem', color: '#64748B' }}>Engine</div>
                      <strong>{vehicle.engine_status}</strong> ({vehicle.engine_temp_c} °C)
                    </div>
                    <div className="glass-section" style={{ marginBottom: 0 }}>
                      <div style={{ fontSize: '0.75rem', color: '#64748B' }}>Tires</div>
                      <strong>{vehicle.tire_status}</strong> ({vehicle.tire_psi} PSI)
                    </div>
                    <div className="glass-section" style={{ marginBottom: 0 }}>
                      <div style={{ fontSize: '0.75rem', color: '#64748B' }}>Brakes</div>
                      <strong>{vehicle.brake_status}</strong> (ABS / Air)
                    </div>
                    <div className="glass-section" style={{ marginBottom: 0 }}>
                      <div style={{ fontSize: '0.75rem', color: '#64748B' }}>Battery</div>
                      <strong>{vehicle.battery_status}</strong> (Fuel {vehicle.current_fuel_pct}%)
                    </div>
                  </div>
                  <div className="glass-section" style={{ marginTop: 10, background: '#F8FAFC' }}>
                    <b>Assigned Unit:</b> {vehicle.reg_no} — {vehicle.model}<br />
                    <b>Odometer:</b> {Number(vehicle.odometer_km).toLocaleString()} km | <b>Status:</b> {vehicle.operational_status}
                  </div>
                  <MLRiskBadge mlRisk={vehicle.ml_risk} title="ASSIGNED UNIT ML BREAKDOWN RISK" />
                  {vehicle.issue_report && (
                    <div className="glass-section" style={{ borderColor: '#D97706', background: '#FFFBEB' }}>
                      📌 Open Alert: {vehicle.issue_report}
                    </div>
                  )}
                  {vehAlerts.length > 0 && (
                    <div className="data-table-wrap">
                      <table className="data-table">
                        <thead><tr><th>ID</th><th>Issue</th><th>Description</th><th>Status</th></tr></thead>
                        <tbody>
                          {vehAlerts.map((a) => (
                            <tr key={a.id}><td>#{a.id}</td><td>{a.issue_type}</td><td>{a.description}</td><td>{a.status}</td></tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              ) : (
                <div>
                  <b>Pilot Profile Summary</b>
                  <ul>
                    <li>Name: {driver.username}</li>
                    <li>Email: {driver.email}</li>
                    <li>Phone: {driver.phone || 'N/A'}</li>
                    <li>Location: {driver.state}, {driver.country}</li>
                    <li>Approval: {driver.approval_status.toUpperCase()}</li>
                  </ul>
                </div>
              )}
            </div>
          )}

          {dockTab === 'report' && (
            <div className="glass-section">
              {vehicle ? (
                <form onSubmit={handleReportIssue} style={{ display: 'grid', gap: 10 }}>
                  <div>
                    <label className="field-label">Affected Subsystem</label>
                    <select className="arctic-select" value={issueForm.subsystem} onChange={(e) => setIssueForm({ ...issueForm, subsystem: e.target.value })}>
                      {['Engine', 'Tires', 'Brakes', 'Battery'].map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Severity Level</label>
                    <select className="arctic-select" value={issueForm.severity} onChange={(e) => setIssueForm({ ...issueForm, severity: e.target.value })}>
                      {['Warning', 'Critical'].map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Describe Issue *</label>
                    <textarea
                      rows={3}
                      required
                      className="arctic-textarea"
                      placeholder="e.g. Rear brake air pressure drop detected."
                      value={issueForm.issue_description}
                      onChange={(e) => setIssueForm({ ...issueForm, issue_description: e.target.value })}
                    />
                  </div>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.84rem' }}>
                    <input type="checkbox" checked={issueForm.mark_unfit} onChange={(e) => setIssueForm({ ...issueForm, mark_unfit: e.target.checked })} />
                    Mark vehicle Unfit &amp; place on Maintenance Hold
                  </label>
                  <button type="submit" className="btn btn-primary">📡 Transmit Issue Alert to Owner</button>
                </form>
              ) : (
                <div>Issue reporting unlocks once a vehicle is assigned to your profile.</div>
              )}
            </div>
          )}

          {dockTab === 'trips' && (
            <div className="glass-section">
              {trips.length ? (
                <div className="data-table-wrap">
                  <table className="data-table">
                    <thead><tr><th>ID</th><th>Unit</th><th>Route</th><th>Cargo</th><th>Wt (t)</th><th>Dist</th><th>Status</th></tr></thead>
                    <tbody>
                      {trips.map((t) => (
                        <tr key={t.id}>
                          <td>#{t.id}</td>
                          <td>{t.vehicle_reg_no}</td>
                          <td>{t.origin_name} → {t.dest_name}</td>
                          <td>{t.cargo_item || 'General Freight'}</td>
                          <td>{t.cargo_weight_tons || '—'}</td>
                          <td>{t.shortest_distance_km} km</td>
                          <td>{t.trip_status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div>No trips logged under your driver profile yet.</div>
              )}
            </div>
          )}
        </div>
      </div>

      <Footer />
    </div>
  );
}
