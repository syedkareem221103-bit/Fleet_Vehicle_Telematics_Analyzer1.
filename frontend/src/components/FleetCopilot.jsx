import React, { useEffect, useRef, useState } from 'react';
import { Bot, Send, Sparkles, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useDatasets } from '../context/DatasetContext';

function defaultPromptsFor(user, datasetName) {
  if (user?.role === 'owner') {
    return [
      'Which vehicles have the highest ML breakdown risk?',
      'Summarize active cargo dispatches & open alerts',
      `Analyze trends in ${datasetName || 'active CSV'}`,
    ];
  }
  if (user?.role === 'driver') {
    return [
      'Am I cleared Ready to Go & what is my cargo?',
      "What is my vehicle's ML breakdown risk score?",
      'Summarize my license and telemetry metrics',
    ];
  }
  return [
    `Summarize ${datasetName || 'the active CSV dataset'}`,
    'How many fleet units are Fit for dispatch?',
    'What statistical anomalies exist in the dataset?',
  ];
}

export default function FleetCopilot() {
  const { user } = useAuth();
  const { catalog } = useDatasets();

  const [open, setOpen] = useState(false);
  const [aiStatus, setAiStatus] = useState({ provider: 'local', label: 'Local Grounded Fleet AI + SKLearn' });
  const [mlStats, setMlStats] = useState(null);
  const [showMlInfo, setShowMlInfo] = useState(false);

  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const endRef = useRef(null);

  const dsName = catalog?.active_dataset?.name;

  useEffect(() => {
    apiRequest('/api/ai/status')
      .then((s) => setAiStatus(s))
      .catch(() => {});
  }, []);

  useEffect(() => {
    setSuggestions(defaultPromptsFor(user, dsName));
  }, [user, dsName]);

  useEffect(() => {
    if (open && !mlStats) {
      apiRequest('/api/ml/status')
        .then((d) => setMlStats(d))
        .catch(() => {});
    }
  }, [open, mlStats]);

  useEffect(() => {
    if (endRef.current) {
      endRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, open]);

  const sendQuestion = async (text) => {
    const clean = text.trim();
    if (!clean || busy) return;
    setInput('');
    const nextMsgs = [...messages, { role: 'user', content: clean }];
    setMessages(nextMsgs);
    setBusy(true);

    try {
      const historyPayload = nextMsgs.slice(-7, -1).map((m) => ({ role: m.role, content: m.content }));
      const res = await apiRequest('/api/ai/chat', {
        method: 'POST',
        body: JSON.stringify({ question: clean, history: historyPayload }),
      });
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: res.answer, engineLabel: res.engine_label },
      ]);
      if (res.suggested_prompts?.length) {
        setSuggestions(res.suggested_prompts);
      }
      setAiStatus({ provider: res.engine, label: res.engine_label });
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: err.message || 'Unable to query AI Copilot right now.' },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="copilot-root">
      {!open && (
        <button
          type="button"
          className="copilot-fab"
          onClick={() => setOpen(true)}
          aria-label="Open Fleet AI Copilot"
        >
          <Sparkles size={16} /> Fleet AI Copilot
        </button>
      )}

      {open && (
        <section className="copilot-panel" aria-label="Fleet AI Copilot">
          <header className="copilot-header">
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 700, fontSize: '0.92rem', color: '#0F172A' }}>
                <Bot size={17} color="#0284C7" /> FleetOS AI Copilot
              </div>
              <div className="mono-font" style={{ fontSize: '0.68rem', color: '#0369A1', marginTop: 2 }}>
                {aiStatus.label}
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <button
                type="button"
                className="btn"
                style={{ height: 28, padding: '0 8px', fontSize: '0.72rem' }}
                onClick={() => setShowMlInfo((v) => !v)}
              >
                {showMlInfo ? 'Chat' : 'ML Metrics'}
              </button>
              <button
                type="button"
                className="btn"
                style={{ height: 28, width: 28, padding: 0 }}
                aria-label="Close AI Copilot"
                onClick={() => setOpen(false)}
              >
                <X size={15} />
              </button>
            </div>
          </header>

          {showMlInfo ? (
            <div className="copilot-body" style={{ fontSize: '0.8rem' }}>
              <div style={{ fontWeight: 700, marginBottom: 6, color: '#0F172A' }}>
                Trained Scikit-Learn Models ({mlStats?.persisted_artifact ? 'Persisted Joblib' : 'In-Memory'})
              </div>
              {(mlStats?.models || []).map((m, idx) => (
                <div key={idx} className="glass-section" style={{ marginBottom: 8, padding: 10 }}>
                  <div style={{ fontWeight: 700, color: '#0284C7' }}>{m.name}</div>
                  <div style={{ color: '#475569', marginTop: 3 }}>
                    Rows: <strong>{m.training_rows?.toLocaleString()}</strong>
                    {m.test_accuracy != null && <> • Acc: <strong>{(m.test_accuracy * 100).toFixed(1)}%</strong></>}
                    {m.tier_accuracy != null && <> • Tier Acc: <strong>{(m.tier_accuracy * 100).toFixed(1)}%</strong></>}
                    {m.risk_score_r2 != null && <> • R²: <strong>{m.risk_score_r2}</strong></>}
                    {m.eta_delay_r2 != null && <> • ETA R²: <strong>{m.eta_delay_r2}</strong></>}
                    {m.fuel_mult_r2 != null && <> • Fuel R²: <strong>{m.fuel_mult_r2}</strong></>}
                  </div>
                </div>
              ))}
              <div style={{ color: '#64748B', fontSize: '0.75rem', marginTop: 6 }}>
                Set <code>GEMINI_API_KEY</code>, <code>OPENAI_API_KEY</code>, or run local Ollama in <code>.env</code> to upgrade chat &amp; CSV synthesis to an LLM.
              </div>
            </div>
          ) : (
            <div className="copilot-body">
              {messages.length === 0 && (
                <div style={{ fontSize: '0.82rem', color: '#475569', lineHeight: 1.45, marginBottom: 10 }}>
                  Ask about live fleet health, ML breakdown risks, cargo dispatches, or insights from <code>{dsName || 'your active CSV'}</code>.
                </div>
              )}

              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`copilot-msg ${m.role === 'user' ? 'copilot-msg-user' : 'copilot-msg-bot'}`}
                >
                  <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
                  {m.engineLabel && (
                    <div className="mono-font" style={{ fontSize: '0.65rem', color: '#64748B', marginTop: 4 }}>
                      {m.engineLabel}
                    </div>
                  )}
                </div>
              ))}
              {busy && <div className="copilot-msg copilot-msg-bot">Analyzing live telemetry &amp; dataset context...</div>}
              <div ref={endRef} />

              <div className="copilot-chips">
                {suggestions.map((q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="copilot-chip"
                    disabled={busy}
                    onClick={() => sendQuestion(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {!showMlInfo && (
            <form
              className="copilot-footer"
              onSubmit={(e) => {
                e.preventDefault();
                sendQuestion(input);
              }}
            >
              <input
                className="arctic-input"
                placeholder="Ask Fleet AI Copilot..."
                maxLength={1000}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={busy}
              />
              <button
                type="submit"
                className="btn btn-primary"
                style={{ padding: '0 12px', flexShrink: 0 }}
                disabled={busy || !input.trim()}
                aria-label="Send message"
              >
                <Send size={15} />
              </button>
            </form>
          )}
        </section>
      )}
    </div>
  );
}
