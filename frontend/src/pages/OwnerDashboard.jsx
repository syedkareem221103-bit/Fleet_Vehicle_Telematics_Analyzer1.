import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import FleetMap from '../components/FleetMap';
import Footer from '../components/Footer';
import KpiDeck from '../components/KpiDeck';
import MLRiskBadge from '../components/MLRiskBadge';
import VehicleDigitalTwin3D from '../components/VehicleDigitalTwin3D';

const VEHICLE_TYPES = [
  'Heavy Truck',
  'Container Carrier',
  'Refrigerated Truck',
  'Flatbed Trailer',
  'Box Truck',
  'Tanker Truck',
  'EV Delivery Van',
  'Cargo Van',
  'Pickup Utility',
  'Mini Truck',
];

const CARGO_PRESETS = [
  'Cold-Chain Pharmaceuticals & Vaccines',
  'Industrial Machinery & Steel Coils',
  'FMCG Consumer Goods & Fresh Produce',
  'E-Commerce Fulfillment Parcels',
  'Electronics & Server Hardware',
  'Petroleum / Chemical Tanker Load',
  'Construction Cement & Aggregate',
  'Automotive Spare Parts',
  'Custom Cargo Item',
];

function TripProgressBar({ trip }) {
  let pct = 14;
  let badgeCol = '#D97706';
  if (trip.trip_status === 'Completed') {
    pct = 100;
    badgeCol = '#059669';
  } else if (trip.trip_status === 'In_Progress') {
    pct = 58;
    badgeCol = '#0284C7';
  } else if (trip.trip_status === 'Hold') {
    pct = 25;
    badgeCol = '#E11D48';
  }

  return (
    <div className="corridor-strip">
      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
        <div className="mono-font" style={{ fontSize: '0.80rem', fontWeight: 700 }}>
          <span style={{ color: '#0284C7' }}>●</span> {trip.vehicle_reg_no} &nbsp;|&nbsp; {trip.driver_name}
        </div>
        <div className="mono-font" style={{ fontSize: '0.74rem', color: badgeCol, fontWeight: 700 }}>
          [{trip.trip_status?.toUpperCase()}] • {Number(trip.shortest_distance_km).toFixed(1)} km • {Number(trip.estimated_fuel_l).toFixed(1)} L Budget
        </div>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span className="mono-font" style={{ fontSize: '0.76rem', color: '#0284C7', fontWeight: 700, whiteSpace: 'nowrap' }}>
          {trip.origin_name}
        </span>
        <div style={{ position: 'relative', flex: 1, height: 6, background: '#E2E8F0', borderRadius: 999 }}>
          <div style={{ width: `${pct}%`, height: '100%', background: 'linear-gradient(90deg, #0284C7, #0066FF)', borderRadius: 999 }} />
          <div
            style={{
              position: 'absolute',
              top: '50%',
              left: `${pct}%`,
              transform: 'translate(-50%, -50%)',
              width: 13,
              height: 13,
              borderRadius: '50%',
              background: '#0066FF',
              border: '2px solid #FFFFFF',
              boxShadow: '0 0 8px rgba(0, 102, 255, 0.55)',
            }}
          />
        </div>
        <span className="mono-font" style={{ fontSize: '0.76rem', color: '#0066FF', fontWeight: 700, whiteSpace: 'nowrap' }}>
          ▶ {trip.dest_name}
        </span>
      </div>
      {trip.cargo_item && (
        <div style={{ marginTop: 7, fontSize: '0.79rem', color: '#334155', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
          <span>
            📦 <strong>Cargo:</strong> {trip.cargo_item}
          </span>
          {Number(trip.cargo_weight_tons) > 0 && (
            <span className="mono-font" style={{ color: '#0369A1', fontWeight: 600 }}>
              Load: {Number(trip.cargo_weight_tons).toFixed(1)} t
            </span>
          )}
        </div>
      )}
    </div>
  );
}

export default function OwnerDashboard() {
  const { user, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [dockTab, setDockTab] = useState('twin'); // 'twin' | 'dispatch' | 'drivers'
  const [selectedVid, setSelectedVid] = useState(null);

  // Health editor state
  const [healthForm, setHealthForm] = useState(null);
  const [liveTwinRisk, setLiveTwinRisk] = useState(null);

  // New vehicle form
  const [newVeh, setNewVeh] = useState({
    reg_no: '',
    model: '',
    vehicle_type: 'Heavy Truck',
    fuel_capacity_l: 360,
    current_fuel_pct: 90,
    odometer_km: 1200,
    city: 'Bengaluru',
  });

  // Dispatcher state
  const [dispDriverId, setDispDriverId] = useState('');
  const [dispVehicleId, setDispVehicleId] = useState('');
  const [coordMode, setCoordMode] = useState('preset');
  const [originCity, setOriginCity] = useState('Mysuru');
  const [destCity, setDestCity] = useState('Bengaluru');
  const [customOrigin, setCustomOrigin] = useState({ name: 'Custom Origin', lat: 12.2958, lon: 76.6394 });
  const [customDest, setCustomDest] = useState({ name: 'Custom Dest', lat: 12.9716, lon: 77.5946 });
  const [mileageEst, setMileageEst] = useState(4.0);
  const [cargoPreset, setCargoPreset] = useState('FMCG Consumer Goods & Fresh Produce');
  const [cargoItem, setCargoItem] = useState('FMCG Consumer Goods & Fresh Produce');
  const [cargoWeightTons, setCargoWeightTons] = useState(12.5);
  const [trafficLevel, setTrafficLevel] = useState(4.5);
  const [weatherSeverity, setWeatherSeverity] = useState(0.2);
  const [dispatchNote, setDispatchNote] = useState('Follow shortest highway corridor and maintain eco-cruise speed.');
  const [routePlan, setRoutePlan] = useState(null);

  // Trip update & driver assignment
  const [selTripId, setSelTripId] = useState('');
  const [newTripStatus, setNewTripStatus] = useState('In_Progress');
  const [driverVehMap, setDriverVehMap] = useState({});

  const loadDashboard = useCallback(async () => {
    try {
      const res = await apiRequest('/api/fleet/owner/dashboard');
      setData(res);
      setError('');

      if (res.vehicles?.length) {
        setSelectedVid((prev) => prev && res.vehicles.some((v) => v.id === prev) ? prev : res.vehicles[0].id);
      }

      const appDrvs = (res.drivers || []).filter((d) => d.approval_status === 'approved');
      const fitVehs = (res.vehicles || []).filter((v) => v.overall_health === 'Fit');
      if (appDrvs.length) {
        setDispDriverId((prev) => prev || String(appDrvs[0].id));
      }
      if (fitVehs.length) {
        setDispVehicleId((prev) => prev || String(fitVehs[0].id));
      }

      const mapInit = {};
      (res.drivers || []).forEach((d) => {
        mapInit[d.id] = d.assigned_vehicle_id ? String(d.assigned_vehicle_id) : '';
      });
      setDriverVehMap(mapInit);

      const actTrips = (res.trips || []).filter((t) => ['Assigned', 'In_Progress', 'Hold'].includes(t.trip_status));
      if (actTrips.length) setSelTripId((prev) => prev || String(actTrips[0].id));
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && user?.role === 'owner') {
      loadDashboard();
    }
  }, [authLoading, user, loadDashboard]);

  // Sync healthForm whenever selected vehicle changes
  useEffect(() => {
    if (!data?.vehicles?.length || !selectedVid) return;
    const v = data.vehicles.find((x) => x.id === Number(selectedVid));
    if (v) {
      setHealthForm({
        engine_status: v.engine_status,
        engine_temp_c: v.engine_temp_c,
        tire_status: v.tire_status,
        tire_psi: v.tire_psi,
        brake_status: v.brake_status,
        battery_status: v.battery_status,
        current_fuel_pct: Math.round(Number(v.current_fuel_pct)),
        odometer_km: v.odometer_km,
        overall_health: v.overall_health,
        operational_status: v.operational_status,
        clear_issue: Boolean(v.issue_report),
      });
      setLiveTwinRisk(v.ml_risk || null);
    }
  }, [data, selectedVid]);

  // Live ML Twin breakdown preview as Owner adjusts diagnostic controls
  useEffect(() => {
    if (!healthForm || !data?.vehicles?.length || user?.role !== 'owner') return undefined;
    const v = data.vehicles.find((x) => x.id === Number(selectedVid));
    const openCnt = v
      ? (data.open_alerts || []).filter((a) => a.vehicle_id === v.id).length
      : 0;
    const t = setTimeout(() => {
      apiRequest('/api/ml/predict-vehicle', {
        method: 'POST',
        body: JSON.stringify({
          engine_status: healthForm.engine_status,
          engine_temp_c: Number(healthForm.engine_temp_c),
          tire_status: healthForm.tire_status,
          tire_psi: Number(healthForm.tire_psi),
          brake_status: healthForm.brake_status,
          battery_status: healthForm.battery_status,
          current_fuel_pct: Number(healthForm.current_fuel_pct),
          odometer_km: Number(healthForm.odometer_km),
          overall_health: healthForm.overall_health,
          open_alert_count: healthForm.clear_issue ? 0 : openCnt,
        }),
      })
        .then((res) => setLiveTwinRisk(res))
        .catch(() => {});
    }, 180);
    return () => clearTimeout(t);
  }, [healthForm, data, selectedVid, user]);

  // Auto compute Dijkstra + ML route preview
  useEffect(() => {
    if (!data?.cities?.length || user?.role !== 'owner') return;
    const citiesByName = Object.fromEntries(data.cities.map((c) => [c.name, c]));
    const orig = coordMode === 'preset' ? citiesByName[originCity] || data.cities[0] : customOrigin;
    const dst = coordMode === 'preset' ? citiesByName[destCity] || data.cities[1] || data.cities[0] : customDest;
    if (!orig || !dst) return;

    apiRequest('/api/fleet/owner/route-preview', {
      method: 'POST',
      body: JSON.stringify({
        origin_name: orig.name,
        origin_lat: Number(orig.lat),
        origin_lon: Number(orig.lon),
        dest_name: dst.name,
        dest_lat: Number(dst.lat),
        dest_lon: Number(dst.lon),
        mileage_km_per_l: Number(mileageEst),
        cargo_weight_tons: Number(cargoWeightTons) || 0.0,
        traffic_level: Number(trafficLevel),
        weather_severity: Number(weatherSeverity),
        driver_id: dispDriverId ? Number(dispDriverId) : null,
        vehicle_id: dispVehicleId ? Number(dispVehicleId) : null,
      }),
    })
      .then((rp) => setRoutePlan(rp))
      .catch(() => {});
  }, [data, user, coordMode, originCity, destCity, customOrigin, customDest, mileageEst, cargoWeightTons, trafficLevel, weatherSeverity, dispDriverId, dispVehicleId]);

  if (authLoading) {
    return <div className="glass-section">Loading Owner Command Center...</div>;
  }

  if (!user) {
    return (
      <div className="glass-section" style={{ borderColor: '#E11D48' }}>
        <h3>🔒 Authentication Required</h3>
        <p>Use <strong>🔑 Sign In → Owner Login</strong> in the top navbar to access Owner Command Center.</p>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/')}>Go to Command Portal</button>
      </div>
    );
  }

  if (user.role !== 'owner') {
    return (
      <div className="glass-section" style={{ borderColor: '#D97706' }}>
        <h3>⛔ Access Restricted: Owner Clearance Required</h3>
        <p>You are signed in as <strong>{user.username}</strong> (<code>{user.role}</code>).</p>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/driver')}>Return to Driver Cockpit</button>
      </div>
    );
  }

  if (!data) {
    return <div className="glass-section">{error || 'Loading fleet telemetry...'}</div>;
  }

  const { vehicles, drivers, trips, open_alerts: openAlerts, alerts, cities, kpis } = data;
  const selectedVehicle = vehicles.find((v) => v.id === Number(selectedVid)) || vehicles[0];
  const approvedDrivers = drivers.filter((d) => d.approval_status === 'approved');
  const fitVehicles = vehicles.filter((v) => v.overall_health === 'Fit');
  const activeCorridors = trips.filter((t) => ['Assigned', 'In_Progress'].includes(t.trip_status));
  const actionTrips = trips.filter((t) => ['Assigned', 'In_Progress', 'Hold'].includes(t.trip_status));

  const handleResolveAlert = async (alertId, regNo) => {
    try {
      await apiRequest(`/api/fleet/owner/alerts/${alertId}/resolve?mark_vehicle_fit=true`, { method: 'POST' });
      setStatusMsg(`Alert #${alertId} resolved & ${regNo} restored to Fit.`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveHealth = async (e) => {
    e.preventDefault();
    if (!selectedVehicle || !healthForm) return;
    try {
      await apiRequest(`/api/fleet/owner/vehicles/${selectedVehicle.id}/health`, {
        method: 'PUT',
        body: JSON.stringify(healthForm),
      });
      setStatusMsg(`Diagnostics committed for ${selectedVehicle.reg_no}.`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRegisterVehicle = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/fleet/owner/vehicles', {
        method: 'POST',
        body: JSON.stringify(newVeh),
      });
      setStatusMsg(`Registered ${res.vehicle.reg_no} (${res.vehicle.vehicle_type})!`);
      setNewVeh({ ...newVeh, reg_no: '', model: '' });
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDispatch = async () => {
    const citiesByName = Object.fromEntries(cities.map((c) => [c.name, c]));
    const orig = coordMode === 'preset' ? citiesByName[originCity] : customOrigin;
    const dst = coordMode === 'preset' ? citiesByName[destCity] : customDest;
    if (!cargoItem.trim()) {
      setError('Specify what cargo or goods the driver needs to transport.');
      return;
    }
    try {
      await apiRequest('/api/fleet/owner/trips', {
        method: 'POST',
        body: JSON.stringify({
          driver_id: Number(dispDriverId),
          vehicle_id: Number(dispVehicleId),
          origin_name: orig.name,
          origin_lat: Number(orig.lat),
          origin_lon: Number(orig.lon),
          dest_name: dst.name,
          dest_lat: Number(dst.lat),
          dest_lon: Number(dst.lon),
          mileage_km_per_l: Number(mileageEst),
          cargo_item: cargoItem.trim(),
          cargo_weight_tons: Number(cargoWeightTons) || 0.0,
          traffic_level: Number(trafficLevel),
          weather_severity: Number(weatherSeverity),
          dispatch_note: dispatchNote,
        }),
      });
      setStatusMsg(`Dispatched ${cargoItem.trim()} (${orig.name} → ${dst.name})!`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleUpdateTripStatus = async () => {
    if (!selTripId) return;
    try {
      await apiRequest(`/api/fleet/trips/${selTripId}/status`, {
        method: 'PUT',
        body: JSON.stringify({ new_status: newTripStatus }),
      });
      setStatusMsg(`Trip #${selTripId} updated to ${newTripStatus}.`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDriverAction = async (driverId, action) => {
    const vidStr = driverVehMap[driverId];
    try {
      await apiRequest(`/api/fleet/owner/drivers/${driverId}/approval`, {
        method: 'POST',
        body: JSON.stringify({
          action,
          assigned_vehicle_id: vidStr ? Number(vidStr) : null,
        }),
      });
      setStatusMsg(`Updated driver #${driverId} (${action}).`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const citiesByName = Object.fromEntries(cities.map((c) => [c.name, c]));
  const previewOrig = coordMode === 'preset' ? citiesByName[originCity] || cities[0] : customOrigin;
  const previewDst = coordMode === 'preset' ? citiesByName[destCity] || cities[1] : customDest;

  return (
    <div>
      <section className="hero-shell">
        <div className="hero-badge">OWNER CLEARANCE // TACTICAL HUD</div>
        <h1 className="hero-title">Owner Command Center // Tactical Glass HUD</h1>
        <p className="hero-subtitle">
          Commander: {user.username} | Live Fleet Radar, 3D Vehicle Digital Twin Diagnostics,
          Driver Verification, and Dijkstra Corridor Dispatch.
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

      <KpiDeck
        cards={[
          { label: 'Total Vehicles', value: String(kpis.total_vehicles), delta: `${kpis.fit_units} Fit Units`, accent: '#00F5D4', status_dot: '#00F5D4' },
          { label: 'Active On-Route', value: String(kpis.active_count), delta: 'Live Corridor Transit', accent: '#00F5D4', status_dot: kpis.active_count ? '#00F5D4' : '#94A3B8' },
          { label: 'Idle / Standby', value: String(kpis.idle_count), delta: 'Ready for Dispatch', accent: '#FFB703', status_dot: '#FFB703' },
          { label: 'Maintenance', value: String(kpis.maintenance_count), delta: 'Yard Hold', accent: kpis.maintenance_count ? '#FF0055' : '#00F5D4', status_dot: kpis.maintenance_count ? '#FF0055' : '#00F5D4' },
          { label: 'Pending Drivers', value: String(kpis.pending_drivers), delta: 'Verification Queue', accent: '#0EA5E9', status_dot: kpis.pending_drivers ? '#FFB703' : '#00F5D4' },
          { label: 'Open Alerts', value: String(kpis.open_alerts), delta: `${kpis.total_alerts} Total Logged`, accent: kpis.open_alerts ? '#FF0055' : '#00F5D4', status_dot: kpis.open_alerts ? '#FF0055' : '#00F5D4' },
        ]}
      />

      {openAlerts.slice(0, 3).map((al) => (
        <div key={al.id} className="tactical-alert-bar">
          <div>
            <div className="mono-font" style={{ fontSize: '0.78rem', color: '#E11D48', fontWeight: 800 }}>
              🚨 CRITICAL MAINTENANCE ALERT #{al.id} // {al.vehicle_reg_no} [{al.issue_type}]
            </div>
            <div style={{ fontSize: '0.86rem', marginTop: 2 }}>
              {al.description} <span style={{ color: '#475569', fontSize: '0.78rem' }}>— Reported by <code>{al.driver_name}</code></span>
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              type="button"
              className="btn"
              onClick={() => { setSelectedVid(al.vehicle_id); setDockTab('twin'); }}
            >
              🛸 Inspect 3D Twin
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => handleResolveAlert(al.id, al.vehicle_reg_no)}
            >
              ✅ Mark Resolved
            </button>
          </div>
        </div>
      ))}

      <div className="split-hud" style={{ marginTop: 12 }}>
        {/* Left 60% Column: Live Radar + Corridors */}
        <div>
          <div className="mono-font" style={{ fontSize: '0.80rem', letterSpacing: '0.10em', color: '#0284C7', fontWeight: 800, marginBottom: 6 }}>
            🛰️ PERSISTENT 3D FLEET RADAR &amp; LIVE CORRIDOR MAP
          </div>
          <FleetMap mode="radar" vehicles={vehicles} trips={trips} height={430} />

          <div className="mono-font" style={{ fontSize: '0.74rem', letterSpacing: '0.10em', color: '#475569', fontWeight: 700, margin: '12px 0 4px 0' }}>
            ACTIVE DISPATCH CORRIDOR TELEMETRY
          </div>
          {activeCorridors.length ? (
            activeCorridors.slice(0, 3).map((tr) => <TripProgressBar key={tr.id} trip={tr} />)
          ) : (
            <div className="glass-section">No active corridor trips in progress. Dispatch a route from the Control Dock.</div>
          )}

          <details className="glass-section" style={{ marginTop: 12 }}>
            <summary style={{ cursor: 'pointer', fontWeight: 700 }}>📋 Live Unit Telemetry Matrix ({vehicles.length})</summary>
            <div className="data-table-wrap" style={{ marginTop: 10 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Reg No</th>
                    <th>Type</th>
                    <th>Model</th>
                    <th>Driver</th>
                    <th>Status</th>
                    <th>Health</th>
                    <th>Fuel %</th>
                  </tr>
                </thead>
                <tbody>
                  {vehicles.map((v) => (
                    <tr key={v.id}>
                      <td><strong>{v.reg_no}</strong></td>
                      <td>{v.vehicle_type}</td>
                      <td>{v.model}</td>
                      <td>{v.assigned_driver || '—'}</td>
                      <td>{v.operational_status}</td>
                      <td>{v.overall_health}</td>
                      <td>{v.current_fuel_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </div>

        {/* Right 40% Column: Control Dock */}
        <div>
          <div className="mono-font" style={{ fontSize: '0.80rem', letterSpacing: '0.10em', color: '#0066FF', fontWeight: 800, marginBottom: 6 }}>
            🎛️ INTERACTIVE CONTROL DOCK
          </div>

          <div className="segmented-pills" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr 1fr' }}>
            <button type="button" className={`segmented-pill ${dockTab === 'twin' ? 'active' : ''}`} onClick={() => setDockTab('twin')}>
              3D Digital Twin
            </button>
            <button type="button" className={`segmented-pill ${dockTab === 'dispatch' ? 'active' : ''}`} onClick={() => setDockTab('dispatch')}>
              Route Dispatcher
            </button>
            <button type="button" className={`segmented-pill ${dockTab === 'drivers' ? 'active' : ''}`} onClick={() => setDockTab('drivers')}>
              Driver Approvals
            </button>
          </div>

          {dockTab === 'twin' && selectedVehicle && healthForm && (
            <div className="glass-section">
              <label className="field-label">Inspect Fleet Unit</label>
              <select
                className="arctic-select"
                style={{ marginBottom: 10 }}
                value={selectedVehicle.id}
                onChange={(e) => setSelectedVid(Number(e.target.value))}
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.reg_no} — {v.vehicle_type} [{v.overall_health}]
                  </option>
                ))}
              </select>

              <VehicleDigitalTwin3D vehicle={selectedVehicle} height={330} />

              <MLRiskBadge
                mlRisk={liveTwinRisk || selectedVehicle.ml_risk}
                title="ML PREDICTIVE BREAKDOWN RISK"
              />

              <form onSubmit={handleSaveHealth} style={{ marginTop: 12 }}>
                <div className="two-col-grid" style={{ gap: 8, marginBottom: 8 }}>
                  <div>
                    <label className="field-label">Engine</label>
                    <select className="arctic-select" value={healthForm.engine_status} onChange={(e) => setHealthForm({ ...healthForm, engine_status: e.target.value })}>
                      {['Healthy', 'Warning', 'Critical'].map((o) => <option key={o}>{o}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Brakes</label>
                    <select className="arctic-select" value={healthForm.brake_status} onChange={(e) => setHealthForm({ ...healthForm, brake_status: e.target.value })}>
                      {['Healthy', 'Warning', 'Critical'].map((o) => <option key={o}>{o}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Engine Temp (°C)</label>
                    <input type="number" step="0.5" className="arctic-input" value={healthForm.engine_temp_c} onChange={(e) => setHealthForm({ ...healthForm, engine_temp_c: Number(e.target.value) })} />
                  </div>
                  <div>
                    <label className="field-label">Battery</label>
                    <select className="arctic-select" value={healthForm.battery_status} onChange={(e) => setHealthForm({ ...healthForm, battery_status: e.target.value })}>
                      {['Healthy', 'Warning', 'Critical'].map((o) => <option key={o}>{o}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Tires</label>
                    <select className="arctic-select" value={healthForm.tire_status} onChange={(e) => setHealthForm({ ...healthForm, tire_status: e.target.value })}>
                      {['Healthy', 'Warning', 'Critical'].map((o) => <option key={o}>{o}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Odometer (KM)</label>
                    <input type="number" step="50" className="arctic-input" value={healthForm.odometer_km} onChange={(e) => setHealthForm({ ...healthForm, odometer_km: Number(e.target.value) })} />
                  </div>
                  <div>
                    <label className="field-label">Tire PSI</label>
                    <input type="number" step="1" className="arctic-input" value={healthForm.tire_psi} onChange={(e) => setHealthForm({ ...healthForm, tire_psi: Number(e.target.value) })} />
                  </div>
                  <div>
                    <label className="field-label">Fitness</label>
                    <select className="arctic-select" value={healthForm.overall_health} onChange={(e) => setHealthForm({ ...healthForm, overall_health: e.target.value })}>
                      {['Fit', 'Unfit'].map((o) => <option key={o}>{o}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Fuel ({healthForm.current_fuel_pct}%)</label>
                    <input type="range" min={0} max={100} style={{ width: '100%' }} value={healthForm.current_fuel_pct} onChange={(e) => setHealthForm({ ...healthForm, current_fuel_pct: Number(e.target.value) })} />
                  </div>
                  <div>
                    <label className="field-label">Operational Status</label>
                    <select className="arctic-select" value={healthForm.operational_status} onChange={(e) => setHealthForm({ ...healthForm, operational_status: e.target.value })}>
                      {['Active', 'Idle', 'Maintenance'].map((o) => <option key={o}>{o}</option>)}
                    </select>
                  </div>
                </div>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.82rem', marginBottom: 10 }}>
                  <input type="checkbox" checked={healthForm.clear_issue} onChange={(e) => setHealthForm({ ...healthForm, clear_issue: e.target.checked })} />
                  Resolve Open Issue Alerts for this Unit
                </label>
                <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
                  💾 Commit Diagnostics to 3D Twin
                </button>
              </form>

              <details style={{ marginTop: 12, borderTop: '1px solid #E2E8F0', paddingTop: 10 }}>
                <summary style={{ cursor: 'pointer', fontWeight: 600, fontSize: '0.86rem' }}>➕ Register New Vehicle</summary>
                <form onSubmit={handleRegisterVehicle} style={{ marginTop: 8, display: 'grid', gap: 8 }}>
                  <input className="arctic-input" required placeholder="Registration No * (e.g. KA-05-GH-4321)" value={newVeh.reg_no} onChange={(e) => setNewVeh({ ...newVeh, reg_no: e.target.value })} />
                  <input className="arctic-input" required placeholder="Model * (e.g. Volvo FH16)" value={newVeh.model} onChange={(e) => setNewVeh({ ...newVeh, model: e.target.value })} />
                  <div className="two-col-grid" style={{ gap: 8, marginBottom: 0 }}>
                    <select className="arctic-select" value={newVeh.vehicle_type} onChange={(e) => setNewVeh({ ...newVeh, vehicle_type: e.target.value })}>
                      {VEHICLE_TYPES.map((t) => <option key={t}>{t}</option>)}
                    </select>
                    <select className="arctic-select" value={newVeh.city} onChange={(e) => setNewVeh({ ...newVeh, city: e.target.value })}>
                      {cities.map((c) => <option key={c.name}>{c.name}</option>)}
                    </select>
                  </div>
                  <button type="submit" className="btn btn-primary">Register Unit</button>
                </form>
              </details>

              <details style={{ marginTop: 10, borderTop: '1px solid #E2E8F0', paddingTop: 10 }}>
                <summary style={{ cursor: 'pointer', fontWeight: 600, fontSize: '0.86rem' }}>🛠️ Maintenance Alert History ({alerts.length})</summary>
                <div className="data-table-wrap" style={{ marginTop: 8 }}>
                  <table className="data-table">
                    <thead>
                      <tr><th>ID</th><th>Unit</th><th>Issue</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                      {alerts.map((a) => (
                        <tr key={a.id}><td>#{a.id}</td><td>{a.vehicle_reg_no}</td><td>{a.issue_type}</td><td>{a.status}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </div>
          )}

          {dockTab === 'dispatch' && (
            <div className="glass-section">
              <div style={{ display: 'grid', gap: 8 }}>
                <div>
                  <label className="field-label">Approved Pilot</label>
                  <select className="arctic-select" value={dispDriverId} onChange={(e) => setDispDriverId(e.target.value)}>
                    {approvedDrivers.map((d) => (
                      <option key={d.id} value={d.id}>{d.username} (Safety {d.safety_score})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="field-label">Fit Vehicle</label>
                  <select className="arctic-select" value={dispVehicleId} onChange={(e) => setDispVehicleId(e.target.value)}>
                    {fitVehicles.map((v) => (
                      <option key={v.id} value={v.id}>{v.reg_no} — {v.model} ({v.current_fuel_pct}% Fuel)</option>
                    ))}
                  </select>
                </div>
                <div style={{ display: 'flex', gap: 12, fontSize: '0.84rem' }}>
                  <label><input type="radio" checked={coordMode === 'preset'} onChange={() => setCoordMode('preset')} /> Preset Cities</label>
                  <label><input type="radio" checked={coordMode === 'custom'} onChange={() => setCoordMode('custom')} /> Custom Lat/Lon</label>
                </div>

                {coordMode === 'preset' ? (
                  <div className="two-col-grid" style={{ gap: 8, marginBottom: 0 }}>
                    <div>
                      <label className="field-label">Origin</label>
                      <select className="arctic-select" value={originCity} onChange={(e) => setOriginCity(e.target.value)}>
                        {cities.map((c) => <option key={c.name}>{c.name}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="field-label">Destination</label>
                      <select className="arctic-select" value={destCity} onChange={(e) => setDestCity(e.target.value)}>
                        {cities.map((c) => <option key={c.name}>{c.name}</option>)}
                      </select>
                    </div>
                  </div>
                ) : (
                  <div className="two-col-grid" style={{ gap: 8, marginBottom: 0 }}>
                    <div style={{ display: 'grid', gap: 4 }}>
                      <input className="arctic-input" value={customOrigin.name} onChange={(e) => setCustomOrigin({ ...customOrigin, name: e.target.value })} placeholder="Origin Name" />
                      <input type="number" step="0.0001" className="arctic-input" value={customOrigin.lat} onChange={(e) => setCustomOrigin({ ...customOrigin, lat: Number(e.target.value) })} />
                      <input type="number" step="0.0001" className="arctic-input" value={customOrigin.lon} onChange={(e) => setCustomOrigin({ ...customOrigin, lon: Number(e.target.value) })} />
                    </div>
                    <div style={{ display: 'grid', gap: 4 }}>
                      <input className="arctic-input" value={customDest.name} onChange={(e) => setCustomDest({ ...customDest, name: e.target.value })} placeholder="Dest Name" />
                      <input type="number" step="0.0001" className="arctic-input" value={customDest.lat} onChange={(e) => setCustomDest({ ...customDest, lat: Number(e.target.value) })} />
                      <input type="number" step="0.0001" className="arctic-input" value={customDest.lon} onChange={(e) => setCustomDest({ ...customDest, lon: Number(e.target.value) })} />
                    </div>
                  </div>
                )}

                <div className="two-col-grid" style={{ gap: 8, marginBottom: 0 }}>
                  <div>
                    <label className="field-label">Cargo / Goods Preset</label>
                    <select
                      className="arctic-select"
                      value={cargoPreset}
                      onChange={(e) => {
                        const val = e.target.value;
                        setCargoPreset(val);
                        if (val !== 'Custom Cargo Item') {
                          setCargoItem(val);
                        } else {
                          setCargoItem('');
                        }
                      }}
                    >
                      {CARGO_PRESETS.map((p) => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="field-label">Load Weight (Tons)</label>
                    <input
                      type="number"
                      min={0.5}
                      max={150}
                      step={0.5}
                      className="arctic-input"
                      value={cargoWeightTons}
                      onChange={(e) => setCargoWeightTons(Number(e.target.value))}
                    />
                  </div>
                </div>
                <div>
                  <label className="field-label">Goods / Material to Transport *</label>
                  <input
                    className="arctic-input"
                    required
                    placeholder="e.g. Medical Oxygen Cylinders, Rice Bags, Auto Parts..."
                    value={cargoItem}
                    onChange={(e) => setCargoItem(e.target.value)}
                  />
                </div>
                <div className="two-col-grid" style={{ gap: 8, marginBottom: 0 }}>
                  <div>
                    <label className="field-label">Traffic Density ({trafficLevel}/10)</label>
                    <input type="range" min={1} max={10} step={0.5} style={{ width: '100%' }} value={trafficLevel} onChange={(e) => setTrafficLevel(Number(e.target.value))} />
                  </div>
                  <div>
                    <label className="field-label">Weather Condition</label>
                    <select className="arctic-select" value={weatherSeverity} onChange={(e) => setWeatherSeverity(Number(e.target.value))}>
                      <option value={0.05}>Clear Skies (5%)</option>
                      <option value={0.2}>Light Haze (20%)</option>
                      <option value={0.5}>Monsoon Rain (50%)</option>
                      <option value={0.85}>Severe Storm / Fog (85%)</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="field-label">Truck Mileage: {mileageEst} km/L</label>
                  <input type="range" min={2.5} max={7.0} step={0.25} style={{ width: '100%' }} value={mileageEst} onChange={(e) => setMileageEst(Number(e.target.value))} />
                </div>
                <div>
                  <label className="field-label">Dispatch Note</label>
                  <input className="arctic-input" value={dispatchNote} onChange={(e) => setDispatchNote(e.target.value)} />
                </div>

                {routePlan && (
                  <div style={{ background: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: 10, padding: 10 }}>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, textAlign: 'center' }}>
                      <div><div style={{ fontSize: '0.72rem', color: '#64748B' }}>DISTANCE</div><strong>{routePlan.shortest_distance_km} km</strong></div>
                      <div><div style={{ fontSize: '0.72rem', color: '#64748B' }}>FUEL BUDGET</div><strong>{routePlan.estimated_fuel_l} L</strong></div>
                      <div><div style={{ fontSize: '0.72rem', color: '#64748B' }}>BASE ETA</div><strong>{routePlan.estimated_duration_hrs} h</strong></div>
                    </div>
                    <div style={{ fontSize: '0.76rem', color: '#0369A1', marginTop: 6, textAlign: 'center' }}>
                      {routePlan.corridor_mode}
                    </div>
                    {routePlan.ml_prediction && (
                      <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px dashed #CBD5E1', fontSize: '0.78rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 6, marginBottom: 4 }}>
                          <span className="mono-font" style={{ fontWeight: 700, color: '#0F172A' }}>
                            🤖 SKLEARN FORECAST
                          </span>
                          <span
                            className="mono-font"
                            style={{
                              fontWeight: 800,
                              color:
                                routePlan.ml_prediction.dispatch_risk_level === 'High Risk'
                                  ? '#E11D48'
                                  : routePlan.ml_prediction.dispatch_risk_level === 'Moderate Risk'
                                    ? '#D97706'
                                    : '#059669',
                            }}
                          >
                            {routePlan.ml_prediction.dispatch_risk_level.toUpperCase()} ({routePlan.ml_prediction.delay_probability_pct}% Delay Prob)
                          </span>
                        </div>
                        <div style={{ color: '#334155' }}>
                          <b>ML Fuel:</b> {routePlan.ml_prediction.ml_predicted_fuel_l} L ({routePlan.ml_prediction.fuel_delta_pct >= 0 ? '+' : ''}{routePlan.ml_prediction.fuel_delta_pct}%) •{' '}
                          <b>Adj. ETA:</b> {routePlan.ml_prediction.adjusted_eta_hours} h (+{routePlan.ml_prediction.predicted_delay_hours} h)
                        </div>
                        <div style={{ color: '#475569', marginTop: 3 }}>
                          {routePlan.ml_prediction.safety_advisory}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                <button type="button" className="btn btn-primary" onClick={handleDispatch}>
                  🚀 Dispatch Trip &amp; Activate Ready-to-Go
                </button>

                {routePlan && previewOrig && previewDst && (
                  <details style={{ marginTop: 6 }}>
                    <summary style={{ cursor: 'pointer', fontSize: '0.84rem', fontWeight: 600 }}>🛰️ Corridor Route Preview</summary>
                    <div style={{ marginTop: 8 }}>
                      <FleetMap
                        mode="route"
                        height={240}
                        routeArc={{
                          origin_name: previewOrig.name,
                          origin_lat: previewOrig.lat,
                          origin_lon: previewOrig.lon,
                          dest_name: previewDst.name,
                          dest_lat: previewDst.lat,
                          dest_lon: previewDst.lon,
                          waypoints: routePlan.waypoints,
                        }}
                      />
                    </div>
                  </details>
                )}

                <details style={{ marginTop: 8, borderTop: '1px solid #E2E8F0', paddingTop: 8 }}>
                  <summary style={{ cursor: 'pointer', fontSize: '0.84rem', fontWeight: 600 }}>📋 Trip Ledger &amp; Status Control ({trips.length})</summary>
                  {trips.length > 0 && (
                    <div className="data-table-wrap" style={{ marginTop: 8, marginBottom: 8 }}>
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>ID</th>
                            <th>Driver</th>
                            <th>Route</th>
                            <th>Cargo</th>
                            <th>Wt (t)</th>
                            <th>Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {trips.slice(0, 8).map((t) => (
                            <tr key={t.id}>
                              <td>#{t.id}</td>
                              <td>{t.driver_name}</td>
                              <td>{t.origin_name}→{t.dest_name}</td>
                              <td>{t.cargo_item || 'General Freight'}</td>
                              <td>{t.cargo_weight_tons || '—'}</td>
                              <td>{t.trip_status}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  {actionTrips.length > 0 && (
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr auto auto', gap: 6, marginTop: 8 }}>
                      <select className="arctic-select" value={selTripId} onChange={(e) => setSelTripId(e.target.value)}>
                        {actionTrips.map((t) => (
                          <option key={t.id} value={t.id}>#{t.id} {t.driver_name} ({t.origin_name}→{t.dest_name})</option>
                        ))}
                      </select>
                      <select className="arctic-select" value={newTripStatus} onChange={(e) => setNewTripStatus(e.target.value)}>
                        {['In_Progress', 'Completed', 'Hold'].map((s) => <option key={s}>{s}</option>)}
                      </select>
                      <button type="button" className="btn" onClick={handleUpdateTripStatus}>Update</button>
                    </div>
                  )}
                </details>
              </div>
            </div>
          )}

          {dockTab === 'drivers' && (
            <div style={{ display: 'grid', gap: 10 }}>
              {drivers.map((drv) => {
                const borderCol = drv.approval_status === 'approved' ? '#059669' : drv.approval_status === 'pending' ? '#D97706' : '#E11D48';
                return (
                  <div key={drv.id} className="glass-section" style={{ borderColor: borderCol, marginBottom: 0 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <div>
                        <strong>{drv.username}</strong>{' '}
                        <span style={{ color: '#475569', fontSize: '0.78rem' }}>{drv.email}</span>
                      </div>
                      <span className="mono-font" style={{ padding: '2px 8px', borderRadius: 6, fontSize: '0.70rem', fontWeight: 700, color: borderCol, border: `1px solid ${borderCol}` }}>
                        {drv.approval_status.toUpperCase()}
                      </span>
                    </div>
                    <div style={{ marginTop: 6, color: '#334155', fontSize: '0.79rem', lineHeight: 1.45 }}>
                      <b>Lic:</b> {drv.license_no || 'N/A'} ({drv.license_type || 'N/A'}) • <b>Exp:</b> {drv.license_expiry || 'N/A'}<br />
                      <b>Exp Yrs:</b> {drv.experience_years} • <b>Req Unit:</b> {drv.requested_vehicle_no || 'Any'} • <b>Safety:</b> {drv.safety_score}
                    </div>
                    <select
                      className="arctic-select"
                      style={{ margin: '8px 0' }}
                      value={driverVehMap[drv.id] ?? ''}
                      onChange={(e) => setDriverVehMap({ ...driverVehMap, [drv.id]: e.target.value })}
                    >
                      <option value="">— Unassigned —</option>
                      {vehicles.map((v) => (
                        <option key={v.id} value={v.id}>{v.reg_no} ({v.overall_health})</option>
                      ))}
                    </select>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 6 }}>
                      <button type="button" className="btn btn-primary" onClick={() => handleDriverAction(drv.id, 'approve')}>✅ Approve</button>
                      <button type="button" className="btn" onClick={() => handleDriverAction(drv.id, 'assign')}>🔗 Assign</button>
                      <button type="button" className="btn btn-danger" onClick={() => handleDriverAction(drv.id, 'reject')}>❌ Reject</button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <Footer />
    </div>
  );
}
