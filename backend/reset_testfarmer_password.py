"""
Reset password for testfarmer user
Usage: python reset_testfarmer_password.py
"""
import sqlite3
from pathlib import Path
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
DB_PATH = Path(__file__).resolve().parent / "users.db"

# New password for testfarmer
NEW_PASSWORD = "farmer123"

# Hash the new password
hashed = pwd_context.hash(NEW_PASSWORD)

# Update the database
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute(
    "UPDATE users SET hashed_password = ? WHERE username = ?",
    (hashed, "testfarmer")
)
conn.commit()
affected = cursor.rowcount
conn.close()

if affected > 0:
    print(f"✅ Password reset successful for testfarmer")
    print(f"New password: {NEW_PASSWORD}")
else:
    print("❌ User 'testfarmer' not found in database")
