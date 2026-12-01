# Shift Knight — 工程规矩

GitHub Game Off 2026 参赛作品（主题 SHIFT，**截止 2026-12-01 13:37 PST = 16:37 美东**）。
2D 俯视角类幸存者动作游戏：骑士永远向前跑，玩家只控制方向，**Shift 是唯一的功能键：长按升档、短按降档**。

## 分支（2026-12-01 Jacky 定：比赛的代码保持提交时的状态，新开发在新分支上）
- **`main` = Game Off 2026 参赛版，冻结到投票结束（2027-01-01 13:37 PST）**。itch 上的游戏包只从 `main` 打。投票期间只修严重 bug：在 `main` 上修、推送、重传 itch，并在 itch 页面上写一句改了什么（比赛规则）；修完把 `main` 合进 `dev`。
- **`dev` = 赛后开发**（第一块是局外成长「背包更换」）。主目录 `D:\GameDev\Shift Knight` 切在 `dev` 上，各会话的改动都进 `dev`；主线提交、推 `dev`。投票结束前不往 `main` 合、不传 itch。
- `builds/release` 发布工作区照旧：要打 itch 包时切到 `main`。

## 分工
- **Jacky**：提想法、试玩、给修改意见、拍板。手感、节奏、美术和音乐方向由他定。
- **AI**：全部代码、素材生成与处理、整合、验证。选技术只看成熟度、可靠度、画面上限和性能，**不考虑 Jacky 会不会用**。

## 技术栈（2026-11-10 定）
- Phaser **3.90.0** + TypeScript 5.9 + Vite 7，静态网页，发布到 itch 网页版。
- 规则层（换挡、热量、过热、升级、刷怪）写成纯 TypeScript 放 `src/rules/`，不 import Phaser，用 Vitest 测。
- 数值只放 `src/data/`，代码不写死数字。
- **各关完全独立**（2026-11-28 Jacky 定）：每关的地面、墙、场景物件、特有机关、光源都在 `src/game/levels/` 自己的模块里（村庄 `village.ts`、地牢 `dungeon.ts`、锻造室 `forge.ts` + `forgeLevel.ts`），模块之间互不引用；开哪关只建哪关，换关整个场景重开。各关的曲子、光照、雾在 `src/data/levels.ts` 的 `LEVEL_LOOK`。`GameScene` 只放各关共用的东西，新关卡的东西不许写成 `if (这一关)` 塞进 `GameScene`，要用 `Level` 接口（`levels/level.ts`）的钩子。
- 出图：`python ~/.claude/scripts/codex-image.py`（Codex 内置 image_gen）。失败不许静默改走 OpenAI API，先问 Jacky。
- 像素素材（2026-11-13 Jacky 定：全游戏改原生像素画）：用外部像素素材网站的 API，不用 Codex 出像素图。第一个是 PixelLab（pixellab.ai），钥匙只从 Windows 用户环境变量 `PIXELLAB_API_KEY` 读，**不打印、不写盘、不进仓库**。
- 音乐 / 音效 / 英文旁白：ElevenLabs（Creator 档）。钥匙只从 Windows 用户环境变量 `ELEVENLABS_API_KEY` 读，**不打印、不写盘、不进仓库**。
- 音频处理：ffmpeg 9.0.2（winget `Gyan.FFmpeg`）。

## 三个会话，各管各的目录
| 会话 | 只写这些地方 |
|---|---|
| 主线（设计 + 代码 + 整合） | `src/`、`tests/`、`index.html`、`package.json`、`tools/` 根目录的脚本、`docs/`、`public/assets/fonts/`、`CLAUDE.md`、git 提交 |
| 美术 | `tools/art/`、`public/assets/art/`、`public/assets/manifest.art.json`、`raw/art/`、`review/美术样张/`、`docs/记录/美术.md` |
| 音频 | `tools/audio/`、`public/assets/audio/`、`public/assets/manifest.audio.json`、`raw/audio/`、`review/音频样张/`、`docs/记录/音频.md` |

