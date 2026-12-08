"""Demo offline Dapur Kita. Jalankan dengan python3 lokal/demo.py."""
import subprocess
import threading
from http.cookies import CookieError, SimpleCookie
import html
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote

ROOT = Path(__file__).resolve().parent
DB = ROOT / "demo.sqlite3"
MENU = [
    ("mie", "Mie Aceh", "Mie kuning berbumbu rempah", 20000),
    ("nasi", "Nasi Gurih", "Lengkap dengan telur dan sambal", 15000),
    ("sanger", "Kopi Sanger", "Kopi susu khas Aceh", 12000),
    ("timphan", "Timphan", "Kue pisang isi srikaya, per buah", 3000),
]
PASSWORD = os.environ.get("DAPUR_ADMIN_PASSWORD") or secrets.token_urlsafe(9)


def initialize(db):
    db.execute("CREATE TABLE IF NOT EXISTS menu (id TEXT PRIMARY KEY, name TEXT, description TEXT, price INTEGER)")
    db.executemany("INSERT OR IGNORE INTO menu VALUES (?, ?, ?, ?)", MENU)
    db.execute("CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, time TEXT, items TEXT, note TEXT)")


    columns = {row[1] for row in db.execute("PRAGMA table_info(orders)")}
    if "payment_status" not in columns:
        db.execute("ALTER TABLE orders ADD COLUMN payment_status TEXT")


def rp(n):
    return f"Rp{n:,}".replace(",", ".")


def layout(title, body, admin=False, refresh=False):
    refresh_tag = '<meta http-equiv="refresh" content="15">' if refresh else ""
    menu_state = '' if admin else ' aria-current="location"'
    logout = '<form method="post" action="/admin/logout"><button>Keluar</button></form>' if admin else ""
    return (f'<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{title} · Dapur Kita</title><link rel="stylesheet" href="/style.css">{refresh_tag}</head><body>'
            '<header><div class="mast"><a class="brand" href="/"><i aria-hidden="true">dk</i>Dapur Kita</a>'
            f'<nav aria-label="Navigasi utama"><a href="/"{menu_state}>Menu</a>{logout}</nav></div></header>'
            f'<main><h1>{title}</h1>{body}</main></body></html>')


def menu_page(db):
    categories = {"mie": "Makanan", "nasi": "Makanan", "sanger": "Minuman", "timphan": "Kudapan"}
    cards = []
    for key, name, desc, price in db.execute("SELECT * FROM menu ORDER BY rowid"):
        cards.append(f'<article data-category="{categories[key]}"><img src="/{key}.jpg" alt="" width="240" height="180"><div class="dish"><small>{categories[key]}</small><h2>{name}</h2><p>{desc}</p><strong>{rp(price)}</strong></div>'
                     f'<div class="qty"><button hidden type="button" data-step="-1" aria-label="Kurangi {name}">−</button>'
                     f'<input type="number" aria-label="Jumlah {name}" name="{key}" min="0" max="20" value="0" data-price="{price}" data-name="{name}">'
                     f'<input type="hidden" name="price_{key}" value="{price}">'
                     f'<button hidden type="button" data-step="1" aria-label="Tambah {name}">+</button></div></article>')
    filters = "".join(f'<button type="button" aria-pressed="{str(cat == "Semua").lower()}" data-filter="{cat}">{cat}</button>'
                      for cat in ("Semua", "Makanan", "Minuman", "Kudapan"))
    return layout("Menu khas Aceh", '<form class="shop" method="post" action="/pesan"><div>'
                  f'<div class="filters" hidden aria-label="Kategori menu">{filters}</div><div class="catalog">' + "".join(cards) +
                  '</div></div><aside id="cart"><h2>Pesananmu</h2><p id="empty" hidden>Pilih menu untuk mengisi keranjang.</p>'
                  '<ul id="lines"></ul><label>Catatan untuk dapur <small>(opsional)</small><textarea name="note" maxlength="300" '
                  'placeholder="Misalnya alergi udang atau sambal dipisah"></textarea></label>'
                  '<p id="summary" aria-live="polite"></p><button id="submit">Lanjut ke pembayaran QRIS</button></aside>'
                  '<a class="cart-link" href="#cart" hidden>Lihat pesanan</a></form><script src="/menu.js" defer></script>')


def details(order, admin=False):
    code, time, raw, note, status = order
    rows = json.loads(raw)
    total = sum(q * price for _, q, price in rows)
    lines = "".join(f'<li>{q} × {name} <b>{rp(q * price)}</b></li>' for name, q, price in rows)
    memo = f'<p class="note"><strong>Catatan untuk dapur</strong><br>{html.escape(note)}</p>' if note else ''
    payment = ""
    if status == "pending":
        payment = '<p class="payment-state">Menunggu pembayaran</p>'
        if admin:
            payment += (f'<form method="post" action="/admin/lunas"><input type="hidden" name="id" value="{code}">'
                        '<label><input type="checkbox" required name="verified" value="yes"> '
                        'Saya sudah mencocokkan transaksi masuk di DANA Bisnis.</label><button>Tandai lunas</button></form>')
    elif status == "paid":
        payment = '<p class="payment-state paid">Lunas · Dikonfirmasi admin</p>'
    return (f'<section class="ticket"><div class="ticket-head"><h3>#{code}</h3><small>{time} WIB</small></div>'
            f'<ul>{lines}</ul>{memo}<div class="total"><span>Total pesanan</span><strong>{rp(total)}</strong></div>{payment}</section>')


