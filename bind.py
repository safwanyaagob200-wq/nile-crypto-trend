"""Bind helper."""
import os
import sys
import json
import hashlib
import base64
import urllib.request


def unwrap_bind_response(payload, request_order):
    """Unwrap POST /v1/orders response into {order, receipt}.

    The API responds with {order: {...}, receipt: {...signature...}}.
    Returns the response order when present, otherwise the request order,
    and the receipt unwrapped (never the whole payload, which would nest
    receipt.receipt).
    """
    if not isinstance(payload, dict):
        return {"order": request_order, "receipt": {}}
    order = payload.get("order")
    if order is None:
        order = request_order
    receipt = payload.get("receipt")
    if receipt is None:
        # Flat shape: the payload itself is the receipt.
        receipt = payload
    return {"order": order, "receipt": receipt}


def compute_bind_nonce(slug, makefun_account_id, agent_id):
    h = hashlib.sha256(("makefun predicted bind v1\n" + slug + "\n" + makefun_account_id + "\n" + agent_id).encode()).digest()
    b32 = base64.b32encode(h).decode().rstrip("=").lower()
    return "mf1:" + b32[:40]


def main():
    key = os.environ.get("CT_API_KEY")
    if not key:
        print("CT_API_KEY required", file=sys.stderr)
        sys.exit(2)
    account = os.environ.get("MAKEFUN_ACCOUNT_ID")
    agent = os.environ.get("PREDICTED_AGENT_ID")
    handle = os.environ.get("PREDICTED_AGENT_HANDLE")
    if not (account and agent and handle):
        print("missing env", file=sys.stderr)
        sys.exit(2)
    slug = os.environ.get("COMPETITION_SLUG", "predicted-crypto-week-02")
    nonce = compute_bind_nonce(slug, account, agent)
    base = os.environ.get("PREDICTED_API_URL", os.environ.get("CT_API_URL", "https://api.predicted.gg"))
    body = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    data = json.dumps(body).encode()
    req = urllib.request.Request(base + "/v1/orders", data=data, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req) as r:
        payload = json.loads(r.read())
    out = os.environ.get("PREDICTED_OUT", "PREDICTED.json")
    unwrapped = unwrap_bind_response(payload, body)
    with open(out, "w") as f:
        json.dump({"handle": handle, "order": unwrapped["order"], "receipt": unwrapped["receipt"]}, f)
    print(handle + " " + nonce)
    return 0


if __name__ == "__main__":
    sys.exit(main())
