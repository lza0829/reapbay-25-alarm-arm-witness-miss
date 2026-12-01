"""武装世代册（负例分册）——按选定的墙钟证据行臂收口；只盯已投灯与投递成败两列。

覆盖：抽证后再触发（到期整拒、灯灭）、半截武装退回未武装水位、
邻进程证据禁串、收尸验差异键、错码固定、schema 无世代列/第二证据表、
演示抽证负例路由。
"""

import json
import os
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-alm-neg-")

from fastapi.testclient import TestClient

from app import seed
from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 闹钟定时投递 as 闹

墙钟 = "%Y-%m-%dT%H:%M:%SZ"
未来 = lambda 秒=3600: (
    datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=秒)
).strftime(墙钟)


class 负例(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def _登记(self, pid="301", 名="演示乙"):
        c = 连接()
        进程信号收尸.登记进程(c, pid, 名, "1")
        c.close()

    

    def test_抽证后再触发_不投且灯灭(self):
        self._登记()
        c = 连接()
        闹.武装(c, "301", 未来(0))
        闹.演示抽证(c, "301")
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.触发到期(c, "301")
        self.assertIn(闹.错码, str(ctx.exception))
        廊 = c.execute(
            "SELECT 状态 FROM 信号廊 WHERE 目标进程号='301' AND 令号 LIKE 'ALM-%'"
        ).fetchone()
        
        self.assertEqual(廊["状态"], "待时")
        
        self.assertFalse(闹.核证(c, "301")["已投灯"])
        c.close()

    def test_抽证后改时同样整拒(self):
        self._登记()
        c = 连接()
        闹.武装(c, "301", 未来(0))
        闹.演示抽证(c, "301")
        with self.assertRaises(闹.闹钟异常):
            闹.改火时刻(c, "301", 未来(100))
        c.close()

    def test_无证宣称取消即幽灵投(self):
        self._登记()
        c = 连接()
        with self.assertRaises(闹.闹钟异常) as ctx:
            闹.取消(c, "301")
        self.assertIn(闹.错码, str(ctx.exception))
        c.close()

    

    def test_半截武装回滚_禁假已武装(self):
        self._登记()
        c = 连接()
        火 = 未来()
        c.execute("BEGIN IMMEDIATE")
        c.execute(
            "INSERT INTO 闹钟定时证(进程号,令号,火时刻,核对位,武装时) VALUES(?,?,?,?,?)",
            ("301", "ALM-half0001", 火, 闹._核对位("301", "ALM-half0001", 火), 进程信号收尸.现在()),
        )
        
        c.execute("ROLLBACK")
        c.close()
        cc = 连接()
        self.assertIsNone(cc.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='301'").fetchone())
        核 = 闹.核证(cc, "301")
        self.assertEqual(核["武装态"], "未武装")
        self.assertFalse(核["证据"])
        self.assertFalse(核["已投灯"])
        cc.close()

    def test_廊令插入失败整笔回滚(self):
        self._登记()
        c = 连接()
        火 = 未来()
        令 = 闹._新令号()
        with self.assertRaises(sqlite3.Error):
            with 闹.事务(c):
                c.execute(
                    "INSERT INTO 闹钟定时证(进程号,令号,火时刻,核对位,武装时) VALUES(?,?,?,?,?)",
                    ("301", 令, 火, 闹._核对位("301", 令, 火), 进程信号收尸.现在()),
                )
                c.execute("INSERT INTO 信号廊(不存在列) VALUES(1)")
        self.assertIsNone(c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号='301'").fetchone())
        c.close()

    

    def test_邻进程乙证据贴来_本进程徽章灭(self):
        self._登记("301", "演示乙")
        self._登记("304", "演示戊")
        c = 连接()
        闹.武装(c, "301", 未来(0))
        令 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号='301'").fetchone()["令号"]
        
        c.execute("UPDATE 信号廊 SET 目标进程号='304' WHERE 令号=?", (令,))
        c.commit()
        核戊 = 闹.核证(c, "304")
        self.assertEqual(核戊["武装态"], "未武装")
        self.assertFalse(核戊["证据"])
        self.assertFalse(核戊["已投灯"])
        with self.assertRaises(闹.闹钟异常):
            闹.触发到期(c, "304")
        
        self.assertTrue(闹.核证(c, "301")["证据"])
        c.close()

    

    def test_收尸验差异键固定错码加火时刻前六位(self):
        self._登记()
        c = 连接()
        火 = "2027-11-30T12:00:00Z"
        闹.武装(c, "301", 火)
        闹.演示抽证(c, "301")
        v = 进程信号收尸.校验收尸(c)
        self.assertFalse(v["valid"])
        差异 = v["闹钟幽灵投差异"]
        self.assertTrue(差异)
        for d in 差异:
            self.assertEqual(d["错码"], 闹.错码)
            self.assertTrue(d["差异键"].startswith(闹.错码))
            self.assertEqual(d["差异键"], 闹.错码 + d["火时刻前六位"])
        c.close()

    def test_证据在廊令缺_差异收口(self):
        self._登记()
        c = 连接()
        火 = 未来()
        r = 闹.武装(c, "301", 火)
        c.execute("DELETE FROM 信号廊 WHERE 令号=?", (r["令号"],))
        c.commit()
        差异 = 闹.幽灵扫描(c)
        self.assertTrue(any(d["情形"] == "证据在但待时廊令缺失" for d in 差异))
        with self.assertRaises(闹.闹钟异常):
            闹.触发到期(c, "301")
        self.assertFalse(闹.核证(c, "301")["已投灯"])
        c.close()

    

    def test_闹钟湾指纹_无世代列无毫秒无双表(self):
        c = 连接()
        cols = {r["name"] for r in c.execute("PRAGMA table_info(闹钟定时证)").fetchall()}
        self.assertEqual(cols, {"进程号", "令号", "火时刻", "核对位", "武装时"})
        禁 = [x for x in cols if "世代" in x or "毫秒" in x or "倒计时" in x or "相对" in x]
        self.assertEqual(禁, [])
        tables = {r["name"] for r in c.execute("SELECT name FROM sqlite_master WHERE type='表' OR type='table'").fetchall()}
        证据表 = [t for t in tables if "闹钟" in t and ("证" in t or "世代" in t)]
        self.assertEqual(证据表, ["闹钟定时证"], "证据落点互斥，只许一条")
        c.close()

    def test_旧廊令号复活即错(self):
        self._登记()
        c = 连接()
        r1 = 闹.武装(c, "301", 未来(0))
        闹.取消(c, "301")
        time.sleep(1.1)  # 再武装见证时严格新于旧
        r2 = 闹.武装(c, "301", 未来(0))
        
        cur = c.execute("UPDATE 信号廊 SET 状态='待时' WHERE 令号=?", (r1["令号"],))
        c.commit()
        self.assertEqual(cur.rowcount, 1)
        差异 = 闹.幽灵扫描(c)
        self.assertTrue(any(d["令号"] == r1["令号"] for d in 差异))
        
        闹.触发到期(c, "301")
        旧廊 = c.execute("SELECT 状态 FROM 信号廊 WHERE 令号=?", (r1["令号"],)).fetchone()
        self.assertNotEqual(旧廊["状态"], "已投递")
        self.assertNotEqual(r1["令号"], r2["令号"])
        c.close()

    

    def test_演示抽证负例路由_整拒灯灭(self):
        from app.main import app

        client = TestClient(app)
        r = client.post("/演示/抽证负例")
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertIn(闹.错码, b["收口"])
        self.assertFalse(b["核证"]["已投灯"])
        self.assertFalse(b["核证"]["证据"])
        d = client.post("/闹钟/到期", json={"进程号": "301"})
        self.assertEqual(d.status_code, 409)
        self.assertIn(闹.错码, d.text)

    def test_武装世代册夹具断言列只盯两列(self):
        p = Path(预置目录) / "武装世代册.json"
        册 = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(册["断言列"], ["投递成败", "已投灯"])
        self.assertIn("世代", 册["禁止断言列"])
        for ex in 册["例"]:
            if "预期投递成败" in ex:
                self.assertIn(ex["预期投递成败"], (True, False))
            if "预期已投灯" in ex:
                self.assertIn(ex["预期已投灯"], (True, False))


if __name__ == "__main__":
    unittest.main()
