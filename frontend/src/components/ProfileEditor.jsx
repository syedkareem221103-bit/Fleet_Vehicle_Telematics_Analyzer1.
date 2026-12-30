import React, { useEffect, useState } from 'react';
import { CheckCircle2, Save, UserCog, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import PasswordInput from './PasswordInput';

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

/**
 * Reusable profile editor supporting both Owner and Driver accounts,
 * with optional password change verified via current password.
 */
export default function ProfileEditor({ onSaved, onClose, vehicleOptions }) {
  const { user, updateProfile } = useAuth();
  const isOwner = user?.role === 'owner';

  const [form, setForm] = useState({
    username: '',
    email: '',
    phone: '',
    country: 'India',
    state: 'Karnataka',
    fleet_name: '',
    license_no: '',
    license_type: 'HMV',
    license_expiry: '2029-12-31',
    experience_years: 0,
    requested_vehicle_no: 'Any Available Vehicle',
  });
  const [changePw, setChangePw] = useState(false);
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });
  const [vehOpts, setVehOpts] = useState(vehicleOptions || []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    if (!user) return;
    setForm({
      username: user.username || '',
      email: user.email || '',
      phone: user.phone || '',
      country: user.country || 'India',
      state: user.state || 'Karnataka',
      fleet_name: isOwner ? (user.requested_vehicle_no || '') : '',
      license_no: user.license_no || '',
      license_type: user.license_type || 'HMV',
      license_expiry: user.license_expiry || '2029-12-31',
      experience_years: Number(user.experience_years ?? 0),
      requested_vehicle_no: !isOwner && user.requested_vehicle_no ? user.requested_vehicle_no : 'Any Available Vehicle',
    });
  }, [user, isOwner]);

  useEffect(() => {
    if (isOwner || (vehicleOptions && vehicleOptions.length > 0)) return;
    apiRequest('/api/fleet/overview')
      .then((d) => setVehOpts((d.vehicles || []).map((v) => v.reg_no)))
      .catch(() => {});
  }, [isOwner, vehicleOptions]);

  if (!user) return null;

  const stateChoices = INDIAN_STATES.includes(form.state)
    ? INDIAN_STATES
    : [form.state, ...INDIAN_STATES];

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    setSuccess('');

    try {
      const payload = {
        username: form.username.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        country: form.country.trim(),
        state: form.state,
      };
      if (isOwner) {
        payload.fleet_name = form.fleet_name.trim();
      } else {
        payload.license_no = form.license_no.trim();
        payload.license_type = form.license_type;
        payload.license_expiry = form.license_expiry;
        payload.experience_years = Number(form.experience_years) || 0;
        payload.requested_vehicle_no =
          form.requested_vehicle_no === 'Any Available Vehicle' ? '' : form.requested_vehicle_no;
      }
      if (changePw && pwForm.new_password) {
        if (!pwForm.current_password) {
          throw new Error('Enter your current password to set a new password.');
        }
        payload.current_password = pwForm.current_password;
        payload.new_password = pwForm.new_password;
      }

      const updated = await updateProfile(payload);
      setPwForm({ current_password: '', new_password: '' });
      setChangePw(false);
      setSuccess('Profile updated successfully.');
      if (onSaved) onSaved(updated);
    } catch (err) {
      setError(err.message || 'Unable to update profile.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="glass-section" style={{ marginBottom: 0 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, gap: 8 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <UserCog size={18} color="#0284C7" />
          <div>
            <div style={{ fontWeight: 800, fontSize: '0.96rem', color: '#0F172A' }}>
              Edit {isOwner ? 'Owner' : 'Driver'} Profile
            </div>
            <div className="mono-font" style={{ fontSize: '0.70rem', color: '#0369A1' }}>
              ROLE: {user.role.toUpperCase()} • STATUS: {String(user.approval_status || '').toUpperCase()}
              {!isOwner && ` • SAFETY: ${user.safety_score}`}
            </div>
          </div>
        </div>
        {onClose && (
          <button
            type="button"
            className="btn"
            style={{ height: 30, width: 30, padding: 0 }}
            aria-label="Close profile editor"
            onClick={onClose}
          >
            <X size={15} />
          </button>
        )}
      </div>

      {error && (
        <div style={{ background: '#FFE4E6', color: '#9F1239', padding: '8px 10px', borderRadius: 8, fontSize: '0.82rem', marginBottom: 10 }}>
          {error}
        </div>
      )}
      {success && (
        <div style={{ background: '#D1FAE5', color: '#065F46', padding: '8px 10px', borderRadius: 8, fontSize: '0.82rem', marginBottom: 10, display: 'flex', alignItems: 'center', gap: 6 }}>
          <CheckCircle2 size={15} /> {success}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="two-col-grid" style={{ gap: 8, marginBottom: 8 }}>
          <div>
            <label className="field-label">Username *</label>
            <input
              className="arctic-input"
              required
              minLength={2}
              maxLength={50}
              value={form.username}
              onChange={(e) => setForm({ ...form, username: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">Email *</label>
            <input
              type="email"
              className="arctic-input"
              required
              maxLength={120}
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">Phone Number *</label>
            <input
              className="arctic-input"
              required
              minLength={4}
              maxLength={25}
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">Country *</label>
            <input
              className="arctic-input"
              required
              minLength={2}
              maxLength={60}
              value={form.country}
              onChange={(e) => setForm({ ...form, country: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">State *</label>
            <select
              className="arctic-select"
              value={form.state}
              onChange={(e) => setForm({ ...form, state: e.target.value })}
            >
              {stateChoices.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>

          {isOwner ? (
            <div>
              <label className="field-label">Fleet / Company Name</label>
              <input
                className="arctic-input"
                maxLength={80}
                placeholder="e.g. Deccan Express Logistics"
                value={form.fleet_name}
                onChange={(e) => setForm({ ...form, fleet_name: e.target.value })}
              />
            </div>
          ) : (
            <div>
              <label className="field-label">License Number *</label>
              <input
                className="arctic-input"
                required
                minLength={3}
                maxLength={40}
                value={form.license_no}
                onChange={(e) => setForm({ ...form, license_no: e.target.value })}
              />
            </div>
          )}
        </div>

        {!isOwner && (
          <div className="two-col-grid" style={{ gap: 8, marginBottom: 8 }}>
            <div>
              <label className="field-label">License Type</label>
              <select
                className="arctic-select"
                value={form.license_type}
                onChange={(e) => setForm({ ...form, license_type: e.target.value })}
              >
                <option value="HMV">HMV</option>
                <option value="LMV">LMV</option>
              </select>
            </div>
            <div>
              <label className="field-label">License Expiry</label>
              <input
                type="date"
                className="arctic-input"
                required
                value={form.license_expiry}
                onChange={(e) => setForm({ ...form, license_expiry: e.target.value })}
              />
            </div>
            <div>
              <label className="field-label">Experience (Years)</label>
              <input
                type="number"
                min={0}
                max={60}
                className="arctic-input"
                value={form.experience_years}
                onChange={(e) => setForm({ ...form, experience_years: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="field-label">Requested Vehicle</label>
              <select
                className="arctic-select"
                value={form.requested_vehicle_no}
                onChange={(e) => setForm({ ...form, requested_vehicle_no: e.target.value })}
              >
                <option value="Any Available Vehicle">Any Available Vehicle</option>
                {vehOpts.map((r) => <option key={r} value={r}>{r}</option>)}
                {form.requested_vehicle_no &&
                  form.requested_vehicle_no !== 'Any Available Vehicle' &&
                  !vehOpts.includes(form.requested_vehicle_no) && (
                    <option value={form.requested_vehicle_no}>{form.requested_vehicle_no}</option>
                  )}
              </select>
            </div>
          </div>
        )}

        <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.82rem', fontWeight: 600, color: '#334155', margin: '8px 0' }}>
          <input
            type="checkbox"
            checked={changePw}
            onChange={(e) => {
              setChangePw(e.target.checked);
              if (!e.target.checked) setPwForm({ current_password: '', new_password: '' });
            }}
          />
          Change Password
        </label>

        {changePw && (
          <div className="two-col-grid" style={{ gap: 8, marginBottom: 10 }}>
            <div>
              <label className="field-label">Current Password *</label>
              <PasswordInput
                key="profile-curr-pw"
                required={changePw}
                autoComplete="current-password"
                placeholder="Current password"
                value={pwForm.current_password}
                onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
              />
            </div>
            <div>
              <label className="field-label">New Password * (min 6 chars)</label>
              <PasswordInput
                key="profile-new-pw"
                required={changePw}
                minLength={6}
                maxLength={128}
                autoComplete="new-password"
                placeholder="Min 6 characters"
                value={pwForm.new_password}
                onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
              />
            </div>
          </div>
        )}

        <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={busy}>
          <Save size={15} /> {busy ? 'Saving...' : 'Save Profile Changes'}
        </button>
      </form>
    </div>
  );
}
