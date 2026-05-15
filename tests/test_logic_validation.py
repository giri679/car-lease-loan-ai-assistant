import pytest
import os
import sys
import glob
import json
# Ensure backend import works
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.app.logic import calculate_fairness_score

SAMPLES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "samples")
)

def load_sample():
    if not os.path.exists(SAMPLES_DIR):
        raise FileNotFoundError(f"❌ samples folder not found at {SAMPLES_DIR}")

    files = [f for f in os.listdir(SAMPLES_DIR) if f.endswith(".json")]

    if not files:
        raise FileNotFoundError("❌ No sample file found in samples/")

    if len(files) > 1:
        raise RuntimeError("⚠️ Keep ONLY ONE sample file in samples/")

    file_path = os.path.join(SAMPLES_DIR, files[0])
    with open(file_path, "r", encoding="utf-8") as f:
        return files[0], json.load(f)

def test_logic_validation():
    print("🧪 Starting Logic Verification...\n")

    filename, contract_data = load_sample()

    score, flags = calculate_fairness_score(contract_data)

    print(f"📄 Testing Sample: {filename}")
    print(f"📊 Score: {score}/100")

    if flags:
        print("⚠️ Flags:")
        for f in flags:
            print(f" - {f}")
    else:
        print("✅ No flags detected")

    if score >= 80:
        print("\n🏆 Verdict: GOOD DEAL")
    elif score >= 50:
        print("\n⚠️ Verdict: AVERAGE DEAL")
    else:
        print("\n❌ Verdict: BAD DEAL")

if __name__ == "__main__":
    test_logic_validation()
