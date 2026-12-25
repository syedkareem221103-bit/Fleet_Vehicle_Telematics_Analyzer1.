import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { useDatasets } from '../context/DatasetContext';
import DataTable from '../components/DataTable';
import DatasetSidebar from '../components/DatasetSidebar';
import FleetMap from '../components/FleetMap';
import KpiDeck from '../components/KpiDeck';
import PlotlyChart from '../components/PlotlyChart';

function renderInsightSpec(spec) {
  if (!spec) return null;
  if (spec.kind === 'bar_metric') {
    return (
      <PlotlyChart
        height={330}
        data={[
          {
            type: 'bar',
            x: spec.records.map((r) => r[spec.x_key]),
            y: spec.records.map((r) => r[spec.y_key]),
            text: spec.records.map((r) => `${r.Records} rec`),
            marker: { color: '#0284C7' },
          },
        ]}
        layout={{ title: spec.title, xaxis: { title: spec.x_key }, yaxis: { title: spec.y_key } }}
      />
    );
  }
  if (spec.kind === 'bar_count') {
    return (
      <PlotlyChart
        height={330}
        data={[
          {
            type: 'bar',
            x: spec.records.map((r) => r[spec.x_key]),
            y: spec.records.map((r) => r[spec.y_key]),
            marker: { color: '#0066FF' },
          },
        ]}
        layout={{ title: spec.title, xaxis: { title: spec.x_key }, yaxis: { title: 'Count' } }}
      />
    );
  }
  if (spec.kind === 'line_trend') {
    return (
      <PlotlyChart
        height={330}
        data={[
          {
            type: 'scatter',
            mode: 'lines+markers',
            x: spec.records.map((r) => r[spec.x_key]),
            y: spec.records.map((r) => r[spec.y_key]),
            line: { color: '#0284C7', width: 2.5 },
          },
        ]}
        layout={{ title: spec.title, yaxis: { title: spec.y_key } }}
      />
    );
  }
  if (spec.kind === 'histogram') {
    return (
      <PlotlyChart
        height={330}
        data={[{ type: 'histogram', x: spec.values, nbinsx: 24, marker: { color: '#0284C7' } }]}
        layout={{ title: spec.title, xaxis: { title: spec.x_key }, yaxis: { title: 'Count' } }}
      />
    );
  }
  if (spec.kind === 'donut') {
    return (
      <PlotlyChart
        height={330}
        data={[
          {
            type: 'pie',
            hole: 0.42,
            labels: spec.records.map((r) => r[spec.name_key]),
            values: spec.records.map((r) => r[spec.value_key]),
          },
        ]}
        layout={{ title: spec.title }}
      />
    );
  }
  if (spec.kind === 'heatmap') {
    return (
      <PlotlyChart
        height={330}
        data={[
          {
            type: 'heatmap',
            z: spec.matrix,
            x: spec.labels,
            y: spec.labels,
            colorscale: 'Blues',
          },
        ]}
        layout={{ title: spec.title }}
      />
    );
  }
  if (spec.kind === 'box') {
    return (
      <PlotlyChart
        height={330}
        data={spec.groups.map((g) => ({ type: 'box', name: g.name, y: g.values }))}
        layout={{ title: spec.title, yaxis: { title: spec.y_key } }}
      />
    );
  }
  return null;
}

