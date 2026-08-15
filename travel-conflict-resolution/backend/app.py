import os
import json
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS

try:
    from backend.conflict_resolver import reconstruct_state
except ImportError:
    from conflict_resolver import reconstruct_state

app = Flask(__name__, static_folder='static', static_url_path='')
CORS(app)  # Enable Cross-Origin Resource Sharing for React frontend

@app.route("/")
def index():
    return app.send_static_file("index.html")

# In-memory store
events_store = []
current_policy = "AI_MODEL"
current_itinerary = {
    "version": 0,
    "lastUpdated": None,
    "days": {},
    "users": {}
}
current_audit_log = []
processed_events_cache = {}

EVENT_LOG_PATH = os.path.join(os.path.dirname(__file__), "event_log.json")

def load_events():
    """Load persisted events from event_log.json on startup."""
    global events_store, current_itinerary, current_audit_log
    if os.path.exists(EVENT_LOG_PATH):
        try:
            with open(EVENT_LOG_PATH, "r") as f:
                events_store = json.load(f)
            print(f"Loaded {len(events_store)} events from {EVENT_LOG_PATH}.")
            recalculate_state()
        except Exception as e:
            print(f"Error loading event log: {e}")
            events_store = []

def save_events():
    """Save the event list to event_log.json."""
    try:
        with open(EVENT_LOG_PATH, "w") as f:
            json.dump(events_store, f, indent=2)
    except Exception as e:
        print(f"Error saving events to log file: {e}")

def recalculate_state():
    """Replays all loaded events with the current policy to update state, and populates the response cache."""
    global current_itinerary, current_audit_log, processed_events_cache
    processed_events_cache = {}
    
    # Reconstruct final state
    current_itinerary, current_audit_log = reconstruct_state(events_store, policy=current_policy)
    
    # Replay sequentially to cache responses
    from backend.conflict_resolver import get_event_hash
    for k in range(1, len(events_store) + 1):
        sub_events = events_store[:k]
        sub_itinerary, sub_audit_log = reconstruct_state(sub_events, policy=current_policy)
        
        last_evt = sub_events[-1]
        evt_id = last_evt.get("eventId")
        evt_hash = get_event_hash(last_evt)
        
        cached_response = {
            "status": "success",
            "event": last_evt,
            "itinerary": sub_itinerary,
            "auditLog": sub_audit_log
          }
        
        if evt_id:
            processed_events_cache[evt_id] = cached_response
        processed_events_cache[evt_hash] = cached_response

@app.route("/events", methods=["POST"])
def post_event():
    global events_store, processed_events_cache
    try:
        event = request.get_json()
        if not event:
            return jsonify({"status": "error", "message": "Missing JSON body"}), 400
        
        # 1. Enforce strict schema validation
        if "eventId" not in event or not isinstance(event["eventId"], str) or not event["eventId"].strip():
            return jsonify({"status": "error", "message": "Missing or invalid eventId. Every event must have a non-empty string eventId."}), 400
            
        if "userId" not in event or not isinstance(event["userId"], str) or not event["userId"].strip():
            return jsonify({"status": "error", "message": "Missing or invalid userId."}), 400
            
        if "timestamp" not in event or not isinstance(event["timestamp"], str) or not event["timestamp"].strip():
            return jsonify({"status": "error", "message": "Missing or invalid timestamp."}), 400
            
        # Validate timestamp is valid ISO 8601
        try:
            ts_str = event["timestamp"]
            if ts_str.endswith('Z'):
                ts_str = ts_str[:-1] + '+00:00'
            datetime.fromisoformat(ts_str)
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid timestamp format. Must be ISO 8601."}), 400
            
        if "action" not in event or event["action"] not in ("vote", "edit", "cancel"):
            return jsonify({"status": "error", "message": "Invalid or missing action. Must be vote, edit, or cancel."}), 400
            
        if "payload" not in event or not isinstance(event["payload"], dict):
            return jsonify({"status": "error", "message": "Missing or invalid payload."}), 400
            
        # 2. Check Idempotency Cache
        evt_id = event["eventId"]
        from backend.conflict_resolver import get_event_hash
        evt_hash = get_event_hash(event)
        
        if evt_id in processed_events_cache:
            return jsonify(processed_events_cache[evt_id])
        if evt_hash in processed_events_cache:
            return jsonify(processed_events_cache[evt_hash])
            
        # 3. Add to store
        events_store.append(event)
        
        # 4. Recalculate
        recalculate_state()
        
        # 5. Save to disk
        save_events()
        
        return jsonify(processed_events_cache[evt_id])
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/events", methods=["GET"])
def get_events():
    return jsonify({"events": events_store})

