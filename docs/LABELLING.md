# Labelling rules for `backend/eval/ideas.csv`

Each idea gets exactly one **domain** and one **tech category**.

## Domain = who the project serves / which problem area it improves
Ask "whose life gets better, and in what area?", not "what technology is used".
- A campus app for *students' money* is **Finance**, not Education. Education is only for learning, teaching, courses, exams and credentials.
- Safety and fraud for *users' accounts/data* is **Cybersecurity**. Physical safety for women or vulnerable people is **Social Impact**.
- Anything for people with disabilities, NGOs, charity or welfare is **Social Impact**, even if it happens in a classroom or a hospital setting, *unless* it's clinical care (diagnosis/treatment), which is **Healthcare**.
- Roads, transport, parking and civic infrastructure is **Mobility / Smart City**. Pollution, energy, waste and nature is **Environment**.
- Buying, selling, shops, products and delivery of goods is **E-commerce / Retail**.
- Tools that help people or developers get work done (notes, scheduling, code) is **Productivity / Developer Tools**.
- Games, music, film, fests and social fun is **Entertainment / Media**.

## Tech category = the core technique the idea can't work without
- If the key step is understanding or generating text or speech → **NLP / LLM**.
- If it needs images or video as input → **Computer Vision**, even if ML is involved.
- Prediction, recommendation or anomaly detection on tabular/log data → **Machine Learning / AI**.
- Physical sensors or devices → **IoT / Hardware**.
- Mostly descriptive dashboards, maps or trend analysis → **Data / Analytics**.
- A ledger or tokens as the trust mechanism → **Blockchain / Web3**.
- Immersive 3D, AR overlays or VR → **AR / VR**.
- Otherwise, a CRUD product: **Mobile App** if it's phone-first (location, alerts, on-the-go), else **Web App**.

## Process
230 ideas written and labelled by one annotator (Claude, reviewed against these rules). Split stratified by domain with seed 42 *before* any tuning: 90 dev / 140 test. Label descriptions in `app/ai.py` were edited only after looking at dev errors.
