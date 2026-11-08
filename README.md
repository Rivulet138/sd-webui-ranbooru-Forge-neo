# Ranbooru Forge Neo

面向 Stable Diffusion WebUI Forge / Forge Neo 的 Booru Prompt 与本地 Tag 缓存扩展。它可以在线获取 Booru 标签、清理并写入 txt2img / img2img，也可以建立 SQLite 缓存、顺序取词和批量管理，并将筛选后的 Tag Prompt 交给 LLM Prompt Studio 处理。

![Ranbooru](pics/logo.png)

![Ranbooru 面板](pics/ranbooru.png)

## 核心功能

- 支持 Safebooru、Danbooru、AIBooru、Gelbooru、Rule34、e621、XBooru、Konachan 和 yande.re。
- 支持按 Tag、Post ID、评分、分级、标签分类和排序方式获取内容。
- 支持清理坏 Tag、自定义排除、下划线转空格、乱序、Tag 数量限制、背景和颜色处理。
- 支持追加到后面、追加到前面、替换或只输出四种 Prompt 写入方式。
- 使用 SQLite 保存本地 Tag 缓存，支持顺序读取、循环读取、搜索、删除、去重、备份、撤销和导入导出。
- 可在缓存工作区将 Tag 转换为自然语言 Prompt；原始 Tag 始终保留。
- 自然语言转换提供 `Krea 2｜紧凑自然语言（推荐）` 和 `Anima 标签` 两种模型预设；Anima 预设保持 Danbooru 标签顺序并区分 Base/Turbo 与 Aesthetic 的质量词规则。
- 可将筛选后的 Tag Prompt 发送到 LLM Prompt Studio；格式转换、扩写和润色由 LLM Studio 的对应模型模板负责，原始 Tag 不会被覆盖。
- Ranbooru → LLM Prompt Studio 使用 `prompt_batch.v1` 交换逐条 Prompt；PNG Prompt Collector 走独立的 PNG → LLM 链路。
- 保留 Img2Img、ControlNet、DeepBooru、LoRAnado、Chaos 和文件驱动 Tag 池。

## 推荐工作流

1. 在“搜索 Tag”输入区填写标签，在“Ranbooru”中选择站点，点击“生成提示词”。
2. 需要重复使用时，在“本地缓存工作区 → 缓存采集”采集缓存，并在下方设置生成使用方式。
3. 需要模型化转换、润色或扩写时，在 LLM Prompt Studio 的 Ranbooru 联动区点击“载入到 LLM 批处理”，即可按筛选结果批量处理，原始 Tag 始终保留。
4. 通过 `prompt_batch.v1` 将 Ranbooru 的筛选结果传递到 LLM Studio。

页面状态会显示来源、缓存数量和最近一次操作。目标扩展未加载时，原始取词和缓存仍可独立使用，刷新 Forge 后可再次交接。

## 安装

在 Forge Neo 的 `extensions` 目录执行：

```powershell
git clone -b kemomimi --single-branch https://github.com/Rivulet138/sd-webui-ranbooru-Forge-neo.git sd-webui-ranbooru-reforge
```

重新启动 Forge Neo，然后在浏览器执行一次 `Ctrl + F5`。

更新现有安装：

```powershell
cd E:\sd-webui-forge-neo\extensions\sd-webui-ranbooru-reforge
git pull --ff-only origin kemomimi
```

扩展只安装自身声明的 `requests-cache>=1.2,<2`。Gradio、Pillow、NumPy 等包由 Forge 主程序管理。

## 面板说明

Ranbooru 同时嵌入 txt2img 和 img2img。顶部的 `Tag Prompt` 是当前写入内容，`生成提示词` 用于只更新 Prompt，不开始生图。

### 推荐工作流

1. 在对应生成页面填写搜索标签，点击“生成提示词”。
2. 需要批量复用时打开“本地缓存工作区”，先采集，再勾选“生成时使用缓存”。
3. 可将当前批次通过 `prompt_batch.v1` 发送到 LLM Prompt Studio；转换结果会回写到输出框，原始 Tag 保留。

两个生图页使用独立的 DOM ID（`ranbooru_*` 与 `ranbooru_*_img2img`），避免 Gradio 重复 ID 导致脚本和浏览器自动化失效；旧 txt2img ID 保持兼容。

### Ranbooru

在线抓取和即时生图区域。

