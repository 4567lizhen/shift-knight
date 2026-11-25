# Unity 拆解工具现状（截至 2026-11-25）

范围：拆 Unity 游戏（Mono 和 IL2CPP）给 AI 代理读代码、动画数据、预制体 / ScriptableObject 数值、着色器和光照。只调研，没有下载、安装、运行任何工具。
证据等级：**作者公开**（仓库 README / 发布说明 / 源码 / GitHub API）、**第三方实测**、**仅摘要**（只看到搜索结果摘要，没打开仓库）、**推断**。星标、下载量都是 2026-11-25 当天页面或 API 上的数。
一句话结论：**基线那两件工具没有被取代**。AssetRipper 仍是 2.0.0（没有新版），ilspycmd 有 11.2 小升级。真正新的东西在三处：IL2CPP 方法体恢复出现了一个 11 月才建的新工具（只有作者自测数据）、运行时观察有了能让代理直接调用的 MCP 桥、以及一批给 Claude Code 用的逆向技能包。

---

## 1. AssetRipper：最新版本、2.0.0 之后变了什么、已知限制

### Takeaway
最新正式版仍是 **2.0.0（2026-08-24）**，就是我们基线用的那版，两个月里没有新发布；主干还在天天提交，11-20 加了一个内置 MCP 端点（目前只有两个只读小工具，还没进正式版）。着色器反编译和 IL2CPP 代码恢复都只在付费版里，且标着实验性。

