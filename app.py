from flask import Flask, render_template, request, redirect, url_for, send_file
import sqlite3
import secrets
import string
import qrcode
import io

app = Flask(__name__)

DATABASE = "urls.db"


# DATABASE CONNECTION
def get_db():
    return sqlite3.connect(DATABASE)


# DATABASE INITIALIZATION
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            short_code TEXT UNIQUE,
            original_url TEXT,
            click_count INTEGER DEFAULT 0
        )
    """)

    # Add click_count to existing databases if missing
    columns = [
        row[1] for row in
        conn.execute("PRAGMA table_info(urls)").fetchall()
    ]

    if "click_count" not in columns:
        conn.execute(
            "ALTER TABLE urls ADD COLUMN click_count INTEGER DEFAULT 0"
        )

    conn.commit()
    conn.close()


# Initialize database
init_db()


# GENERATE SHORT CODE
def generate_code():
    return ''.join(
        secrets.choice(string.ascii_letters + string.digits)
        for _ in range(6)
    )


# QR CODE GENERATOR
@app.route("/qr/<code>")
def generate_qr(code):
    conn = get_db()

    result = conn.execute(
        "SELECT original_url FROM urls WHERE short_code = ?",
        (code,)
    ).fetchone()

    conn.close()

    if result is None:
        return "URL not found!", 404

    short_url = url_for(
        "redirect_url",
        code=code,
        _external=True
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


# URL HISTORY
@app.route("/history")
def history():
    conn = get_db()

    urls = conn.execute(
        "SELECT short_code, original_url FROM urls ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template("history.html", urls=urls)


# QR GENERATOR PAGE
@app.route("/qr-generator")
def qr_page():
    return render_template("qr.html")


# ANALYTICS DASHBOARD
@app.route("/analytics")
def analytics():
    conn = get_db()

    urls = conn.execute("""
        SELECT short_code, original_url, click_count
        FROM urls
        ORDER BY click_count DESC
    """).fetchall()

    total_clicks = conn.execute(
        "SELECT COALESCE(SUM(click_count), 0) FROM urls"
    ).fetchone()[0]

    total_urls = conn.execute(
        "SELECT COUNT(*) FROM urls"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "analytics.html",
        urls=urls,
        total_clicks=total_clicks,
        total_urls=total_urls
    )


# HOME PAGE AND URL SHORTENING
@app.route("/", methods=["GET", "POST"])
def home():
    short_url = None
    error = None

    if request.method == "POST":
        original_url = request.form.get("url", "").strip()

        if not original_url.startswith(("http://", "https://")):
            error = "Please enter a valid URL starting with http:// or https://"

        else:
            conn = get_db()
            code = generate_code()

            try:
                conn.execute(
                    """
                    INSERT INTO urls (short_code, original_url)
                    VALUES (?, ?)
                    """,
                    (code, original_url)
                )

                conn.commit()

                short_url = url_for(
                    "redirect_url",
                    code=code,
                    _external=True
                )

            except sqlite3.IntegrityError:
                error = "Please try again. URL code already exists."

            finally:
                conn.close()

    conn = get_db()

    total_urls = conn.execute(
        "SELECT COUNT(*) FROM urls"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "index.html",
        short_url=short_url,
        error=error,
        total_urls=total_urls
    )


# SHORT URL REDIRECTION + CLICK TRACKING
@app.route("/<code>")
def redirect_url(code):
    conn = get_db()

    result = conn.execute(
        "SELECT original_url FROM urls WHERE short_code = ?",
        (code,)
    ).fetchone()

    if result:
        conn.execute(
            """
            UPDATE urls
            SET click_count = click_count + 1
            WHERE short_code = ?
            """,
            (code,)
        )

        conn.commit()
        conn.close()

        return redirect(result[0])

    conn.close()

    return "Short URL not found!", 404


if __name__ == "__main__":
    app.run(debug=True)