- 美术和音频会话**不提交、不切分支、不改别人的目录**；规范要改就写进自己的记录文件，由主线合并。
- 素材怎么接进游戏见 `docs/规范/资产交接.md`。代码按编号加载，缺素材自动画占位块。

## 规范（动手前先读）
- `docs/规范/设计规范.md` — 玩法与数值
- `docs/规范/美术规范.md` — 风格圣经
- `docs/规范/音频规范.md`
- `docs/规范/资产交接.md`

## 比赛硬约束
- 游戏必须在比赛期间新做（11/1 起），农场增量等旧项目的代码和素材不能搬。
- GitHub 公开仓库：https://github.com/4567lizhen/shift-knight （2026-11-28 Jacky 让建的），参赛版在 `main`，赛后开发推 `dev`（见上面「分支」）；推送前跑 `npm test`。截止前推完代码，再到 itch 比赛页单独提交（Jacky：itch 页面最后一天再交）。
- **提交信息不写 Claude / AI 署名**（不加 `Co-Authored-By` 行）：Jacky 要求 GitHub 贡献者只写他一个人。所有会话都照这条。
- AI 用途要在提交时披露：代码、图片、音乐、音效、旁白都是 AI 辅助。
- 授权：代码用 **MIT**（2026-11-28 Jacky 定，`LICENSE`）；**美术和音频一律「保留所有权利」**，不随代码开源（ElevenLabs 条款禁止把输出做成供他人再用的素材库）。

