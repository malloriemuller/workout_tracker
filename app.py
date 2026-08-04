import os
import sqlite3

from flask import Flask, g, jsonify, render_template, request

DB_PATH = os.environ.get("DB_PATH", "./workouts.db")

app = Flask(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS lifts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  movement TEXT NOT NULL,
  rep_max INTEGER NOT NULL,
  weight REAL NOT NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(movement, rep_max)
);
"""

SEED = [
    ("Deadlift", 3, 215),
    ("Back Squat", 1, 225),
]


def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(SCHEMA)
    count = conn.execute("SELECT COUNT(*) FROM lifts").fetchone()[0]
    if count == 0:
        conn.executemany(
            "INSERT INTO lifts (movement, rep_max, weight) VALUES (?, ?, ?)",
            SEED,
        )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/lifts", methods=["GET"])
def get_lifts():
    db = get_db()
    rows = db.execute(
        """
        SELECT movement, rep_max, weight, updated_at
        FROM lifts
        ORDER BY movement COLLATE NOCASE, rep_max
        """
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/api/lifts", methods=["POST"])
def save_lift():
    data = request.get_json(force=True, silent=True) or {}
    movement = (data.get("movement") or "").strip()
    rep_max = data.get("rep_max")
    weight = data.get("weight")

    if not movement:
        return jsonify({"error": "Movement is required."}), 400

    try:
        rep_max = int(rep_max)
    except (TypeError, ValueError):
        return jsonify({"error": "Rep max must be a whole number."}), 400
    if rep_max <= 0:
        return jsonify({"error": "Rep max must be a positive number."}), 400

    try:
        weight = float(weight)
    except (TypeError, ValueError):
        return jsonify({"error": "Weight must be a number."}), 400
    if weight <= 0:
        return jsonify({"error": "Weight must be a positive number."}), 400

    db = get_db()
    db.execute(
        """
        INSERT INTO lifts (movement, rep_max, weight)
        VALUES (?, ?, ?)
        ON CONFLICT(movement, rep_max) DO UPDATE SET
            weight = excluded.weight,
            updated_at = CURRENT_TIMESTAMP
        """,
        (movement, rep_max, weight),
    )
    db.commit()
    return jsonify({"ok": True})


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
