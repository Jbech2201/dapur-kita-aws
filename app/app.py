"""Web pemesanan UMKM (contoh). Ganti NAMA, MENU, dan WA sesuai usaha."""
import html, secrets, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote
import boto3

NAMA = "Dapur Kita"
WA = ""  # nomor penjual, format 62812xxxx; kosong = pembeli memilih kontak sendiri
MENU = {"mie": ("Mie Aceh", 20000, "Mie kuning berbumbu rempah"),
        "nasi": ("Nasi Gurih", 15000, "Lengkap dengan telur dan sambal"),
        "sanger": ("Kopi Sanger", 12000, "Kopi susu khas Aceh"),
        "timphan": ("Timphan", 3000, "Kue pisang isi srikaya, per buah")}
table = boto3.resource("dynamodb", region_name="us-east-1").Table("umkm-orders")
WIB = timezone(timedelta(hours=7))

def zone():
    try:
        base = "http://169.254.169.254/latest/"
        req = urllib.request.Request(base + "api/token", method="PUT", headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"})
        head = {"X-aws-ec2-metadata-token": urllib.request.urlopen(req, timeout=2).read().decode()}
        req = urllib.request.Request(base + "meta-data/placement/availability-zone", headers=head)
        return urllib.request.urlopen(req, timeout=2).read().decode()
    except Exception:
        return "lokal"

AZ = zone()

def rp(value):
    return "Rp" + f"{int(value):,}".replace(",", ".")

CSS = """*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:#faf7f2;color:#2b2118;line-height:1.45}
header{background:#7a2e1d;color:#fff;padding:24px 16px;text-align:center}header h1{margin:0}header p{margin:4px 0 0}
main{max-width:640px;margin:auto;padding:16px}.card{background:#fff;border-radius:12px;padding:14px;margin-bottom:10px;box-shadow:0 1px 4px #0001}
.item{display:flex;justify-content:space-between;align-items:center;gap:12px}.item h3{margin:0;font-size:1.05rem}.item p{margin:2px 0;color:#6b5d50;font-size:.9rem}.item b{color:#7a2e1d}
input{width:72px;padding:10px;border:1px solid #c9bcae;border-radius:8px;font:inherit;text-align:center}
.btn{display:block;width:100%;border:0;border-radius:10px;padding:14px;font:inherit;font-weight:700;background:#7a2e1d;color:#fff;text-align:center;text-decoration:none;cursor:pointer}
.wa{background:#17693a}table{width:100%;border-collapse:collapse}td{padding:6px 0;border-bottom:1px solid #eee}td:last-child{text-align:right}
footer{text-align:center;color:#6b5d50;font-size:.85rem;padding:16px}"""

def layout(body):
    return (f'<!doctype html><html lang=id><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
            f'<title>{NAMA} - pesan makanan</title><style>{CSS}</style></head><body><header><h1>{NAMA}</h1><p>Pesan dulu, ambil tanpa antre</p></header>'
            f'<main>{body}</main><footer>Contoh UMKM untuk tugas kuliah, tanpa pembayaran online dan tanpa data pribadi.<br>Server: {AZ}</footer></body></html>')

def menu_page(message=""):
    rows = "".join(f'<div class="card item"><div><h3><label for="{k}">{n}</label></h3><p>{d}</p><b>{rp(p)}</b></div>'
                   f'<input id="{k}" type=number name="{k}" min=0 max=20 value=0 inputmode=numeric></div>' for k, (n, p, d) in MENU.items())
    note = f'<p class=card role=alert>{html.escape(message)}</p>' if message else ""
    return layout(f'<p>Isi jumlah yang mau dipesan, lalu tekan <b>Buat pesanan</b>.</p>{note}<form method=post action=/pesan>{rows}<button class=btn>Buat pesanan</button></form>')

def receipt(order):
    lines = [(MENU[k][0], int(q), MENU[k][1] * int(q)) for k, q in order["items"].items()]
    rows = "".join(f"<tr><td>{q} x {n}</td><td>{rp(s)}</td></tr>" for n, q, s in lines)
    text = f"Halo {NAMA}, saya pesan (kode {order['id']}):\n" + "".join(f"- {q} x {n}\n" for n, q, s in lines) + f"Total {rp(order['total'])}"
    return layout(f'<h2>Pesanan tercatat</h2><div class=card><p>Kode pesanan: <b>{order["id"]}</b><br>{order["time"]} WIB</p>'
                  f'<table>{rows}<tr><td><b>Total</b></td><td><b>{rp(order["total"])}</b></td></tr></table></div>'
                  f'<p><a class="btn wa" href="https://wa.me/{WA}?text={quote(text)}">Kirim lewat WhatsApp</a></p><p><a href="/">Kembali ke menu</a></p>')

class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def reply(self, code, body="", ctype="text/html; charset=utf-8", headers=()):
        data = body.encode()
        self.send_response(code)
        base = (("Content-Type", ctype), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "same-origin"),
                ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"))
        for key, value in base + tuple(headers):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, "ok", "text/plain")
        if self.path == "/":
            return self.reply(200, menu_page())
        if self.path.startswith("/pesanan/"):
            code = self.path[len("/pesanan/"):]
            if len(code) == 8 and code.isalnum():
                try:
                    order = table.get_item(Key={"id": code}, ConsistentRead=True).get("Item")
                except Exception as error:
                    self.log_error("read failed: %r", error)
                    return self.reply(503, menu_page("Sistem sedang sibuk, coba lagi."))
                if order:
                    return self.reply(200, receipt(order))
        self.reply(404, menu_page("Halaman tidak ditemukan."))

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and origin.split("://")[-1] != self.headers.get("Host"):
            return self.reply(403, menu_page("Permintaan ditolak."))
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.path != "/pesan" or not 0 < size <= 500:
                raise ValueError
            form = parse_qs(self.rfile.read(size).decode())
            items = {k: int(form[k][0]) for k in MENU if k in form and form[k][0] != "0"}
            if not items or any(not 1 <= q <= 20 for q in items.values()):
                raise ValueError
        except ValueError:
            return self.reply(400, menu_page("Pilih minimal satu menu, maksimal 20 per menu."))
        order = {"id": secrets.token_hex(4), "items": items, "total": sum(MENU[k][1] * q for k, q in items.items()),
                 "time": datetime.now(WIB).strftime("%d/%m/%Y %H:%M")}
        try:
            table.put_item(Item=order, ConditionExpression="attribute_not_exists(id)")
        except Exception as error:
            self.log_error("write failed: %r", error)
            return self.reply(503, menu_page("Pesanan belum tersimpan, coba lagi."))
        self.reply(303, headers=(("Location", f"/pesanan/{order['id']}"),))

if __name__ == "__main__":
    ThreadingHTTPServer(("", 80), Handler).serve_forever()
