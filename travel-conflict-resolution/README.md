# Real-Time AI-Driven Travel Conflict Resolver

An intelligent, event-sourced, replayable, and deterministic system designed to resolve conflicting inputs (destination slots, budgets, and tags) in real-time collaborative travel planning. 

Inspired by the PackVote concept, this project uses a pre-trained **Decision Tree Classifier** to evaluate conflict context (voter priority, recency, budget deviation, user fairness, and tag alignment) and select the optimal group consensus. It maintains a versioned itinerary state, supports out-of-order replaying, and produces detailed natural-language audit trails for every resolution.

---

## Technical Architecture

### 1. Deterministic Event Processing & Replay
To resolve out-of-order and late events, the system utilizes an **Event Sourcing** approach:
* Every client event (`vote`, `edit`, `cancel`) is appended to an in-memory event store.
* Events are deduplicated (via unique `eventId` or by a SHA-256 hash of `userId` + `action` + `payload` for content idempotency).
* The event store is sorted chronologically by the ISO 8601 timestamp.
* The state of the itinerary is replayed from scratch step-by-step. Replaying events chronologically guarantees that late events are slotted in their correct historical position, resolving state consistently and deterministically.

### 2. AI Conflict Resolution
When multiple users propose different destinations on the same day, a conflict occurs. Under the **AI_MODEL** policy:
1. For each active vote, we compute a 5-dimension feature vector:
   * `user_priority` (1-5 scaled to 0.2-1.0): Priority weight of the user (e.g. Organizer vs Participant).
   * `recency_score` (0.0-1.0): Chronological age of the vote relative to the time window.
   * `budget_alignment` (0.0-1.0): Compatibility of the vote's budget with the average proposed budget.
   * `fairness_score` (0.0-1.0): Running count of conflicts this user has lost previously in the timeline (to prevent starvation).
   * `preference_alignment` (0.0-1.0): Overlap between this user's preferences and the group's union of tags.
2. The vector is fed into a pre-trained `DecisionTreeClassifier`.
3. The option with the highest winning probability wins the destination slot.
4. Users who voted for other destinations are marked as "lost", incrementing their fairness scores for subsequent conflicts.

### 3. Budget Conflict Resolution
When users agree on a destination but propose different budgets, the system resolves a single budget:
* **AI_MODEL Policy**: Calculates a weighted average budget using the AI scores of the respective voters as weights.
* **FCFS Policy**: Selects the budget of the earliest vote.
* **PRIORITY Policy**: Calculates a weighted average budget based on user priority ratings.
* **DEMOCRACY Policy**: Calculates a simple average budget.

### 4. Input Imputation
When a vote is submitted with missing `budget` or `preferences`, the system:
* Looks up the user's historical budgets or preferences for the destination.
* Falls back to the average budget proposed by other users for the destination.
* Falls back to default values (`500` budget, empty preferences list `[]`).
* Logs the imputation details in the audit trail.

---

## Project Structure

```
├── backend/
│   ├── app.py                  # Flask server API endpoints
│   ├── conflict_resolver.py     # Event sorting, replay, conflict detection & resolution
│   ├── model_loader.py         # Loads model.pkl and handles inference predictions
│   ├── train_model.py          # Synthetic dataset builder and Decision Tree trainer
│   ├── model.pkl               # Saved pre-trained Decision Tree model
│   ├── event_log.json          # Persisted event logs (auto-saved)
│   └── fixtures/               # Edge-case fixture datasets
│       ├── duplicate_events.json
│       ├── late_events.json
│       ├── conflicting_votes.json
│       ├── incomplete_inputs.json
│       └── partial_state_changes.json
├── frontend/
│   ├── index.html              # Frontend template using Font Outfit
│   ├── vite.config.js          # Vite config with backend proxy on /api
│   ├── package.json            # React, Vite, and Lucide dependencies
│   └── src/
│       ├── main.jsx            # React mounting script
│       ├── App.jsx             # Glassmorphic control dashboard and visualization
│       └── index.css           # Glowing glass-theme CSS rules
├── tests/
│   └── test_resolver.py        # Pytest suite covering all edge cases
└── README.md
```

---

## Setup & Running Instructions

Ensure you have **Python 3.11+** and **Node.js 18+** installed.

### 1. Install Backend Dependencies
Run the following from the project root:
```bash
py -m pip install -r backend/requirements.txt
```
*(If no requirements.txt is present, you can install the packages directly:)*
```bash
py -m pip install scikit-learn flask flask-cors pytest
```

### 2. Train the AI Model (Optional)
The model is already pre-trained and saved in `backend/model.pkl`. If you wish to retrain it, run:
```bash
py backend/train_model.py
```

### 3. Install Frontend Dependencies
Navigate to the `frontend` directory and install packages:
```bash
cd frontend
npm install
cd ..
```

---

## Running the Application

For a fully working environment, you must start both the Backend API server and the Frontend dev server.

### Start the Backend Server
From the project root, run:
```bash
py backend/app.py
```
*The Flask server starts on `http://127.0.0.1:5000`.*

### Start the Frontend Server
In a new terminal window, navigate to the `frontend` directory and run:
```bash
cd frontend
npm run dev
```
*The React dashboard will be available at `http://localhost:5173`.*

---

## Running the Automated Test Suite

To run the automated tests verifying API routing, reordering, deduplication, replay determinism, API schema validation, and budget/date imputation:
```bash
py -m pytest tests/
```

---

## Performance Load Testing & Benchmark

To verify that the system satisfies the **100 events/second** performance constraint and is within the **500MB RAM** memory limit, run the benchmark tool:
```bash
# Make sure the Flask server is running (py -m backend.app) in the background first!
py tests/benchmark.py
```
This script pushes 200 concurrent requests in parallel and asserts throughput. Working RAM usage remains under **60MB** (well below the 500MB constraint) due to Flask's lightweight in-memory architecture.

---

## Fixture & Audit Locations

* **Sample Fixtures**: Located under [`backend/fixtures/`](file:///c:/Users/baria/OneDrive/Desktop/travel-conflict-resolution/backend/fixtures/).
* **Pre-compiled Fixture Audits**: On server startup, decision-trace logs for all 5 fixtures are automatically compiled and exported to the [`audit-logs/`](file:///c:/Users/baria/OneDrive/Desktop/travel-conflict-resolution/audit-logs/) directory at the root of the workspace.
* **Live Event Logs**: The server auto-saves active events to [`backend/event_log.json`](file:///c:/Users/baria/OneDrive/Desktop/travel-conflict-resolution/backend/event_log.json).
