"""墙钟证据册（正例分册）——到期支与取消支断言分册，禁合并成一条绿。

覆盖：武装同票、正例武装后再到期、取消同票清证据、取消后再武装新令号、
墙钟语义入库（禁倒计时毫秒）、摘要只读防手改、路由端到端。
"""

import json
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-alm-pos-")

from fastapi.testclient import TestClient

from app import seed
from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 闹钟定时投递 as 闹

墙钟 = "%Y-%m-%dT%H:%M:%SZ"


def 未来墙钟(秒: int = 3600) -> str:
    return (datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=秒)).strftime(墙钟)


class 正例(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def _登记(self, pid="300", 名="演示甲"):
        c = 连接()
        进程信号收尸.登记进程(c, pid, 名, "1")
        c.close()

    

    def test_武装同票落证据与待时廊令(self):
        self._登记()
        c = 连接()
        火 = 未来墙钟()
        r = 闹.武装(c, "300", 火)
        self.assertTrue(r["ok"])
        self.assertTrue(r["令号"].startswith("ALM-"))
        self.assertEqual(r["火时刻摘要"], 火[:6])
        证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone()
        self.assertIsNotNone(证)
        self.assertEqual(证["火时刻"], 火)
        廊 = c.execute("SELECT * FROM 信号廊 WHERE 令号=?", (r["令号"],)).fetchone()
        self.assertEqual(廊["状态"], "待时")
        self.assertEqual(廊["信号名"], "SIGALRM")
        c.close()

    def test_正例武装后再到期_投出且灯亮证清(self):
        self._登记()
        c = 连接()
        火 = 未来墙钟(0)
        闹.武装(c, "300", 火)
        到 = 闹.触发到期(c, "300")
        self.assertTrue(到["投递成败"])
        self.assertTrue(到["已投灯"])
        self.assertIsNone(c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone())
        核 = 闹.核证(c, "300")
        self.assertEqual(核["武装态"], "未武装")
        self.assertFalse(核["证据"])
        self.assertTrue(核["已投灯"])
        self.assertEqual(核["廊状态"], "已投递")
        c.close()

    def test_未到火时刻到期整拒_灯不亮(self):
        self._登记()
        c = 连接()
        闹.武装(c, "300", 未来墙钟(3600))
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.触发到期(c, "300")
        self.assertIn(闹.错码, str(ctx.exception))
        廊 = c.execute(
            "SELECT 状态 FROM 信号廊 WHERE 目标进程号='300' AND 令号 LIKE 'ALM-%'"
        ).fetchone()
        self.assertEqual(廊["状态"], "待时")
        self.assertFalse(闹.核证(c, "300")["已投灯"])
        c.close()

    

    def test_取消同票清证据_廊令置取消(self):
        self._登记()
        c = 连接()
        闹.武装(c, "300", 未来墙钟())
        令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='300'").fetchone()["令号"]
        r = 闹.取消(c, "300")
        self.assertTrue(r["ok"])
        self.assertIsNone(c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone())
        廊 = c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (令,)).fetchone()
        self.assertEqual(廊["状态"], "已取消")
        self.assertFalse(闹.核证(c, "300")["已投灯"])
        c.close()

    def test_取消后再武装发新令号_旧廊令不复活(self):
        self._登记()
        c = 连接()
        r1 = 闹.武装(c, "300", 未来墙钟())
        闹.取消(c, "300")
        time.sleep(1.1)  # 再武装见证时须严格新于旧见证时（秒级墙钟单调）
        r2 = 闹.武装(c, "300", 未来墙钟(7200))
        self.assertNotEqual(r1["令号"], r2["令号"])
        旧廊 = c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (r1["令号"],)).fetchone()
        self.assertEqual(旧廊["状态"], "已取消")
        c.close()

    def test_同进程只许一枚武装_重复武装拦(self):
        self._登记()
        c = 连接()
        闹.武装(c, "300", 未来墙钟())
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.武装(c, "300", 未来墙钟(10))
        self.assertIn(闹.错码, str(ctx.exception))
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 闹钟定时证 WHERE 进程号='300'").fetchone()["n"], 1)
        c.close()

    

    def test_火时刻绝对墙钟_拒相对倒计时与毫秒(self):
        self._登记()
        c = 连接()
        for 坏 in ("60", "in 60s", "2026-11-30T12:00:00.123Z", "2026-11-30 12:00:00", "12:00"):
            with self.subTest(坏=坏):
                with self.assertRaises(闹.闹钟异常):
                    闹.武装(c, "300", 坏)
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 闹钟定时证").fetchone()["n"], 0)
        c.close()

    def test_摘要只读_运营手改火时刻必拒(self):
        self._登记()
        c = 连接()
        闹.武装(c, "300", 未来墙钟(0))
        c.execute("UPDATE 闹钟定时证 SET 火时刻=? WHERE 进程号='300'", (未来墙钟(9999),))
        c.commit()
        with self.assertRaises(闹.闹钟异常):
            闹.触发到期(c, "300")
        with self.assertRaises(闹.闹钟异常):
            闹.取消(c, "300")
        with self.assertRaises(闹.闹钟异常):
            闹.改火时刻(c, "300", 未来墙钟(123))
        c.close()

    def test_改时不换令号_廊令同源(self):
        self._登记()
        c = 连接()
        r = 闹.武装(c, "300", 未来墙钟(3600))
        新火 = 未来墙钟(7200)
        r2 = 闹.改火时刻(c, "300", 新火)
        self.assertEqual(r["令号"], r2["令号"])
        证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone()
        self.assertEqual(证["火时刻"], 新火)
        廊 = c.execute("SELECT * FROM 信号廊 WHERE 令号=?", (r["令号"],)).fetchone()
        self.assertEqual(廊["状态"], "待时")
        self.assertEqual(廊["说明"], "闹钟改时")
        c.close()

    def test_正午傍晚两套火时刻交叉填证(self):
        self._登记("300", "正午甲")
        self._登记("301", "傍晚乙")
        c = 连接()
        正午 = "2027-11-30T12:00:00Z"
        傍晚 = "2027-11-30T18:30:00Z"
        闹.武装(c, "300", 正午)
        闹.武装(c, "301", 傍晚)
        self.assertEqual(闹.核证(c, "300")["火时刻摘要"], 正午[:6])
        self.assertEqual(闹.核证(c, "301")["火时刻摘要"], 傍晚[:6])
        c.close()

    

    def test_改时与到期同窗只许一笔成功(self):
        self._登记()
        c = 连接()
        闹.武装(c, "300", 未来墙钟(0))
        原火 = c.execute("SELECT 火时刻 FROM 闹钟定时证 WHERE 进程号='300'").fetchone()["火时刻"]
        c.close()
        果 = {}
        栅 = threading.Barrier(2)

        def 改():
            cc = 连接()
            栅.wait()
            try:
                果["改"] = 闹.改火时刻(cc, "300", 未来墙钟(5000))
            except Exception as e:  
                果["改"] = e
            finally:
                cc.close()

        def 到():
            cc = 连接()
            栅.wait()
            try:
                果["到"] = 闹.触发到期(cc, "300")
            except Exception as e:  
                果["到"] = e
            finally:
                cc.close()

        t1, t2 = threading.Thread(target=改), threading.Thread(target=到)
        t1.start(); t2.start(); t1.join(); t2.join()
        改ok = isinstance(果["改"], dict)
        到ok = isinstance(果["到"], dict)
        self.assertIs(改ok and 到ok, False, "同窗两笔皆成功即破失败闭")
        self.assertTrue(改ok or 到ok, "两笔皆败须至少一笔成功")
        cc = 连接()
        if 到ok:
            self.assertIsNone(cc.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone())
            廊 = cc.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (果["到"]["令号"],)).fetchone()
            self.assertEqual(廊["状态"], "已投递")
        else:
            
            证 = cc.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone()
            self.assertEqual(证["火时刻"], 果["改"]["火时刻"])
            廊 = cc.execute(
                "SELECT 状态 FROM 信号廊 WHERE 令号=?", (证["令号"],)
            ).fetchone()
            self.assertEqual(廊["状态"], "待时", "败方到期不得残留半截已投绿")
            self.assertIsInstance(果["到"], Exception)
        cc.close()

    

    def test_路由_武装核证到期回执同源(self):
        from app.main import app

        client = TestClient(app)
        client.post("/演示/复位")
        client.post("/进程树", json={"进程号": "400", "名": "路由甲", "父进程号": "1"})
        r = client.post("/闹钟/武装", json={"进程号": "400", "火时刻": 未来墙钟(0)})
        self.assertEqual(r.status_code, 200)
        武 = r.json()
        核 = client.get("/闹钟/核证", params={"进程号": "400"}).json()
        self.assertEqual(核["令号"], 武["令号"])
        self.assertEqual(核["火时刻摘要"], 武["火时刻摘要"])
        d = client.post("/闹钟/到期", json={"进程号": "400"})
        self.assertEqual(d.status_code, 200)
        self.assertTrue(d.json()["已投灯"])

    def test_演示闹钟甲_廊令与页摘要同源(self):
        from app.main import app

        client = TestClient(app)
        r = client.post("/演示/闹钟甲")
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertEqual(b["武装"]["令号"], b["到期"]["令号"])
        self.assertTrue(b["到期"]["已投灯"])
        self.assertTrue(b["核证"]["已投灯"])

    def test_墙钟证据册夹具可读且口径一致(self):
        p = Path(预置目录) / "墙钟证据册.json"
        册 = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(册["口径"], 闹.口径名)
        for ex in 册["例"]:
            self.assertRegex(ex["火时刻"] if "火时刻" in ex else ex["火时刻正午"], r"^\d{4}-.*Z$")

    def test_模块落地后从空桩除名_总览含闹钟武装(self):
        c = 连接()
        桩 = [r["名"] for r in c.execute("SELECT 名 FROM 空桩").fetchall()]
        self.assertNotIn("闹钟定时投递", 桩)
        ov = 进程信号收尸.总览(c)
        self.assertIn("闹钟武装", ov)
        c.close()


if __name__ == "__main__":
    unittest.main()
