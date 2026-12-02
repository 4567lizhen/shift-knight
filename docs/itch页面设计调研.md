# itch 页面设计调研（itch 页面会话，2026-11-30）

Jacky 给的参考：Kick the Piñata（https://eduardscarpato.itch.io/kick-the-pinata）。要求「去网上搜几个 itch 的高分的这种页面的设计，然后把这个设计放到我的这个游戏页面上」。

## 看了哪些页面
itch 高分榜（https://itch.io/games/top-rated/platform-web）里挑了 11 个 + Kick the Piñata，共 12 个，用 `raw/itch/tools/refpages.py` 读每页的主题设置和介绍结构（原始数据 `raw/itch/ref/summary.json`）。

| 做法 | 12 个里有几个 |
|---|---|
| 暗色底 | 9（Kick the Piñata、Vampire Survivors、Dragonsweeper、Backpack Hero、FNF、Sort the Court、Serenitrove、Moss Moss、Speaker） |
| 标志横幅（banner 代替文字标题） | 7 |
| 页面两边背景图 | 6 |
| 介绍里配图 / 动图 | 6（Kick the Piñata 5 个小标题配 3 张动图，Serenitrove 12 个小标题配 9 张图） |
| 截图栏开着 | 7 |
| 正文用像素字 | 1（只有 Kick the Piñata，用 itch 自带的「Pixel」= 04b_03） |

itch 官方的建议（https://itch.io/docs/creators/design ）：用主题编辑器让页面带上游戏的风格；不开截图栏就把图放进介绍里；小标题用 Header 2。

## 实测到的 itch 规矩
- 我们的游戏框 1280 宽，主题里「Screenshots」选 Auto 时 itch 会把截图栏整个藏掉；要显示得选 Sidebar。
- 截图位的动图 itch 存原文件，侧栏 347 宽显示、会动。
- 横幅、两边背景、游戏框底图都在公开页上点 Edit theme → IMAGES 上传。

## 给我们页面的方案（效果图，没上 itch）
对照图：`docs/看图/itch页面改版_参考与效果图.jpg`；效果图做法 `raw/itch/tools/mockpage.py`（把公开页存一份到本地、套新主题、无头 Edge 截图，不碰 itch）。
1. 横幅：封面定稿上的字标（表盘 Shift + 缠火的剑 KNIGHT），按原生像素放大 5 倍，黑底 960 宽。
2. 两边背景：第一关地面，压暗。
3. 游戏框底图：第一张动图那段的一帧，压暗，Run game 按钮在上面。
4. 介绍分段：短开场 → One Button: SHIFT（换挡 / 过热动图，待录）→ Clockwork Hordes（老鼠动图，已有）→ Bosses（BOSS 动图，待录）→ Levels / Controls / AI disclosure / License（文字照旧）。
5. 主题 Screenshots 选 Sidebar。
6. 颜色：底 #0e0b09、字 #e8dfd0、标题 #f0a848、链接 #ff9a3c；字体 itch 自带的 Pixel。

