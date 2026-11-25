# 老工具留用，补上「运行时观察」这条路

**结论先说**：两个月前定的 `ilspycmd` + `AssetRipper` 没有被取代。AssetRipper 2.0.0 仍是最新正式版，ilspycmd 只需从 11.1 升到 11.2。该补的不是更强的反编译器，而是基线里完全没有的「运行时观察」：用本机已有的 ffmpeg 逐帧量动画节奏、顿帧、震屏、闪白，用 RenderDoc 抓一帧看暗场景的光怎么叠。这两样不挑引擎，正好盖住旧工具拆不动的 Hyper Light Drifter 和 Eastward。六款参考游戏里三款是 Unity Mono、一款多半也是，现有工具直接能用。秋天这波下架全部出在公开分发，我们的做法仍在安全一侧，但规矩要补两条。

> **读之前要知道**：这一轮只查资料，**没有下载、安装、运行任何工具**。文中所有命令都抄自文档和源码，**一条都没实测**。证据等级沿用笔记的四档：〔作者公开〕〔第三方实测〕〔仅摘要〕〔推断〕。影响建议的「没核实」都照原样带过来了，汇总在第 8 节。调研截止 2026-11-25。

---

## 一屏看完

### ① 老工具：留用，一处小升级

- **AssetRipper 2.0.0：不动。** 它就是最新版。
- **ilspycmd 11.1 → 11.2：升。** 反编译结果基本一样，但单次调用快 4~7 倍（作者基准），代理可以按类、按方法取。
- **拆解笔记 + 从零实现的流程：保留。** 9 月底才上架的专用技能，推荐的也是这套做法。
- 自写的 Godot 读取器、LÖVE 解包：这次用不到。以后遇到 Godot 游戏，换成 GDRE Tools。

### ② 值得加的 5 样（按「对动画 / 打击感 / 光照的帮助 ÷ 上手成本」排）

1. **先读公开资料里现成的数。** 零安装。冲刺时序、震屏结构、暗场景分层清单，各有一份开发者自己写的硬货，可以直接当第一版假设。
2. **ffmpeg 逐帧流水线。** ffmpeg 已装。录 → 裁到角色 → 逐帧比对 → 出「每张图停几帧」的表。动画节奏、顿帧、震屏、闪白都能量，六款游戏通用。**必须先在我们自己的游戏上校准。**
3. **抽表脚本。** 不用下载。把 AssetRipper 导出的动画文件、状态机文件、打击感字段抽成表，每个数带出处。用在 Unity 那几款上。
4. **RenderDoc 抓帧。** 要下载，第一次要人在界面里点。对「光照分层」帮助最大。我们自己的游戏用 Spector.js 抓，两边才有的比。
5. **两款非 Unity 游戏的专用解包。** 要下载。Hyper Light Drifter 用 UndertaleModCli，Eastward 用 eastward.js。

另有一项零成本的流程改动：把拆解流程写成我们自己的技能，加上第 6 节的五条规矩。

### ③ 不值得的

- **各种 MCP 包装**（ILSpy、dnSpy、AssetRipper 第三方包装、REA、ReversePort）：做的事和命令行一样，又小又新。
- **IL2CPP 那一整套**（Rewind、Cpp2IL、Ghidra + GhidraMCP）：六款游戏目前看都用不上。
- **dnSpyEx、UABEA、AssetStudioMod**：界面工具，或和 AssetRipper 重叠。
- **AssetRipper 付费版**：着色器反编译是实验性的，价格没核实。先看抓帧够不够。
- **Cheat Engine、OBS、Gemini 看视频、humanify、匹配反编译工具链**：用途不对，或成本高。
- **现成的逆向技能包**：读一遍借思路，不装。

### ④ 六款游戏怎么拆

- **Children of Morta**（Unity Mono）：现有工具，零新增，**第一个拆**。代码、动画、数值都拿得到；光照靠抓帧。
- **Enter the Gungeon**（Unity Mono）：现有工具，同上。
- **Core Keeper**（Unity 6，现在是 Mono）：现有工具，程序集找 `Pug*.dll`。另有官方 Mod SDK。
- **Graveyard Keeper 2**（引擎说法冲突，多半是 Unity Mono）：先看安装目录再定。
- **Hyper Light Drifter**（GameMaker）：UndertaleModCli 拿得到帧图、帧数、原点；当前版的节奏和打击数值**多半拿不到**，改用录像逐帧量。
- **Eastward**（MOAI + Lua）：eastward.js 解包；着色器和动画时长能不能导出**没核实**。

### ⑤ 要你点头才能下的（第一批）

- **ilspycmd 11.2** — https://www.nuget.org/packages/ilspycmd — 大小没核实 — MIT（凭背景知识，没核实）
- **RenderDoc v1.47** — https://renderdoc.org/ — 大小没核实 — MIT
- **UndertaleModTool 命令行版 0.9.2.0** — https://github.com/UnderminersTeam/UndertaleModTool/releases — 约 62.6 MB — GPL-3.0
- **eastward.js 1.0.2** — https://github.com/VriskaSerket51/eastward.js — 大小没查到 — MIT 或 GPL-3.0-only（两处写法不一致）
- **Spector.js** — https://github.com/BabylonJS/Spector.js — 大小没核实 — MIT
- **Python 包 opencv-python、numpy、Pillow、imagehash** — PyPI — 大小、许可证没核实（本机可能已有一部分）

每项的备注，和「视情况再下」的第二、三批，在第 7 节。

**不用下载就能开始的**：读公开资料；ffmpeg 的录屏、拆帧、定格检测、亮度统计、拼图；抽表脚本；自己的拆解技能和规矩；按文件名认引擎；AssetRipper 已有的其他接口。

---

## 1. 基线两件工具仍是最好的，新东西出在别处

