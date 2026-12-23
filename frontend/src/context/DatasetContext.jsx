import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';

const DatasetContext = createContext(null);

export function DatasetProvider({ children }) {
  const [catalog, setCatalog] = useState({
    datasets: [],
    active_dataset_id: '__default__',
    active_dataset: null,
  });
  const [flashMessage, setFlashMessage] = useState(null);
  const [loadingDatasets, setLoadingDatasets] = useState(false);

  const loadCatalog = useCallback(async () => {
    try {
      const data = await apiRequest('/api/datasets');
      setCatalog(data);
      return data;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  const selectDataset = async (datasetId) => {
    setLoadingDatasets(true);
    try {
      const data = await apiRequest('/api/datasets/select', {
        method: 'POST',
        body: JSON.stringify({ dataset_id: datasetId }),
      });
      setCatalog(data);
      return data;
    } finally {
      setLoadingDatasets(false);
    }
  };

  const uploadDataset = async (file) => {
    setLoadingDatasets(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const data = await apiRequest('/api/datasets/upload', {
        method: 'POST',
        body: fd,
      });
      setCatalog(data);
      setFlashMessage({ type: 'success', text: data.message || 'Dataset uploaded & activated.' });
      return data;
    } finally {
      setLoadingDatasets(false);
    }
  };

  const deleteDataset = async (datasetId) => {
    setLoadingDatasets(true);
    try {
      const data = await apiRequest(`/api/datasets/${encodeURIComponent(datasetId)}`, {
        method: 'DELETE',
      });
      setCatalog(data);
      setFlashMessage({ type: 'success', text: data.message || 'Dataset deleted.' });
      return data;
    } finally {
      setLoadingDatasets(false);
    }
  };

  const overrideMode = async (datasetId, mode) => {
    setLoadingDatasets(true);
    try {
      const data = await apiRequest(`/api/datasets/${encodeURIComponent(datasetId)}/mode`, {
        method: 'POST',
        body: JSON.stringify({ mode }),
      });
      setCatalog(data);
      return data;
    } finally {
      setLoadingDatasets(false);
    }
  };

  const saveSchemaMapping = async (datasetId, colMap) => {
    setLoadingDatasets(true);
    try {
      const res = await apiRequest(`/api/datasets/${encodeURIComponent(datasetId)}/mapping`, {
        method: 'POST',
        body: JSON.stringify({ col_map: colMap }),
      });
      if (res.catalog) setCatalog(res.catalog);
      setFlashMessage({ type: 'success', text: 'Column mapping saved.' });
      return res.catalog;
    } finally {
      setLoadingDatasets(false);
    }
  };

  return (
    <DatasetContext.Provider
      value={{
        catalog,
        loadingDatasets,
        flashMessage,
        setFlashMessage,
        loadCatalog,
        selectDataset,
        uploadDataset,
        deleteDataset,
        overrideMode,
        saveSchemaMapping,
      }}
    >
      {children}
    </DatasetContext.Provider>
  );
}

export function useDatasets() {
  return useContext(DatasetContext);
}
