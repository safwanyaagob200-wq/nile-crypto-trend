import unittest, os, tempfile, subprocess, json
from bot import *
from bind import unwrap_bind_response


class TestBot(unittest.TestCase):
    def test_make_client_order_id(self):
        self.assertEqual(make_client_order_id("abcdef12", 123), "mf1.abcdef12.123")
        with self.assertRaises(ValueError):
            make_client_order_id("ABC", 1)
    def test_equity_halt(self):
        self.assertTrue(equity_halt(0))
        self.assertTrue(equity_halt(40000))
        self.assertFalse(equity_halt(60000))
    def test_parse_kraken(self):
        payload = {"result": {"XXBTZUSD": [[0, 1, 2, 3, "100.0", 5], [0, 1, 2, 3, "101.0", 5]], "last": 99}}
        self.assertEqual(parse_kraken_closes(payload), [100.0, 101.0])
        with self.assertRaises(ValueError):
            parse_kraken_closes({"error": ["E"], "result": {}})
    def test_unwrap_bind_response_nested(self):
        request_order = {"client_order_id": "mf1:abc", "symbol": "BTC-USD", "side": "buy"}
        payload = {
            "order": {"id": "ord_1", "status": "accepted", "symbol": "BTC-USD"},
            "receipt": {"signature": "sig123", "order_id": "ord_1"},
        }
        out = unwrap_bind_response(payload, request_order)
        self.assertEqual(out["order"], payload["order"])
        self.assertEqual(out["receipt"], payload["receipt"])
    def test_unwrap_bind_response_flat(self):
        request_order = {"client_order_id": "mf1:abc", "symbol": "BTC-USD", "side": "buy"}
        payload = {"signature": "sig123", "order_id": "ord_1"}
        out = unwrap_bind_response(payload, request_order)
        self.assertEqual(out["order"], request_order)
        self.assertEqual(out["receipt"], payload)
    def test_unwrap_bind_response_missing_order(self):
        request_order = {"client_order_id": "mf1:abc", "symbol": "BTC-USD", "side": "buy"}
        payload = {"receipt": {"signature": "sig123"}}
        out = unwrap_bind_response(payload, request_order)
        self.assertEqual(out["order"], request_order)
        self.assertEqual(out["receipt"], payload["receipt"])
    def test_main_copy(self):
        d = tempfile.mkdtemp(); out = tempfile.mkdtemp()
        with open(os.path.join(d, "PREDICTED.json"), "w") as f:
            f.write("{}")
        env = dict(os.environ); env["MAKEFUN_BOT_DIR"] = d; env["MAKEFUN_OUTPUT_DIR"] = out
        subprocess.run(["python3", "main.py"], env=env, cwd="/home/hatch/workspace/predicted-crypto2-entry/repo", check=True)
        self.assertTrue(os.path.exists(os.path.join(out, "PREDICTED.json")))


    def test_predicted_not_ignored(self):
        repo = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(repo, ".gitignore")) as f:
            lines = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith("#")]
        self.assertNotIn("PREDICTED.json", lines)
        r = subprocess.run(["git", "check-ignore", "PREDICTED.json"], cwd=repo, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        p = os.path.join(repo, "PREDICTED.json")
        if os.path.exists(p):
            with open(p) as f:
                data = json.load(f)
            for k in ("handle", "order", "receipt"):
                self.assertIn(k, data)