| 控件 | 作用 |
| --- | --- |
| `Enabled` | 启用在线 Booru 取词链路 |
| `Tags to Search (Pre)` | 输入搜索 Tag，例如 `1girl,solo` |
| `Booru` | 选择来源站点 |
| `Tag Categories` | 在支持的站点选择 general、character、artist 等分类 |
| `Post ID` | 直接读取指定帖子 |
| `Remove bad tags` | 移除水印、文字、元数据等内置坏 Tag |
| `Tags to Remove (Post)` | 移除自定义 Tag，支持 `*` 通配 |
| `Shuffle / Limit / Max tags` | 调整 Tag 顺序和数量 |
| `Write mode` | 追加、前置、替换或只输出 |
| `Use same prompt` | 当前 Forge 批次中的所有图片复用同一条结果 |
| `Use same seed` | 当前 Forge 批次中的所有图片复用同一种子 |

Gelbooru 和 Rule34 可填写 API Key / User ID。凭据保存在服务器端，重新打开页面时不会把明文回填到浏览器。

### Tag 缓存管理

这是本地缓存的主工作区，分为四个标签页。

#### 缓存采集

使用上方搜索 Tag 和 Ranbooru 站点设置，批量采集指定页数到 SQLite。可设置起始页和追加/覆盖；完全相同 Tag 自动去重。覆盖只在抓取完整成功后替换旧缓存。

采集筛选支持最低 Score、必须全部包含、必须任意包含、排除任意 Tag；这些条件过滤返回的帖子，不改变上方的远端搜索 Tag。

生成使用方式直接放在采集下方：

- **生成时使用缓存**：每次生成按顺序取词。
- **读到末尾后循环**：末尾自动回到第一条。
- **优先使用转换后的 Prompt**：有有效转换结果时使用它，否则回退到原始 Tag。
- **提示词写入方式**：追加、前置、替换或只输出。

缓存状态每 3 秒自动检测变化，包括生成推进的读取位置、采集、导入、删除及其他页面的数据库写入。未变化时不重复扫描缓存。

#### 自然语言转换

填写 OpenAI 兼容服务地址和 API Key，选择连接方式，然后点击“检测可用模型”。下拉框支持选择检测结果，也允许手动输入模型 ID；检测失败不会清空当前模型。

“保存连接与模型”会保存服务地址、模型名称、API Key、超时、预设和代理配置；转换开始时也会保存。已保存的 API Key 不回填到浏览器，地址不变时留空沿用。

- **系统代理**：遵循系统/环境代理及 NO_PROXY，本地服务默认直连。
- **直连**：忽略代理配置。
- **自定义代理**：填写 HTTP、HTTPS 或 SOCKS 代理地址。SOCKS 需要宿主环境已有 SOCKS 支持。

模型检测与转换使用同一连接方式。模型名称与转换结果一起保存，原始 Tag 保留。填写缓存序号范围（如 `1-100,205`），预览后转换；可只转换缺失项，也可停止当前批次。

#### 缓存管理

搜索结果可点击选中，直接查看原始或转换后的 Prompt。批量删除、整理与恢复、清空缓存分别折叠，避免与日常搜索混排。支持按 Tag/序号删除、去重和撤销上次删除。

可见序号为 `1..总数`，选中记录使用稳定的数据库 ID。删除、覆盖和整理按原有事务与备份机制执行。

#### 导入导出

导入与导出分列显示。上传 JSON/CSV 后可先检查文件，再追加或覆盖导入。导出后显示可下载文件；数据库备份单独保存到服务器。

#### LLM Prompt Studio

在 LLM Prompt Studio 自己的“缓存 → Ranbooru 缓存联动”区域自动检测数据库路径，预览、同步或载入 LLM 批处理，不需要 Ranbooru 额外交接面板。

### Img2Img

可把在线 Booru 图片送入 img2img 或 ControlNet，也可调用 DeepBooru 分析图片。仅使用本地 Tag 缓存时没有可靠的源图片，因此图片注入链路会跳过。

### File

从以下文件读取搜索或排除 Tag 组：

```text
user/search/tags_search.txt
user/remove/tags_remove.txt
```

每行是一组逗号分隔的 Tag。

### Extra

提供 Prompt 混合、Chaos / Negative 分流、同种子和在线请求缓存等原有高级选项。

### LoRAnado

从指定 LoRA 子目录随机选择 LoRA，可设置数量、权重范围、自定义权重，并锁定上一次组合。

## 常用流程

### 在线生成

1. 打开 txt2img 或 img2img 底部的 `Ranbooru`。
2. 勾选 `Enabled`，选择站点并输入搜索 Tag。
3. 设置清理和写入方式。
4. 点击 `生成提示词` 预览，或直接开始 Forge 生图。

