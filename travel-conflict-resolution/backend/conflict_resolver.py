import os
import hashlib
import json
from datetime import datetime
from backend.model_loader import predict_score

# Predefined user priorities (1 to 5)
USER_PRIORITIES = {
    "organizer": 5,
    "alice": 3,
    "bob": 2,
    "charlie": 1
}

def parse_timestamp(ts_str):
    """Parse ISO 8601 string to datetime object."""
    try:
        # Standard ISO format with Z
        if ts_str.endswith('Z'):
            ts_str = ts_str[:-1] + '+00:00'
        return datetime.fromisoformat(ts_str)
    except Exception:
        # Fallback to current time if parsing fails
        return datetime.now()

def get_event_hash(event):
    """Generate a deterministic hash of user, action, and payload for deduplication."""
    payload_str = json.dumps(event.get("payload", {}), sort_keys=True)
    hash_input = f"{event.get('userId','')}:{event.get('action','')}:{payload_str}"
    return hashlib.sha256(hash_input.encode('utf-8')).hexdigest()

def impute_missing_fields(event, event_history, userId, days):
    """
    Impute date, budget, or preferences if they are missing in the current vote payload.
    Look at the user's historical votes first, then group averages, then defaults.
    """
    payload = event.get("payload", {})
    imputed_details = {}
    
    # 0. Date Imputation
    if "date" not in payload or payload["date"] is None:
        # Search history for this user's target date
        historical_date = None
        for prev_event in reversed(event_history):
            if prev_event.get("userId") == userId:
                prev_payload = prev_event.get("payload", {})
                if prev_payload.get("date") is not None:
                    historical_date = prev_payload["date"]
                    break
        
        if historical_date:
            payload["date"] = historical_date
            imputed_details["date"] = f"Imputed date {historical_date} from user history"
        else:
            # Fallback to the most recent date in active itinerary
            all_dates = sorted(list(days.keys()))
            if all_dates:
                fallback_date = all_dates[-1]
                payload["date"] = fallback_date
                imputed_details["date"] = f"Imputed date {fallback_date} from active itinerary dates"
            else:
                fallback_date = "2026-08-20"  # Global default fallback
                payload["date"] = fallback_date
                imputed_details["date"] = f"Imputed default date {fallback_date}"

    destination = payload.get("destination")
    
    # 1. Budget Imputation
    if "budget" not in payload or payload["budget"] is None:
        # Search history for this user's budget
        historical_budget = None
        for prev_event in reversed(event_history):
            if prev_event.get("userId") == userId:
                prev_payload = prev_event.get("payload", {})
                if prev_payload.get("budget") is not None:
                    historical_budget = prev_payload["budget"]
                    break
        
        if historical_budget is not None:
            payload["budget"] = historical_budget
            imputed_details["budget"] = f"Imputed budget {historical_budget} from user history"
        else:
            # Search other users' average budget for this destination
            other_budgets = []
            for prev_event in event_history:
                prev_payload = prev_event.get("payload", {})
                if prev_payload.get("destination") == destination and prev_payload.get("budget") is not None:
                    other_budgets.append(prev_payload["budget"])
            
            if other_budgets:
                avg_budget = int(sum(other_budgets) / len(other_budgets))
                payload["budget"] = avg_budget
                imputed_details["budget"] = f"Imputed average budget {avg_budget} from destination history"
            else:
                payload["budget"] = 500  # Default fallback
                imputed_details["budget"] = "Imputed default budget 500 (no history found)"

    # 2. Preferences Imputation
    if "preferences" not in payload or payload["preferences"] is None:
        historical_pref = None
        for prev_event in reversed(event_history):
            if prev_event.get("userId") == userId:
                prev_payload = prev_event.get("payload", {})
                if prev_payload.get("preferences") is not None:
                    historical_pref = prev_payload["preferences"]
                    break
        
        if historical_pref is not None:
            payload["preferences"] = historical_pref
            imputed_details["preferences"] = f"Imputed preferences {historical_pref} from user history"
        else:
            payload["preferences"] = []
            imputed_details["preferences"] = "Imputed default empty preferences list"
            
    event["payload"] = payload
    return event, imputed_details

