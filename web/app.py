"""Dapur Kita di Vercel. Tampilan dan alur dari lokal/demo.py (Nabil); data di Redis agar sama di semua instance."""
import hashlib, hmac, html, os, secrets, time
from datetime import datetime, timedelta, timezone
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
import store

ROOT = Path(__file__).resolve().parent
MENU = [("mie", "Mie Aceh", "Mie kuning berbumbu rempah", 20000, "Makanan"),
        ("nasi", "Nasi Gurih", "Lengkap dengan telur dan sambal", 15000, "Makanan"),
        ("sanger", "Kopi Sanger", "Kopi susu khas Aceh", 12000, "Minuman"),
        ("timphan", "Timphan", "Kue pisang isi srikaya, per buah", 3000, "Kudapan")]
ASSETS = {"/style.css": "text/css", "/menu.js": "text/javascript", "/qris.jpeg": "image/jpeg",
          **{f"/{m[0]}.jpg": "image/jpeg" for m in MENU}}
WARNING = ('<p class="warn" role="alert">DEMO TUGAS KULIAH. Dapur Kita warung rekaan dan tidak menjual makanan. '
           'JANGAN transfer uang. QRIS ini milik merchant lain (“Toko elektronik nabi…”) dan hanya contoh.</p>')


AZ = "Vercel " + os.environ.get("VERCEL_REGION", "lokal")


def prices():
    saved = store.get("_harga") or {}
    return {m[0]: int(saved.get(m[0], m[3])) for m in MENU}


def rp(n):
    return f"Rp{int(n):,}".replace(",", ".")


def layout(title, body, admin=False, refresh=False):
    tag = '<meta http-equiv="refresh" content="15">' if refresh else ""
    state = "" if admin else ' aria-current="location"'
    logout = '<form method="post" action="/admin/logout"><button>Keluar</button></form>' if admin else ""
    return ('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{title} · Dapur Kita</title><link rel="stylesheet" href="/style.css">{tag}</head><body>'
            '<header><div class="mast"><a class="brand" href="/"><i aria-hidden="true">dk</i>Dapur Kita</a>'
            f'<nav aria-label="Navigasi utama"><a href="/"{state}>Menu</a>{logout}</nav></div></header>'
            f'<main><h1>{title}</h1>{body}</main><footer>Contoh UMKM untuk tugas kuliah. Jangan isi data pribadi.<br>Server: {AZ}</footer></body></html>')


def menu_page():
    price = prices()
    cards = "".join(
        f'<article data-category="{cat}"><img src="/{key}.jpg" alt="" width="240" height="180"><div class="dish"><small>{cat}</small><h2>{name}</h2><p>{desc}</p><strong>{rp(price[key])}</strong></div>'
        f'<div class="qty"><button hidden type="button" data-step="-1" aria-label="Kurangi {name}">−</button>'
        f'<input type="number" aria-label="Jumlah {name}" name="{key}" min="0" max="20" value="0" data-price="{price[key]}" data-name="{name}">'
        f'<input type="hidden" name="price_{key}" value="{price[key]}">'
        f'<button hidden type="button" data-step="1" aria-label="Tambah {name}">+</button></div></article>'
        for key, name, desc, _, cat in MENU)
    filters = "".join(f'<button type="button" aria-pressed="{str(c == "Semua").lower()}" data-filter="{c}">{c}</button>'
                      for c in ("Semua", "Makanan", "Minuman", "Kudapan"))
    return layout("Menu khas Aceh", '<form class="shop" method="post" action="/pesan"><div>'
                  f'<div class="filters" hidden aria-label="Kategori menu">{filters}</div><div class="catalog">{cards}</div></div>'
                  '<aside id="cart"><h2>Pesananmu</h2><p id="empty" hidden>Pilih menu untuk mengisi keranjang.</p><ul id="lines"></ul>'
                  '<label>Catatan untuk dapur <small>(opsional)</small><textarea name="note" maxlength="300" placeholder="Misalnya sambal dipisah"></textarea></label>'
                  '<p id="summary" aria-live="polite"></p><button id="submit">Lanjut ke pembayaran QRIS (demo)</button></aside>'
                  '<a class="cart-link" href="#cart" hidden>Lihat pesanan</a></form><script src="/menu.js" defer></script>')


def total_of(order):
    return sum(int(i["q"]) * int(i["p"]) for i in order["items"])


