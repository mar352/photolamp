"""
Run once to create the admin account in Firebase Auth + Firestore.
Usage: py create_admin.py
"""
import firebase_admin
from firebase_admin import credentials, auth, firestore

if not firebase_admin._apps:
    cred = credentials.Certificate("firebase-credentials.json")
    firebase_admin.initialize_app(cred)

db = firestore.client()

ADMIN_EMAIL    = "admin@photolamp.com"
ADMIN_PASSWORD = "PhotoLamp@2026"
ADMIN_NAME     = "Admin"

try:
    user = auth.create_user(
        email=ADMIN_EMAIL,
        password=ADMIN_PASSWORD,
        display_name=ADMIN_NAME,
    )
    print(f"✅ Firebase Auth user created: {user.uid}")
except auth.EmailAlreadyExistsError:
    user = auth.get_user_by_email(ADMIN_EMAIL)
    print(f"ℹ️  User already exists: {user.uid}")

# Set custom claim so server can identify admin
auth.set_custom_user_claims(user.uid, {"admin": True})
print("✅ Admin custom claim set")

# Save to Firestore
db.collection("users").document(user.uid).set({
    "uid":   user.uid,
    "name":  ADMIN_NAME,
    "email": ADMIN_EMAIL,
    "role":  "admin",
}, merge=True)

print(f"✅ Admin saved to Firestore")
print(f"\n   Email:    {ADMIN_EMAIL}")
print(f"   Password: {ADMIN_PASSWORD}")
print(f"   UID:      {user.uid}")