## 已上线（2026-11-30，Jacky：「照这个改」）
- 主题（公开页 Edit theme）：BG #000000、BG 2 #0e0b09、Text #e8dfd0、Link #ff9a3c、Headers #f0a848、Buttons #ff9a3c；Font = Pixel，Size = Large；Screenshots = Sidebar。
- 图（原件在 `docs/itch页面素材/`）：Banner = `banner_960.png`（居中）；Background = `page_bg_2560x1440.jpg`（不重复、居中、Fixed）；Embed BG = `embed_bg_1280x720.jpg`。
- 介绍：按上面的分段改好，正文见 `docs/itch页面文案.md`。效果图里漏了 Controls 一段（我做效果图时裁错了），上线时补回在 Bosses 后面。
- 改前改后对照：`docs/看图/itch页面改版_改前改后.jpg`（改后是无头浏览器拍的公开页）。
- 还差：「One Button: SHIFT」「Bosses」两段的动图。
- **字体改回 Lato**（2026-11-30 Jacky：「我不要像素的字体，给我业内通用的最好辨认、最好阅读的字体」），Header font = Default，已保存。像素字只留在横幅 logo 图里。
- Jacky 又指出：页面上有三处老鼠（游戏框底图是老鼠动图里的一帧、介绍里的动图、右边截图栏的同一张动图），横幅黑底四周露出一圈。打算：中间那栏 BG 2 改纯黑；游戏框底图换成同一块地方没有老鼠的一帧（`raw/itch/mock/embed_bg_empty.jpg`）；截图栏那张删掉，只留介绍里的。对照 `docs/看图/itch页面_横幅黑框和游戏框底图_改法.jpg`。Jacky「照这个改」，已上线：BG 2 = #000000；Embed BG = `docs/itch页面素材/embed_bg_empty_1280x720.jpg`（同一机位 rate 0 录的，亮度 ×0.75）；截图栏那张已删，介绍里的动图是单独传的，删截图不受影响（核过还能打开）。实拍 `docs/看图/itch页面_改完实拍.jpg`。
- 截图栏空了以后 itch 会自动在右栏放封面（logo 又出现一次）；传了新的截图就会被替换。Jacky：「先留着」——不关截图栏（关了正文铺满 1280 宽，一行太长），等新动图传进截图栏替换掉。
- **页面装饰（2026-11-30 Jacky：「其他的先不用录，两个 boss 我还在调整，你去 pixel lab 上生成一些好看的格式和排列素材，给现在的页面做一些装饰，比如介绍玩法，地图，操作的分区栏或者一些我们游戏内的精灵图，比如哥布林，铁人等」）**。方案样图 `docs/看图/itch页面装饰_方案.jpg`（`raw/itch/mock/deco.html`），等他点头再花 PixelLab：① 分区装饰条（PixelLab，一种花样，每个小标题上面一条，标题字仍是网页字）② 怪物阵容（现成精灵图第 0 帧，原生 ×2，`raw/itch/deco/cast_lineup_x2.png`）③ 操作按键图（PixelLab 键帽，键上字用清楚字体）④ 关卡图（`ui_lvl_cover_0..2` ×2，`raw/itch/deco/levels_strip_x2.png`）。PixelLab 预计约 60 次。
  - Jacky「照这个出」。第一批（`raw/itch/tools/px_deco.py`，候选在 `raw/itch/deco/px/`，花费记在 `raw/itch/pixellab_usage.jsonl`）：装饰条 160×24 一次 4 张（9951）；方键 32×32 第一批（9952）是圆筒形像罐子不用，改用长键 `wide_9953_00` 当画风参考重出（9954）；Shift 长键 64×32（9953，25 张）；鼠标（9955）。余额 2709.85 → 2607.85，约 100 次（美术会话同时在用，可能偏多），超出预计。
  - 拼图 `raw/itch/tools/deco_compose.py`：装饰条原生 ×4（640×96）；按键图键帽 ×3，键上的字和说明用 Segoe UI Bold 后加。暂选：装饰条 `divider_9951_00`、方键 `key2_9954_25`、长键 `wide_9953_00`、鼠标 `mouse2_9955_40`。对照 `docs/看图/itch页面装饰_第一批.jpg`。
  - Jacky 看第一批：「装饰条太丑了……太规规矩矩了……我希望是那种有镂空，然后有设计感的，而且你不要设计四个一样的给我……鼠标和那个键盘的那个可以保留……你不要就方方正正的。可以拿我们的 boss……头像设计，然后两边是一个雕花或者是纹理的一个展开」。
  - 第二轮（`raw/itch/tools/px_orn.py`，168×40 一次 4 张，候选 `raw/itch/deco/orn/`）：六种思路各一批——燃烧的剑、齿轮挂链条、污泥巨蛇头像（头像当中心参考、巨蛇原图当画风）、铁艺卷花、MK-II 头像、哥特窗花 + 盾和剑。共同要求写在描述里：镂空、两头收尖、不是长方形。约 89 次。每种挑一张、原生 ×3（504×120），页面上每段用不同的一条（`raw/itch/mock/deco_orn.html`）。对照 `docs/看图/itch页面装饰_第二轮.jpg`，等 Jacky 定。
  - Jacky 看第二轮：「整体画面风格非常不错，就是保持这个风格……再长一点，然后再扁一点」（内容少，放太宽的有点怪）。
  - 扁长版（`px_orn.py flat <思路> <第二轮挑中的图> [种子]`，第二轮挑中的那张当画风图，整条重画，不压扁旧图）：先试 168×20（`orn/flat/`，60 次），太矮：BOSS 头认不出、上下边被切平，不用。改 280×32（`orn/flat280x32/`，超过 170 一次只出 1 张、每张约 10–40 次），每种两张挑一张，原生 ×3 = 840×96，几乎铺满正文栏。这一轮约 240 次（余额差）。挑中：flame_9982、chain_9981、serpent_9982、scroll_9981、mk2_9981、gothic_9982 → `raw/itch/deco/final/flat_*.png`。预览 `raw/itch/mock/deco_flat.html`，对照 `docs/看图/itch页面装饰_扁长版.jpg`，等 Jacky 定。
  - Jacky：「这每个图片上面和底下都有很明显被裁剪过的痕迹啊，它不是一个完整的一个素材」。查实：第二轮 24 张、扁长版 12 张几乎全部顶到画布上下边（每边贴边几十到一百多格，`docs/看图/itch页面装饰_上下被切.jpg`）。原因：PixelLab 把图案撑满整张画布，画布高度 = 想要的图案高度，凸出去的齿、火苗、卷花就被切平；我出完没查四边。打算：画布加高留透明边 + 给一张「图案只能在中间这条」的轮廓参考 + 出完自动查四边，贴边的不要。Jacky「照这个重出」。
  - 同时 Jacky 改了清单：铁艺卷花、哥特窗花不要（太不好看）；巨蛇做得最好；齿轮、燃烧的剑接着做；MK-II 不太像，要更像；另想主题 → 我加了钢蝙蝠张翅、铁砧火星。
  - 第四轮（`px_orn.py safe <思路>`，280×48，轮廓参考是两头尖的灰色叶形，自动筛：上下贴边 0 格、左右细梢 ≤ 8 格、灰底 ≤ 150 格；候选 `raw/itch/deco/orn/safe/`）：30 次出图只有 6 张完整。完整的：flame_9991、chain_9994、serpent_9991、bat_9994（灰格 154 是翅膀本身的银灰，人工看过是完整的）、bat_9992（带了参考的叶形框线）。MK-II 头像像多了（铜圆顶 + 两只绿眼 + 蜘蛛腿），但 4 张头顶的管子都顶到上边；铁砧 4 张火星都冲出画布。约 345 次，超出说好的 150–250。
  - 坑：轮廓参考画成「灰色填充 + 黑边」，有的会把灰底整块抄进去、有的会把黑边当成一圈框线画出来；中心物（MK-II 头、火星）画大了会顶出去，头要比画布矮一截以上。
  - 预览 `raw/itch/mock/deco_safe.html`（Levels、AI disclosure 先不放），对照 `docs/看图/itch页面装饰_完整版.jpg`。
  - **已上线**（Jacky：「先用这四条」，MK-II、铁砧不再补）：介绍编辑器里逐张传图（Add image → Pick image，拦截文件框），排成：开场 → 燃烧的剑 → One Button → 齿轮挂链条 → Clockwork Hordes（老鼠动图 + 怪物阵容）→ 污泥巨蛇 → Bosses → 钢蝙蝠 → Controls（按键图）→ Levels（关卡图）→ AI disclosure → License。原件在 `docs/itch页面素材/装饰/`。公开页核过 7 个小标题、8 张图顺序都对，实拍 `docs/看图/itch页面_装饰上线实拍.jpg`。

