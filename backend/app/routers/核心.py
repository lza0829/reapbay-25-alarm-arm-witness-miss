import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 闹钟定时投递
from app.seed import 现在

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "收尸湾"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 进程信号收尸.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/进程树")
def 列进程():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 进程树 ORDER BY 入树时, 进程号").fetchall()]
    c.close()
    return rows


class 进程入(BaseModel):
    进程号: str
    名: str
    父进程号: str = "1"


@api.post("/进程树")
def 写进程(body: 进程入):
    c = 连接()
    try:
        return 进程信号收尸.登记进程(c, body.进程号, body.名, body.父进程号)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/信号廊")
def 列信号():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 信号廊 ORDER BY 投递时 DESC").fetchall()]
    c.close()
    return rows


class 信号入(BaseModel):
    目标进程号: str
    信号名: str = "SIGTERM"


@api.post("/信号廊/投递")
def 投递(body: 信号入):
    c = 连接()
    try:
        return 进程信号收尸.投递信号(c, body.目标进程号, body.信号名)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 掩码入(BaseModel):
    进程号: str
    信号掩码: str = ""


@api.post("/进程树/掩码")
def 设掩码(body: 掩码入):
    c = 连接()
    p = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (body.进程号,)).fetchone()
    if not p:
        c.close()
        raise HTTPException(404, "进程不存在")
    c.execute(
        "UPDATE 进程树 SET 信号掩码=?, 更新时=? WHERE 进程号=?",
        (body.信号掩码, 现在(), body.进程号),
    )
    c.commit()
    c.close()
    return {"ok": True, "进程号": body.进程号, "信号掩码": body.信号掩码}


@api.get("/退出账")
def 列退出():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 退出账 ORDER BY 退出时 DESC").fetchall()]
    c.close()
    return rows


class 退出入(BaseModel):
    进程号: str
    退出码: int = 0


@api.post("/退出账/标记")
def 标记退出(body: 退出入):
    c = 连接()
    try:
        return 进程信号收尸.标记退出(c, body.进程号, body.退出码)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸账")
def 列收尸():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收尸账 ORDER BY 收割时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/收割队列")
def 列队列():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收割队列 ORDER BY 编号").fetchall()]
    c.close()
    return rows


class 收割入(BaseModel):
    僵尸进程号: str
    收割方: str | None = None


@api.post("/收尸账/收割")
def 收割(body: 收割入):
    c = 连接()
    try:
        return 进程信号收尸.收割僵尸(c, body.僵尸进程号, body.收割方)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸验")
def 收尸验(进程号: str | None = None):
    c = 连接()
    try:
        return 进程信号收尸.校验收尸(c, 进程号)
    finally:
        c.close()





class 武装入(BaseModel):
    进程号: str
    火时刻: str = Field(description="绝对墙钟 YYYY-MM-DDTHH:MM:SSZ；禁相对倒计时/毫秒")


class 改时入(BaseModel):
    进程号: str
    新火时刻: str


class 单进程入(BaseModel):
    进程号: str


@api.get("/闹钟/武装")
def 列闹钟武装():
    c = 连接()
    try:
        return 闹钟定时投递.列武装(c)
    finally:
        c.close()


@api.post("/闹钟/武装")
def 闹钟武装(body: 武装入):
    c = 连接()
    try:
        return 闹钟定时投递.武装(c, body.进程号, body.火时刻)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/闹钟/改时")
def 闹钟改时(body: 改时入):
    c = 连接()
    try:
        return 闹钟定时投递.改火时刻(c, body.进程号, body.新火时刻)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/闹钟/取消")
def 闹钟取消(body: 单进程入):
    c = 连接()
    try:
        return 闹钟定时投递.取消(c, body.进程号)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/闹钟/到期")
def 闹钟到期(body: 单进程入):
    c = 连接()
    try:
        return 闹钟定时投递.触发到期(c, body.进程号)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/闹钟/到期扫描")
def 闹钟到期扫描():
    c = 连接()
    try:
        return 闹钟定时投递.到期扫描(c)
    finally:
        c.close()


@api.get("/闹钟/核证")
def 闹钟核证(进程号: str):
    c = 连接()
    try:
        return 闹钟定时投递.核证(c, 进程号)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/闹钟/抽证")
