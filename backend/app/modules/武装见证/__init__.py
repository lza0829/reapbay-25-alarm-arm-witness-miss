"""武装见证 —— 口径：同票武装见证臂（武装见证全局唯一落点，禁与缺口幽灵到期混装）。

拍板：闹钟武装对外成功必须同票落下一条武装见证（表 ``武装见证表``），
见证号前缀「钟证」；主路径墙钟证据行（``闹钟定时证``）保留，
本表只做武装见证，不做第二张定时证据表、不设世代列、不设倒计时/毫秒列。

不变量（全部在调用方 BEGIN IMMEDIATE 事务内同票成败）：
1. 武装同票落见证：进程号、令号（与墙钟证据行同票）、火时刻摘要、见证时一次落齐；
   任一笔半截失败整笔回滚，退回武装前水位。
2. 火时刻摘要字段锁死墙钟标准串 ``YYYY-MM-DDTHH:MM:SSZ``（UTC，时区固定不可切）；
   相对倒计时、毫秒、非 Z 串一律拒入；全表无毫秒/倒计时列。
3. 见证时为绝对墙钟秒级串，同进程单调不可回拨；取消清见证后再武装，
   新见证时必须严格新于旧见证时。
4. 改时、取消、再到期必须先读见证：只认同进程同令号的「在册」见证；
   无见证、令号不同票、火时刻脱节一律抛错码「武装见证空」，失败闭、不幽灵投。
5. 取消/到期同票清见证（置「已清」留史，不删史）；同一进程同一时刻只许一条在册见证。
6. 邻进程见证按进程号隔离，贴来的见证点不亮本进程已投徽。

错误码固定为「武装见证空」；与「闹钟幽灵投」缺口分叠，不收编进同一差异区。
"""

from __future__ import annotations

import re
import sqlite3
import uuid

from app.modules.进程信号收尸 import 收尸异常, 现在

__all__ = [
    "口径名",
    "错码",
    "表名",
    "见证前缀",
    "墙钟格式",
    "见证异常",
    "初始化",
    "复位",
    "落见证",
    "认见证",
    "改时同步",
    "清见证",
    "演示揭见证",
    "核证段",
    "列见证",
    "查现场",
    "巡检包",
    "缺口扫描",
    "在册数",
]

口径名 = "同票武装见证臂"
错码 = "武装见证空"
表名 = "武装见证表"
见证前缀 = "钟证-"
墙钟格式 = "%Y-%m-%dT%H:%M:%SZ"
_墙钟正则 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_固定列 = {"编号", "见证号", "进程号", "令号", "火时刻摘要", "见证时", "状态"}


class 见证异常(收尸异常):
    """武装见证所有失败闭拒绝，消息以错码「武装见证空」打头。"""


def _缺(细目: str) -> 见证异常:
    return 见证异常(f"{错码}：{细目}")


def _验墙钟串(s: object) -> str:
    if not isinstance(s, str) or not _墙钟正则.fullmatch(s):
        raise _缺("火时刻摘要只收绝对墙钟标准串 YYYY-MM-DDTHH:MM:SSZ，禁毫秒与倒计时")
    return s


def 初始化(c: sqlite3.Connection) -> None:
    """建表；若旧桩表列形不符（编号/时刻/载荷空桩），弃表重建，禁留毫秒/倒计时列。"""
    c.execute(
        "CREATE TABLE IF NOT EXISTS 武装见证表 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "见证号 TEXT NOT NULL UNIQUE, "
        "进程号 TEXT NOT NULL, "
        "令号 TEXT NOT NULL, "
        "火时刻摘要 TEXT NOT NULL, "
        "见证时 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '在册')"
    )
    cols = {r["name"] for r in c.execute("PRAGMA table_info(武装见证表)").fetchall()}
    if cols and cols != _固定列:
        c.execute("DROP TABLE 武装见证表")
        c.execute(
            "CREATE TABLE 武装见证表 ("
            "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
            "见证号 TEXT NOT NULL UNIQUE, "
            "进程号 TEXT NOT NULL, "
            "令号 TEXT NOT NULL, "
            "火时刻摘要 TEXT NOT NULL, "
            "见证时 TEXT NOT NULL, "
            "状态 TEXT NOT NULL DEFAULT '在册')"
        )
    c.execute(
        "CREATE INDEX IF NOT EXISTS idx_武装见证_进程态 ON 武装见证表(进程号, 状态)"
    )
    c.execute("DELETE FROM 空桩 WHERE 名='武装见证'")