def admin_page(db):
    prices = "".join(f'<label class="price-row"><img src="/{key}.jpg" alt="" width="44" height="44">'
                     f'<span>{name}</span><span class="price-field">Rp<input aria-label="Harga {name} dalam rupiah" required '
                     f'type="number" name="{key}" value="{price}" min="1" max="9999999"></span></label>'
                     for key, name, _, price in db.execute("SELECT * FROM menu ORDER BY rowid"))
    orders = [details(order, admin=True) for order in db.execute("SELECT * FROM orders ORDER BY rowid DESC")]
    empty = '<div class="empty"><h3>Belum ada pesanan</h3><p>Pesanan yang dibuat dari menu pembeli akan muncul di sini.</p><a href="/">Buka menu pembeli →</a></div>'
    return layout("Dapur penjual", f'<div class="admin-grid"><section class="queue"><div class="panel-head">'
                  f'<h2>Pesanan masuk <small>{len(orders)}</small></h2><a class="reload" href="/admin">Muat ulang</a></div>'
                  f'{"".join(orders) or empty}</section><section class="pricing"><h2>Harga menu</h2>'
                  f'<p>Harga baru berlaku untuk pesanan berikutnya.</p><form method="post" action="/admin/harga">{prices}'
                  '<button>Simpan harga</button></form></section></div>', admin=True)


def login_page(error=""):
    message = f'<p role="alert">{error}</p>' if error else ""
    return layout("Login admin", '<form class="login" method="post" action="/admin/login">'
                  f'{message}<label>Username<input required name="username" autocomplete="username"></label>'
                  '<label>Kata sandi<input required type="password" name="password" autocomplete="current-password"></label>'
                  '<button>Masuk</button></form>')


