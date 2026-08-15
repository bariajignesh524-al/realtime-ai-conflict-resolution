import os
import sys
import json
import pytest

# Add backend directory to sys.path so we can import from backend
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.conflict_resolver import reconstruct_state, get_event_hash, parse_timestamp
from backend.model_loader import predict_score

def test_event_hash():
    event1 = {
        "userId": "alice",
        "action": "vote",
        "payload": {"destination": "Paris", "budget": 600}
    }
    event2 = {
        "userId": "alice",
        "action": "vote",
        "payload": {"budget": 600, "destination": "Paris"}
    }
    # Payload keys should sort, resulting in identical hashes
    assert get_event_hash(event1) == get_event_hash(event2)

def test_deduplication():
    events = [
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20"}
        },
        # Duplicate ID
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20"}
        },
        # Duplicate by content (no ID)
        {
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20"}
        },
        {
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20"}
        }
    ]
    itinerary, audit_log = reconstruct_state(events, policy="AI_MODEL")
    # Only 1 unique event should remain
    assert itinerary["version"] == 1
    assert len(itinerary["days"]["2026-08-20"]["votes"]) == 1

def test_reordering():
    events = [
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20", "budget": 600}
        },
        {
            "eventId": "evt3",
            "userId": "charlie",
            "timestamp": "2026-08-15T10:05:00Z",
            "action": "vote",
            "payload": {"destination": "London", "date": "2026-08-20", "budget": 400}
        },
        # Late event (arrives 3rd, but has timestamp in-between)
        {
            "eventId": "evt2",
            "userId": "bob",
            "timestamp": "2026-08-15T10:02:00Z",
            "action": "vote",
            "payload": {"destination": "Tokyo", "date": "2026-08-20", "budget": 800}
        }
    ]
    itinerary, audit_log = reconstruct_state(events, policy="FCFS")
    # FCFS should pick the earliest vote: Alice (10:00:00) vs Bob (10:02:00) vs Charlie (10:05:00)
    # The sorted list makes Alice the earliest, so Paris should win
    assert itinerary["version"] == 3
    assert itinerary["days"]["2026-08-20"]["destination"] == "Paris"

def test_ai_model_conflict_resolution():
    # Set priorities: alice=3, bob=2, charlie=1. 
    # alice and bob propose different destinations.
    events = [
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20", "budget": 600, "priority": 4} # High priority
        },
        {
            "eventId": "evt2",
            "userId": "bob",
            "timestamp": "2026-08-15T10:01:00Z",
            "action": "vote",
            "payload": {"destination": "Tokyo", "date": "2026-08-20", "budget": 1000, "priority": 1} # Low priority
        }
    ]
    itinerary, audit_log = reconstruct_state(events, policy="AI_MODEL")
    # Version 2. Audit log should capture destination conflict resolution
    assert itinerary["version"] == 2
    assert len(audit_log) == 1
    assert audit_log[0]["conflictType"] == "destination_conflict"
    # Alice should win due to priority 4 vs 1
    assert itinerary["days"]["2026-08-20"]["destination"] == "Paris"

def test_cancel_resolves_conflict():
    events = [
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20", "budget": 600}
        },
        {
            "eventId": "evt2",
            "userId": "bob",
            "timestamp": "2026-08-15T10:01:00Z",
            "action": "vote",
            "payload": {"destination": "Tokyo", "date": "2026-08-20", "budget": 800}
        },
        # Cancel Bob's vote
        {
            "eventId": "evt3",
            "userId": "bob",
            "timestamp": "2026-08-15T10:02:00Z",
            "action": "cancel",
            "payload": {"date": "2026-08-20"}
        }
    ]
    itinerary, audit_log = reconstruct_state(events, policy="AI_MODEL")
    assert itinerary["version"] == 3
    # Paris should be sole destination now with no active conflict
    assert itinerary["days"]["2026-08-20"]["destination"] == "Paris"
    assert len(itinerary["days"]["2026-08-20"]["votes"]) == 1

def test_budget_imputation():
    events = [
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20", "budget": 600}
        },
        {
            "eventId": "evt2",
            "userId": "bob",
            "timestamp": "2026-08-15T10:01:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20"}  # Missing budget
        }
    ]
    itinerary, audit_log = reconstruct_state(events, policy="AI_MODEL")
    # Bob's budget should be imputed to Alice's budget (600) for Paris
    bob_vote = itinerary["days"]["2026-08-20"]["votes"]["bob"]
    assert bob_vote["budget"] == 600

import random