def 闹钟抽证(body: 单进程入):
    c = 连接()
    try:
        return 闹钟定时投递.演示抽证(c, body.进程号)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/闹钟/揭见证")
def 闹钟揭见证(body: 单进程入):
    c = 连接()
    try:
        return 闹钟定时投递.演示揭见证(c, body.进程号)
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/闹钟甲")
def 演示闹钟甲():
    """正例：甲武装（火时刻=当前墙钟，即刻可到期），回执与页摘要同源。"""
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "300", "演示甲", "1")
        火 = 进程信号收尸.现在()
        武 = 闹钟定时投递.武装(c, "300", 火)
        到 = 闹钟定时投递.触发到期(c, "300")
        return {"武装": 武, "到期": 到, "核证": 闹钟定时投递.核证(c, "300")}
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/抽证负例")
def 演示抽证负例():
    """负例（幽灵到期缺口叠）：乙武装后抽证再触发，按墙钟臂收口——整拒且已投灯灭。"""
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "301", "演示乙", "1")
        火 = 进程信号收尸.现在()
        武 = 闹钟定时投递.武装(c, "301", 火)
        抽 = 闹钟定时投递.演示抽证(c, "301")
        拒 = None
        try:
            闹钟定时投递.触发到期(c, "301")
        except 闹钟定时投递.闹钟异常 as e:
            拒 = str(e)
        return {"武装": 武, "抽证": 抽, "收口": 拒, "核证": 闹钟定时投递.核证(c, "301")}
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/揭见证负例")
def 演示揭见证负例():
    """负例（武装见证缺口叠）：乙武装后揭见证再拨火——不幽灵投，已投徽不残绿，旧廊令不复活。"""
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "301", "演示乙", "1")
        火 = 进程信号收尸.现在()
        武 = 闹钟定时投递.武装(c, "301", 火)
        揭 = 闹钟定时投递.演示揭见证(c, "301")
        拒 = None
        try:
            闹钟定时投递.触发到期(c, "301")
        except 闹钟定时投递.闹钟异常 as e:
            拒 = str(e)
        改时拒 = None
        try:
            闹钟定时投递.改火时刻(c, "301", 进程信号收尸.现在())
        except 闹钟定时投递.闹钟异常 as e:
            改时拒 = str(e)
        return {
            "武装": 武,
            "揭见证": 揭,
            "收口": 拒,
            "改时收口": 改时拒,
            "核证": 闹钟定时投递.核证(c, "301"),
        }
    except 闹钟定时投递.闹钟异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 进程信号收尸.演示复位(c)
    finally:
        c.close()


@api.post("/演示/父子退出")
def 演示父子():
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "100", "父演示", "1")
        进程信号收尸.登记进程(c, "101", "子演示", "100")
        进程信号收尸.投递信号(c, "100", "SIGTERM")
        ex = 进程信号收尸.标记退出(c, "100", 15)
        child = 行(c.execute("SELECT * FROM 进程树 WHERE 进程号='101'").fetchone())
        return {"退出": ex, "子进程": child, "校验": 进程信号收尸.校验收尸(c)}
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/收割")
def 演示收割():
    c = 连接()
    try:
        z = c.execute("SELECT 进程号 FROM 进程树 WHERE 态='僵尸' ORDER BY 进程号 LIMIT 1").fetchone()
        if not z:
            进程信号收尸.演示复位(c)
            进程信号收尸.登记进程(c, "200", "待收演示", "1")
            进程信号收尸.标记退出(c, "200", 0)
            zpid = "200"
        else:
            zpid = z["进程号"]
        return 进程信号收尸.收割僵尸(c, zpid)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()

from app.modules import 武装见证


@api.get("/核证/武装见证")
def 取武装见证现场(键: str | None = None):
    conn = 连接()
    try:
        return 武装见证.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/武装见证/巡检")
def 武装见证巡检(payload: dict | None = None):
    conn = 连接()
    try:
        data = 武装见证.巡检包(payload or {})
        data["现场"] = 武装见证.查现场(conn)
        return data
    finally:
        conn.close()