## 第三版（2026-11-30，已上线）
Jacky：「把 buttons 和 controls 融成一个系列……bosses 太空了，把我们游戏有什么 boss 放进去……所有内容是在左边的……把上面的 logo 和下面这个 logo 都去掉……run game 后面这个背景图改成我们游戏主菜单」。
- 「buttons 和 controls」我理解成 One Button: SHIFT 和 Controls 两段合成一段：段名留 One Button: SHIFT，按键图放进来，下面四行（长按升档、短按降档、过热爆炸、鼠标或 WASD 转向 · Esc 暂停），Controls 段和它上面的钢蝙蝠条去掉，钢蝙蝠挪到 Levels 上面。
- Bosses：新拍两张（`raw/itch/tools/boss_shot.mjs`，`?bossonly=N&shot=world`，镜头钉在 BOSS 身上，不画界面），污泥巨蛇 + MK II 并排，下面写名字和所在关卡（`docs/itch页面素材/装饰/bosses.png`）。BOSS 还在调，改了要重拍。
- 居中：主题 Screenshots 改 Hidden（右栏和里面的封面一起没了），正文所有段落和小标题加 text-center，列表改成居中的分行。
- 去 logo：主题 Banner 去掉；右栏的封面随右栏去掉。没有横幅后 itch 的文字标题在页面上没显示出来（实拍看不到）。
- 游戏框底图：主菜单（`raw/itch/tools/menu_shot.mjs`，藏掉菜单字和选中三角，640×360 放大 2 倍，`docs/itch页面素材/embed_bg_menu_1280x720.png`）；主菜单画面本身带游戏 logo，留着。
- 实拍 `docs/看图/itch页面_第三版实拍.jpg`。
  - 坑：描述里明写「NOT a rectangle and NOT a bar … tapers to thin points at both ends … openwork with see-through holes」才出得来镂空的轮廓；第一轮只给了长条草图，出来全是方方正正的铁条。
