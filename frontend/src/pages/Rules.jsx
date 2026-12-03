import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Rules() {
  const [row, setRow] = useState(null);
  const [err, setErr] = useState("");

  const load = () => api("/块规").then(setRow).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const save = async (patch) => {
    setErr("");
    try {
      const next = await api("/块规", { method: "POST", body: JSON.stringify(patch) });
      setRow(next);
    } catch (e) {
      setErr(e.message);
    }
  };

  if (!row) return <section className="sheet"><h2>块规</h2>{err && <p className="err">{err}</p>}</section>;

  return (
    <section className="sheet">
      <h2>块规</h2>
      {err && <p className="err">{err}</p>}
      <div className="card">
        <p>取备顺序 · {row.pick}</p>
        <p>耗尽策略 · {row.exhausted}</p>
        <p>软错阈值 · {row.soft_limit}</p>
        <p>擦除时机 · {row.scrub}</p>
        <p>磨损阈值 · {row.wear_limit}</p>
        <p>冻结中标坏 · {row.freeze_mark}</p>
        <div className="form-line">
          <button className="ghost" onClick={() => save({ pick: row.pick === "最小空闲号" ? "最大空闲号" : "最小空闲号" })}>切换取备顺序</button>
          <button className="ghost" onClick={() => save({ exhausted: row.exhausted === "拒写" ? "挤掉最大逻辑号" : "拒写" })}>切换耗尽策略</button>
          <button className="ghost" onClick={() => save({ scrub: row.scrub === "入队擦" ? "立刻擦" : "入队擦" })}>切换擦除时机</button>
          <button className="ghost" onClick={() => save({ freeze_mark: row.freeze_mark === "拒绝" ? "允许" : "拒绝" })}>
            切换冻结标坏口径（当前{row.freeze_mark}）
          </button>
        </div>
        <p className="hint">允许：冻结中可标坏，物18进坏块列表、盘面置已坏，冻结标记保持是。拒绝：标记回执失败，列表与映射盘面保持标前，冻结标记仍为是。一次只听一种。</p>
      </div>
    </section>
  );
}
