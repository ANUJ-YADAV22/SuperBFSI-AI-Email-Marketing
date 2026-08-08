"""
models/train_model.py  –  Stage 3
===================================
Run this script once to pre-train the behaviour predictor and save it to disk.

Usage:
    python models/train_model.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from models.behaviour_predictor import BehaviourPredictor

if __name__ == "__main__":
    print("=" * 50)
    print("  🤖 Training Behaviour Prediction Model")
    print("=" * 50)
    
    predictor = BehaviourPredictor()
    metrics = predictor.train()
    
    print("\n📊 Training Accuracy per target:")
    for target, acc in metrics.items():
        bar = "█" * int(acc * 20)
        print(f"   {target:<25} {bar:<20} {acc:.1%}")
    
    print("\n✅ Model saved to data/behaviour_model.pkl")
    print("   You can now run the app — model will load automatically.")
