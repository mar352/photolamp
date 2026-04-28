import os
import json
import firebase_admin
import cloudinary
import cloudinary.uploader
from firebase_admin import credentials, auth as fb_auth, firestore
from flask import Flask, render_template, request, jsonify, session, redirect
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from functools import wraps

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "photolamp-dev-secret")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"]   = False
app.config["PERMANENT_SESSION_LIFETIME"] = 86400 * 7  # 7 days

# ── Firebase Admin init ───────────────────────────────────────────────────────
if not firebase_admin._apps:
    # Support both JSON string (Vercel env var) and file path (local dev)
    firebase_creds_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
    if firebase_creds_json:
        cred_dict = json.loads(firebase_creds_json)
        cred = credentials.Certificate(cred_dict)
    else:
        cred_path = os.getenv("FIREBASE_CREDENTIALS", "firebase-credentials.json")
        cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()

# ── Upload config ─────────────────────────────────────────────────────────────
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

# ── Cloudinary config ─────────────────────────────────────────────────────────
cloudinary.config(
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key    = os.getenv("CLOUDINARY_API_KEY"),
    api_secret = os.getenv("CLOUDINARY_API_SECRET"),
    secure     = True
)

# ── Products (hardcoded IDs/images, prices editable via Firestore) ────────────
PRODUCTS_BASE = [
    {"id":"cutout",          "name":"Cutout Design Lamp",    "image":"cutout design.jpg"},
    {"id":"with-background", "name":"With Background Lamp",  "image":"with-background.jpg"},
    {"id":"spotify-uncut",   "name":"Spotify Uncut Lamp",    "image":"spotify uncut.jpg"},
    {"id":"spotify-cutout",  "name":"Spotify Cutout Lamp",   "image":"spotify-cutout.jpg"},
]

HARDCODED_IDS = {p["id"] for p in PRODUCTS_BASE}

def get_products(visible_only=False):
    products = []

    # 1. Original 4 — hardcoded base, Firestore overrides price/tag/etc.
    for base in PRODUCTS_BASE:
        p = dict(base)
        p.setdefault("tagline",   "Personalized photo lamp")
        p.setdefault("price",     1600)
        p.setdefault("old_price", None)
        p.setdefault("tag",       None)
        p.setdefault("tag_type",  "")
        p.setdefault("stars",     5)
        p.setdefault("reviews",   0)
        p.setdefault("visible",   True)
        p["hardcoded"] = True
        try:
            doc = db.collection("products").document(p["id"]).get()
            if doc.exists:
                overrides = doc.to_dict()
                overrides.pop("image", None)   # never override image
                p.update(overrides)
                p["id"]    = base["id"]
                p["image"] = base["image"]
        except Exception:
            pass
        if visible_only and not p.get("visible", True):
            continue
        products.append(p)

    # 2. Extra products — fully from Firestore
    try:
        docs = db.collection("products").stream()
        for doc in docs:
            if doc.id in HARDCODED_IDS:
                continue                       # skip originals, already handled
            p = doc.to_dict()
            p["id"]        = doc.id
            p["hardcoded"] = False
            p.setdefault("visible",   True)
            p.setdefault("old_price", None)
            p.setdefault("tag",       None)
            p.setdefault("tag_type",  "")
            p.setdefault("stars",     5)
            p.setdefault("reviews",   0)
            if visible_only and not p["visible"]:
                continue
            products.append(p)
    except Exception:
        pass

    return products