- 注意到但没改：横幅图是纯黑底，页面中间那一栏是 #0e0b09，横幅四周能看出一圈黑框；要消掉可以把 BG 2 也改成纯黑，或者横幅底色改成 #0e0b09。

## 操作图示第二版（2026-11-30，Jacky：「把操作的图示改好看点」→ 挑了 B「换 B」，已上线）
- 现在那张（`docs/itch页面素材/装饰/controls.png`，PixelLab 灰键帽 + Segoe UI 字）的毛病：ESC 三个字比键面宽、挤出去了；平滑字体贴在像素键上；键帽和游戏里的不是一套；三组之间空得不均。
- 出了两版样图，都不花 PixelLab，都是动态 PNG（itch 原样存原样给）：
  - A（`raw/itch/tools/controls_v2.py` → `raw/itch/deco/controls_v2/A.png`，924×296，7.2 秒一轮，0.6 MB）：换成游戏里教学关 / HOW TO PLAY 那套象牙键帽（`ui_tut_key_*`、`ui_tut_mouse`，原生 ×4）；游戏里没有 Esc 键帽，用美术会话的键帽函数（`tools/art/px_tut_ui.py` 的 `keycap`，只调用不改）照 W A S D 的尺寸做、字是游戏像素字 m5x7；按顺序演：转向 → 按住 Shift（下面一条走满）→ 短按两下 → Esc；说明字 Segoe UI Bold。
  - B（`raw/itch/tools/howto_film.mjs` 录 + `raw/itch/tools/controls_v2_b.py` 拼 → `raw/itch/deco/controls_v2/B.png`，988×470，3.6 秒一轮，30 帧，0.25 MB）：游戏主菜单 HOW TO PLAY 第一页四格原样录（升档 / 降档 / 转向 / 别过热，骑士演示），格子外面换纯黑，格子里的像素字藏掉、换成 Segoe UI Bold。录的时候临时把降档每下 0.7 → 0.72 秒、过热涨满 2.2 → 2.5 秒，四格都是 3.6 秒一轮，首尾接得上（游戏代码没动）。没有 Esc（下面正文那行写着 Esc to pause）。
  - 两版都逐帧查过一直在动（`gif_strip.py`）。对照 `docs/看图/itch操作图示_现在与两版.jpg`（`raw/itch/tools/controls_sheet.py`）。等 Jacky 挑。
  - **已上线（Jacky「换 B」）**：介绍编辑器传 B（Add image → Pick image，拦截文件框），把 One Button: SHIFT 下面的旧按键图 `lfTe8L.png` 换成 `wrIHdY.png`，其它图和字没动。itch 存的和本地逐字节相同；公开页上 988×470 原大小显示，Chrome 实拍隔 1 秒两张不一样（在动）：`docs/看图/itch操作图示_B上线实拍.jpg`。原件 `docs/itch页面素材/装饰/controls.png` 已换成 B，旧的那张还在 `raw/itch/deco/final/controls.png`。

## 三段改造技能动图（2026-12-01，已上线）
Jacky：「进游戏录制三个视频片段放到itch的页面上，分别是三个机械改造放技能的，零档射击在第一关的三级时停射击，连斩在第一关的在敌人间斩击，火箭按冲刺在第二关的双重爆炸。这几个场面要敌人数量多，种类丰富，场面精彩，吸引人。录制完成先给我看看」→ 看完样片「可以，做页面版」→「把原本的操作栏目简化成文字版，将三个视频交错放在原来操作视频的位置」→ 看完效果图「传上去」。
- 录的是 main（玩家玩到的版本）：`builds/release` 单开开发服务器（`npx vite --port 5180 --strictPort --host 127.0.0.1`），无头 Edge 软件渲染、手动按 1/60 秒推进（`raw/itch/tools/skill_film.mjs`）。开无敌、停自然刷怪、录像时不弹升级 / 改造台，按时间点模拟按 Shift；不画界面（`?shot=world`）；第一关用老鼠动图那套浓雾压暗（`raw/itch/film/look_C.json`）。
  - 零档射击 3 级：1 档冲进一圈 70 只混合怪（老鼠、蝙蝠、两种哥布林、野猪、甲虫，带精英），短按 Shift 进 0 档，滑行蓄力（子弹时间），扫射 100 发，扫完挂 2 档。
  - 连锁斩击：2 档冲向前面两大片怪，按住 Shift 0.26 秒放连斩，冷却好了朝怪最多的方向转、再放一次。
  - 火箭冲刺 3 级：第二关十字形场地中间往东跑，4 档、热量从 72 起，过提醒线（85）且前面有 12 只以上时按住 Shift 0.45 秒 = 导弹冲刺，引爆 + 冲击波收回。怪：齿轮滚子、焊工、钩爪无人机、锅炉炸弹、冲车、熔渣迫击炮、铁人。
  - 坑：第二关开场比第一关长，操控放开前骑士不听转向（会顶着场地南边栏杆跑），要等 `controls.enabled` 再摆场面；同一个脚本、不同的截帧时刻会让过程略有不同（画帧会改状态），查问题要照原来的截帧顺序走。
  - 画面里大块纯白的剪影是怪被砍中的白闪（`setTintFill` 白色），连斩时停 / 子弹时间把它也放慢，所以白得久；逐层关掉重画确认过，是游戏本身的样子。