def details(order, admin=False):
    code = order["id"]
    lines = "".join(f'<li>{int(i["q"])} × {i["n"]} <b>{rp(int(i["q"]) * int(i["p"]))}</b></li>' for i in order["items"])
    note = order.get("note", "")
    memo = f'<p class="note"><strong>Catatan untuk dapur</strong><br>{html.escape(note)}</p>' if note else ""
    if order["payment_status"] == "paid":
        pay = '<p class="payment-state paid">Lunas · Dikonfirmasi admin</p>'
    else:
        pay = '<p class="payment-state">Menunggu konfirmasi</p>'
        if admin:
            pay += (f'<form method="post" action="/admin/lunas"><input type="hidden" name="id" value="{code}">'
                    '<label><input type="checkbox" required name="verified" value="yes"> Konfirmasi (demo, tanpa transfer)</label>'
                    '<button>Tandai lunas</button></form>')
    return (f'<section class="ticket"><div class="ticket-head"><h3>#{code}</h3><small>{order["time"]} WIB</small></div>'
            f'<ul>{lines}</ul>{memo}<div class="total"><span>Total pesanan</span><strong>{rp(total_of(order))}</strong></div>{pay}</section>')


def order_page(order):
    if order["payment_status"] != "paid":
        panel = (f'<section class="qr-panel"><h2>Contoh bayar {rp(total_of(order))}</h2>'
                 '<img src="/qris.jpeg" alt="Contoh tampilan QRIS, jangan dibayar">'
                 '<p>Status diperbarui setiap 15 detik setelah admin mengonfirmasi.</p></section>')
        return layout("Pembayaran QRIS (demo)", WARNING + '<div class="checkout">' + panel + details(order) + "</div>", refresh=True)
    text = "\n".join([f"Halo Dapur Kita, pesanan {order['id']}", *[f"{int(i['q'])} × {i['n']}" for i in order["items"]],
                      f"Total {rp(total_of(order))}", order.get("note", "")])
    return layout("Pesanan tercatat", details(order) +
                  f'<a href="https://wa.me/?text={quote(text, safe="")}">Kirim lewat WhatsApp</a> · <a href="/">Kembali ke menu</a>')


def admin_page():
    price = prices()
    fields = "".join(f'<label class="price-row"><img src="/{k}.jpg" alt="" width="44" height="44"><span>{n}</span>'
                     f'<span class="price-field">Rp<input aria-label="Harga {n} dalam rupiah" required type="number" name="{k}" value="{price[k]}" min="1" max="9999999"></span></label>'
                     for k, n, *_ in MENU)
    orders = store.orders()
    queue = "".join(details(o, admin=True) for o in orders[:50]) or '<div class="empty"><h3>Belum ada pesanan</h3><a href="/">Buka menu pembeli →</a></div>'
    return layout("Dapur penjual", '<div class="admin-grid"><section class="queue"><div class="panel-head">'
                  f'<h2>Pesanan masuk <small>{len(orders)}</small></h2><a class="reload" href="/admin">Muat ulang</a></div>{queue}</section>'
                  f'<section class="pricing"><h2>Harga menu</h2><p>Harga baru berlaku untuk pesanan berikutnya.</p><form method="post" action="/admin/harga">{fields}'
                  "<button>Simpan harga</button></form></section></div>", admin=True)


def login_page(error=""):
    message = f'<p role="alert">{error}</p>' if error else ""
    return layout("Login admin", f'<form class="login" method="post" action="/admin/login">{message}'
                  '<label>Username<input required name="username" autocomplete="username"></label>'
                  '<label>Kata sandi<input required type="password" name="password" autocomplete="current-password"></label><button>Masuk</button></form>')


def admin_record():
    """Kata sandi admin diambil dari variabel ADMIN_PASSWORD di Vercel, tidak disimpan di kode atau database."""
    password = os.environ.get("ADMIN_PASSWORD", "")
    if len(password) < 10:
        return None
    seed = password + store.env("KV_REST_API_TOKEN", "UPSTASH_REDIS_REST_TOKEN")
    return {"password": password, "secret": hashlib.sha256(seed.encode()).hexdigest()}


