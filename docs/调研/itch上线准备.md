# itch 上线准备（2026-11-29）

Jacky 问：先上线第一关（第二关还在做）；① 比赛截止以后还能改提交的版本吗？② 上线 itch 要准备什么（美术素材、证书、证明）？

## ① 截止以后还能不能改
- Game Off 2026 的比赛页和 GitHub 博客都没写截止后能不能更新。
- itch 的比赛说明：截止前随时能更新；主办方可以开「评分期间锁定上传」——开了的话评分期间（到投票结束，2027-01-01 13:37 PST）游戏文件不能换、不能加，页面文字和图片照样能改，投票结束后解锁。Game Off 开没开查不到。
- 打法：当成截止时传上去的那一版就是大家投票时玩的版本；评分期间就算没锁，惯例也只修影响游玩的 bug。
- 来源：https://itch.io/jam/game-off-2026 、https://github.blog/open-source/gaming/game-off-2026-the-theme-is-shift/ 、https://itch.io/docs/creators/game-jams

## ② 要准备的
- 不需要证书、证明、年龄分级；免费网页游戏不用税表。网页游戏在 itch 只能收打赏，开了就要填收款和税务信息（Jacky 持 F-1，开之前先问学校国际学生办公室）。
- 比赛：公开 GitHub 仓库（有，MIT）；itch 上建游戏页后到比赛页单独提交（推代码不算提交）；提交时会问 AI 使用情况（代码、图片、音乐、音效、旁白都有 AI 辅助）。
- 游戏页：封面图（itch 编辑页建议的尺寸，印象里是 630×500）、3～5 张 1280×720 截图（最好一张动图）、一句话简介、正文（玩法和操作）、类型 / 标签、署名（字体作者，见 `public/assets/fonts/CREDITS.txt`）、授权说明（代码 MIT，美术音频保留所有权利）、GitHub 链接。
- 上传：类型 HTML，传 `npm run pack` 的 zip；嵌入页面 1280×720 + 全屏按钮；不勾「手机适配」；先存草稿自己玩一遍再公开、再提交比赛。
- itch 网页游戏上限（https://itch.io/docs/creators/html5）：解压后最多 1000 个文件、路径最长 240、总共 500MB、单个文件 200MB；index.html 在根目录、路径区分大小写、用相对路径。

## 文件数超限（已修）
原来的包 1298 个文件（声音每个存 ogg、m4a 两份，近 500 个），传不上去。现在打包时把要加载的声音按格式各合成一个大文件，游戏开机只下载浏览器能放的那一种、在浏览器里切开用：813 个文件、解压后 62.7 MB；没被加载的整曲（有分轨的曲子）也不再打进去。规则 `src/rules/audioFiles.ts`，打包 `tools/packAudio.ts`，检查 `tools/zipcheck.py`。
- 验证：无头 Edge 按真实时间跑打包版（调试协议驱动），238 个声音全部解码完、进到主菜单，控制台 0 个警告 / 错误。开发服务器照旧一个个加载。
- 坑：无头浏览器加 `--virtual-time-budget` 截打包版会一直停在「LOADING 100%」——声音解码不算待办任务，虚拟时间直接跳到头；按真实时间跑就正常。
- 坑（第一次传 itch 撞上）：Windows 自带的 PowerShell `Compress-Archive` 把 zip 里的路径存成 `assets\index-xxx.js`（反斜杠）。itch 的服务器是 Linux，解出来整包只有 index.html 能打开，其余全是 404。原来的检查也没看出来：Python 在 Windows 上读 zip 会自动把反斜杠换成正斜杠。现在打包改用 `tools/zipdist.py`（Python 自己打，一律正斜杠），检查读原始文件名（`orig_filename`）。

## 上传到 itch（Chrome 扩展一次最多传 10 MB）
把 zip 切成 8 MB 的块，一块块送进页面里自己加的文件框，在页面里拼回来、对校验码；再临时拦下 itch 点「Upload files」时生成的文件框（不弹系统选择窗口），把拼好的文件塞进去触发上传。itch 账号要先验证邮箱才能上传（「Please verify your email address before uploading a file」）。

## 还没做
- 只放第一关：关卡选择现在第二关开着（`LEVEL_UI.openUpTo: 2`），打通第一关也会照常解锁第二关，要先藏起来。
- 正式包在干净的 main 上打。
