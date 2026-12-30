import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ChevronDown, KeyRound, LogOut, Search, UserPlus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import PasswordInput from './PasswordInput';
import ProfileEditor from './ProfileEditor';

const INDIAN_STATES = [
  'Karnataka',
  'Maharashtra',
  'Tamil Nadu',
  'Telangana',
  'Kerala',
  'Andhra Pradesh',
  'Delhi',
  'Gujarat',
  'Rajasthan',
  'Other',
];

export default function TopNavbar() {
  const { user, demoMode, login, loginDemo, signupOwner, signupDriver, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const navRef = useRef(null);

  const [openMenu, setOpenMenu] = useState(null); // 'nav' | 'signin' | 'signup' | 'profile' | null
  const [profileModalOpen, setProfileModalOpen] = useState(false);
  const [signinTab, setSigninTab] = useState('owner');
  const [signupTab, setSignupTab] = useState('driver');

  const [searchQ, setSearchQ] = useState('');
  const [searchRes, setSearchRes] = useState(null);

  const [authError, setAuthError] = useState('');
  const [authSuccess, setAuthSuccess] = useState('');
  const [busy, setBusy] = useState(false);

  // Forms state
  const [ownerIn, setOwnerIn] = useState({ id: '', pw: '' });
  const [drvIn, setDrvIn] = useState({ id: '', pw: '' });
  const [ownerUp, setOwnerUp] = useState({
    username: '',
    email: '',
    phone: '',
    fleet_name: '',
    country: 'India',
    state: 'Karnataka',
    password: '',
  });
  const [drvUp, setDrvUp] = useState({
    username: '',
    email: '',
    phone: '',
    country: 'India',
    state: 'Karnataka',
    license_no: '',
    license_type: 'HMV',
    license_expiry: '2029-12-31',
    experience_years: 3,
    requested_vehicle_no: 'Any Available Vehicle',
    password: '',
  });
  const [vehOpts, setVehOpts] = useState([]);

  useEffect(() => {
    setOpenMenu(null);
    setAuthError('');
    setAuthSuccess('');
  }, [location.pathname]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (navRef.current && !navRef.current.contains(e.target)) {
        setOpenMenu(null);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  useEffect(() => {
    if (openMenu === 'signup' && vehOpts.length === 0) {
      apiRequest('/api/fleet/overview')
        .then((d) => setVehOpts((d.vehicles || []).map((v) => v.reg_no)))
        .catch(() => {});
    }
  }, [openMenu, vehOpts.length]);

  useEffect(() => {
    const q = searchQ.trim();
    if (!q) {
      setSearchRes(null);
      return undefined;
    }
    const timer = setTimeout(() => {
      apiRequest(`/api/fleet/search?q=${encodeURIComponent(q)}`)
        .then((data) => setSearchRes(data))
        .catch(() => setSearchRes(null));
    }, 180);
    return () => clearTimeout(timer);
  }, [searchQ]);

  const dashboardTarget = user
    ? user.role === 'owner'
      ? '/owner'
      : '/driver'
    : '/';

  const handleDemo = async (mode, routeTo) => {
    setBusy(true);
    setAuthError('');
    try {
      await loginDemo(mode);
      setOpenMenu(null);
      navigate(routeTo);
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleOwnerLogin = async (e) => {
    e.preventDefault();
    setBusy(true);
    setAuthError('');
    try {
      await login(ownerIn.id, ownerIn.pw, 'owner');
      setOpenMenu(null);
      navigate('/owner');
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDriverLogin = async (e) => {
    e.preventDefault();
    setBusy(true);
    setAuthError('');
    try {
      await login(drvIn.id, drvIn.pw, 'driver');
      setOpenMenu(null);
      navigate('/driver');
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleOwnerSignup = async (e) => {
    e.preventDefault();
    setBusy(true);
    setAuthError('');
    setAuthSuccess('');
    try {
      const res = await signupOwner(ownerUp);
      setAuthSuccess(
        `Owner account "${res.user.username}" created! Switch to Sign In → Owner Login.`
      );
      setOwnerUp({
        username: '',
        email: '',
        phone: '',
        fleet_name: '',
        country: 'India',
        state: 'Karnataka',
        password: '',
      });
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDriverSignup = async (e) => {
    e.preventDefault();
    setBusy(true);
    setAuthError('');
    setAuthSuccess('');
    try {
      const res = await signupDriver({
        ...drvUp,
        requested_vehicle_no:
          drvUp.requested_vehicle_no === 'Any Available Vehicle'
            ? ''
            : drvUp.requested_vehicle_no,
      });
      setAuthSuccess(
        `Driver "${res.user.username}" registered (pending approval). Sign in under Driver Login.`
      );
      setDrvUp((prev) => ({ ...prev, username: '', email: '', phone: '', license_no: '', password: '' }));
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div ref={navRef}>
      <header className="sticky-top-navbar">
        <div className="navbar-inner">
          <div className="navbar-left">
            <Link to="/" className="nav-logo-link">
              <img src="/assets/logo_nav.png?v=3" alt="Fleet Vehicle Telematics Analyzer" className="nav-logo-img" />
            </Link>

            <button
              type="button"
              className={`nav-btn ${location.pathname === dashboardTarget ? 'active' : ''}`}
              onClick={() => navigate(dashboardTarget)}
            >
              {user ? (user.role === 'owner' ? '🛰️ Dashboard' : '🚚 Dashboard') : '🛸 Dashboard'}
            </button>

            <div className="popover-anchor">
              <button
                type="button"
                className={`nav-btn ${
                  ['/idling', '/routes', '/overview', '/scorecard', '/explorer'].includes(location.pathname)
                    ? 'active'
                    : ''
                }`}
                onClick={() => setOpenMenu(openMenu === 'nav' ? null : 'nav')}
              >
                ⛽ Idling <ChevronDown size={14} />
              </button>
              {openMenu === 'nav' && (
                <div className="popover-card left-aligned">
                  <Link to="/" className={`dropdown-link ${location.pathname === '/' ? 'active' : ''}`}>
                    🛸 Command Portal
                  </Link>
                  {user?.role === 'owner' && (
                    <Link to="/owner" className={`dropdown-link ${location.pathname === '/owner' ? 'active' : ''}`}>
                      🛰️ Owner HUD
                    </Link>
                  )}
                  {user?.role === 'driver' && (
                    <Link to="/driver" className={`dropdown-link ${location.pathname === '/driver' ? 'active' : ''}`}>
                      🚚 Driver Cockpit
                    </Link>
                  )}
                  <hr style={{ border: 'none', borderTop: '1px solid #E2E8F0', margin: '6px 0' }} />
                  <Link to="/idling" className={`dropdown-link ${location.pathname === '/idling' ? 'active' : ''}`}>
                    ⛽ Idling Analysis
                  </Link>
                  <Link to="/routes" className={`dropdown-link ${location.pathname === '/routes' ? 'active' : ''}`}>
                    🛣️ Route Efficiency
                  </Link>
                  <Link to="/overview" className={`dropdown-link ${location.pathname === '/overview' ? 'active' : ''}`}>
                    📊 Fleet Overview
                  </Link>
                  <Link to="/scorecard" className={`dropdown-link ${location.pathname === '/scorecard' ? 'active' : ''}`}>
                    🏆 Driver Scorecard
                  </Link>
                  <Link to="/explorer" className={`dropdown-link ${location.pathname === '/explorer' ? 'active' : ''}`}>
                    🔬 Dataset Explorer
                  </Link>
                </div>
              )}
            </div>
          </div>

          <div className="navbar-right">
            <div className="nav-search-wrap">
              <Search size={15} className="nav-search-icon" />
              <input
                type="text"
                className="nav-search-input"
                placeholder="Search vehicles, routes, drivers..."
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
              />
            </div>

            {user ? (
              <>
                <div className="popover-anchor">
                  <button
                    type="button"
                    className="nav-btn"
                    onClick={() => setOpenMenu(openMenu === 'profile' ? null : 'profile')}
                  >
                    ● {user.username} <ChevronDown size={14} />
                  </button>
                  {openMenu === 'profile' && (
                    <div className="popover-card">
                      <div style={{ fontSize: '0.85rem', marginBottom: 10 }}>
                        <strong>{user.username}</strong>{' '}
                        <span className="mono-font" style={{ color: '#0284C7', fontSize: '0.75rem' }}>
                          ({user.role.toUpperCase()})
                        </span>
                        <div style={{ color: '#475569', fontSize: '0.78rem', marginTop: 2 }}>
                          {user.email} • {user.state}, {user.country}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-primary"
                        style={{ width: '100%', marginBottom: 6 }}
                        onClick={() => navigate(user.role === 'owner' ? '/owner' : '/driver')}
                      >
                        🚀 Open Cockpit
                      </button>
                      <button
                        type="button"
                        className="btn"
                        style={{ width: '100%', marginBottom: 6 }}
                        onClick={() => {
                          setOpenMenu(null);
                          setProfileModalOpen(true);
                        }}
                      >
                        ✏️ Edit Profile
                      </button>
                      <button
                        type="button"
                        className="btn"
                        style={{ width: '100%' }}
                        onClick={() => navigate('/')}
                      >
                        🛸 Command Portal
                      </button>
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  className="nav-btn"
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                >
                  <LogOut size={14} /> Sign Out
                </button>
              </>
            ) : (
              <>
                <div className="popover-anchor">
                  <button
                    type="button"
                    className="nav-btn"
                    onClick={() => {
                      setAuthError('');
                      setAuthSuccess('');
                      setOpenMenu(openMenu === 'signin' ? null : 'signin');
                    }}
                  >
                    <KeyRound size={14} /> Sign In <ChevronDown size={14} />
                  </button>
                  {openMenu === 'signin' && (
                    <div className="popover-card auth-modal-card">
                      <div className="segmented-pills" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr' }}>
                        <button
                          type="button"
                          className={`segmented-pill ${signinTab === 'owner' ? 'active' : ''}`}
                          onClick={() => { setSigninTab('owner'); setAuthError(''); }}
                        >
                          🛰️ Owner Login
                        </button>
                        <button
                          type="button"
                          className={`segmented-pill ${signinTab === 'driver' ? 'active' : ''}`}
                          onClick={() => { setSigninTab('driver'); setAuthError(''); }}
                        >
                          🚚 Driver Login
                        </button>
                      </div>

                      {authError && (
                        <div style={{ background: '#FFE4E6', color: '#9F1239', padding: '7px 10px', borderRadius: 8, fontSize: '0.8rem', marginBottom: 8 }}>
                          {authError}
                        </div>
                      )}

                      {signinTab === 'owner' ? (
                        <div>
                          {demoMode && (
                            <button
                              type="button"
                              className="btn btn-primary"
                              style={{ width: '100%', marginBottom: 10 }}
                              disabled={busy}
                              onClick={() => handleDemo('owner', '/owner')}
                            >
                              ⚡ One-Click Owner Demo
                            </button>
                          )}
                          <form onSubmit={handleOwnerLogin}>
                            <label className="field-label">Owner Email or Username</label>
                            <input
                              className="arctic-input"
                              style={{ marginBottom: 8 }}
                              placeholder="Email or username"
                              value={ownerIn.id}
                              onChange={(e) => setOwnerIn({ ...ownerIn, id: e.target.value })}
                              required
                            />
                            <label className="field-label">Password</label>
                            <PasswordInput
                              key="owner-in-pw"
                              wrapperStyle={{ marginBottom: 10 }}
                              placeholder="Password"
                              autoComplete="current-password"
                              value={ownerIn.pw}
                              onChange={(e) => setOwnerIn({ ...ownerIn, pw: e.target.value })}
                              required
                            />
                            <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={busy}>
                              Sign In as Owner
                            </button>
                          </form>
                          {demoMode && (
                            <div style={{ fontSize: '0.74rem', color: '#64748B', marginTop: 8 }}>
                              Demo access active via one-click button (<code>owner@fleetos.in</code>).
                            </div>
                          )}
                        </div>
                      ) : (
                        <div>
                          {demoMode && (
                            <div className="two-col-grid" style={{ gap: 8, marginBottom: 10 }}>
                              <button
                                type="button"
                                className="btn btn-primary"
                                disabled={busy}
                                onClick={() => handleDemo('driver_approved', '/driver')}
                              >
                                🟢 Approved Demo
                              </button>
                              <button
                                type="button"
                                className="btn"
                                disabled={busy}
                                onClick={() => handleDemo('driver_pending', '/driver')}
                              >
                                🟡 Pending Demo
                              </button>
                            </div>
                          )}
                          <form onSubmit={handleDriverLogin}>
                            <label className="field-label">Driver Email or Username</label>
                            <input
                              className="arctic-input"
                              style={{ marginBottom: 8 }}
                              placeholder="Email or username"
                              value={drvIn.id}
                              onChange={(e) => setDrvIn({ ...drvIn, id: e.target.value })}
                              required
                            />
                            <label className="field-label">Password</label>
                            <PasswordInput
                              key="driver-in-pw"
                              wrapperStyle={{ marginBottom: 10 }}
                              placeholder="Password"
                              autoComplete="current-password"
                              value={drvIn.pw}
                              onChange={(e) => setDrvIn({ ...drvIn, pw: e.target.value })}
                              required
                            />
                            <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={busy}>
                              Sign In as Driver
                            </button>
                          </form>
                          {demoMode && (
                            <div style={{ fontSize: '0.74rem', color: '#64748B', marginTop: 8 }}>
                              Demo access active via one-click buttons (<code>arjun@fleetos.in</code>).
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <div className="popover-anchor">
                  <button
                    type="button"
                    className="nav-btn"
                    onClick={() => {
                      setAuthError('');
                      setAuthSuccess('');
                      setOpenMenu(openMenu === 'signup' ? null : 'signup');
                    }}
                  >
                    <UserPlus size={14} /> Sign Up <ChevronDown size={14} />
                  </button>
                  {openMenu === 'signup' && (
                    <div className="popover-card auth-modal-card" style={{ width: 440 }}>
                      <div className="segmented-pills" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr' }}>
                        <button
                          type="button"
                          className={`segmented-pill ${signupTab === 'owner' ? 'active' : ''}`}
                          onClick={() => { setSignupTab('owner'); setAuthError(''); setAuthSuccess(''); }}
                        >
                          🛰️ Owner Sign Up
                        </button>
                        <button
                          type="button"
                          className={`segmented-pill ${signupTab === 'driver' ? 'active' : ''}`}
                          onClick={() => { setSignupTab('driver'); setAuthError(''); setAuthSuccess(''); }}
                        >
                          🚚 Driver Sign Up
                        </button>
                      </div>

                      {authError && (
                        <div style={{ background: '#FFE4E6', color: '#9F1239', padding: '7px 10px', borderRadius: 8, fontSize: '0.8rem', marginBottom: 8 }}>
                          {authError}
                        </div>
                      )}
                      {authSuccess && (
                        <div style={{ background: '#D1FAE5', color: '#065F46', padding: '7px 10px', borderRadius: 8, fontSize: '0.8rem', marginBottom: 8 }}>
                          {authSuccess}
                        </div>
                      )}

                      {signupTab === 'owner' ? (
                        <form onSubmit={handleOwnerSignup}>
                          <div className="two-col-grid" style={{ gap: 8, marginBottom: 8 }}>
                            <div>
                              <label className="field-label">Username *</label>
                              <input className="arctic-input" required value={ownerUp.username} onChange={(e) => setOwnerUp({ ...ownerUp, username: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Fleet / Company</label>
                              <input className="arctic-input" value={ownerUp.fleet_name} onChange={(e) => setOwnerUp({ ...ownerUp, fleet_name: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Email *</label>
                              <input type="email" className="arctic-input" required value={ownerUp.email} onChange={(e) => setOwnerUp({ ...ownerUp, email: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Phone *</label>
                              <input className="arctic-input" required value={ownerUp.phone} onChange={(e) => setOwnerUp({ ...ownerUp, phone: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Country</label>
                              <input className="arctic-input" value={ownerUp.country} onChange={(e) => setOwnerUp({ ...ownerUp, country: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">State</label>
                              <select className="arctic-select" value={ownerUp.state} onChange={(e) => setOwnerUp({ ...ownerUp, state: e.target.value })}>
                                {INDIAN_STATES.map((s) => <option key={s} value={s}>{s}</option>)}
                              </select>
                            </div>
                          </div>
                          <label className="field-label">Password * (min 6 chars)</label>
                          <PasswordInput
                            key="owner-up-pw"
                            minLength={6}
                            wrapperStyle={{ marginBottom: 10 }}
                            placeholder="Min 6 characters"
                            autoComplete="new-password"
                            required
                            value={ownerUp.password}
                            onChange={(e) => setOwnerUp({ ...ownerUp, password: e.target.value })}
                          />
                          <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={busy}>
                            Register Owner Account
                          </button>
                        </form>
                      ) : (
                        <form onSubmit={handleDriverSignup}>
                          <div className="two-col-grid" style={{ gap: 8, marginBottom: 8 }}>
                            <div>
                              <label className="field-label">Username *</label>
                              <input className="arctic-input" required value={drvUp.username} onChange={(e) => setDrvUp({ ...drvUp, username: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Email *</label>
                              <input type="email" className="arctic-input" required value={drvUp.email} onChange={(e) => setDrvUp({ ...drvUp, email: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Phone *</label>
                              <input className="arctic-input" required value={drvUp.phone} onChange={(e) => setDrvUp({ ...drvUp, phone: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">License No *</label>
                              <input className="arctic-input" required value={drvUp.license_no} onChange={(e) => setDrvUp({ ...drvUp, license_no: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">License Type</label>
                              <select className="arctic-select" value={drvUp.license_type} onChange={(e) => setDrvUp({ ...drvUp, license_type: e.target.value })}>
                                <option value="HMV">HMV</option>
                                <option value="LMV">LMV</option>
                              </select>
                            </div>
                            <div>
                              <label className="field-label">License Expiry</label>
                              <input type="date" className="arctic-input" value={drvUp.license_expiry} onChange={(e) => setDrvUp({ ...drvUp, license_expiry: e.target.value })} />
                            </div>
                            <div>
                              <label className="field-label">Experience (Yrs)</label>
                              <input type="number" min={0} max={50} className="arctic-input" value={drvUp.experience_years} onChange={(e) => setDrvUp({ ...drvUp, experience_years: Number(e.target.value) })} />
                            </div>
                            <div>
                              <label className="field-label">Requested Vehicle</label>
                              <select className="arctic-select" value={drvUp.requested_vehicle_no} onChange={(e) => setDrvUp({ ...drvUp, requested_vehicle_no: e.target.value })}>
                                {vehOpts.map((r) => <option key={r} value={r}>{r}</option>)}
                                <option value="Any Available Vehicle">Any Available Vehicle</option>
                              </select>
                            </div>
                          </div>
                          <label className="field-label">Password * (min 6 chars)</label>
                          <PasswordInput
                            key="driver-up-pw"
                            minLength={6}
                            wrapperStyle={{ marginBottom: 10 }}
                            placeholder="Min 6 characters"
                            autoComplete="new-password"
                            required
                            value={drvUp.password}
                            onChange={(e) => setDrvUp({ ...drvUp, password: e.target.value })}
                          />
                          <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={busy}>
                            Register Driver Account
                          </button>
                        </form>
                      )}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </header>

      {searchRes && searchQ.trim() && (
        <div className="search-results-panel">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
            <div className="mono-font" style={{ fontSize: '0.75rem', color: '#0284C7', fontWeight: 700 }}>
              🔍 SEARCH RESULTS FOR &ldquo;{searchQ.trim()}&rdquo;
            </div>
            <button type="button" className="btn" style={{ height: 28, padding: '0 10px', fontSize: '0.76rem' }} onClick={() => setSearchQ('')}>
              Close
            </button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 16 }}>
            <div>
              <div style={{ fontSize: '0.74rem', color: '#64748B', fontWeight: 700, marginBottom: 6 }}>MODULES</div>
              {searchRes.modules?.length ? (
                searchRes.modules.map((m) => (
                  <button
                    key={m.key}
                    type="button"
                    className="btn"
                    style={{ width: '100%', justifyContent: 'flex-start', marginBottom: 6 }}
                    onClick={() => { setSearchQ(''); navigate(m.path); }}
                  >
                    {m.icon} {m.label}
                  </button>
                ))
              ) : (
                <div style={{ color: '#94A3B8', fontSize: '0.84rem' }}>—</div>
              )}
            </div>
            <div>
              <div style={{ fontSize: '0.74rem', color: '#64748B', fontWeight: 700, marginBottom: 6 }}>FLEET UNITS</div>
              {searchRes.vehicles?.length ? (
                searchRes.vehicles.map((v) => (
                  <div key={v.id} style={{ fontSize: '0.84rem', marginBottom: 6 }}>
                    🚛 <strong>{v.reg_no}</strong> — {v.vehicle_type} ({v.overall_health})
                  </div>
                ))
              ) : (
                <div style={{ color: '#94A3B8', fontSize: '0.84rem' }}>—</div>
              )}
            </div>
            <div>
              <div style={{ fontSize: '0.74rem', color: '#64748B', fontWeight: 700, marginBottom: 6 }}>CORRIDORS &amp; DRIVERS</div>
              {searchRes.trips?.map((t) => (
                <div key={t.id} style={{ fontSize: '0.84rem', marginBottom: 6 }}>
                  🧭 <strong>{t.origin_name} → {t.dest_name}</strong>{' '}
                  {t.cargo_item ? <span>• 📦 {t.cargo_item}</span> : null} (<code>{t.trip_status}</code>)
                </div>
              ))}
              {searchRes.drivers?.map((d) => (
                <div key={d.id} style={{ fontSize: '0.84rem', marginBottom: 6 }}>
                  🪪 <strong>{d.username}</strong> ({d.approval_status})
                </div>
              ))}
              {!searchRes.trips?.length && !searchRes.drivers?.length && (
                <div style={{ color: '#94A3B8', fontSize: '0.84rem' }}>—</div>
              )}
            </div>
          </div>
        </div>
      )}
      {profileModalOpen && user && (
        <div
          className="profile-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Edit user profile"
          onClick={() => setProfileModalOpen(false)}
        >
          <div className="profile-modal-card" onClick={(e) => e.stopPropagation()}>
            <ProfileEditor
              onClose={() => setProfileModalOpen(false)}
            />
          </div>
        </div>
      )}
    </div>
  );
}
