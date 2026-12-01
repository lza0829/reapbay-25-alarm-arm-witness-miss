import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 收尸验() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState("");
  const reload = () => 取("/收尸验").then(setV).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 摘要 = v
    ? [
        { 项: "valid", 值: String(v.valid) },
        { 项: "口径", 值: v.口径 },
        { 项: "闹钟口径", 值: v.闹钟口径 || "—" },
        { 项: "见证口径", 值: v.见证口径 || "—" },
        { 项: "僵尸数", 值: v.僵尸数 },
        { 项: "待收数", 值: v.待收数 },
      ]
    : [];
  const 幽灵 = (v?.幽灵僵尸无队 || []).map((x) => ({ 进程号: x }));
  const 多队 = (v?.队列无对应僵尸 || []).map((x) => ({ 进程号: x }));
  const 闹钟差异 = v?.闹钟幽灵投差异 || [];
  const 见证差异 = v?.武装见证差异 || [];
  return (
    <div>
      <h1 className="题">收尸验</h1>
      <p className="述">
        核对僵尸态与收割队列同票：幽灵僵尸无队 / 队列无对应僵尸 → valid=false。
        闹钟差异键固定「闹钟幽灵投 + 火时刻前六位」：抽证、廊令缺失、核对位失真均入差异区。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <h2 className="节题">校验摘要</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
          },
        ]}
        rows={摘要}
        empty="尚未校验"
      />
      <h2 className="节题">幽灵僵尸无队</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={幽灵} empty="无" />
      <h2 className="节题">队列无对应僵尸</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={多队} empty="无" />
      <h2 className="节题">闹钟幽灵投差异区（错码 + 火时刻前六位）</h2>
      <Table
        columns={[
          { key: "差异键", title: "差异键" },
          { key: "错码", title: "错码" },
          { key: "进程号", title: "进程号" },
          { key: "令号", title: "令号" },
          { key: "火时刻前六位", title: "火时刻前六位" },
          { key: "情形", title: "情形" },
        ]}
        rows={闹钟差异}
        empty="无"
      />
      <h2 className="节题">武装见证缺口区（武装见证空，错码 + 进程号；与幽灵投分叠）</h2>
      <Table
        columns={[
          { key: "差异键", title: "差异键" },
          { key: "错码", title: "错码" },
          { key: "进程号", title: "进程号" },
          { key: "令号", title: "令号" },
          { key: "情形", title: "情形" },
        ]}
        rows={见证差异}
        empty="无"
      />
    </div>
  );
}