TESTIMONIALS = [
    {
        "text": "Thank you, Photo Lamp! Nagustuhan ng bff ko yung gift. to. Friendly and napaka understanding kausap. Till nxt transaction.",
        "name": "Haychel Solon-Tordecilla",
        "location": "Philippines",
        "avatar": "/static/haychel.jpg",
        "stars": 5,
        "featured": True,
    },
    {
        "text": "I ordered this as a gift for my mom's birthday with a photo of us from 20 years ago. She cried. I cried. It's the most meaningful gift I've ever given.",
        "name": "Sarah M.",
        "location": "New York, USA",
        "avatar": "https://i.pravatar.cc/48?img=47",
        "stars": 5,
        "featured": False,
    },
    {
        "text": "Highly recommended, bilis magresponse and nagawa agad ang layout and mabilis ang shipping. Thank you po ulit :)))",
        "name": "Erika Roño",
        "location": "Philippines",
        "avatar": "/static/erika-rono.jpg",
        "stars": 5,
        "featured": False,
    },
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user"):
            return jsonify({"error": "Login required"}), 401
        return f(*args, **kwargs)
    return decorated

# ── Page routes ───────────────────────────────────────────────────────────────

@app.route("/")
def index():
    products = get_products(visible_only=True)
    return render_template("index.html", products=products, testimonials=TESTIMONIALS)

@app.route("/product/<product_id>")
def product(product_id):
    products = get_products()
    item = next((p for p in products if p["id"] == product_id), None)
    if not item:
        return render_template("404.html"), 404
    return render_template("product.html", product=item, products=products)

@app.route("/cart")
def cart():
    cart_items = session.get("cart", [])
    total = sum(i["price"] * i["qty"] for i in cart_items)
    return render_template("cart.html", cart=cart_items, total=total)


@app.route("/checkout")
def checkout():
    if not session.get("user"):
        return redirect("/")
    cart_items = session.get("cart", [])
    if not cart_items:
        return redirect(url_for("cart"))
    total = sum(i["price"] * i["qty"] for i in cart_items)
    return render_template("checkout.html", cart=cart_items, total=total)


@app.route("/profile")
def profile():
    if not session.get("user"):
        return redirect("/")
    return render_template("profile.html", user=session["user"])



@app.route("/api/orders/rate", methods=["POST"])
@login_required
def rate_order():
    data     = request.get_json()
    order_id = data.get("order_id", "")
    stars    = int(data.get("stars", 0))
    comment  = data.get("comment", "").strip()
    uid      = session["user"]["uid"]

    if not order_id or stars < 1 or stars > 5:
        return jsonify({"error": "Invalid rating"}), 400

    # Verify order belongs to this user
    doc = db.collection("orders").document(order_id).get()
    if not doc.exists or doc.to_dict().get("uid") != uid:
        return jsonify({"error": "Order not found"}), 404

    db.collection("orders").document(order_id).update({
        "rating":          stars,
        "rating_comment":  comment,
        "awaiting_rating": False,
        "rated_at":        firestore.SERVER_TIMESTAMP,
    })
    return jsonify({"message": "Thank you for your rating! ⭐"})


@app.route("/api/account/update", methods=["POST"])
@login_required
def update_account():
    name = request.get_json().get("name", "").strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    uid = session["user"]["uid"]
    db.collection("users").document(uid).update({"name": name})
    session["user"]["name"] = name
    return jsonify({"message": "Account updated!"})
    if not session.get("user"):
        return redirect("/")
    cart_items = session.get("cart", [])
    if not cart_items:
        return redirect(url_for("cart"))
    total = sum(i["price"] * i["qty"] for i in cart_items)
    return render_template("checkout.html", cart=cart_items, total=total)


# ── Address book ──────────────────────────────────────────────────────────────

@app.route("/api/addresses", methods=["GET"])
@login_required
def get_addresses():
    uid  = session["user"]["uid"]
    docs = db.collection("users").document(uid).collection("addresses").stream()
    addresses = []
    for doc in docs:
        a = doc.to_dict()
        a["id"] = doc.id
        addresses.append(a)
    return jsonify({"addresses": addresses})


@app.route("/api/addresses/save", methods=["POST"])
@login_required
def save_address():
    uid  = session["user"]["uid"]
    data = request.get_json()
    label    = data.get("label", "Home").strip()
    address  = data.get("address", "").strip()
    phone    = data.get("phone", "").strip()
    if not address:
        return jsonify({"error": "Address is required"}), 400

    ref = db.collection("users").document(uid).collection("addresses").add({
        "label":      label,
        "address":    address,
        "phone":      phone,
        "created_at": firestore.SERVER_TIMESTAMP,
    })
    return jsonify({"message": "Address saved!", "id": ref[1].id})


@app.route("/api/addresses/delete", methods=["POST"])
@login_required
def delete_address():
    uid  = session["user"]["uid"]
    aid  = request.get_json().get("id")
    db.collection("users").document(uid).collection("addresses").document(aid).delete()
    return jsonify({"message": "Address deleted."})


# ── Notifications ─────────────────────────────────────────────────────────────

@app.route("/api/notifications")
@login_required
def get_notifications():
    uid  = session["user"]["uid"]
    docs = db.collection("users").document(uid).collection("notifications")\
             .order_by("created_at", direction=firestore.Query.DESCENDING)\
             .limit(20).stream()
    notifs = []
    for doc in docs:
        n = doc.to_dict()
        n["id"]   = doc.id
        n["time"] = fmt_time(n.get("created_at"))
        n.pop("created_at", None)
        notifs.append(n)
    unread = sum(1 for n in notifs if not n.get("read"))
    return jsonify({"notifications": notifs, "unread": unread})


@app.route("/api/notifications/read", methods=["POST"])
@login_required
def mark_notifications_read():
    uid  = session["user"]["uid"]
    nid  = request.get_json().get("id")
    if nid:
        db.collection("users").document(uid).collection("notifications")\
          .document(nid).update({"read": True})
    else:
        # Mark all read
        docs = db.collection("users").document(uid).collection("notifications")\
                 .where("read", "==", False).stream()
        for doc in docs:
            doc.reference.update({"read": True})
    return jsonify({"ok": True})

# ── Auth routes (Firebase) ────────────────────────────────────────────────────

@app.route("/api/auth/login", methods=["POST"])
def login():
    data     = request.get_json()
    id_token = data.get("idToken", "")
    if not id_token:
        return jsonify({"error": "No token provided"}), 400
    try:
        decoded = fb_auth.verify_id_token(id_token)
        uid     = decoded["uid"]
        email   = decoded.get("email", "")
        name    = decoded.get("name") or email.split("@")[0].replace(".", " ").title()

        # Upsert user doc in Firestore
        db.collection("users").document(uid).set({
            "name":  name,
            "email": email,
            "uid":   uid,
        }, merge=True)

        # Check if admin
        user_doc = db.collection("users").document(uid).get()
        role = user_doc.to_dict().get("role", "customer") if user_doc.exists else "customer"

        session.clear()  # clear any stale session data
        session["user"] = {"uid": uid, "name": name, "email": email, "role": role}
        return jsonify({
            "message":  f"Welcome back, {name}!",
            "name":     name,
            "role":     role,
            "redirect": "/admin" if role == "admin" else "/"
        })
    except Exception as e:
        return jsonify({"error": f"Authentication failed: {str(e)}"}), 401


@app.route("/api/auth/register", methods=["POST"])
def register():
    """
    Creates a new Firebase Auth user, then stores profile in Firestore.
    """
    data     = request.get_json()
    name     = data.get("name", "").strip()
    email    = data.get("email", "").strip()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"error": "Please fill in all fields."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    try:
        user = fb_auth.create_user(email=email, password=password, display_name=name)
        db.collection("users").document(user.uid).set({
            "name":  name,
            "email": email,
            "uid":   user.uid,
        })
        # Return a custom token so client can sign in immediately
        custom_token = fb_auth.create_custom_token(user.uid).decode("utf-8")
        return jsonify({
            "message":     f"Account created! Welcome, {name}!",
            "customToken": custom_token,
            "name":        name,
        })
    except fb_auth.EmailAlreadyExistsError:
        return jsonify({"error": "An account with this email already exists."}), 409
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ── Cart routes ───────────────────────────────────────────────────────────────

@app.route("/api/cart/add", methods=["POST"])
def add_to_cart():
    data       = request.get_json()
    cart       = session.get("cart", [])
    product_id = data.get("id")
    photo_url  = data.get("photo_url", "")
    products   = get_products()
    item       = next((p for p in products if p["id"] == product_id), None)
    if not item:
        return jsonify({"error": "Product not found"}), 404

    existing = next((c for c in cart if c["id"] == product_id), None)
    if existing:
        existing["qty"] += 1
        if photo_url:
            existing["photo_url"] = photo_url
    else:
        cart.append({"id": product_id, "name": item["name"],
                     "price": item["price"], "image": item["image"],
                     "photo_url": photo_url, "qty": 1})
    session["cart"] = cart

    if session.get("user"):
        uid = session["user"]["uid"]
        db.collection("carts").document(uid).set({"items": cart})

    return jsonify({"count": sum(i["qty"] for i in cart), "message": "Added to cart!"})


@app.route("/api/cart/remove", methods=["POST"])
def remove_from_cart():
    data = request.get_json()
    cart = session.get("cart", [])
    cart = [c for c in cart if c["id"] != data.get("id")]
    session["cart"] = cart

    if session.get("user"):
        uid = session["user"]["uid"]
        db.collection("carts").document(uid).set({"items": cart})

    return jsonify({"count": sum(i["qty"] for i in cart)})


# ── Orders ────────────────────────────────────────────────────────────────────

@app.route("/api/orders/place", methods=["POST"])
@login_required
def place_order():
    cart  = session.get("cart", [])
    if not cart:
        return jsonify({"error": "Cart is empty"}), 400

    uid   = session["user"]["uid"]
    total = sum(i["price"] * i["qty"] for i in cart)
    data  = request.get_json() or {}

    # FCFS: assign next queue number
    docs    = db.collection("orders").order_by("queue_number",
              direction=firestore.Query.DESCENDING).limit(1).stream()
    max_num = 0
    for d in docs:
        max_num = d.to_dict().get("queue_number", 0)
    queue_number = max_num + 1

    order_ref = db.collection("orders").add({
        "uid":            uid,
        "email":          data.get("email") or session["user"]["email"],
        "customer_name":  data.get("full_name") or session["user"]["name"],
        "phone":          data.get("phone", ""),
        "address":        data.get("address", ""),
        "notes":          data.get("notes", ""),
        "payment":        data.get("payment", "cod"),
        "items":          cart,
        "product_name":   cart[0]["name"] if cart else "—",
        "photo_url":      cart[0].get("photo_url", "") if cart else "",
        "total":          total,
        "status":         "pending",
        "queue_number":   queue_number,
        "created_at":     firestore.SERVER_TIMESTAMP,
    })

    session["cart"] = []
    db.collection("carts").document(uid).set({"items": []})

    # Notify buyer of successful order
    db.collection("users").document(uid).collection("notifications").add({
        "message":      f"🎉 Order placed! You are #{queue_number:03d} in queue. We'll start processing soon!",
        "type":         "order",
        "order_id":     order_ref[1].id,
        "queue_number": queue_number,
        "read":         False,
        "created_at":   firestore.SERVER_TIMESTAMP,
    })

    return jsonify({"message": f"Order placed! You are #{queue_number:03d} in queue.",
                    "order_id": order_ref[1].id,
                    "queue_number": queue_number})


@app.route("/api/orders", methods=["GET"])
def get_orders():
    user = session.get("user")
    if not user:
        return jsonify({"orders": [], "error": "not logged in"}), 200
    uid  = user["uid"]
    app.logger.info(f"[get_orders] uid={uid}")
    try:
        docs = db.collection("orders").where("uid", "==", uid).stream()
        orders = []
        for doc in docs:
            try:
                o = doc.to_dict()
                o["id"]              = doc.id
                o["created_at"]      = fmt_time(o.get("created_at"))
                o["awaiting_rating"] = bool(o.get("awaiting_rating", False))
                o["rating"]          = o.get("rating") or None
                o["rating_comment"]  = o.get("rating_comment", "")
                o["status"]          = o.get("status", "pending")
                o["total"]           = o.get("total", 0)
                o["product_name"]    = o.get("product_name", "Order")
                o["queue_number"]    = o.get("queue_number", 0)
                o["address"]         = o.get("address", "")
                o.pop("items", None)
                orders.append(o)
            except Exception:
                continue
        orders.sort(key=lambda x: x.get("queue_number", 0), reverse=True)
        return jsonify({"orders": orders})
    except Exception as e:
        app.logger.error(f"[get_orders] error: {e}")
        return jsonify({"orders": [], "error": str(e)}), 200

# ── Newsletter ────────────────────────────────────────────────────────────────

@app.route("/api/newsletter", methods=["POST"])
def newsletter():
    email = request.get_json().get("email", "").strip()
    if not email:
        return jsonify({"error": "Invalid email"}), 400
    db.collection("newsletter").document(email).set({"email": email,
        "subscribed_at": firestore.SERVER_TIMESTAMP})
    return jsonify({"message": f"Thanks! {email} has been subscribed."})

# ── Upload ────────────────────────────────────────────────────────────────────

@app.route("/api/upload", methods=["POST"])
def upload_photo():
    if "photo" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    file = request.files["photo"]
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "Invalid file"}), 400
    try:
        result = cloudinary.uploader.upload(
            file,
            folder="photolamp",
            allowed_formats=["jpg", "jpeg", "png", "webp"],
            transformation=[{"quality": "auto", "fetch_format": "auto"}]
        )
        return jsonify({"url": result["secure_url"]})
    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500

