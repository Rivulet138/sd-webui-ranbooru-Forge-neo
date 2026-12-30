# Ranbooru Forge Neo

Ranbooru 是面向 Stable Diffusion WebUI Forge / Forge Neo 的 Booru 标签与提示词扩展。它可以从多个 Booru 站点获取帖子标签，清理并写入 txt2img / img2img，也可以把结果保存到本地 SQLite 缓存，用于连续生成、筛选、维护、自然语言转换和批量交接。

![Ranbooru](pics/logo.png)

![Ranbooru 面板](pics/ranbooru.png)

## 安装

本分支面向使用 **Gradio 6.34.0** 的 Forge Neo。在 Forge Neo 根目录执行：

```powershell
git -C extensions clone -b gradio-6.34 --single-branch https://github.com/Rivulet138/sd-webui-ranbooru-Forge-neo.git sd-webui-ranbooru-reforge
```

重启 Forge Neo，然后在浏览器执行一次 `Ctrl + F5`。

更新已在 `gradio-6.34` 分支上的安装（在 Forge Neo 根目录执行）：

```powershell
git -C extensions/sd-webui-ranbooru-reforge pull --ff-only
```

扩展只声明并安装自身需要的依赖：

```text
requests-cache>=1.2,<2
```

Gradio、Pillow、NumPy 等由 Forge 主程序提供，不由本扩展重复安装。

## 快速开始

1. 打开 Forge Neo 的 txt2img 或 img2img 页面。
2. 在输入区填写“搜索 Tag”，展开 `Ranbooru`。
3. 勾选 `Enabled`，选择 `Booru`，按需填写标签、分级、过滤和排序选项。
4. 点击“生成提示词”。生成结果会写入当前页面的 Prompt 输入框，不会自动开始生图。
5. 需要重复使用时，在同一个 `Ranbooru` 面板的“缓存采集”页建立本地缓存，并在该页勾选“生成时使用缓存”。

Ranbooru 在 txt2img 与 img2img 中使用独立的组件 ID；txt2img 的历史 ID 仍保持兼容。

## 功能概览

- 支持 Safebooru、Danbooru、AIBooru、Gelbooru、Rule34、e621、XBooru、Konachan 和 yande.re。
- 支持按搜索 Tag、Post ID、分级、标签分类和排序方式获取帖子。
- 支持清理坏 Tag、自定义排除、通配符排除、下划线转空格、乱序、Tag 数量限制、背景和颜色调整。
- 支持追加到后面、追加到前面、替换和只输出四种 Prompt 写入方式。
- 支持在线请求缓存、批次复用同一 Prompt、批次复用同一种子，以及多个提示词混合。
- 支持把 Booru 图片送入 img2img 或 ControlNet，并调用 DeepBooru 追加或替换标签。
- 支持从 `user/search` 和 `user/remove` 文件夹读取搜索 Tag 与排除 Tag。
- 支持 LoRAnado：从指定 LoRA 子目录随机选择 LoRA，设置数量、权重范围、自定义权重，并锁定上一轮组合。
- 支持 SQLite 本地缓存：采集、顺序读取、循环读取、搜索、删除、去重、整理、恢复、备份、导入和导出。
- 支持将缓存 Tag 转换为自然语言 Prompt；转换失败或没有转换结果时，仍可使用原始 Tag。
- 可选接入 LLM Prompt Studio：通过“导入导出”页交换 `prompt_batch.v1` 文件，不改变原始 Tag。

## 面板说明

Ranbooru 会嵌入 txt2img 和 img2img 的 Prompt 输入区域。顶部常用控件包括：

| 控件 | 作用 |
| --- | --- |
| `搜索 Tag` | 输入 Booru 搜索条件，多个 Tag 用逗号分隔 |
| `Prompt` | 当前将写入 Forge 的提示词 |
| `生成提示词` | 获取、清理并写入提示词，不直接开始生图 |
| `Enabled` | 启用在线 Booru 取词链路 |
| `Booru` | 选择来源站点 |

### 在线取词

在线取词控件位于 `Ranbooru` 折叠面板内：

