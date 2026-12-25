# Log MetaRaw — 用户指南

[English](Wiki-Software) · [Italiano](Wiki-Software-it) · [Español](Wiki-Software-es) · [Português](Wiki-Software-pt) · **简体中文** · [Home](Home-zh)

> 版本 **4.7.0** · macOS 12+ · DaVinci Resolve 20 / 21 · 索尼 XAVC `.MP4` / `.MXF`
> 仅在 macOS 上的 DaVinci Resolve Studio 21.1 中测试过。

Log MetaRaw 读取索尼摄影机写入每个文件的拍摄数据（开尔文、色调、EI、镜头、光圈、快门、色彩配置），并在 DaVinci Resolve 中加以利用。Resolve 只为 FX6/FX9 的 MXF 文件这样做；对于 FX30、FX3、a7 和 a6000 系列的 MP4 文件，它会忽略这些数据。

**目录**

1. [这是什么——以及不是什么](#1-这是什么以及不是什么)
2. [安装](#2-安装)
3. [快速上手](#3-快速上手)
4. [脚本](#4-脚本)
5. [Log MetaRaw 节点](#5-s-log-metaraw-节点)
6. [伪色](#6-伪色)
7. [影调与分区](#7-影调与分区)
8. [Log MetaRaw Creative 节点](#8-log-metaraw-creative-节点)
9. [工作流程：每个节点放在哪里](#9-工作流程每个节点放在哪里)
10. [配方](#10-配方)
11. [特殊情况](#11-特殊情况)
12. [更新与隐私](#12-更新与隐私)
13. [卸载](#13-卸载)
14. [故障排查 / 常见问题](#14-故障排查--常见问题)
15. [Linux 与 Windows（实验性）](#15-linux-与-windows实验性)
16. [已知限制](#16-已知限制)

---

## 1. 这是什么——以及不是什么

三个工具，一次安装：

| 工具 | 在 Resolve 中的位置 | 作用 |
|---|---|---|
| **脚本** | Workspace › Scripts › Log MetaRaw | 读取每个片段的元数据并写入媒体池。修正每个片段的 Data Level。 |
| **Log MetaRaw** 节点 | Color › OpenFX —— **第一个节点** | 以拍摄时的数值为起点显影片段：白平衡、曝光、色彩空间、分区影调、伪色。 |
| **5 · Log MetaRaw Creative** 节点 | Color › OpenFX | 创意冲印：16 种摄影工艺（负片与拷贝、反转片、黑白、Technicolor、Autochrome、三版分色、达盖尔银版、火棉胶、早期印相），以及模拟录像和老式数码相机；拷贝与翻印代数；按设备与型号的预设（电影摄影机、摄像管与 CCD 摄像机、数码相机与手机）、14 支老镜头、转录（胶转磁、显像管录片、胶片输出）与观看介质（影院、放映机、CRT 与 Trinitron 电视、等离子、早期 LCD、掌机、相纸） |

原始文件**绝不会被修改**：不转码，不重新封装。

**它不是 RAW。** Log MP4 已经过去马赛克和压缩（8 或 10 位，通常为 4:2:0，并带有机内降噪）。节点严谨地应用色彩科学——曝光和白平衡在线性光中进行，以摄影机记录的数值为起点，遵循索尼公开的曲线和色域——因此画面的*表现*会让人联想到 RAW：白平衡移动干净，曝光像一档光那样变化，高光平滑过渡而不是断裂。一旦超出摄影机的极限，缺失的信息就会显现：天空出现色带，提亮的阴影出现噪点，过曝的高光依然过曝。请在拍摄时正确曝光。

---

## 2. 安装

1. 从 [Releases](https://github.com/Mecena-SRL/SLogMetaRaw/releases) 下载 `SLogMetaRaw-4.7.0.dmg` 并打开。

   ![DMG 窗口](images/01-dmg.png)

2. 双击 **Installa Log MetaRaw.pkg**。安装包未使用 Apple 证书签名：第一次请**右键点击 › 打开**。因为插件要放入系统文件夹，它会要求输入你的 Mac 密码。

   ![在未签名的安装包上右键 › 打开](images/02-gatekeeper.png)

3. **重启 DaVinci Resolve。**

安装程序还会删除 Resolve 的插件缓存（`OFXPluginCacheV2.xml`）；Resolve 会在下次启动时重建它。否则 Resolve 会继续显示旧面板，也看不到 Creative 节点。

每次安装都从干净状态开始：之前的插件和库会被完整替换，开发版安装也会被移除。

**安装内容及位置**

| 项目 | 路径 |
|---|---|
| 两个节点（同一个 bundle） | `/Library/OFX/Plugins/SLogMetaRaw.ofx.bundle` |
| Python 库 | `/Library/Application Support/SLogMetaRaw/lib/slogmetaraw` |
| 菜单脚本 | `…/DaVinci Resolve/Fusion/Scripts/Utility/Log MetaRaw.py` |
| 每个片段的缓存（JSON） | `~/Library/Application Support/SLogMetaRaw/cache` |

**系统要求：** macOS 12 或更高版本，Apple 芯片或 Intel，DaVinci Resolve 21 或 20（Resolve 20：请从 python.org 安装 Python 3，它自身不带 Python）。
**片段：** `.MP4` 或 `.MXF` 格式的索尼 XAVC，以及 [docs/CAMERAS.md](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/docs/CAMERAS.md) 中列出的摄影机（Panasonic V-Log、Apple Log、DJI D-Log、D-Log 2 与 D-Log M 等），每种都注明读取的可靠程度。脚本全部可以读取。节点可显影 **S-Log3**（S-Gamut3.Cine 或 S-Gamut3）、**S-Log2**、**S-Log**（S-Gamut）以及这些摄影机的曲线。自 3.2.0 起 DJI D-Log M 使用在 Osmo Action 6 上实测的曲线（[docs/DJI_LOG.md](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/docs/DJI_LOG.md)）：对其他 DJI 摄影机这是最佳估计，而非校准。遇到未知配置时节点保持中性并给出提示。

---

## 3. 快速上手

1. 导入素材。打开 **Workspace › Scripts › Log MetaRaw**，点击 **1 · 读取元数据**，再点击 **2 · 写入 Resolve**。
2. 在 Color 页面，把 **Log MetaRaw** 添加为**第一个节点**。它会取得片段的 EI、开尔文值和色调：在这些数值下画面不变。
3. 借助伪色视图，在节点中校正白平衡和曝光。
4. 用 **Toni**（影调）塑造影调。想要某种胶片、古老工艺、录像带或老式相机的质感时，在其后添加 **Log MetaRaw Creative** 节点。
5. 然后接入其余的调色，最后是你的输出 CST / LUT / DRT。

```
Log MetaRaw  →  Log MetaRaw Creative  →  其余调色  →  输出 CST / LUT / DRT
```

![推荐的节点树](images/08-node-tree.png)

> 把节点复制到另一个片段上，它会用那个片段的数据自动重置。

---

## 4. 脚本

**Workspace › Scripts › Log MetaRaw**

![Workspace › Scripts 菜单](images/03-scripts-menu.png)

窗口有一行按钮、一行选项和片段列表。界面语言跟随 Resolve（英语、意大利语、西班牙语、葡萄牙语、简体中文）。脚本只读取文件，绝不修改它们。

![读取元数据后的脚本窗口](images/04-script-window.png)

### 按钮

| 控件 | 作用 |
|---|---|
| **片段菜单** | *整个媒体池* 或 *媒体池中选中的片段*。 |
| **1 · 读取元数据** | 每个片段一行：摄影机、镜头、光圈、快门、EI、白平衡、色彩空间、数据电平。**状态**列显示 `已读取`、拍摄过程中变化的参数（光圈、对焦……），或片段被跳过的原因。点击某一行即可查看读取到的全部数据，分组方式与 Catalyst Browse 相同。 |
| **2 · 写入 Resolve** | 填写媒体池字段（元数据面板、列、用于智能素材箱的关键词、Camera Notes、数据叠印），并修正 Resolve 从 MXF 中读错的值，例如 FX6 上的 *Camera Aperture* `F53343`。 |
| **导出 CSV** | 以 Resolve 的元数据 CSV 格式导出 Resolve 没有对应字段的数值（EI、色调、白平衡模式、对焦距离、拍摄伽马……）。用 **File › Import › Metadata** 导入，并打开 *create custom fields*。 |
| **版本**（右下角） | 点击即可检查 GitHub；有新版本时会变绿。 |

![片段详情，Catalyst 风格](images/05-script-clip-detail.png)

### 选项

| 选项 | 默认值 | 效果 |
|---|---|---|
| **相机标签** | 关 | 把摄影机、伽马和原色加入关键词。 |
| **覆盖元数据** | 开 | 替换 Resolve 已写入的值。关闭时只填写空字段。 |
| **修正数据电平** | 开 | 把每个片段的 *Data Level* 设为 **Full**（log）或 **Video**（709、Cine、HLG）。这才是真正的修正：它对整个项目生效，包括示波器和导出。 |
| **同时设置 Input Color Space** | 关 | 用于色彩管理项目。⚠️ 脚本无法把它改回 *Project*——只能由你手动改回。 |

点击 **2 · 写入 Resolve** 后，数据会出现在媒体池中：

![填写后的媒体池元数据面板](images/06-media-pool-metadata.png)

**速度。** 不解码任何内容：每个片段最多读取元数据轨道的 24 个样本，时间上限为一秒。一个数 GB 的文件只需读取约 100 KB。停止响应的磁盘只会被跳过一次并给出提示，而不会卡住列表。导入后立即运行脚本，可以让节点直接用上现成的数据。

---

## 5. Log MetaRaw 节点

**Color › OpenFX › Log MetaRaw**——第一个节点，放在任何 CST 或 LUT 之前。

![同时包含两个节点的 OpenFX 库](images/07-openfx-library.png)

该节点是**逐点处理**的：每个像素只取决于它自身。它绝不会产生光晕，**Generate LUT** 可以导出它（建议 65 点）。设置按片段保存。

> 节点面板为意大利语。下文标签均附有翻译。

![主节点面板——上半部分](images/09-node-panel-top.png)

| 控件 | 作用 |
|---|---|
| **版本**（顶部） | 显示 `v4.7.0`。每天最多向 GitHub 查询一次最新版本；如果有新版本，会显示 **🟢 v4.7.0 → 4.x.y**，点击会打开适合你系统的安装程序下载页面（`.dmg`、`.exe`、`.deb`/`.rpm`/`.run`）。它自己从不安装任何东西。 |
| **Camera** · **Rileggi metadata**（重新读取） | 读取到的摄影机。*Rileggi* 会重新读取片段，把所有控件恢复为摄影机数值，并把该片段的元数据写入媒体池。约 2 秒内响应。 |
| **Ripresa**（拍摄）· **Decodifica** | *Clip* 可以修改控件；*Camera metadata* 把控件锁定为拍摄时的数值 |
| **Bilanciamento**（平衡）· **Temperatura** · **Tint** | As shot 或预设。在线性光中做 Bradford 色适应，基于相机记录的白点 |
| **Punto bianco**（白点） | Resolve 的吸管：在图像上选一个应为中性的点，Temperatura 和 Tint 自动调整，与渲染使用相同的数学 |
| **Esposizione**（EI） | 曝光指数：EI 加倍 = +1 档 |
| **False color** | Temperatura 上方、Tint 下方和 Esposizione 下方各一个复选框；见下文 |
| **Spazio colore**（色彩空间） | 三个子组。**Ingresso**（输入）：进入节点的 Spazio colore 和 Gamma、Rilevato（检测到的）与 *Ripristina da camera*、Data level、Livello 与 *Ripristina da clip*。**Senza metadata**：*Sblocca controlli* 和拍摄参考值。**Uscita**（输出）：**Tone mapping**（Nessuno/CST、ACES 2.0、Luminanza、Filmico、ACES 1.3、OpenDRT）、Compressione 与 Mappatura gamut、Vibrance luci、Spazio colore 和 Gamma（类似 Color Space Transform；*Timeline* 不转换）、LUT 大小与导出 |
| **Toni**（色调） | Highlights、**Bianco**（档）、Soft Clip、Saturation（−100…+100）。*Mostra tutti i controlli* 加入 Contrast、Shadows、Whites、Blacks、Vibrance 和 **Zone**（Black、Shadow、Light、Specular 的 Exp、Sat、Range 和 Falloff，Contrast Pivot，*Zone* false color）；节点使用它们时会自动出现 |
| **Dati di ripresa**（拍摄数据） | 只读：镜头、焦距、光圈、对焦、快门、EI、白平衡、帧率、ND、机内 LUT。 |

![Avanzate 与 Dati di ripresa](images/14-avanzate-dati.png)

**Spazio colore 详解**

- **Ingresso › Spazio colore / Gamma**（节点输入）——*Automatico*（自动）会询问 Resolve 或读取相机；*Ripristina da camera* 让两者回到该状态。**Rilevato** 显示节点读到的内容。
- **Ingresso › Data level**——当 Resolve 用错误的码值范围解码片段时，修正这一范围。**Livello** 显示读到的范围，*Ripristina da clip* 回到 Automatico。脚本的*修正数据电平*选项会对整个项目进行修正。
- **Ingresso › Stato**（状态）——节点检测到的情况；当有伪色视图开启时也会提示。
- **Senza metadata › Sblocca controlli**——见[第 11 节](#11-特殊情况)。

> 节点中 Tone mapping 为 *Nessuno (CST)* 时，**Rec.709 输出**是一个普通 CST（高光超过 Bianco 会直接被剪切）；任何输出转换都会关闭 Creative 节点。请优先把输出 CST 放在节点树的末尾。

**带场景输出的 tone mapping（3.2.0）。** 选用渲染（ACES 2.0、Filmico、OpenDRT…）时，DaVinci WG / DaVinci Intermediate 这类场景 Spazio colore 和 Gamma 不再被替换为 Rec.709 / Gamma 2.4：为 Rec.709 渲染的画面以该编码传递，便于交给其他插件（Dehancer…）；之后用不带 tone mapping 的 CST 转到 Rec.709 / Gamma 2.4 即可完全还原。显示输出（Rec.709、P3、Rec.2020）不变。

---

## 6. 伪色

每个控件一个视图，位于它所服务的滑块旁（Temperatura 上方、Tint 和 Esposizione 下方）。**视图会替换画面——渲染前请关闭它。**（OpenFX 插件无法在 Resolve 的检视器上画叠加层。）

请先把 *Decodifica* 设为 **Clip**：在 *Camera metadata* 下控件是锁定的。

### 曝光

以 18% 灰为中心、按档分带，采用 ARRI 风格。其余区域全部变为灰色。

![曝光分带](https://raw.githubusercontent.com/Mecena-SRL/SLogMetaRaw/main/docs/falsecolor_bands.png)

| 颜色 | 含义 |
|---|---|
| 绿色 | 中灰（18%） |
| 粉色 | 高一档——肤色 |
| 黄色 | 接近过曝 |
| 红色 | 已过曝 |
| 蓝色 / 紫色 | 深阴影 / 黑色 |

打开视图，对准中灰或肤色，移动 **Exposure** 直到该区域变为绿色（灰色）或粉色（肤色）。

![检视器中的曝光伪色](images/10-falsecolor-exposure.png)

### 色温与色调

原理与 CineMatch 相同。画面变为灰色，偏色会以彩色显示，接近中性的偏色最多放大 8 倍以便看清。

| 视图 | 你看到的 | 该做的 |
|---|---|---|
| Temperature | 蓝色（偏冷） | 提高 Color Temp |
| Temperature | 橙色（偏暖） | 降低 Color Temp |
| Tint | 绿色 | 提高 Tint |
| Tint | 品红 | 降低 Tint |

选一块应为中性的表面，移动滑块直到它保持灰色。交替调整 Temp 和 Tint 几次即可收敛。每个视图只响应自己的滑块。

![色温伪色](images/11-falsecolor-temp.png)

深入了解（意大利语）：[docs/FALSE_COLOR.md](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/docs/FALSE_COLOR.md)

---

## 7. 影调与分区

### Toni（影调）

![Toni 分组](images/12-toni.png)

所有滑块范围为 −100…+100，顺序与 Camera Raw 相同。Highlights 是胶片式肩部；其余滑块是**在以 18% 灰为基准、以档为单位的某段影调范围内进行的曝光调整**：在该范围内，画面像曝光一样整体移动，因此纹理得以保留。任何滑块组合都不会产生色调分离（solarise）。

| 滑块 | 行为 |
|---|---|
| **Contrast** | 围绕 Pivot 旋转。+100 使 Pivot 处的斜率加倍，−100 则减半，两端均有限制。 |
| **Highlights** | 负值：胶片式肩部——在 −100 时，摄影机记录到的最亮值（S-Log3 中约为中灰以上 +6 档）正好落在 **Bianco** 上，没有灰雾，也没有剪切。中灰及以下保持不动，+1 档的肤色最多移动 0.05 档。色相保持不变。正值：高光更有力度。 |
| **Bianco**（白点，以档为单位） | 该最大值所落的位置，也是 Soft Clip 的顶部。**2.5** = 不带色调映射的 CST 下的 Rec.709 白。**如果之后接有 DRT（ACES、AgX、DaVinci），请调到 4–5**，否则高光会被压缩两次。 |
| **Shadows** | 作用于 −1 档以下的影调；100 = 2 档。也会提升黑位——用 Blacks 来控制。 |
| **Whites** | 从 +3.5 档到剪切；100 = 1 档。 |
| **Blacks** | 线性薄雾：移动黑位（−3 / +1 档）而不移动中灰。 |
| **Vibrance** | 围绕亮度；保护肤色。 |
| **Saturation** | 围绕亮度；在任何色彩空间中表现一致。 |

**Azzera toni** 会重置该分组。

![Highlights 0 与 −100 对比](images/15-highlights-before-after.png)

![影调曲线](https://raw.githubusercontent.com/Mecena-SRL/SLogMetaRaw/main/docs/tone_curve.png)

> **逐点节点的坦诚代价：** 它压缩的部分，纹理也一起被压缩。

### Zone（分区）

![Zone 分组](images/13-zone.png)

- 四个分区，与 Resolve 的 HDR 调色板相同：**Black、Shadow、Light、Specular**——每个都有 **Exp**（档）、**Sat**、**Range**（边缘，以档为单位）和 **Falloff**（过渡宽度）。
- **Contrast Pivot**——Contrast 旋转所围绕的影调位置。
- **Soft Clip** / **Soft Clip Color**——把高光收拢到一个它们永远不会到达的顶部（在 Bianco 处）。*Color* 决定被收拢的高光是趋向白色（胶片效果）还是保留原本的颜色。这是一种约束，而不是恢复。
- **Zone 伪色**——用对应的分区颜色为每个像素着色。
- **Azzera zone** 会重置该分组。

分区边缘会随 Contrast 一起变化，因此无论使用多少 Contrast，它们都保持在场景档位上。

### Generate LUT

该节点是逐点处理的，因此 Generate LUT 会包含它。请使用 **65 点**：在 ±100 滑块范围内，误差保持在约 3.5 个 S-Log3 码值以内。33 点时，S-Log3 的线性趾部（Shadows +100）误差可达约 10 个码值。某些极端的 Zone 设置（Black 或 Shadow +3）即使在 65 点下也会超过这个数值——这类调色请保留节点实时运行。

深入了解（意大利语）：[docs/TONE_MAPPING.md](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/docs/TONE_MAPPING.md)

---

## 8. Log MetaRaw Creative 节点

一个引擎重做**工艺本身**，而不是模仿结果。场景光解码为线性 Rec.2020 后，变成最多三个带光谱灵敏度的**记录**；每个记录在材料的曲线上曝光，再按该工艺的方式成像：减色染料、加色滤光、纸上的银或铂沉积，或视频信号。每种工艺是一张数字表，面板只显示所选工艺用得到的控件。

| 工艺 | 模拟内容 |
|---|---|
| **彩色负片与拷贝** | 三层各自的反差、趾部与肩部、层间效应、分层颗粒、光晕、带 R G B 印片光的正片；14 种胶片，包括东欧的 Sovcolor、ORWO、Svema、Gevacolor。*Log 输出*给出负片扫描 |
| **反转片**、**黑白** | 幻灯片；黑白可选蓝敏、正色或全色以及补偿后的拍摄滤镜 |
| **Technicolor** 三条与双色 | 分光棱镜的三张负片、染印矩阵、1944 年前的 K 键；双色只有红与绿 |
| **Autochrome**、**Dufaycolor** | 染色淀粉颗粒或规则网屏的加色马赛克，透射观看 |
| **三版分色**、**Kinemacolor** | 顺序曝光：*Intervallo* > 0 时节点读取后续帧，运动的物体分离成彩色（Prokudin-Gorsky） |
| **达盖尔银版**、**火棉胶**、盐纸与蛋白、蓝晒、铂金 | 蓝敏与紫外敏感的沉积、镜面与氧化、片基、边缘、调色 |
| **模拟录像** | 11 种格式，从广播到 VHS LP 与 Betacam SP：亮度与色度带宽、色度延迟、峰化、噪声、磁头切换、掉码 |
| **老式数码** | 10 款相机：削波与拐点、电子锐化、噪声、色度子采样、色带 |

- 放在 Log MetaRaw **之后**。它解码为线性光，输出 Rec.709 · Gamma 2.4（放映拷贝），选 *Log 输出*时保持输入编码。
- 它是**空间**节点，Generate LUT 会排除它。半径随帧高变化；噪声是确定性的，CPU 与 Metal 画面一致。
- 它在同一位置取代了 Detail 节点：用 Detail 保存的调色会以全新的 Creative 打开。

数值是 [docs/CREATIVE.md](docs/CREATIVE.md) 中研究得出的估计，不是任何产品的配置，需要用真实素材校准。尚未在 Resolve 中测试；Metal 由 macOS CI 测试验证。

**4.3.1 新功能。**

- **音频选项一致**：两个音频插件的每个菜单只提供与上方选择相符的项：先是录音机自带的介质、话筒和降噪，再是兼容选项（Nagra 不能录 VHS）；在 *Mix e supporto* 中，调音台决定母带介质，母带决定可转录到什么。
- **片门毛发、灰尘和划痕更真实**：毛发向尖端变细，密度不均，阴影像胶片上一样模糊（Super 8 和拷贝上更明显）；有时卷曲，或是双股纤维。灰尘边缘不规则、大小不一；划痕沿线条改变粗细和强度。
- **带厂商边缘印字的扫描**：边到边视图的片边印有品牌（1990 年前 EASTMAN，之后 KODAK；FUJI、AGFA、ORWO…）、该规格的片号、NITRATE FILM / SAFETY FILM / ESTAR、流水号，1990 年起还有 KeyKode 条码；照相胶片标出帧号。扫描仪光线在齿孔周围和片基切边处有光晕。新增「扫描过扫」控制。
- **拷贝上的声带**：边到边扫描时，35 mm 或 16 mm 拷贝按 SMPTE 位置显示声带：光学声带（变密度、变面积、Dolby
  Stereo），1993 年起片孔之间的 Dolby Digital、DTS 和 SDDS，2004 年起青色声带；Super 8 和 16 mm 可带磁条。新菜单
  *Colonna sonora della copia*（按年代或手动）。

**4.3.0 新功能。**

- **按画幅筛选胶片**：选定摄影机后只显示该画幅生产过的胶片，涵盖所有厂商并使用该画幅的编号（16 mm 中 500T 为 7219）；完整清单只需勾选即可。
- **扫描视图**：仅画面、带片门边缘的画面，或带齿孔、画格线和相邻画格的整条胶片，按各画幅的真实尺寸。片门可选方形、圆角或锉开。
- **负片原貌**：透光观看的彩色负片，在橙色片基上呈互补色，带有自身的颗粒。
- **片基材料**：硝酸片基、醋酸片基或涤纶片基（或按年代和画幅自动选择）及其老化：硝酸片基的琥珀色斑块，醋酸片基的结晶与不稳定。
- **真实的画面晃动**：拍摄、印片和放映各自独立，各有开关；按摄影机产生的**片门毛发**。
- **游戏机**作为观看介质：NES、Master System、Mega Drive、Super Nintendo、PlayStation 与 Saturn，接显像管电视。
- 修复了选择 4.2.0 新增观看介质时的崩溃。

**4.2.0 新功能。**

- **设备 › 型号**：从机器出发（电影摄影机、摄像机、数字电影机、手机），自动载入画幅、磁带、传感器与缺陷；再选厂商与胶片，均为真实名称。*色调*、*色彩*、*纹理* 开关可以只在自己的视频上使用颗粒等单项。
- **模拟视频**：VHS 与 Betacam 磁带逐行重建（FM 噪声、色度延迟、磁头切换、信号脱落），以及摄像机传感器：摄像管拖影与彗尾、CCD 拖尾、条纹管的伪色。
- **按型号的数码相机**：传感器尺寸与混叠、机内锐化、编码器的 8x8 块与色度抽样（从 Motorola RAZR 到 ARRI Alexa）。
- **转录到**：转录到 VHS、Betacam、第三代 VHS、16 mm 显像管录片或 35 mm 胶片输出，颗粒叠加。
- **镜头**：14 支镜头（Cooke、Zeiss Super Speed、Canon K35、Panavision、LOMO、Helios、Petzval…），含畸变、边缘柔化、旋涡、眩光与变形宽银幕拉丝。
- **新的观看介质**：Super 8 放映机、Trinitron、等离子、早期 LCD。

---

## Noise、Stabilize 与 Motion Blur 节点（4.0.0）

它们处理摄影机画面，位于 **Log MetaRaw** 之前。

- **Log MetaRaw Noise** 知道该预期多少噪声、出现在哪里。它从脚本记录中读取摄影机、ISO（或 EI 与原生 ISO）、编码、每像素
  比特数与 4:2:0，并为 Sony FX6、FX30、iPhone 17 Pro、DJI Osmo Action 4 和 5 Pro 提供配置。也可以从含平坦区域的帧中
  测量噪声。
  - *时域*：±1 至 ±3 个相邻帧，按块对齐并逐像素加权，运动部分和剪辑点不会糊在一起。
  - *空域*：亮度与色彩分开处理，分 5 个小波频带。每个系数与其邻域的能量比较，从而保留纹理。
  - 提供已去除噪声的视图、细节与肤色保护，以及在剪辑时关闭所有 Noise 节点的 **Salta Noise ovunque**。
  - 在 Mac 上全部在 Metal GPU 上运行，测试验证其结果与 CPU 一致；其他系统在 CPU 上运行。
  - 配置在用真实样本校准之前都是估计值。[docs/DENOISE.md](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/docs/DENOISE.md)
- **Stabilize** 读取片段的陀螺仪数据（内置 Gyroflow），提供从微抖到摇臂的风格，以及可设关键帧的 **MASTER**。
  **Motion Blur** 基于光流重建快门，例如从 50p 90° 到 25p 180°。两者都来自 Mecena Motion（`motion/`），由 macOS 安装包
  安装，仅限 Apple 芯片。
- **深度采集**是脚本窗口中的一个勾选项：把每一帧的陀螺仪和镜头数据存入 MecenaClipDB，供 Stabilize 使用。

这三个节点都尚未在 Resolve 中用真实片段测试。

## Log MetaRaw Audio（VST3，4.2.0）

Creative 的声音孪生，用于 **Fairlight**（Mac 与 Windows）：一个模块 `Log MetaRaw Audio.vst3` 含两个插件。

- **Ripresa**（录音），用于音轨：录音机（Geloso G.257、Nagra、Uher、Studer、Revox、Walkman、Auricon、爱迪生留声机、钢丝录音机…）、话筒（原配或 RCA 44、U 47、C12、SM58、MKH 416…）、介质与降噪。
- **Mix e supporto**（混音与介质），用于总线与母带：调音台（RCA、EMI REDD.51、Neve、SSL、Mackie）、介质（磁带、卡带、78/45/33 转、VHS、光学声迹、收音机、电话）、转录与收听（电子管收音机、点唱机、电视、影院）。
- 每一级都有开关；饱和、噪声、抖晃、干/湿与输出调整结果。
- 在安装程序中为独立组件，默认勾选。Linux：Resolve 不加载原生 VST3。

数值为根据当年规格与描述得出的估计（[docs/audio/AUDIO.md](docs/audio/AUDIO.md)）；尚未在 Fairlight 中测试。

## 9. 工作流程：每个节点放在哪里

### A——在 DaVinci Wide Gamut 中调色（推荐）

```
Log MetaRaw          Color Space/Gamma: DaVinci WG · DaVinci Intermediate
  → 你的调色（DWG）
  → 输出 CST           DaVinci WG/Intermediate → Rec.709 · Gamma 2.4，DaVinci 色调映射
```

如果之后有色调映射，请把 **Bianco** 设为 4–5。若使用 **Creative**，把它紧接在 Log MetaRaw 之后；它输出 Rec.709 · Gamma 2.4（选 *Uscita Log* 时保持输入编码）：在 DWG 调色中把它放在最后，代替输出 CST。

### B——全程以 log 方式工作

```
Log MetaRaw          Color Space/Gamma: Timeline
  → 你的调色
  → CST / LUT          S-Gamut3.Cine/S-Log3 → 你的输出
```

### C——色彩管理项目（DaVinci YRGB Color Managed / ACES）

在主节点中把 Color Space/Gamma 保持为 **Timeline**。只有当你希望脚本设置每个片段的输入色彩空间时，才打开脚本的*同时设置 Input Color Space*选项——别忘了之后要手动把它改回 *Project*。

---

## 10. 配方

| 问题 | 位置 | 设置 |
|---|---|---|
| 天空或窗户过曝 | Main › Toni | Highlights −50…−100（之后接 DRT 时：Bianco 调到 4–5） |
| 逆光人脸处于阴影中 | Main › Toni | Shadows +30…+60，Blacks −20…−40 |
| 更有“胶片感” | Main › Toni | Contrast +20…+30，Highlights −60 |
| 阴影噪点且饱和度过高 | Main › Zone | Shadow Sat −30…−50 |
| 高光反射点 | Main › Zone | Specular Exp −1…−2 |

---

## 11. 特殊情况

**来自外部记录器的 ProRes / 无法读取的片段。** 节点保持中性。勾选 **Spazio colore › Senza metadata › Sblocca controlli**，输入拍摄时的 EI、开尔文值和色调：控件随即启用，节点从中性状态开始。

**非 log 配置**（Cine、HLG、S-Cinetone）：节点保持中性，并在 *Stato* 中给出提示。

**Data Level 错误。** 如果黑位直出摄影机就显得被提升或压死，说明 Resolve 用错误的码值范围在解码。运行脚本并打开*修正数据电平*（项目范围内的修正），或对单个片段使用 *Spazio colore › Ingresso › Data level*。背景说明（意大利语）：[docs/DATA_LEVELS.md](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/docs/DATA_LEVELS.md)

**没有开尔文值的摄影机**（例如 a6300）：开尔文值会根据光源预设估算，并加以标注。

**性能。** 打开项目不会读取任何文件。打开面板最多等待半秒；慢速磁盘会在后台完成读取，上限 15 秒。

---

## 12. 更新与隐私

- **节点**每天最多向 GitHub 查询一次最新版本，在后台进行。请求中只包含版本号（`User-Agent: SLogMetaRaw/4.7.0`）。
- **脚本**只在你点击其版本号时才检查。
- 点击只会打开本项目 GitHub 发布页中的下载链接。未经你的操作，不会安装任何东西。

![更新提示徽标](images/18-update-badge.png)

**关闭检查：** 创建以下空文件

```bash
touch ~/Library/Application\ Support/SLogMetaRaw/no_update_check
```

**从 1.x 更新。** 1.x 版本的影调（Highlights、Shadows、Contrast、Saturation、Color Boost、Color Recovery）无法转换，会被重置为零。要保留已完成片段的效果，**请在更新前**对该节点运行 Generate LUT。更新后，*Stato* 会显示原来的设置（例如“Toni 1.1 azzerati (H −40, C +15)”）。Exposure、Data Level、Color Space 和 Gamma 不受影响。

---

## 13. 卸载

在 DMG 中双击 **Disinstalla Log MetaRaw.command**（第一次请右键 › 打开）。它会：

1. 列出将要移除的全部内容（所有 1.x 和 2.x 版本、旧名称 *SonyMeta*、开发版安装、缓存、设置、日志）；
2. 要求你先退出 Resolve；
3. 询问是否同时删除导出的 CSV；
4. 检查确认没有残留。

使用 `--dry-run` 运行可以在不改动任何内容的情况下，预览将会移除的内容。已经写入 Resolve 项目的元数据会保留——它属于项目本身。

![终端中的卸载程序](images/20-uninstaller.png)

---

## 14. 故障排查 / 常见问题

**Creative 节点不见了 / 面板看起来是旧版本。**
Resolve 正在使用旧的插件缓存。退出 Resolve，删除 `OFXPluginCacheV2.xml`（安装程序通常会自动完成），然后重启。

**节点什么都没做。**
在拍摄时的数值下，这是设计行为。检查 *Decodifica* 是否为 **Clip**，并查看 *Spazio colore › Ingresso › Stato*：它会说明配置文件是否不是 log，或元数据是否缺失。

**我的渲染结果里出现了伪色。**
有一个视图被遗留在打开状态。渲染前请关闭所有伪色视图。

**高光看起来被压缩了两次 / 发暗。**
节点之后接有 DRT（ACES、AgX、DaVinci 色调映射）：把 **Bianco** 调到 4–5。

**脚本跳过了某个片段。**
查看 *状态* 列：它会说明原因（不支持的文件格式、磁盘无响应等）。

**FX6 上出现“Camera Aperture F53343”。**
这是 Resolve 对 MXF 的误读；**2 · 写入 Resolve** 可以修正它。

**macOS 无法打开安装程序。**
它未签名：右键 › 打开（或 系统设置 › 隐私与安全性 › 仍要打开）。

---

## 15. Linux 与 Windows（实验性）

该插件也可以用 CMake 为 Linux 和 Windows 编译。这些移植版本仅使用 **CPU** 渲染（尚无 Metal、CUDA 或
OpenCL 支持），且尚未在 DaVinci Resolve 内部测试过：目前仍以 macOS 版本为官方支持对象。

**Linux**（从 [Releases](https://github.com/Mecena-SRL/SLogMetaRaw/releases) 下载适合你发行版的文件）：

| 文件 | 适用于 |
|---|---|
| `slogmetaraw_<版本>_amd64.deb` | Ubuntu、Debian、Mint：`sudo apt install ./slogmetaraw_*.deb` |
| `slogmetaraw-<版本>-1.x86_64.rpm` | Rocky、Alma、RHEL、CentOS、Fedora：`sudo dnf install ./slogmetaraw-*.rpm` |
| `SLogMetaRaw-<版本>-linux-x86_64.run` | 任意发行版：`sh SLogMetaRaw-*.run`（免 sudo 用 `--user`，卸载用 `--uninstall`） |
| `SLogMetaRaw-<版本>-linux-x86_64.tar.gz` | 同上，未打包版本：运行其中的 `install.sh` |

插件会安装到 `/usr/OFX/Plugins`；Python 库安装到 `/usr/lib/slogmetaraw`（.deb/.rpm）或
`~/.local/share/SLogMetaRaw`（.run、.tar.gz）。请重启 Resolve。只需 Python 3.6 及以上版本。该二进制基于
glibc 2.28 编译，可在 Rocky/Alma/RHEL 8+、Ubuntu 20.04+ 和 Debian 10+ 上运行。

**Windows：** 请自行用 `powershell -File packaging\windows\build_package.ps1` 编译（需要 cmake、Visual Studio
Build Tools、python；Inno Setup 为可选，用于生成 `.exe`）。状态文件位于 `%APPDATA%\SLogMetaRaw`。

向仓库推送 `v*` 标签会让 CI 自动把 Linux 安装包（以及尽力而为的 Windows 安装包）附加到一个**草稿** GitHub
Release——目前仍缺少的内容（GPU 加速、与 macOS 等效的、经过测试的图像处理管线）见[已知限制](#16-已知限制)。

---

## 16. 已知限制

- Resolve 自带的 Camera Raw 面板和陀螺仪稳定无法为 MP4 解锁：它们位于 Resolve 的解码器内部。Log MetaRaw 重建的是色彩控件，并不是打开 Resolve 内部的某扇门。
- S-Log2 按照索尼文档实现；Resolve 自带的 S-Log2 曲线与之相差约 0.15 档。
- 尚需在更多文件上验证：XAVC HS（HEVC）、HLG、S-Cinetone、电动变焦。
- 仅在 macOS 上的 Resolve Studio 21.1 中测试过。Linux 和 Windows 版本仅支持 CPU 渲染，且尚未在 Resolve 内部测试过（见[第 15 节](#15-linux-与-windows实验性)）。
- 独立的业余项目，按现状分发，不提供任何担保，也不对专业用途承担责任。与 Sony 或 Blackmagic Design 无隶属关系，也未获其认可。

---

**Ivan Mazzone + Claude** · [github.com/ivan-94m](https://github.com/ivan-94m) · [@ivan_94m](https://instagram.com/ivan_94m) · [GNU GPL v3.0 或更高版本](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/LICENSE) · [更新日志](https://github.com/Mecena-SRL/SLogMetaRaw/blob/main/RELEASE_NOTES.md)
