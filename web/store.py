"""Penyimpanan di Upstash Redis (REST API). Variabelnya diisi otomatis saat database dihubungkan di Vercel."""
import json, os, urllib.request

KEY = "dapur"


def env(*names):
    return next((os.environ[n] for n in names if os.environ.get(n)), "")


def run(*command):
    url = env("KV_REST_API_URL", "UPSTASH_REDIS_REST_URL")
    token = env("KV_REST_API_TOKEN", "UPSTASH_REDIS_REST_TOKEN")
    if not url or not token:
        raise RuntimeError("Database belum dihubungkan.")
    request = urllib.request.Request(url, data=json.dumps(command).encode(),
                                     headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)["result"]


def get(key):
    value = run("HGET", KEY, key)
    return json.loads(value) if value else None


def put(item, new=False):
    done = run("HSETNX" if new else "HSET", KEY, item["id"], json.dumps(item))
    if new and not done:
        raise RuntimeError("Kode pesanan bentrok, coba lagi.")


def orders():
    rows = [json.loads(v) for v in run("HVALS", KEY)]
    return sorted((r for r in rows if "payment_status" in r), key=lambda r: r["ts"], reverse=True)


def too_many(key, limit, seconds):
    count = run("INCR", key)
    if count == 1:
        run("EXPIRE", key, seconds)
    return count > limit
