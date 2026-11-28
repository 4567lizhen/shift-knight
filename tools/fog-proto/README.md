# 流体雾的离线原型（2026-11-28）

调研「雾能不能做成会被人和技能搅动的流体」时写的小样，**不在游戏里**，只用来测速和看效果。结论和出处见 `docs/调研/交互式地面雾.md`。

- `fogfluid.mjs`：小网格流体解算（Jos Stam 的 Stable Fluids 简化版），纯 JS、没有依赖。以后搬进 `src/rules/` 就是规则层。
- `bench.mjs`：测速。`node tools/fog-proto/bench.mjs`
- `sample.mjs`：按固定剧本（骑士跑过 → 刹停 → 横扫 → 爆炸 → 雾流回来）跑一遍，把每帧的雾存下来。
  `node tools/fog-proto/sample.mjs 4 <输出目录> '<参数 JSON>'`
- `render.py`：把存下来的雾画成像素图（放大 → 分档 → 网点过渡 → 按灯光染色），叠在真的地牢地面和骑士图上。
  `python tools/fog-proto/render.py <上一步的目录> <图片目录>`，再用 ffmpeg 合成动图。
- `dbg.py`：只看雾的浓淡（白 = 浓，黑 = 没有）。

小样用的参数：`{"lo":0.05,"hi":0.7,"kKnight":0.9,"bodyR":14,"clearR":1.5,"clearRate":12,"drag":2.0,"vort":8,"boomRate":45,"srcDecay":9,"boomClear":0.7,"regen":0.35,"inrush":0.3}`
