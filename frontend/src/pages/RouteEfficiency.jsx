import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useDatasets } from '../context/DatasetContext';
import DataTable from '../components/DataTable';
import DatasetSidebar from '../components/DatasetSidebar';
import FleetMap from '../components/FleetMap';
import KpiDeck from '../components/KpiDeck';
import PlotlyChart from '../components/PlotlyChart';
import TelematicsGuard from '../components/TelematicsGuard';

export default function RouteEfficiency() {
  const { catalog } = useDatasets();
  const [vehicle, setVehicle] = useState('All Vehicles');
  const [devThreshold, setDevThreshold] = useState(10);
  const [currency, setCurrency] = useState('₹');
  const [fuelCost, setFuelCost] = useState(95.0);
  const [data, setData] = useState(null);

  const fetchRoutes = useCallback(async () => {
    const qs = new URLSearchParams({
      vehicle,
      deviation_threshold: String(devThreshold),
      currency,
      fuel_cost: String(fuelCost),
    });
    const res = await apiRequest(`/api/datasets/analytics/routes?${qs}`);
    setData(res);
  }, [vehicle, devThreshold, currency, fuelCost]);

  useEffect(() => {
    fetchRoutes().catch(() => {});
  }, [fetchRoutes, catalog.active_dataset_id]);

  return (
    <div className="app-body-row">
      <DatasetSidebar currentView="routes" onDatasetChanged={() => setVehicle('All Vehicles')}>
        <h4 style={{ margin: '0 0 8px 0' }}>⚙️ Route &amp; Cost Controls</h4>
        <div style={{ display: 'grid', gap: 10 }}>
          <div>
            <label className="field-label">Select Vehicle</label>
            <select className="arctic-select" value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
              <option value="All Vehicles">All Vehicles</option>
              {(data?.vehicles || []).map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </div>
          <div>
            <label className="field-label">Route Deviation Threshold: {devThreshold} KM</label>
            <input type="range" min={1} max={50} style={{ width: '100%' }} value={devThreshold} onChange={(e) => setDevThreshold(Number(e.target.value))} />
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
          <div className="hero-badge">TELEMETRY ANALYTICS // ROUTING &amp; DETOUR</div>
          <h1 className="hero-title">Route Efficiency &amp; Detour Analytics // Spatial Corridors</h1>
          <p className="hero-subtitle">
            Analyze route performance, Actual-vs-Straight-Line Detour Ratios,
            route deviations, and financial detour losses.
          </p>
        </section>

        {!data ? (
          <div className="glass-section">Computing route efficiency analytics...</div>
        ) : data.guarded ? (
          <TelematicsGuard dataset={data.dataset} />
        ) : (
          <>
            <KpiDeck
              cards={[
                { label: 'Total Distance', value: `${data.kpis.total_distance.toLocaleString()} KM`, delta: vehicle, accent: '#00F5D4' },
                { label: 'Avg Detour Ratio', value: `${data.kpis.avg_detour}x`, delta: 'Actual / Straight-Line', accent: '#7B2CBF' },
                { label: 'Est. Detour Cost', value: `${currency}${data.kpis.detour_cost_total.toLocaleString()}`, delta: `@ ${currency}${fuelCost.toFixed(2)}/L`, accent: '#FF0055' },
                { label: 'Avg Efficiency', value: String(data.kpis.avg_efficiency), delta: `Avg Speed ${data.kpis.avg_speed} KM/H`, accent: '#FFB703' },
              ]}
            />

            <h3>🗺️ Fleet Route Density Map</h3>
            <FleetMap mode="points" points={data.map_points} pointColor="#00F5D4" valueKey="Distance_KM" valueLabel="Segment Distance (KM)" height={380} />

            <h3>📐 Route Detour Ratio Analysis</h3>
            <DataTable rows={data.detour_table} />

            <h3>🏆 Distance Travelled Ranking</h3>
            <DataTable rows={data.distance_ranking} />

            <div className="two-col-grid" style={{ marginTop: 14 }}>
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.distance_ranking.map((r) => r.Vehicle_ID), y: data.distance_ranking.map((r) => r.Route_Efficiency), marker: { color: '#0284C7' } }]}
                layout={{ title: 'Vehicle Route Efficiency' }}
              />
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.distance_ranking.map((r) => r.Vehicle_ID), y: data.distance_ranking.map((r) => r.Total_Distance), marker: { color: '#0066FF' } }]}
                layout={{ title: 'Distance Covered by Vehicle' }}
              />
            </div>

            <div className="two-col-grid">
              <PlotlyChart
                height={330}
                data={[{ type: 'scatter', mode: 'markers', x: data.distance_ranking.map((r) => r.Fuel_Used), y: data.distance_ranking.map((r) => r.Total_Distance), text: data.distance_ranking.map((r) => r.Vehicle_ID), marker: { size: 11, color: '#6D28D9' } }]}
                layout={{ title: 'Fuel vs Distance', xaxis: { title: 'Fuel Used' }, yaxis: { title: 'Total Distance' } }}
              />
              <PlotlyChart
                height={330}
                data={[{ type: 'pie', hole: 0.35, labels: data.distance_ranking.slice(0, 10).map((r) => r.Vehicle_ID), values: data.distance_ranking.slice(0, 10).map((r) => r.Route_Efficiency) }]}
                layout={{ title: 'Top 10 Route Efficiency Share' }}
              />
            </div>

            <h3>🚨 Route Deviation Detection</h3>
            <DataTable rows={data.deviations} emptyMessage="No high route deviations detected." />

            <h3>📅 Route Activity Timeline</h3>
            <PlotlyChart
              height={320}
              data={[{ type: 'scatter', mode: 'lines+markers', x: data.timeline.map((r) => r.Date), y: data.timeline.map((r) => r.Distance_KM), line: { color: '#0284C7', width: 2.5 } }]}
              layout={{ title: 'Daily Fleet Distance', xaxis: { title: 'Date' }, yaxis: { title: 'Distance (KM)' } }}
            />

            {data.top_vehicle && data.bottom_vehicle && (
              <div className="two-col-grid" style={{ marginTop: 14 }}>
                <div className="glass-section" style={{ borderColor: '#059669', background: '#ECFDF5' }}>
                  🏆 <strong>Best Route:</strong> {data.top_vehicle.Vehicle_ID} — Efficiency {data.top_vehicle.Route_Efficiency}
                </div>
                <div className="glass-section" style={{ borderColor: '#E11D48', background: '#FFF1F2' }}>
                  🚨 <strong>Lowest Efficiency:</strong> {data.bottom_vehicle.Vehicle_ID} — Efficiency {data.bottom_vehicle.Route_Efficiency}
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
