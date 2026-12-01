"""闹钟定时投递 —— 口径：墙钟证据行臂（全局唯一证据落点，禁止与武装世代列双写）。

拍板：定时证据只落一条可核的墙钟火时刻证据行（表 ``闹钟定时证``），
全库不存在第二张证据表、不存在世代列、不存在倒计时/毫秒字段。

不变量（同票成败，事务边界内逐条保证）：
1. 武装同票：插墙钟证据行 + 信号廊插「待时」廊令；任一失败整笔回滚，退回未武装水位。
2. 到期同票：凭证据行核回火时刻与核对位，廊令置「已投递」并删证据行；
   无证据行、核对位不符、廊令缺失 → 抛错码「闹钟幽灵投」整拒，已投灯不得假亮。
3. 取消同票：删证据行 + 廊令置「已取消」；无证宣称取消即幽灵投。
4. 改火时刻与到期经 BEGIN IMMEDIATE 串行，同窗只许一笔成功，败方回武装前水位。
5. 火时刻只收绝对墙钟（UTC 秒级 ``...Z``）；相对倒计时、毫秒、非 Z 串一律拒入库。
6. 证据行以进程号为主键：同一进程只许一枚武装，重复武装且旧证未清须拦。
7. 邻进程证据按进程号隔离，核证口只回本进程武装态，禁串。
8. 取消后再武装必发新令号；旧廊令号保持「已取消」，永不复活。

错误码固定为「闹钟幽灵投」；收尸验差异键 = 闹钟幽灵投 + 火时刻前六位。
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from app.modules.进程信号收尸 import 收尸异常, 事务, 现在
from app.modules import 武装见证 as 见证

__all__ = [
    "口径名",
    "错码",
    "初始化",
    "复位",
    "武装",
    "改火时刻",
    "取消",
    "触发到期",
    "到期扫描",
    "核证",
    "列武装",
    "幽灵扫描",
    "演示抽证",
    "演示揭见证",
]

口径名 = "墙钟证据行臂"
错码 = "闹钟幽灵投"
令前缀 = "ALM-"
墙钟格式 = "%Y-%m-%dT%H:%M:%SZ"
_墙钟正则 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_固定列 = {"进程号", "令号", "火时刻", "核对位", "武装时"}


class 闹钟异常(收尸异常):
    """闹钟模块所有失败闭拒绝，消息以错码「闹钟幽灵投」打头。"""


def _幽灵(细目: str) -> 闹钟异常:
    return 闹钟异常(f"{错码}：{细目}")


def _转见证错(e: 见证.见证异常) -> 闹钟异常:
    """见证缺口错码「武装见证空」原样透传，不被闹钟幽灵投收编。"""
    return 闹钟异常(str(e))


def 初始化(c: sqlite3.Connection) -> None:

    c.execute(
        "CREATE TABLE IF NOT EXISTS 闹钟定时证 ("
        "进程号 TEXT PRIMARY KEY, "
        "令号 TEXT NOT NULL UNIQUE, "
        "火时刻 TEXT NOT NULL, "
        "核对位 TEXT NOT NULL, "
        "武装时 TEXT NOT NULL)"
    )
    见证.初始化(c)
    c.execute("DELETE FROM 空桩 WHERE 名='闹钟定时投递'")


def 复位(c: sqlite3.Connection) -> None:
    c.execute("DELETE FROM 闹钟定时证")
    见证.复位(c)


def _解析墙钟(s: object) -> datetime:
    if not isinstance(s, str) or not _墙钟正则.fullmatch(s):
        raise _幽灵("火时刻须为绝对墙钟 YYYY-MM-DDTHH:MM:SSZ，禁相对倒计时与毫秒字段")
    try:
        return datetime.strptime(s, 墙钟格式).replace(tzinfo=timezone.utc)
    except ValueError as e:
        raise _幽灵("火时刻不是合法墙钟") from e


def _核对位(进程号: str, 令号: str, 火时刻: str) -> str:
    return hashlib.sha256(f"{进程号}|{令号}|{火时刻}".encode("utf-8")).hexdigest()


def _新令号() -> str:
    return 令前缀 + uuid.uuid4().hex[:10]


def _查进程(c: sqlite3.Connection, 进程号: str) -> sqlite3.Row:
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise _幽灵(f"目标进程 {进程号} 不在树")
    if p["态"] in ("僵尸", "已收"):
        raise _幽灵(f"目标态={p['态']} 拒武装")
    return p


def 武装(c: sqlite3.Connection, 进程号: str, 火时刻: str) -> dict:
    """同票落证据行、待时廊令与武装见证；半截失败整笔回滚，退回未武装水位。"""
    dt = _解析墙钟(火时刻)
    ts = 现在()
    if dt < datetime.now(timezone.utc).replace(microsecond=0):
        raise _幽灵("火时刻已过，拒武装（只收当前或未来绝对墙钟）")
    _查进程(c, 进程号)
    旧 = c.execute("SELECT 令号 FROM 闹钟定时证 WHERE 进程号=?", (进程号,)).fetchone()
    if 旧 is not None:
        raise _幽灵(f"进程 {进程号} 已武装（令号 {旧['令号']}），旧证未清须先取消")
    令号 = _新令号()
    位 = _核对位(进程号, 令号, 火时刻)
    try:
        with 事务(c):
            c.execute(
                "INSERT INTO 闹钟定时证(进程号,令号,火时刻,核对位,武装时) VALUES(?,?,?,?,?)",
                (进程号, 令号, 火时刻, 位, ts),
            )
            c.execute(
                "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) "
                "VALUES(?,?, 'SIGALRM', '待时', ?, '闹钟待时')",
                (令号, 进程号, ts),
            )
            try:
                证 = 见证.落见证(c, 进程号, 令号, 火时刻, ts)
            except 见证.见证异常 as e:
                raise _转见证错(e) from e
    except sqlite3.IntegrityError as e:

        raise _幽灵("武装冲突，重复武装须先取消") from e
    return {
        "ok": True,
        "进程号": 进程号,
        "令号": 令号,
        "火时刻": 火时刻,
        "火时刻摘要": 火时刻[:6],
        "核对位": 位,
        "武装态": "已武装",
        "已投灯": False,
        "见证有无": True,
        "见证号": 证["见证号"],
        "见证时": 证["见证时"],
    }


def 改火时刻(c: sqlite3.Connection, 进程号: str, 新火时刻: str) -> dict:
    """改火时刻不抬世代、不换令号；先读同票武装见证，无证/不同票整拒，败方回武装前水位。"""
    dt = _解析墙钟(新火时刻)
    if dt < datetime.now(timezone.utc).replace(microsecond=0):
        raise _幽灵("新火时刻已过，拒改时")
    with 事务(c):
        证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号=?", (进程号,)).fetchone()
        if 证 is None:
            raise _幽灵("无墙钟证据行，改时整拒")
        if 证["核对位"] != _核对位(证["进程号"], 证["令号"], 证["火时刻"]):
            raise _幽灵("证据核对位不符（疑似手改），改时整拒")
        try:
            见 = 见证.认见证(c, 进程号, 证["令号"], 证["火时刻"])
        except 见证.见证异常 as e:
            raise _转见证错(e) from e
        新位 = _核对位(进程号, 证["令号"], 新火时刻)
        cur = c.execute(
            "UPDATE 闹钟定时证 SET 火时刻=?, 核对位=? WHERE 进程号=?",
            (新火时刻, 新位, 进程号),
        )
        if cur.rowcount != 1:
            raise _幽灵("改时未落行，整拒")
        cur = c.execute(
            "UPDATE 信号廊 SET 说明='闹钟改时' WHERE 令号=? AND 状态='待时'",
            (证["令号"],),
        )
        if cur.rowcount != 1:
            raise _幽灵("待时廊令缺失，改时整拒")
        见证.改时同步(c, 进程号, 证["令号"], 新火时刻)
    return {
        "ok": True,
        "进程号": 进程号,
        "令号": 证["令号"],
        "火时刻": 新火时刻,
        "火时刻摘要": 新火时刻[:6],
        "核对位": 新位,
        "武装态": "已武装",
        "已投灯": False,
        "见证有无": True,
        "见证号": 见["见证号"],
        "见证时": 见["见证时"],
    }


def 取消(c: sqlite3.Connection, 进程号: str) -> dict:
    """取消同票清证据并清见证；再武装须新令号、新见证时严格新于旧，旧廊令永不复活。"""
    ts = 现在()
    with 事务(c):
        证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号=?", (进程号,)).fetchone()
        if 证 is None:
            raise _幽灵("无墙钟证据行，取消整拒")
        if 证["核对位"] != _核对位(证["进程号"], 证["令号"], 证["火时刻"]):
            raise _幽灵("证据核对位不符（疑似手改），取消整拒")
        try:
            见证.认见证(c, 进程号, 证["令号"], 证["火时刻"])
        except 见证.见证异常 as e:
            raise _转见证错(e) from e
        cur = c.execute(
            "UPDATE 信号廊 SET 状态='已取消', 说明='闹钟取消' "
            "WHERE 令号=? AND 状态='待时'",
            (证["令号"],),
        )
        if cur.rowcount != 1:
            raise _幽灵("待时廊令缺失，取消整拒")
        c.execute("DELETE FROM 闹钟定时证 WHERE 进程号=?", (进程号,))
        见证.清见证(c, 进程号, 证["令号"])
    return {"ok": True, "进程号": 进程号, "令号": 证["令号"], "武装态": "未武装", "已投灯": False, "见证有无": False}


def 触发到期(c: sqlite3.Connection, 进程号: str, 时刻: datetime | None = None) -> dict:
    """单进程到期：先叼住同票武装见证，再核证据行才投；见证缺口/抽证/手改/廊令缺失整拒，灯不假亮。"""
    now = 时刻 or datetime.now(timezone.utc).replace(microsecond=0)
    ts = 现在()
    with 事务(c):
        证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号=?", (进程号,)).fetchone()
        if 证 is None:
            raise _幽灵("无墙钟证据行，到期整拒")
        if 证["核对位"] != _核对位(证["进程号"], 证["令号"], 证["火时刻"]):
            raise _幽灵("证据核对位不符（疑似手改），到期整拒")
        try:
            见 = 见证.认见证(c, 进程号, 证["令号"], 证["火时刻"])
        except 见证.见证异常 as e:
            raise _转见证错(e) from e
        火 = datetime.strptime(证["火时刻"], 墙钟格式).replace(tzinfo=timezone.utc)
        if 火 > now:
            raise _幽灵(f"未到火时刻 {证['火时刻']}，到期整拒")
        cur = c.execute(
            "UPDATE 信号廊 SET 状态='已投递', 说明='闹钟到期', 投递时=? "
            "WHERE 令号=? AND 状态='待时'",
            (ts, 证["令号"]),
        )
        if cur.rowcount != 1:

            raise _幽灵("待时廊令缺失，到期整拒")
        c.execute("DELETE FROM 闹钟定时证 WHERE 进程号=?", (进程号,))
        见证.清见证(c, 进程号, 证["令号"])
    return {
        "ok": True,
        "进程号": 进程号,
        "令号": 证["令号"],
        "火时刻": 证["火时刻"],
        "火时刻摘要": 证["火时刻"][:6],
        "投递成败": True,
        "已投灯": True,
        "见证有无": True,
        "见证号": 见["见证号"],
    }


def 到期扫描(c: sqlite3.Connection, 时刻: datetime | None = None) -> dict:
    """扫所有到点证据；单笔失败闭不牵连他笔，拒投列入差异。"""
    now = 时刻 or datetime.now(timezone.utc).replace(microsecond=0)
    到点 = [
        dict(r)
        for r in c.execute(
            "SELECT 进程号 FROM 闹钟定时证 WHERE 火时刻 <= ? ORDER BY 火时刻, 进程号",
            (now.strftime(墙钟格式),),
        ).fetchall()
    ]
    投出, 拒投 = [], []
    for r in 到点:
        try:
            投出.append(触发到期(c, r["进程号"], now))
        except 闹钟异常 as e:
            拒投.append({"进程号": r["进程号"], "错码": str(e)})
    return {"ok": True, "投出数": len(投出), "拒投数": len(拒投), "投出": 投出, "拒投": 拒投}


def 核证(c: sqlite3.Connection, 进程号: str) -> dict:
    """核证口按进程交回：进程号、火时刻摘要、见证有无、已投灯、核对符（禁毫秒/倒计时字段）。"""
    p = c.execute("SELECT 进程号,态 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise _幽灵(f"进程 {进程号} 不在树")
    证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号=?", (进程号,)).fetchone()
    廊 = c.execute(
        "SELECT * FROM 信号廊 WHERE 目标进程号=? AND 令号 LIKE ? ORDER BY 投递时 DESC, 令号 DESC",
        (进程号, 令前缀 + "%"),
    ).fetchone()
    见段 = 见证.核证段(c, 进程号)
    if 证 is not None:
        位合 = 证["核对位"] == _核对位(证["进程号"], 证["令号"], 证["火时刻"])
        return {
            "进程号": 进程号,
            "武装态": "已武装" if 位合 else "证据失真",
            "证据": True,
            "令号": 证["令号"],
            "火时刻": 证["火时刻"],
            "火时刻摘要": 证["火时刻"][:6],
            "核对位": 证["核对位"],
            "核对": 位合,
            "核对符": 位合,
            "已投灯": False,
            "廊状态": "待时",
            "见证有无": 见段["见证有无"],
            "见证号": 见段["见证号"],
            "见证时": 见段["见证时"],
            "见证火时刻摘要": (见段["见证"] or {}).get("火时刻摘要"),
            "见证段": 见段,
        }
    return {
        "进程号": 进程号,
        "武装态": "未武装",
        "证据": False,
        "令号": 廊["令号"] if 廊 else None,
        "火时刻": None,
        "火时刻摘要": None,
        "核对位": None,
        "核对": None,
        "核对符": None,
        "已投灯": bool(廊 is not None and 廊["状态"] == "已投递"),
        "廊状态": 廊["状态"] if 廊 else None,
        "见证有无": 见段["见证有无"],
        "见证号": 见段["见证号"],
        "见证时": 见段["见证时"],
        "见证火时刻摘要": (见段["见证"] or {}).get("火时刻摘要"),
        "见证段": 见段,
    }


def 列武装(c: sqlite3.Connection) -> list[dict]:
    return [
        dict(r)
        for r in c.execute(
            "SELECT z.*, l.状态 AS 廊状态 FROM 闹钟定时证 z "
            "LEFT JOIN 信号廊 l ON l.令号 = z.令号 ORDER BY z.火时刻, z.进程号"
        ).fetchall()
    ]


def 幽灵扫描(c: sqlite3.Connection) -> list[dict]:
    """收尸验差异区：错码固定闹钟幽灵投，差异键 = 错码 + 火时刻前六位。"""
    差异: list[dict] = []
    证行 = c.execute("SELECT * FROM 闹钟定时证").fetchall()
    廊 = {
        r["令号"]: dict(r)
        for r in c.execute("SELECT * FROM 信号廊 WHERE 令号 LIKE ?", (令前缀 + "%",)).fetchall()
    }
    for z in 证行:
        前六 = z["火时刻"][:6]
        if z["核对位"] != _核对位(z["进程号"], z["令号"], z["火时刻"]):
            差异.append(
                {
                    "差异键": f"{错码}{前六}",
                    "错码": 错码,
                    "进程号": z["进程号"],
                    "令号": z["令号"],
                    "火时刻前六位": 前六,
                    "情形": "证据核对位不符",
                }
            )
        l = 廊.get(z["令号"])
        if l is None or l["状态"] != "待时":
            差异.append(
                {
                    "差异键": f"{错码}{前六}",
                    "错码": 错码,
                    "进程号": z["进程号"],
                    "令号": z["令号"],
                    "火时刻前六位": 前六,
                    "情形": "证据在但待时廊令缺失",
                }
            )
    证令 = {z["令号"] for z in 证行}
    for 令号, l in 廊.items():
        if l["状态"] == "待时" and 令号 not in 证令:
            前六 = l["投递时"][:6]
            差异.append(
                {
                    "差异键": f"{错码}{前六}",
                    "错码": 错码,
                    "进程号": l["目标进程号"],
                    "令号": 令号,
                    "火时刻前六位": 前六,
                    "情形": "待时廊令无证据行（抽证）",
                }
            )
    return 差异


def 演示抽证(c: sqlite3.Connection, 进程号: str) -> dict:
    """仅供演示/负例夹具：抽掉墙钟证据行，廊令保留，模拟幽灵现场（幽灵到期缺口叠）。"""
    证 = c.execute("SELECT * FROM 闹钟定时证 WHERE 进程号=?", (进程号,)).fetchone()
    if 证 is None:
        raise _幽灵("无证据行可抽")
    with 事务(c):
        c.execute("DELETE FROM 闹钟定时证 WHERE 进程号=?", (进程号,))
    return {"ok": True, "进程号": 进程号, "抽掉令号": 证["令号"]}


def 演示揭见证(c: sqlite3.Connection, 进程号: str) -> dict:
    """仅供演示/负例夹具：揭武装见证留证据行，模拟见证缺口（武装见证缺口叠，与抽证分叠）。"""
    try:
        with 事务(c):
            return 见证.演示揭见证(c, 进程号)
    except 见证.见证异常 as e:
        raise _转见证错(e) from e

