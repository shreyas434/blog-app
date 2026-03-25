from flask import Flask, request, jsonify, render_template, redirect, url_for, abort
import sqlite3, os, datetime

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "blog.db")

# ─────────────────────────────────────────
# DATABASE SETUP
# ─────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id   TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS posts (
            id         TEXT PRIMARY KEY,
            user_id    TEXT NOT NULL,
            title      TEXT NOT NULL,
            body       TEXT NOT NULL,
            category   TEXT NOT NULL,
            likes      INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS comments (
            id         TEXT PRIMARY KEY,
            post_id    TEXT NOT NULL,
            user_id    TEXT NOT NULL,
            text       TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(post_id) REFERENCES posts(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
    """)
    conn.commit()

    # Seed users if empty
    if not c.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        users = [
            ("u1","Aiko Tanaka"),("u2","Raj Mehta"),("u3","Sofia Reyes"),
            ("u4","Leon Dubois"),("u5","Priya Nair"),
        ]
        c.executemany("INSERT INTO users VALUES (?,?)", users)

        categories = ["Technology","Design","Science","Culture","Business","Lifestyle"]
        titles = [
            "The Future of Distributed Systems","Designing for Delight",
            "Quantum Computing Explained","The Renaissance of Brutalism",
            "Why Async-First Teams Win","Biomimicry in Product Design",
            "The Economics of Open Source","Rethinking Creative Workflows",
            "Edge Computing and Real-Time AI","Typography as Interface Language",
        ]
        import uuid, random
        posts = []
        for i in range(100):
            uid = users[i % len(users)][0]
            cat = categories[i % len(categories)]
            title = titles[i % 10] + (f" (Vol. {i//10+1})" if i >= 10 else "")
            body = f"Post #{i+1} — an in-depth exploration by {users[i%len(users)][1]}. " \
                   "Lorem ipsum dolor sit amet, consectetur adipiscing elit. " \
                   "Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua."
            pid = f"p{i+1}"
            dt = (datetime.datetime.utcnow() - datetime.timedelta(days=100-i)).isoformat()
            likes = random.randint(0, 200)
            posts.append((pid, uid, title, body, cat, likes, dt))
        c.executemany("INSERT INTO posts VALUES (?,?,?,?,?,?,?)", posts)

        comments_data = []
        sample_texts = ["Great read!","Insightful.","Couldn't agree more.","Well written!","Loved this."]
        for i, (pid,*_) in enumerate(posts[:30]):
            for j in range(random.randint(1,4)):
                cid = str(uuid.uuid4())[:8]
                cuid = users[j % len(users)][0]
                dt = (datetime.datetime.utcnow() - datetime.timedelta(hours=j)).isoformat()
                comments_data.append((cid, pid, cuid, sample_texts[j%5], dt))
        c.executemany("INSERT INTO comments VALUES (?,?,?,?,?)", comments_data)
        conn.commit()
    conn.close()

def gen_id():
    import uuid
    return str(uuid.uuid4())[:8]

def fmt_dt(iso):
    try:
        return datetime.datetime.fromisoformat(iso).strftime("%b %d, %Y")
    except:
        return iso

# Register template filter
app.jinja_env.filters["fmtdt"] = fmt_dt

CATEGORIES = ["Technology","Design","Science","Culture","Business","Lifestyle"]
CAT_COLORS = {
    "Technology":"#47c5e8","Design":"#e84773","Science":"#47e8a5",
    "Culture":"#e8c547","Business":"#c447e8","Lifestyle":"#e88047",
}
AVATAR_COLORS = {"u1":"#e8c547","u2":"#47c5e8","u3":"#e84773","u4":"#47e8a5","u5":"#c447e8"}

# ─────────────────────────────────────────
# PAGE ROUTES
# ─────────────────────────────────────────
@app.route("/")
def index():
    conn = get_db()
    category = request.args.get("category","")
    user_id  = request.args.get("user_id","")
    sort     = request.args.get("sort","newest")

    q = "SELECT p.*, u.name as author FROM posts p JOIN users u ON p.user_id=u.id WHERE 1=1"
    params = []
    if category: q += " AND p.category=?"; params.append(category)
    if user_id:  q += " AND p.user_id=?";  params.append(user_id)
    order = {"newest":"p.created_at DESC","oldest":"p.created_at ASC","popular":"p.likes DESC"}.get(sort,"p.created_at DESC")
    q += f" ORDER BY {order}"

    posts = conn.execute(q, params).fetchall()
    users = conn.execute("SELECT * FROM users").fetchall()
    stats = {
        "posts":   conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0],
        "users":   conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "comments":conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0],
    }
    conn.close()
    return render_template("index.html", posts=posts, users=users, stats=stats,
                           categories=CATEGORIES, cat_colors=CAT_COLORS, avatar_colors=AVATAR_COLORS,
                           filters={"category":category,"user_id":user_id,"sort":sort})

@app.route("/post/<post_id>")
def post_detail(post_id):
    conn = get_db()
    post = conn.execute("SELECT p.*, u.name as author FROM posts p JOIN users u ON p.user_id=u.id WHERE p.id=?", (post_id,)).fetchone()
    if not post: abort(404)
    comments = conn.execute(
        "SELECT c.*, u.name as author FROM comments c JOIN users u ON c.user_id=u.id WHERE c.post_id=? ORDER BY c.created_at ASC",
        (post_id,)).fetchall()
    users = conn.execute("SELECT * FROM users").fetchall()
    conn.close()
    return render_template("post.html", post=post, comments=comments, users=users,
                           categories=CATEGORIES, cat_colors=CAT_COLORS, avatar_colors=AVATAR_COLORS)

# ─────────────────────────────────────────
# REST API — POSTS
# ─────────────────────────────────────────
@app.route("/api/posts", methods=["GET"])
def api_get_posts():
    conn = get_db()
    category = request.args.get("category","")
    user_id  = request.args.get("user_id","")
    sort     = request.args.get("sort","newest")
    q = "SELECT p.*, u.name as author FROM posts p JOIN users u ON p.user_id=u.id WHERE 1=1"
    params = []
    if category: q += " AND p.category=?"; params.append(category)
    if user_id:  q += " AND p.user_id=?";  params.append(user_id)
    order = {"newest":"p.created_at DESC","oldest":"p.created_at ASC","popular":"p.likes DESC"}.get(sort,"p.created_at DESC")
    q += f" ORDER BY {order}"
    posts = [dict(r) for r in conn.execute(q, params).fetchall()]
    conn.close()
    return jsonify(posts)

@app.route("/api/posts/<post_id>", methods=["GET"])
def api_get_post(post_id):
    conn = get_db()
    post = conn.execute("SELECT p.*, u.name as author FROM posts p JOIN users u ON p.user_id=u.id WHERE p.id=?", (post_id,)).fetchone()
    conn.close()
    if not post: return jsonify({"error":"Not found"}), 404
    return jsonify(dict(post))

@app.route("/api/posts", methods=["POST"])
def api_create_post():
    data = request.json or {}
    required = ["user_id","title","body","category"]
    if not all(data.get(k,"").strip() for k in required):
        return jsonify({"error":"Missing required fields: user_id, title, body, category"}), 400
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (data["user_id"],)).fetchone()
    if not user: conn.close(); return jsonify({"error":"User not found"}), 404
    pid = gen_id()
    dt  = datetime.datetime.utcnow().isoformat()
    conn.execute("INSERT INTO posts VALUES (?,?,?,?,?,0,?)",
                 (pid, data["user_id"], data["title"].strip(), data["body"].strip(), data["category"], dt))
    conn.commit()
    post = dict(conn.execute("SELECT p.*, u.name as author FROM posts p JOIN users u ON p.user_id=u.id WHERE p.id=?", (pid,)).fetchone())
    conn.close()
    return jsonify(post), 201

@app.route("/api/posts/<post_id>", methods=["DELETE"])
def api_delete_post(post_id):
    conn = get_db()
    if not conn.execute("SELECT 1 FROM posts WHERE id=?", (post_id,)).fetchone():
        conn.close(); return jsonify({"error":"Not found"}), 404
    conn.execute("DELETE FROM comments WHERE post_id=?", (post_id,))
    conn.execute("DELETE FROM posts WHERE id=?", (post_id,))
    conn.commit(); conn.close()
    return jsonify({"success": True, "deleted": post_id})

# ─────────────────────────────────────────
# REST API — COMMENTS
# ─────────────────────────────────────────
@app.route("/api/posts/<post_id>/comments", methods=["GET"])
def api_get_comments(post_id):
    conn = get_db()
    comments = [dict(r) for r in conn.execute(
        "SELECT c.*, u.name as author FROM comments c JOIN users u ON c.user_id=u.id WHERE c.post_id=? ORDER BY c.created_at ASC",
        (post_id,)).fetchall()]
    conn.close()
    return jsonify(comments)

@app.route("/api/posts/<post_id>/comments", methods=["POST"])
def api_create_comment(post_id):
    data = request.json or {}
    if not data.get("user_id","").strip() or not data.get("text","").strip():
        return jsonify({"error":"Missing user_id or text"}), 400
    conn = get_db()
    if not conn.execute("SELECT 1 FROM posts WHERE id=?", (post_id,)).fetchone():
        conn.close(); return jsonify({"error":"Post not found"}), 404
    cid = gen_id()
    dt  = datetime.datetime.utcnow().isoformat()
    conn.execute("INSERT INTO comments VALUES (?,?,?,?,?)", (cid, post_id, data["user_id"], data["text"].strip(), dt))
    conn.commit()
    comment = dict(conn.execute(
        "SELECT c.*, u.name as author FROM comments c JOIN users u ON c.user_id=u.id WHERE c.id=?", (cid,)).fetchone())
    conn.close()
    return jsonify(comment), 201

@app.route("/api/comments/<comment_id>", methods=["DELETE"])
def api_delete_comment(comment_id):
    conn = get_db()
    if not conn.execute("SELECT 1 FROM comments WHERE id=?", (comment_id,)).fetchone():
        conn.close(); return jsonify({"error":"Not found"}), 404
    conn.execute("DELETE FROM comments WHERE id=?", (comment_id,))
    conn.commit(); conn.close()
    return jsonify({"success": True, "deleted": comment_id})

# ─────────────────────────────────────────
# FORM HANDLERS (non-JS fallback)
# ─────────────────────────────────────────
@app.route("/posts/new", methods=["POST"])
def form_create_post():
    data = {k: request.form.get(k,"").strip() for k in ["user_id","title","body","category"]}
    if all(data.values()):
        conn = get_db()
        pid = gen_id()
        dt  = datetime.datetime.utcnow().isoformat()
        conn.execute("INSERT INTO posts VALUES (?,?,?,?,?,0,?)", (pid, data["user_id"], data["title"], data["body"], data["category"], dt))
        conn.commit(); conn.close()
    return redirect(url_for("index"))

@app.route("/posts/<post_id>/delete", methods=["POST"])
def form_delete_post(post_id):
    conn = get_db()
    conn.execute("DELETE FROM comments WHERE post_id=?", (post_id,))
    conn.execute("DELETE FROM posts WHERE id=?", (post_id,))
    conn.commit(); conn.close()
    return redirect(url_for("index"))

@app.route("/posts/<post_id>/comments/new", methods=["POST"])
def form_create_comment(post_id):
    user_id = request.form.get("user_id","").strip()
    text    = request.form.get("text","").strip()
    if user_id and text:
        conn = get_db()
        cid = gen_id(); dt = datetime.datetime.utcnow().isoformat()
        conn.execute("INSERT INTO comments VALUES (?,?,?,?,?)", (cid, post_id, user_id, text, dt))
        conn.commit(); conn.close()
    return redirect(url_for("post_detail", post_id=post_id))

@app.route("/comments/<comment_id>/delete", methods=["POST"])
def form_delete_comment(comment_id):
    conn = get_db()
    post = conn.execute("SELECT post_id FROM comments WHERE id=?", (comment_id,)).fetchone()
    post_id = post["post_id"] if post else None
    conn.execute("DELETE FROM comments WHERE id=?", (comment_id,))
    conn.commit(); conn.close()
    return redirect(url_for("post_detail", post_id=post_id) if post_id else url_for("index"))

# ─────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
