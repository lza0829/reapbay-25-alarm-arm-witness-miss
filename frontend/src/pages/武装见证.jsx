import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 页武装见证() {
  const [现场, set现场] = useState(null);
  const [err, setErr] = useState("");
  const reload = () =>
    取("/核证/武装见证")
      .then(set现场)
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
    const t = setInterval(reload, 3000);
    return () => clearInterval(t);
  }, []);

  const 在册列 = [
    { key: "见证号", title: "见证号（钟证前缀）" },
    { key: "进程号", title: "进程号" },
    { key: "令号", title: "同票令号" },
    { key: "火时刻摘要", title: "火时刻摘要（墙钟标准串）" },
    { key: "见证时", title: "见证时（UTC 墙钟）" },
    {
      key: "状态",
      title: "状态",
      className: (r) => (r.状态 === "在册" ? "通" : "拒"),
    },
  ];
  const 缺口列 = [
    { key: "差异键", title: "差异键（错码+进程号）" },
    { key: "错码", title: "错码" },
    { key: "进程号", title: "进程号" },
    { key: "令号", title: "令号" },
    { key: "情形", title: "情形" },
  ];

  return (
    <div>
      <h1 className="题">武装见证核证</h1>
      <p className="述">
        口径：同票武装见证臂——武装成功同票落「钟证」见证（进程号、令号、火时刻摘要、见证时）；
        改时/取消/再到期先读见证，缺口错码「武装见证空」失败闭，不幽灵投。见证时绝对墙钟秒级、单调不可回拨；
        本叠与幽灵到期缺口叠分叠。无毫秒/倒计时/世代列。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>刷新</button>
        {现场 && (
          <span className={现场.valid ? "通" : "拒"} style={{ padding: "0 12px" }}>
            valid：{String(现场.valid)}（缺口 {现场.缺口?.length ?? 0} 条）
          </span>
        )}
      </div>

      <h2 className="节题">在册武装见证（全局唯一落点）</h2>
      <Table columns={在册列} rows={现场?.在册 ?? []} empty="无在册见证" />

      <h2 className="节题">武装见证缺口叠（武装见证空，与闹钟幽灵投分叠）</h2>
      <Table columns={缺口列} rows={现场?.缺口 ?? []} empty="无缺口" />

      <h2 className="节题">留史（已清/已揭，不删史）</h2>
      <Table columns={在册列} rows={现场?.留史 ?? []} empty="无留史" />
    </div>
  );
}
