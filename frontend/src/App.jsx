import React from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { DatasetProvider } from './context/DatasetContext';
import TopNavbar from './components/TopNavbar';
import FleetCopilot from './components/FleetCopilot';
import LandingPortal from './pages/LandingPortal';
import OwnerDashboard from './pages/OwnerDashboard';
import DriverDashboard from './pages/DriverDashboard';
import IdlingAnalysis from './pages/IdlingAnalysis';
import DriverScorecard from './pages/DriverScorecard';
import RouteEfficiency from './pages/RouteEfficiency';
import FleetOverview from './pages/FleetOverview';
import DatasetExplorer from './pages/DatasetExplorer';

const SIDEBAR_ROUTES = new Set(['/idling', '/scorecard', '/routes', '/overview', '/explorer']);

function AppLayout() {
  const location = useLocation();
  const hasSidebar = SIDEBAR_ROUTES.has(location.pathname);

  const routesNode = (
    <Routes>
      <Route path="/" element={<LandingPortal />} />
      <Route path="/owner" element={<OwnerDashboard />} />
      <Route path="/driver" element={<DriverDashboard />} />
      <Route path="/idling" element={<IdlingAnalysis />} />
      <Route path="/scorecard" element={<DriverScorecard />} />
      <Route path="/routes" element={<RouteEfficiency />} />
      <Route path="/overview" element={<FleetOverview />} />
      <Route path="/explorer" element={<DatasetExplorer />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );

  return (
    <div className="app-shell">
      <TopNavbar />
      {hasSidebar ? (
        routesNode
      ) : (
        <div className="app-body-row">
          <main className="app-main-content">{routesNode}</main>
        </div>
      )}
      <FleetCopilot />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <DatasetProvider>
          <AppLayout />
        </DatasetProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
