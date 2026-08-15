import os
import pickle
import numpy as np
from sklearn.tree import DecisionTreeClassifier

def generate_synthetic_data(num_samples=2000):
    np.random.seed(42)
    # Features:
    # 0: user_priority (1 to 5, normalized to 0.2 to 1.0)
    # 1: recency_score (0.0 to 1.0, where 1.0 is very recent)
    # 2: budget_alignment (0.0 to 1.0, where 1.0 is perfectly aligned)
    # 3: fairness_score (0.0 to 1.0, representing past losses, e.g., lost_ratio)
    # 4: preference_alignment (0.0 to 1.0, representing overlap of tags)
    
    X = np.random.rand(num_samples, 5)
    # Scale feature 0 to discrete priorities: 1, 2, 3, 4, 5 normalized
    priorities = np.random.choice([1, 2, 3, 4, 5], size=num_samples)
    X[:, 0] = priorities / 5.0
    
    # Calculate a score that determines if this candidate wins a conflict
    # Higher weights on priority and fairness, then recency, budget, and preference
    scores = (
        0.45 * X[:, 0] +  # User priority (Organizer vs Participant)
        0.25 * X[:, 3] +  # Fairness (Prioritize users who have lost before)
        0.10 * X[:, 1] +  # Recency (First-come-first-served vs latest update)
        0.10 * X[:, 2] +  # Budget compatibility
        0.10 * X[:, 4]    # Preferences alignment
    )
    
    # Label: 1 if score is above the median score (meaning it's in the top half of choices), 0 otherwise
    median_score = np.median(scores)
    y = (scores >= median_score).astype(int)
    
    return X, y

def train_and_save_model():
    print("Generating synthetic conflict resolution data...")
    X, y = generate_synthetic_data()
    
    print("Training DecisionTreeClassifier...")
    # Keep the tree simple and interpretable
    model = DecisionTreeClassifier(max_depth=4, random_state=42)
    model.fit(X, y)
    
    # Print training accuracy
    train_acc = model.score(X, y)
    print(f"Model trained successfully. Training Accuracy: {train_acc:.4f}")
    
    # Save the model
    os.makedirs(os.path.dirname(__file__), exist_ok=True)
    model_path = os.path.join(os.path.dirname(__file__), "model.pkl")
    with open(model_path, "wb") as f:
        pickle.dump(model, f)
    print(f"Model saved to {model_path}")

if __name__ == "__main__":
    train_and_save_model()
