import os
import pickle
import numpy as np

MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.pkl")

def get_model():
    if not os.path.exists(MODEL_PATH):
        print("Model file not found. Auto-generating by running train_model.py...")
        # Import train_model inline to avoid circular dependencies
        try:
            from backend.train_model import train_and_save_model
            train_and_save_model()
        except ImportError:
            import train_model
            train_model.train_and_save_model()
            
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)

def predict_score(features):
    """
    Predicts the probability of a candidate option being the optimal resolution.
    features: [user_priority, recency_score, budget_alignment, fairness_score, preference_alignment]
    """
    model = get_model()
    # Reshape features for single sample prediction
    feats = np.array(features).reshape(1, -1)
    # predict_proba returns [prob_class_0, prob_class_1]
    probabilities = model.predict_proba(feats)
    return float(probabilities[0][1])