# ── Chat ──────────────────────────────────────────────────────────────────────

CHAT_KB = [
    (["hi", "hello", "hey", "howdy"],
     "Hey there! 👋 Welcome to Photo Lamp. How can I help you today?"),
    (["products", "lamps", "what do you sell", "collection"],
     "We have 4 lamps:\n• **Cutout Design** — ₱1,450\n• **With Background** — ₱1,600\n• **Spotify Uncut** — ₱1,600\n• **Spotify Cutout** — ₱1,600\n\nAll on sale! 🌟"),
    (["cutout", "cutout design"],
     "The **Cutout Design Lamp** is ₱1,450 (was ₱2,000). Clean silhouette style — perfect for portraits. [View it](/product/cutout)"),
    (["spotify", "spotify uncut", "spotify cutout"],
     "Our Spotify lamps are ₱1,600 each! Show off your favorite song in a glowing lamp. [Spotify Uncut](/product/spotify-uncut) · [Spotify Cutout](/product/spotify-cutout)"),
    (["background", "with background"],
     "The **With Background Lamp** is ₱1,600 (was ₱2,200). Full photo with a beautiful background glow. [View it](/product/with-background)"),
    (["custom", "customize", "personalize", "photo", "upload"],
     "Every lamp is personalized with your photo! Upload your image (JPG or PNG), pick your size and light color, and we handle the rest. 📸"),
    (["price", "cost", "how much", "magkano"],
     "Cutout Design: ₱1,450 · All others: ₱1,600. All currently on sale! 🎉"),
    (["shipping", "delivery", "padala"],
     "We ship within 48 hours. Free shipping on orders over ₱1,500! 📦"),
    (["return", "refund", "exchange"],
     "30-day hassle-free returns. Not happy? We'll make it right. 💛"),
    (["warranty", "guarantee", "broken"],
     "Every lamp has a 1-year warranty. We'll replace it — no questions asked."),
    (["gift", "regalo", "birthday", "anniversary", "kaarawan"],
     "Photo Lamps are the perfect gift! 🎁 Great for birthdays, anniversaries, and weddings."),
    (["order", "buy", "purchase", "checkout"],
     "Ready to order? Browse our [shop](/#products), pick your lamp, upload your photo, and add to cart! 🛒"),
    (["track", "tracking", "where is my order"],
     "You'll get a tracking number by email once your order ships. Usually within 48 hours!"),
    (["contact", "email", "support", "help"],
     "Reach us at **hello@photolamp.com** or DM us on Instagram @photolamp. 💬"),
    (["thank", "thanks", "salamat"],
     "You're welcome! 😊 Anything else I can help with?"),
    (["bye", "goodbye", "paalam"],
     "Goodbye! Thanks for visiting Photo Lamp. 🌟"),
]

