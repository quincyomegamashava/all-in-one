import argparse

from app.database import SessionLocal
from app.models import Session as AuthSession
from app.models import User
from app.security import hash_password, utcnow
from app.seed import clear_demo, seed


def main() -> None:
    parser = argparse.ArgumentParser(description="All-In-One administration")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="Create the owner, categories, and optional demo data")
    sub.add_parser("clear-demo", help="Delete rows marked as demo data")
    reset = sub.add_parser("reset-password", help="Set a user's password when email is not configured")
    reset.add_argument("--email", required=True)
    reset.add_argument("--password", required=True)
    args = parser.parse_args()
    db = SessionLocal()
    try:
        if args.command == "seed":
            user = seed(db)
            print(f"Seeded organisation. Owner: {user.email}")
        elif args.command == "clear-demo":
            removed = clear_demo(db)
            print(f"Removed {removed} demo projects.")
        elif args.command == "reset-password":
            if len(args.password) < 10:
                raise SystemExit("Password must be at least 10 characters.")
            user = db.query(User).filter(User.email == args.email.lower()).one_or_none()
            if user is None:
                raise SystemExit("No user with that email.")
            user.password_hash = hash_password(args.password)
            user.updated_at = utcnow()
            db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)).update({AuthSession.revoked_at: utcnow()})
            db.commit()
            print(f"Password updated for {user.email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
