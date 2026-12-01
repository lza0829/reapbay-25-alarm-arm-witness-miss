"""武装见证册 —— 同票武装见证臂；正例册与负例册分册断言，禁混装成一条绿。

正例走查键：武装（正午）→ 改时（傍晚）→ 再到期，廊令摘要等于傍晚，同票见证贯穿。
负例走查键：揭见证后再拨火，按武装见证缺口臂收口——不幽灵投、已投徽不残绿、旧廊令不复活。

全局铁律：
- 见证号前缀「钟证」，见证时绝对墙钟秒级、单调不可回拨；
- 火时刻摘要字段只收墙钟标准串，无毫秒/倒计时/世代列；
- 错码固定「武装见证空」，与「闹钟幽灵投」差异叠分叠；
- 取消/到期同票清见证，再武装见证时严格新于旧。
"""

import json
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-witness-")

from fastapi.testclient import TestClient

from app import seed
from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 闹钟定时投递 as 闹, 武装见证 as 证

墙钟 = "%Y-%m-%dT%H:%M:%SZ"
正午 = "2027-11-30T12:00:00Z"
傍晚 = "2027-11-30T18:30:00Z"


def 未来墙钟(秒: int = 3600) -> str:
    return (datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=秒)).strftime(墙钟)


class 正例册(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "300", "正午甲", "1")
        c.close()

    def test_武装成功同票落见证_进程号火时刻摘要见证时齐(self):
        c = 连接()
        r = 闹.武装(c, "300", 正午)
        self.assertTrue(r["见证有无"])
        self.assertTrue(r["见证号"].startswith(证.见证前缀))
        self.assertRegex(r["见证时"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        w = c.execute("SELECT * FROM 武装见证表 WHERE 进程号='300' AND 状态='在册'").fetchone()
        self.assertIsNotNone(w)
        self.assertEqual(w["令号"], r["令号"])  # 见证与证据行同票
        self.assertEqual(w["火时刻摘要"], 正午)  # 摘要锁死完整墙钟标准串
        self.assertEqual(w["见证号"], r["见证号"])
        c.close()

    def test_正向走查_武装正午改傍晚再到期_廊令摘要等于傍晚(self):
        c = 连接()
        武 = 闹.武装(c, "300", 正午)
        令 = 武["令号"]
        改 = 闹.改火时刻(c, "300", 傍晚)
        self.assertEqual(改["令号"], 令, "改时不换令号")
        self.assertTrue(改["见证有无"])
        w = c.execute("SELECT * FROM 武装见证表 WHERE 进程号='300' AND 状态='在册'").fetchone()
        self.assertEqual(w["令号"], 令)
        self.assertEqual(w["火时刻摘要"], 傍晚, "改时后见证摘要同步到傍晚墙钟串")
        self.assertEqual(w["见证号"], 武["见证号"], "改时不换见证，同票贯穿")
        到 = 闹.触发到期(c, "300", datetime(2027, 11, 30, 19, 0, 0, tzinfo=timezone.utc))
        self.assertTrue(到["投递成败"])
        self.assertTrue(到["已投灯"])
        self.assertEqual(到["令号"], 令)
        廊 = c.execute("SELECT * FROM 信号廊 WHERE 令号=?", (令,)).fetchone()
        self.assertEqual(廊["状态"], "已投递")
        self.assertIsNone(c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone())
        self.assertIsNone(
            c.execute("SELECT * FROM 武装见证表 WHERE 进程号='300' AND 状态='在册'").fetchone(),
            "到期同票清见证",
        )
        史 = c.execute("SELECT * FROM 武装见证表 WHERE 进程号='300' AND 状态='已清'").fetchone()
        self.assertIsNotNone(史, "清见证留史")
        核 = 闹.核证(c, "300")
        self.assertTrue(核["已投灯"])
        self.assertFalse(核["见证有无"])
        c.close()

    def test_改时后再到期核证叼住同票见证_无见证不得幽灵投(self):
        c = 连接()
        闹.武装(c, "300", 正午)
        闹.改火时刻(c, "300", 傍晚)
        闹.演示揭见证(c, "300")  # 改时之后揭见证（经同票事务入口）
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.触发到期(c, "300", datetime(2027, 11, 30, 19, 0, 0, tzinfo=timezone.utc))
        self.assertIn(证.错码, str(ctx.exception))
        核 = 闹.核证(c, "300")
        self.assertTrue(核["证据"], "证据行保留，维持已武装水位")
        self.assertFalse(核["见证有无"])
        self.assertFalse(核["已投灯"], "无见证不得幽灵投，已投徽不残绿")
        令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='300'").fetchone()["令号"]
        廊 = c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (令,)).fetchone()
        self.assertEqual(廊["状态"], "待时", "维持已武装绿，廊令不被投出")
        c.close()

    def test_取消同票清见证_再武装见证时严格新于旧(self):
        c = 连接()
        r1 = 闹.武装(c, "300", 未来墙钟(3600))
        旧见证时 = r1["见证时"]
        闹.取消(c, "300")
        self.assertFalse(闹.核证(c, "300")["见证有无"])
        time.sleep(1.1)
        r2 = 闹.武装(c, "300", 未来墙钟(7200))
        self.assertNotEqual(r1["见证号"], r2["见证号"])
        self.assertNotEqual(r1["令号"], r2["令号"])
        self.assertGreater(r2["见证时"], 旧见证时, "新见证时严格新于旧见证时")
        旧廊 = c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (r1["令号"],)).fetchone()
        self.assertEqual(旧廊["状态"], "已取消", "旧正午廊令号不复活")
        c.close()

    def test_核证摘要五件齐_无毫秒倒计时列(self):
        c = 连接()
        闹.武装(c, "300", 正午)
        核 = 闹.核证(c, "300")
        for 键 in ("进程号", "火时刻摘要", "见证有无", "已投灯", "核对"):
            self.assertIn(键, 核, f"核证摘要缺 {键}")
        self.assertEqual(核["进程号"], "300")
        self.assertTrue(核["见证有无"])
        self.assertFalse(核["已投灯"])
        self.assertTrue(核["核对"])
        禁 = [k for k in 核 if "毫秒" in k or "倒计时" in k]
        self.assertEqual(禁, [])
        cols = {r["name"] for r in c.execute("PRAGMA table_info(武装见证表)").fetchall()}
        self.assertEqual(cols, 证._固定列)
        self.assertEqual([x for x in cols if "毫秒" in x or "倒计时" in x or "世代" in x], [])
        c.close()

    def test_火时刻摘要拒毫秒与非墙钟串(self):
        c = 连接()
        for 坏 in ("2027-11-30T12:00:00.123Z", "2027-11-30 12:00:00", "3600000", "in 60s"):
            with self.subTest(坏=坏):
                with self.assertRaises(闹.闹钟异常):
                    闹.武装(c, "300", 坏)
        self.assertEqual(证.在册数(c), 0)
        c.close()

    def test_墙钟串时区固定UTC不可切(self):
        c = 连接()
        闹.武装(c, "300", 正午)
        w = c.execute("SELECT * FROM 武装见证表 WHERE 进程号='300'").fetchone()
        self.assertTrue(w["火时刻摘要"].endswith("Z"))
        self.assertTrue(w["见证时"].endswith("Z"))
        self.assertNotIn("+", w["火时刻摘要"])
        c.close()

    def test_半截见证拉起_整笔回滚退回武装成功前水位(self):
        c = 连接()
        令 = 闹._新令号()
        with self.assertRaises(Exception):
            with 闹.事务(c):
                c.execute(
                    "INSERT INTO 闹钟定时证(进程号,令号,火时刻,核对位,武装时) VALUES(?,?,?,?,?)",
                    ("300", 令, 正午, 闹._核对位("300", 令, 正午), 进程信号收尸.现在()),
                )
                证.落见证(c, "300", 令, 正午)
                c.execute("INSERT INTO 信号廊(不存在列) VALUES(1)")  # 同票内掐断
        self.assertIsNone(c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='300'").fetchone())
        self.assertIsNone(c.execute("SELECT * FROM 武装见证表 WHERE 进程号='300'").fetchone())
        核 = 闹.核证(c, "300")
        self.assertEqual(核["武装态"], "未武装")
        self.assertFalse(核["已投灯"])
        c.close()

    def test_邻进程见证贴甲_甲已投徽灭(self):
        c = 连接()
        进程信号收尸.登记进程(c, "304", "演示戊", "1")
        闹.武装(c, "300", 未来墙钟(0))
        令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='300'").fetchone()["令号"]
        c.execute("UPDATE 武装见证表 SET 进程号='304' WHERE 令号=?", (令,))
        c.commit()
        核甲 = 闹.核证(c, "300")
        self.assertTrue(核甲["证据"])
        self.assertFalse(核甲["见证有无"], "贴来的见证不算甲的")
        self.assertFalse(核甲["已投灯"])
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.触发到期(c, "300")
        self.assertIn(证.错码, str(ctx.exception))
        核戊 = 闹.核证(c, "304")
        self.assertFalse(核戊["已投灯"], "邻进程已投徽不亮")
        c.close()

    def test_甲乙互改火_被改火方已投徽停在武装前(self):
        c = 连接()
        进程信号收尸.登记进程(c, "302", "傍侧丙", "1")
        闹.武装(c, "300", 正午)
        闹.武装(c, "302", 傍晚)
        令甲 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='300'").fetchone()["令号"]
        令丙 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='302'").fetchone()["令号"]
        self.assertNotEqual(令甲, 令丙)
        # 邻进程见证按进程号隔离：拿丙的令号认甲的见证，必须以武装见证空收口
        with self.assertRaises(证.见证异常):
            证.认见证(c, "300", 令丙, 正午)
        with self.assertRaises(证.见证异常):
            证.认见证(c, "302", 令甲, 傍晚)
        # 两条同票见证各自在册、互不串
        self.assertEqual(
            c.execute(
                "SELECT COUNT(*) n FROM 武装见证表 WHERE 状态='在册'"
            ).fetchone()["n"],
            2,
        )
        self.assertFalse(闹.核证(c, "300")["已投灯"])
        self.assertFalse(闹.核证(c, "302")["已投灯"], "被改火方已投徽停在武装前")
        c.close()


class 负例册(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "301", "演示乙", "1")
        c.close()

    def _武装正午(self):
        c = 连接()
        闹.武装(c, "301", 正午)
        c.close()

    def test_揭见证后再拨火_不投灯灭旧廊令不复活(self):
        self._武装正午()
        c = 连接()
        令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='301'").fetchone()["令号"]
        闹.演示揭见证(c, "301")
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.触发到期(c, "301", datetime(2027, 11, 30, 19, 0, 0, tzinfo=timezone.utc))
        self.assertIn(证.错码, str(ctx.exception))
        廊 = c.execute("SELECT * FROM 信号廊 WHERE 令号=?", (令,)).fetchone()
        self.assertEqual(廊["状态"], "待时", "旧正午廊令号不复活、不投出")
        核 = 闹.核证(c, "301")
        self.assertTrue(核["证据"])
        self.assertFalse(核["见证有无"])
        self.assertFalse(核["已投灯"], "已投徽不残绿")
        c.close()

    def test_揭见证后改时同样整拒_维持已武装绿(self):
        self._武装正午()
        c = 连接()
        闹.演示揭见证(c, "301")
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.改火时刻(c, "301", 傍晚)
        self.assertIn(证.错码, str(ctx.exception))
        证行 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='301'").fetchone()
        self.assertEqual(证行["火时刻"], 正午, "败方回武装前水位，火时刻未改")
        self.assertFalse(闹.核证(c, "301")["已投灯"])
        c.close()

    def test_揭见证后取消整拒_证据与廊令不动(self):
        self._武装正午()
        c = 连接()
        令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='301'").fetchone()["令号"]
        闹.演示揭见证(c, "301")
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.取消(c, "301")
        self.assertIn(证.错码, str(ctx.exception))
        self.assertIsNotNone(c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='301'").fetchone())
        self.assertEqual(
            c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (令,)).fetchone()["状态"], "待时"
        )
        c.close()

    def test_见证缺口与幽灵到期缺口分叠_不收编(self):
        self._武装正午()
        c = 连接()
        闹.演示揭见证(c, "301")  # 武装见证缺口叠
        v = 进程信号收尸.校验收尸(c)
        self.assertFalse(v["valid"])
        self.assertTrue(v["武装见证差异"])
        self.assertEqual(
            [d["错码"] for d in v["武装见证差异"]], [证.错码] * len(v["武装见证差异"])
        )
        for d in v["武装见证差异"]:
            self.assertEqual(d["差异键"], 证.错码 + d["进程号"])
        self.assertEqual(v["闹钟幽灵投差异"], [], "两叠分写，见证缺口不混进幽灵投叠")
        c.close()

    def test_抽证归幽灵投叠_不混进见证叠(self):
        self._武装正午()
        c = 连接()
        闹.演示抽证(c, "301")  # 幽灵到期缺口叠
        v = 进程信号收尸.校验收尸(c)
        self.assertTrue(v["闹钟幽灵投差异"])
        self.assertEqual([d["错码"] for d in v["闹钟幽灵投差异"]], [闹.错码])
        self.assertEqual(v["武装见证差异"], [], "抽证不混进武装见证叠")
        c.close()

    def test_错码固定武装见证空(self):
        self._武装正午()
        c = 连接()
        闹.演示揭见证(c, "301")
        for 动作 in (
            lambda: 闹.触发到期(c, "301", datetime(2027, 11, 30, 19, 0, 0, tzinfo=timezone.utc)),
            lambda: 闹.改火时刻(c, "301", 傍晚),
            lambda: 闹.取消(c, "301"),
        ):
            with self.subTest():
                with self.assertRaises(闹.闹钟异常) as ctx:
                    动作()
                self.assertTrue(str(ctx.exception).startswith(证.错码))
        c.close()

    def test_见证时单调_手工回拨即拦(self):
        c = 连接()
        r = 闹.武装(c, "301", 未来墙钟(3600))
        闹.取消(c, "301")
        with self.assertRaises(证.见证异常):
            with 闹.事务(c):
                证.落见证(c, "301", 闹._新令号(), 未来墙钟(3600), "2000-01-01T00:00:00Z")
        c.close()

    def test_改时与到期对撞双线程_只许一笔成功且无半截绿(self):
        c = 连接()
        闹.武装(c, "301", 未来墙钟(0))
        原令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='301'").fetchone()["令号"]
        c.close()
        果 = {}
        栅 = threading.Barrier(2)

        def 改():
            cc = 连接()
            栅.wait()
            try:
                果["改"] = 闹.改火时刻(cc, "301", 未来墙钟(5000))
            except Exception as e:
                果["改"] = e
            finally:
                cc.close()

        def 到():
            cc = 连接()
            栅.wait()
            try:
                果["到"] = 闹.触发到期(cc, "301")
            except Exception as e:
                果["到"] = e
            finally:
                cc.close()

        t1, t2 = threading.Thread(target=改), threading.Thread(target=到)
        t1.start(); t2.start(); t1.join(); t2.join()
        改ok, 到ok = isinstance(果["改"], dict), isinstance(果["到"], dict)
        self.assertIs(改ok and 到ok, False, "对撞腰斩，双成即破失败闭")
        self.assertTrue(改ok or 到ok, "两笔皆败须至少一笔成功")
        败方 = 果["到"] if 改ok else 果["改"]
        self.assertIsInstance(败方, 闹.闹钟异常, "败方须带错码失败闭，不静默吞")
        self.assertTrue(str(败方).startswith((闹.错码, 证.错码)))
        cc = 连接()
        在册 = cc.execute("SELECT * FROM 武装见证表 WHERE 进程号='301' AND 状态='在册'").fetchall()
        if 到ok:
            self.assertEqual(果["到"]["令号"], 原令)
            self.assertEqual(len(在册), 0, "到期清见证，无残留在册")
            self.assertEqual(
                cc.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (原令,)).fetchone()["状态"],
                "已投递",
            )
        else:
            self.assertEqual(len(在册), 1, "改时成功则见证仍唯一在册，无重影")
            self.assertEqual(在册[0]["令号"], 原令)
            self.assertEqual(
                cc.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (原令,)).fetchone()["状态"],
                "待时",
                "败方到期无半截已投绿",
            )
        cc.close()

    def test_夹具两叠分册可读(self):
        for 名 in ("武装见证叠.json", "幽灵到期缺口叠.json", "bf25_正向夹具.json"):
            p = Path(预置目录) / 名
            self.assertTrue(p.exists(), f"缺夹具 {名}")
        证叠 = json.loads((Path(预置目录) / "武装见证叠.json").read_text(encoding="utf-8"))
        self.assertEqual(证叠["口径"], 证.口径名)
        self.assertEqual(证叠["错码"], 证.错码)
        幽叠 = json.loads((Path(预置目录) / "幽灵到期缺口叠.json").read_text(encoding="utf-8"))
        self.assertEqual(幽叠["错码"], 闹.错码)
        正 = json.loads((Path(预置目录) / "bf25_正向夹具.json").read_text(encoding="utf-8"))
        self.assertEqual(正["正午帧"]["火时刻"], 正午)
        self.assertEqual(正["傍晚帧"]["火时刻"], 傍晚)

    def test_路由_揭见证负例整拒灯灭_与抽证负例分臂(self):
        from app.main import app

        client = TestClient(app)
        r = client.post("/演示/揭见证负例")
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertIn(证.错码, b["收口"])
        self.assertIn(证.错码, b["改时收口"])
        self.assertFalse(b["核证"]["已投灯"])
        self.assertTrue(b["核证"]["证据"])
        self.assertFalse(b["核证"]["见证有无"])
        d = client.post("/闹钟/到期", json={"进程号": "301"})
        self.assertEqual(d.status_code, 409)
        self.assertIn(证.错码, d.text)
        现场 = client.get("/核证/武装见证").json()
        self.assertIn("缺口", 现场)
        self.assertTrue(现场["缺口"])

    def test_路由_武装见证巡检报真实现场(self):
        from app.main import app

        client = TestClient(app)
        client.post("/演示/复位")
        client.post("/进程树", json={"进程号": "401", "名": "巡检甲", "父进程号": "1"})
        client.post("/闹钟/武装", json={"进程号": "401", "火时刻": 未来墙钟(600)})
        r = client.post("/核证/武装见证/巡检", json={})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["enforce"])
        self.assertEqual(r.json()["现场"]["在册"][0]["进程号"], "401")