def get_bot_reply(message: str) -> str:
    msg = message.lower().strip()
    for keywords, reply in CHAT_KB:
        if any(kw in msg for kw in keywords):
            return reply
    return "I'm not sure about that! Try asking about our products, pricing, or shipping — or email hello@photolamp.com 💛"

@app.route("/api/chat", methods=["POST"])
def chat():
    data    = request.get_json()
    user_msg = data.get("message", "").strip()
    if not user_msg:
        return jsonify({"reply": "Please type a message!"}), 400
    return jsonify({"reply": get_bot_reply(user_msg)})


# ── Admin guard ───────────────────────────────────────────────────────────────

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = session.get("user")
        if not user:
            return redirect("/")
        # Check admin role in Firestore
        doc = db.collection("users").document(user["uid"]).get()
        if not doc.exists or doc.to_dict().get("role") != "admin":
            return redirect("/")
        return f(*args, **kwargs)
    return decorated

def fmt_time(ts):
    """Format Firestore timestamp or return string as-is."""
    if ts is None:
        return "—"
    try:
        from datetime import timezone
        dt = ts.astimezone(timezone.utc)
        return dt.strftime("%b %d, %Y %I:%M %p")
    except AttributeError:
        return str(ts) if ts else "—"
    except Exception:
        return "—"

