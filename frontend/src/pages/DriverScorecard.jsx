import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useDatasets } from '../context/DatasetContext';
import DataTable from '../components/DataTable';
import DatasetSidebar from '../components/DatasetSidebar';
import KpiDeck from '../components/KpiDeck';
import PlotlyChart from '../components/PlotlyChart';
import TelematicsGuard from '../components/TelematicsGuard';

export default function DriverScorecard() {
  const { catalog } = useDatasets();
  const [driver, setDriver] = useState('All Drivers');
  const [compareDriver, setCompareDriver] = useState('');
  const [currency, setCurrency] = useState('₹');
  const [fuelCost, setFuelCost] = useState(95.0);
  const [data, setData] = useState(null);

  const fetchScorecard = useCallback(async () => {
    const qs = new URLSearchParams({
      driver,
      currency,
      fuel_cost: String(fuelCost),
    });
    const res = await apiRequest(`/api/datasets/analytics/scorecard?${qs}`);
    setData(res);
    if (!res.guarded && res.drivers?.length) {
      setCompareDriver((prev) => (res.drivers.includes(prev) ? prev : res.drivers[0]));
    }
  }, [driver, currency, fuelCost]);

  useEffect(() => {
    fetchScorecard().catch(() => {});
  }, [fetchScorecard, catalog.active_dataset_id]);

  const compareRow =
    data?.all_drivers?.find((r) => r.Vehicle_ID === compareDriver) || data?.all_drivers?.[0];

  return (
    <div className="app-body-row">
      <DatasetSidebar currentView="scorecard" onDatasetChanged={() => setDriver('All Drivers')}>
        <h4 style={{ margin: '0 0 8px 0' }}>⚙ Driver &amp; Cost Controls</h4>
        <div style={{ display: 'grid', gap: 10 }}>
          <div>
            <label className="field-label">Choose Driver / Vehicle</label>
            <select className="arctic-select" value={driver} onChange={(e) => setDriver(e.target.value)}>
              <option value="All Drivers">All Drivers</option>
              {(data?.drivers || []).map((d) => <option key={d} value={d}>{d}</option>)}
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
          <div className="hero-badge">TELEMETRY ANALYTICS // SCORECARD</div>
          <h1 className="hero-title">Driver Performance Scorecard // Safety &amp; Eco-Driving Index</h1>
          <p className="hero-subtitle">
            Analyze driver efficiency, safety ratings, fuel economy, and financial spend rankings.
          </p>
        </section>

        {!data ? (
          <div className="glass-section">Computing driver performance scorecard...</div>
        ) : data.guarded ? (
          <TelematicsGuard dataset={data.dataset} />
        ) : (
          <>
            <KpiDeck
              cards={[
                { label: 'Top Performer', value: data.kpis.top_performer, delta: `Score: ${data.kpis.top_score}`, accent: '#00F5D4' },
                { label: 'Avg Performance', value: String(data.kpis.avg_score), delta: `${data.kpis.drivers_evaluated} Drivers Evaluated`, accent: '#7B2CBF' },
                { label: 'Avg Safety Score', value: String(data.kpis.avg_safety), delta: 'Fleet Risk Adjusted', accent: '#00F5D4' },
                { label: 'Avg Fuel Efficiency', value: String(data.kpis.avg_fuel_efficiency), delta: `Total Spend ${currency}${data.kpis.total_spend.toLocaleString()}`, accent: '#FFB703' },
              ]}
            />

            <h3>🏆 Driver Leaderboard</h3>
            <DataTable
              rows={data.leaderboard}
              columns={['Rank', 'Vehicle_ID', 'Performance_Score', 'Safety_Score', 'Fuel_Efficiency_Score', 'Driver_Behavior', 'Fuel_Spend']}
            />

            <div className="two-col-grid" style={{ marginTop: 14 }}>
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.all_drivers.map((r) => r.Vehicle_ID), y: data.all_drivers.map((r) => r.Performance_Score), marker: { color: '#0284C7' } }]}
                layout={{ title: 'Driver Performance Scores' }}
              />
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.all_drivers.map((r) => r.Vehicle_ID), y: data.all_drivers.map((r) => r.Safety_Score), marker: { color: '#059669' } }]}
                layout={{ title: 'Safety Score Analysis' }}
              />
            </div>

            <div className="two-col-grid">
              <PlotlyChart
                height={330}
                data={[{ type: 'bar', x: data.all_drivers.map((r) => r.Vehicle_ID), y: data.all_drivers.map((r) => r.Fuel_Efficiency_Score), marker: { color: '#D97706' } }]}
                layout={{ title: 'Fuel Efficiency Ranking' }}
              />
              <PlotlyChart
                height={330}
                data={[
                  {
                    type: 'scatter',
                    mode: 'markers',
                    x: data.all_drivers.map((r) => r.Fuel_Usage),
                    y: data.all_drivers.map((r) => r.Safety_Score),
                    text: data.all_drivers.map((r) => r.Vehicle_ID),
                    marker: { size: 12, color: '#6D28D9' },
                  },
                ]}
                layout={{ title: 'Fuel Usage vs Safety', xaxis: { title: 'Fuel Usage' }, yaxis: { title: 'Safety Score' } }}
              />
            </div>

            {compareRow && (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <h3 style={{ margin: 0 }}>🎯 Driver Radar Comparison</h3>
                  <select className="arctic-select" style={{ width: 220 }} value={compareDriver} onChange={(e) => setCompareDriver(e.target.value)}>
                    {data.drivers.map((d) => <option key={d} value={d}>{d}</option>)}
                  </select>
                </div>
                <PlotlyChart
                  height={360}
                  data={[
                    {
                      type: 'scatterpolar',
                      r: [
                        compareRow.Performance_Score,
                        compareRow.Safety_Score,
                        compareRow.Fuel_Efficiency_Score,
                        compareRow.Driver_Behavior,
                        compareRow.Performance_Score,
                      ],
                      theta: ['Performance', 'Safety', 'Fuel Efficiency', 'Behavior', 'Performance'],
                      fill: 'toself',
                      line: { color: '#0284C7' },
                    },
                  ]}
                  layout={{ title: `Performance Radar — ${compareRow.Vehicle_ID}` }}
                />
              </div>
            )}

            <div className="two-col-grid" style={{ marginTop: 14 }}>
              <div>
                <h3>🥇 Top 10 Drivers</h3>
                <DataTable rows={data.top_10} columns={['Rank', 'Vehicle_ID', 'Performance_Score', 'Safety_Score']} />
              </div>
              <div>
                <h3>🚨 Drivers Requiring Attention</h3>
                <DataTable rows={data.bottom_5} columns={['Rank', 'Vehicle_ID', 'Performance_Score', 'Risk_Score']} />
              </div>
            </div>

            {data.best_driver && data.worst_driver && (
              <div className="two-col-grid" style={{ marginTop: 14 }}>
                <div className="glass-section" style={{ borderColor: '#059669', background: '#ECFDF5' }}>
                  🏆 <strong>Best Driver:</strong> {data.best_driver.Vehicle_ID} | Performance: {data.best_driver.Performance_Score} | Safety: {data.best_driver.Safety_Score}
                </div>
                <div className="glass-section" style={{ borderColor: '#E11D48', background: '#FFF1F2' }}>
                  🚨 <strong>Needs Coaching:</strong> {data.worst_driver.Vehicle_ID} | Performance: {data.worst_driver.Performance_Score} | Risk: {data.worst_driver.Risk_Score}
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
