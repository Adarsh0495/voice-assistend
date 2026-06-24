import { useState, useEffect, useRef } from 'react';
import './VoicePicker.css';

const API = '/api';

const GENDER_ICONS = { Female: '♀', Male: '♂' };
const ACCENT_ICONS = { 'American English': '🇺🇸', 'British English': '🇬🇧' };

export default function VoicePicker({ onClose }) {
  const [voices, setVoices] = useState([]);
  const [activeVoice, setActiveVoice] = useState('');
  const [speed, setSpeed] = useState(1.0);
  const [personality, setPersonality] = useState('Professional');
  const [personalities, setPersonalities] = useState(['Professional', 'Casual', 'Playful / Flirtatious']);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [previewing, setPreviewing] = useState(null);
  const [switching, setSwitching] = useState(null);
  const [toast, setToast] = useState(null);
  const speedTimer = useRef(null);

  // ── Load settings ──────────────────────────────────────────────────────
  const loadSettings = () => {
    setIsLoading(true);
    setError(null);
    
    Promise.all([
      fetch(`${API}/voice/list`).then(r => {
        if (!r.ok) throw new Error('API server returned error status');
        return r.json();
      }),
      fetch(`${API}/voice/personality`).then(r => {
        if (!r.ok) throw new Error('API server returned error status');
        return r.json();
      })
    ])
      .then(([voiceData, personaData]) => {
        setVoices(voiceData.voices || []);
        setActiveVoice(voiceData.active_voice || '');
        if (voiceData.speed !== undefined) {
          setSpeed(voiceData.speed);
        }
        setPersonality(personaData.personality || 'Professional');
        setPersonalities(personaData.options || ['Professional', 'Casual', 'Playful / Flirtatious']);
        setIsLoading(false);
      })
      .catch(err => {
        console.error(err);
        setError('Unable to load settings. Please verify the Nova API server is online.');
        setIsLoading(false);
      });
  };

  useEffect(() => {
    loadSettings();
  }, []);

  // ── Helpers ────────────────────────────────────────────────────────────
  const showToast = (msg, type = 'success') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  const handlePreview = async (voice) => {
    if (!voice.available) return;
    setPreviewing(voice.id);
    try {
      const res = await fetch(`${API}/voice/preview/${voice.id}`, { method: 'POST' });
      const d = await res.json();
      if (!d.success) showToast(d.error || 'Preview failed', 'error');
    } catch { showToast('Preview failed', 'error'); }
    setTimeout(() => setPreviewing(p => p === voice.id ? null : p), 4000);
  };

  const handleSelect = async (voice) => {
    if (!voice.available || voice.id === activeVoice) return;
    setSwitching(voice.id);
    try {
      const res = await fetch(`${API}/voice/set`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ voice_id: voice.id, speed })
      });
      const d = await res.json();
      if (d.success) {
        setActiveVoice(voice.id);
        setVoices(v => v.map(x => ({ ...x, active: x.id === voice.id })));
        showToast(`Voice changed to ${voices.find(v => v.id === voice.id)?.name || voice.id}`, 'success');
      } else {
        showToast(d.error || 'Failed to switch voice', 'error');
      }
    } catch { showToast('Network error', 'error'); }
    setSwitching(null);
  };

  const handleSpeed = (val) => {
    setSpeed(val);
    if (speedTimer.current) clearTimeout(speedTimer.current);
    speedTimer.current = setTimeout(async () => {
      try {
        await fetch(`${API}/voice/speed`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ speed: val })
        });
        showToast(`Speed set to ${val.toFixed(1)}×`);
      } catch { /* silent */ }
    }, 400);
  };

  const handlePersonalityChange = async (newPersona) => {
    setPersonality(newPersona);
    try {
      const res = await fetch(`${API}/voice/personality`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ personality: newPersona })
      });
      const d = await res.json();
      if (d.success) {
        showToast(`Personality set to ${newPersona}`);
        
        if (newPersona === 'Playful / Flirtatious') {
          const amyVoice = voices.find(v => v.id === 'en_US-amy-medium');
          if (amyVoice && amyVoice.available && amyVoice.id !== activeVoice) {
            setTimeout(async () => {
              showToast('Selecting Amy voice for playful talks...', 'success');
              await handleSelect(amyVoice);
            }, 1000);
          }
        }
      } else {
        showToast(d.error || 'Failed to switch personality', 'error');
      }
    } catch {
      showToast('Failed to switch personality', 'error');
    }
  };

  const female = voices.filter(v => v.gender === 'Female');
  const male = voices.filter(v => v.gender === 'Male');

  return (
    <div className="vp-overlay" onClick={e => e.target.classList.contains('vp-overlay') && onClose()}>
      <div className="vp-panel">
        {/* Header */}
        <div className="vp-header">
          <div className="vp-title">
            <span className="vp-icon">🎙️</span>
            <div>
              <h2>Voice Settings</h2>
              <p>Pick Nova's voice and speaking speed</p>
            </div>
          </div>
          <button className="vp-close" onClick={onClose}>✕</button>
        </div>

        {/* Speed slider */}
        <div className="vp-speed-section">
          <div className="vp-speed-label">
            <span>Speaking Speed</span>
            <span className="vp-speed-val">{speed.toFixed(1)}×</span>
          </div>
          <div className="vp-speed-track">
            <span className="vp-speed-hint">🐢 Slow</span>
            <input
              type="range" min="0.5" max="2.5" step="0.1"
              value={speed}
              onChange={e => handleSpeed(parseFloat(e.target.value))}
              className="vp-slider"
            />
            <span className="vp-speed-hint">⚡ Fast</span>
          </div>
        </div>

        {/* Dynamic Personality selection */}
        <div className="vp-speed-section vp-personality-section">
          <div className="vp-speed-label">
            <span>Assistant Personality</span>
            <span className="vp-persona-val">{personality}</span>
          </div>
          <div className="vp-persona-track">
            <select
              value={personality}
              onChange={e => handlePersonalityChange(e.target.value)}
              className="vp-persona-select"
            >
              {personalities.map(p => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Body content based on loading/error states */}
        {isLoading ? (
          <div className="vp-skeleton-container">
            <div className="vp-skeleton-group">
              <div className="vp-skeleton-label"></div>
              <div className="vp-skeleton-grid">
                {[1, 2, 3, 4].map(i => (
                  <div key={i} className="vp-card vp-skeleton-card">
                    <div className="vp-card-top">
                      <div className="vp-skeleton-avatar"></div>
                      <div className="vp-skeleton-meta">
                        <div className="vp-skeleton-line short"></div>
                        <div className="vp-skeleton-line"></div>
                      </div>
                    </div>
                    <div className="vp-skeleton-desc"></div>
                    <div className="vp-skeleton-actions">
                      <div className="vp-skeleton-btn"></div>
                      <div className="vp-skeleton-btn"></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : error ? (
          <div className="vp-error-panel">
            <div className="vp-error-icon">⚠️</div>
            <h3>Nova Voice Service Offline</h3>
            <p>{error}</p>
            <button className="vp-retry-btn" onClick={loadSettings}>
              🔄 Retry Connection
            </button>
          </div>
        ) : (
          <>
            {/* Voice groups */}
            {[
              { label: '♀ Female Voices', list: female },
              { label: '♂ Male Voices', list: male },
            ].map(group => (
              <div key={group.label} className="vp-group">
                <div className="vp-group-label">{group.label}</div>
                <div className="vp-grid">
                  {group.list.map(voice => {
                    const isActive = voice.id === activeVoice;
                    const isSwitching = switching === voice.id;
                    const isPreviewing = previewing === voice.id;
                    return (
                      <div
                        key={voice.id}
                        className={`vp-card ${isActive ? 'vp-active' : ''} ${!voice.available ? 'vp-unavail' : ''}`}
                      >
                        {isActive && <div className="vp-badge">Active</div>}
                        <div className="vp-card-top">
                          <div className="vp-avatar">
                            {ACCENT_ICONS[voice.accent] || '🗣️'}
                          </div>
                          <div className="vp-meta">
                            <div className="vp-name">{voice.name}</div>
                            <div className="vp-accent">{voice.accent}</div>
                          </div>
                        </div>
                        <div className="vp-desc">{voice.description}</div>
                        <div className="vp-actions">
                          <button
                            className={`vp-btn-preview ${isPreviewing ? 'vp-previewing' : ''}`}
                            onClick={() => handlePreview(voice)}
                            disabled={!voice.available || isPreviewing}
                            title="Preview this voice"
                          >
                            {isPreviewing ? (
                              <><span className="vp-wave">▶</span> Playing…</>
                            ) : (
                              <><span>▶</span> Preview</>
                            )}
                          </button>
                          <button
                            className={`vp-btn-select ${isActive ? 'vp-selected' : ''}`}
                            onClick={() => handleSelect(voice)}
                            disabled={!voice.available || isActive || isSwitching}
                            title={isActive ? 'Currently active' : 'Set as active voice'}
                          >
                            {isSwitching ? '⟳ Switching…' : isActive ? '✓ Active' : 'Use Voice'}
                          </button>
                        </div>
                        {!voice.available && (
                          <div className="vp-unavail-label">Model not installed</div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </>
        )}

        {/* Toast */}
        {toast && (
          <div className={`vp-toast ${toast.type === 'error' ? 'vp-toast-err' : ''}`}>
            {toast.type === 'success' ? '✓ ' : '✗ '}{toast.msg}
          </div>
        )}
      </div>
    </div>
  );
}