def get_queue_orders():
    docs = db.collection("orders")\
             .order_by("queue_number")\
             .stream()
    orders = []
    for doc in docs:
        o = doc.to_dict()
        o["id"] = doc.id
        o["created_at"] = fmt_time(o.get("created_at"))
        # Estimate wait: 30 min per pending order ahead
        orders.append(o)
    # Add est_wait
    pending_count = 0
    for o in orders:
        if o["status"] == "pending":
            o["est_wait"] = f"~{pending_count * 30} min" if pending_count else "Next up"
            pending_count += 1
        else:
            o["est_wait"] = "—"
    return orders

# ── Admin pages ───────────────────────────────────────────────────────────────

@app.route("/admin")
@admin_required
def admin_dashboard():
    orders = get_queue_orders()
    total      = len(orders)
    queued     = sum(1 for o in orders if o["status"] == "pending")
    processing = sum(1 for o in orders if o["status"] == "processing")
    completed  = sum(1 for o in orders if o["status"] == "completed")
    shipped    = sum(1 for o in orders if o["status"] == "shipped")

    current_order  = next((o for o in orders if o["status"] == "processing"), None)
    queue_preview  = [o for o in orders if o["status"] == "pending"][:5]

    # Recent activity from last 10 orders
    recent_activity = []
    for o in sorted(orders, key=lambda x: x.get("queue_number", 0), reverse=True)[:8]:
        recent_activity.append({
            "type":    "order",
            "message": f"Order #{o.get('queue_number','?'):03d} — {o.get('customer_name','?')} ({o['status']})",
            "time":    o["created_at"],
        })

    stats = dict(total=total, queued=queued, processing=processing,
                 completed=completed, shipped=shipped)
    return render_template("admin/dashboard.html", active="dashboard",
                           stats=stats, current_order=current_order,
                           queue_preview=queue_preview,
                           recent_activity=recent_activity)