**AssetRipper 没有新版。** 最新正式版仍是 2.0.0（2026-08-24），两个月里没有新发布〔作者公开〕([GitHub API](https://api.github.com/repos/AssetRipper/AssetRipper/releases?per_page=5))。主干在 11-20 加了一个 `/mcp` 端点，但只有「查版本」「查是不是付费版」两个只读小工具，也还没进正式版，对我们没用〔作者公开〕([commit](https://github.com/AssetRipper/AssetRipper/commit/7f61eface64acc0545bf5e7b61882518652de138))。

同一套接口里还有 `/Export/PrimaryContent`，贴图直接导成图片，想快速看精灵时比导整个工程省事〔推断，没实测〕([路由源码](https://raw.githubusercontent.com/AssetRipper/AssetRipper/master/Source/AssetRipper.GUI.Web/WebApplicationLauncher.cs))。

**ilspycmd 有一个值得做的小升级。** 11.2 版（10 月 27 日；发布页不显示年份，2026 年是推断）把 Windows x64 改成原生 AOT 包，作者基准称每次调用快 4~7 倍〔作者公开〕([ILSpy Releases](https://github.com/icsharpcode/ILSpy/releases))。

实际好处是省上下文：先 `ilspycmd -l c` 列出所有类，再用 `-t 类型名` 只取一个类〔推断，命令由 README 的选项拼出〕([ilspycmd README](https://github.com/icsharpcode/ILSpy/blob/master/ICSharpCode.ILSpyCmd/README.md))。升级命令是 `dotnet tool update --global ilspycmd`，要求本机 .NET SDK ≥ 10.0.100。检查办法：`ilspycmd --version` 显示 11.2，对同一个 DLL 导出的类文件数和升级前一致。

**这两个月真正新出现的东西有三类，都不替换主线：**

第一类是 IL2CPP 方法体恢复。新工具 **Rewind** 的仓库 2026-11-15 才建，39 星。作者自测：带调试符号的构建约 94%，正式发布构建举的例子约 62%。测试数据没公开，搜不到任何第三方评测；安装包没签名、会自动更新；不支持 Unity 6.5 以上〔作者公开〕([Rewind](https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler))。结论是「有了可试的新路，没有可信的新答案」。六款游戏目前看都不是 IL2CPP，先不装。

第二类是让代理直接调用的桥（MCP）。原生二进制这条线变化最大：Ghidra 的两个 MCP 出了能无界面运行的大版本，IDA 和 Binary Ninja 都有了官方 MCP〔第三方转述〕([ai.dosa.dev](https://ai.dosa.dev/blog/reverse-engineering-mcp-servers-for-ai-coding-agents))。但 Unity Mono、Godot、GameMaker 这几条线**没有成熟的专用 MCP**，现成的只有几个很小的包装器。对 Claude Code 来说，命令行导出成文本、之后靠搜索来读，比常驻一个 MCP 实用〔推断〕。

第三类是给 Claude Code 的逆向技能包。最贴近我们的是 universal-modder 的 reverse-engineering 技能（2026-09-30 上架），它推荐的 Mono 做法就是 `ilspycmd` 整体导出再搜〔目录页转述，原始技能文件没打开〕([skillsdirectory](https://www.skillsdirectory.com/skills/rehan-remade-reverse-engineering))。这些技能包带来的是组织方式，不是新工具。

**两个一体化工具先观察。** REA 的星标从 10-08 报道的约 1.3 万涨到今天页面显示的约 47.8 万，数字不可信，不能当质量证据〔仅摘要 + 页面数字〕([morluto/rea](https://github.com/morluto/rea))；它对 Unity IL2CPP 还有没解决的议题〔作者仓库议题〕([REA #5112](https://github.com/morluto/rea/issues/5112))。ReversePort 2026-10-12 才建仓，26 星，自报的还原率没有独立验证，功能和成熟的 UndertaleModCli、GDRE Tools 重叠〔作者公开〕([ReversePort](https://github.com/laaielichter/reverseport))。

**没有找到「专门研究一款游戏」的现成产品。** 能把成品游戏变成设计笔记、或输出帧时序表的工具，这轮一个都没搜到（搜索覆盖有限，不能断言不存在）。这块得自己拼，也就是上面第 2、3 项。

---

## 2. 三样缺口各有一条最短的路

### 角色动画：数据抽成表，录像当裁判

**Unity 游戏先读导出的文本。** AssetRipper 导出的 `.anim`、`.controller` 都是文本。换图帧动画的关键帧绑在 SpriteRenderer 的精灵上，每帧时间 = 帧序号 ÷ 剪辑帧率〔作者公开，Unity 文档〕([ObjectReferenceKeyframe](https://docs.unity3d.com/ScriptReference/ObjectReferenceKeyframe.html))。

具体读法〔推断〕：`.anim` 里看 `m_SampleRate` 和 `m_PPtrCurves` 每个关键帧的 `time`，相邻差值就是该帧停多久；`.controller` 里看状态、过渡的 `m_TransitionDuration`、`m_ExitTime`、`m_HasExitTime` 和条件。**这些字段名来自通用知识，没拿真实文件核对过**，第一次用要对着实际文件确认。

**有一个会让这条路落空的情况。** 很多 2D 游戏不用 Unity 自带动画，而是用第三方或自写的帧动画组件，这时 `.anim` 是空的〔推断〕。对策是先在反编译代码里找「谁在换 `SpriteRenderer.sprite`」，再决定读哪份数据。四款 Unity 参考游戏各自属于哪种，**没核实**。

**所以建议写两三个小脚本**（提议，等你点头）：把 `.anim` 转成「帧序号、精灵名、时刻、停留毫秒」的表，把 `.controller` 转成「状态、过渡、条件、时长」的表。检查办法：抽三行回原文件人工对一遍，再和录像数出来的对一遍。

**录像逐帧对所有引擎都管用。** ffmpeg 自带的 `ddagrab` 可以 60 帧抓屏〔作者公开〕([ddagrab 文档](https://ayosec.github.io/ffmpeg-filters-docs/7.1/Sources/Video/ddagrab.html))。流程是〔推断，命令没跑过〕：无损录 60 帧 → 裁到角色附近 → 逐帧求哈希 → 连续相同的帧合并，得到「第几张图、持续几帧」。

```
ffmpeg -filter_complex "ddagrab=output_idx=0:framerate=60:draw_mouse=0,hwdownload,format=bgra" -c:v libx264rgb -qp 0 -preset ultrafast -t 20 D:\capture\clip.mkv
ffmpeg -i clip.mkv -fps_mode passthrough frames\%06d.png
```

**最大的坑是「录像帧 ≠ 游戏帧」。** `ddagrab` 默认在画面没更新时重复上一帧〔作者公开〕，加上采集和游戏各跑各的 60 帧，会凭空多出重复帧。对策按成本排〔推断〕：同一动作录 5 次取众数；采集帧率开到游戏的 2 倍；实在不行才用 Cheat Engine 放慢。

**校准是硬前提。** 我们自己的顿帧、震屏、闪白数值在 `src/data/` 里是已知的。带 `?mute&seed=1` 录一段，流水线量出来的数和配置对得上（误差 ≤ 1 帧），才拿去量别人的游戏〔推断〕。

**AI 只看拼图，不出数字。** Claude 只收图片，动图只读第一帧；新模型的图片长边上限 2576 像素，超了会被缩小〔作者公开〕([Claude Vision 文档](https://platform.claude.com/docs/en/build-with-claude/vision))。所以分工是〔推断〕：帧数、时长、位移一律由脚本出表；拼图只回答定性问题，比如转身有没有过渡帧、冲刺有没有拉伸帧。别用 GIF 量时长，它的帧延迟单位是百分之一秒，会有舍入误差〔仅摘要〕([SpritePilot](https://spritepilot.com/sprite-player))。

### 打击感数值：没有现成的官方数字，只能读 + 量

**先拿一份公开的时序当假设。** Celeste 的作者公开了 `Player.cs`（MIT 只管仓库里的代码，不含游戏本体和素材）〔作者公开〕([NoelFB/Celeste](https://github.com/NoelFB/Celeste))。里面的冲刺时序是：**先冻结 0.05 秒（60 帧下 3 帧），再给速度 240，持续 0.15 秒，结束速度 160，冷却 0.2 秒，同时沿冲刺方向震屏 0.2 秒**〔作者公开〕([Player.cs](https://raw.githubusercontent.com/NoelFB/Celeste/master/Source/Player/Player.cs))。Celeste 是横版，这套结构只能当我们俯视角冲刺的第一版假设〔推断〕，试玩前标「假设」。

**震屏有公认的结构。** Eiserloh 的 GDC 2016 演讲在 GDC Vault 上免费看〔作者公开〕([GDC Vault](https://gdcvault.com/play/1023146/Math-for-Game-Programmers-Juicing))。照它实现的代码都用同一个结构：一个 0~1 的「trauma」值随时间衰减，震动量取它的平方，用噪声而不是纯随机〔作者公开〕([Bevy 官方示例](https://bevy.org/examples/camera/2d-screen-shake/))。Vlambeer 的演讲有二手记录的具体数：开枪时镜头向瞄准反方向踢 6 像素〔第三方实测〕([infovore 笔记](https://infovore.org/?p=5275))。

**顿帧只有经验值。** 几篇教程给的是 40~60 毫秒、轻武器 2~3 帧，但它们不是已发售大作的官方数字，互相也不一致〔第三方实测〕([molbv 博客](https://molbv.github.io/blog/2025-06-24-juice-polish.html))。**Hyper Light Drifter、Enter the Gungeon、Children of Morta、Core Keeper 的官方顿帧 / 震屏 / 帧数，这轮一个都没找到。** 这部分只能自己读、自己量。

**Unity 游戏先查数据再查代码。** 数值多半在预制体和 ScriptableObject 里，代码只是读它〔推断〕。做法是搜名字带 hit / freeze / shake / flash / stun 的字段，连同所在文件一起进表。

**录像量三样东西的办法**〔推断，命令没跑过〕：

- 顿帧：`freezedetect`。它默认时长是 2 秒〔作者公开〕([freezedetect 文档](https://ayosec.github.io/ffmpeg-filters-docs/7.1/Filters/Video/freezedetect.html))，必须改到 2 帧左右，否则什么都测不到。还必须裁到角色身上，因为很多游戏顿帧时粒子和界面照常动。
- 闪白：对角色裁剪区跑 `signalstats`，数平均亮度尖峰的宽度。
- 震屏：相邻两帧做相位相关，得到整体位移，减掉平滑后的镜头轨迹。这一步要 OpenCV 或 numpy。

### 暗场景光照：读两篇文章，再抓一帧

**两篇开发者文章给了分层清单。** Graveyard Keeper（一代）主程 2018 年的文章列出了整套做法：环境光随时间变色、调色表按时段整体调色、每个精灵配法线贴图、着色器比较光源和精灵的纵向位置、每个物体最多 4 个影子〔作者公开〕([Game Developer](https://www.gamedeveloper.com/programming/graveyard-keeper-how-the-graphics-effects-are-made))。注意这篇讲的是一代，二代是否沿用没有来源。

Eastward 的访谈说：本质是 3D 场景用 2D 视角呈现，每个素材手绘凹凸贴图来保证受光正确，分层的雾和光柱是着色器做的〔作者公开〕([Game Developer 访谈](https://www.gamedeveloper.com/art/eastward-s-creators-share-insights-on-making-pixel-art-adventures))。Children of Morta 只有摘要：官方复盘说做了定制渲染管线，有没有用法线贴图没有可靠来源〔仅摘要〕([复盘](https://gamedeveloper.com/design/postmortem-children-of-morta))。

**抓帧能回答反编译回答不了的问题。** 一帧里先画什么、哪一步叠光、用什么混合方式，在绘制调用列表和各阶段的渲染目标里都看得到，而且不受 IL2CPP、自研引擎影响〔推断〕。

**RenderDoc 的支持范围是硬限制。** v1.47（10 月 31 日，年份为推得），MIT 许可。支持 D3D11、D3D12、Vulkan、OpenGL 3.2+；**不支持 D3D9、D3D10、WebGL**〔作者公开〕([RenderDoc FAQ](https://renderdoc.org/docs/getting_started/faq.html)、[Releases](https://github.com/baldurk/renderdoc/releases))。

对照六款游戏〔推断〕：三款 Unity 游戏在 Windows 上默认走 D3D11，在支持范围内；Hyper Light Drifter 如果用的是老版 GameMaker 的 D3D9（凭已有知识，**没核实**），就抓不了；Eastward 用什么图形接口**没核实**。能不能抓到这几款零售版游戏，**没有任何第三方实测**。

**代理只能跑后半段。** 抓帧要把 RenderDoc 注入游戏进程，从 Steam 启动的游戏经常被 Steam 重新拉起而丢掉注入，第一次多半要人在界面里点〔推断〕。拿到抓帧文件之后，导出事件列表和各层图片可以全自动。遇到游戏拦注入就停，不绕。

接给 Claude Code 的 MCP 里，这轮看到的「Windows 上能自己启动游戏抓帧并导出」的只有 renderdog，它只有 6 星、没有发布版，对第三方游戏的兼容性没有任何承诺〔作者公开〕([renderdog](https://github.com/Latias94/renderdog))。等手动跑通一次再决定装不装。

**我们自己的游戏用 Spector.js。** RenderDoc 不支持 WebGL。Spector.js（MIT）能抓一帧 WebGL 的完整命令列表，每条带当时的画面和状态，结果能转成 JSON〔作者公开〕([Spector.js](https://github.com/BabylonJS/Spector.js))。先弄清我们现在一帧画了哪几层，再拿别人的分层对照。它只进开发环境，不进发布包。

**着色器源码不要指望。** 免费版 AssetRipper 拿不到可读的着色器代码（推断，它具体输出什么**没核实**）；付费版的着色器反编译是实验性的〔作者公开〕([Premium Features](https://assetripper.github.io/AssetRipper/articles/PremiumFeatures.html))。

**怎么算看懂了**〔推断〕：把导出的各层图片按记录的混合方式自己叠一遍，能还原出最终画面。

---

## 3. 六款游戏：四款现有工具能拆，两款要新工具

引擎版本取自 PCGamingWiki 的信息框〔第三方资料库〕([PCGamingWiki API](https://www.pcgamingwiki.com/w/api.php?action=query&titles=Hyper_Light_Drifter%7CEastward%7CChildren_of_Morta%7CEnter_the_Gungeon%7CCore_Keeper%7CGraveyard_Keeper&prop=revisions&rvprop=content&rvslots=main&rvsection=0&format=json))。

**拆之前先认引擎**，不用装东西，让 AI 列一下安装目录〔推断〕：`data.win` 是 GameMaker；`UnityPlayer.dll` + `*_Data` 是 Unity，其中有 `GameAssembly.dll` 的是 IL2CPP，有 `*_Data\Managed\Assembly-CSharp.dll` 的是 Mono。

### Children of Morta：第一个拆，零新增

- **引擎**：Unity 2019.2.15f1。Mono 是〔推断〕：社区 mod 用 BepInEx 5，并直接引用 `ChildrenOfMorta_Data\Managed\` 下的程序集〔作者公开〕([mod 构建配置](https://raw.githubusercontent.com/laymain/children-of-morta-mods/master/Common.props))。没有任何来源明说「Mono」两个字，看一眼目录就能确认。
- **工具**：现有的 ilspycmd + AssetRipper。光照加 RenderDoc。
- **拿得到**：C# 逻辑、预制体和数值配置、动画数据。
- **拿不到 / 没核实**：可读的着色器源码；它用不用 Unity 自带动画系统。

### Enter the Gungeon

- **引擎**：Unity 2017.4.27f1，Mono〔仅摘要〕：Thunderstore 上的整合包是 BepInEx 5，mod 工程直接引用游戏的 `Assembly-CSharp.dll`（[BepInExPack_EtG](https://thunderstore.io/c/enter-the-gungeon/p/BepInEx/BepInExPack_EtG/)）。
- **工具和结果**：同上。同样没核实它用不用 Unity 自带动画系统。

### Core Keeper

- **引擎**：Unity 6（6000.0.59f1），**现在是 Mono**。社区 wiki 让人直接打开 `CoreKeeper_Data/Managed` 里的程序集，并把 IL2CPP 那套教程标成已不适用〔第三方文档〕([Core Keeper Modding Wiki](https://core-keeper-modding.gitbook.io/modding-wiki/modding/view-source-code))。AssetRipper 2.0.0 支持到 6000.4.X，在范围内〔作者公开〕。
- **注意**：程序集不叫 Assembly-CSharp，要找 `Pug*.dll`。它大量用 ECS，读起来和普通游戏不一样（来自常识，没查来源）。
- **官方途径**：有官方 Mod SDK，是一个 Unity 工程〔仅摘要〕([安装指南](https://core-keeper-modding.gitbook.io/modding-wiki/creating-mods/getting-started-modding/setting-up-the-modding-sdk))。仓库这轮没直接打开，许可和大小**没核实**，下载前要读它的条款。只在前面几步之后还缺细节时再考虑。

### Graveyard Keeper 2

- **引擎**：2026-09-22 发售〔仅摘要〕([Gematsu](https://www.gematsu.com/2026/08/graveyard-keeper-ii-launches-september-22))。引擎的二手说法互相矛盾：发行商支持页写 Unity 6，工作室资料写 Unreal Engine 5〔仅摘要〕([thegameswiki](https://thegameswiki.com/graveyard-keeper-2/wiki/overview/history/63c8e24c-7e6f-4499-9925-18577fac0b44))。
- **判断**：Thunderstore 已有它的 mod 分区，mod 用 BepInEx 5〔仅摘要〕([Thunderstore](https://thunderstore.io/c/graveyard-keeper-2/p/Timbn/TimbnCore/))，所以多半是 Unity Mono〔推断〕。**先看安装目录再定。**
- **如果是 Unity Mono**：现有工具照常用。**如果是 Unreal**：现在不做，那条线的主力工具 FModel 只有界面。

### Hyper Light Drifter：素材拿得到，数值多半拿不到

- **引擎**：GameMaker，数据在 `data.win`。具体是 GameMaker 哪一代**没核实**。
- **关键问题**：当前的 Steam / GOG 版很可能是原生编译（YYC），逻辑拆不出来。依据是一个移植项目的说明：只有 2016 年 8 月那一版还带字节码〔第三方实测，**单一来源**〕([hld-vita README](https://raw.githubusercontent.com/gmacro7/hld-vita/master/README.md))。旁证对得上，可信度中等偏高〔推断〕。
- **工具**：UndertaleModTool 的命令行版 0.9.2.0（2026-08-23，GPL-3.0）〔作者公开〕([Releases](https://github.com/UnderminersTeam/UndertaleModTool/releases))。命令取自源码，没实跑〔推断〕([Program.cs](https://raw.githubusercontent.com/UnderminersTeam/UndertaleModTool/master/UndertaleModCli/Program.cs))：

```
UndertaleModCli.exe info "<游戏目录>\data.win"
UndertaleModCli.exe dump "<游戏目录>\data.win" -c UMT_DUMP_ALL -o D:\_re\<游戏>\code
UndertaleModCli.exe dump "<游戏目录>\data.win" --sprites -o D:\_re\<游戏>\sprites
```

- **装好后第一件事是验证**：导全部代码后数 `.gml` 文件。几百上千个，逻辑可读；0 个或极少，就是原生编译版。
- **任何版本都拿得到**：每套动作的帧图、帧数、原点、碰撞遮罩、着色器。批量导原点和播放速度没有现成脚本，要自己写十几行。命令行版在这种老 GameMaker 游戏上跑自带脚本会不会卡在交互提问，**没核实**。
- **当前版拿不到**：每帧停多久、顿帧和震屏数值。老 GameMaker 游戏的节奏写在代码里，不在精灵上〔推断〕。**所以这款主要靠录像逐帧。**
- **可选，只能你本人做**：在 Steam 控制台用 `download_depot` 取 2016-08 旧版（要登录你的账号）。清单号只有一个来源，执行前你自己再确认。那一版早于 60 帧补丁，逻辑按 30 帧写，帧数要换算成毫秒再用〔推断〕([PCGamesN](https://www.pcgamesn.com/hyper-light-drifter/hyper-light-drifter-60fps-patch))。如果录像够用，这项可以不做。
- **抓帧**：大概率不行（见上一节）。

### Eastward：有专用工具，但能导出什么没核实

- **引擎**：MOAI + Lua。制作人在采访里说游戏用自研的 Gii，建在开源引擎 MOAI 之上〔作者公开（采访）〕([Game Developer](https://www.gamedeveloper.com/disciplines/road-to-the-igf-pixpil-s-i-eastward-i-))。
- **工具**：先试 eastward.js（npm 包 1.0.2，需要 Node 24+）〔作者公开〕([README](https://raw.githubusercontent.com/VriskaSerket51/eastward.js/master/README.md))：

```
npx eastward extract --root "<Eastward 目录>" --out ./assets
npx eastward restore-project --root "<Eastward 目录>" --out ./source-project
```

- **建议顺序**：先只跑 `extract`（不涉及 Lua 反编译），确认能看到着色器和贴图，再决定要不要还原 Lua 源码。
- **备选**：同作者的 EastwardPacker（2026-10-26 还在更新，GPL-3.0），要 .NET 10 自己编译，还要编一个原生的反编译库，成本更高〔作者公开〕([README](https://raw.githubusercontent.com/VriskaSerket51/EastwardPacker/master/README.md))。
- **没核实**：动画的每帧时长存在哪、着色器是不是明文，工具说明都没写。反编译出的 Lua 可能和原始源码不同。

---

## 4. 四份笔记对不上的地方

**Graveyard Keeper 2 的引擎。** 02 和 04 都记了「Unity 6 / Unreal Engine 5」两种二手说法，都只是摘要。02 多一条证据（Thunderstore 上有 BepInEx 5 的 mod），所以 **02 的「多半 Unity Mono」更有依据**，但仍是推断，以安装目录为准。

**Core Keeper 是 Mono 还是 IL2CPP。** 01 写「没核实」，03 只看到摘要。**02 有社区 wiki 的现行页面作依据，采用 02：现在是 Mono。**

**Hyper Light Drifter 的帧率。** 04 写「原版锁 30 帧是旧印象，没核实」。**02 有报道佐证**：官方 2016 年 9 月底才放出 60 帧测试补丁。采用 02。

**Eastward 的引擎。** 04 写「自研引擎」，02 写「MOAI + Lua」。两者不矛盾：自研的 Gii 套在 MOAI 上。**02 更具体，有采访来源。**

**要不要往游戏里装加载器读实时数值。** 这是建议上的分歧。01 认为 BepInEx + 读值对打击感帮助高；03 认为录像和抓帧就够；02 不建议注入进程的工具。

我的取舍：BepInEx 5 是这几款游戏的社区 mod 本来就在用的加载器，和对付保护的调试器不是一类；但它要往游戏目录放东西，读值的桥（UnityExplorerMCP）只有 1 星。所以**排在录像和静态读表之后**，只在某个数值两条路都定不下来时再用，放在第二批下载里。

**RenderDoc 的来源和许可。** 03 写「没核实」，**04 查到了**：v1.47，MIT。采用 04。

**Il2CppDumper 还能不能用。** 03 把它当老路线列着；**01 有 API 数据**：最后发布是 2024-07，实际已停更，新版 Unity 用 Il2CppInspectorRedux。采用 01。对当前建议没有影响。

**下架清单截到哪天。** 03 说 10-19 之后没查到；**04 补到了** 11-19 的 Take-Two 通知。采用 04。

**几处日期本身有出入：**

- Celeste 网页移植被下架：跟踪页记 2026-10-14，另一篇报道的上下文像是 2025 年 10 月。原始通知没找到，**没法判定**；跟踪页有说明核实办法，略可信。不影响结论。
- 辐射同人重制：TheGamer 说收到了警告信，下架跟踪页没收这一例。两处口径不同。你 10 月记录里的「Bethesda」对应的是前者。
- ILSpy、Cpp2IL、RenderDoc 的发布页不显示年份，文中的 2026 都是推断。
- 比赛截止时间：itch 页面显示 12-01 21:37，GitHub 写 13:37 PST。应是同一时刻的两种写法〔推断〕，以工程规矩里的 16:37 美东为准。

---

## 5. 风险边界：下架全在公开分发，但多了两条教训

以下不是法律意见。

### 这波下架显示了什么

**被下架的全部是公开分发的东西。** 一个专门的跟踪页统计：2026-09-11 到 10-19 共 12 起，Activision 5 起，Mojang / Microsoft 2 起，Maddy Makes Games、Rockstar、SEGA、SNK 和一个未具名方各 1 起；有记录的 9 个项目，中位在线 29 天〔第三方汇总〕([portedgames](https://portedgames.com/takedowns/))。对象是可玩的移植版、反编译出来的代码、或游戏数据。没有一例是因为私下研究，或因为发表自己写的笔记。

**教训一：不带原版素材也会被发函。** 一个浏览器里可玩的辐射同人重制，作者称没用原版贴图和声音，东西都是代码生成的，仍收到 Bethesda 的警告信后关停〔第三方报道〕([TheGamer](https://www.thegamer.com/ai-vibecoded-decompilations-takedown-fallout-mw2-dmca/))。

**教训二：「请自备游戏文件」挡不住。** GitHub 在 11-18 公示了 Take-Two 针对四个 GTA V 移植项目及其全部分叉的通知。其中只有一个被指直接放了完整游戏，其余只是提供构建流程，或教用户自备文件。Take-Two 的立场是，这类声明并不自动免除开发者的间接侵权责任〔第三方报道〕([TorrentFreak](https://torrentfreak.com/take-two-targets-hundreds-of-gta-v-mobile-ports-on-github-ahead-of-gta-vi-launch/))。

**独立开发商也会发通知**，不只是大厂：Celeste 的网页移植被点名的是仓库里的游戏数据（[portedgames](https://portedgames.com/takedowns/)）。

**Claude Code 自己多了一条限制。** XDA 在 2026-10-30 报道，Claude Code v2.1.314 里有一条远程下发的指令，其中一句是 "Don't build a recreation of a specific existing game."。XDA 实测：模型拒绝复刻某款具体游戏，但愿意帮忙做反编译，并自己区分了「逆向」和「复刻」〔第三方实测〕([XDA](https://www.xda-developers.com/anthropic-testing-potential-crackdown-on-vibe-coded-ports-of-existing-games/))。指令覆盖多广不清楚，Anthropic 没有回应。

**法律上有两个不能指望的东西。** 多数用户协议笼统禁止逆向工程，而美国有判例认可这种条款可以被执行〔作者公开〕([EFF 逆向工程 FAQ](https://www.eff.org/issues/coders/reverse-engineering-faq))。「AI 净室」还没有任何判例背书〔仅摘要〕([Bean Kinney 评论](https://www.beankinney.com/news-and-insights/blogs/512000-lines-one-night-zero-permission-the-claude-code-leak-and-the-legal-crisis-of-ai-clean-rooms/))。读写分离的实际价值是防止逐字照搬，不是免责。

### 什么仍然安全

按风险从低到高〔全部是推断〕：

1. **明确安全**：读开发者公开的文章、演讲、源码（按它的许可）；录自己买的游戏自用；从录像里量时间和位移；用自己的话写笔记；按笔记从零实现。「量出来的时长是事实，不是受保护的表达」是通行常识，这轮没专门找出处核实。
2. **低风险，有不确定**：抓帧看绘制顺序、放慢单机游戏。不绕保护、不分发；不确定点在用户协议。抓帧时能导出别人的贴图，只看不留。各款游戏的用户协议这轮没逐个读。
3. **我们的基线做法**（反编译自己买的单机、产物放工程外、只留笔记）：和第 2 档同类。
4. **明确有风险**：公开任何从别人游戏里拿出来的东西；公开一个认得出是某款游戏的复刻，哪怕素材全是自己生成的；绕 DRM、反作弊；碰联机。

### 建议补进规矩的三条（提议，等你点头）

- **只学通用做法和数值量级，不做某一款游戏的可辨认复刻**，不沿用别人的角色、名字、关卡。
- **比赛仓库是公开的**：录像、抓帧文件、重建的精灵表、反编译产物，一律放工程目录外，包括放在 `review/` 里给你看的样张。只有自己写的笔记进 `_reference/`，继续不进 git。
- **派活的措辞**写「研究 / 测量某个机制，用于我们的原创游戏」，不写「把某游戏的某某复刻出来」。这本来就是事实，也避免被那条新指令误拒。

### 工具链自身的风险

- **用带安全修复的版本。** GDRE Tools 必须 ≥ 2.6.4（旧版加载资源时会执行内嵌脚本），wakaru 必须 ≥ 1.16.0（修了把文件写到目录外的漏洞）〔作者公开〕([GDRE Releases](https://github.com/GDRETools/gdsdecomp/releases)、[wakaru](https://github.com/pionxzh/wakaru))。对自动跑的代理，这是实打实的风险。
- **仿名仓库已经出现。** 有一个名字只和 Cpp2IL 差大小写、自称能还原完整逻辑的仓库，现在已是 404；Rewind 有一个 0 星的分叉在自己发二进制。只用有源码、有历史的原仓库。
- **GitHub 上搜游戏名会搜出零星、无源码的「Cheats / Trainer」仓库**，一律不碰。
- **调研中有一次提示注入**（笔记 02 记录）。抓 tcrf.net 的 Hyper Light Drifter 页面时，返回的不是游戏资料，而是一段冲着 AI 写的指令（转钱、写文件之类）；调研员没有采用，也没有照做。以后自动抓网页、处理别人游戏里的文件，内容一律只当数据看。

---

## 6. 给 AI 的五条规矩（只写笔记里有依据的）

这些不需要下载。建议写成我们自己的一个拆解技能，让它在子代理里跑，脚本负责执行工具，子代理只交回一页笔记〔推断〕。官方文档支持这种写法：技能可以在子代理里运行，脚本是被执行而不是被读进上下文〔作者公开〕([Claude Code Skills 文档](https://code.claude.com/docs/en/skills))。

**一、任务切小。** 每个机制一个子任务，只读相关的几个文件，主对话不读反编译代码。一手经验是：从大目录根部启动会在「到处看看」上烧掉很多 token；硬塞给代理的上下文会被无视，按需取才有效〔第三方实测〕([Chris Lewis 2025](https://blog.chrislewis.au/using-coding-agents-to-decompile-nintendo-64-games/))。官方建议子代理只交回 1,000~2,000 token 的浓缩结果，文件用搜索现查现读，不建索引〔作者公开〕([Anthropic](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents))。

**二、先画地图再深入。** 每款游戏先写一页：哪些文件管动画、管打击、管光照。有了地图再按机制派活〔第三方教程，作者自己那次还没跑完〕([AI for Mortals](https://www.aiformortals.co/blog/decompile-games-with-ai))。

**三、每个数字带出处。** 写明「来自哪个文件的哪个字段」或「哪段录像的第几帧」，没有出处的一律标「猜的」〔推断〕。依据是：没有对比工具时，代理经常自称做对了其实没有〔第三方实测〕([Mizuchi 基准](https://gambiconf.substack.com/p/can-llms-really-do-matching-decompilation))；算术和记账也不可靠，所以抽数值用脚本，不让模型读了转述。

**四、同一种失败三次就停。** 同一基准里，近一半的成功出在第一次尝试，第 3 次以后还能成功的概率掉到约四分之一〔第三方实测〕([Mizuchi 基准](https://gambiconf.substack.com/p/can-llms-really-do-matching-decompilation))。另一份一手经验是给每个任务定明确的截止时间〔第三方实测〕([Chris Lewis 2026](https://blog.chrislewis.au/decompiling-a-nintendo-64-game-in-84-days/))。

**五、读和写分两个会话。** 读的一方只对反编译目录有读权限，只能往 `_reference/` 写笔记；实现的会话不接触反编译目录，只读笔记〔推断〕。现在是同一个 AI 读完再写，靠自觉；分开后逐字照搬在机制上就不会发生。

**一条提醒：这些经验几乎全来自「匹配反编译」。** 那种任务有编译器当裁判。学设计没有这种硬裁判，「代理自称搞懂了」更不可信〔推断〕。这也是为什么第 2 节的录像校准不能省：它就是我们自己造的裁判。「学设计」场景下的幻觉率，这轮没找到任何量化数据。

---

## 7. 下载清单：全部要先问

### 第一批（对应前面第 2~5 项）

- **ilspycmd 11.2**
  来源：https://www.nuget.org/packages/ilspycmd （`dotnet tool update --global ilspycmd`）
  大小：没核实。许可证：MIT（凭背景知识，这轮没核实）。
  备注：需要 .NET SDK ≥ 10.0.100，本机版本低的话还得先升 SDK。

- **Python 包：opencv-python、numpy、Pillow、imagehash**
  来源：PyPI。大小和许可证：没核实。
  备注：量震屏、裁剪、去重用。本机可能已有一部分。

- **RenderDoc v1.47**
  来源：https://renderdoc.org/ （发布页 https://github.com/baldurk/renderdoc/releases ）
  大小：没核实。许可证：MIT。
  备注：抓 Unity 参考游戏的一帧；第一次要人在界面里点。

- **Spector.js**
  来源：https://github.com/BabylonJS/Spector.js （npm `spectorjs` 或 CDN 脚本）
  大小：没核实。许可证：MIT。最新版本号和日期没核实。
  备注：只进开发环境，不进发布包。

- **UndertaleModTool 命令行版 `UTMT_CLI_v0.9.2.0-Windows.zip`**
  来源：https://github.com/UnderminersTeam/UndertaleModTool/releases
  大小：62,585,935 字节（约 62.6 MB）。许可证：GPL-3.0。
  备注：只当工具用，不把它的代码放进我们仓库。

- **eastward.js 1.0.2（npm 包）**
  来源：https://github.com/VriskaSerket51/eastward.js ｜ https://registry.npmjs.org/eastward.js
  大小：没查到。许可证：GitHub 页显示 MIT，npm 登记的旧版本写 GPL-3.0-only，两处不一致。
  备注：需要 Node 24+；装包时会编译原生模块 `node-luajit-decompiler`。

### 第二批（视情况再下）

- **UnityPy 1.25.4** — https://pypi.org/project/UnityPy/ — 大小没核实 — MIT（凭背景知识，没核实）。只想把某类配置倒成 JSON、不导整个工程时用。它对动画剪辑的处理**没核实**，不替代 AssetRipper。
- **BepInEx 5.4.23.6** — https://github.com/BepInEx/BepInEx/releases — 大小没核实 — LGPL-2.1（凭背景知识，没核实）。要放进游戏目录，先备份；只用于单机。
- **读实时数值的办法，三选一**：UnityExplorer（yukieiji 分支）4.13.6 — https://github.com/yukieiji/UnityExplorer/releases — 许可证没核实，游戏内界面，你自己看用；UnityExplorerMCP 1.3.1 — https://github.com/OmaruKoma/UnityExplorerMCP — MIT，很新、1 星，要开只读预设；或者自己写一个只往日志写值的小插件（不用下载，最稳，是提议）。
- **renderdog-mcp** — https://github.com/Latias94/renderdog — MIT 或 Apache-2.0 — 还需要 Rust 工具链。6 星，等 RenderDoc 手动跑通再说。
- **EastwardPacker（源码，自己编译）** — https://github.com/VriskaSerket51/EastwardPacker — GPL-3.0 — 需要 .NET 10 SDK。eastward.js 不行时的备选。
- **Hyper Light Drifter 2016-08 旧版** — Steam 控制台 `download_depot 257850 257851 2557763276340557312`，方法出自 https://github.com/gmacro7/hld-vita — 校验文件约 612 MB，整体多大没查到。**只能你本人做**；清单号只有一个来源。
- **Core Keeper Mod SDK** — https://github.com/Pugstorm/CoreKeeperModSDK （地址来自镜像页，没直接核实）— 大小、许可没核实，要读条款。
- **OBS Studio 33.0.3** — https://obsproject.com/ — 大小、许可没核实（开源）。只在 ffmpeg 抓不到独占全屏游戏时才装。
- **GDRE Tools v2.7.4** — https://github.com/GDRETools/gdsdecomp/releases — 42,626,001 字节（约 42.6 MB）— MIT。遇到 Godot 游戏再下，必须 ≥ 2.6.4。
- **wakaru** — https://github.com/pionxzh/wakaru — Apache-2.0。遇到想学的网页游戏再用，`npx` 临时拉取，必须 ≥ 1.16.0。
- **Cheat Engine 7.7** — https://www.cheatengine.org/ — 许可没核实。不建议先装；安装器是否带捆绑软件**没核实**。

### 第三批（确认有 IL2CPP 游戏、且数值写死在代码里才需要）

建议顺序〔推断〕：先照常用 AssetRipper 拿预制体和动画数据（不受 IL2CPP 影响）→ 真要读逻辑时再往下走。任何一条都要先在有 Mono 对照的小样本上验过再信。

- **Rewind 0.1.123（便携包）** — https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler/releases — 73,441,466 字节（约 70 MB）— Apache-2.0。未签名、会自动更新（要关）；只下原仓库的。
- **Cpp2IL** — https://github.com/SamboyCoding/Cpp2IL/releases — 大小、许可没核实。作者自己说输出还很乱。
- **Il2CppInspectorRedux** — https://github.com/LukeFZ/Il2CppInspectorRedux — AGPL-3.0。只出签名和地址，不恢复逻辑。
- **Ghidra + JDK + GhidraMCP 2.0** — https://github.com/LaurieWired/GhidraMCP — GhidraMCP 是 Apache-2.0；Ghidra 和 JDK 的来源、大小、许可这轮没查。上手成本是全清单最高的。
- **il2cpp-to-csharp-skill** — https://github.com/MetaMikuAI/il2cpp-to-csharp-skill — MIT。逐函数还原，依赖 Ghidra 或 IDA Pro。
- **BepInEx 6 每日构建 #793** — https://builds.bepinex.dev/projects/bepinex_be — 只有 IL2CPP 游戏才需要。

### 不用下载的

- 读公开资料：Celeste 的 `Player.cs`、Graveyard Keeper 一代的图形文章、Eastward 访谈、Eiserloh 和 Vlambeer 的演讲。
- ffmpeg（已装 9.0.2）：录屏、拆帧、定格检测、亮度统计、拼图。
- 自写脚本：动画表、状态机表、打击感字段表。
- 自己的拆解技能和第 6 节的规矩。
- 按文件名认引擎。
- AssetRipper 2.0.0（已有）的 `/Export/PrimaryContent` 和本机接口文档页。

---

## 8. 影响建议的「没核实」

**总的一条：所有工具都没运行过，所有命令都没实测。** 第一次用时按各节的「怎么检查做对了」验证。

关于参考游戏：

- Children of Morta、Enter the Gungeon、Graveyard Keeper 2 是 Mono，属于推断或仅摘要。看安装目录即可确认。
- 四款 Unity 游戏用不用 Unity 自带动画系统，没核实。这决定 `.anim` 里有没有数据。
- Hyper Light Drifter 当前版是原生编译，只有单一来源；它用 GameMaker 哪一代、是不是 D3D9，没核实。
- Eastward 的着色器和动画时长能不能导出、用什么图形接口，没核实。
- 各款游戏的用户协议里关于逆向和调试工具的措辞，没逐个读。

关于方法：

- `.anim` / `.controller` 的字段名来自通用知识，没对真实文件核对。
- RenderDoc 能不能抓到这几款零售版游戏，没有任何第三方实测；哪些游戏会拦注入，没有可靠清单。
- ffmpeg 按窗口抓的 `gfxcapture` 的选项、能不能抓独占全屏，没核实。
- 录像量出来的帧数受补帧影响，没在我们自己的游戏上校准前不能信。
- AssetRipper 免费版对着色器具体输出什么、付费版价格，没核实。
- UnityPy 对动画剪辑的处理，没核实。
- 读实时数值的几个桥在这几款游戏的 Unity 版本上能不能用，没核实。
- IL2CPP 方法体恢复的质量，只有作者自己的说法。

关于清单本身：

- 多数下载包的大小没核实；ilspycmd、UnityPy、BepInEx 的许可证是凭背景知识写的；标「没核实」的都要在真下载前去发布页再确认一次。
- 多处发布日期的年份是推断。

---

## 结论

这次调研改变的不是工具，而是「拿什么当证据」。两个月前的做法是读代码、写笔记，对错靠 AI 自己判断。这一波公开的一手经验说明，代理读得再像样也需要一个不靠它自己的裁判。对我们来说，这个裁判就是一条在自己游戏上校准过的录像测量流水线：它既能量别人的游戏，也能核对从代码和数据里读出来的数。

需要你定的只有一件事：**批不批第一批下载**。不批也能开工，第 1、2、3 项和规矩都不需要下载。离比赛截止（12-01）还有 6 天，建议的先后是〔提议〕：先读公开资料拿到三份第一版假设，再在我们自己的游戏上校准录像流水线，然后拆 Children of Morta。抓帧和两款非 Unity 游戏的解包，按剩余时间决定做不做。
