from database import SessionLocal
from models import User

def approve_requests():
    db = SessionLocal()
    try:
        users = db.query(User).filter(User.ai_access_status == "requested").all()
        print(f"Found {len(users)} pending requests.")
        for u in users:
            print(f"Approving user {u.email}...")
            u.ai_allowed = True
            u.ai_access_status = "approved"
            if (u.ai_request_limit or 0) <= 2 and u.ai_quota_policy != "unlimited":
                u.ai_request_limit = 10
        
        db.commit()
        print("Done. All requests approved.")
        
    finally:
        db.close()

if __name__ == "__main__":
    approve_requests()
