"""Live runner for nile-crypto-trend (paper, cron-driven single cycle).

PREDICTED.json is committed at repo root; it contains only handle/order/signed
receipt and never secret keys."""
import os
import sys
import json
import time
import urllib.request
import urllib.error


def _env(name, default=None, required=False):
    v = os.environ.get(name, default)
    if required and not v:
        print(f"missing env {name}", file=sys.stderr)
        sys.exit(2)
    return v


def make_client_order_id(commit8, seq):
    coi = f"mf1.{commit8}.{seq}"
    if not (commit8 and len(commit8) == 8 and all(c in "0123456789abcdef" for c in commit8)):
        raise ValueError("bad commit8")
    return coi


def equity_halt(equity):
    return equity <= 0 or equity < 50000


def parse_kraken_closes(payload):
    if isinstance(payload, dict) and payload.get("error"):
        raise ValueError("kraken error: " + str(payload["error"]))
    result = payload.get("result", payload) if isinstance(payload, dict) else payload
    closes = []
    for k, v in result.items():
        if k == "last":
            continue
        for candle in v:
            closes.append(float(candle[4]))
    return closes


def fetch_kraken_closes(pair):
    url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60"
    req = urllib.request.Request(url, headers={"User-Agent": "nile-crypto-trend/1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.loads(r.read())
    return parse_kraken_closes(payload)


def fetch_account(base, key, dry):
    if dry:
        return 100000.0
    req = urllib.request.Request(base + "/v1/account", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req) as r:
        data = json.loads(r.read())
    for k in ("equity", "equity_usd"):
        if k in data:
            return float(data[k])
    if "account" in data:
        a = data["account"]
        for k in ("equity", "equity_usd"):
            if k in a:
                return float(a[k])
    raise ValueError("no equity in account response")


def fetch_positions(base, key, dry):
    if dry:
        return {}
    req = urllib.request.Request(base + "/v1/positions", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req) as r:
        data = json.loads(r.read())
    items = data.get("items", data if isinstance(data, list) else [])
    out = {}
    for it in items:
        out[it["symbol"]] = it.get("qty", it.get("quantity", 0))
    return out


def state_path():
    return os.environ.get("BOT_STATE", os.path.expanduser("~/.local/state/nile-crypto-trend/state.json"))


def load_state():
    p = state_path()
    if not os.path.exists(p):
        return {"peak_equity": 0, "last_run_ts": 0, "runs": 0}
    with open(p) as f:
        return json.load(f)


def save_state(st):
    p = state_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        json.dump(st, f)


def main():
    dry = os.environ.get("DRY_RUN") == "1"
    key = os.environ.get("CT_API_KEY")
    if not dry and not key:
        print("CT_API_KEY required", file=sys.stderr)
        sys.exit(2)
    commit8 = os.environ.get("RACE_COMMIT8")
    if not commit8 or len(commit8) != 8 or any(c not in "0123456789abcdef" for c in commit8):
        print("RACE_COMMIT8 required 8 hex lowercase", file=sys.stderr)
        sys.exit(2)
    base = os.environ.get("PREDICTED_API_URL", os.environ.get("CT_API_URL", "https://api.predicted.gg"))
    force = os.environ.get("FORCE") == "1"
    st = load_state()
    now = int(time.time())
    if not force and st.get("last_run_ts", 0) and now - st["last_run_ts"] < 7200:
        print("min interval 2h not elapsed", file=sys.stderr)
        sys.exit(0)
    # prices
    from strategy import SYMBOLS, KRAKEN_PAIR, portfolio_targets, plan_orders, format_qty
    closes_by = {}
    prices = {}
    for s in SYMBOLS:
        closes = fetch_kraken_closes(KRAKEN_PAIR[s])
        closes_by[s] = closes
        prices[s] = closes[-1] if closes else 0
    equity = fetch_account(base, key, dry)
    positions = fetch_positions(base, key, dry)
    peak = max(st.get("peak_equity", 0), equity)
    targets = portfolio_targets(equity, closes_by, peak)
    orders = plan_orders(equity, positions, prices, targets)
    if len(orders) > 3:
        orders = orders[:3]
    if dry:
        for o in orders:
            print(json.dumps(o))
        return 0
    if equity_halt(equity):
        print("equity halt", file=sys.stderr)
        sys.exit(2)
    seq_base = int(time.time()) * 10
    for i, o in enumerate(orders):
        seq = seq_base + i
        coi = make_client_order_id(commit8, seq)
        from strategy import is_crypto_symbol
        assert is_crypto_symbol(o["symbol"])
        body = {
            "client_order_id": coi,
            "symbol": o["symbol"],
            "asset_class": "crypto",
            "side": o["side"],
            "type": "market",
            "time_in_force": "gtc",
            "qty": format_qty(o["qty"], o["symbol"]),
        }
        data = json.dumps(body).encode()
        req = urllib.request.Request(base + "/v1/orders", data=data, headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req) as r:
                resp = json.loads(r.read())
            print(json.dumps({"symbol": o["symbol"], "side": o["side"], "qty": body["qty"],
                              "client_order_id": coi, "status": resp.get("status"),
                              "filled_qty": resp.get("filled_qty")}))
        except urllib.error.HTTPError as e:
            print(json.dumps({"symbol": o["symbol"], "side": o["side"], "qty": body["qty"],
                              "client_order_id": coi, "error": e.read().decode()[:500]}))
            continue
    # update state (live only)
    st["peak_equity"] = peak
    st["last_run_ts"] = now
    st["runs"] = st.get("runs", 0) + 1
    save_state(st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
