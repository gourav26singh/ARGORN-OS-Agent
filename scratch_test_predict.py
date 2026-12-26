import sys
sys.path.insert(0, 'd:/AURIC')

# Test with the correct threshold (0.20 from config)
from neural_engine.predict import predict, predict_top_k

tests = [
    'open chrome',
    'check my RAM',
    'what time is it',
    'exit AURIC',
    'search for my resume',
    'how is my CPU doing',
    'search google for python tutorials',
    'create a folder called work',
    'delete that file',
    'good morning AURIC',
    'system status report',
    'asdfghj random nonsense'
]

THRESHOLD = 0.20  # Calibrated for 18-class softmax

print("AURIC ML Prediction Test (threshold=0.20)")
print("=" * 70)
for t in tests:
    r = predict(t, threshold=THRESHOLD)
    top3 = predict_top_k(t, k=3)
    top_str = " | ".join([f"{x['intent']}({x['confidence']:.2f})" for x in top3])
    routed = "-> AI reasoning" if r['low_confidence'] else "-> EXECUTE"
    print(f"  Input:  \"{t}\"")
    print(f"  Result: [{r['intent']:15s}] conf={r['confidence']:.2f}  {routed}")
    print(f"  Top-3:  {top_str}")
    print()
print("=" * 70)
print("Test complete.")
