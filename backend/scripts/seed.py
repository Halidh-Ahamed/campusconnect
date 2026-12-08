"""Fill the local DB with demo data. Run from backend/:  python -m scripts.seed"""
from datetime import date, timedelta

from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.migrate import upgrade_to_head
from app.models import Hackathon, Team, TeamMember, University, User
from app.security import hash_password

PEOPLE = [
    ("Asha", ["Python", "Machine Learning", "NLP"], ["healthcare", "nlp"], "Love building ML models for social good."),
    ("Ravi", ["React", "JavaScript", "UI/UX Design"], ["web", "education"], "Frontend dev who cares about clean UI."),
    ("Meera", ["Flutter", "Android", "Firebase"], ["mobile", "agriculture"], "I build mobile apps fast."),
    ("Karthik", ["FastAPI", "SQL", "Cloud / DevOps"], ["fintech", "backend"], "Backend + deployment person."),
    ("Divya", ["Computer Vision", "Deep Learning", "Python"], ["healthcare", "computer vision"], "Medical imaging nerd."),
    ("Arjun", ["IoT / Embedded", "Python", "Data Analysis"], ["agriculture", "iot"], "Sensors, Raspberry Pi, dashboards."),
    ("Sneha", ["Pitching / Presentation", "UI/UX Design", "Data Analysis"], ["social impact", "education"], "Storyteller and designer."),
]


def main():
    if settings.is_production:
        raise SystemExit("Refusing to seed demo users into a production database.")
    upgrade_to_head()
    with SessionLocal() as db:
        uni = db.scalar(select(University).where(University.email_domain == settings.university_domain))
        if not uni:
            uni = University(name=settings.university_name, email_domain=settings.university_domain)
            db.add(uni)
            db.flush()
        if db.scalar(select(User).where(User.university_id == uni.id)):
            print("Already seeded.")
            return
        users = []
        for i, (name, skills, interests, bio) in enumerate(PEOPLE):
            u = User(university_id=uni.id, email=f"{name.lower()}@{uni.email_domain}", name=name,
                     password_hash=hash_password("password123"), is_verified=True, year=2 + i % 3,
                     department="AI & DS", skills=skills, interests=interests, bio=bio,
                     contact_handle=f"@{name.lower()} on Telegram")
            db.add(u)
            users.append(u)
        db.flush()
        h1 = Hackathon(university_id=uni.id, name="Campus Hack 2027", created_by=users[0].id,
                       description="24-hour hackathon, open theme.", start_date=date.today() + timedelta(days=30),
                       end_date=date.today() + timedelta(days=31))
        h2 = Hackathon(university_id=uni.id, name="Smart India Hackathon (internal round)", created_by=users[3].id,
                       description="Internal selection round.", start_date=date.today() + timedelta(days=60))
        db.add_all([h1, h2])
        db.flush()
        teams = [
            (users[0], h1, "MediBot", "An NLP chatbot that helps patients understand prescriptions and book doctor appointments.",
             ["React", "FastAPI", "NLP", "UI/UX Design"], "Healthcare", "NLP / LLM"),
            (users[5], h2, "AgriSense", "IoT soil sensors plus a mobile app that alerts farmers when crops need irrigation.",
             ["Flutter", "IoT / Embedded", "Data Analysis"], "Agriculture", "IoT / Hardware"),
            (users[3], h1, "SplitSmart", "A web app for students to split hostel expenses and settle via UPI.",
             ["React", "JavaScript", "SQL"], "Finance / FinTech", "Web App"),
        ]
        for owner, hk, name, desc, skills, dom, tech in teams:
            t = Team(university_id=uni.id, hackathon_id=hk.id, owner_id=owner.id, name=name, description=desc,
                     required_skills=skills, slots_open=2, deadline=date.today() + timedelta(days=20),
                     domain=dom, tech_category=tech)
            t.members.append(TeamMember(user_id=owner.id, role="owner"))
            db.add(t)
        db.commit()
        print(f"Seeded {len(users)} users (password: password123), 2 hackathons, 3 teams at {uni.email_domain}")


if __name__ == "__main__":
    main()
