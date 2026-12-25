from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import secrets
import string

app = Flask(__name__)

DATABASE = "urls.db"


def init_db():
    conn = sqlite3.connect(DATABASE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            short_code TEXT UNIQUE,
            original_url TEXT
        )
    """)
    conn.commit()
    conn.close()


def generate_code():
    return ''.join(
        secrets.choice(string.ascii_letters + string.digits)
        for _ in range(6)
    )


@app.route("/", methods=["GET", "POST"])
def home():
    short_url = None
    error = None

    if request.method == "POST":
        original_url = request.form.get("url", "").strip()

        if not original_url.startswith(("http://", "https://")):
            error = "Please enter a valid URL starting with http:// or https://"
        else:
            conn = sqlite3.connect(DATABASE)
            code = generate_code()

            try:
                conn.execute(
                    "INSERT INTO urls (short_code, original_url) VALUES (?, ?)",
                    (code, original_url)
                )
                conn.commit()
                short_url = url_for(
                    "redirect_url", code=code, _external=True
                )
            finally:
                conn.close()

    return render_template(
        "index.html",
        short_url=short_url,
        error=error
    )


@app.route("/<code>")
def redirect_url(code):
    conn = sqlite3.connect(DATABASE)
    result = conn.execute(
        "SELECT original_url FROM urls WHERE short_code = ?",
        (code,)
    ).fetchone()
    conn.close()

    if result:
        return redirect(result[0])

    return "Short URL not found!", 404


if __name__ == "__main__":
    init_db()
    app.run(debug=True)