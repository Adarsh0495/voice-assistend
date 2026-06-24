import React, { useState, useEffect, useRef } from 'react';
import './App.css';
import VoicePicker from './VoicePicker';
import { Terminal } from 'xterm';
import { FitAddon } from 'xterm-addon-fit';
import 'xterm/css/xterm.css';

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [voiceMessages, setVoiceMessages] = useState([]);
  const [chatMessages, setChatMessages] = useState([]);
  const [isMicActive, setIsMicActive] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [pendingConfirmation, setPendingConfirmation] = useState(null);
  const [systemStatus, setSystemStatus] = useState({
    cpu: { percent: 0, cores: 4 },
    ram: { total_gb: 16, used_gb: 0, percent: 0 },
    disk: { total_gb: 500, used_gb: 0, percent: 0 },
    network: { mb_sent: 0, mb_recv: 0 },
    top_cpu_processes: [],
    top_mem_processes: []
  });
  const [plugins, setPlugins] = useState([]);
  const [consoleLogs, setConsoleLogs] = useState([]);
  const [isContinuousMode, setIsContinuousMode] = useState(false);
  const [showVoicePicker, setShowVoicePicker] = useState(false);
  const [chatInput, setChatInput] = useState('');
  const [chatSending, setChatSending] = useState(false);
  const chatEndRef = useRef(null);

  const terminalContainerRef = useRef(null);
  const xtermRef = useRef(null);
  const socketRef = useRef(null);
  const fitAddonRef = useRef(null);
  const [clearConfirmSession, setClearConfirmSession] = useState(null);

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollTop = chatEndRef.current.scrollHeight;
    }
  }, [chatMessages]);

  useEffect(() => {
    if (activeTab !== 'terminal' || !terminalContainerRef.current) return;

    // Initialize xterm.js Terminal
    const term = new Terminal({
      cursorBlink: true,
      fontFamily: 'Fira Code, Menlo, Monaco, Consolas, Courier New, monospace',
      fontSize: 13,
      theme: {
        background: 'rgba(8, 11, 17, 0.95)',
        foreground: '#e2e8f0',
        cursor: '#00f2fe',
        selectionBackground: 'rgba(0, 242, 254, 0.3)',
        black: '#000000',
        red: '#f87171',
        green: '#10b981',
        yellow: '#fbbf24',
        blue: '#60a5fa',
        magenta: '#c084fc',
        cyan: '#22d3ee',
        white: '#ffffff'
      }
    });

    const fitAddon = new FitAddon();
    term.loadAddon(fitAddon);
    fitAddonRef.current = fitAddon;

    term.open(terminalContainerRef.current);
    fitAddon.fit();
    xtermRef.current = term;

    // Setup WebSocket PTY connection
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/system/terminal/ws`;
    const ws = new WebSocket(wsUrl);
    socketRef.current = ws;

    ws.onopen = () => {
      fitAddon.fit();
      const { cols, rows } = term;
      ws.send(JSON.stringify({ type: 'resize', cols, rows }));
    };

    ws.onmessage = (event) => {
      term.write(event.data);
    };

    ws.onclose = () => {
      term.write('\r\n\x1b[31m[Session closed]\x1b[0m\r\n');
    };

    ws.onerror = () => {
      term.write('\r\n\x1b[31m[WebSocket connection error]\x1b[0m\r\n');
    };

    term.onData((data) => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'data', data }));
      }
    });

    // Resize helper
    const handleResize = () => {
      if (fitAddonRef.current && xtermRef.current) {
        fitAddonRef.current.fit();
        if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
          const { cols, rows } = xtermRef.current;
          socketRef.current.send(JSON.stringify({ type: 'resize', cols, rows }));
        }
      }
    };

    // Trigger initial resize fit after layout completes
    const timeoutId = setTimeout(handleResize, 150);
    window.addEventListener('resize', handleResize);

    return () => {
      clearTimeout(timeoutId);
      window.removeEventListener('resize', handleResize);
      if (ws) {
        ws.close();
      }
      term.dispose();
      xtermRef.current = null;
      socketRef.current = null;
      fitAddonRef.current = null;
    };
  }, [activeTab]);

  const handleChatSubmit = async (e) => {
    e.preventDefault();
    const text = chatInput.trim();
    if (!text) return;

    setChatInput('');
    setChatSending(true);

    const tempUserMsg = {
      id: Date.now(),
      speaker: 'user',
      text,
      timestamp: new Date().toISOString()
    };
    setChatMessages(prev => [...prev, tempUserMsg]);
    addConsoleLog(`Chat input: "${text}"`);

    try {
      const res = await fetch('/api/assistant/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, session_id: 'chat' })
      });
      
      if (res.ok) {
        const data = await res.json();
        addConsoleLog(`Nova response: "${data.response || ''}"`);
        await fetchChatHistory();

        if (data.status === 'pending_confirmation') {
          setPendingConfirmation(data);
        }
      } else {
        addConsoleLog('Chat query request failed.', 'error');
        await fetchChatHistory();
      }
    } catch (err) {
      addConsoleLog('Network error during chat query.', 'error');
      await fetchChatHistory();
    } finally {
      setChatSending(false);
    }
  };

  const handleClearChat = () => {
    setClearConfirmSession('chat');
  };

  const handleClearVoiceHistory = () => {
    setClearConfirmSession('default');
  };

  const confirmClearHistory = async () => {
    if (!clearConfirmSession) return;
    const sessionId = clearConfirmSession;
    setClearConfirmSession(null);
    try {
      const res = await fetch(`/api/memory/history/clear?session_id=${sessionId}`, {
        method: 'DELETE'
      });
      if (res.ok) {
        if (sessionId === 'chat') {
          setChatMessages([]);
          addConsoleLog('Chat history cleared.');
        } else {
          setVoiceMessages([]);
          addConsoleLog('Voice history cleared.');
        }
      } else {
        addConsoleLog(`Failed to clear history for ${sessionId} on server.`, 'error');
      }
    } catch (err) {
      addConsoleLog(`Network error clearing history for ${sessionId}.`, 'error');
    }
  };

  // Fetch initial history, system stats, plugins
  useEffect(() => {
    fetchVoiceHistory();
    fetchChatHistory();
    fetchPlugins();
    fetchSystemStatus();

    // Poll system stats every 3 seconds
    const interval = setInterval(fetchSystemStatus, 3000);
    return () => clearInterval(interval);
  }, []);

  // Poll assistant status and sync pending confirmations
  useEffect(() => {
    const pollStatus = async () => {
      try {
        const res = await fetch('/api/assistant/status');
        if (res.ok) {
          const data = await res.json();
          setIsSpeaking(data.is_speaking);
          
          if (data.pending_action) {
            setPendingConfirmation(data.pending_action);
          } else {
            setPendingConfirmation(null);
          }
        }
      } catch (err) {
        // Quiet fail
      }
    };

    pollStatus();
    const interval = setInterval(pollStatus, 1500);
    return () => clearInterval(interval);
  }, []);

  // Refresh history whenever speaking or pending confirmation changes
  useEffect(() => {
    fetchVoiceHistory();
    fetchChatHistory();
  }, [isSpeaking, pendingConfirmation]);

  // Continuous conversation loop
  useEffect(() => {
    let active = true;
    if (!isContinuousMode) return;

    const runLoop = async () => {
      while (active && isContinuousMode) {
        setIsMicActive(true);
        setIsSpeaking(false);
        addConsoleLog("Listening for your voice...");
        
        try {
          const res = await fetch('/api/assistant/listen', {
            method: 'POST'
          });
          
          if (!active || !isContinuousMode) break;
          
          if (res.ok) {
            const data = await res.json();
            if (data.transcription) {
              addConsoleLog(`Transcribed: "${data.transcription}"`);
            }

            if (data.status === 'pending_confirmation') {
              setPendingConfirmation(data);
            }
            
            setIsMicActive(false);
            setIsSpeaking(true);
            fetchVoiceHistory();
            
            // Poll assistant status until it finishes speaking
            while (active && isContinuousMode) {
              await new Promise(resolve => setTimeout(resolve, 500));
              if (!active || !isContinuousMode) break;
              
              const statusRes = await fetch('/api/assistant/status');
              if (statusRes.ok) {
                const statusData = await statusRes.json();
                if (!statusData.is_speaking) {
                  break; // Speaking completed!
                }
              } else {
                break;
              }
            }
            setIsSpeaking(false);
            // Re-fetch history after TTS ends — catches synthesized answers that
            // arrive after the initial "Done." early response (e.g. search_web results)
            fetchVoiceHistory();
          } else {
            addConsoleLog('Error capturing voice command.', 'error');
            await new Promise(resolve => setTimeout(resolve, 2000));
          }
        } catch (err) {
          addConsoleLog('Voice assistant server offline.', 'error');
          await new Promise(resolve => setTimeout(resolve, 5000));
        }
      }
      setIsMicActive(false);
      setIsSpeaking(false);
    };

    runLoop();

    return () => {
      active = false;
    };
  }, [isContinuousMode]);

  const fetchVoiceHistory = async () => {
    try {
      const res = await fetch('/api/memory/history?session_id=default&limit=20');
      if (res.ok) {
        const data = await res.json();
        setVoiceMessages(data);
      }
    } catch (err) {
      addConsoleLog('Failed to fetch voice history from database.', 'error');
    }
  };

  const fetchChatHistory = async () => {
    try {
      const res = await fetch('/api/memory/history?session_id=chat&limit=50');
      if (res.ok) {
        const data = await res.json();
        setChatMessages(data);
      }
    } catch (err) {
      addConsoleLog('Failed to fetch chat history from database.', 'error');
    }
  };

  const fetchPlugins = async () => {
    try {
      const res = await fetch('/api/plugins');
      if (res.ok) {
        const data = await res.json();
        setPlugins(data);
        addConsoleLog(`Loaded ${data.length} extensible assistant plugins.`);
      }
    } catch (err) {
      addConsoleLog('Failed to fetch active plugins.', 'error');
    }
  };

  const fetchSystemStatus = async () => {
    try {
      const res = await fetch('/api/system/status');
      if (res.ok) {
        const data = await res.json();
        setSystemStatus(data);
      }
    } catch (err) {
      // Quiet fail to avoid polluting log console
    }
  };

  const addConsoleLog = (message, type = 'info') => {
    const time = new Date().toLocaleTimeString();
    setConsoleLogs(prev => [
      ...prev,
      { time, text: message, type }
    ].slice(-50)); // limit to last 50 logs
  };

  const handleConfirm = async (approved) => {
    if (!pendingConfirmation) return;
    const pendingId = pendingConfirmation.pending_id;
    setPendingConfirmation(null);
    setIsSpeaking(true);

    addConsoleLog(`Resolving confirmation [${pendingId}] Approved: ${approved}`);

    try {
      const res = await fetch('/api/assistant/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pending_id: pendingId, approved })
      });

      if (res.ok) {
        fetchVoiceHistory();
        fetchChatHistory();
        addConsoleLog(approved ? 'Action executed successfully.' : 'Action cancelled by user.');
      } else {
        addConsoleLog('Error sending confirmation choice.', 'error');
      }
    } catch (err) {
      addConsoleLog('Error submitting confirmation.', 'error');
    }
  };

  const toggleMic = () => {
    if (isContinuousMode) {
      setIsContinuousMode(false);
      setIsMicActive(false);
      setIsSpeaking(false);
      handleStopSpeech();
      addConsoleLog("Continuous conversation deactivated.");
    } else {
      setIsContinuousMode(true);
      addConsoleLog("Continuous conversation activated.");
    }
  };

  const handleStopSpeech = async () => {
    try {
      await fetch('/api/assistant/stop-speech', { method: 'POST' });
      setIsSpeaking(false);
      addConsoleLog('Interrupted assistant vocalization output.');
    } catch (err) {
      // Quiet fail
    }
  };

  const latestUserMsg = [...voiceMessages].reverse().find(m => m.speaker === 'user')?.text;
  const latestAssistantMsg = [...voiceMessages].reverse().find(m => m.speaker === 'assistant')?.text;

  return (
    <div className="nova-app-container">
      
      {/* Sidebar Navigation */}
      <aside className="nova-sidebar">
        <div className="logo-section">
          <div className="logo-glow"></div>
          <h2>NOVA</h2>
          <span className="subtitle">LOCAL AI ASSISTANT</span>
        </div>

        {/* Dynamic Glowing Presence Orb */}
        <div className="orb-container">
          <div className={`orb-wave ${isMicActive ? 'wave-active' : ''}`}></div>
          <div className={`orb-wave delay-1 ${isMicActive ? 'wave-active' : ''}`}></div>
          <div className={`assistant-orb ${isSpeaking ? 'orb-speaking' : ''} ${isMicActive ? 'orb-listening' : ''}`}>
            <span className="orb-center"></span>
          </div>
          <span className="orb-status">
            {isSpeaking ? 'Speaking' : isMicActive ? 'Listening...' : 'Standby'}
          </span>
        </div>

        {/* Navigation Tabs */}
        <nav className="nav-menu">
          <button className={`nav-btn ${activeTab === 'dashboard' ? 'active' : ''}`} onClick={() => setActiveTab('dashboard')}>
            <span className="icon">📊</span> System Telemetry
          </button>
          <button className={`nav-btn ${activeTab === 'chat' ? 'active' : ''}`} onClick={() => setActiveTab('chat')}>
            <span className="icon">💬</span> Nova Chat
          </button>
          <button className={`nav-btn ${activeTab === 'plugins' ? 'active' : ''}`} onClick={() => setActiveTab('plugins')}>
            <span className="icon">🧩</span> Plugin Manager
          </button>
          <button className={`nav-btn ${activeTab === 'logs' ? 'active' : ''}`} onClick={() => setActiveTab('logs')}>
            <span className="icon">📜</span> Console Logs
          </button>
          <button className={`nav-btn ${activeTab === 'terminal' ? 'active' : ''}`} onClick={() => setActiveTab('terminal')}>
            <span className="icon">💻</span> Dev Terminal
          </button>
        </nav>

        {/* Global Controls */}
        <div className="sidebar-footer">
          <button className={`mic-toggle-btn ${isContinuousMode ? 'active' : ''}`} onClick={toggleMic}>
            {isContinuousMode ? (isMicActive ? '🎙️ Listening...' : '🎙️ Assistant Active') : '🎙️ Click to Talk'}
          </button>
          <button className="stop-speech-btn" onClick={handleStopSpeech}>
            ⏹️ Stop Speech
          </button>
          <button
            className="voice-settings-btn"
            onClick={() => setShowVoicePicker(true)}
            title="Change voice"
          >
            🎙️ Voice Settings
          </button>
        </div>
      </aside>

      {/* Main Panel */}
      <main className="nova-main">
        
        {/* Top Header Metrics Gauges */}
        <header className="main-header">
          <div className="gauge-card glass-card">
            <span className="gauge-label">CPU LOAD</span>
            <div className="gauge-bar-container">
              <div className="gauge-bar" style={{ width: `${systemStatus.cpu.percent}%` }}></div>
            </div>
            <span className="gauge-value">{systemStatus.cpu.percent}% ({systemStatus.cpu.cores} Cores)</span>
          </div>
          <div className="gauge-card glass-card">
            <span className="gauge-label">RAM FOOTPRINT</span>
            <div className="gauge-bar-container">
              <div className="gauge-bar" style={{ width: `${systemStatus.ram.percent}%` }}></div>
            </div>
            <span className="gauge-value">{systemStatus.ram.used_gb} / {systemStatus.ram.total_gb} GB ({systemStatus.ram.percent}%)</span>
          </div>
          <div className="gauge-card glass-card">
            <span className="gauge-label">STORAGE</span>
            <div className="gauge-bar-container">
              <div className="gauge-bar" style={{ width: `${systemStatus.disk.percent}%` }}></div>
            </div>
            <span className="gauge-value">{systemStatus.disk.used_gb} / {systemStatus.disk.total_gb} GB ({systemStatus.disk.percent}%)</span>
          </div>
        </header>

        {/* Voice Activity Hub */}
        <div className="voice-activity-hub glass-card">
          <div className="hub-header">
            <div className="hub-status-indicator">
              <span className={`status-dot ${isMicActive ? 'pulse-green' : isSpeaking ? 'pulse-purple' : ''}`}></span>
              <h3>Voice Activity Hub</h3>
            </div>
            <div className="hub-controls">
              <button 
                className={`hub-btn mic-btn ${isContinuousMode ? 'active' : ''}`} 
                onClick={toggleMic}
              >
                {isContinuousMode ? '🎙️ Stop Listening' : '🎙️ Start Voice Mode'}
              </button>
              {isSpeaking && (
                <button className="hub-btn stop-btn" onClick={handleStopSpeech}>
                  ⏹️ Stop Speech
                </button>
              )}
              {voiceMessages.length > 0 && (
                <button className="hub-btn clear-btn" onClick={handleClearVoiceHistory} title="Clear voice logs">
                  🗑️ Clear Logs
                </button>
              )}
            </div>
          </div>
          
          <div className="hub-dialog">
            <div className="dialog-row user-row">
              <span className="dialog-label">LATEST VOICE COMMAND</span>
              <p className="dialog-text user-text">
                {latestUserMsg ? `"${latestUserMsg}"` : 'Waiting for voice command... (Say "Nova" or click Start)'}
              </p>
            </div>
            <div className="dialog-row assistant-row">
              <span className="dialog-label">ASSISTANT RESPONSE</span>
              <p className="dialog-text assistant-text">
                {latestAssistantMsg ? latestAssistantMsg : 'I am in standby. How can I help you?'}
              </p>
            </div>
          </div>

          {/* Level 2 & 3 Interactive Safety Prompt */}
          {pendingConfirmation && (
            <div className="confirmation-banner glass-card">
              <div className="alert-header">
                <span className="alert-icon">⚠️</span>
                <h4>Security Authorization Required (Level {pendingConfirmation.security_level || 2})</h4>
              </div>
              <p className="alert-desc">{pendingConfirmation.response}</p>
              <div className="param-detail">
                <strong>Action:</strong> <code>{pendingConfirmation.action}</code><br/>
                <strong>Parameters:</strong> <code>{JSON.stringify(pendingConfirmation.parameters)}</code>
              </div>
              <div className="alert-actions">
                <button className="btn-approve" onClick={() => handleConfirm(true)}>Confirm Execution</button>
                <button className="btn-cancel" onClick={() => handleConfirm(false)}>Deny / Cancel</button>
              </div>
            </div>
          )}
        </div>

        {/* Core Tab Content Router */}
        <section className="content-body">
          
          {activeTab === 'chat' && (
            <div className="chat-tab-container glass-card">
              <div className="tab-header-row">
                <h3>Nova AI Chatbot</h3>
                {chatMessages.length > 0 && (
                  <button className="clear-chat-btn" onClick={handleClearChat}>
                    🗑️ Clear Chat
                  </button>
                )}
              </div>
              <div className="hub-dialog-scroll" ref={chatEndRef}>
                {chatMessages.length === 0 ? (
                  <div className="chat-empty-state">
                    <p>No messages yet. Send a message below to start chatting with Nova!</p>
                  </div>
                ) : (
                  chatMessages.map((m) => (
                    <div key={m.id} className={`chat-bubble-container ${m.speaker === 'user' ? 'user-container' : 'assistant-container'}`}>
                      <div className={`chat-bubble ${m.speaker === 'user' ? 'user-bubble' : 'assistant-bubble'}`}>
                        <div className="bubble-speaker">{m.speaker === 'user' ? 'You' : 'Nova'}</div>
                        <div className="bubble-text">{m.text}</div>
                        <div className="bubble-time">
                          {m.timestamp ? new Date(m.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>

              <form onSubmit={handleChatSubmit} className="hub-chat-input-form">
                <input
                  type="text"
                  value={chatInput}
                  onChange={e => setChatInput(e.target.value)}
                  placeholder="Ask Nova anything or type a command... (e.g. open youtube, run system status)"
                  className="hub-chat-text-input"
                  disabled={chatSending}
                />
                <button type="submit" disabled={chatSending || !chatInput.trim()} className="hub-chat-send-btn">
                  {chatSending ? '💬 Sending...' : 'Send'}
                </button>
              </form>
            </div>
          )}

          {activeTab === 'dashboard' && (
            <div className="dashboard-tab-container glass-card">
              <h3>System Diagnostics</h3>
              <div className="diagnose-row">
                <div className="diagnose-card">
                  <h4>Top Resource Consumers (CPU)</h4>
                  <ul>
                    {systemStatus.top_cpu_processes.slice(0, 5).map((p, i) => (
                      <li key={i}>
                        <span className="proc-name">{p.name}</span>
                        <span className="proc-stat font-mono">{p.cpu_percent}% CPU</span>
                      </li>
                    ))}
                    {systemStatus.top_cpu_processes.length === 0 && <li>No high utilization tasks active.</li>}
                  </ul>
                </div>
                <div className="diagnose-card">
                  <h4>Top Resource Consumers (RAM)</h4>
                  <ul>
                    {systemStatus.top_mem_processes.slice(0, 5).map((p, i) => (
                      <li key={i}>
                        <span className="proc-name">{p.name}</span>
                        <span className="proc-stat font-mono">{p.memory_percent}% RAM</span>
                      </li>
                    ))}
                    {systemStatus.top_mem_processes.length === 0 && <li>No high memory tasks active.</li>}
                  </ul>
                </div>
              </div>
              
              <div className="network-diagnostics">
                <h4>Network Data Flow</h4>
                <div className="network-flow-stats">
                  <div>📤 Sent: <span className="font-mono">{systemStatus.network.mb_sent} MB</span></div>
                  <div>📥 Received: <span className="font-mono">{systemStatus.network.mb_recv} MB</span></div>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'plugins' && (
            <div className="plugins-tab-container">
              <div className="tab-header-row">
                <h3>Extensible Plugins ({plugins.length})</h3>
                <button className="reload-plugins-btn" onClick={fetchPlugins}>
                  🔄 Reload Plugins
                </button>
              </div>
              <div className="plugins-grid">
                {plugins.map((p, idx) => (
                  <div key={idx} className="plugin-card glass-card">
                    <div className="plugin-card-header">
                      <h4>🧩 {p.name.toUpperCase()}</h4>
                    </div>
                    <p className="plugin-desc">{p.description}</p>
                    <div className="plugin-actions-list">
                      <strong>Registered Actions:</strong>
                      <ul>
                        {Object.entries(p.actions).map(([actName, actInfo]) => (
                          <li key={actName}>
                            <code>{actName}</code> - <span className="sec-badge">Lvl {actInfo.security_level}</span>
                            <span className="act-desc">{actInfo.description}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'logs' && (
            <div className="logs-tab-container">
              <h3>Live Console Output</h3>
              <div className="console-logs">
                {consoleLogs.map((l, idx) => (
                  <div key={idx} className={`log-line ${l.type}`}>
                    <span className="log-time">[{l.time}]</span>
                    <span className="log-text"> {l.text}</span>
                  </div>
                ))}
                {consoleLogs.length === 0 && <div className="log-empty">No logged events in current session.</div>}
              </div>
            </div>
          )}

          {activeTab === 'terminal' && (
            <div className="terminal-tab-container glass-card">
              <div className="terminal-tab-header">
                <h3>Developer Shell Console</h3>
                <span className="terminal-status-badge">⚡ Active Session (PTY)</span>
              </div>
              <div className="terminal-screen-wrapper">
                <div ref={terminalContainerRef} className="xterm-terminal-container" />
              </div>
            </div>
          )}

        </section>
      </main>
      {/* Voice Picker Modal */}
      {showVoicePicker && (
        <VoicePicker onClose={() => setShowVoicePicker(false)} />
      )}

      {/* Custom Clear Confirmation Modal */}
      {clearConfirmSession && (
        <div className="confirm-modal-overlay">
          <div className="confirm-modal-card">
            <div className="confirm-modal-header">
              <span className="confirm-modal-icon">⚠️</span>
              <h3>Clear {clearConfirmSession === 'chat' ? 'Chat History' : 'Voice Logs'}</h3>
            </div>
            <div className="confirm-modal-body">
              <p>
                Are you sure you want to permanently clear all {clearConfirmSession === 'chat' ? 'chat messages' : 'voice logs'}? This action cannot be undone.
              </p>
            </div>
            <div className="confirm-modal-footer">
              <button className="confirm-btn-cancel" onClick={() => setClearConfirmSession(null)}>
                Cancel
              </button>
              <button className="confirm-btn-danger" onClick={confirmClearHistory}>
                Clear History
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
