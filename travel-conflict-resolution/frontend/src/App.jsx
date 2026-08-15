import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Calendar,
  Plus,
  RefreshCw,
  AlertTriangle,
  Shield,
  CheckCircle,
  ChevronDown,
  ChevronUp,
  User,
  DollarSign,
  Clock,
  FileText,
  Play,
  Trash2
} from 'lucide-react';

// Fixture datasets declared locally for immediate loading
const FIXTURES = {
  duplicate_events: {
    name: "Deduplication Check (Duplicates)",
    description: "Submits duplicate events by eventId or by identical content to test idempotency.",
    events: [
      {
        "eventId": "evt_dup_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture", "museums"] }
      },
      {
        "eventId": "evt_dup_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture", "museums"] }
      },
      {
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture", "museums"] }
      },
      {
        "eventId": "evt_dup_2",
        "userId": "bob",
        "timestamp": "2026-08-15T10:01:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 800, "preferences": ["dining"] }
      },
      {
        "eventId": "evt_dup_2",
        "userId": "bob",
        "timestamp": "2026-08-15T10:01:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 800, "preferences": ["dining"] }
      }
    ]
  },
  late_events: {
    name: "Out-of-Order Check (Late Events)",
    description: "Submits events out of sequence. Bob votes at 10:02 but arrives last. The system sorts and resolves.",
    events: [
      {
        "eventId": "evt_late_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture"] }
      },
      {
        "eventId": "evt_late_2",
        "userId": "charlie",
        "timestamp": "2026-08-15T10:05:00Z",
        "action": "vote",
        "payload": { "destination": "London", "date": "2026-08-20", "budget": 400, "preferences": ["shopping"] }
      },
      {
        "eventId": "evt_late_3",
        "userId": "bob",
        "timestamp": "2026-08-15T10:02:00Z",
        "action": "vote",
        "payload": { "destination": "Tokyo", "date": "2026-08-20", "budget": 800, "preferences": ["food"] }
      }
    ]
  },
  conflicting_votes: {
    name: "AI Model Conflict (Slot & Budget)",
    description: "Three users vote for different destinations & budgets. AI model chooses winner based on priorities, recency, and fairness.",
    events: [
      {
        "eventId": "evt_conf_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture"], "priority": 3 }
      },
      {
        "eventId": "evt_conf_2",
        "userId": "bob",
        "timestamp": "2026-08-15T10:01:00Z",
        "action": "vote",
        "payload": { "destination": "Tokyo", "date": "2026-08-20", "budget": 1000, "preferences": ["food"], "priority": 1 }
      },
      {
        "eventId": "evt_conf_3",
        "userId": "organizer",
        "timestamp": "2026-08-15T10:02:00Z",
        "action": "vote",
        "payload": { "destination": "London", "date": "2026-08-20", "budget": 500, "preferences": ["shopping"], "priority": 5 }
      }
    ]
  },
  incomplete_inputs: {
    name: "Group Imputation (Partial Inputs)",
    description: "Submits votes with missing budgets or tags. Bob's budget is imputed to 600 using group average history.",
    events: [
      {
        "eventId": "evt_inc_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture"] }
      },
      {
        "eventId": "evt_inc_2",
        "userId": "bob",
        "timestamp": "2026-08-15T10:01:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20" }
      },
      {
        "eventId": "evt_inc_3",
        "userId": "charlie",
        "timestamp": "2026-08-15T10:02:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": null, "preferences": null }
      }
    ]
  },
  partial_state_changes: {
    name: "Dynamic Lifecycles (Edits & Cancels)",
    description: "Simulates mind-changes. Alice edits destination to Tokyo to align with Bob, then Bob cancels, leaving Tokyo resolved.",
    events: [
      {
        "eventId": "evt_part_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": { "destination": "Paris", "date": "2026-08-20", "budget": 600, "preferences": ["culture"] }
      },
      {
        "eventId": "evt_part_2",
        "userId": "bob",
        "timestamp": "2026-08-15T10:01:00Z",
        "action": "vote",
        "payload": { "destination": "Tokyo", "date": "2026-08-20", "budget": 1000, "preferences": ["food"] }
      },
      {
        "eventId": "evt_part_3",
        "userId": "alice",
        "timestamp": "2026-08-15T10:02:00Z",
        "action": "edit",
        "payload": { "destination": "Tokyo", "date": "2026-08-20", "budget": 700, "preferences": ["culture", "food"] }
      },
      {
        "eventId": "evt_part_4",
        "userId": "bob",
        "timestamp": "2026-08-15T10:03:00Z",
        "action": "cancel",
        "payload": { "destination": "Tokyo", "date": "2026-08-20" }
      },
      {
        "eventId": "evt_part_5",
        "userId": "alice",
        "timestamp": "2026-08-15T10:04:00Z",
        "action": "edit",
        "payload": { "destination": "Tokyo", "date": "2026-08-20", "budget": 750, "preferences": ["culture", "food", "anime"] }
      }
    ]
  }
};