- `Tag 分类`：在支持的站点选择 `general`、`character`、`copyright`、`artist`、`meta` 等分类。
- `页数`：在线取词使用的最大页数；缓存采集页数在“缓存采集”页单独设置。
- `Post ID`：填写后直接读取指定帖子；留空时按搜索条件获取帖子。
- `分级`：按照站点支持的分级筛选。
- `清理坏 Tag`：移除水印、文字、签名、打码等默认排除标签。
- `排除 Tag`：填写自定义排除标签，支持以 `*` 结尾的前缀匹配。
- `打乱 Tag`：随机调整标签顺序。
- `下划线转空格`：将标签中的 `_` 替换为空格。
- `批次同 Prompt`：同一个 Forge 批次复用同一条 Prompt。
- `Limit tags` / `Max tags`：按比例或最大数量限制标签。
- `Change Background` / `Change Color`：添加、移除或调整背景和颜色相关标签。
- `Sorting Order`：按随机、高分或低分选择帖子。
- `Write mode`：选择追加到后面、追加到前面、替换或只输出。

Gelbooru 和 Rule34 可能需要 `API Key` 与 `User ID`。凭据只在服务器端保存，不会以明文重新回填到浏览器。

### Img2Img

`Img2Img` 区域提供以下选项：

- `Use img2img`：将在线获取的图片作为 img2img 输入。
- `Send to Controlnet`：将图片发送到 ControlNet（需要已加载并可用的 ControlNet）。
- `Denoising`：设置 img2img 去噪强度。
- `Use last image as img2img`：使用上一张生成图片。
- `Crop Center`：裁剪输入图像中心区域。
- `Use Deepbooru`：调用 Forge 的 DeepBooru 模型分析图片。
- `Deepbooru Tags Position`：把 DeepBooru 标签添加到前面、后面，或替换现有标签。

本地缓存只保存 Prompt 和帖子元数据，不保证源图片仍然可以访问；没有可用源图片时，图片注入链路会跳过。

### File

可以从扩展用户目录读取文件驱动的搜索和排除标签：

```text
user/search/tags_search.txt
user/remove/tags_remove.txt
```

每行可写一组逗号分隔的 Tag。勾选对应的 `Use tags_search.txt` 或 `Use tags_remove.txt`，选择文件后点击 `Refresh` 刷新文件列表。

### Extra

- `Mix prompts`：从多个帖子混合标签。
- `Chaos Mode` / `Chaos Amount %`：调整提示词的随机混合程度。
- `Negative Mode`：将对应结果作为负面提示词处理。
- `Use same seed for all pictures`：批次内复用同一种子。
- `Use cache`：启用当前缓存工作区的连续取词。

### LoRAnado

LoRAnado 是 Ranbooru 外部的独立折叠面板。可以设置：

- LoRA 子目录。
- 每次使用的 LoRA 数量。
- 最小和最大权重。
- 自定义权重列表。
- 是否锁定上一轮 LoRA 组合。

## 本地缓存

缓存功能已嵌入 `Ranbooru` 面板，不再单独显示“本地缓存工作区”面板。缓存状态会显示当前记录数和读取位置，并定期检查其他页面或操作产生的数据库变化。

### 缓存采集

“缓存采集”使用当前 Booru、搜索 Tag、分级和过滤设置，按页抓取帖子并写入 SQLite：

- 设置 `采集页数`、`起始页` 和是否 `追加到现有缓存`。
- 完全相同的 Tag 自动去重。
- 可启用最低 Score 过滤。
- 可填写“必须全部包含”“必须任意包含”和“排除任意 Tag”。
- 点击“开始采集”执行抓取。
- 在采集设置下方选择是否 `生成时使用缓存`、是否 `读到末尾后循环`、是否优先使用转换后的 Prompt，以及 Prompt 写入方式。

“生成时使用缓存”打开后，Forge 每次生成按当前读取位置取一条记录；打开循环读取后，到达末尾会回到第一条。

### 自然语言转换

“自然语言转换”需要一个 OpenAI 兼容的 HTTP 服务：

- 填写服务地址、API Key、模型和请求超时。
- 选择系统代理、直连或自定义代理。
- 点击“检测可用模型”检查服务并选择模型，也可以手动填写模型 ID。
- 支持 `Krea 2｜紧凑自然语言（推荐）` 和 `Anima 标签` 预设。
- 填写缓存序号范围，例如 `1-100,205`。
- 可只转换尚未转换的记录。
- 使用“预览所选缓存”“转换并保存”“停止转换”和“清除所选转换结果”管理转换任务。

自然语言结果保存在缓存记录中，原始 `tags_prompt` 不会被覆盖。启用“优先使用转换后的 Prompt”时，仅对已有有效转换结果的记录使用转换文本；未转换记录仍使用原始 Tag。

### 缓存管理

“缓存管理”支持：

- 按关键字搜索缓存。
- 查看并选择记录的稳定 ID 和 Prompt。
- 按 Tag 删除匹配记录。
- 按序号或范围删除记录。
- 从第一条重新读取。
- 撤销上次删除。
- 清理完全重复 Tag。
- 按相似度整理 Tag，并设置每组保留条数。
- 清空全部缓存。