@app.route("/admin/queue")
@admin_required
def admin_queue():
    orders = get_queue_orders()
    current_order = next((o for o in orders if o["status"] == "processing"), None)
    queue = [o for o in orders if o["status"] in ("pending", "processing", "completed", "shipped")]
    return render_template("admin/queue.html", active="queue",
                           queue=queue, current_order=current_order)


@app.route("/admin/orders")
@admin_required
def admin_orders():
    orders = get_queue_orders()
    return render_template("admin/orders.html", active="orders", orders=orders)


@app.route("/admin/products")
@admin_required
def admin_products():
    products = get_products()
    return render_template("admin/products.html", active="products", products=products)


@app.route("/admin/users")
@admin_required
def admin_users():
    docs  = db.collection("users").stream()
    users = [doc.to_dict() for doc in docs]
    return render_template("admin/users.html", active="users", users=users)


@app.route("/admin/settings")
@admin_required
def admin_settings():
    return render_template("admin/settings.html", active="settings")


@app.route("/admin/chat")
@admin_required
def admin_chat():
    return render_template("admin/chat.html", active="chat")


# ── Customer → Admin chat API ─────────────────────────────────────────────────

@app.route("/api/chat/send", methods=["POST"])
def customer_chat_send():
    if not session.get("user"):
        return jsonify({"error": "Login required to message admin."}), 401
    data       = request.get_json()
    text       = data.get("text", "").strip()
    session_id = data.get("session_id", "")
    if not text or not session_id:
        return jsonify({"error": "Missing fields"}), 400
    user        = session.get("user")
    sender_name = user["name"] if user else "Guest"
    db.collection("chat_sessions").document(session_id).set({
        "session_id":   session_id,
        "name":         sender_name,
        "unread":       True,
        "last_message": text,
        "updated_at":   firestore.SERVER_TIMESTAMP,
    }, merge=True)
    db.collection("chat_sessions").document(session_id)\
      .collection("messages").add({
        "text":        text,
        "role":        "customer",
        "sender_name": sender_name,
        "created_at":  firestore.SERVER_TIMESTAMP,
    })
    return jsonify({"ok": True})


