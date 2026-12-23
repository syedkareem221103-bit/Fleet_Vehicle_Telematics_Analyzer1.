import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, SlidersHorizontal, Trash2, UploadCloud } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useDatasets } from '../context/DatasetContext';

export default function DatasetSidebar({ currentView = 'telematics', onDatasetChanged, children }) {
  const {
    catalog,
    loadingDatasets,
    flashMessage,
    setFlashMessage,
    selectDataset,
    uploadDataset,
    deleteDataset,
    overrideMode,
    saveSchemaMapping,
  } = useDatasets();

  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const [mobileOpen, setMobileOpen] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [schemaInfo, setSchemaInfo] = useState(null);
  const [colMapDraft, setColMapDraft] = useState(null);

  const activeDs = catalog.active_dataset;
  const activeId = catalog.active_dataset_id;
  const modeInfo = activeDs?.mode_info || { mode: 'telematics', auto_mode: 'telematics', override: 'auto' };

  useEffect(() => {
    if (!activeDs || activeDs.is_default || modeInfo.mode !== 'telematics') {
      setSchemaInfo(null);
      return;
    }
    apiRequest(`/api/datasets/schema-preview/${encodeURIComponent(activeDs.id)}`)
      .then((data) => {
        setSchemaInfo(data);
        setColMapDraft(data.active_map);
      })
      .catch(() => setSchemaInfo(null));
  }, [activeDs, modeInfo.mode]);

  const handleSelect = async (e) => {
    const newId = e.target.value;
    setErrorMsg('');
    try {
      const updated = await selectDataset(newId);
      const chosenMode = updated?.active_dataset?.mode_info?.mode;
      if (chosenMode === 'generic' && currentView !== 'explorer') {
        navigate('/explorer');
      } else if (onDatasetChanged) {
        onDatasetChanged(updated);
      }
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleDelete = async () => {
    if (!activeDs || !activeDs.deletable) return;
    setErrorMsg('');
    try {
      const updated = await deleteDataset(activeDs.id);
      if (onDatasetChanged) onDatasetChanged(updated);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleUploadChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg('');
    try {
      const updated = await uploadDataset(file);
      if (fileInputRef.current) fileInputRef.current.value = '';
      if (updated?.uploaded_mode === 'generic' && currentView !== 'explorer') {
        navigate('/explorer');
      } else if (onDatasetChanged) {
        onDatasetChanged(updated);
      }
    } catch (err) {
      setErrorMsg(err.message);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleModeOverride = async (e) => {
    if (!activeDs) return;
    setErrorMsg('');
    try {
      const updated = await overrideMode(activeDs.id, e.target.value);
      const newMode = updated?.active_dataset?.mode_info?.mode;
      if (newMode === 'generic' && currentView !== 'explorer') {
        navigate('/explorer');
      } else if (onDatasetChanged) {
        onDatasetChanged(updated);
      }
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleSaveMap = async (e) => {
    e.preventDefault();
    if (!activeDs || !colMapDraft) return;
    try {
      const updated = await saveSchemaMapping(activeDs.id, colMapDraft);
      if (onDatasetChanged) onDatasetChanged(updated);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const modeBadge =
    modeInfo.mode === 'telematics'
      ? '🚛 Telematics Mode'
      : modeInfo.has_geo
        ? '🗺️ Geo Tabular Mode'
        : '📊 General CSV Mode';

  return (
    <>
      <div style={{ padding: '0 12px 8px 12px' }} className="mobile-sidebar-toggle">
        <button
          type="button"
          className="btn"
          style={{ width: '100%' }}
          onClick={() => setMobileOpen(!mobileOpen)}
        >
          <SlidersHorizontal size={15} /> {mobileOpen ? 'Hide Dataset & Filters Sidebar' : 'Show Dataset & Filters Sidebar'}
        </button>
      </div>

      <aside className={`dataset-sidebar ${mobileOpen ? '' : 'mobile-collapsed'}`}>
        <h3 className="sidebar-section-title">📂 Dataset &amp; Telemetry Source</h3>

        {flashMessage && (
          <div
            style={{
              background: '#D1FAE5',
              color: '#065F46',
              padding: '8px 10px',
              borderRadius: 8,
              fontSize: '0.8rem',
              marginBottom: 10,
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: 6,
            }}
          >
            <span>{flashMessage.text}</span>
            <button
              type="button"
              onClick={() => setFlashMessage(null)}
              style={{ border: 'none', background: 'transparent', cursor: 'pointer', fontWeight: 700 }}
            >
              ×
            </button>
          </div>
        )}

        {errorMsg && (
          <div
            style={{
              background: '#FFE4E6',
              color: '#9F1239',
              padding: '8px 10px',
              borderRadius: 8,
              fontSize: '0.8rem',
              marginBottom: 10,
            }}
          >
            {errorMsg}
          </div>
        )}

        <label className="field-label">Change / Select Dataset</label>
        <select
          className="arctic-select"
          value={activeId}
          onChange={handleSelect}
          disabled={loadingDatasets}
          style={{ marginBottom: 8 }}
        >
          {(catalog.datasets || []).map((ds) => (
            <option key={ds.id} value={ds.id}>
              {ds.label}
            </option>
          ))}
        </select>

        {activeDs && (
          <div style={{ fontSize: '0.78rem', color: '#475569', marginBottom: 10, lineHeight: 1.45 }}>
            <strong>{modeBadge}</strong> • <code>{activeDs.name}</code>
            <br />
            {activeDs.size_str} • {activeDs.is_default ? 'Protected Default' : 'Removable'}
          </div>
        )}

        {activeDs?.deletable ? (
          <button
            type="button"
            className="btn btn-danger"
            style={{ width: '100%', marginBottom: 12 }}
            disabled={loadingDatasets}
            onClick={handleDelete}
          >
            <Trash2 size={14} /> Delete Selected Dataset
          </button>
        ) : (
          <button
            type="button"
            className="btn"
            style={{ width: '100%', marginBottom: 12 }}
            disabled
            title="Switch to any custom or uploaded dataset above to delete it."
          >
            <Lock size={14} /> Default Dataset (Protected)
          </button>
        )}

        <label className="field-label">Upload / Add CSV Dataset</label>
        <div
          className="sidebar-upload-zone"
          onClick={() => fileInputRef.current?.click()}
          style={{ marginBottom: 12 }}
        >
          <UploadCloud size={20} style={{ color: '#0284C7', marginBottom: 4 }} />
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: '#0F172A' }}>
            {loadingDatasets ? 'Processing...' : 'Browse CSV File'}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#64748B' }}>
            Telematics → Fleet Analytics • Any CSV → Dataset Explorer
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            style={{ display: 'none' }}
            onChange={handleUploadChange}
          />
        </div>

        {activeDs && !activeDs.is_default && (
          <details style={{ marginBottom: 12, border: '1px solid #E2E8F0', borderRadius: 10, padding: '8px 10px' }}>
            <summary style={{ cursor: 'pointer', fontSize: '0.82rem', fontWeight: 600, color: '#0F172A' }}>
              ⚙️ Dataset Mode Override
            </summary>
            <div style={{ marginTop: 8 }}>
              <select
                className="arctic-select"
                value={modeInfo.override || 'auto'}
                onChange={handleModeOverride}
              >
                <option value="auto">Auto-Detect ({modeInfo.auto_mode})</option>
                <option value="telematics">🚛 Force Telematics Mode</option>
                <option value="generic">📊 Force General CSV Explorer</option>
              </select>
            </div>
          </details>
        )}

        {schemaInfo && schemaInfo.needs_mapper && colMapDraft && (
          <details style={{ marginBottom: 12, border: '1px solid #E2E8F0', borderRadius: 10, padding: '8px 10px' }}>
            <summary style={{ cursor: 'pointer', fontSize: '0.82rem', fontWeight: 600, color: '#0F172A' }}>
              🧭 Schema Mapper
            </summary>
            <form onSubmit={handleSaveMap} style={{ marginTop: 8, display: 'grid', gap: 6 }}>
              {[
                { key: 'lat', label: 'Latitude *' },
                { key: 'lon', label: 'Longitude *' },
                { key: 'timestamp', label: 'Timestamp' },
                { key: 'fuel', label: 'Fuel Rate' },
                { key: 'speed', label: 'Speed' },
                { key: 'vehicle_id', label: 'Vehicle ID' },
              ].map((fld) => (
                <div key={fld.key}>
                  <label className="field-label">{fld.label}</label>
                  <select
                    className="arctic-select"
                    value={colMapDraft[fld.key] || ''}
                    onChange={(e) => setColMapDraft({ ...colMapDraft, [fld.key]: e.target.value || null })}
                  >
                    {!fld.label.includes('*') && <option value="">(None / Auto)</option>}
                    {schemaInfo.columns.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
              ))}
              <button type="submit" className="btn btn-primary" style={{ marginTop: 4 }}>
                Apply Mapping
              </button>
            </form>
          </details>
        )}

        {children && (
          <div style={{ borderTop: '1px solid #E2E8F0', paddingTop: 12, marginTop: 4 }}>
            {children}
          </div>
        )}
      </aside>
    </>
  );
}