### 缓存连续生成

1. 在 `缓存采集` 建立或追加缓存。
2. 在 `缓存采集` 下方勾选 `生成时使用缓存`。
3. 根据需要启用循环读取。
4. 开始 Forge 批次或连续生成；每张图按顺序取得一条记录。

### 送入 LLM 批处理

1. 在 LLM Prompt Studio 的 Ranbooru 联动区填写 `tag_cache.db` 路径。
2. 预览并按来源、分级、评分和数量筛选缓存。
3. 点击“载入到 LLM 批处理”，选择格式转换、扩写或润色。
4. 在 LLM Studio 中写入 txt2img/img2img 或导出结果。

## 支持站点

| 站点 | 普通抓取 | Post ID | Tag 分类 | 凭据 |
| --- | --- | --- | --- | --- |
| Safebooru | 支持 | 支持 | 支持 | 不需要 |
| Danbooru | 支持 | 支持 | 支持 | 不需要 |
| AIBooru | 支持 | 不支持 | 支持 | 不需要 |
| Gelbooru | 支持 | 支持 | - | 可选 API Key / User ID |
| Rule34 | 支持 | 支持 | - | 可选 API Key / User ID |
| e621 | 支持 | 支持 | 支持 | 不需要 |
| XBooru | 支持 | 支持 | - | 不需要 |
| Konachan | 支持 | 不支持 | - | 不需要 |
| yande.re | 支持 | 不支持 | - | 不需要 |

在线接口可能限流。超时、连接错误或 HTTP 429 会按站点请求逻辑执行有限重试。

Safebooru 当前 API 的帖子查询最多接受 2 个搜索 Tag。Ranbooru 不会再为 Safebooru 自动追加 `-animated`；输入超过 2 个 Tag 时会在请求前提示减少查询条件，批量需求请使用 Tag 缓存分批抓取。

在线生成模式会从 Safebooru 第 1 页读取结果，再从返回的帖子中随机选择；`Max Pages` 仍用于 Tag 缓存的逐页抓取。这样单个稀有 Tag 不会因为随机命中空页而被误判为无结果。

## 跨插件链路

Ranbooru 与 LLM Prompt Studio 使用 `prompt_batch.v1` 交换逐条 Tag Prompt。PNG Prompt Collector 是独立的 PNG → LLM 链路：

```text
Ranbooru 缓存
  -> 一条 Tag Prompt
  -> LLM Prompt Studio 格式转换 / 扩写 / 润色
  -> Forge txt2img / img2img

PNG Prompt Collector
  -> 一图一条 positive Prompt
  -> LLM Prompt Studio 格式转换 / 扩写 / 润色
  -> Forge txt2img 正面 Prompt
```

LLM 处理结果保存在批次记录的 `prompt.processed`，不会覆盖 Ranbooru 的原始 Tag 缓存。

未安装其他插件时，Ranbooru 的在线抓取、本地缓存、LLM 联动和生图链路仍可独立使用。

## 数据目录

```text
user/
|-- cache/tag_cache.db
|-- credentials/credentials.json
|-- search/tags_search.txt
`-- remove/tags_remove.txt
```

- `tag_cache.db` 保存原始 Tag、清理结果、来源、Post ID 和 Score。
- `credentials.json` 保存 Booru 与 LLM 凭据，不应提交或分享。
- 数据库操作使用事务；删除、覆盖和整理操作支持备份与撤销。

## 开发与验证

```powershell
cd E:\sd-webui-forge-neo\extensions\sd-webui-ranbooru-reforge
E:\sd-webui-forge-neo\venv\Scripts\python.exe -m unittest discover -s tests -v
E:\sd-webui-forge-neo\venv\Scripts\python.exe -m ruff check scripts tests
E:\sd-webui-forge-neo\venv\Scripts\python.exe -m compileall -q scripts tests
```

当前版本：`1.1.0`，支持 Python `>=3.10,<3.14`。

## 已知边界

- 同步 HTTP 请求开始后不能被强制中断；取消会在当前请求返回或超时后生效。
- 本地缓存只保证 Prompt 数据，不保证源图片仍可访问。
- 不建议多个独立 Forge 进程同时写入同一个缓存目录。
- 修改 Python 后需要重启 Forge，并执行 `Ctrl + F5`。

## 致谢

本项目基于 [liming123332/sd-webui-ranbooru-reforge](https://github.com/liming123332/sd-webui-ranbooru-reforge) 继续维护和增强。请遵守各 Booru 站点的服务条款、内容规则和 API 频率限制。

