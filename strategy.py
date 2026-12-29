"""Strategy for nile-crypto-trend: steady concentrated trend exposure.

Bind receipt shape lesson: POST /v1/orders responds with
{order: {...}, receipt: {...signature...}}. When writing PREDICTED.json the
receipt field must be the unwrapped response receipt, never the whole
response payload (which nests receipt.receipt). Use unwrap_bind_response.
"""
import math

SYMBOLS = ("BTC-PERP.HYPERLIQUID", "ETH-PERP.HYPERLIQUID", "SOL-PERP.HYPERLIQUID")
KRAKEN_PAIR = {
    "BTC-PERP.HYPERLIQUID": "XBTUSD",
    "ETH-PERP.HYPERLIQUID": "ETHUSD",
    "SOL-PERP.HYPERLIQUID": "SOLUSD",
}
QTY_DECIMALS = {"BTC-PERP.HYPERLIQUID": 5, "ETH-PERP.HYPERLIQUID": 4, "SOL-PERP.HYPERLIQUID": 2}


def is_crypto_symbol(symbol):
    return symbol in SYMBOLS


def ema(values, span):
    if span <= 0:
        raise ValueError("span must be positive")
    vals = list(values)
    if not vals:
        raise ValueError("values must not be empty")
    alpha = 2.0 / (span + 1)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(alpha * v + (1 - alpha) * out[-1])
    return out


def daily_volatility(closes):
    cs = list(closes)
    if len(cs) < 3:
        return 0.0
    rets = []
    for i in range(1, len(cs)):
        if cs[i - 1] <= 0 or cs[i] <= 0:
            raise ValueError("closes must be positive")
        rets.append(math.log(cs[i] / cs[i - 1]))
    if len(rets) < 2:
        return 0.0
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return math.sqrt(var) * math.sqrt(24)


def trend_signal(closes):
    cs = list(closes)
    if len(cs) < 48:
        return (0, 0.0)
    fast = ema(cs, 12)[-1]
    slow = ema(cs, 48)[-1]
    if slow == 0:
        return (0, 0.0)
    diff = (fast - slow) / slow
    if abs(diff) < 0.0008:
        return (0, 0.0)
    direction = 1 if diff > 0 else -1
    strength = min(1.0, max(0.35, abs(diff) / 0.004))
    return (direction, strength)


def symbol_target_frac(closes):
    direction, strength = trend_signal(closes)
    vol = daily_volatility(closes)
    if vol == 0:
        vol_scale = 1.0
    else:
        vol_scale = min(1.0, max(0.35, 0.03 / vol))
    frac = direction * 0.20 * strength * vol_scale
    return max(-0.20, min(0.20, frac))


def drawdown_factor(equity, peak):
    if peak <= 0:
        return 1.0
    if equity >= 0.97 * peak:
        return 1.0
    if equity >= 0.94 * peak:
        return 0.5
    return 0.0


def portfolio_targets(equity, closes_by_symbol, peak):
    dd = drawdown_factor(equity, peak)
    targets = {}
    for s in SYMBOLS:
        closes = closes_by_symbol.get(s, [])
        frac = symbol_target_frac(closes)
        targets[s] = frac * equity * dd
    gross = sum(abs(v) for v in targets.values())
    cap = 0.60 * equity
    if gross > cap and gross > 0:
        scale = cap / gross
        for s in targets:
            targets[s] *= scale
    return targets


def plan_orders(equity, positions_qty, prices, targets, step_frac=0.05, band_usd=750.0):
    out = []
    for s in SYMBOLS:
        price = prices.get(s)
        if price is None or price <= 0:
            continue
        target = targets.get(s, 0.0)
        qty = positions_qty.get(s, 0)
        current_value = qty * price
        delta = target - current_value
        if abs(delta) < band_usd:
            continue
        step = min(step_frac * equity, max(-step_frac * equity, delta))
        if abs(step) < band_usd and not (step_frac * equity >= band_usd):
            continue
        if abs(step) < band_usd:
            continue
        side = "buy" if step > 0 else "sell"
        oqty = abs(step) / price
        if format_qty(oqty, s) == "0":
            continue
        out.append({"symbol": s, "side": side, "qty": oqty, "notional_usd": abs(step)})
    return out


def format_qty(qty, symbol):
    if symbol not in QTY_DECIMALS:
        raise ValueError("unknown symbol")
    d = QTY_DECIMALS[symbol]
    factor = 10 ** d
    # floor toward zero
    import math as _m
    scaled = int(_m.trunc(qty * factor)) if qty >= 0 else -int(_m.trunc(abs(qty) * factor))
    val = scaled / factor
    s = f"{val:.{d}f}".rstrip("0").rstrip(".")
    if s in ("", "-0", "0"):
        return "0"
    return s


def format_notional(usd):
    return f"{usd:.2f}"


def targets_are_flat(targets):
    return all(abs(v) < 1e-9 for v in targets.values())