@app.route("/api/chat/messages/<session_id>")
def customer_chat_messages(session_id):
    docs = db.collection("chat_sessions").document(session_id)\
             .collection("messages").order_by("created_at").stream()
    msgs = []
    for doc in docs:
        m = doc.to_dict()
        msgs.append({
            "text":        m.get("text", ""),
            "role":        m.get("role", "customer"),
            "sender_name": m.get("sender_name", ""),
            "time":        fmt_time(m.get("created_at")),
        })
    return jsonify({"messages": msgs})


# ── Admin chat API ────────────────────────────────────────────────────────────

@app.route("/admin/api/chat/sessions")
@admin_required
def admin_chat_sessions():
    docs = db.collection("chat_sessions")\
             .order_by("updated_at", direction=firestore.Query.DESCENDING).stream()
    sessions = []
    for doc in docs:
        s = doc.to_dict()
        s["id"] = doc.id
        s.pop("updated_at", None)
        sessions.append(s)
    return jsonify({"sessions": sessions})


@app.route("/admin/api/chat/messages/<session_id>")
@admin_required
def admin_chat_messages(session_id):
    docs = db.collection("chat_sessions").document(session_id)\
             .collection("messages").order_by("created_at").stream()
    msgs = []
    for doc in docs:
        m = doc.to_dict()
        msgs.append({
            "text":        m.get("text", ""),
            "role":        m.get("role", "customer"),
            "sender_name": m.get("sender_name", ""),
            "time":        fmt_time(m.get("created_at")),
        })
    return jsonify({"messages": msgs})


@app.route("/admin/api/chat/reply", methods=["POST"])
@admin_required
def admin_chat_reply():
    data       = request.get_json()
    session_id = data.get("session_id", "")
    text       = data.get("text", "").strip()
    if not session_id or not text:
        return jsonify({"error": "Missing fields"}), 400
    db.collection("chat_sessions").document(session_id)\
      .collection("messages").add({
        "text":        text,
        "role":        "admin",
        "sender_name": "Admin",
        "created_at":  firestore.SERVER_TIMESTAMP,
    })
    db.collection("chat_sessions").document(session_id).update({
        "last_message": f"Admin: {text}",
        "updated_at":   firestore.SERVER_TIMESTAMP,
    })
    return jsonify({"ok": True})


@app.route("/admin/api/chat/read/<session_id>", methods=["POST"])
@admin_required
def admin_chat_read(session_id):
    db.collection("chat_sessions").document(session_id).update({"unread": False})
    return jsonify({"ok": True})


# ── Admin API ─────────────────────────────────────────────────────────────────

@app.route("/admin/api/stats")
@admin_required
def admin_api_stats():
    orders = get_queue_orders()
    return jsonify({
        "total":      len(orders),
        "queued":     sum(1 for o in orders if o["status"] == "pending"),
        "processing": sum(1 for o in orders if o["status"] == "processing"),
        "completed":  sum(1 for o in orders if o["status"] == "completed"),
        "shipped":    sum(1 for o in orders if o["status"] == "shipped"),
    })


@app.route("/admin/api/queue/next", methods=["POST"])
@admin_required
def admin_queue_next():
    """Start processing the next pending order (FCFS)."""
    # Check nothing is already processing
    processing = db.collection("orders").where("status", "==", "processing").stream()
    if any(True for _ in processing):
        return jsonify({"error": "An order is already being processed."})

    # Get lowest queue_number with status pending
    docs = db.collection("orders")\
             .where("status", "==", "pending")\
             .order_by("queue_number")\
             .limit(1).stream()
    doc = next(docs, None)
    if not doc:
        return jsonify({"error": "No pending orders in queue."})

    db.collection("orders").document(doc.id).update({"status": "processing"})
    return jsonify({"message": f"Now processing order #{doc.to_dict().get('queue_number','?'):03d}"})