def sign(expiry, secret):
    return hmac.new(secret.encode(), expiry.encode(), "sha256").hexdigest()


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def reply(self, status, body="", mime="text/html; charset=utf-8", headers=()):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        base = (("Content-Type", mime), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin"),
                ("Content-Security-Policy", "default-src 'none'; script-src 'self'; img-src 'self'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"))
        for key, value in base + tuple(headers):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def go(self, where, cookie=None):
        self.reply(303, headers=(("Location", where),) + ((("Set-Cookie", cookie),) if cookie else ()))

    def logged_in(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return False
        token = cookies.get("dapur_session")
        if not token or "." not in token.value:
            return False
        expiry, mac = token.value.split(".", 1)
        admin = admin_record()
        return bool(admin and expiry.isdigit() and int(expiry) > time.time()
                    and hmac.compare_digest(mac.encode(), sign(expiry, admin["secret"]).encode()))

    def parse_request(self):
        # vercel.json mengarahkan semua alamat ke fungsi ini; alamat asli dikirim lewat ?__p=
        if not super().parse_request():
            return False
        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
        if "__p" in query:
            self.path = "/" + query["__p"][0]
        return True

    def do_GET(self):
        try:
            self.route_get()
        except Exception as error:
            self.log_error("GET failed: %r", error)
            self.reply(503, "Sistem sedang sibuk, coba lagi.")

    def route_get(self):
        if self.path == "/health":
            return self.reply(200, "ok", "text/plain")
        if self.path in ASSETS:
            return self.reply(200, (ROOT / self.path[1:]).read_bytes(), ASSETS[self.path])
        if self.path == "/":
            return self.reply(200, menu_page())
        if self.path == "/admin/login":
            return self.go("/admin") if self.logged_in() else self.reply(200, login_page())
        if self.path == "/admin":
            return self.reply(200, admin_page()) if self.logged_in() else self.go("/admin/login")
        if self.path.startswith("/pesanan/"):
            code = self.path[9:]
            if len(code) == 16 and all(c in "0123456789abcdef" for c in code):
                order = store.get(code)
                if order:
                    return self.reply(200, order_page(order))
        self.reply(404, "Halaman tidak ditemukan.")

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not origin or origin.split("://")[-1] != self.headers.get("Host"):
            return self.reply(403, "Buka kembali halaman Dapur Kita, lalu kirim formulir dari halaman tersebut.")
        try:
            self.route_post()
        except (KeyError, ValueError):
            self.reply(400, layout("Periksa isian", '<p>Pilih 1–20 porsi per menu. Maksimum 300 karakter untuk catatan.</p><a href="/">Kembali ke menu</a>'))
        except Exception as error:
            self.log_error("POST failed: %r", error)
            self.reply(503, "Belum tersimpan, coba lagi.")

    def route_post(self):
        if self.path == "/admin/logout":
            return self.go("/admin/login", "dapur_session=; Path=/admin; Max-Age=0; HttpOnly; SameSite=Strict")
        if self.path not in ("/pesan", "/admin/harga", "/admin/login", "/admin/lunas"):
            return self.reply(404)
        if self.path in ("/admin/harga", "/admin/lunas") and not self.logged_in():
            return self.go("/admin/login")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 8192:
            raise ValueError
        form = parse_qs(self.rfile.read(size).decode(), max_num_fields=16)
        field = lambda name, default="": form.get(name, [default])[0]
        if self.path == "/admin/login":
            now = time.time()
            if store.too_many("dapur:login", 10, 60):
                return self.reply(429, login_page("Terlalu banyak percobaan, tunggu satu menit."))
            admin = admin_record()
            if not admin:
                return self.reply(503, login_page("Admin belum diatur: isi ADMIN_PASSWORD (minimal 10 karakter) di Vercel."))
            if field("username") != "admin" or not hmac.compare_digest(field("password").encode(), admin["password"].encode()):
                return self.reply(401, login_page("Username atau kata sandi salah."))
            expiry = str(int(now) + 8 * 3600)
            return self.go("/admin", f"dapur_session={expiry}.{sign(expiry, admin['secret'])}; Path=/admin; HttpOnly; Secure; SameSite=Strict")
        if self.path == "/admin/lunas":
            code = field("id")
            order = store.get(code) if len(code) == 16 and not code.startswith("_") else None
            if field("verified") != "yes" or not order:
                raise ValueError
            store.put({**order, "payment_status": "paid"})
            return self.go("/admin")
        if self.path == "/admin/harga":
            new = {k: int(form[k][0]) for k, *_ in MENU}
            if any(not 1 <= p <= 9999999 for p in new.values()):
                raise ValueError
            store.put({"id": "_harga", **new})
            return self.go("/admin")
        price, items = prices(), []
        for key, name, *_ in MENU:
            qty = int(field(key, "0"))
            if not 0 <= qty <= 20:
                raise ValueError
            if qty:
                if int(form["price_" + key][0]) != price[key]:
                    return self.reply(409, layout("Harga menu berubah", '<a href="/">Periksa harga terbaru sebelum memesan lagi</a>'))
                items.append({"n": name, "q": qty, "p": price[key]})
        note = field("note").strip()
        if not items or len(note) > 300:
            raise ValueError
        code = secrets.token_hex(8)
        now = datetime.now(timezone(timedelta(hours=7)))
        if store.too_many("dapur:pesan", 30, 60):
            return self.reply(429, "Terlalu banyak pesanan, tunggu sebentar.")
        store.put({"id": code, "ts": now.isoformat(), "time": now.strftime("%d/%m/%Y %H:%M"),
                   "items": items, "note": note, "payment_status": "pending"}, new=True)
        self.go("/pesanan/" + code)