export default function DatasetExplorer() {
  const { catalog } = useDatasets();
  const navigate = useNavigate();

  const [cat1Val, setCat1Val] = useState('All');
  const [cat2Val, setCat2Val] = useState('All');
  const [numMin, setNumMin] = useState('');
  const [numMax, setNumMax] = useState('');
  const [dateStart, setDateStart] = useState('');
  const [dateEnd, setDateEnd] = useState('');

  const [data, setData] = useState(null);
  const [aiInsights, setAiInsights] = useState(null);
  const [quickAnswer, setQuickAnswer] = useState(null);
  const [askingAi, setAskingAi] = useState(false);
  const [activeTab, setActiveTab] = useState('profile');

  // Custom chart builder state
  const [builder, setBuilder] = useState({
    chart_type: 'Bar',
    x_col: '',
    y_col: 'Record Count',
    agg_mode: 'Sum',
    color_col: 'None',
  });
  const [customChart, setCustomChart] = useState(null);

  const resetFilters = () => {
    setCat1Val('All');
    setCat2Val('All');
    setNumMin('');
    setNumMax('');
    setDateStart('');
    setDateEnd('');
  };

  const fetchExplorer = useCallback(async () => {
    const qs = new URLSearchParams();
    if (cat1Val && cat1Val !== 'All') qs.set('cat1_val', cat1Val);
    if (cat2Val && cat2Val !== 'All') qs.set('cat2_val', cat2Val);
    if (numMin !== '') qs.set('num_min', numMin);
    if (numMax !== '') qs.set('num_max', numMax);
    if (dateStart) qs.set('date_start', dateStart);
    if (dateEnd) qs.set('date_end', dateEnd);

    const res = await apiRequest(`/api/datasets/explorer?${qs}`);
    setData(res);

    setBuilder((prev) => {
      const cols = res.columns || [];
      const xValid = cols.includes(prev.x_col)
        ? prev.x_col
        : res.primary_cat || res.time_col || cols[0] || '';
      const yOpts = ['Record Count', ...(res.numeric_cols || [])];
      const yValid = yOpts.includes(prev.y_col)
        ? prev.y_col
        : res.primary_numeric || 'Record Count';
      const cOpts = ['None', ...(res.categorical_cols || []), ...(res.numeric_cols || []).slice(0, 3)];
      const cValid = cOpts.includes(prev.color_col) ? prev.color_col : 'None';
      return { ...prev, x_col: xValid, y_col: yValid, color_col: cValid };
    });
  }, [cat1Val, cat2Val, numMin, numMax, dateStart, dateEnd]);

  useEffect(() => {
    fetchExplorer().catch(() => {});
  }, [fetchExplorer, catalog.active_dataset_id]);

  useEffect(() => {
    setQuickAnswer(null);
    apiRequest('/api/ai/dataset-insights')
      .then((res) => setAiInsights(res))
      .catch(() => setAiInsights(null));
  }, [catalog.active_dataset_id]);

  const askInlineQuestion = async (question) => {
    setAskingAi(true);
    try {
      const res = await apiRequest('/api/ai/chat', {
        method: 'POST',
        body: JSON.stringify({ question }),
      });
      setQuickAnswer({ question, answer: res.answer, engine: res.engine_label });
    } catch (err) {
      setQuickAnswer({ question, answer: err.message, engine: 'Error' });
    } finally {
      setAskingAi(false);
    }
  };

  useEffect(() => {
    if (!builder.x_col || !data) return;
    apiRequest('/api/datasets/explorer/custom-chart', {
      method: 'POST',
      body: JSON.stringify({
        ...builder,
        cat1_val: cat1Val === 'All' ? null : cat1Val,
        cat2_val: cat2Val === 'All' ? null : cat2Val,
        num_min: numMin === '' ? null : Number(numMin),
        num_max: numMax === '' ? null : Number(numMax),
        date_start: dateStart || null,
        date_end: dateEnd || null,
      }),
    })
      .then((res) => setCustomChart(res))
      .catch(() => setCustomChart(null));
  }, [builder, data, cat1Val, cat2Val, numMin, numMax, dateStart, dateEnd]);

  return (
    <div className="app-body-row">
      <DatasetSidebar currentView="explorer" onDatasetChanged={resetFilters}>
        <h4 style={{ margin: '0 0 8px 0' }}>🎛️ Dynamic Dataset Filters</h4>
        <div style={{ display: 'grid', gap: 10 }}>
          {(data?.filter_options || []).map((fo, i) => (
            <div key={fo.column}>
              <label className="field-label">Filter by {fo.column}</label>
              <select
                className="arctic-select"
                value={i === 0 ? cat1Val : cat2Val}
                onChange={(e) => (i === 0 ? setCat1Val(e.target.value) : setCat2Val(e.target.value))}
              >
                <option value="All">All</option>
                {fo.options.map((opt) => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            </div>
          ))}

          {data?.num_bounds && (
            <div>
              <label className="field-label">{data.num_bounds.column} Range</label>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                <input
                  type="number"
                  className="arctic-input"
                  placeholder={`Min (${data.num_bounds.min})`}
                  value={numMin}
                  onChange={(e) => setNumMin(e.target.value)}
                />
                <input
                  type="number"
                  className="arctic-input"
                  placeholder={`Max (${data.num_bounds.max})`}
                  value={numMax}
                  onChange={(e) => setNumMax(e.target.value)}
                />
              </div>
            </div>
          )}

          {data?.date_bounds && (
            <div>
              <label className="field-label">{data.date_bounds.column} Dates</label>
              <div style={{ display: 'grid', gap: 6 }}>
                <input
                  type="date"
                  className="arctic-input"
                  value={dateStart}
                  min={data.date_bounds.min}
                  max={data.date_bounds.max}
                  onChange={(e) => setDateStart(e.target.value)}
                />
                <input
                  type="date"
                  className="arctic-input"
                  value={dateEnd}
                  min={data.date_bounds.min}
                  max={data.date_bounds.max}
                  onChange={(e) => setDateEnd(e.target.value)}
                />
              </div>
            </div>
          )}

          {(cat1Val !== 'All' || cat2Val !== 'All' || numMin !== '' || numMax !== '' || dateStart || dateEnd) && (
            <button type="button" className="btn" onClick={resetFilters}>
              ↺ Reset Filters
            </button>
          )}
        </div>
      </DatasetSidebar>

      <main className="app-main-content">
        {!data ? (
          <div className="glass-section">Profiling dataset schema and computing insights...</div>
        ) : (
          <>
            <section className="hero-shell">
              <div className="hero-badge">{data.domain_label.toUpperCase()} // DYNAMIC STUDIO</div>
              <h1 className="hero-title">Dataset Explorer // {data.entry.name}</h1>
              <p className="hero-subtitle">
                Auto-Detected Domain: {data.domain_label} • {data.filtered_count.toLocaleString()} / {data.row_count.toLocaleString()} records × {data.col_count} columns • Dynamic KPIs, custom chart builder, correlations &amp; outliers.
              </p>
            </section>

            {data.entry?.mode_info?.mode === 'telematics' && (
              <div className="glass-section" style={{ background: '#F0F9FF' }}>
                <div style={{ marginBottom: 8, fontSize: '0.88rem' }}>
                  <strong>🚛 Telematics CSV Selected (<code>{data.entry.name}</code>)</strong> — Explore raw columns below or jump straight to a Fleet Telematics view:
                </div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <button type="button" className="btn" onClick={() => navigate('/idling')}>⛽ Idling Analysis</button>
                  <button type="button" className="btn" onClick={() => navigate('/scorecard')}>🏆 Driver Scorecard</button>
                  <button type="button" className="btn" onClick={() => navigate('/routes')}>🛣️ Route Efficiency</button>
                  <button type="button" className="btn" onClick={() => navigate('/overview')}>📊 Fleet Overview</button>
                </div>
              </div>
            )}

            {data.filtered_count === 0 ? (
              <div className="glass-section">No rows match the current filters. Reset a filter in the sidebar.</div>
            ) : (
              <>
                <KpiDeck cards={data.kpis} />

                {aiInsights && (
                  <div className="glass-section" style={{ borderLeft: '4px solid #0284C7', background: 'rgba(240, 249, 255, 0.72)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 6 }}>
                      <div className="mono-font" style={{ fontSize: '0.78rem', fontWeight: 800, color: '#0284C7' }}>
                        ✨ DYNAMIC AI DATASET BRIEF // {aiInsights.domain_label.toUpperCase()}
                      </div>
                      <span className="mono-font" style={{ fontSize: '0.72rem', color: '#0369A1', fontWeight: 700 }}>
                        {aiInsights.engine_label}
                      </span>
                    </div>
                    <p style={{ margin: '0 0 8px 0', color: '#0F172A', fontSize: '0.9rem', fontWeight: 500 }}>
                      {aiInsights.executive_summary}
                    </p>
                    {aiInsights.key_findings?.length > 0 && (
                      <ul style={{ margin: '0 0 8px 18px', padding: 0, color: '#334155', fontSize: '0.84rem' }}>
                        {aiInsights.key_findings.map((f, i) => <li key={i}>{f}</li>)}
                      </ul>
                    )}
                    {aiInsights.recommendations?.length > 0 && (
                      <div style={{ fontSize: '0.8rem', color: '#0369A1', marginBottom: 8 }}>
                        <strong>Recommended Next Step:</strong> {aiInsights.recommendations.join(' • ')}
                      </div>
                    )}
                    {aiInsights.suggested_questions?.length > 0 && (
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {aiInsights.suggested_questions.map((q, i) => (
                          <button
                            key={i}
                            type="button"
                            className="copilot-chip"
                            disabled={askingAi}
                            onClick={() => askInlineQuestion(q)}
                          >
                            ✨ {q}
                          </button>
                        ))}
                      </div>
                    )}
                    {quickAnswer && (
                      <div style={{ marginTop: 10, padding: 10, borderRadius: 8, background: '#FFFFFF', border: '1px solid #CBD5E1', fontSize: '0.83rem' }}>
                        <div style={{ fontWeight: 700, color: '#0284C7', marginBottom: 4 }}>Q: {quickAnswer.question}</div>
                        <div style={{ whiteSpace: 'pre-wrap', color: '#0F172A' }}>{quickAnswer.answer}</div>
                      </div>
                    )}
                  </div>
                )}

                <h3>📈 Automated Dataset Insights</h3>
                <div className="two-col-grid">
                  {renderInsightSpec(data.charts.chart1)}
                  {renderInsightSpec(data.charts.chart2)}
                </div>
                <div className="two-col-grid">
                  {renderInsightSpec(data.charts.chart3)}
                  {renderInsightSpec(data.charts.chart4)}
                </div>

                <h3>🎨 Interactive Custom Chart Builder</h3>
                <div className="glass-section">
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 10, marginBottom: 12 }}>
                    <div>
                      <label className="field-label">Chart Type</label>
                      <select className="arctic-select" value={builder.chart_type} onChange={(e) => setBuilder({ ...builder, chart_type: e.target.value })}>
                        {['Bar', 'Line', 'Scatter', 'Box', 'Pie', 'Histogram'].map((t) => <option key={t}>{t}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="field-label">X-Axis / Group By</label>
                      <select className="arctic-select" value={builder.x_col} onChange={(e) => setBuilder({ ...builder, x_col: e.target.value })}>
                        {data.columns.map((c) => <option key={c}>{c}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="field-label">Y-Axis / Metric</label>
                      <select className="arctic-select" value={builder.y_col} onChange={(e) => setBuilder({ ...builder, y_col: e.target.value })}>
                        <option value="Record Count">Record Count</option>
                        {data.numeric_cols.map((c) => <option key={c}>{c}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="field-label">Aggregation</label>
                      <select className="arctic-select" value={builder.agg_mode} onChange={(e) => setBuilder({ ...builder, agg_mode: e.target.value })}>
                        {['Sum', 'Mean', 'Median', 'Max', 'Count', 'Raw Points'].map((m) => <option key={m}>{m}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="field-label">Color / Breakdown</label>
                      <select className="arctic-select" value={builder.color_col} onChange={(e) => setBuilder({ ...builder, color_col: e.target.value })}>
                        <option value="None">None</option>
                        {data.categorical_cols.map((c) => <option key={c}>{c}</option>)}
                      </select>
                    </div>
                  </div>
                  {customChart && !customChart.empty && (
                    <PlotlyChart
                      height={360}
                      data={customChart.traces}
                      layout={{
                        title: customChart.title,
                        xaxis: customChart.x_title ? { title: customChart.x_title } : undefined,
                        yaxis: customChart.y_title ? { title: customChart.y_title } : undefined,
                      }}
                    />
                  )}
                </div>

                {data.geo_pair && data.geo_points?.length > 0 && (
                  <>
                    <h3>🗺️ Spatial Distribution ({data.geo_pair[0]}, {data.geo_pair[1]})</h3>
                    <FleetMap
                      mode="points"
                      points={data.geo_points}
                      pointColor="#0284C7"
                      valueKey="metric"
                      valueLabel={data.primary_numeric || 'Point'}
                      height={360}
                    />
                  </>
                )}

                <h3>🚨 Statistical Outlier &amp; Peak Record Scanner</h3>
                {data.anomalies_count > 0 ? (
                  <>
                    <div className="glass-section" style={{ background: '#F0F9FF' }}>
                      Highlighted <strong>{data.anomalies_count}</strong> standout / outlier records across{' '}
                      <code>{data.scan_cols.join(', ')}</code> (IsolationForest + Z-Score).
                    </div>
                    <DataTable rows={data.anomalies} />
                  </>
                ) : (
                  <div className="glass-section">No extreme statistical outliers detected across numeric columns.</div>
                )}

                <div style={{ marginTop: 18 }}>
                  <div className="segmented-pills">
                    <button type="button" className={`segmented-pill ${activeTab === 'profile' ? 'active' : ''}`} onClick={() => setActiveTab('profile')}>
                      🧬 Column Schema Profile
                    </button>
                    <button type="button" className={`segmented-pill ${activeTab === 'stats' ? 'active' : ''}`} onClick={() => setActiveTab('stats')}>
                      📊 Summary Statistics
                    </button>
                    <button type="button" className={`segmented-pill ${activeTab === 'data' ? 'active' : ''}`} onClick={() => setActiveTab('data')}>
                      📋 Explore &amp; Download Data
                    </button>
                  </div>

                  {activeTab === 'profile' && <DataTable rows={data.column_summary} />}
                  {activeTab === 'stats' && <DataTable rows={data.stats_summary} />}
                  {activeTab === 'data' && (
                    <div>
                      <div style={{ marginBottom: 10 }}>
                        <a
                          href="/api/datasets/explorer/download"
                          className="btn btn-primary"
                          style={{ textDecoration: 'none' }}
                        >
                          ⬇️ Download Dataset CSV
                        </a>
                      </div>
                      <DataTable rows={data.preview_rows} />
                    </div>
                  )}
                </div>
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
