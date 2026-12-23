import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

/**
 * Password input with an inline show/hide visibility toggle button.
 */
export default function PasswordInput({
  className = 'arctic-input',
  wrapperStyle,
  ...inputProps
}) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="password-input-wrap" style={wrapperStyle}>
      <input
        {...inputProps}
        type={visible ? 'text' : 'password'}
        className={className}
      />
      <button
        type="button"
        className="password-eye-btn"
        aria-label={visible ? 'Hide password' : 'Show password'}
        aria-pressed={visible}
        title={visible ? 'Hide password' : 'Show password'}
        onClick={() => setVisible((v) => !v)}
      >
        {visible ? <EyeOff size={16} /> : <Eye size={16} />}
      </button>
    </div>
  );
}