- 样片（960×540、30 帧，`raw/itch/tools/skill_cut.py`）和拼图 `docs/看图/itch技能录像_三段.jpg`（`raw/itch/tools/skill_sheet.py`）。三段逐帧比过都在动。
- 页面版（`raw/itch/tools/skill_page.py`）：itch 正文上传框写「Supported formats: gif, jpeg, jpg, mp4, png. Max size: 3 MB」。mp4 在正文里能不能自动循环，社区说法不一，用已验证过的动态 PNG。游戏画面是 640×360 放大 2 倍画的，录像窗口取骑士周围 640×360 屏幕像素（320×180 美术像素，每格 2×2，不缩放），一边是录像、一边是「MECH MOD」+ 技能名 + 三行说明（Segoe UI Bold），1216×360，三张左右交替。按 30 帧整段做都超 3 MB（零档 6.7 MB），最后：零档 0.4–5.3 秒每秒 15 帧 2.86 MB；连斩一轮 0.1–2.3 秒 30 帧 2.65 MB；火箭 0.8–3.1 秒 30 帧 2.79 MB。效果图 `docs/看图/itch页面_技能动图_现在与改成.jpg`（`raw/itch/tools/section_shot.mjs` 截公开页和本地改过的副本）。
- **已上线（Jacky「传上去」）**：One Button: SHIFT 下面的四格操作动图 `wrIHdY.png` 拿掉，原位放三张（`i93te8.png` 零档、`lT78+R.png` 连斩、`DVAwVF.png` 火箭；原件 `docs/itch页面素材/装饰/skill_*.png`），下面四行操作文字留着；别的图、字、页首的更新说明都没动。itch 存的三张和本地逐字节相同；公开页 1216 宽原大小显示，Chrome 实拍隔 1.2 秒两张三段都变了：`docs/看图/itch技能动图_上线实拍.jpg`。


## 两关动态场景替换老鼠动图（2026-12-01，已上线）
- Clockwork Hordes 下面的老鼠动图 `lSl0sB.png` 拿掉，原位上下放第一关月光柱场景 `cmTCrG.png`、第二关浇铁水场景 `dIbTpi.png`；下面的怪物阵容、文字和别的段都没动。itch 存的和本地逐字节相同，公开页 960 宽原大小显示，Chrome 实拍隔 1.5 秒两张都在动：`docs/看图/itch两关场景_上线实拍.jpg`。
- 过程（候选机位 → 拉近减怪 → 每关一个镜头 → 怪改成走直道）和做法见 `docs/itch截图/说明.md`「02 / 03」。给 Jacky 看过的图：`docs/看图/itch两关场景_候选机位.jpg`、`itch两关场景_拉近后.jpg`、`itch页面_两关场景_现在与改成.jpg`。

## 场景交错 + 怪物阵容会动（2026-12-02，已上线）
- 「Clockwork Hordes」小标题去掉；两关场景换成录像 + 关卡描述的宽图，第一关录像在右、第二关在左（`l8tn3u.png`、`vbcQAn.png`）；怪物阵容换成 1.2 倍速走路的动图（`xMRi4s.png`）。其余各段没动。三张 itch 存的和本地逐字节相同，公开页实拍两张都在动：`docs/看图/itch场景交错与怪物动图_上线实拍.jpg`。做法和坑见 `docs/itch截图/说明.md`「04 / 05」。