## 常用命令
- `npm run dev`：开发服务器 http://localhost:5173 ；URL 调试参数：`?god` 无敌、`?t=530` 跳到第 530 秒、`?stress=500` 开局刷 500 只、`?gear5` 解锁 5 档、`?seed=1` 固定随机；带这些调试参数都会跳过主菜单。`?view` 静态地图观察器（整个场地一屏看完、不刷怪不打光；滚轮缩放、拖拽 / WASD 平移、R 复位、G 网格）、`?tutorial` 直接进村庄新手教学关、`?map` 跳过主菜单直接进世界地图（`?map=3` 固定种子；2026-11-27 地图已从游戏流程里拿掉，打完一层直接进下一层，只剩这个入口能看到旧地图）、`?mute` 全程静音（不跳过主菜单）、`?debug` 左下角显示帧率和状态。`?dirs4` 骑士只用东南西北四张朝向图（对比四向 / 八向用）。`?oldfog` 第一关的流体雾换回原来那两层滚动的雾（前后对比用）。`?nolean` 骑士贴图不跟着跑的方向和转弯倾斜（2026-11-30 起会倾，前后对比用）。`?oldboots` 脚下的火带和喷火照原来的固定位置冒（2026-11-30 起从两只靴底冒，前后对比用）。`?oldshadow` 骑士脚下换回原来那个固定的黑椭圆（2026-11-30 起骑士投跟着动作变的剪影影子，前后对比用）。`?flatlight` 骑士不打法线光，回到原来的平光（前后对比用）；`?nlight=a` / `d` / `c` 换法线光的强度（a 现在的、d 温和、c 只提亮）。骑士的移动动作 2026-11-29 换成了「滑行」那一套（Jacky 先选了跑步，进游戏看了说太诡异，改成滑行；八个朝向同一段动作，各档只变播放速度，零档停住用站姿图）：`?oldknight` 换回原来按档位换姿势的旧滑行图（前后对比用；转弯、开场、倒地 2026-11-30 已照新滑行重出、原编号替换，旧图只在 git 历史里），`?noturnpose` 转弯时不换缓转倾身 / 急转滑铲姿势，一直是滑行。这几个都是 2026-11-29 调研留的对比开关，结论在 `docs/调研/骑士动作与打光/结论.md`。`?level=1` 直接开关卡选择里的第几关（加 `&endless` 开无尽），`?boss` 一开打就快到这一层的 BOSS。`?bossonly` BOSS 试打（2026-11-29 Jacky 要的；`?bossonly=2` 是第二关的 BOSS，不写是第一关）：不刷小怪，骑士站起来 3 秒后 BOSS 出场，开局升级和改造全满，不动存档；可以再加 `&god`。`?shot=hud` 只画界面（底色洋红，好抠图）、`?shot=world` 只画场景——拼界面预览用。
- `npm test`：规则层测试。
- **回放对照**（模块化改造的保护网，`docs/设计/模块化改造方案.md` 第 1 步）：开发服务器开着，浏览器打开 `/?mute&replay=<名字>&<脚本的 params>`（6 份脚本和各自的 params 在 `src/data/replays.ts`：l1_basic、l1_mods、l1_boss、l2_basic、l2_boss、village），页面上 `window.__REPLAY.phase` 变成 `done` 就跑完了，结果存进 `tests/replays/out/`；然后 `node tools/replay-diff.mjs` 和 `tests/replays/baseline/` 逐个检查点比，必须全部「一样」。浏览器面板在后台也能跑（回放自己推进帧）。只有确定玩法该变时才 `node tools/replay-diff.mjs --accept` 重录基准。
- 看刀光每一帧长什么样（不用开游戏）：见 `tools/preview-slash.ts` 文件头的两行命令。
- `npm run pack`：打 itch 网页版 zip 到 `builds/shift-knight-web.zip`。声音按格式合成大文件（itch 网页游戏解压后最多 1000 个文件，单个声音近 500 个，见 `src/rules/audioFiles.ts`），zip 用 `tools/zipdist.py` 打（不能用 PowerShell 的 Compress-Archive：会写成反斜杠路径，itch 上整包 404），再检查 index.html 在根目录、路径是正斜杠（读原始文件名）、文件数和大小在 itch 上限内。看打包版：`.claude/launch.json` 的 `shift-knight-pack`（vite preview，4174 端口；打包版没有 `__SK`）。正式上传的包要在干净的 main 上打（工作区里美术会话没提交的图也会被打进去）。看加载画面在 itch 上是什么样：`.claude/launch.json` 的 `shift-knight-itchlike`（4176 端口，`tools/itch-like-server.mjs`：照 itch 那样每个文件压缩着发、每个文件限速 3 MB/s；vite preview 不压缩，看不出 itch 上的加载问题）。
- `tools/save-pixellab-key.cmd`：存钥匙用。Jacky 先在网站上点复制，再在文件夹里双击它；它把剪贴板里的钥匙存进用户环境变量并清空剪贴板，全程不显示钥匙。别的网站用 `tools/save-key.ps1 -Name 变量名 -Prefix 钥匙前缀`。
- 浏览器面板在后台时页面不刷新：开发版控制台里用 `__SK.run(秒)` 手动推进游戏来测。关卡进度、图鉴、最高分存在浏览器本地，`__SK.resetProgress()` 清空。
- 全分辨率截图（1280×720，不用开窗口）：无头 Edge `msedge --headless=new --window-size=1280,720 --virtual-time-budget=15000 --enable-unsafe-swiftshader --use-angle=swiftshader --screenshot=out.png "http://localhost:5173/?mute&god&seed=1"`；刚改完代码第一次常截到加载画面，先在浏览器面板里开一次再截，或加长 budget。

## 验证
- **自动化预览、后台测试一律在网址后加 `?mute`**：游戏有声音了，后台窗口出声会打扰 Jacky。
- 改规则层就跑 `npm test`；改玩法就在浏览器里实际跑一局再说「好了」。
- 没验证过的东西明确写「没验证」，数值没试玩过的标「假设」。
- **给 Jacky 看图**（2026-11-29 Jacky 定）：一次要他看两三张以上的图，就拼成一张能放大看的大图（或一个 PDF）再发，别让他自己进文件夹找。每块标清楚是什么（中文大字）；游戏截图里看的东西要在原图上框出来、旁边放大；新旧对照放同一行。动图拼不进去就另附，但静态那张要能单独看懂。