@app.route("/admin/api/queue/status", methods=["POST"])
@admin_required
def admin_queue_status():
    data   = request.get_json()
    doc_id = data.get("id")
    status = data.get("status")
    if status not in ("pending", "processing", "completed", "shipped"):
        return jsonify({"error": "Invalid status"}), 400

    order_doc = db.collection("orders").document(doc_id).get()
    db.collection("orders").document(doc_id).update({"status": status})

    # Push notification to buyer
    if order_doc.exists:
        o    = order_doc.to_dict()
        uid  = o.get("uid")
        qnum = o.get("queue_number", 0)
        msgs = {
            "processing": f"🔧 Your order #{qnum:03d} is now being processed!",
            "completed":  f"✅ Your order #{qnum:03d} is completed and ready to ship!",
            "shipped":    f"🚚 Your order #{qnum:03d} has been shipped! It's on its way.",
            "pending":    f"⏳ Your order #{qnum:03d} has been moved back to pending.",
        }
        if uid and status in msgs:
            db.collection("users").document(uid).collection("notifications").add({
                "message":    msgs[status],
                "type":       status,
                "order_id":   doc_id,
                "queue_number": qnum,
                "read":       False,
                "created_at": firestore.SERVER_TIMESTAMP,
            })
        # When completed or shipped, mark order as awaiting rating
        if status in ("completed", "shipped"):
            db.collection("orders").document(doc_id).update({"awaiting_rating": True})

    return jsonify({"message": f"Status updated to {status}."})


@app.route("/admin/api/queue/skip", methods=["POST"])
@admin_required
def admin_queue_skip():
    """Move order to end of queue by assigning a new high queue_number."""
    data   = request.get_json()
    doc_id = data.get("id")
    # Get max queue_number
    docs = db.collection("orders").order_by("queue_number", direction=firestore.Query.DESCENDING).limit(1).stream()
    max_num = 0
    for d in docs:
        max_num = d.to_dict().get("queue_number", 0)
    db.collection("orders").document(doc_id).update({
        "status":       "pending",
        "queue_number": max_num + 1,
    })
    return jsonify({"message": "Order moved to end of queue."})


@app.route("/admin/api/queue/delete", methods=["POST"])
@admin_required
def admin_queue_delete():
    data   = request.get_json()
    doc_id = data.get("id")
    db.collection("orders").document(doc_id).delete()
    return jsonify({"message": "Order deleted."})


# ── Admin Product CRUD ────────────────────────────────────────────────────────

@app.route("/admin/api/products/save", methods=["POST"])
@admin_required
def admin_product_save():
    data = request.get_json()
    pid  = data.get("id", "").strip().lower().replace(" ", "-")
    if not pid:
        return jsonify({"error": "Product ID is required"}), 400

    payload = {
        "name":      data.get("name", "").strip(),
        "tagline":   data.get("tagline", "").strip(),
        "price":     int(data.get("price", 0)),
        "old_price": int(data.get("old_price")) if data.get("old_price") else None,
        "tag":       data.get("tag", "").strip() or None,
        "tag_type":  data.get("tag_type", "").strip(),
        "stars":     int(data.get("stars", 5)),
        "reviews":   int(data.get("reviews", 0)),
        "image":     data.get("image", "").strip(),
        "visible":   bool(data.get("visible", True)),
    }
    db.collection("products").document(pid).set(payload, merge=True)
    return jsonify({"message": f"Product '{payload['name']}' saved!"})


@app.route("/admin/api/products/delete", methods=["POST"])
@admin_required
def admin_product_delete():
    pid = request.get_json().get("id", "")
    if not pid:
        return jsonify({"error": "No product ID"}), 400
    db.collection("products").document(pid).delete()
    return jsonify({"message": "Product deleted."})


@app.route("/admin/api/products/toggle", methods=["POST"])
@admin_required
def admin_product_toggle():
    data    = request.get_json()
    pid     = data.get("id")
    visible = bool(data.get("visible"))
    db.collection("products").document(pid).update({"visible": visible})
    return jsonify({"message": "Visibility updated."})


@app.route("/sw.js")
def service_worker():
    return "", 404


if __name__ == "__main__":
    app.run(debug=True)
