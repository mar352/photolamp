"""
Run once to seed products into Firestore.
Usage: py seed_products.py
"""
import firebase_admin
from firebase_admin import credentials, firestore

if not firebase_admin._apps:
    cred = credentials.Certificate("firebase-credentials.json")
    firebase_admin.initialize_app(cred)

db = firestore.client()

PRODUCTS = [
    {
        "id":       "cutout",
        "name":     "Cutout Design Lamp",
        "tagline":  "Clean cutout silhouette, modern feel",
        "price":    1450,
        "old_price":2000,
        "tag":      "Sale",
        "tag_type": "sale",
        "stars":    5,
        "reviews":  128,
        "image":    "cutout design.jpg",
        "visible":  True,
    },
    {
        "id":       "with-background",
        "name":     "With Background Lamp",
        "tagline":  "Full photo with vibrant background",
        "price":    1600,
        "old_price":2200,
        "tag":      "Sale",
        "tag_type": "sale",
        "stars":    5,
        "reviews":  203,
        "image":    "with-background.jpg",
        "visible":  True,
    },
    {
        "id":       "spotify-uncut",
        "name":     "Spotify Uncut Lamp",
        "tagline":  "Your favorite song, forever glowing",
        "price":    1600,
        "old_price":2200,
        "tag":      "Sale",
        "tag_type": "sale",
        "stars":    5,
        "reviews":  84,
        "image":    "spotify uncut.jpg",
        "visible":  True,
    },
    {
        "id":       "spotify-cutout",
        "name":     "Spotify Cutout Lamp",
        "tagline":  "Cutout style with your Spotify track",
        "price":    1600,
        "old_price":2200,
        "tag":      "Sale",
        "tag_type": "sale",
        "stars":    4,
        "reviews":  61,
        "image":    "spotify-cutout.jpg",
        "visible":  True,
    },
]

for p in PRODUCTS:
    pid = p.pop("id")
    db.collection("products").document(pid).set(p)
    print(f"✅ Seeded: {p['name']}")

print("\nDone! Products are now in Firestore.")
