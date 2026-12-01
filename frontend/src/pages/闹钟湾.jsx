import React, { useEffect, useMemo, useRef, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

const 墙钟 = (d) => d.toISOString().replace(/\.\d{3}Z$/, "Z");
const 默认火 = () => 墙钟(new Date(Date.now() + 60_000));

export default function 闹钟页() {
  const [pid, setPid] = useState("300");
  const [火, set火] = useState(默认火());
  const [rows, setRows] = useState([]);
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");
  const [now, setNow] = useState(() => Date.now());
  const 火输入 = useRef(null);

  const reload = async () => {
    setRows(await 取("/闹钟/武装"));
    try {
      set核(await 取(`/闹钟/核证?进程号=${encodeURIComponent(pid)}`));
    } catch {
      set核(null);
    }
  };
  useEffect(() => {
    reload().catch((e) => setErr(String(e.message || e)));
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (!pid) return;
    取(`/闹钟/核证?进程号=${encodeURIComponent(pid)}`)
      .then(set核)
      .catch(() => set核(null));
  }, [pid, rows]);

  const 跑 = async (fn, ok) => {
    setErr("");
    try {
      await fn();
      await reload();
      ok && ok();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };

  const 武装态 = 核?.武装态 || "未武装";
  const 已投 = !!核?.已投灯;
  const 可武装 = 武装态 !== "已武装" && !已投;
  const 可取消 = 武装态 === "已武装";
  const 可改时 = 武装态 === "已武装";

  const 倒计时 = useMemo(() => {
    if (!核?.火时刻) return null;
    const ms = new Date(核.火时刻).getTime() - now;
    const 负 = ms < 0;
    const s = Math.floor(Math.abs(ms) / 1000);
    const hh = String(Math.floor(s / 3600)).padStart(2, "0");
    const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
    const ss = String(s % 60).padStart(2, "0");
    return `${负 ? "逾" : "余"} ${hh}:${mm}:${ss}`;
  }, [核, now]);

  return (
    <div>
      <h1 className="题">闹钟湾 · 定时投递</h1>
      <p className="述">
        口径：墙钟证据行臂（全局唯一证据落点，无世代列、无倒计时毫秒字段）。武装同票落墙钟证据行、待时廊令与「钟证」武装见证；
        改时/取消/再到期先读同票见证，见证缺口（武装见证空）与抽证（闹钟幽灵投）分叠失败闭，已投灯不假亮。
        火时刻只收绝对墙钟（UTC，时区固定不可切）。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <input
          ref={火输入}
          value={火}
          onChange={(e) => set火(e.target.value)}
          placeholder="YYYY-MM-DDTHH:MM:SSZ"
          className="火入"
        />
        <button
          className="主钮"
          disabled={!可武装}
          onClick={() => 跑(() => 递("/闹钟/武装", { 进程号: pid, 火时刻: 火 }))}
        >
          武装
        </button>
        <button
          className="次"
          disabled={!可改时}
          onClick={() => 跑(() => 递("/闹钟/改时", { 进程号: pid, 新火时刻: 火 }))}
        >
          改火时刻
        </button>
        <button
          className="次"
          disabled={!可取消}
          onClick={() => 跑(() => 递("/闹钟/取消", { 进程号: pid }))}
        >
          取消
        </button>
        <button className="次" onClick={() => 跑(() => 递("/闹钟/到期", { 进程号: pid }))}>
          拨火时刻（触发到期）
        </button>
        <button className="次" onClick={() => 跑(() => 递("/闹钟/到期扫描"))}>
          到期扫描
        </button>
        <button className="次" onClick={() => 跑(() => 递("/闹钟/抽证", { 进程号: pid }))}>
          抽证（幽灵投负例）
        </button>
        <button className="次" onClick={() => 跑(() => 递("/闹钟/揭见证", { 进程号: pid }))}>
          揭见证（见证空负例）
        </button>
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>

      <h2 className="节题">核证口（按进程交回）</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) =>
              r.项 === "武装态"
                ? r.值 === "已武装"
                  ? "通"
                  : r.值 === "证据失真"
                    ? "拒"
                    : ""
                : r.项 === "已投灯" || r.项 === "见证有无"
                  ? r.值 === "true"
                    ? "通"
                    : "拒"
                  : "",
          },
        ]}
        rows={
          核
            ? [
                { 项: "武装态", 值: 核.武装态 },
                { 项: "证据有无", 值: String(核.证据) },
                { 项: "令号", 值: 核.令号 || "—" },
                { 项: "火时刻（绝对墙钟标准串）", 值: 核.火时刻 || "—" },
                { 项: "火时刻摘要（前六位）", 值: 核.火时刻摘要 || "—" },
                { 项: "核对位", 值: 核.核对位 || "—" },
                { 项: "核对符", 值: String(核.核对) },
                { 项: "见证有无", 值: String(核.见证有无) },
                { 项: "见证号（钟证前缀）", 值: 核.见证号 || "—" },
                { 项: "见证时（UTC 墙钟）", 值: 核.见证时 || "—" },
                { 项: "见证火时刻摘要", 值: 核.见证火时刻摘要 || "—" },
                { 项: "已投灯（已投徽）", 值: String(核.已投灯) },
                { 项: "廊状态", 值: 核.廊状态 || "—" },
                { 项: "倒计时（仅前端本地派生，禁入库/禁入核证字段）", 值: 倒计时 || "—" },
              ]
            : []
        }
        empty="该进程无核证记录"
      />

      <h2 className="节题">武装中证据行（火时刻与摘要分列，摘要只读）</h2>
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "令号", title: "令号" },
          { key: "火时刻", title: "火时刻（绝对墙钟）" },
          {
            key: "火时刻摘要",
            title: "火时刻摘要",
            render: (r) => r.火时刻.slice(0, 6),
          },
          { key: "核对位", title: "核对位" },
          { key: "武装时", title: "武装时" },
          { key: "廊状态", title: "廊状态" },
        ]}
        rows={rows}
        empty="无武装中证据"
      />
    </div>
  );
}
