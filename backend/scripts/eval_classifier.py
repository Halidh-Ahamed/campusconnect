"""Honest sanity check for the zero-shot idea classifier on a small hand-labelled set.
Run from backend/:  python -m scripts.eval_classifier      (AI_MODE=tfidf to test the fallback)
20 examples is tiny: treat the number as a smoke test, not a benchmark."""
from app.ai import classify_idea

LABELLED = [
    ("Chatbot that answers patient questions about medicines", "Healthcare"),
    ("Detect skin diseases from phone photos", "Healthcare"),
    ("Track mood and suggest mental wellness exercises for students", "Healthcare"),
    ("Auto-generate quizzes from lecture notes", "Education"),
    ("Peer tutoring marketplace for college courses", "Education"),
    ("Split hostel bills and settle through UPI", "Finance / FinTech"),
    ("Personal budget tracker that categorises expenses", "Finance / FinTech"),
    ("Predict crop disease from leaf images for farmers", "Agriculture"),
    ("Soil moisture sensors that automate irrigation", "Agriculture"),
    ("Carbon footprint calculator for campus events", "Environment / Sustainability"),
    ("Smart bins that sort recycling waste", "Environment / Sustainability"),
    ("Sign language to text translator for deaf students", "Social Impact / Accessibility"),
    ("Women safety app that shares live location with trusted contacts", "Social Impact / Accessibility"),
    ("Find free parking spots near campus in real time", "Mobility / Smart City"),
    ("Predict bus arrival times for city routes", "Mobility / Smart City"),
    ("Price comparison tool for online shopping", "E-commerce / Retail"),
    ("Detect phishing emails with machine learning", "Cybersecurity"),
    ("Browser extension that blocks password reuse", "Cybersecurity"),
    ("VS Code extension that explains error messages", "Productivity / Developer Tools"),
    ("Multiplayer quiz game for music lovers", "Entertainment / Media"),
]


def main():
    top1 = top3 = 0
    for text, gold in LABELLED:
        r = classify_idea(text)
        labels = [d["label"] for d in r["domains"]]
        top1 += labels[0] == gold
        top3 += gold in labels
        if labels[0] != gold:
            print(f"  miss: {text!r} -> {labels[0]} (gold {gold})")
    n = len(LABELLED)
    print(f"method={r['method']}  top-1 {top1}/{n} = {top1/n:.0%}   top-3 {top3}/{n} = {top3/n:.0%}")


if __name__ == "__main__":
    main()
