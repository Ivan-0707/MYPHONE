import os, sqlite3, secrets
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
UPLOAD_DIR = BASE / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED = {"png", "jpg", "jpeg", "webp", "gif"}

def db():
    conn = sqlite3.connect(BASE / "myphone.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
          email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
          bio TEXT DEFAULT '', phone_model TEXT DEFAULT '',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS posts(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          body TEXT NOT NULL, phone_model TEXT DEFAULT '', image TEXT DEFAULT '',
          created_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS likes(
          user_id INTEGER NOT NULL, post_id INTEGER NOT NULL,
          PRIMARY KEY(user_id, post_id),
          FOREIGN KEY(user_id) REFERENCES users(id),
          FOREIGN KEY(post_id) REFERENCES posts(id)
        );
        CREATE TABLE IF NOT EXISTS comments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          post_id INTEGER NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id),
          FOREIGN KEY(post_id) REFERENCES posts(id)
        );
        """)
init_db()

def current_user():
    if "user_id" not in session: return None
    with db() as c:
        return c.execute("SELECT id, username, email, bio, phone_model FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please sign in first / Сначала войдите в аккаунт", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject():
    return {"me": current_user(), "lang": session.get("lang", "ru")}

@app.get("/language/<code>")
def language(code):
    if code not in ("ru", "en"): abort(404)
    session["lang"] = code
    return redirect(request.referrer or url_for("index"))

@app.get("/")
def index():
    q = request.args.get("q", "").strip()
    with db() as c:
        sql = """SELECT p.*, u.username,
          (SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id) likes,
          (SELECT COUNT(*) FROM comments cm WHERE cm.post_id=p.id) comments,
          EXISTS(SELECT 1 FROM likes l WHERE l.post_id=p.id AND l.user_id=?) liked
          FROM posts p JOIN users u ON u.id=p.user_id"""
        args = [session.get("user_id", -1)]
        if q:
            sql += " WHERE p.phone_model LIKE ? OR p.body LIKE ? OR u.username LIKE ?"
            args += [f"%{q}%"] * 3
        sql += " ORDER BY p.id DESC"
        posts = c.execute(sql, args).fetchall()
    return render_template("index.html", posts=posts, q=q)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if len(username) < 3 or len(password) < 8 or "@" not in email:
            flash("Username: 3+ chars, valid email, password: 8+ chars.", "error")
        else:
            try:
                with db() as c:
                    c.execute("INSERT INTO users(username,email,password_hash,created_at) VALUES(?,?,?,?)",
                              (username, email, generate_password_hash(password), datetime.utcnow().isoformat()))
                flash("Account created. Welcome to MYPHONE!", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Username or email is already in use.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        with db() as c:
            user = c.execute("SELECT * FROM users WHERE username=? OR email=?", (identity, identity.lower())).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("index"))
        flash("Incorrect login or password.", "error")
    return render_template("auth.html", mode="login")

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.post("/post")
@login_required
def create_post():
    body = request.form.get("body", "").strip()
    model = request.form.get("phone_model", "").strip()
    image_name = ""
    file = request.files.get("image")
    if file and file.filename:
        ext = file.filename.rsplit(".", 1)[-1].lower()
        if ext not in ALLOWED:
            flash("Image must be PNG, JPG, WEBP or GIF.", "error")
            return redirect(url_for("index"))
        image_name = secrets.token_hex(12) + "." + ext
        file.save(UPLOAD_DIR / image_name)
    if not body and not model and not image_name:
        flash("Add a story, phone model or photo first.", "error")
        return redirect(url_for("index"))
    with db() as c:
        c.execute("INSERT INTO posts(user_id,body,phone_model,image,created_at) VALUES(?,?,?,?,?)",
                  (session["user_id"], body, model, image_name, datetime.utcnow().isoformat()))
    return redirect(url_for("index"))

@app.post("/like/<int:post_id>")
@login_required
def like(post_id):
    with db() as c:
        exists = c.execute("SELECT 1 FROM likes WHERE user_id=? AND post_id=?", (session["user_id"], post_id)).fetchone()
        if exists: c.execute("DELETE FROM likes WHERE user_id=? AND post_id=?", (session["user_id"], post_id))
        else:
            c.execute("INSERT OR IGNORE INTO likes(user_id,post_id) VALUES(?,?)", (session["user_id"], post_id))
    return redirect(request.referrer or url_for("index"))

@app.post("/comment/<int:post_id>")
@login_required
def comment(post_id):
    body = request.form.get("body", "").strip()
    if body:
        with db() as c:
            if c.execute("SELECT 1 FROM posts WHERE id=?", (post_id,)).fetchone():
                c.execute("INSERT INTO comments(user_id,post_id,body,created_at) VALUES(?,?,?,?)",
                          (session["user_id"], post_id, body[:1000], datetime.utcnow().isoformat()))
    return redirect(request.referrer or url_for("index"))

@app.get("/profile/<username>")
def profile(username):
    with db() as c:
        user = c.execute("SELECT id,username,bio,phone_model,created_at FROM users WHERE username=?", (username,)).fetchone()
        if not user: abort(404)
        posts = c.execute("""SELECT p.*,
          (SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id) likes,
          (SELECT COUNT(*) FROM comments cm WHERE cm.post_id=p.id) comments
          FROM posts p WHERE p.user_id=? ORDER BY p.id DESC""", (user["id"],)).fetchall()
    return render_template("profile.html", profile=user, posts=posts)

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    user = current_user()
    if request.method == "POST":
        bio = request.form.get("bio", "").strip()[:300]
        phone = request.form.get("phone_model", "").strip()[:80]
        with db() as c:
            c.execute("UPDATE users SET bio=?, phone_model=? WHERE id=?", (bio, phone, user["id"]))
        flash("Profile updated.", "success")
        return redirect(url_for("settings"))
    return render_template("settings.html", user=user)

if __name__ == "__main__":
    app.run(debug=True)