def test_replay_determinism():
    events = [
        {
            "eventId": "evt1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20", "budget": 600}
        },
        {
            "eventId": "evt2",
            "userId": "bob",
            "timestamp": "2026-08-15T10:01:00Z",
            "action": "vote",
            "payload": {"destination": "Tokyo", "date": "2026-08-20", "budget": 800}
        },
        {
            "eventId": "evt3",
            "userId": "charlie",
            "timestamp": "2026-08-15T10:02:00Z",
            "action": "vote",
            "payload": {"destination": "London", "date": "2026-08-20", "budget": 500}
        },
        {
            "eventId": "evt4",
            "userId": "alice",
            "timestamp": "2026-08-15T10:03:00Z",
            "action": "edit",
            "payload": {"destination": "Tokyo", "date": "2026-08-20", "budget": 750}
        },
        {
            "eventId": "evt5",
            "userId": "bob",
            "timestamp": "2026-08-15T10:04:00Z",
            "action": "cancel",
            "payload": {"date": "2026-08-20"}
        }
    ]
    
    # Base run
    base_itinerary, base_audit = reconstruct_state(events, policy="AI_MODEL")
    
    # Shuffle and run multiple times
    for i in range(10):
        shuffled = list(events)
        random.shuffle(shuffled)
        shuffled_itinerary, shuffled_audit = reconstruct_state(shuffled, policy="AI_MODEL")
        
        # Verify identical state
        assert shuffled_itinerary["version"] == base_itinerary["version"]
        assert shuffled_itinerary["days"]["2026-08-20"]["destination"] == base_itinerary["days"]["2026-08-20"]["destination"]
        assert shuffled_itinerary["days"]["2026-08-20"]["budget"] == base_itinerary["days"]["2026-08-20"]["budget"]
        assert len(shuffled_itinerary["days"]["2026-08-20"]["votes"]) == len(base_itinerary["days"]["2026-08-20"]["votes"])

def test_fixture_edge_cases():
    fixtures_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend/fixtures"))
    assert os.path.exists(fixtures_dir)
    
    for filename in os.listdir(fixtures_dir):
        if filename.endswith(".json"):
            fixture_path = os.path.join(fixtures_dir, filename)
            with open(fixture_path, "r") as f:
                fixture_events = json.load(f)
                
            itinerary, audit = reconstruct_state(fixture_events, policy="AI_MODEL")
            assert itinerary["version"] > 0, f"Fixture {filename} failed to process any events."

def test_api_idempotency():
    from backend.app import app
    client = app.test_client()
    client.post("/reset")
    
    event = {
        "eventId": "test_api_idem_1",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": {
            "destination": "Paris",
            "date": "2026-08-20",
            "budget": 600
        }
    }
    
    res1 = client.post("/events", json=event)
    assert res1.status_code == 200
    data1 = res1.get_json()
    v1 = data1["itinerary"]["version"]
    
    res2 = client.post("/events", json=event)
    assert res2.status_code == 200
    data2 = res2.get_json()
    v2 = data2["itinerary"]["version"]
    
    res3 = client.post("/events", json=event)
    assert res3.status_code == 200
    data3 = res3.get_json()
    v3 = data3["itinerary"]["version"]
    
    assert v1 == 1
    assert v2 == 1
    assert v3 == 1
    assert data1["itinerary"] == data2["itinerary"] == data3["itinerary"]

def test_api_validation():
    from backend.app import app
    client = app.test_client()
    
    # 1. Missing eventId
    event = {
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "vote",
        "payload": {"destination": "Paris", "date": "2026-08-20"}
    }
    res = client.post("/events", json=event)
    assert res.status_code == 400
    
    # 2. Invalid timestamp format
    event_bad_ts = {
        "eventId": "val_1",
        "userId": "alice",
        "timestamp": "invalid-timestamp",
        "action": "vote",
        "payload": {"destination": "Paris", "date": "2026-08-20"}
    }
    res = client.post("/events", json=event_bad_ts)
    assert res.status_code == 400
    
    # 3. Invalid action
    event_bad_act = {
        "eventId": "val_2",
        "userId": "alice",
        "timestamp": "2026-08-15T10:00:00Z",
        "action": "jump",
        "payload": {"destination": "Paris", "date": "2026-08-20"}
    }
    res = client.post("/events", json=event_bad_act)
    assert res.status_code == 400

def test_api_replay():
    from backend.app import app
    client = app.test_client()
    events = [
        {
            "eventId": "rep_1",
            "userId": "alice",
            "timestamp": "2026-08-15T10:00:00Z",
            "action": "vote",
            "payload": {"destination": "Paris", "date": "2026-08-20", "budget": 600}
        },
        {
            "eventId": "rep_2",
            "userId": "bob",
            "timestamp": "2026-08-15T10:01:00Z",
            "action": "vote",
            "payload": {"destination": "Tokyo", "date": "2026-08-20", "budget": 800}
        }
    ]
    res = client.post("/replay", json={"events": events, "policy": "FCFS"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "success"
    assert data["itinerary"]["days"]["2026-08-20"]["destination"] == "Paris"
