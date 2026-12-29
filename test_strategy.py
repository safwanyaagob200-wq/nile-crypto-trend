import unittest, math
from strategy import *


class TestStrategy(unittest.TestCase):
    def test_ema(self):
        self.assertAlmostEqual(ema([1,2,3,4], 3)[-1], 3.125, places=6)
    def test_trend_long(self):
        closes = [100 + i*0.5 for i in range(60)]
        d, s = trend_signal(closes)
        self.assertEqual(d, 1)
        self.assertGreater(s, 0)
    def test_trend_short(self):
        closes = [100 - i*0.5 for i in range(60)]
        d, s = trend_signal(closes)
        self.assertEqual(d, -1)
    def test_deadband(self):
        closes = [100.0]*60
        self.assertEqual(trend_signal(closes), (0, 0.0))
    def test_short_history(self):
        self.assertEqual(trend_signal([1,2,3]), (0,0.0))
    def test_vol_scaling(self):
        cs = [100 + (i%5) for i in range(60)]
        f = symbol_target_frac(cs)
        self.assertTrue(-0.20 <= f <= 0.20)
    def test_per_symbol_cap(self):
        closes = [100 + i*2 for i in range(60)]
        f = symbol_target_frac(closes)
        self.assertLessEqual(abs(f), 0.20)
    def test_gross_cap(self):
        cb = {s: [100+i for i in range(60)] for s in SYMBOLS}
        t = portfolio_targets(100000, cb, 100000)
        self.assertLessEqual(sum(abs(v) for v in t.values()), 60000.01)
    def test_drawdown(self):
        self.assertEqual(drawdown_factor(100,100),1.0)
        self.assertEqual(drawdown_factor(95,100),0.5)
        self.assertEqual(drawdown_factor(90,100),0.0)
        self.assertEqual(drawdown_factor(50,0),1.0)
    def test_plan_band(self):
        targets={s:0.0 for s in SYMBOLS}
        prices={s:100.0 for s in SYMBOLS}
        positions={s:0 for s in SYMBOLS}
        self.assertEqual(plan_orders(100000, positions, prices, targets), [])
    def test_plan_step_clamp(self):
        targets={"BTC-PERP.HYPERLIQUID":50000.0,"ETH-PERP.HYPERLIQUID":0.0,"SOL-PERP.HYPERLIQUID":0.0}
        prices={"BTC-PERP.HYPERLIQUID":100.0,"ETH-PERP.HYPERLIQUID":100.0,"SOL-PERP.HYPERLIQUID":100.0}
        orders=plan_orders(100000,{s:0 for s in SYMBOLS},prices,targets)
        self.assertTrue(all(o["notional_usd"]<=5000.01 for o in orders))
    def test_sell_reduce_long(self):
        targets={"BTC-PERP.HYPERLIQUID":0.0,"ETH-PERP.HYPERLIQUID":0.0,"SOL-PERP.HYPERLIQUID":0.0}
        prices={"BTC-PERP.HYPERLIQUID":100.0,"ETH-PERP.HYPERLIQUID":100.0,"SOL-PERP.HYPERLIQUID":100.0}
        positions={"BTC-PERP.HYPERLIQUID":10.0,"ETH-PERP.HYPERLIQUID":0.0,"SOL-PERP.HYPERLIQUID":0.0}
        orders=plan_orders(100000,positions,prices,targets)
        self.assertTrue(any(o["side"]=="sell" for o in orders))
    def test_cover_short(self):
        targets={"BTC-PERP.HYPERLIQUID":0.0,"ETH-PERP.HYPERLIQUID":0.0,"SOL-PERP.HYPERLIQUID":0.0}
        prices={"BTC-PERP.HYPERLIQUID":100.0,"ETH-PERP.HYPERLIQUID":100.0,"SOL-PERP.HYPERLIQUID":100.0}
        positions={"BTC-PERP.HYPERLIQUID":-10.0,"ETH-PERP.HYPERLIQUID":0.0,"SOL-PERP.HYPERLIQUID":0.0}
        orders=plan_orders(100000,positions,prices,targets)
        self.assertTrue(any(o["side"]=="buy" for o in orders))
    def test_unknown_symbol_rejected(self):
        with self.assertRaises(ValueError):
            format_qty(1.0,"FOO")
    def test_format_qty(self):
        self.assertEqual(format_qty(1.999999,"BTC-PERP.HYPERLIQUID"),"1.99999")
        self.assertEqual(format_qty(1.999,"SOL-PERP.HYPERLIQUID"),"1.99")
    def test_format_notional(self):
        self.assertEqual(format_notional(12.3),"12.30")
    def test_bind_nonce(self):
        from bind import compute_bind_nonce
        n=compute_bind_nonce("s","a","b")
        import re
        self.assertRegex(n,r"^mf1:[a-z2-7]{40}$")
        self.assertEqual(n,compute_bind_nonce("s","a","b"))
    def test_targets_are_flat(self):
        self.assertTrue(targets_are_flat({"a":0.0}))
        self.assertFalse(targets_are_flat({"a":5.0}))
    def test_dust_skip(self):
        targets={"BTC-PERP.HYPERLIQUID":0.005,"ETH-PERP.HYPERLIQUID":0.0,"SOL-PERP.HYPERLIQUID":0.0}
        prices={"BTC-PERP.HYPERLIQUID":1000000.0,"ETH-PERP.HYPERLIQUID":100.0,"SOL-PERP.HYPERLIQUID":100.0}
        orders=plan_orders(100000,{s:0 for s in SYMBOLS},prices,targets,step_frac=0.05,band_usd=0.001)
        self.assertFalse(any(o["symbol"]=="BTC-PERP.HYPERLIQUID" for o in orders))


class TestBot(unittest.TestCase):
    def test_make_client_order_id(self):
        from bot import make_client_order_id
        self.assertEqual(make_client_order_id("abcdef12",123),"mf1.abcdef12.123")
        with self.assertRaises(ValueError):
            make_client_order_id("ABC",1)
    def test_equity_halt(self):
        from bot import equity_halt
        self.assertTrue(equity_halt(0))
        self.assertTrue(equity_halt(40000))
        self.assertFalse(equity_halt(60000))
    def test_parse_kraken(self):
        from bot import parse_kraken_closes
        payload={"result":{"XXBTZUSD":[[0,1,2,3,"100.0",5],[0,1,2,3,"101.0",5]],"last":99}}
        self.assertEqual(parse_kraken_closes(payload),[100.0,101.0])
        with self.assertRaises(ValueError):
            parse_kraken_closes({"error":["E"],"result":{}})
    def test_main_copy(self):
        import tempfile, os, subprocess
        d=tempfile.mkdtemp(); out=tempfile.mkdtemp()
        with open(os.path.join(d,"PREDICTED.json"),"w") as f: f.write("{}")
        env=dict(os.environ); env["MAKEFUN_BOT_DIR"]=d; env["MAKEFUN_OUTPUT_DIR"]=out
        subprocess.run(["python3","main.py"],env=env,cwd="/home/hatch/workspace/predicted-crypto2-entry/repo",check=True)
        self.assertTrue(os.path.exists(os.path.join(out,"PREDICTED.json")))


if __name__=="__main__":
    unittest.main()