def reconstruct_state(events, policy="AI_MODEL"):
    """
    Given a list of events, sort them by timestamp and replay them
    deterministically to generate the final itinerary state and audit trail.
    """
    # Sort events by timestamp
    sorted_events = sorted(events, key=lambda e: parse_timestamp(e.get("timestamp", "")))
    
    # In-memory states during replay
    version = 0
    days = {}  # date -> day details
    users = {}  # userId -> details
    audit_log = []
    
    # Deduplication trackers
    processed_event_ids = set()
    processed_hashes = set()
    
    # Keep track of events processed so far to feed into imputation history
    event_history = []
    
    for event in sorted_events:
        # Check for duplicates
        event_id = event.get("eventId")
        event_hash = get_event_hash(event)
        
        if event_id and event_id in processed_event_ids:
            continue
        if not event_id and event_hash in processed_hashes:
            continue
            
        # Add to deduplication sets
        if event_id:
            processed_event_ids.add(event_id)
        processed_hashes.add(event_hash)
        
        # We process this event
        version += 1
        userId = event.get("userId")
        action = event.get("action")
        payload = event.get("payload", {})
        date = payload.get("date")
        
        # Maintain user profile
        if userId not in users:
            users[userId] = {
                "userId": userId,
                "priority": USER_PRIORITIES.get(userId, 1),
                "lost_conflicts": 0,
                "total_votes": 0
            }
            
        # Check for inline priority update
        if "priority" in payload:
            users[userId]["priority"] = payload["priority"]
            
        # Impute missing values for vote/edit actions
        imputed_details = {}
        if action in ("vote", "edit"):
            event, imputed_details = impute_missing_fields(event, event_history, userId, days)
            payload = event.get("payload", {})
            date = payload.get("date")
        
        event_history.append(event)
        
        # Apply action to state representation
        if date:
            if date not in days:
                days[date] = {
                    "date": date,
                    "destination": None,
                    "votes": {},  # userId -> vote details
                    "budget": None,
                    "preferences": [],
                    "conflicts": [],
                    "activeConflicts": []
                }
                
            if action in ("vote", "edit"):
                days[date]["votes"][userId] = {
                    "userId": userId,
                    "destination": payload.get("destination"),
                    "budget": payload.get("budget"),
                    "preferences": payload.get("preferences", []),
                    "timestamp": event.get("timestamp")
                }
                users[userId]["total_votes"] += 1
            elif action == "cancel":
                if userId in days[date]["votes"]:
                    del days[date]["votes"][userId]
        
        # Re-evaluate conflict and resolved state for each day after the event
        # Keep track of conflict detected at this step
        step_conflicts = []
        
        for d_date, day_state in days.items():
            active_votes = list(day_state["votes"].values())
            if not active_votes:
                day_state["destination"] = None
                day_state["budget"] = None
                day_state["preferences"] = []
                continue
                
            # 1. Destination Conflict Detection
            unique_destinations = list(set(v["destination"] for v in active_votes if v.get("destination")))
            
            conflict_detected = False
            conflict_type = None
            resolved_dest = None
            votes_scores = {}
            explanation = ""
            losers = []
            
            if len(unique_destinations) > 1:
                conflict_detected = True
                conflict_type = "destination_conflict"
                
                # We need to resolve!
                # Compute features for each voter
                # Timestamps helper
                active_timestamps = [parse_timestamp(v["timestamp"]) for v in active_votes]
                t_min = min(active_timestamps)
                t_max = max(active_timestamps)
                t_range = (t_max - t_min).total_seconds()
                
                # Budgets helper
                active_budgets = [v["budget"] for v in active_votes if v.get("budget") is not None]
                avg_budget = sum(active_budgets) / len(active_budgets) if active_budgets else 500
                
                # Preferences helper
                pref_union = set()
                for v in active_votes:
                    pref_union.update(v.get("preferences", []))
                
                candidate_evals = []
                for vote in active_votes:
                    v_userId = vote["userId"]
                    u_profile = users[v_userId]
                    
                    # 0. User Priority
                    u_priority = u_profile["priority"] / 5.0
                    
                    # 1. Recency
                    t_vote = parse_timestamp(vote["timestamp"])
                    if t_range == 0:
                        recency = 1.0
                    else:
                        recency = 1.0 - ((t_max - t_vote).total_seconds() / t_range)
                        
                    # 2. Budget alignment
                    v_budget = vote.get("budget", 500)
                    b_align = 1.0 - (abs(v_budget - avg_budget) / max(1.0, avg_budget))
                    b_align = max(0.0, b_align)
                    
                    # 3. Fairness
                    lost_count = u_profile["lost_conflicts"]
                    # Scale to 0.0 - 1.0 (cap at 10 lost conflicts for max fairness boost)
                    fairness = min(1.0, lost_count / 10.0)
                    
                    # 4. Preference alignment
                    v_pref = set(vote.get("preferences", []))
                    if pref_union:
                        pref_align = len(v_pref.intersection(pref_union)) / len(pref_union)
                    else:
                        pref_align = 1.0
                        
                    features = [u_priority, recency, b_align, fairness, pref_align]
                    
                    # Run AI prediction
                    try:
                        ai_score = predict_score(features)
                    except Exception as e:
                        # Fallback heuristic
                        ai_score = 0.3 * u_priority + 0.25 * fairness + 0.2 * recency + 0.15 * b_align + 0.1 * pref_align
                        
                    candidate_evals.append({
                        "userId": v_userId,
                        "destination": vote["destination"],
                        "features": {
                            "user_priority": u_profile["priority"],
                            "recency_score": round(recency, 3),
                            "budget_alignment": round(b_align, 3),
                            "fairness_score": round(fairness, 3),
                            "preference_alignment": round(pref_align, 3)
                        },
                        "score": round(ai_score, 4),
                        "timestamp": vote["timestamp"]
                    })
                
                # Apply policy to select winner
                if policy == "AI_MODEL":
                    # Sort candidates by AI score desc, then earliest timestamp, then userId asc
                    sorted_evals = sorted(
                        candidate_evals,
                        key=lambda c: (-c["score"], parse_timestamp(c["timestamp"]), c["userId"])
                    )
                    winner_eval = sorted_evals[0]
                    resolved_dest = winner_eval["destination"]
                    votes_scores = {e["userId"]: e["score"] for e in candidate_evals}
                    
                    explanation = f"AI model selected {resolved_dest} (voted by {winner_eval['userId']}) " \
                                  f"with priority score {winner_eval['score']}."
                                  
                elif policy == "FCFS":
                    # Sort by timestamp asc
                    sorted_evals = sorted(
                        candidate_evals,
                        key=lambda c: (parse_timestamp(c["timestamp"]), c["userId"])
                    )
                    winner_eval = sorted_evals[0]
                    resolved_dest = winner_eval["destination"]
                    explanation = f"FCFS policy selected {resolved_dest} because it was the earliest vote (by {winner_eval['userId']})."
                    
                elif policy == "PRIORITY":
                    # Sort by priority desc, then timestamp asc
                    sorted_evals = sorted(
                        candidate_evals,
                        key=lambda c: (-c["features"]["user_priority"], parse_timestamp(c["timestamp"]), c["userId"])
                    )
                    winner_eval = sorted_evals[0]
                    resolved_dest = winner_eval["destination"]
                    explanation = f"Priority policy selected {resolved_dest} because {winner_eval['userId']} has the highest priority ({winner_eval['features']['user_priority']})."
                    
                elif policy == "DEMOCRACY":
                    # Count votes for each destination
                    dest_counts = {}
                    for c in candidate_evals:
                        dest_counts[c["destination"]] = dest_counts.get(c["destination"], 0) + 1
                    
                    # Sort destinations by vote count desc, then max priority desc, then earliest timestamp
                    # Let's aggregate destination stats
                    dest_stats = {}
                    for dest in unique_destinations:
                        votes_for_dest = [c for c in candidate_evals if c["destination"] == dest]
                        max_priority = max(c["features"]["user_priority"] for c in votes_for_dest)
                        earliest_t = min(parse_timestamp(c["timestamp"]) for c in votes_for_dest)
                        dest_stats[dest] = {
                            "count": dest_counts[dest],
                            "max_priority": max_priority,
                            "earliest_t": earliest_t
                        }
                    
                    sorted_dests = sorted(
                        unique_destinations,
                        key=lambda d: (-dest_stats[d]["count"], -dest_stats[d]["max_priority"], dest_stats[d]["earliest_t"], d)
                    )
                    resolved_dest = sorted_dests[0]
                    explanation = f"Democracy policy selected {resolved_dest} with {dest_stats[resolved_dest]['count']} votes."
                
                # Identify losers of destination conflict
                for vote in active_votes:
                    if vote["destination"] != resolved_dest:
                        losers.append(vote["userId"])
                        # Increment running lost conflicts for this user
                        users[vote["userId"]]["lost_conflicts"] += 1
                        
                day_state["destination"] = resolved_dest
                
            else:
                # No destination conflict, only one option proposed
                resolved_dest = unique_destinations[0]
                day_state["destination"] = resolved_dest
                candidate_evals = []
            
            # 2. Budget Conflict Resolution (among voters for the winning destination)
            winning_votes = [v for v in active_votes if v["destination"] == resolved_dest]
            winning_budgets = [v["budget"] for v in winning_votes if v.get("budget") is not None]
            
            resolved_budget = None
            budget_explanation = ""
            
            if winning_budgets:
                unique_budgets = list(set(winning_budgets))
                if len(unique_budgets) > 1:
                    conflict_detected = True
                    if conflict_type:
                        conflict_type += " & budget_conflict"
                    else:
                        conflict_type = "budget_conflict"
                        
                    # Apply policy to resolve budget
                    if policy == "AI_MODEL":
                        # Weighted average by AI score (or user priority if AI score unavailable)
                        total_weight = 0
                        weighted_sum = 0
                        # Map score for winning voters
                        voters_scores_list = []
                        for vote in winning_votes:
                            v_userId = vote["userId"]
                            # retrieve score from candidate_evals if computed
                            c_eval = next((c for c in candidate_evals if c["userId"] == v_userId), None)
                            score = c_eval["score"] if c_eval else users[v_userId]["priority"]
                            weighted_sum += score * vote["budget"]
                            total_weight += score
                            voters_scores_list.append(f"{v_userId} (score {score}, budget {vote['budget']})")
                            
                        resolved_budget = int(weighted_sum / total_weight) if total_weight > 0 else int(sum(winning_budgets)/len(winning_budgets))
                        budget_explanation = f"AI weighted average budget selected: {resolved_budget} based on: {', '.join(voters_scores_list)}."
                    elif policy == "FCFS":
                        # Earliest voter budget
                        sorted_winning = sorted(winning_votes, key=lambda v: (parse_timestamp(v["timestamp"]), v["userId"]))
                        resolved_budget = sorted_winning[0]["budget"]
                        budget_explanation = f"Earliest vote budget selected: {resolved_budget} (voted by {sorted_winning[0]['userId']})."
                    elif policy == "PRIORITY":
                        # Weighted average by user priority
                        total_priority = sum(users[v["userId"]]["priority"] for v in winning_votes)
                        weighted_sum = sum(users[v["userId"]]["priority"] * v["budget"] for v in winning_votes)
                        resolved_budget = int(weighted_sum / total_priority) if total_priority > 0 else int(sum(winning_budgets)/len(winning_budgets))
                        budget_explanation = f"Priority weighted average budget selected: {resolved_budget}."
                    elif policy == "DEMOCRACY":
                        # Simple average of budgets
                        resolved_budget = int(sum(winning_budgets) / len(winning_budgets))
                        budget_explanation = f"Simple average budget selected: {resolved_budget}."
                else:
                    resolved_budget = unique_budgets[0]
                    budget_explanation = "Single budget proposed. No resolution needed."
            else:
                resolved_budget = None
                budget_explanation = "No budgets provided."
                
            day_state["budget"] = resolved_budget
            
            # 3. Preferences Resolution (Union of preferences for winning destination)
            resolved_prefs = set()
            for v in winning_votes:
                resolved_prefs.update(v.get("preferences", []))
            day_state["preferences"] = sorted(list(resolved_prefs))
            
            # Log conflict in the current step details if any conflict occurred
            if conflict_detected and d_date == date:
                step_conflicts.append({
                    "date": d_date,
                    "conflictType": conflict_type,
                    "candidates": [
                        {"userId": v["userId"], "destination": v["destination"], "budget": v["budget"]}
                        for v in active_votes
                    ],
                    "resolution": {
                        "policy": policy,
                        "explanation": f"{explanation} {budget_explanation}".strip(),
                        "winningDestination": resolved_dest,
                        "winningBudget": resolved_budget,
                        "voterScores": votes_scores,
                        "losers": losers,
                        "imputed": imputed_details
                    }
                })
        
        # If conflicts occurred in the current event's context, add to audit log
        if step_conflicts:
            for sc in step_conflicts:
                audit_log.append({
                    "version": version,
                    "timestamp": event.get("timestamp"),
                    "eventId": event_id or f"evt_hash_{event_hash[:8]}",
                    "userId": userId,
                    "action": action,
                    "conflictType": sc["conflictType"],
                    "date": sc["date"],
                    "candidates": sc["candidates"],
                    "resolution": sc["resolution"]
                })
                
    # Format and return final itinerary
    itinerary = {
        "version": version,
        "lastUpdated": sorted_events[-1].get("timestamp") if sorted_events else None,
        "days": days,
        "users": users
    }
    
    return itinerary, audit_log
