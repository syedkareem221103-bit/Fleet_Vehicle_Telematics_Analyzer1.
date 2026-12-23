import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useDatasets } from '../context/DatasetContext';
import DataTable from '../components/DataTable';
import DatasetSidebar from '../components/DatasetSidebar';
import FleetMap from '../components/FleetMap';
import KpiDeck from '../components/KpiDeck';
import PlotlyChart from '../components/PlotlyChart';
import TelematicsGuard from '../components/TelematicsGuard';

export default function FleetOverview() {
  const { catalog } = useDatasets();
  const [vehicle, setVehicle] = useState('All Vehicles');
  const [currency, setCurrency] = useState('₹');
  const [fuelCost, setFuelCost] = useState(95.0);
  const [data, setData] = useState(null);

  const fetchOverview = useCallback(async () => {
    const qs = new URLSearchParams({
      vehicle,
      currency,
      fuel_cost: String(fuelCost),
    });
    const res = await apiRequest(`/api/datasets/analytics/overview?${qs}`);
    setData(res);
  }, [vehicle, currency, fuelCost]);

  useEffect(() => {
    fetchOverview().catch(() => {});
  }, [fetchOverview, catalog.active_dataset_id]);

  return (
    <div className="app-body-row">
      <DatasetSidebar currentView="overview" onDatasetChanged={() => setVehicle('All Vehicles')}>
        <h4 style={{ margin: '0 0 8px 0' }}>⚙ Fleet &amp; Cost Filters</h4>
        <div style={{ display: 'grid', gap: 10 }}>
          <div>
            <label className="field-label">Select Vehicle</label>
            <select className="arctic-select" value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
              <option value="All Vehicles">All Vehicles</option>
              {(data?.vehicles || []).map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </div>
          <div>
            <label className="field-label">Currency Symbol</label>
            <select
              className="arctic-select"
              value={currency}
              onChange={(e) => {
                setCurrency(e.target.value);
                setFuelCost(e.target.value === '₹' ? 95.0 : 3.8);
              }}
            >
              <option value="₹">₹</option>
              <option value="$">$</option>
            </select>
          </div>
          <div>
            <label className="field-label">Fuel Cost per Liter ({currency})</label>
            <input type="number" min={1} max={500} className="arctic-input" value={fuelCost} onChange={(e) => setFuelCost(Number(e.target.value) || 1)} />
          </div>
        </div>
      </DatasetSidebar>

      <main className="app-main-content">
        <section className="hero-shell">
          <div className="hero-badge">TELEMETRY ANALYTICS // OVERVIEW</div>
          <h1 className="hero-title">Historical Fleet Overview // Telemetry Observatory</h1>
          <p className="hero-subtitle">
            Comprehensive monitoring of historical or custom uploaded GPS telemetry,
            fuel spend, speeds, anomalies, and risk profiles.
          </p>
        </section>

        {!data ? (
          <div className="glass-section">Loading telemetry observatory...</div>
        ) : data.guarded ? (
          <TelematicsGuard dataset={data.dataset} />
        ) : (
          <>
            <KpiDeck
              cards={[
                { label: 'Tracked Vehicles', value: String(data.kpis.tracked_vehicles), delta: `${data.kpis.telemetry_pings.toLocaleString()} Telemetry Pings`, accent: '#00F5D4' },
                { label: 'Distance (KM)', value: data.kpis.total_distance.toLocaleString(), delta: vehicle, accent: '#7B2CBF' },
                { label: 'Total Fuel Spend', value: `${currency}${data.kpis.fuel_spend.toLocaleString()}`, delta: `${data.kpis.fuel_used.toLocaleString()} L @ ${currency}${fuelCost}/L`, accent: '#FFB703' },
                { label: 'Fuel Spike Anomalies', value: String(data.kpis.anomalies_count), delta: `Avg Speed ${data.kpis.avg_speed} KM/H`, accent: data.kpis.anomalies_count ? '#FF0055' : '#00F5D4' },
              ]}
            />

            <h3>🗺 Fleet GPS Telemetry Distribution</h3>
            <FleetMap mode="points" points={data.map_points} pointColor="#7B2CBF" valueKey="fuel_consumption_rate" valueLabel="Fuel Consumption Rate" height={380} />

            <div className="two-col-grid" style={{ marginTop: 14 }}>
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.vehicle_counts.map((r) => r.Vehicle), y: data.vehicle_counts.map((r) => r.Records), marker: { color: '#0284C7' } }]}
                layout={{ title: 'Telemetry Records per Vehicle' }}
              />
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.distance_by_vehicle.map((r) => r.Vehicle_ID), y: data.distance_by_vehicle.map((r) => r.Distance_KM), marker: { color: '#0066FF' } }]}
                layout={{ title: 'Distance Travelled by Vehicle' }}
              />
            </div>

            <h3>🚨 Abnormal Fuel Spike Detection (IsolationForest)</h3>
            <DataTable rows={data.anomalies} emptyMessage="No abnormal fuel consumption spikes detected." />

            <h3>🏆 Driver Performance Ranking</h3>
            <DataTable rows={data.driver_ranking} />

            {data.risk_values?.length > 0 && (
              <>
                <h3>⚠ Risk Score Distribution</h3>
                <PlotlyChart
                  height={320}
                  data={[{ type: 'histogram', x: data.risk_values, nbinsx: 30, marker: { color: '#D97706' } }]}
                  layout={{ title: 'Risk Score Distribution', xaxis: { title: 'Risk Score' }, yaxis: { title: 'Count' } }}
                />
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