删除、覆盖和整理操作会使用数据库事务与备份机制；涉及破坏性操作时，结果区域会显示操作结果和备份信息。

### 导入导出

“导入导出”支持：

- 导入 JSON 或 CSV。
- 导入前检查文件，查看预计写入、重复和空记录数量。
- 追加导入或覆盖导入。
- 按来源去重。
- 导出 JSON 或 CSV。
- 手动备份 SQLite 数据库。

## 支持站点

| 站点 | 普通抓取 | Post ID | Tag 分类 | 凭据 |
| --- | --- | --- | --- | --- |
| Safebooru | 支持 | 支持 | 支持 | 不需要 |
| Danbooru | 支持 | 支持 | 支持 | 不需要 |
| AIBooru | 支持 | 不支持 | 支持 | 不需要 |
| Gelbooru | 支持 | 支持 | 不适用 | 可选 API Key / User ID |
| Rule34 | 支持 | 支持 | 不适用 | 可选 API Key / User ID |
| e621 | 支持 | 支持 | 支持 | 不需要 |
| XBooru | 支持 | 支持 | 不适用 | 不需要 |
| Konachan | 支持 | 不支持 | 不适用 | 不需要 |
| yande.re | 支持 | 不支持 | 不适用 | 不需要 |

站点接口可能限流。网络超时、连接错误或 HTTP 429 会按站点客户端执行有限重试。

Safebooru 的帖子查询最多接受 2 个搜索 Tag。超过限制时，Ranbooru 会在请求前提示减少条件；批量需求可以改用“缓存采集”分批抓取。

## 跨插件联动

Ranbooru 与 LLM Prompt Studio 使用 `prompt_batch.v1` 交换逐条缓存 Prompt：

```text
Ranbooru 缓存
  -> 导出 JSON（保留 prompt.positive 原始 Tag）
  -> 兼容工具转换、扩写或润色
  -> 导入 JSON（结果写入 prompt.processed）
  -> Forge txt2img / img2img
```

当前 Ranbooru 没有直接把当前筛选结果发送到 LLM 的独立批量按钮；需要先导出 JSON，再由兼容工具处理后导入。LLM 处理结果写入 `prompt.processed`，导入缓存后保存为独立的自然语言字段，不覆盖 `prompt.positive` 或原始 Tag。未安装 LLM Prompt Studio 时，在线取词、缓存和 Forge 写入仍可独立使用。

PNG Prompt Collector 使用独立的 PNG -> LLM 链路，不属于 Ranbooru 的缓存导入入口。

## 凭据与数据目录

扩展数据保存在自身的 `user` 目录：

```text
user/
|-- cache/tag_cache.db
|-- cache/ranbooru_http_cache.sqlite
|-- credentials/credentials.json
|-- search/tags_search.txt
`-- remove/tags_remove.txt
```

- `tag_cache.db` 保存原始 Tag、清理后的 Prompt、来源、Post ID、评分、分级和源地址等信息。
- `credentials.json` 可能保存 Booru 凭据和自然语言服务设置，不应提交到 Git 或分享给他人。
- 勾选在线请求缓存后，`requests-cache` 会在 `user/cache/ranbooru_http_cache.sqlite` 保存约 1 小时的 HTTP 缓存；未启用时不会使用该缓存。

## 开发与验证

```powershell
cd extensions/sd-webui-ranbooru-reforge
$env:PYTHONPATH='.'
python -m unittest discover -s tests -v
python -m compileall -q scripts tests
```

项目要求 Python `>=3.10,<3.14`，当前扩展版本为 `1.1.0`。

## 已知边界

- 同步 HTTP 请求开始后不能被强制中断；取消会在当前请求返回或超时后生效。
- 本地缓存保存的是 Prompt 和元数据，不保证远端图片长期可访问。
- 不建议多个独立 Forge 进程同时写入同一个缓存目录。
- 修改 Python 或样式后需要重启 Forge，并执行 `Ctrl + F5`。
- ControlNet、DeepBooru、LLM Prompt Studio 等联动依赖宿主 Forge 或对应扩展已安装并正常工作。

## 反馈与致谢

问题和建议请提交到本仓库的 Issues。项目基于 [liming123332/sd-webui-ranbooru-reforge](https://github.com/liming123332/sd-webui-ranbooru-reforge) 继续维护和增强，感谢原作者及贡献者。

请遵守各 Booru 站点的服务条款、内容规则和 API 频率限制。
