from flask import Flask, render_template, request, redirect, url_for, send_file
import sqlite3
import secrets
import string
import qrcode
import io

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
@app.route("/qr/<code>")
def generate_qr(code):
    conn = sqlite3.connect(DATABASE)
    result = conn.execute(
        "SELECT original_url FROM urls WHERE short_code = ?",
        (code,)
    ).fetchone()
    conn.close()

    if result is None:
        return "URL not found!", 404

    short_url = url_for(
        "redirect_url", code=code, _external=True
    )

    qr = qrcode.make(short_url)
    img_io = io.BytesIO()
    qr.save(img_io, format="PNG")
    img_io.seek(0)

    return send_file(
        img_io,
        mimetype="image/png",
        download_name="qrcode.png"
    )
@app.route("/history")
def history():
    conn = sqlite3.connect(DATABASE)
    urls = conn.execute(
        "SELECT short_code, original_url FROM urls ORDER BY id DESC"
    ).fetchall()
    conn.close()

    return render_template("history.html", urls=urls)
@app.route("/qr-generator")
def qr_page():
    return render_template("qr.html")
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