@app.route("/state", methods=["GET"])
def get_state():
    return jsonify({
        "itinerary": current_itinerary,
        "auditLog": current_audit_log,
        "policy": current_policy
    })

@app.route("/replay", methods=["POST"])
def post_replay():
    global events_store, current_policy, current_itinerary, current_audit_log
    try:
        data = request.get_json()
        if not data or "events" not in data:
            return jsonify({"status": "error", "message": "Missing 'events' list in request body"}), 400
        
        replay_events = data["events"]
        policy = data.get("policy", current_policy)
        
        # Sandbox replay
        rep_itinerary, rep_audit_log = reconstruct_state(replay_events, policy=policy)
        
        # If 'applyToState' flag is true, update the server's main state
        if data.get("applyToState", False):
            events_store = list(replay_events)
            current_policy = policy
            current_itinerary = rep_itinerary
            current_audit_log = rep_audit_log
            save_events()
            
        return jsonify({
            "status": "success",
            "itinerary": rep_itinerary,
            "auditLog": rep_audit_log
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/reset", methods=["POST"])
def post_reset():
    global events_store, current_itinerary, current_audit_log
    events_store = []
    current_itinerary = {
        "version": 0,
        "lastUpdated": None,
        "days": {},
        "users": {}
    }
    current_audit_log = []
    
    # Remove persisted file if exists
    if os.path.exists(EVENT_LOG_PATH):
        try:
            os.remove(EVENT_LOG_PATH)
        except Exception as e:
            print(f"Error removing log: {e}")
            
    return jsonify({"status": "success", "message": "State reset successfully."})

@app.route("/config", methods=["GET", "POST"])
def manage_config():
    global current_policy
    if request.method == "POST":
        data = request.get_json()
        if not data or "policy" not in data:
            return jsonify({"status": "error", "message": "Missing 'policy' field"}), 400
            
        policy = data["policy"]
        if policy not in ("AI_MODEL", "FCFS", "DEMOCRACY", "PRIORITY"):
            return jsonify({"status": "error", "message": "Invalid policy"}), 400
            
        current_policy = policy
        recalculate_state()
        return jsonify({
            "status": "success",
            "policy": current_policy,
            "itinerary": current_itinerary,
            "auditLog": current_audit_log
        })
    else:
        return jsonify({
            "policy": current_policy,
            "availablePolicies": ["AI_MODEL", "FCFS", "DEMOCRACY", "PRIORITY"]
        })

def generate_fixture_audit_logs():
    """Generates the audit/decision-trace JSON output for each fixture and saves it to the /audit-logs/ directory."""
    try:
        # Get workspace root directory
        workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        audit_logs_dir = os.path.join(workspace_dir, "audit-logs")
        os.makedirs(audit_logs_dir, exist_ok=True)
        
        fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
        if not os.path.exists(fixtures_dir):
            print(f"Fixtures directory not found at {fixtures_dir}")
            return
            
        for filename in os.listdir(fixtures_dir):
            if filename.endswith(".json"):
                fixture_path = os.path.join(fixtures_dir, filename)
                with open(fixture_path, "r") as f:
                    fixture_events = json.load(f)
                
                # Replay events
                _, audit_log = reconstruct_state(fixture_events, policy="AI_MODEL")
                
                # Save audit log
                fixture_name = os.path.splitext(filename)[0]
                output_path = os.path.join(audit_logs_dir, f"{fixture_name}_audit.json")
                with open(output_path, "w") as out:
                    json.dump(audit_log, out, indent=2)
                print(f"Generated audit log for fixture {fixture_name} at {output_path}")
    except Exception as e:
        print(f"Error generating fixture audit logs: {e}")

# Load log on app start
load_events()
generate_fixture_audit_logs()

if __name__ == "__main__":
    # Runs on port 5000 by default
    app.run(host="127.0.0.1", port=5000, debug=True)
