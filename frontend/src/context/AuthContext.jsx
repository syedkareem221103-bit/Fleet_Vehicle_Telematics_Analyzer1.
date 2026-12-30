import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, getStoredToken, setStoredToken } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [demoMode, setDemoMode] = useState(false);

  const refreshUser = useCallback(async () => {
    apiRequest('/api/auth/config')
      .then((cfg) => setDemoMode(Boolean(cfg?.demo_mode)))
      .catch(() => setDemoMode(false));

    const tok = getStoredToken();
    if (!tok) {
      setUser(null);
      setLoading(false);
      return null;
    }
    try {
      const data = await apiRequest('/api/auth/me');
      setUser(data.user || null);
      if (!data.user) setStoredToken('');
      return data.user || null;
    } catch {
      setStoredToken('');
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
    const onUnauthorized = () => {
      setUser(null);
      setLoading(false);
    };
    window.addEventListener('fleetos:unauthorized', onUnauthorized);
    return () => window.removeEventListener('fleetos:unauthorized', onUnauthorized);
  }, [refreshUser]);

  const login = async (identifier, password, expectedRole = null) => {
    const data = await apiRequest('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ identifier, password, expected_role: expectedRole }),
    });
    setStoredToken(data.token);
    setUser(data.user);
    return data.user;
  };

  const loginDemo = async (mode) => {
    const data = await apiRequest('/api/auth/demo', {
      method: 'POST',
      body: JSON.stringify({ mode }),
    });
    setStoredToken(data.token);
    setUser(data.user);
    return data.user;
  };

  const signupOwner = async (payload) => {
    return apiRequest('/api/auth/signup/owner', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  };

  const signupDriver = async (payload) => {
    return apiRequest('/api/auth/signup/driver', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  };

  const updateProfile = async (payload) => {
    const data = await apiRequest('/api/auth/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    if (data?.user) {
      setUser(data.user);
    }
    return data?.user;
  };

  const logout = () => {
    setStoredToken('');
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, demoMode, refreshUser, login, loginDemo, signupOwner, signupDriver, updateProfile, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