function App() {
  const [itinerary, setItinerary] = useState({ version: 0, days: {}, users: {} });
  const [auditLog, setAuditLog] = useState([]);
  const [rawEvents, setRawEvents] = useState([]);
  const [policy, setPolicy] = useState("AI_MODEL");
  
  // Form State
  const [formUserId, setFormUserId] = useState("alice");
  const [formAction, setFormAction] = useState("vote");
  const [formDate, setFormDate] = useState("2026-08-20");
  const [formDest, setFormDest] = useState("Paris");
  const [formBudget, setFormBudget] = useState("600");
  const [formPrefs, setFormPrefs] = useState("culture, museums");
  const [formPriority, setFormPriority] = useState("1");
  
  // UI Control
  const [isPlayingFixture, setIsPlayingFixture] = useState(false);
  const [selectedFixtureKey, setSelectedFixtureKey] = useState("conflicting_votes");
  const [expandedDate, setExpandedDate] = useState(null);
  const [activeTab, setActiveTab] = useState("itinerary"); // 'itinerary' | 'audit' | 'events'

  // Fetch current state
  const fetchState = async () => {
    try {
      const res = await fetch('/api/state');
      const data = await res.json();
      if (data.itinerary) setItinerary(data.itinerary);
      if (data.auditLog) setAuditLog(data.auditLog);
      if (data.policy) setPolicy(data.policy);
    } catch (err) {
      console.error("Error fetching state:", err);
    }
  };

  // Fetch raw event list
  const fetchEvents = async () => {
    try {
      const res = await fetch('/api/events');
      const data = await res.json();
      if (data.events) setRawEvents(data.events);
    } catch (err) {
      console.error("Error fetching events:", err);
    }
  };

  useEffect(() => {
    fetchState();
    fetchEvents();
  }, []);

  // Handle Policy change
  const handlePolicyChange = async (newPolicy) => {
    try {
      const res = await fetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ policy: newPolicy })
      });
      const data = await res.json();
      if (data.status === 'success') {
        setPolicy(data.policy);
        setItinerary(data.itinerary);
        setAuditLog(data.auditLog);
      }
    } catch (err) {
      console.error("Error changing policy:", err);
    }
  };

  // Reset Server State
  const handleReset = async () => {
    try {
      const res = await fetch('/api/reset', { method: 'POST' });
      const data = await res.json();
      if (data.status === 'success') {
        setItinerary({ version: 0, days: {}, users: {} });
        setAuditLog([]);
        setRawEvents([]);
      }
    } catch (err) {
      console.error("Error resetting state:", err);
    }
  };

  // Form Submit
  const handleFormSubmit = async (e) => {
    e.preventDefault();
    const eventPayload = {
      userId: formUserId,
      timestamp: new Date().toISOString(),
      action: formAction,
      payload: {
        date: formDate,
        destination: formAction !== 'cancel' ? formDest : undefined,
        budget: formAction !== 'cancel' && formBudget ? parseInt(formBudget) : undefined,
        preferences: formAction !== 'cancel' && formPrefs ? formPrefs.split(',').map(s => s.trim()).filter(Boolean) : undefined,
        priority: parseInt(formPriority)
      }
    };

    try {
      const res = await fetch('/api/events', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(eventPayload)
      });
      const data = await res.json();
      if (data.status === 'success') {
        setItinerary(data.itinerary);
        setAuditLog(data.auditLog);
        fetchEvents();
      }
    } catch (err) {
      console.error("Error submitting event:", err);
    }
  };

  // Play Fixture sequentially
  const handlePlayFixture = async () => {
    setIsPlayingFixture(true);
    await handleReset();
    
    const fixture = FIXTURES[selectedFixtureKey];
    for (let i = 0; i < fixture.events.length; i++) {
      const event = fixture.events[i];
      try {
        const res = await fetch('/api/events', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(event)
        });
        const data = await res.json();
        if (data.status === 'success') {
          setItinerary(data.itinerary);
          setAuditLog(data.auditLog);
          setRawEvents(prev => [...prev, data.event]);
        }
      } catch (err) {
        console.error("Error playing fixture event:", err);
      }
      // Delay to visualize step-by-step
      await new Promise(resolve => setTimeout(resolve, 600));
    }
    setIsPlayingFixture(false);
  };

  const datesList = Object.keys(itinerary.days).sort();

  return (
    <div className="dashboard-container">
      {/* Header Banner */}
      <header className="header-banner animate-fade-in">
        <div className="logo-section">
          <h1>
            <Sparkles style={{ display: 'inline', marginRight: '8px', verticalAlign: 'middle', color: '#a78bfa' }} />
            AI Co-Travel Resolver
          </h1>
          <p>Deterministic Real-Time Collaborative Conflict Resolution Dashboard</p>
        </div>
        
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
          {/* Policy Selector */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <label style={{ fontSize: '11px', textTransform: 'uppercase', color: 'var(--text-muted)' }}>Resolution Policy</label>
            <select
              className="select-control"
              value={policy}
              onChange={(e) => handlePolicyChange(e.target.value)}
              disabled={isPlayingFixture}
              style={{ padding: '8px 36px 8px 12px' }}
            >
              <option value="AI_MODEL">🧠 AI Decision Tree Model</option>
              <option value="FCFS">⏰ First-Come-First-Served (FCFS)</option>
              <option value="PRIORITY">👑 User Priority Weights</option>
              <option value="DEMOCRACY">🗳️ Democracy (Most Votes)</option>
            </select>
          </div>

          <button className="btn-secondary" onClick={handleReset} style={{ alignSelf: 'flex-end', height: '42px' }} disabled={isPlayingFixture}>
            <Trash2 size={16} /> Reset
          </button>
        </div>
      </header>

      <div className="main-grid">
        {/* Left Control Column */}
        <aside style={{ display: 'flex', flexDirection: 'column', gap: '30px' }} className="animate-fade-in">
          {/* Fixture Player panel */}
          <div className="glass-panel">
            <h3 style={{ marginBottom: '12px', fontSize: '18px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Play size={18} style={{ color: 'var(--secondary-accent)' }} /> Scenarios Player
            </h3>
            <p style={{ fontSize: '13px', color: 'var(--text-muted)', marginBottom: '16px' }}>
              Select an edge-case fixture and play it to watch how events reorder, deduplicate, and resolve conflicts.
            </p>
            
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginBottom: '16px' }}>
              <select
                className="select-control"
                value={selectedFixtureKey}
                onChange={(e) => setSelectedFixtureKey(e.target.value)}
                disabled={isPlayingFixture}
              >
                {Object.keys(FIXTURES).map(key => (
                  <option key={key} value={key}>{FIXTURES[key].name}</option>
                ))}
              </select>
              
              <div style={{ fontSize: '12px', background: 'rgba(0,0,0,0.2)', padding: '10px', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.05)', color: 'var(--text-muted)' }}>
                {FIXTURES[selectedFixtureKey].description}
              </div>
            </div>

            <button
              className="btn-primary"
              onClick={handlePlayFixture}
              disabled={isPlayingFixture}
              style={{ width: '100%', justifyContent: 'center' }}
            >
              {isPlayingFixture ? (
                <>
                  <RefreshCw className="animate-spin" size={16} /> Playing Steps...
                </>
              ) : (
                <>
                  <Play size={16} /> Play Scenario Flow
                </>
              )}
            </button>
          </div>

          {/* Interactive Form Panel */}
          <div className="glass-panel">
            <h3 style={{ marginBottom: '16px', fontSize: '18px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Plus size={18} style={{ color: 'var(--primary-accent)' }} /> Push Live Vote
            </h3>
            
            <form onSubmit={handleFormSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div>
                <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>User Profile</label>
                <select className="select-control" value={formUserId} onChange={(e) => setFormUserId(e.target.value)}>
                  <option value="alice">Alice (Priority 3)</option>
                  <option value="bob">Bob (Priority 2)</option>
                  <option value="charlie">Charlie (Priority 1)</option>
                  <option value="organizer">Organizer (Priority 5)</option>
                  <option value="guest">Guest (Priority 1)</option>
                </select>
              </div>

              <div>
                <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>Action type</label>
                <select className="select-control" value={formAction} onChange={(e) => setFormAction(e.target.value)}>
                  <option value="vote">Vote / Propose</option>
                  <option value="edit">Edit Preference</option>
                  <option value="cancel">Cancel Vote</option>
                </select>
              </div>

              <div>
                <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>Target Date</label>
                <input type="date" className="input-control" value={formDate} onChange={(e) => setFormDate(e.target.value)} required />
              </div>

              {formAction !== 'cancel' && (
                <>
                  <div>
                    <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>Destination</label>
                    <input type="text" className="input-control" value={formDest} onChange={(e) => setFormDest(e.target.value)} placeholder="e.g. Paris, Tokyo" required />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
                    <div>
                      <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>Budget ($)</label>
                      <input type="number" className="input-control" value={formBudget} onChange={(e) => setFormBudget(e.target.value)} placeholder="e.g. 500" />
                    </div>
                    <div>
                      <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>User Priority Override</label>
                      <input type="number" className="input-control" value={formPriority} onChange={(e) => setFormPriority(e.target.value)} min="1" max="5" />
                    </div>
                  </div>

                  <div>
                    <label style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>Preferences (comma-separated)</label>
                    <input type="text" className="input-control" value={formPrefs} onChange={(e) => setFormPrefs(e.target.value)} placeholder="culture, shopping, museums" />
                  </div>
                </>
              )}

              <button type="submit" className="btn-primary" style={{ marginTop: '8px', width: '100%', justifyContent: 'center' }}>
                <Plus size={16} /> Send Event to Log
              </button>
            </form>
          </div>
        </aside>

        {/* Right Tabbed Results Column */}
        <main style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          {/* Tab selector */}
          <div style={{ display: 'flex', gap: '8px', borderBottom: '1px solid var(--glass-border)', paddingBottom: '12px' }}>
            <button
              className={`btn-secondary ${activeTab === 'itinerary' ? 'btn-primary' : ''}`}
              onClick={() => setActiveTab('itinerary')}
              style={{ background: activeTab === 'itinerary' ? undefined : 'rgba(255,255,255,0.02)' }}
            >
              <Calendar size={16} /> Itinerary State (v{itinerary.version})
            </button>
            <button
              className={`btn-secondary ${activeTab === 'audit' ? 'btn-primary' : ''}`}
              onClick={() => setActiveTab('audit')}
              style={{ background: activeTab === 'audit' ? undefined : 'rgba(255,255,255,0.02)' }}
            >
              <Shield size={16} /> AI Audit trail ({auditLog.length})
            </button>
            <button
              className={`btn-secondary ${activeTab === 'events' ? 'btn-primary' : ''}`}
              onClick={() => setActiveTab('events')}
              style={{ background: activeTab === 'events' ? undefined : 'rgba(255,255,255,0.02)' }}
            >
              <FileText size={16} /> Recorded events log ({rawEvents.length})
            </button>
          </div>

          {/* Active Tab Contents */}
          {activeTab === 'itinerary' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }} className="animate-fade-in">
              {datesList.length === 0 ? (
                <div className="glass-panel" style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-muted)' }}>
                  <Calendar size={48} style={{ strokeWidth: 1, marginBottom: '16px', color: 'var(--primary-accent)' }} />
                  <p>Itinerary is empty. Try pushing a live vote or running a scenario play!</p>
                </div>
              ) : (
                datesList.map(date => {
                  const day = itinerary.days[date];
                  const hasConflict = auditLog.some(log => log.date === date);
                  const isExpanded = expandedDate === date;
                  const votes = Object.values(day.votes);
                  
                  return (
                    <div key={date} className="glass-panel" style={{ borderLeft: hasConflict ? '4px solid var(--warning-accent)' : '1px solid var(--glass-border)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                            <h3 style={{ fontSize: '20px', fontWeight: '600' }}>{date}</h3>
                            {hasConflict && (
                              <span className="badge badge-orange">
                                <AlertTriangle size={12} /> Conflict Resolved
                              </span>
                            )}
                          </div>
                          
                          <div style={{ display: 'flex', gap: '16px', marginTop: '8px', color: 'var(--text-muted)', fontSize: '14px' }}>
                            <span>Votes: <strong>{votes.length}</strong></span>
                            {day.budget && (
                              <span>Resolved Budget: <strong>${day.budget}</strong></span>
                            )}
                          </div>
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                          <div style={{ textAlign: 'right' }}>
                            {day.destination ? (
                              <div style={{ fontSize: '22px', fontWeight: '700', color: 'var(--success-accent)', background: 'rgba(16, 185, 129, 0.08)', padding: '4px 16px', borderRadius: '8px', border: '1px solid rgba(16, 185, 129, 0.2)' }}>
                                {day.destination}
                              </div>
                            ) : (
                              <span style={{ fontStyle: 'italic', color: 'var(--text-dim)' }}>Unscheduled</span>
                            )}
                          </div>

                          <button
                            className="btn-secondary"
                            onClick={() => setExpandedDate(isExpanded ? null : date)}
                            style={{ padding: '8px' }}
                          >
                            {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                          </button>
                        </div>
                      </div>

                      {/* Display Preferences */}
                      {day.preferences && day.preferences.length > 0 && (
                        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '16px', borderTop: '1px solid rgba(255,255,255,0.05)', paddingTop: '12px' }}>
                          {day.preferences.map(pref => (
                            <span key={pref} style={{ fontSize: '11px', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.08)', padding: '2px 8px', borderRadius: '4px', color: 'var(--text-muted)' }}>
                              #{pref}
                            </span>
                          ))}
                        </div>
                      )}

                      {/* Expanded Vote Breakdown */}
                      {isExpanded && (
                        <div style={{ marginTop: '20px', background: 'rgba(0,0,0,0.2)', border: '1px solid rgba(255,255,255,0.03)', borderRadius: '10px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }} className="animate-fade-in">
                          <h4 style={{ fontSize: '14px', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-muted)', borderBottom: '1px solid rgba(255,255,255,0.05)', paddingBottom: '6px' }}>
                            Attendee Votes Breakdown
                          </h4>
                          {votes.length === 0 ? (
                            <p style={{ fontStyle: 'italic', fontSize: '13px', color: 'var(--text-dim)' }}>No active votes.</p>
                          ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                              {votes.map(vote => (
                                <div key={vote.userId} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '14px' }}>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                    <User size={14} style={{ color: 'var(--primary-accent)' }} />
                                    <span>
                                      <strong>{vote.userId}</strong> 
                                      <span style={{ color: 'var(--text-dim)', fontSize: '12px', marginLeft: '6px' }}>
                                        (Priority {itinerary.users[vote.userId]?.priority || 1})
                                      </span>
                                    </span>
                                  </div>
                                  <div style={{ display: 'flex', gap: '16px' }}>
                                    <span style={{ color: vote.destination === day.destination ? 'var(--success-accent)' : 'var(--text-dim)', fontWeight: vote.destination === day.destination ? '600' : 'normal' }}>
                                      🎯 {vote.destination}
                                    </span>
                                    <span>💵 ${vote.budget}</span>
                                  </div>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          )}

          {activeTab === 'audit' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }} className="animate-fade-in">
              {auditLog.length === 0 ? (
                <div className="glass-panel" style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-muted)' }}>
                  <Shield size={48} style={{ strokeWidth: 1, marginBottom: '16px', color: 'var(--success-accent)' }} />
                  <p>No conflicts detected in the current event timeline. Audit trail is clean!</p>
                </div>
              ) : (
                auditLog.map((log, index) => (
                  <div key={index} className="glass-panel" style={{ borderLeft: '4px solid var(--primary-accent)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '10px', marginBottom: '12px' }}>
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span className="badge badge-purple">Version {log.version}</span>
                          <span style={{ fontSize: '14px', color: 'var(--text-muted)' }}>{log.date}</span>
                        </div>
                        <h4 style={{ fontSize: '18px', fontWeight: '600', marginTop: '6px' }}>
                          Resolved: {log.conflictType.replace('_', ' ')}
                        </h4>
                      </div>
                      
                      <div style={{ textAlign: 'right', fontSize: '12px', color: 'var(--text-dim)' }}>
                        <div>Event: {log.eventId}</div>
                        <div>User: {log.userId} ({log.action})</div>
                      </div>
                    </div>

                    {/* Candidates Table */}
                    <div style={{ marginBottom: '16px', overflowX: 'auto' }}>
                      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px', textAlign: 'left' }}>
                        <thead>
                          <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.07)', color: 'var(--text-muted)' }}>
                            <th style={{ padding: '8px' }}>Voter</th>
                            <th style={{ padding: '8px' }}>Proposed Destination</th>
                            <th style={{ padding: '8px' }}>Proposed Budget</th>
                            {log.resolution.voterScores && Object.keys(log.resolution.voterScores).length > 0 && (
                              <th style={{ padding: '8px', textAlign: 'right' }}>AI Model Score</th>
                            )}
                          </tr>
                        </thead>
                        <tbody>
                          {log.candidates.map(c => {
                            const isWinner = c.destination === log.resolution.winningDestination;
                            const aiScore = log.resolution.voterScores?.[c.userId];
                            return (
                              <tr key={c.userId} style={{ borderBottom: '1px solid rgba(255,255,255,0.03)', background: isWinner ? 'rgba(16,185,129,0.04)' : undefined }}>
                                <td style={{ padding: '8px', fontWeight: isWinner ? '600' : 'normal', color: isWinner ? 'var(--success-accent)' : undefined }}>
                                  {c.userId}
                                </td>
                                <td style={{ padding: '8px', fontWeight: isWinner ? '600' : 'normal', color: isWinner ? 'var(--success-accent)' : undefined }}>
                                  {c.destination} {isWinner && "🏆"}
                                </td>
                                <td style={{ padding: '8px' }}>${c.budget}</td>
                                {log.resolution.voterScores && Object.keys(log.resolution.voterScores).length > 0 && (
                                  <td style={{ padding: '8px', textAlign: 'right', fontWeight: 'bold' }}>
                                    {aiScore !== undefined ? aiScore.toFixed(4) : '-'}
                                  </td>
                                )}
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    {/* Explanation */}
                    <div style={{ background: 'rgba(0,0,0,0.2)', padding: '12px 16px', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.03)', fontSize: '14px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontWeight: '600', marginBottom: '4px', color: 'var(--primary-accent)' }}>
                        <Shield size={14} /> Decision Details
                      </div>
                      <p style={{ color: 'var(--text-main)', lineHeight: '1.4' }}>
                        {log.resolution.explanation}
                      </p>
                      {log.resolution.imputed && Object.keys(log.resolution.imputed).length > 0 && (
                        <div style={{ marginTop: '8px', fontSize: '12px', borderTop: '1px solid rgba(255,255,255,0.05)', paddingTop: '6px', color: 'var(--warning-accent)' }}>
                          <strong>System Imputation:</strong> {Object.values(log.resolution.imputed).join('; ')}
                        </div>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === 'events' && (
            <div className="glass-panel animate-fade-in" style={{ padding: '16px' }}>
              <h3 style={{ marginBottom: '16px', fontSize: '18px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Clock size={18} style={{ color: 'var(--text-muted)' }} /> Event Sourcing Log
              </h3>
              
              {rawEvents.length === 0 ? (
                <p style={{ fontStyle: 'italic', color: 'var(--text-dim)', textAlign: 'center', padding: '40px 0' }}>No events recorded yet.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  {rawEvents.map((evt, idx) => {
                    // Check if event is out-of-order in index vs timestamp ordering
                    let isLate = false;
                    if (idx > 0) {
                      const prevTs = new Date(rawEvents[idx-1].timestamp);
                      const currTs = new Date(evt.timestamp);
                      if (currTs < prevTs) {
                        isLate = true;
                      }
                    }
                    
                    return (
                      <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(0,0,0,0.15)', border: isLate ? '1px solid var(--warning-accent)' : '1px solid rgba(255,255,255,0.03)', borderRadius: '8px', padding: '10px 16px', fontSize: '13px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                          <span style={{ color: 'var(--text-dim)', fontWeight: 'bold' }}>#{idx+1}</span>
                          <span className={`badge ${evt.action === 'vote' ? 'badge-green' : evt.action === 'edit' ? 'badge-purple' : 'badge-red'}`}>
                            {evt.action}
                          </span>
                          <span>
                            User: <strong>{evt.userId}</strong>
                          </span>
                          {evt.payload?.destination && (
                            <span>
                              Target: <strong>{evt.payload.destination}</strong> ({evt.payload.date})
                            </span>
                          )}
                          {isLate && (
                            <span className="badge badge-orange" style={{ fontSize: '9px', padding: '1px 6px' }}>LATE ARRIVAL</span>
                          )}
                        </div>

                        <div style={{ display: 'flex', gap: '16px', color: 'var(--text-dim)' }}>
                          {evt.payload?.budget && <span>Budget: ${evt.payload.budget}</span>}
                          <span>{new Date(evt.timestamp).toLocaleTimeString()}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