def 复位(c: sqlite3.Connection) -> None:
    c.execute("DELETE FROM 武装见证表")


def _新见证号() -> str:
    return 见证前缀 + uuid.uuid4().hex[:10]


def 落见证(
    c: sqlite3.Connection,
    进程号: str,
    令号: str,
    火时刻: str,
    时刻: str | None = None,
) -> dict:
    """武装同票落见证（须在调用方事务内）。在册重影/见证时回拨/墙串失真皆失败闭。"""
    火串 = _验墙钟串(火时刻)
    ts = 时刻 or 现在()
    _验墙钟串(ts)
    在册 = c.execute(
        "SELECT 1 FROM 武装见证表 WHERE 进程号=? AND 状态='在册'",
        (进程号,),
    ).fetchone()
    if 在册 is not None:
        raise _缺(f"进程 {进程号} 已有在册见证，旧见证未清不得再武装")
    上条 = c.execute(
        "SELECT 见证时 FROM 武装见证表 WHERE 进程号=? ORDER BY 编号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    if 上条 is not None and ts <= 上条["见证时"]:
        raise _缺("见证时单调不可回拨，再武装见证时须严格新于旧见证时")
    见证号 = _新见证号()
    c.execute(
        "INSERT INTO 武装见证表(见证号,进程号,令号,火时刻摘要,见证时,状态) "
        "VALUES(?,?,?,?,?, '在册')",
        (见证号, 进程号, 令号, 火串, ts),
    )
    return {
        "见证号": 见证号,
        "进程号": 进程号,
        "令号": 令号,
        "火时刻摘要": 火串,
        "见证时": ts,
        "状态": "在册",
    }


def 认见证(c: sqlite3.Connection, 进程号: str, 令号: str, 火时刻: str | None = None) -> dict:
    """改时/取消/再到期先读见证：只认同进程同令号在册见证，否则抛武装见证空。"""
    行 = c.execute(
        "SELECT * FROM 武装见证表 WHERE 进程号=? AND 状态='在册' ORDER BY 编号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    if 行 is None:
        raise _缺(f"进程 {进程号} 无在册武装见证，禁幽灵投")
    if 行["令号"] != 令号:
        raise _缺("见证令号与墙钟证据行不同票，禁拿旧裁决冒充")
    if 火时刻 is not None and 行["火时刻摘要"] != 火时刻:
        raise _缺("见证火时刻摘要与证据行脱节，禁幽灵投")
    return dict(行)


def 改时同步(c: sqlite3.Connection, 进程号: str, 令号: str, 新火时刻: str) -> None:
    """改时链认同票见证后，把唯一在册见证的火时刻摘要同步到新墙钟串（见证时不回拨）。"""
    火串 = _验墙钟串(新火时刻)
    cur = c.execute(
        "UPDATE 武装见证表 SET 火时刻摘要=? "
        "WHERE 进程号=? AND 令号=? AND 状态='在册'",
        (火串, 进程号, 令号),
    )
    if cur.rowcount != 1:
        raise _缺("改时找不到同票在册见证，失败闭")


def 清见证(c: sqlite3.Connection, 进程号: str, 令号: str) -> None:
    """取消/到期同票清见证：置已清留史；无在册同票见证即失败闭。"""
    cur = c.execute(
        "UPDATE 武装见证表 SET 状态='已清' "
        "WHERE 进程号=? AND 令号=? AND 状态='在册'",
        (进程号, 令号),
    )
    if cur.rowcount != 1:
        raise _缺("清见证找不到同票在册见证，失败闭")


def 演示揭见证(c: sqlite3.Connection, 进程号: str) -> dict:
    """仅供演示/负例夹具：揭掉进程在册见证，墙钟证据行与廊令保留，模拟见证缺口。"""
    行 = c.execute(
        "SELECT * FROM 武装见证表 WHERE 进程号=? AND 状态='在册' ORDER BY 编号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    if 行 is None:
        raise _缺("无在册见证可揭")
    c.execute(
        "UPDATE 武装见证表 SET 状态='已揭' WHERE 编号=?",
        (行["编号"],),
    )
    return {"ok": True, "进程号": 进程号, "揭掉见证号": 行["见证号"], "令号": 行["令号"]}


def 核证段(c: sqlite3.Connection, 进程号: str) -> dict:
    """核证口见证段：见证有无与核对位同屏；无见证不幽灵补写。"""
    行 = c.execute(
        "SELECT * FROM 武装见证表 WHERE 进程号=? AND 状态='在册' ORDER BY 编号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    if 行 is None:
        return {
            "见证有无": False,
            "见证号": None,
            "见证时": None,
            "见证": None,
        }
    d = dict(行)
    return {
        "见证有无": True,
        "见证号": d["见证号"],
        "见证时": d["见证时"],
        "见证": d,
    }


def 列见证(c: sqlite3.Connection, 仅在册: bool = False) -> list[dict]:
    sql = "SELECT * FROM 武装见证表"
    if 仅在册:
        sql += " WHERE 状态='在册'"
    sql += " ORDER BY 编号 DESC"
    return [dict(r) for r in c.execute(sql).fetchall()]


def 在册数(c: sqlite3.Connection) -> int:
    return c.execute(
        "SELECT COUNT(*) n FROM 武装见证表 WHERE 状态='在册'"
    ).fetchone()["n"]


def 缺口扫描(c: sqlite3.Connection) -> list[dict]:
    """武装见证叠（与闹钟幽灵投缺口叠分叠且互斥）：只核「墙钟证据行在册」的进程。

    证据行缺失（抽证）归幽灵到期缺口叠，本叠不重复记；因此同一现场只进一叠，不混装。
    """
    差异: list[dict] = []
    证据 = {
        r["进程号"]: dict(r)
        for r in c.execute("SELECT * FROM 闹钟定时证").fetchall()
    }
    见进程: dict[str, list[dict]] = {}
    for w in c.execute(
        "SELECT * FROM 武装见证表 WHERE 状态='在册' ORDER BY 编号"
    ).fetchall():
        见进程.setdefault(w["进程号"], []).append(dict(w))

    for pid, z in 证据.items():
        ws = 见进程.get(pid, [])
        if not ws:
            差异.append(_差(pid, z["令号"], "墙钟证据行无在册武装见证（揭见证缺口）"))
            continue
        if len(ws) > 1:
            差异.append(_差(pid, ws[-1]["令号"], "同进程在册见证重影"))
        w = ws[-1]
        if w["令号"] != z["令号"]:
            差异.append(_差(pid, w["令号"], "见证令号与证据行不同票"))
        elif w["火时刻摘要"] != z["火时刻"]:
            差异.append(_差(pid, w["令号"], "见证火时刻摘要与证据行脱节"))
    return 差异


def _差(进程号: str, 令号: str, 情形: str) -> dict:
    return {
        "差异键": f"{错码}{进程号}",
        "错码": 错码,
        "进程号": 进程号,
        "令号": 令号,
        "情形": 情形,
    }


def 查现场(c: sqlite3.Connection, 键: str | None = None) -> dict:
    """武装见证核证页数据源：在册/已清留史/缺口同屏，不接写、不补幽灵见证。"""
    rows = 列见证(c)
    if 键:
        rows = [r for r in rows if 键 in str(r.values())]
    缺口 = 缺口扫描(c)
    return {
        "口径": 口径名,
        "错码": 错码,
        "见证前缀": 见证前缀.rstrip("-"),
        "闸口": "武装同票见证·改时取消到期先读见证",
        "在册": [r for r in rows if r["状态"] == "在册"],
        "留史": [r for r in rows if r["状态"] != "在册"],
        "缺口": 缺口,
        "valid": len(缺口) == 0,
        "证明": rows,
        "nn": "25",
        "kind": "alarm-witness",
    }


def 巡检包(payload: dict | None = None) -> dict:
    """巡检只报真实现场计数；无连接时给空水位，不造矩阵/槽位假数据。"""
    base = {
        "kind": "alarm-witness",
        "nn": "25",
        "口径": 口径名,
        "错码": 错码,
        "enforce": True,
    }
    if payload:
        base.update(payload)
    return base