class AuthBridge:
    def __init__(self):
        self.lock = threading.Lock()
        self.process = subprocess.Popen(["node", str(ROOT / "auth.mjs")], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True)

    def call(self, op, **values):
        with self.lock:
            self.process.stdin.write(json.dumps({"op": op, **values}) + "\n")
            self.process.stdin.flush()
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("Proses Better Auth berhenti.")
            return json.loads(line)

    def close(self):
        self.process.stdin.close()
        self.process.wait()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body="", mime="text/html; charset=utf-8", **headers):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; img-src 'self'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def session_token(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return ""
        token = cookies.get("dapur_session")
        return token.value if token else ""

    def admin_allowed(self):
        if self.server.auth.call("session", token=self.session_token()):
            return True
        self.reply(303, Location="/admin/login")
        return False

    def do_GET(self):
        if self.path == "/admin/login":
            if self.server.auth.call("session", token=self.session_token()):
                return self.reply(303, Location="/admin")
            return self.reply(200, login_page())
        if self.path == "/qris.jpeg":
            return self.reply(200, (ROOT / "qris.jpeg").read_bytes(), "image/jpeg")
        if self.path in {f"/{key}.jpg" for key, *_ in MENU}:
            return self.reply(200, (ROOT / self.path[1:]).read_bytes(), "image/jpeg")
        if self.path in ("/menu.js", "/style.css"):
            mime = "text/javascript" if self.path.endswith(".js") else "text/css"
            return self.reply(200, (ROOT / self.path[1:]).read_text(), mime)
        with sqlite3.connect(DB) as db:
            if self.path == "/":
                return self.reply(200, menu_page(db))
            if self.path == "/admin":
                if self.admin_allowed():
                    self.reply(200, admin_page(db))
                return
            if self.path.startswith("/pesanan/"):
                order = db.execute("SELECT * FROM orders WHERE id=?", (self.path[9:],)).fetchone()
                if order:
                    lines = [f"{q} × {name}" for name, q, price in json.loads(order[2])]
                    total = sum(q * price for _, q, price in json.loads(order[2]))
                    if order[4] == "pending":
                        panel = (f'<section class="qr-panel"><h2>Bayar {rp(total)}</h2>'
                                 '<p>Pindai QRIS, periksa nama merchant, lalu masukkan nominal sesuai total.</p>'
                                 '<a href="/qris.jpeg"><img src="/qris.jpeg" alt="QRIS merchant DANA Bisnis. Buka gambar ukuran penuh."></a>'
                                 '<p>Setelah membayar, tunggu konfirmasi admin. Status diperbarui setiap 15 detik.</p></section>')
                        return self.reply(200, layout("Pembayaran QRIS", '<div class="checkout">' + panel + details(order) + '</div>', refresh=True))
                    message = "\n".join([f"Halo Dapur Kita, pesanan {order[0]}", *lines, f"Total {rp(total)}", order[3]])
                    return self.reply(200, layout("Pesanan tercatat", details(order) +
                                      f'<a href="https://wa.me/?text={quote(message, safe="")}">Kirim lewat WhatsApp</a> · <a href="/">Kembali ke menu</a>'))
        self.reply(404, "Halaman tidak ditemukan.")

    def form_request_allowed(self):
        # A preview proxy can rewrite Host and terminate HTTPS. The browser's
        # fetch metadata describes the original page and form action.
        site = self.headers.get("Sec-Fetch-Site")
        if site is not None:
            return site == "same-origin"

        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if origin:
            return origin in ("http://" + host, "https://" + host)
        port = self.server.server_port
        return host in (f"localhost:{port}", f"127.0.0.1:{port}")

    def do_POST(self):
        if not self.form_request_allowed():
            return self.reply(403, "Buka kembali halaman Dapur Kita, lalu kirim formulir dari halaman tersebut.")
        if self.path == "/admin/logout":
            self.server.auth.call("logout", token=self.session_token())
            return self.reply(303, Location="/admin/login", **{"Set-Cookie": "dapur_session=; Path=/admin; Max-Age=0; HttpOnly; SameSite=Strict"})
        if self.path not in ("/pesan", "/admin/harga", "/admin/login", "/admin/lunas"):
            return self.reply(404)
        admin = self.path in ("/admin/harga", "/admin/lunas")
        if admin and not self.admin_allowed():
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            form = parse_qs(self.rfile.read(size).decode(), max_num_fields=16)
            if self.path == "/admin/login":
                token = self.server.auth.call("login", password=form.get("password", [""])[0]) if form.get("username") == ["admin"] else None
                if not token:
                    return self.reply(401, login_page("Username atau kata sandi salah."))
                cookie = f"dapur_session={token}; Path=/admin; HttpOnly; SameSite=Strict"
                return self.reply(303, Location="/admin", **{"Set-Cookie": cookie})
            with sqlite3.connect(DB) as db:
                db.execute("BEGIN IMMEDIATE")
                if self.path == "/admin/lunas":
                    if form.get("verified") != ["yes"]:
                        return self.reply(400, layout("Periksa transaksi masuk", '<a href="/admin">Kembali ke admin</a>'))
                    result = db.execute("UPDATE orders SET payment_status='paid' WHERE id=? AND payment_status IN ('pending','paid')",
                                        (form.get("id", [""])[0],))
                    if not result.rowcount:
                        return self.reply(404, "Pesanan QRIS tidak ditemukan.")
                    target = "/admin"
                elif admin:
                    for key, *_ in MENU:
                        price = int(form[key][0])
                        if not 1 <= price <= 9999999:
                            raise ValueError
                        db.execute("UPDATE menu SET price=? WHERE id=?", (price, key))
                    target = "/admin"
                else:
                    items = []
                    for key, name, _, price in db.execute("SELECT * FROM menu ORDER BY rowid"):
                        qty = int(form.get(key, ["0"])[0])
                        if not 0 <= qty <= 20:
                            raise ValueError
                        if qty:
                            if int(form["price_" + key][0]) != price:
                                return self.reply(409, layout("Harga menu berubah", '<a href="/">Periksa harga terbaru sebelum memesan kembali</a>'))
                            items.append((name, qty, price))
                    note = form.get("note", [""])[0].strip()
                    if not items or len(note) > 300:
                        raise ValueError
                    code = secrets.token_hex(8)
                    now = datetime.now(timezone(timedelta(hours=7))).strftime("%d/%m/%Y %H:%M")
                    db.execute("INSERT INTO orders (id,time,items,note,payment_status) VALUES (?, ?, ?, ?,'pending')", (code, now, json.dumps(items), note))
                    target = "/pesanan/" + code
        except (KeyError, ValueError):
            return self.reply(400, layout("Periksa isian", ('<a href="/admin">Kembali ke harga menu</a>' if admin else
                                   '<p>Pilih 1–20 porsi per menu yang dipesan. Maksimum 300 karakter untuk catatan.</p><a href="/">Kembali ke menu</a>')))
        self.reply(303, Location=target)


if __name__ == "__main__":
    with sqlite3.connect(DB) as db:
        initialize(db)
    server = ThreadingHTTPServer(("127.0.0.1", 8080), Handler)
    try:
        server.auth = AuthBridge()
    except FileNotFoundError:
        raise SystemExit("Pasang Node.js 22 atau lebih baru untuk Better Auth.")
    try:
        if not server.auth.call("initialize", password=PASSWORD):
            raise RuntimeError("Gagal menyiapkan akun admin.")
        print(f"Menu http://127.0.0.1:8080/   Admin http://127.0.0.1:8080/admin\nLogin: admin   Kata sandi: {PASSWORD}", flush=True)
        server.serve_forever()
    except (BrokenPipeError, RuntimeError) as error:
        raise SystemExit(f"{error} Jalankan npm ci di folder lokal, lalu ulangi.")
    finally:
        server.auth.close()
        server.server_close()
