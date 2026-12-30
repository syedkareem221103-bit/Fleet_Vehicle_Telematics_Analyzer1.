const TOKEN_KEY = 'fleet_os_auth_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export async function apiRequest(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(path, {
    ...options,
    headers,
  });

  if (!res.ok) {
    if (res.status === 401 && token) {
      setStoredToken('');
      window.dispatchEvent(new Event('fleetos:unauthorized'));
    }
    let message = res.status >= 500
      ? 'Server error. Please try again shortly.'
      : `Request failed (${res.status})`;
    if (res.status < 500) {
      try {
        const errData = await res.json();
        if (errData?.detail && typeof errData.detail === 'string') {
          message = errData.detail;
        }
      } catch {
        // ignore non-json error body
      }
    }
    throw new Error(message);
  }

  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return res.json();
  }
  return res;
}
