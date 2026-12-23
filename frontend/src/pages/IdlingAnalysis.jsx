import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useDatasets } from '../context/DatasetContext';
import DataTable from '../components/DataTable';
import DatasetSidebar from '../components/DatasetSidebar';
import FleetMap from '../components/FleetMap';
import KpiDeck from '../components/KpiDeck';
import PlotlyChart from '../components/PlotlyChart';
import TelematicsGuard from '../components/TelematicsGuard';

export default function IdlingAnalysis() {
  const { catalog } = useDatasets();

  const [vehicle, setVehicle] = useState('All Vehicles');
  const [fuelThreshold, setFuelThreshold] = useState(0.5);
  const [speedLimit, setSpeedLimit] = useState(5);
  const [currency, setCurrency] = useState('₹');
  const [fuelCost, setFuelCost] = useState(95.0);
  const [data, setData] = useState(null);

  const fetchIdling = useCallback(async () => {
    const qs = new URLSearchParams({
      vehicle,
      fuel_threshold: String(fuelThreshold),
      speed_limit: String(speedLimit),
      currency,
      fuel_cost: String(fuelCost),
    });
    const res = await apiRequest(`/api/datasets/analytics/idling?${qs}`);
    setData(res);
  }, [vehicle, fuelThreshold, speedLimit, currency, fuelCost]);

  useEffect(() => {
    fetchIdling().catch(() => {});
  }, [fetchIdling, catalog.active_dataset_id]);

  const handleCurrencyChange = (nextCur) => {
    setCurrency(nextCur);
    setFuelCost(nextCur === '₹' ? 95.0 : 3.8);
  };

  return (
    <div className="app-body-row">
      <DatasetSidebar currentView="idling" onDatasetChanged={() => setVehicle('All Vehicles')}>
        <h4 style={{ margin: '0 0 8px 0' }}>⚙️ Idling &amp; Financial Controls</h4>
        <div style={{ display: 'grid', gap: 10 }}>
          <div>
            <label className="field-label">Select Vehicle</label>
            <select className="arctic-select" value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
              <option value="All Vehicles">All Vehicles</option>
              {(data?.vehicles || []).map((v) => (
                <option key={v} value={v}>{v}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Fuel Consumption Threshold: {fuelThreshold} L</label>
            <input type="range" min={0.1} max={5.0} step={0.1} style={{ width: '100%' }} value={fuelThreshold} onChange={(e) => setFuelThreshold(Number(e.target.value))} />
          </div>
          <div>
            <label className="field-label">Idling Speed Limit: {speedLimit} KM/H</label>
            <input type="range" min={0} max={10} step={1} style={{ width: '100%' }} value={speedLimit} onChange={(e) => setSpeedLimit(Number(e.target.value))} />
          </div>
          <div>
            <label className="field-label">Currency Symbol</label>
            <select className="arctic-select" value={currency} onChange={(e) => handleCurrencyChange(e.target.value)}>
              <option value="₹">₹</option>
              <option value="$">$</option>
            </select>
          </div>
          <div>
            <label className="field-label">Fuel Cost per Liter ({currency})</label>
            <input type="number" min={1} max={500} step={1} className="arctic-input" value={fuelCost} onChange={(e) => setFuelCost(Number(e.target.value) || 1)} />
          </div>
        </div>
      </DatasetSidebar>

      <main className="app-main-content">
        <section className="hero-shell">
          <div className="hero-badge">TELEMETRY ANALYTICS // IDLING &amp; COST</div>
          <h1 className="hero-title">Fleet Idling Analysis // Fuel &amp; Financial Loss Telemetry</h1>
          <p className="hero-subtitle">
            Distinguish short operational stops from excessive idling, cluster recurring hotspots,
            quantify financial waste, and flag fuel anomalies.
          </p>
        </section>

        {!data ? (
          <div className="glass-section">Computing vectorized idling analytics...</div>
        ) : data.guarded ? (
          <TelematicsGuard dataset={data.dataset} />
        ) : (
          <>
            <KpiDeck
              cards={[
                {
                  label: 'Total Idling Events',
                  value: data.kpis.total_idling_events.toLocaleString(),
                  delta: `Short (<3m): ${data.kpis.short_stops} | Excessive (>5m): ${data.kpis.excessive_stops}`,
                  accent: '#FF0055',
                },
                {
                  label: 'Fuel Wasted',
                  value: `${data.kpis.total_fuel_wasted.toLocaleString()} L`,
                  delta: `Speed ≤ ${speedLimit} KM/H`,
                  accent: '#FFB703',
                },
                {
                  label: 'Financial Loss',
                  value: `${currency}${data.kpis.total_financial_loss.toLocaleString()}`,
                  delta: `@ ${currency}${fuelCost.toFixed(2)}/L`,
                  accent: '#FF0055',
                },
                {
                  label: 'Excessive Idling (>5m)',
                  value: data.kpis.excessive_stops.toLocaleString(),
                  delta: 'Actionable Waste Events',
                  accent: '#7B2CBF',
                },
              ]}
            />

            <h3>🗺️ Idling Hotspots Map</h3>
            {data.map_points.length ? (
              <FleetMap
                mode="points"
                points={data.map_points}
                pointColor="#FF0055"
                valueKey="Fuel_Wasted"
                valueLabel="Fuel Wasted (L)"
                height={380}
              />
            ) : (
              <div className="glass-section">No idling locations detected under current thresholds.</div>
            )}

            <h3>📍 Top Recurring Idling Hotspot Clusters (KMeans)</h3>
            <DataTable rows={data.hotspot_clusters} emptyMessage="No recurring idling clusters detected." />

            <h3>⏱️ Stop Duration Breakdown (&lt;3 min Operational vs &gt;5 min Excessive)</h3>
            {data.tier_breakdown.length > 0 && (
              <div className="two-col-grid">
                <DataTable rows={data.tier_breakdown} />
                <PlotlyChart
                  height={310}
                  data={[
                    {
                      type: 'pie',
                      hole: 0.4,
                      labels: data.tier_breakdown.map((r) => r.Idle_Tier),
                      values: data.tier_breakdown.map((r) => r.Fuel_Wasted_L),
                    },
                  ]}
                  layout={{ title: 'Fuel Waste by Idling Duration Tier' }}
                />
              </div>
            )}

            <h3>🏆 Vehicle Fuel &amp; Financial Waste Ranking</h3>
            <DataTable rows={data.vehicle_ranking} />

            <div className="two-col-grid" style={{ marginTop: 14 }}>
              <PlotlyChart
                height={340}
                data={[
                  {
                    type: 'bar',
                    x: data.vehicle_ranking.map((r) => r.Vehicle_ID),
                    y: data.vehicle_ranking.map((r) => r.Financial_Loss),
                    marker: { color: '#E11D48' },
                  },
                ]}
                layout={{ title: `Financial Loss Due To Idling (${currency})`, xaxis: { title: 'Vehicle' }, yaxis: { title: currency } }}
              />
              <PlotlyChart
                height={340}
                data={[
                  {
                    type: 'scatter',
                    mode: 'markers',
                    x: data.timeline_events.map((r) => r.timestamp),
                    y: data.timeline_events.map((r) => r.fuel_consumption_rate),
                    text: data.timeline_events.map((r) => `${r.Vehicle_ID} (${r.Idle_Tier})`),
                    marker: { color: '#D97706', size: 7, opacity: 0.78 },
                  },
                ]}
                layout={{ title: 'Idling Events Over Time', xaxis: { title: 'Timestamp' }, yaxis: { title: 'Fuel Rate' } }}
              />
            </div>

            <h3>🚨 Fuel Spike Anomaly Detection (IsolationForest)</h3>
            {data.anomalies_count > 0 ? (
              <>
                <div className="glass-section" style={{ borderColor: '#D97706', background: '#FFFBEB' }}>
                  Detected <strong>{data.anomalies_count}</strong> abnormal fuel spikes (Estimated Impact:{' '}
                  <strong>{currency}{data.anomalies_impact.toLocaleString()}</strong>).
                </div>
                <DataTable rows={data.anomalies} />
              </>
            ) : (
              <div className="glass-section" style={{ borderColor: '#059669' }}>
                No abnormal fuel spikes flagged by IsolationForest.
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