### Cited Findings
- 最新发布 2.0.0，发布时间 2026-08-24T19:29:27Z；Windows x64 包 `AssetRipper_win_x64.zip` 44,439,367 字节，下载 172,106 次。之前是 1.3.14（2026-04-25）、1.3.12（2026-03-19）、1.3.11（2026-02-27）、1.3.10（2026-01-27）。（作者公开）— [GitHub API releases](https://api.github.com/repos/AssetRipper/AssetRipper/releases?per_page=5)
- 2.0.0 相对 1.3.x 的主要变化：支持读 `[SerializeReference]` 字段；重构 AnimatorController 处理（更快更省）；贴图导出、绑定缓存、音频内存的性能改进；C# 13~15 反编译支持、混淆代码处理更好；拆分 / 共享资产文件加载更稳；Unix 平台改用 tar 包。（作者公开）— [Releases 页](https://github.com/AssetRipper/AssetRipper/releases)
- 2.0.0 的付费版条目：着色器反编译支持 pass 里的变量名、按关键字分组输出、加 tier 支持、支持 OpenGL 反编译、缓存转译结果减少重复工作。（作者公开）— [GitHub API releases](https://api.github.com/repos/AssetRipper/AssetRipper/releases?per_page=5)
- 和动画有关的历史修复：1.3.5 修 AnimatorController 恢复；1.3.8 修动画 PPtr 关键帧（换图帧动画用的就是这种关键帧）；1.3.10 改进 MonoBehaviour 基类字段反序列化。（作者公开）— [Releases 页](https://github.com/AssetRipper/AssetRipper/releases)
- 1.3.8（2025-12-15）修了一个安全洞：恶意 AssetBundle 路径可导致远程代码执行；同版把启动参数改成 `--headless`。（作者公开）— [Releases 页](https://github.com/AssetRipper/AssetRipper/releases)
- 2.0.0 之后主干的提交（最近一次 2026-11-21）：升到 .NET 11（11-10）、网格版本转换、ASTC HDR 贴图、主内容导出时遵守「不可读资产」设置（11-16）、**加 MCP 服务器（11-20）**。（作者公开）— [GitHub API commits](https://api.github.com/repos/AssetRipper/AssetRipper/commits?per_page=30)
- 那个 MCP 提交：在网页界面进程里加了无状态 HTTP MCP 端点 `/mcp`，用 `ModelContextProtocol.AspNetCore` 2.4.0，目前只暴露两个只读工具 `GetVersion` 和 `IsPremiumEdition`，共 24 行改动。（作者公开）— [commit 7f61efa](https://github.com/AssetRipper/AssetRipper/commit/7f61eface64acc0545bf5e7b61882518652de138)
- 源码里的 HTTP 路由（主干）：POST `/LoadFile`、`/LoadFolder`、`/Export/UnityProject`、`/Export/PrimaryContent`、`/Reset`、`/Settings/Update`；GET `/Settings/Edit`、`/IO/File/Exists`、`/IO/Directory/Exists`、`/IO/Directory/Empty`（查询参数 `Path`）；另有 OpenAPI 文档和 Swagger UI，以及按资产取图片 / 音频 / 模型 / Json / Yaml / 文本的 GET 接口。启动参数对象有 `Port`、`Headless`、`Log`、`LogPath`，监听 `http://127.0.0.1:{port}`。（作者公开）— [WebApplicationLauncher.cs](https://raw.githubusercontent.com/AssetRipper/AssetRipper/master/Source/AssetRipper.GUI.Web/WebApplicationLauncher.cs)
- 支持的 Unity 版本：3.5.0 到 6000.4.X；许可证 GPL-3.0。（作者公开）— [README](https://raw.githubusercontent.com/AssetRipper/AssetRipper/master/README.md)
- 付费版七项功能：静态网格拆分、**着色器反编译（实验性；Vulkan 着色器任何平台可反编译，DirectX 着色器只能在 Windows 上反编译；会有导出报错和编辑器里编译报错）**、预制体还原（把被内联的预制体找回来，默认关）、**传统 IL2CPP 分析（实验性，脚本内容级别 3；作者自己估计 x86 游戏上成功率是方法数的 10%~20%，其他平台更低）**、资产去重、自定义包导出、资产路径覆盖。（作者公开）— [Premium Features 文档](https://assetripper.github.io/AssetRipper/articles/PremiumFeatures.html)
- 第三方包了一层命令行的 `AssetRipper-CLI`：`arc inspect <path>`、`arc analyze <path> --report out.json`、`arc export <path> --output <dir> --profile <name>`（档位里有 `sprites`、`ui`、`characters`、`full-project` 等）、`arc report <artifact.json>`；导出时写 `export-manifest.json`、`failed-assets.json` 等清单；要 .NET SDK 10 自己编译；GPL-3.0；档位筛选是启发式的，会漏会多。（作者公开；版本和更新日期没核实）— [AssetRipper-CLI README](https://raw.githubusercontent.com/MeikoMei16/AssetRipper-CLI/main/README.en.md)

### Inferences
- 我们基线的 AssetRipper 2.0.0 **就是最新版，不用换**。要盯的是下一个正式版：主干已经升 .NET 11 并加了 `/mcp`，说明作者在往「代理直接调用」的方向走，但现在那两个工具对我们没用。（推断）
- 我们只用了 `/Export/UnityProject`。同一套接口里还有 `/Export/PrimaryContent`（导出成通用格式，贴图直接是图片），想快速看精灵图时比整工程导出省事。（推断，没实测）
- 学暗场景光照如果要读着色器源码，免费版拿不到可读的着色器代码，只能上付费版或者改走运行时抓帧。免费版对着色器具体输出什么，这轮没核实。（推断）
- 游戏如果用 Addressables，资源包在 `StreamingAssets/aa/` 下，用 `/LoadFolder` 指整个游戏目录应该能一起读进来；发布说明里没有专门提 Addressables。（推断，没核实）

### Gaps
- `/LoadFolder` 等接口的表单字段名、OpenAPI 文档的确切路径：源码里是常量引用，这轮没看到字面值。基线已经在用，按现有写法即可；想确认就在本机无头实例上打开 Swagger 页面看。
- 付费版价格和获取方式：只在搜索摘要里看到「Patreon 付费档位可得」，没核实价格。
- 精灵图集切片、AnimationClip 导出质量的第三方实测，这轮没找到 2026 年的。

---

## 2. C# 反编译器：ILSpy / ilspycmd、dnSpyEx、其他

### Takeaway
**ilspycmd 升到 11.2（10 月 27 日）值得做**：Windows x64 现在是原生 AOT 包，作者基准里每次调用耗时降到原来的 1/4~1/7，这让代理可以「按类型、按成员一条条问」而不是一次倒出整个工程。dnSpyEx 6.6.0 是界面工具，对代理没有优势。

### Cited Findings
- ILSpy 11.2（10 月 27 日，标 Latest）：ilspycmd 提供 win-x64 / linux-x64 原生 AOT 包，页面基准称每次调用耗时低 4~7 倍；加跨平台 PDB 导出；修了混淆代码上的异常、`?.` 链里的 `GetValueOrDefault()`、`await` 操作数、`nint` 条件等反编译问题。11.1 是 9 月 23 日（C# 14 `field` 关键字、隐式 span 转换、嵌套条件还原成 if-else）。11.0 是 8 月 12 日（界面从 WPF 换到 Avalonia；ilspycmd 加 `--member`、`-t` 模糊匹配类型名、`--dump-table`）。页面不显示年份，按我们基线「两个月前是 11.1」推断是 2026 年。（作者公开；年份为推断）— [ILSpy Releases](https://github.com/icsharpcode/ILSpy/releases)
- 安装：`dotnet tool install --global ilspycmd`；安装或更新要求 .NET SDK 10.0.100 以上；`ilspycmd` 包是指针包，按平台自动选 `ilspycmd.win-x64`（原生 AOT，启动快、不需要 .NET 运行时）。（作者公开）— [ilspycmd README](https://github.com/icsharpcode/ILSpy/blob/master/ICSharpCode.ILSpyCmd/README.md)
- 选项：`-o` 输出目录（不给就打到标准输出）；`-p` 导出可编译工程（需要 `-o`）；`--nested-directories` 按命名空间分目录；`-t` 指定完整类型名；`-m` 指定单个成员（XML 文档 ID 或元数据 token）；`-l` 按种类列出（类 / 接口 / 结构 / 委托 / 枚举）；`-il` 看 IL；`-genpdb` 生成 PDB；`-usepdb` 用 PDB 里的变量名；`-lv` 指定 C# 版本；`-r` 依赖目录；`-ds` 设反编译器选项；`--no-dead-code`、`--no-dead-stores`；`--ignore-decompilation-errors` 部分失败也返回成功。（作者公开）— [ilspycmd README](https://github.com/icsharpcode/ILSpy/blob/master/ICSharpCode.ILSpyCmd/README.md)
- 官方示例：`ilspycmd sample.dll`（打到控制台）；`ilspycmd -p -o c:\decompiled sample.dll`（一类一文件的工程）；`ilspycmd --nested-directories -p -o c:\decompiled sample.dll`。（作者公开）— [ilspycmd README](https://github.com/icsharpcode/ILSpy/blob/master/ICSharpCode.ILSpyCmd/README.md)
- dnSpyEx v6.6.0（2026-06-20）：上一个正式版是 2024-06 的 6.5.1；新增字符串引用窗口、.NET 10 发行包、可导出 .slnx，`dnSpy.Console` 可导出 SDK 风格工程；README 说反编译用的是 ILSpy 引擎（没写是哪一版分支），调试 Unity 游戏还需要另一个仓库 dnSpy-Unity-mono。（作者公开）— [dnSpyEx releases API](https://api.github.com/repos/dnSpyEx/dnSpy/releases?per_page=3)、[dnSpyEx README](https://raw.githubusercontent.com/dnSpyEx/dnSpy/master/README.md)
- AssetRipper 自己也内嵌 ILSpy 反编译脚本，2.0.0 升了内嵌的 ILSpy 并支持到 C# 15。（作者公开）— [AssetRipper Releases](https://github.com/AssetRipper/AssetRipper/releases)
- 把 ILSpy 包成 MCP 的社区项目有好几个（NuGet 上的 ILSpyMcpServer 0.0.4、ILSpyMcp.Server 1.0.0；PyPI 上的 mcilspy、ilspy-mcp-server；SourceExplorerMcp；dnSpy-MCP 等），没有 ILSpy 官方出的。（仅摘要，维护状态没核实）— [NuGet ILSpyMcpServer](https://www.nuget.org/packages/ilspymcpserver)、[PyPI mcilspy](https://pypi.org/project/mcilspy/)、[PyPI ilspy-mcp-server](https://pypi.org/project/ilspy-mcp-server/)、[SourceExplorerMcp](https://github.com/DrBarnabus/SourceExplorerMcp)、[dnSpy-MCP](https://github.com/ZeraTS/dnSpy-MCP)

### Inferences
- 给 LLM 读，最好的形态仍是 ilspycmd 的工程导出（一类一文件、按命名空间分目录），代理用 Grep 找、用 Read 读。11.2 之后还多一种省上下文的用法：先 `ilspycmd -l c Assembly-CSharp.dll` 列类，再 `ilspycmd -t 命名空间.类名 Assembly-CSharp.dll` 只取一个类，或 `-m` 只取一个方法。（推断，命令由 README 的选项拼出，没实测）
- async / 协程（`IEnumerator` 状态机）的还原是 ILSpy 引擎默认行为；11.x 的发布说明一直在修 `await` 相关问题，说明这块在持续维护。dnSpyEx 用的是 ILSpy 引擎的分支，新语法支持不会比 ilspycmd 更新。（推断）
- 那些 ILSpy MCP 包装对 Claude Code 没有增量：它本来就能直接跑命令行。（推断）
- 怎么检查做对了：导出目录里类文件数量和 `ilspycmd -l c` 列出的类数量对得上；挑一个带协程的类看 `yield return` 是否还原，而不是一堆 `<>c__DisplayClass` 状态机类。

### Gaps
- ILSpy 发布页不显示年份；11.2 的 NuGet 包大小没核实。
- `dnSpy.Console` 的命令行写法在 README 里没有，没核实。
- 没找到 2026 年「ILSpy 对比其他反编译器给 LLM 读」的第三方实测。

---

## 3. IL2CPP：今天什么能恢复方法体

### Takeaway
说实话：**没有一个工具能把 IL2CPP 稳定地还原成可读 C#。** 成熟工具（Il2CppDumper、Il2CppInspectorRedux）只出签名和地址；能出方法体的有四条路，都不成熟——2026-11 新出的 Rewind（作者自测 62%~94%，无第三方验证）、Cpp2IL 开发分支（作者自己说输出很乱）、AssetRipper 付费版（10%~20%）、以及「Ghidra / IDA 反汇编 + 让 LLM 逐函数改写」的技能包（质量最高但一次一个函数）。

### Cited Findings

| 工具 | 最新状态 | 能拿到什么 | 证据 |
|---|---|---|---|
| Perfare/Il2CppDumper | 最后发布 v6.7.46（2024-07-06），最后推送 2024-08-18；9,695 星；158 个未关 issue | 签名、`dump.cs`、DummyDll、`script.json`；实际已停更 | 作者公开 — [repo API](https://api.github.com/repos/Perfare/Il2CppDumper)、[releases API](https://api.github.com/repos/Perfare/Il2CppDumper/releases?per_page=2) |
| LukeFZ/Il2CppInspectorRedux | 最后推送 2026-11-04；760 星；AGPL-3.0；元数据支持到 v110（Unity 6000.7 alpha） | C# 桩、IDA / Ghidra / Binary Ninja 脚本、.NET DLL 壳、C++ 脚手架、JSON 地址表；README 明说它不是反编译器，不恢复逻辑 | 作者公开 — [repo](https://github.com/LukeFZ/Il2CppInspectorRedux)、[repo API](https://api.github.com/repos/LukeFZ/Il2CppInspectorRedux) |
| SamboyCoding/Cpp2IL | 3.1k 星；最新里程碑 2022.1.0-pre-release.21（2 月 22 日，按内容推断是 2026）：加 ARM64 命令行构建、元数据 v35 / 38 / 39 / 104~106（到 6000.5 alpha）；开发分支最后提交 2026-09-12；2026-08 有一串「Decompiler:」提交（x86 除法 / 取模、返回寄存器、泛型字段偏移、icall 解析） | 分析默认关，`--output-as dll_il_recovery` 才开；流程是 汇编 → ISIL 中间表示 → 控制流图 → 生成 CIL 写进 DLL；README 原话 "pretty messy right now" | 作者公开 — [Releases](https://github.com/SamboyCoding/Cpp2IL/releases)、[README](https://github.com/SamboyCoding/Cpp2IL/blob/development/README.md)、[commits API](https://api.github.com/repos/SamboyCoding/Cpp2IL/commits?per_page=20) |
| AssetRipper 付费版「传统 IL2CPP 分析」 | 实验性 | 作者估计 x86 游戏上 10%~20% 的方法能恢复 | 作者公开 — [Premium Features](https://assetripper.github.io/AssetRipper/articles/PremiumFeatures.html) |
| **ratman-bit/Rewind-IL2CPP-Decompiler（2026-11 新）** | 仓库 2026-11-15 才建；39 星、3 fork、123 次提交；Apache-2.0；最新稳定版 v0.1.123（2026-11-18），便携包 `Rewind-main-Portable.zip` 73,441,466 字节、下载 40 次 | 重建 .NET 程序集并出 C# 源码；Windows x64 和 Android ARM64 有方法体，32 位只有签名加占位；元数据读 v24~39（实测过 27.1 / 31 / 31.1 / 39），**v104 以上（Unity 6.5+）不支持**；声明不做解密、内存转储、反作弊绕过 | 作者公开 — [repo](https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler)、[repo API](https://api.github.com/repos/ratman-bit/Rewind-IL2CPP-Decompiler)、[releases API](https://api.github.com/repos/ratman-bit/Rewind-IL2CPP-Decompiler/releases?per_page=4) |
| rkuhn153/il2cpp-decompiler | 2026-08-11 建，最后推送 2026-09-07；4 星、5 次提交；MIT；Rust；只支持 Windows x64；依赖 Il2CppDumper | 带 MCP：`load_project`、`search_symbols`、`get_class_info`、`decompile_method`（一次一个方法，出 C# 形状的代码）；作者自评状态是「勉强能用」，大方法会超时、有 goto 和空检查噪音 | 作者公开 — [repo](https://github.com/rkuhn153/il2cpp-decompiler)、[repo API](https://api.github.com/repos/rkuhn153/il2cpp-decompiler) |
| MetaMikuAI/il2cpp-to-csharp-skill | 2026-05-13 建，最后推送 2026-10-15；44 星；MIT | 代理技能，不是一键反编译：拿 Il2CppDumper 的 `script.json`、`stringliteral.json`、DummyDll，配 IDA Pro（要 IDA Pro MCP）或 Ghidra（界面或 `analyzeHeadless`），让代理把指定地址 / 函数名还原成 C#；示例输出标了 Codex、Copilot、Claude Code；自述输出只能当参考，要对照反编译结果核对 | 作者公开 — [repo](https://github.com/MetaMikuAI/il2cpp-to-csharp-skill)、[repo API](https://api.github.com/repos/MetaMikuAI/il2cpp-to-csharp-skill) |
| Heretek-RE/re-il2cpp（MCP） | 更新日期没核实 | 只读 `global-metadata.dat` 拿类 / 方法 / 字段名，明说不恢复源码；只支持元数据 v24~29（Unity 2019.4~2022.3） | 作者公开 — [Glama 页面](https://glama.ai/mcp/servers/Heretek-RE/re-il2cpp) |
| jakzo/Il2CppDecompiler | 日期没核实 | Ghidra 扩展，把反编译结果发给 GPT-4 改写成 C#，要 OpenAI 账号 | 仅摘要 — [repo](https://github.com/jakzo/Il2CppDecompiler) |

- Rewind 的命令行：`rewind info <input>`、`rewind dump <input> [-o <dir>]`（写 `dump.cs`）、`rewind decompile <input> [-o <dir>]`；输入可以是游戏目录、exe、`GameAssembly.dll`；选项有 `--assembly`、`--no-source`、`--state-machines`、`--signatures`、`--threads`、`--unity <version>`。（作者公开）— [Rewind repo](https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler)
- Rewind 的准确率全是作者自测：在带调试符号、有原始源码对照的测试游戏上，完整方法体约 94%，187 个可比方法里 176 个行为一致；**正式发布构建（Master build）恢复少得多，举的例子约 62%**；泛型方法、`try/catch/finally`、部分结构体处理不完整；测试游戏和对照数据没公开，结果无法复现。（作者公开）— [Rewind repo](https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler)
- Rewind 的安装包没有代码签名，程序启动时和每隔几小时会自动检查并后台下载更新（设置里能关）；有稳定和实验两条线，实验线的发布说明自己写着改动未必测过。（作者公开）— [Rewind repo](https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler)、[releases API](https://api.github.com/repos/ratman-bit/Rewind-IL2CPP-Decompiler/releases?per_page=4)
- 搜不到任何第三方对 Rewind 的评测或讨论帖。另有一个 `kudeed/Rewind-IL2CPP`，是它的 fork，2026-11-22 建、0 星，却自己在发二进制版本。（作者公开 + 搜索结果）— [kudeed repo API](https://api.github.com/repos/kudeed/Rewind-IL2CPP)
- 搜索结果里还有个 `syzozpro/Cpp2iL`（名字和 Cpp2IL 只差大小写，自称能还原完整逻辑），现在打开是 404。（仅摘要）— [原地址](https://github.com/syzozpro/Cpp2iL)
- Cpp2IL 的基本命令：`Cpp2IL-Win.exe --game-path=C:\Path\To\Your\Game`，输出到当前目录的 `cpp2il_out`；其他选项 `--output-as`、`--output-to`、`--list-output-formats`、`--use-processor`、`--exe-name`。（作者公开）— [Cpp2IL README](https://github.com/SamboyCoding/Cpp2IL/blob/development/README.md)
- Il2CppInspectorRedux 命令行开关：`-i` 二进制、`-m` 元数据、`-c` 出 C# 桩、`-p` 出反汇编器脚本、`-t Ghidra`（大小写敏感，默认 IDA）、`-d` 出 DLL 壳、`-h` 出 C++ 脚手架、`-o` 出 JSON、`--select-outputs` 只出选中的。（作者公开）— [Il2CppInspectorRedux repo](https://github.com/LukeFZ/Il2CppInspectorRedux)

### Inferences
- 基线的短板「IL2CPP 只有签名」**有了可试的新路，但没有可信的新答案**。Rewind 是这轮唯一「2026-09 以后才出现、且目标就是出可读 C#」的工具，可它才出现 10 天、单人匿名作者、数据不可复现、安装包不签名还会自动更新。要用就用便携包或自己从源码编译，并且先在一个我们已经有 Mono 版对照的小游戏上试，不能直接信结果。（推断）
- Cpp2IL 的状态有矛盾：2024-01 的发布说明说 `dll_il_recovery` 只是「空方法体」的别名，而现在开发分支 README 描述的是真的会生成 CIL，2026-08 还在修反编译器。哪一个构建里真的带方法体，要实测才知道；正式里程碑版（2026-02）大概率不带 8 月的改进。（推断）
- 质量最高的做法其实是「反汇编器 + LLM 逐函数改写」：Il2CppInspectorRedux 或 Il2CppDumper 出符号脚本 → Ghidra 无头反编译成 C 伪代码 → 代理对照 DummyDll 的类定义改写成 C#。代价是慢（一次一个函数）、要装 Ghidra、首次分析大文件很久。适合「只想弄清顿帧 / 震屏那几个函数」，不适合通读全游戏。（推断）
- 我们这次的参考游戏里有没有 IL2CPP 的还没核实；如果都是 Mono，这一整节可以先不动。判断方法：游戏目录里有 `GameAssembly.dll` + `il2cpp_data/Metadata/global-metadata.dat` 就是 IL2CPP，有 `<游戏>_Data/Managed/Assembly-CSharp.dll` 就是 Mono。（推断，属通用知识）
- `syzozpro/Cpp2iL` 这种「仿名 + 夸大描述 + 很快消失」的仓库是典型的钓鱼形态，以后搜到名字像知名工具的新仓库，先看建库时间、星标和有没有源码。（推断）

### Gaps
- Rewind、rkuhn153/il2cpp-decompiler、Cpp2IL 开发分支在真实商业游戏上的方法体质量：没有任何第三方实测，这轮也不允许我们自己跑。
- ningengit/il2cppStudio（搜索结果里自称开发中的 IL2CPP C# 反编译套件）没打开，状态没核实。
- Il2CppInterop 这轮没单独查：它是 BepInEx 6 / MelonLoader 用来在运行时调用 IL2CPP 类型的互操作层，不恢复方法体。（背景知识，没核实版本）

---

## 4. 资产层工具：AssetStudio 分支、UABEA、UnityPy、动画 / 图集 / 着色器

### Takeaway
要读 **AnimationClip 帧时间、Animator 状态机和过渡、预制体数值**，AssetRipper 导出的 Unity YAML 仍是最直接的（`.anim`、`.controller`、`.prefab`、`.asset` 都是文本）。值得加的是 **UnityPy 1.25.4**（Python，可写脚本，按需把某类对象倒成 JSON）；还在维护的 AssetStudio 分支是 **aelurum 的 AssetStudioMod v0.20.0（2026-11-01）**，有完整命令行。UABEA 系是界面工具，对代理没用。

### Cited Findings
- UnityPy 最新 1.25.4，2026-10-03 发布；Python ≥ 3.8；GitHub 上不发 release，版本看 PyPI。（作者公开）— [PyPI 页面](https://pypi.org/project/UnityPy/)、[PyPI JSON](https://pypi.org/pypi/UnityPy/json)
- UnityPy 用法：`env = UnityPy.load(路径)`（可以是文件或文件夹，文档提醒文件很多的文件夹别整个载入），`for obj in env.objects:` 遍历；Sprite 用 `sprite.image.save(path)`（会自动合并单独的透明通道图）；Texture2D 用 `tex.image.save(path)`；MonoBehaviour 用 `obj.parse_as_dict()` 转成字典再存 JSON（旧名 `read_typetree`）；缺类型树时装可选包 TypeTreeGeneratorAPI 从程序集生成；没有命令行，官方让拿 `UnityPy/tools/extractor.py` 当模板。README 里没有 AnimationClip、AnimatorController、Shader 的章节，也没写支持的 Unity 版本范围。（作者公开）— [PyPI 页面](https://pypi.org/project/UnityPy/)
- AssetStudioMod（aelurum/AssetStudio）v0.20.0，2026-11-01：Unity 6+ 支持改进（到 v7000.0）；命令行加 `--sprite-cropping`（保留精灵原始尺寸，默认开）、`--raw-array`、`--strip-path-prefix`、`--filter-exclude-mode`；加 JsonDump；修了 `--mode animator` 配 `--fbx-animation all` 时不导出 AnimationClip。上一版 v0.19.0 是 2025-09-04（加 Unity 6 支持和 animator 导出模式）。（作者公开）— [AssetStudio releases API](https://api.github.com/repos/aelurum/AssetStudio/releases?per_page=3)
- AssetStudioModCLI 用法：`AssetStudioModCLI <输入路径> [-m <模式>]`，模式有 `extract`、`export`（默认）、`exportRaw`、`dump`、`jsonDump`、`info`、`live2d`、`splitObjects`、`animator`；`-t` 选类型（`tex2d`、`sprite`、`textAsset`、`monoBehaviour`、`shader`、`audio`、`mesh` 等，逗号分隔不带空格）；`-g` 分组（`container` 默认、`type`、`sceneHierarchy` 等）；`-o` 输出目录；`--image-format png`；`--filter-by-name`、`--filter-with-regex`；`--unity-version 2022.3.2f1`。（作者公开）— [AssetStudioCLI ReadMe](https://github.com/aelurum/AssetStudio/blob/AssetStudioMod/AssetStudioCLI/ReadMe.md)
- UABEA（nesrak1）最后发布 v8，2024-11-03，发布说明里没有命令行批量导出；重写版 UABEANext 最后推送 2026-10-07，448 星，MIT，仍在开发。（作者公开）— [UABEA releases API](https://api.github.com/repos/nesrak1/UABEA/releases?per_page=3)、[UABEANext repo API](https://api.github.com/repos/nesrak1/UABEANext)
- Unity 官方的 UnityDataTools：命令行工具，`analyze`（把构建内容建成 SQLite 库）、`dump`（把序列化文件倒成可读文本）、`find-refs`（实验性，查引用链）、`archive`（查看 / 解包 Unity 归档）、`serialized-file`（看文件头、对象表、外部引用）；读 AssetBundle、Player 构建、Addressables 构建报告；843 星；每个发布带 Windows x64 自包含 zip。（作者公开；最新版本号和日期页面没显示，没核实）— [UnityDataTools repo](https://github.com/Unity-Technologies/UnityDataTools)
- 着色器：AssetRipper 的着色器反编译只在付费版，实验性。（作者公开）— [Premium Features](https://assetripper.github.io/AssetRipper/articles/PremiumFeatures.html)
- 换图帧动画在 Unity 里的存法：关键帧是「对象引用关键帧」，绑定到 SpriteRenderer 的 `m_Sprite`，每帧时间 = 帧序号 ÷ 剪辑帧率。（作者公开，Unity 文档）— [ObjectReferenceKeyframe 文档](https://docs.unity3d.com/ScriptReference/ObjectReferenceKeyframe.html)

### Inferences
- 学「每套动作几帧、每帧多久、怎么衔接」的读法：AssetRipper 导出工程后，`.anim` 里看 `m_SampleRate` 和 `m_PPtrCurves` 每个关键帧的 `time`（相邻差值就是该帧停多久）；`.controller` 里看状态、过渡的 `m_TransitionDuration`、`m_ExitTime`、`m_HasExitTime` 和条件参数。字段名来自 Unity 的 YAML 格式通用知识，这轮没拿真实文件核对。（推断）
- 很多 2D 游戏不用 Unity 自带动画，而是用第三方或自写的帧动画组件（数据在 MonoBehaviour / ScriptableObject 里：每个剪辑的帧率和帧列表）。这种情况下 `.anim` 是空的，要读的是那些组件的序列化数据（AssetRipper 导出的 YAML，或 UnityPy `parse_as_dict()` 出的 JSON）加上反编译出来的播放器代码。先看反编译代码里谁在换 `SpriteRenderer.sprite`，再决定读哪份数据。（推断）
- UnityPy 读 AnimationClip 只会得到原始的压缩轨道数据，不会像 AssetRipper 那样还原成可读曲线——这是我的背景知识，README 里没有这方面说明，**没核实**。所以动画这块 UnityPy 不替代 AssetRipper，它的价值在「不导整个工程，只把某一类 MonoBehaviour / 某几张精灵倒出来」。（推断）
- UnityDataTools 的文本 dump 依赖文件里带类型树；正式发布的 Player 构建通常不带，所以对拆别人的游戏用处有限，对 AssetBundle 好一些。页面没明说这条限制，没核实。（推断）
- AssetStudioMod 的 `animator` 模式是导出 FBX（面向 3D 骨骼动画），对 2D 像素游戏用处不大；它对我们的价值只是「一条命令把所有精灵切好导成 PNG」。（推断）
- Shader Graph 的节点图不会进游戏包，包里只有编译后的着色器变体，任何工具都拿不回节点图。（推断，属通用知识）

### Gaps
- AssetsTools.NET 的最新版本和日期这轮没查。
- 没找到专门把 `.anim` / `.controller` 转成帧时间表的现成工具；luckynee 的预制体解析 MCP 只说支持 `.prefab` 和 `.unity`（见第 7 节）。
- 精灵图集（SpriteAtlas）各工具切片质量的对比实测没找到。

---

## 5. 运行时观察：BepInEx、UnityExplorer、Runtime Unity Editor

### Takeaway
注入框架都还活着：**BepInEx 5.4.23.6（2026-10-23）** 管 Mono 游戏，IL2CPP 要用 BepInEx 6 的每日构建（#793，2026-11-05）。2026 年新出现的是**把运行时检查包成 MCP 的桥**（UnityExplorerMCP 等），代理可以直接读场景树、组件字段、截图、在游戏进程里跑 C#——正好补我们「没有运行时观察」的短板，但这些桥都很新、星标是个位数。

### Cited Findings
- BepInEx 5.4.23.6，2026-10-23（改进 macOS 兼容、Doorstop 升 4.6.0）；5.4.23.5，2026-02-08（修 Unity 2022.3.62f3 崩溃和 Unity 6 上的日志错误）。6.x 唯一带标签的仍是 6.0.0-pre.2（2024-08-27），IL2CPP 游戏走 CoreCLR，且不加载 BepInEx 5 的插件。（作者公开）— [BepInEx releases API](https://api.github.com/repos/BepInEx/BepInEx/releases?per_page=6)
- BepInEx 6 每日构建最新 #793，2026-11-05；有 Unity.Mono 和 Unity.IL2CPP 的 win-x64 包。（作者公开）— [BepInEx BE 构建页](https://builds.bepinex.dev/projects/bepinex_be)
- MelonLoader v0.7.3，2026-05-14（修 Unity 6000+ 支持）；v0.7.2，2026-03-03。（作者公开）— [MelonLoader releases API](https://api.github.com/repos/LavaGang/MelonLoader/releases?per_page=2)
- UnityExplorer 的在维护分支 yukieiji/UnityExplorer：v4.13.6，2026-04-30（修非图集精灵的检查）；每版 15 个包，覆盖 BepInEx 5 Mono、BepInEx 6 Mono / IL2CPP（含 CoreCLR）、MelonLoader、独立注入版。（作者公开）— [UnityExplorer releases API](https://api.github.com/repos/yukieiji/UnityExplorer/releases?per_page=3)
- RuntimeUnityEditor（ManlyMarco）v6.3.2.2，2026-10-24；v6.3.2.1，2026-10-06（修 REPL 访问私有类型）；有 BepInEx 5、BepInEx 6 IL2CPP 的包。（作者公开）— [RuntimeUnityEditor releases API](https://api.github.com/repos/ManlyMarco/RuntimeUnityEditor/releases?per_page=2)
- **OmaruKoma/UnityExplorerMCP**：2026-09-06 建，最后推送 2026-11-11，文档提到版本 1.3.1；1 星；MIT。结构是 Node.js MCP 服务器（默认 stdio，也可 `--transport http --port 8765`）+ 游戏内 BepInEx 插件（只监听 `127.0.0.1`，优先 12345 端口）。49 个工具，包括 `unity_hierarchy`、`unity_get_components`、`unity_get_field` / `unity_set_field`、`unity_find_objects_of_type`、`unity_snapshot_object` / `unity_diff_snapshot`、`unity_capture_screenshot`、`unity_execute_csharp`、`unity_tail_log`、方法追踪（只支持 Mono）。支持 BepInEx 5 / 6 和 MelonLoader 0.6+；实测过的组合是 IL2CPP + BepInEx 6（Unity 2022.3）、Mono + BepInEx 5.4（Unity 2019.4）。没有认证、只走本机回环；可用 `preset=read-only` 或 `MCP_ALLOW_*` 开关禁掉写入、调用、执行。（作者公开）— [UnityExplorerMCP repo](https://github.com/OmaruKoma/UnityExplorerMCP)、[repo API](https://api.github.com/repos/OmaruKoma/UnityExplorerMCP)
- UnityExplorerMCP 安装步骤：把对应加载器的 zip 解到 `<游戏目录>/BepInEx/plugins/`（DLL 和 `mcs.dll` 放一起）→ 启动游戏看日志里的桥启动行 → `npm ci --omit=dev` 后 `node dist/server.js` → 客户端里配一个 stdio 服务器，命令是 `node <仓库路径>/mcp-server/dist/server.js` → 调 `unity_capabilities` 验证。页面给了 Claude Desktop、Cursor 的配置示例，没有专门写 Claude Code 的。（作者公开）— [UnityExplorerMCP repo](https://github.com/OmaruKoma/UnityExplorerMCP)
- pokelege/Unity-Runtime-MCP：BepInEx 6 插件，只面向 IL2CPP 游戏，反射式工具加截图；2026-05-01 建，最后推送 2026-09-18；2 星。（作者公开）— [repo API](https://api.github.com/repos/pokelege/Unity-Runtime-MCP)、[repo](https://github.com/pokelege/Unity-Runtime-MCP)
- 同类还有 rkuhn153/bepinex-mcp（Mono + IL2CPP，带动态 Harmony 补丁和值监视）、qingxinzhu/MiniMCP（HTTP 服务加 MCP 桥）、unity-info-mcp（Python 服务器加游戏内桥）。（仅摘要，日期和维护状态没核实）— [bepinex-mcp](https://github.com/rkuhn153/bepinex-mcp/blob/main/README.md)、[MiniMCP](https://github.com/qingxinzhu/MiniMCP)

### Inferences
- 对我们最缺的「打击感数值」，运行时这条路的用法是：先从反编译代码里找到管顿帧 / 震屏 / 闪白的类和字段名，再在游戏运行时读这些字段的实时值、读 `Time.timeScale`、读 Animator 当前状态和归一化时间，和代码对照。UnityExplorerMCP 页面没提专门的 Animator 工具，但通用的属性读取和 `unity_execute_csharp` 应该够得着。（推断，没实测）
- 这些 MCP 桥都只有 1~2 星、几个月历史。更稳的备选是自己写一个十几行的 BepInEx 5 插件，每帧把要看的几个值写进日志文件，代理读文件——代码是我们自己的，没有第三方二进制风险。要不要这么做由他定。（推断，这是提议不是既定方案）
- 安全边界：这些工具要往游戏目录里放加载器和插件，只该用在自己买的单机游戏上，动手前备份游戏目录，用完可以删掉 `BepInEx` 文件夹和 `winhttp.dll` 还原；联机游戏、带反作弊的游戏不碰，不在范围内。桥本身没认证且能执行任意 C#，所以只在本机回环上用，并开只读预设。（推断 + 作者公开的安全说明）
- UnityExplorer 和 RuntimeUnityEditor 本体是游戏内界面，代理不能直接操作（除非走电脑操作点界面），它们适合他自己上手看；代理要自己跑就得用 MCP 桥或自写插件。（推断）

### Gaps
- sinai-dev 原版 UnityExplorer 的归档状态这轮没核实（背景知识是已归档，由 yukieiji 分支接手）。
- UnityExplorerMCP 没有任何第三方使用报告；发布日期和包大小没核实。
- 这些桥在我们具体那几款参考游戏的 Unity 版本上能不能用，没核实。
- 抓帧（RenderDoc 之类）看光照分层不在这份笔记范围内，应由管「运行时观察」的那份笔记覆盖。

---

## 6. 哪些能全程无界面、让代理自己跑

### Takeaway
能纯命令行 / 接口驱动的：**ilspycmd、AssetRipper（无头 HTTP）、UnityPy（Python 库）、AssetStudioModCLI、Cpp2IL、Il2CppInspectorRedux CLI、Rewind CLI、UnityDataTool、Ghidra 无头、UnityExplorerMCP**。必须点界面的：dnSpyEx、UABEA / UABEANext、UnityExplorer 本体、RuntimeUnityEditor、AssetRipper 付费功能的开关页（没核实是否能用 `/Settings/Update` 改）。

### Cited Findings

| 工具 | 调用方式（来自文档 / 源码） | 来源 |
|---|---|---|
| ilspycmd 11.2 | `dotnet tool install --global ilspycmd`；`ilspycmd --nested-directories -p -o <输出目录> <Assembly-CSharp.dll>`；单类 `-t <完整类型名>`；单成员 `-m <文档ID>`；列类 `-l c`；依赖目录 `-r <Managed 目录>` | [ilspycmd README](https://github.com/icsharpcode/ILSpy/blob/master/ICSharpCode.ILSpyCmd/README.md) |
| AssetRipper 2.0.0 | 启动参数含 `--headless` 和端口；POST `/LoadFolder` → POST `/Export/UnityProject` 或 `/Export/PrimaryContent`（表单带路径）→ POST `/Reset`；GET `/IO/Directory/Exists?Path=...` 可查目录 | [WebApplicationLauncher.cs](https://raw.githubusercontent.com/AssetRipper/AssetRipper/master/Source/AssetRipper.GUI.Web/WebApplicationLauncher.cs)、[Releases（1.3.8 改 `--headless`）](https://github.com/AssetRipper/AssetRipper/releases) |
| UnityPy 1.25.4 | Python 脚本：`UnityPy.load(path)` → `env.objects` → `obj.parse_as_dict()` / `sprite.image.save()` | [PyPI 页面](https://pypi.org/project/UnityPy/) |
| AssetStudioModCLI 0.20.0 | `AssetStudioModCLI <路径> -m info`；`AssetStudioModCLI <路径> -t tex2d,sprite,audio`；`-m jsonDump`；`-o <目录>`；`--filter-by-name` | [AssetStudioCLI ReadMe](https://github.com/aelurum/AssetStudio/blob/AssetStudioMod/AssetStudioCLI/ReadMe.md) |
| Cpp2IL | `Cpp2IL-Win.exe --game-path=<游戏目录>`，加 `--output-as dll_il_recovery --output-to <目录>` 开分析 | [Cpp2IL README](https://github.com/SamboyCoding/Cpp2IL/blob/development/README.md) |
| Il2CppInspectorRedux | 命令行开关 `-i`、`-m`、`-c`、`-p`、`-t Ghidra`、`-d`、`-o`、`--select-outputs` | [repo](https://github.com/LukeFZ/Il2CppInspectorRedux) |
| Rewind | `rewind info <输入>`；`rewind dump <输入> -o <目录>`；`rewind decompile <输入> -o <目录>` | [repo](https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler) |
| UnityDataTool | 子命令 `analyze`、`dump`、`archive`、`serialized-file`、`find-refs`（具体参数在它自己的命令行文档里，这轮没读） | [repo](https://github.com/Unity-Technologies/UnityDataTools) |
| il2cpp-to-csharp-skill（Ghidra 后端） | `python3 scripts/ghidra_query.py query --project-location <目录> --project-name game --program <二进制名> decompile name:<函数名>` | [repo](https://github.com/MetaMikuAI/il2cpp-to-csharp-skill) |
| UnityExplorerMCP | 游戏内插件 + `node <仓库>/mcp-server/dist/server.js`（stdio），或 `--transport http --port 8765` 走 `http://127.0.0.1:8765/mcp` | [repo](https://github.com/OmaruKoma/UnityExplorerMCP) |
| AssetRipper-CLI（第三方） | `arc inspect <path>`；`arc export <path> --output <dir> --profile sprites` | [README](https://raw.githubusercontent.com/MeikoMei16/AssetRipper-CLI/main/README.en.md) |

### Inferences
- 对 Claude Code 来说，「命令行工具 + 导出成文本文件」比「MCP 服务器」更实用：导出一次，之后全靠 Grep / Read，不占工具位、不用常驻进程。只有运行时观察这类必须和活进程对话的，MCP 才是必要的。（推断）
- 怎么检查做对了（通用）：每个导出步骤后查输出目录非空、文件数量级合理；AssetRipper 导出后在 `ExportedProject/Assets` 下应能搜到 `.anim`、`.controller`、`.prefab`；ilspycmd 导出后能搜到 `MonoBehaviour` 子类。（推断）

### Gaps
- AssetRipper 的设置（比如脚本内容级别、导出格式）能否完全靠 POST `/Settings/Update` 无界面改，表单字段没核实。
- dnSpy.Console 是否可用于批量导出，文档里没写，没核实。

---

## 7. 专门把游戏内部喂给 LLM 代理的工具和工作流

### Takeaway
还**没有**一个成熟的「Unity 游戏 → LLM 上下文」专用工具。现在有的是三类零散东西：给 Claude Code 的逆向技能包（最成形的是 65 星的 claude-reverse-engineering-skill）、把 Unity YAML 压缩后再给模型的小解析器、以及上面提到的各类 MCP 桥。它们做的事和我们基线流程基本一样，只是把步骤写成了技能。

### Cited Findings
- **EncidXVII/claude-reverse-engineering-skill**：65 星、10 fork、38 次提交；Apache-2.0；跨引擎的逆向技能，带纯标准库 Python 脚本（`triage.py` 识别文件类型，`app_inspect.py` 报告游戏引擎、版本、后端和代码在哪——点名了 Unity、Unreal、Godot）；安装：`/plugin marketplace add EncidXVII/claude-reverse-engineering-skill` 再 `/plugin install reverse-engineering@reverse-engineering-skill`，或把 `skills/reverse-engineering` 拷进 `~/.claude/skills/`；明确拒绝盗版、去 DRM、联机作弊。页面没给 Unity 专用命令，没提 GameMaker。（作者公开；最后提交日期没核实，搜索摘要显示近期有更新）— [repo](https://github.com/EncidXVII/claude-reverse-engineering-skill)
- wolf123450/decompileAgent：1 星、2 次提交；一个给代理用的逆向工作区，覆盖 Unity（Mono / IL2CPP）、Unreal、Godot、自研引擎；结构是 `CLAUDE.md` + 斜杠命令（`/decompile-managed`、`/extract-assets` 等）+ 五个角色提示词 + 每个游戏一个工作区目录 + 一个跨会话的 SQLite 知识库；Unity 部分列的工具就是 ilspycmd、Il2CppDumper、Il2CppInspector、UABEA、AssetRipper、UnityPy、Ghidra。（作者公开）— [repo](https://github.com/wolf123450/decompileAgent)
- trantung998/unity-apk-decompile：0 星、1 次提交；面向安卓 Unity 游戏的 Claude Code 技能，脚本包括无交互跑 Il2CppDumper、Ghidra 无头按正则挑函数反编译、`assetripper_export.py`（走 AssetRipper 的 HTTP 接口）、`unity_yaml.py`（读 Unity YAML 和 ScriptableObject）。（作者公开）— [repo](https://github.com/trantung998/unity-apk-decompile)
- luckynee/unity-prefab-parser-mcp：TypeScript，MIT，0 星；一个工具 `unity-parser_read_unity_file`，把 `.prefab` / `.unity` 解析成只留检查器可见内容的紧凑形式，自称省 70%~90% 上下文（举例约 25K → 2K token）；没提 `.anim`、`.controller`、`.asset`。（作者公开，数字是作者自称）— [LobeHub 页面](https://market.lobehub.com/s/plugins/luckynee-unity-prefab-parser-mcp)
- 其他搜到但没打开的：rehan-remade/universal-modder 的逆向技能（Unity IL2CPP 走 Cpp2IL / Il2CppDumper，资产走 UABEA / AssetRipper）、aaronontheweb/dotnet-skills 的 ilspy-decompile 技能（只包 ilspycmd）。（仅摘要）— [universal-modder SKILL.md](https://github.com/rehan-remade/universal-modder/blob/main/skills/reverse-engineering/SKILL.md)、[ilspy-decompile 技能页](https://skillselion.com/skills/aaronontheweb/dotnet-skills/ilspy-decompile)
- 搜「Unity MCP」出来的大多数（Unity 官方 MCP、IvanMurzak/Unity-MCP、各种 unity-mcp）都是**连 Unity 编辑器做自己项目**用的，不是拆别人游戏用的。（仅摘要）— [Unity 官方博客](https://unity.com/blog/mcp-servers-game-development)、[IvanMurzak/Unity-MCP](https://github.com/IvanMurzak/Unity-MCP)

### Inferences
- 这些技能包没有带来我们没有的工具，带来的是**组织方式**：先跑一个「识别引擎和后端」的分诊脚本、每个游戏一个固定结构的工作区、把读出来的结论存进可检索的知识库。我们的 `_reference/` 拆解笔记已经是这个思路；可以借的是「分诊脚本」这一步（Hyper Light Drifter、Eastward、Children of Morta 的引擎正好还没核实）。（推断）
- Unity YAML 很啰嗦（fileID、guid、默认值一大堆），直接喂给模型很费上下文。「先压缩再读」这个做法值得学，但那个现成的 MCP 不覆盖 `.anim` / `.controller`，我们最需要的恰好是这两种——更合适的是自己写个几十行的 Python 小脚本，把 `.anim` 转成「帧序号、精灵名、时刻、停留毫秒」的表，把 `.controller` 转成「状态、过渡、条件、时长」的表。（推断，是提议）
- 这类仓库星标都很低、更新也零散，拿来读思路可以，不要当依赖装。（推断）

### Gaps
- 没找到 2026-09 之后出现的、专门把 Unity 导出工程建索引给 LLM 的工具（比如导出成 Markdown / JSON 的索引器）。搜索词覆盖有限，不能断言不存在。
- EncidXVII 那个技能在 Unity 上具体调了哪些命令，要读它的 `SKILL.md` 才知道，这轮没读。

---

## 对照我们现在的做法

按「对这次要学的三样东西（角色动画、打击感数值、暗场景光照）的帮助 ÷ 上手成本」从高到低排。

### 该换的
1. **ilspycmd 11.1 → 11.2**。帮助：中（反编译结果基本一样，但单次调用快 4~7 倍，代理可以按类、按方法取，省上下文；另有几处反编译修复）。成本：很低，一条 `dotnet tool update --global ilspycmd`，前提是本机 .NET SDK ≥ 10.0.100。检查：`ilspycmd --version` 显示 11.2，对同一个 DLL 导出的类文件数和之前一致。

### 不用换的
2. **AssetRipper 留在 2.0.0**——它就是最新版。可以顺手多用两样已有的东西：`/Export/PrimaryContent`（快速拿图片形式的精灵）和本机的 Swagger 页（查全接口）。等下一个正式版出来再看 `/mcp` 里加了什么。

### 该加的
3. **两个自写小脚本（不用下载任何东西）**：把 AssetRipper 导出的 `.anim` 转成帧时间表、把 `.controller` 转成状态 / 过渡表。帮助：高，直接对着「每套动作几帧、每帧多久、怎么衔接」。成本：低。检查：挑一个动作，表里的总时长和游戏里录屏数帧对得上。（这是提议，等他点头）
4. **UnityPy 1.25.4**。帮助：中，适合「不导整个工程，只把某类 MonoBehaviour / ScriptableObject 倒成 JSON、把某几张精灵存成 PNG」，对读打击感数值配置有用；对 AnimationClip 帮助没核实。成本：低，`pip install UnityPy`。检查：倒出来的 JSON 字段和 AssetRipper 导出的同一对象 YAML 一致。
5. **运行时观察（BepInEx 5.4.23.6 + 一个读值的办法）**。帮助：高——补的是基线里完全没有的一条路，尤其是顿帧时长、震屏幅度这些「代码里算出来、静态文件里看不到」的值，以及验证我们对动画衔接的理解。成本：中，要往游戏目录放加载器（先备份），只用于单机游戏。读值的办法三选一：他自己用 UnityExplorer 界面看；代理用 UnityExplorerMCP（很新，1 星）；自写一个只往日志写值的小插件（最稳）。检查：读到的 `Time.timeScale` 在受击瞬间确实变化，且和反编译代码里的常量一致。
6. **引擎分诊这一步**：拆之前先判断是 Mono 还是 IL2CPP、是不是 Unity（看 `GameAssembly.dll` / `Managed/Assembly-CSharp.dll`）。不用装东西，写进流程即可。

### 遇到 IL2CPP 游戏才需要的（现在不装）
7. 顺序建议：先用 AssetRipper 2.0.0 照常拿预制体和动画数据（这部分不受 IL2CPP 影响）→ 真要读逻辑时，先试 **Rewind** 的便携包（新、无第三方验证、不支持 Unity 6.5+）→ 不行再试 **Cpp2IL** 开发构建的 `dll_il_recovery` → 只关心少数几个函数时用 **Ghidra 无头 + Il2CppInspectorRedux 符号 + il2cpp-to-csharp-skill** 逐函数还原。任何一条都要先在有 Mono 对照的小样本上验一遍再信。

### 不值得的
- **dnSpyEx、UABEA / UABEANext**：界面工具，代理跑不了，能力被 ilspycmd + AssetRipper 覆盖。
- **Il2CppDumper**：2024 年后停更，被 Il2CppInspectorRedux（支持到元数据 v110）取代；只有在别的工具点名要它的 `script.json` 时才需要。
- **ILSpy 的各种 MCP 包装**：Claude Code 直接跑命令行就行。
- **AssetStudioModCLI**：和 AssetRipper 重叠，只有「想一条命令把所有精灵切成 PNG」时才有点用。
- **AssetRipper 付费版**：唯一对我们有意义的是着色器反编译（学暗场景光照），但它是实验性的、价格没核实；先看运行时抓帧那条路够不够，再决定。
- **UnityDataTools**：对不带类型树的正式构建用处有限（没核实）。
- **现成的逆向技能包**（claude-reverse-engineering-skill 等）：读一遍它们的 `SKILL.md` 借思路就够，不必安装。

### 如果要用，需要新下载的东西（下载前先问他）

| 名字 | 来源 | 大小 | 许可证 | 备注 |
|---|---|---|---|---|
| ilspycmd 11.2 | https://www.nuget.org/packages/ilspycmd （`dotnet tool update -g ilspycmd`） | 没核实 | MIT（背景知识，这轮没核实） | 需要 .NET SDK ≥ 10.0.100；如果本机 SDK 版本低，还得先升 SDK |
| UnityPy 1.25.4 | https://pypi.org/project/UnityPy/ | 没核实 | MIT（背景知识，这轮没核实） | 可选附加包 TypeTreeGeneratorAPI |
| BepInEx 5.4.23.6 | https://github.com/BepInEx/BepInEx/releases | 没核实 | LGPL-2.1（背景知识，这轮没核实） | 放进游戏目录；只用于单机 |
| BepInEx 6 每日构建 #793 | https://builds.bepinex.dev/projects/bepinex_be | 没核实 | 同上 | 只有 IL2CPP 游戏才需要 |
| UnityExplorer（yukieiji）4.13.6 | https://github.com/yukieiji/UnityExplorer/releases | 没核实 | 没核实 | 游戏内界面，他自己看用 |
| RuntimeUnityEditor 6.3.2.2 | https://github.com/ManlyMarco/RuntimeUnityEditor/releases | 没核实 | 没核实 | 同上，二选一即可 |
| UnityExplorerMCP 1.3.1 | https://github.com/OmaruKoma/UnityExplorerMCP | 没核实 | MIT | 很新、1 星；还要 `npm ci` 拉 Node 依赖 |
| Rewind 0.1.123（便携包） | https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler/releases | 73,441,466 字节（约 70 MB） | Apache-2.0 | 11 月才出现、未签名、会自动更新（要关）；只下原仓库的，不下那个 0 星 fork |
| Cpp2IL（里程碑 pre-release.21 或开发构建） | https://github.com/SamboyCoding/Cpp2IL/releases | 没核实 | 没核实 | 只有 IL2CPP 游戏才需要 |
| Il2CppInspectorRedux | https://github.com/LukeFZ/Il2CppInspectorRedux | 没核实 | AGPL-3.0 | 发布页是空的，要从 CI 构建或源码拿 |
| Ghidra | 没核实（这轮没查官方下载页） | 没核实，体积大 | 没核实 | 只有走「逐函数还原」才需要；还要 Java 运行时 |
| il2cpp-to-csharp-skill | https://github.com/MetaMikuAI/il2cpp-to-csharp-skill | 很小（文本和脚本） | MIT | 依赖 Ghidra 或 IDA Pro |
| AssetStudioMod 0.20.0 | https://github.com/aelurum/AssetStudio/releases | 没核实 | 没核实 | 不建议装 |
| （已有）AssetRipper 2.0.0 | https://github.com/AssetRipper/AssetRipper/releases | 44,439,367 字节（win x64） | GPL-3.0 | 不用重新下 |

### 这份笔记没验证的地方（汇总）
- 所有工具都**没有运行过**；命令来自文档和源码，没实测。
- IL2CPP 方法体恢复的质量只有作者自己的说法，没有第三方数据。
- 那几款参考游戏各自是 Mono 还是 IL2CPP、用不用 Unity 自带动画系统，没核实——这决定第 3、4、5 节哪些用得上。
- UnityPy 对 AnimationClip 的处理、AssetRipper 免费版对着色器的输出、UnityDataTools 对无类型树构建的限制，都是背景知识，没核实。
- ILSpy、Cpp2IL 发布页不显示年份，年份是按上下文推断的。

### 来源清单
- https://github.com/AssetRipper/AssetRipper/releases
- https://api.github.com/repos/AssetRipper/AssetRipper/releases?per_page=5
- https://api.github.com/repos/AssetRipper/AssetRipper/commits?per_page=30
- https://github.com/AssetRipper/AssetRipper/commit/7f61eface64acc0545bf5e7b61882518652de138
- https://raw.githubusercontent.com/AssetRipper/AssetRipper/master/Source/AssetRipper.GUI.Web/WebApplicationLauncher.cs
- https://raw.githubusercontent.com/AssetRipper/AssetRipper/master/README.md
- https://assetripper.github.io/AssetRipper/articles/PremiumFeatures.html
- https://raw.githubusercontent.com/MeikoMei16/AssetRipper-CLI/main/README.en.md
- https://github.com/icsharpcode/ILSpy/releases
- https://github.com/icsharpcode/ILSpy/blob/master/ICSharpCode.ILSpyCmd/README.md
- https://api.github.com/repos/dnSpyEx/dnSpy/releases?per_page=3
- https://raw.githubusercontent.com/dnSpyEx/dnSpy/master/README.md
- https://www.nuget.org/packages/ilspymcpserver ｜ https://pypi.org/project/mcilspy/ ｜ https://pypi.org/project/ilspy-mcp-server/ ｜ https://github.com/DrBarnabus/SourceExplorerMcp ｜ https://github.com/ZeraTS/dnSpy-MCP
- https://github.com/SamboyCoding/Cpp2IL/releases
- https://github.com/SamboyCoding/Cpp2IL/blob/development/README.md
- https://github.com/SamboyCoding/Cpp2IL/tree/development
- https://api.github.com/repos/SamboyCoding/Cpp2IL/commits?per_page=20
- https://api.github.com/repos/Perfare/Il2CppDumper ｜ https://api.github.com/repos/Perfare/Il2CppDumper/releases?per_page=2
- https://github.com/LukeFZ/Il2CppInspectorRedux ｜ https://api.github.com/repos/LukeFZ/Il2CppInspectorRedux
- https://github.com/ratman-bit/Rewind-IL2CPP-Decompiler ｜ https://api.github.com/repos/ratman-bit/Rewind-IL2CPP-Decompiler ｜ https://api.github.com/repos/ratman-bit/Rewind-IL2CPP-Decompiler/releases?per_page=4
- https://api.github.com/repos/kudeed/Rewind-IL2CPP
- https://github.com/rkuhn153/il2cpp-decompiler ｜ https://api.github.com/repos/rkuhn153/il2cpp-decompiler
- https://github.com/MetaMikuAI/il2cpp-to-csharp-skill ｜ https://api.github.com/repos/MetaMikuAI/il2cpp-to-csharp-skill
- https://glama.ai/mcp/servers/Heretek-RE/re-il2cpp
- https://github.com/jakzo/Il2CppDecompiler
- https://github.com/syzozpro/Cpp2iL （现为 404）
- https://pypi.org/project/UnityPy/ ｜ https://pypi.org/pypi/UnityPy/json
- https://api.github.com/repos/aelurum/AssetStudio/releases?per_page=3
- https://github.com/aelurum/AssetStudio/blob/AssetStudioMod/AssetStudioCLI/ReadMe.md
- https://api.github.com/repos/nesrak1/UABEA/releases?per_page=3 ｜ https://api.github.com/repos/nesrak1/UABEANext
- https://github.com/Unity-Technologies/UnityDataTools
- https://docs.unity3d.com/ScriptReference/ObjectReferenceKeyframe.html
- https://api.github.com/repos/BepInEx/BepInEx/releases?per_page=6
- https://builds.bepinex.dev/projects/bepinex_be
- https://api.github.com/repos/LavaGang/MelonLoader/releases?per_page=2
- https://api.github.com/repos/yukieiji/UnityExplorer/releases?per_page=3
- https://api.github.com/repos/ManlyMarco/RuntimeUnityEditor/releases?per_page=2
- https://github.com/OmaruKoma/UnityExplorerMCP ｜ https://api.github.com/repos/OmaruKoma/UnityExplorerMCP
- https://github.com/pokelege/Unity-Runtime-MCP ｜ https://api.github.com/repos/pokelege/Unity-Runtime-MCP
- https://github.com/rkuhn153/bepinex-mcp/blob/main/README.md ｜ https://github.com/qingxinzhu/MiniMCP
- https://github.com/EncidXVII/claude-reverse-engineering-skill
- https://github.com/wolf123450/decompileAgent
- https://github.com/trantung998/unity-apk-decompile
- https://market.lobehub.com/s/plugins/luckynee-unity-prefab-parser-mcp
- https://github.com/rehan-remade/universal-modder/blob/main/skills/reverse-engineering/SKILL.md
- https://skillselion.com/skills/aaronontheweb/dotnet-skills/ilspy-decompile
- https://unity.com/blog/mcp-servers-game-development ｜ https://github.com/IvanMurzak/Unity-MCP
