# CTF 压缩包附件能力审计与最小实现方案

审计日期：2026-11-05。项目：`C:\xjs\rexak-agent`。

本轮只读审计当前工作区源码，仅新增本报告。没有修改产品源码、Prompt、配置或数据库，没有连接靶场、调用模型、部署、重启服务或 commit/push。源码行号对应本次工作区，不代表 Git HEAD，也不代表远端安装状态。

## 1. 结论

**现有 Shell 和文件分析工具基本足够，缺失的是把已授权的原始附件交付到正确 Kali 工作目录的产品链路。推荐方案 B：补齐一项通用附件文件交付能力，解压、目录探索和源码分析继续使用现有工具，不新增专用 ZIP 工具。**

关键事实：

1. ZIP 并非不能上传。`.zip` 属于允许保存原件的类型，原始字节进入控制端 CAS；解析器返回 `unsupported`，明确“不解压或执行”，没有 ZIP 成员目录和正文视图。[E01–E04]
2. Main 有 `run_command`、`run_script` 和工作区文件工具。命令在 Kali 执行，注册受 Executor trusted/command 能力预检控制，不能据静态注册就断言当前服务已可用。[E08–E10]
3. Main 的附件工具读的是控制端解析视图，不返回原始 ZIP 字节或可供 Kali 使用的路径。浏览器虽然可以下载原件，但这不是 Agent→Kali 文件交付接口。[E05–E07]
4. Pi Worker 的六个工具确实通过控制端调用 Kali。它没有用户附件读取工具；`read_evidence` 读取的是获准 Artifact 的脱敏 UTF-8 文本视图，不交付文件。[E12–E16]
5. **共用 CAS 不等于共用附件/Artifact 记录；同属一个 Session 不等于 Main 和 Worker 默认共用 cwd。** 附件不自动创建 `ArtifactRow`，Worker 的文件工具限定其独立子目录。[E02、E13、E15]
6. “附件不传到 Kali”既有 Prompt 约束，也有实际数据流缺口；但不能把它说成任意 Shell 都无法绕过的操作系统级隔离。现有 trusted bash 本来就不是容器或独立 Linux 用户沙箱。[E17、E18]

因此，仅修改 Prompt 无法打通当前 ZIP 链路；也没有证据支持“已有 bash，因此已支持上传 ZIP 分析”。

## 2. 当前附件数据链路

### 2.1 从浏览器文件到控制端原件

```text
浏览器 File（用户本地文件的内容，并非本地路径）
  → POST /api/sessions/{session_id}/attachments?filename=...
  → 临时流文件 + 大小检查 + SHA256
  → ArtifactStore.write_stream 保存完整原件
  → app.attachments：Session、owner、文件名、哈希、CAS key、状态
  → 隔离解析器
      文本/PDF/DOCX：另存解析 JSON
      普通 ZIP：unsupported，不读取 ZIP 成员
  → 发送消息时 attachment_ids 绑定 command/message
  → Main 上下文获得附件元数据，按需调用附件工具
```

- 前端 `uploadAttachment` 发送 `File` 内容，携带本机会话、CSRF 和上传幂等键；没有把用户 Windows 路径当作 Kali 路径。[E01]
- 后端 `upload_attachment` 先按流计算大小和哈希，再将原件写入 CAS。只有解析状态为 `ready/empty` 才另写提取后的 JSON，所以原件和解析正文是两份不同用途的数据。[E02]
- 原件物理位置为 **`WORKBENCH_DATA_ROOT/artifacts/<sha256前两位>/<sha256>`**，不保留题目文件名作为 CAS 文件名。源码默认数据根为仓库 `data`；本轮未读取现用 `.env`，不能把默认路径认定为实际配置。原始文件名保留在 `AttachmentRow.filename`。[E02、E03]
- 默认普通附件上限为 20 MiB；真实 PE/ELF 头识别后才使用默认 64 MiB 二进制上限。ZIP 中含 ELF 不会让外层 ZIP 获得这个特例。都是配置默认值，未核验运行实例覆盖值。[E02、E27]

### 2.2 Session、消息和 Run 的关系

`AttachmentRow` 直接保存 `session_id`、`owner_id`、`source_message_id`，**没有直接的 run_id 字段**；`source_message_id` 外键实际指向 `commands.id`。[E03]

消息 API 将 `attachment_ids` 写入命令 payload，同时用 `bind_attachments` 将附件从 `temporary` 绑定为 `bound`。Run 通过命令关联输入；它不是“把附件文件复制进 Run 的 Kali 目录”。`list_attachments` 默认列当前 Session 已绑定附件，因此同 Session 后续阶段能够发现历史附件，并非仅本次消息附件。[E05、E06]

`require_session/load_attachment` 在后端核对 owner、Session、删除状态及附件有效状态；模型读取使用 `bound_only=True`。这些权限不是 Prompt 提醒。[E06]

### 2.3 ZIP 支持到哪一层

| 层级 | 当前行为 | 依据 |
| --- | --- | --- |
| 上传类型 | 接受 `.zip`，归为 `application/octet-stream`；不是完整 ZIP 有效性识别 | `file_kind` / `OPAQUE_EXTENSIONS`，E04 |
| 原始字节 | 完整保存，并保留大小、哈希 | `upload_attachment`，E02 |
| 解析 | 普通 ZIP 落入 `unsupported` 分支，`pages=[]`；不列成员、不解压 | `parse_file`，E04 |
| Main 元数据 | 可看到文件名、attachment_id、哈希、大小、不可读状态 | `metadata/list_attachments`，E05–E06 |
| Main 正文/检索 | 返回不支持状态，没有包内源码 | `read_slice/search_attachment`，E05–E06 |
| 原件下载 | 已登录浏览器可下载同 Session 附件原件 | `download_attachment`，E07 |
| 自动交付 Kali | 未找到连接该原件与执行端工作区的产品接口或工具 | E07、E19–E22 |

解析器确实使用了 `zipfile`，但其用途是 **DOCX 容器的有限验证**；不能据此宣称支持普通 CTF ZIP。PE/ELF 的 `binary_profile` 等工具也不递归分析 ZIP 成员。[E04、E23]

### 2.4 附件如何进入 Main 上下文

`WorkingContextMiddleware.abefore_model` 每轮查询附件目录，最多先呈现 5 个附件的元数据，并附正文按需读取提示。Prompt 已明确要求任务涉及附件时主动调用 `list_attachments/read_attachment/search_attachment`。[E17、E24]

所以“发现附件”已有代码和提示支持；“列 ZIP 内文件”没有相应数据视图。这是代码能力缺口，不是 Agent 忘了选择正确 Prompt。

## 3. Main、Worker 和三个文件系统

### 3.1 文件位置不能混用

| 位置 | 谁能通过现有产品接口访问 | 不能假设的事 |
| --- | --- | --- |
| 用户 Windows 本地原文件 | 浏览器由用户选取后上传内容 | Agent/Shell 不因附件元数据获得用户任意本地文件读取权 |
| 控制端 Windows CAS | 附件服务、静态分析服务和已登录下载接口 | Kali 的 `C:\...` 或 `127.0.0.1:8770` 不指向这个控制端文件/服务 |
| Kali Session 工作区 | Main 文件工具和命令工具 | 不与控制端 CAS 自动同步 |
| Kali Worker 子目录 | 当前 Worker 的六工具；同 Session Main 可从其根目录定位子目录 | 不是 Main cwd，也不是所有 Worker 的公共目录 |

控制端和浏览器可能运行于同一台 Windows 机器，但上传协议仍只处理被选中文件的内容；这是权限和数据流区分，不要求三台独立物理机器。[E01、E02]

### 3.2 Main 的实际工具

- `build_tools` 无条件装配附件工具和二进制静态分析工具；默认文件工具开启，包括 `list_files/read_file/write_file/edit_file/edit_file_batch/glob_files/search_files`。这些文件操作走 Executor，`workspace_id` 由后端设置为当前 Session ID。[E08、E11]
- 命令能力满足预检时装配 `run_command/run_script/start_monitor`。`run_command` 支持 Shell 文本、管道、重定向及 heredoc，也支持不经 Shell 拼接的 argv；cwd 相对于 Kali Session 工作区。[E08–E10]
- Executor 将 `workspace_root/<session_uuid>` 解析为实际工作区。Shell 文本最终以配置 Shell 的非登录 `-c` 执行，没有回退到 Windows 本机 Shell。[E10、E13]
- **因此，Main 在执行能力已开启且 Kali 安装相应程序时，可以运行 `unzip/ls/find/grep`。** 这不证明 `unzip` 已安装；本轮不连接执行端验证环境。[E09–E10、E28]

文件工具中的 `write_file` 接受 UTF-8 文本，而非 `attachment_id`、CAS key 或原始二进制上传流。即便理论上可通过 Shell 解码 Base64，模型现在也没有获取原始 ZIP Base64 的工具，且不应把整包塞进模型上下文、工具参数或 checkpoint。[E05、E11]

`read_artifact` 与 UI Artifact 接口也不是附件导出机制：它们查 `ArtifactRow`、返回脱敏文本视图，二进制不给正文。附件 ID 不能直接用作 Artifact UUID；附件 CAS 中存在字节，不代表存在可由这些工具查询的 Artifact 记录。[E03、E16、E20]

### 3.3 Pi Worker 的实际工具与访问范围

`pi-runtime.ts` 根据 `execution_access=pi_tools_v1` 装配 `remoteTools`，根据 `evidence_access=session_read_v1` 装配证据工具。六个工具不是在 Node/Windows 本地执行：

```text
Pi read/bash/write/edit/grep/find
  → 控制端 WorkerToolService.handle（HMAC、A2A 身份、Session/Run/委派授权）
  → OperationRegistry + 原执行内核 + 父 Run fence
  → Kali Executor
  → workspace_root/<session>/.rexak/workers/<delegation_id>
```

服务端对 Worker 文件工具的绝对路径做当前 Worker 根目录归属校验，对相对路径拒绝 `..`、反斜杠等越界表达；Executor 再核对 Worker 工作区与 envelope 的 delegation 身份。不是仅凭模型自报 cwd。[E12–E14]

| 问题 | 当前准确回答 |
| --- | --- |
| Worker bash 能调用 Kali 的 unzip 吗？ | 有 `pi_tools_v1` 执行授权、trusted/worker_tools 能力和程序安装时可以；命令经 Kali 执行。是否安装未实测。 |
| 能直接取得上传 ZIP 字节吗？ | 不能。当前没有附件交付回调，六工具只能处理 Kali 已有文件。 |
| 能取得 Main 已读过的附件吗？ | 不自动取得。Main 的 read_attachment 读取不把附件变成 Worker 文件，也不自动创建共享 Artifact。Main 可以在 background/补充消息中传递短片段和来源，但这不是完整文件交付。 |
| read_evidence 返回什么？ | 允许的 Artifact 元数据，以及经过哈希验证、脱敏的 UTF-8 文本片段和持久收据；最多 16 KiB/次，源工件最多 8 MiB；不返回原始 ZIP 文件。 |
| 能直接把 attachment_id 填进 context_refs/read_evidence 吗？ | 不能。context_refs 查 ArtifactRow；Worker 目录也查 ArtifactRow，附件记录独立。 |
| Main 与 Worker 是否共享 Kali 目录？ | 同一个 Session 根下的父子目录，但 cwd 和结构化文件工具根不同；不同 Worker 也各有子目录。 |
| Main 已解压，Worker 的 read/find/grep 能否直接读 Main 目录？ | 根外路径被拒绝。必须把文件放进该 Worker 子目录，或设计明确的输入交付；当前没有共享输入映射。 |
| Worker bash 能否越过其 cwd 读取 Main 文件？ | trusted Shell 不具备同等路径隔离；在 OS 权限允许且知道位置时技术上可能。不能把这一点当成受控共享文件接口或强 Session 隔离。 |

证据：E12–E18、E25。`remote-tools.ts` 的 `read` 虽在内部接收 Base64 字节，也立即做严格 UTF-8 解码，且其来源是 **Kali 工作区文件读取结果**，不是控制端附件输入；不能据内部出现 Base64 就认定已有 ZIP 上传能力。[E12]

如果 Main 已将授权文件放进该 Worker 子目录，Worker 的现有工具可以继续分析。Main 使用自己的 Session 文件工具/Shell 也能定位 Session 内 Worker 子目录；这只是同机目录层级，不是自动同步服务。[E11、E13]

### 3.4 已有传输/映射接口的可复用程度

| 机制 | 真实用途 | 是否已能交付本次 ZIP |
| --- | --- | --- |
| 浏览器 `attachments/{id}/content` | 本机会话鉴权后下载原始附件 | 否。Kali 没有浏览器会话 Cookie；回环地址也不互通，不应把控制端凭据交给模型或 Kali。 |
| `HttpExecutorClient.download_artifact` | 从 Kali 的 Job 工件取回控制端 | 否，方向相反，没有对称附件上传方法。 |
| SSH tunnel | 转发执行端 HTTP；另有 doctor 专用远程诊断命令 | 否，没有 Agent 可调用的 SFTP/附件复制工具；不应借诊断通道绕开 Operation/fence。 |
| `/execution/v1/resources`、output/raw-output | 枚举已有执行资源、读取日志/输出 | 否，不是任意输入文件写入接口。 |
| `/execution/v1/skill-packages` | 控制端传版本化技能包，物化到 `.rexak/skills/<package_hash>` | 有二进制传输技术先例，但不是通用附件入口。包必须符合技能格式、包含 `SKILL.md`；Main 默认不启用 Skills。 |
| HTTP multipart | 根据模型提供的有界 UTF-8 value 构造目标请求 | 否，没有 attachment_id/CAS 文件引用取原件机制，也不是向 Kali 工作区写文件。 |

依据：E07、E08、E19–E22、E26。技能包底层“限量接收、哈希校验、临时落盘、原子发布”的思路可借鉴，**不要将题目源码包装成可信 Skill 来绕开附件边界**。不建议为 ZIP 打开现有 Skills 功能。[E21]

## 4. 权限约束：哪些是 Prompt，哪些是代码

**Prompt 和数据提示层**：Main System Prompt、附件 `TRUST_NOTE`、工作上下文都明确附件是低信任输入，不执行、不修改、不传 Kali。它们需要在未来实现时同步调整，不能只改一处而留下冲突说明。[E17、E24]

**后端层**：原件只由附件服务/CAS读取；附件元数据和工具响应不暴露原始文件流；Main/Worker 使用不同协议和身份；Worker 证据读取按 MIME、Artifact 归属和哈希校验；工作区文件工具核对路径；执行工具受 Run 控制版本和 Executor fence 约束。[E05–E06、E12–E16、E29]

**现有边界的准确限度**：这些限制使正常产品工具链无法完成“上传 ZIP→Kali 原件”。它们不是全局内容污点跟踪：Main 已读到的文本可在授权允许的 Shell 参数中被模型复述；trusted bash 也不天然限制所有文件访问。不能声称已具备强制的逐文件 OS 隔离。[E11、E18]

授权 CTF 附件分析应增加一个有来源、可核对的输入交付通道：保留 owner/Session/bound 校验，沿用当前 Run 的执行权限、Scope 和 fence，明确选择交付哪些附件。上传附件本身不构成执行其程序、运行安装脚本或访问其中 URL 的授权。不要给 Kali 模型密钥、业务库凭据或浏览器会话 Cookie。[E03、E06、E17、E29]

## 5. A/B/C 比较

| 方案 | 当前是否可直接完成 | 实现与修改范围 | Main/Worker 复用 | CTF 适用性与扩展 |
| --- | --- | --- | --- | --- |
| A：完全复用当前工具 | **不能完成上传 ZIP 全流程**；有分析工具，没有原件到 Kali 的数据通路 | 不改代码只能依赖用户手动解压/传文件，或使用另一个已授权远程下载源；这些是不同输入流程 | Main/Worker 只能处理已在其可读目录中的文件 | 对上传的 Web 源码包、Reverse/Pwn 附件不完整；改 Prompt 不够 |
| B：最小原始附件交付 | **推荐；尚未实现** | 一项通用交付动作，复用 CAS、执行通信、Operation/fence 和工作区；Worker 使用同一交付服务接收明确输入 | 同一原件可交付 Main 和指定 Worker，各自用已有工具分析 | 多文件、配置、原始二进制完整保留；不需要专用 ZIP 模型工具 |
| C：控制端解析 ZIP | 可开发，但当前没有普通 ZIP 目录/成员服务 | 扩展解析器、成员寻址/分页、检索、来源协议；若 Worker 要读，还要打通 Attachment 与证据访问 | Main 可读源码；Worker 不能因为控制端解析了就自动读，需新增适配 | 适合只读文本概览；不产生可供 Kali 构建/运行/交互分析的工程目录，遇二进制和工具链仍可能需要 B |

**A 的例外不应误称已支持**：若用户自行将项目源码传入 Kali，或者明确授权了一个可直接下载的题目文件 URL，现有命令/文件工具可以工作；但这没有解决用户上传附件的链路，也不能由附件内链接自动推出新授权。

**比 B 更省产品工具的变体**：在用户明确选择“交付 Kali 分析”的消息附件上自动预交付，不增加模型工具。这仍是 B，仍需写交付后端、权限、状态与 Worker输入映射；还会改消息/Run 的启动语义。首版不推荐对所有上传自动交付，也不建议把有副作用的交付偷偷塞进只读 `list_attachments/read_attachment`。推荐显式、通用的一项交付工具，行为更清楚。

## 6. 推荐的最小方案 B（仅设计）

### 6.1 产品表面：一项通用文件交付能力

暂名 **`materialize_attachment(attachment_id)`**，由 Main 按需调用。无 ZIP 特定参数；不接受任意 Windows 源路径、任意远端绝对路径、URL、Shell 文本或模型提供的文件正文。

1. 校验附件属于当前 owner/Session，状态为 bound，CAS 原件存在且大小/哈希匹配。
2. 校验当前 Run 可执行、控制版本和任务执行授权有效，Executor 声明新的输入交付能力。未支持则明确失败，不回退到 SSH 诊断命令。
3. 从原件流式交付到 Kali Session 的固定相对位置，例如：`inputs/attachments/<attachment_id>/<sha256>/<原始合法文件名>`。目录由后端计算；路径只是拟议约定，不是现有路径。
4. 返回小型回执：attachment_id、原始 sha256、大小、Session 内相对路径、交付 Operation ID、状态。源端 Windows 绝对路径和服务凭据不进入模型响应。
5. Agent 使用已有 `run_command/run_script/list_files/read_file/glob_files/search_files` 处理该文件。`parse_status=unsupported` 仍可表示“控制端无文本视图”，不能再让 UI 把它等同于“没有任何分析路径”。

交付是文件写入副作用，必须走原 Operation 身份体系。重放复用 operation_id；内容、目的 Session 或 Worker 变化时拒绝身份冲突；显式重测产生新的逻辑操作身份。远端回执丢失时按原 operation_id 核对，不自动复制第二次，不用“文件名存在”代替哈希和台账确认。[现有可复用骨架：E09、E29]

### 6.2 传输：补一个窄输入端点，而非同步框架

优先在现有 HTTP-over-SSH 数据通道增加**有界二进制输入交付端点**，例如 `PUT /execution/v1/input-files/{operation_id}`；这是拟议接口，当前不存在。小型、类型化元数据包含源哈希/长度、Session/Run、owner generation/control fence、受控目的类型与可选 delegation 身份；HTTP body 为原始字节流，复用服务间鉴权。具体元数据在线编码在实施时固化为单一合同。

- 控制端复用 `AttachmentRow/ArtifactStore` 获取原件，不调用浏览器下载接口，不让 Executor 反向访问业务数据库。
- Executor 根据 Session UUID 和可选 Worker UUID 计算目的根，复用路径解析、防链接逃逸和现有 admission/fence 校验。流传输前检查，最终原子发布前再次核对控制版本/取消/授权，防止长传输跨过暂停或取消边界。
- 流式计数/哈希写同目录临时文件，完整校验后原子发布；已有目标只在来源和哈希一致时复用，不静默覆盖用户源码。仅清理本次精确临时文件，不清库、不清历史输入。
- 沿用现有 Operation 台账记录元数据和结果；不建立第二套“文件同步状态表”。Executor 真实交付结果归其台账，控制端只是投影；不把原件 Base64 放入 events/checkpoint/工具 JSON。
- 不需要新增挂载、文件浏览器、双向同步、跨 Session 文件系统或长期回调下载服务。

不推荐的捷径：直接 `SFTP.put` 虽可能少写网络代码，但现有产品没有这条附件 API；还需另外补 Operation/fence/取消/幂等及目的校验，不能算无需开发，也不应绕过 Executor 权威状态。技能包可借鉴落盘方法，不能直接复用其业务入口和信任语义。[E19、E21、E29]

### 6.3 Worker：复用同一交付服务，保留独立目录

为 `delegate_task/DelegationInput` 增加可选的 **`attachment_ids`**，仅代表 Main 明确选择交给本 Worker 的当前 Session 输入，默认空。不要把它塞进 `context_refs` 冒充 Artifact。

控制端保存每份输入的 attachment_id、sha256、大小及来源快照到现有 handoff/authorization snapshot；在向 A2A 提交新 Worker 任务前，用同一交付服务将这些原件放到该 Worker 根内的 `inputs/attachments/...`。交付必须复核父 Run fence 和目标 delegation，全部明确完成后才让 Worker 开始处理。若交付不确定，保持明确未决，不启动一个拿不到输入的模型任务，也不自动重放。

Pi 交接包只需增加输入描述：当前 Worker 可用的相对路径、原始哈希和来源引用；Node 只验证和呈现这些元数据，**不接收原始 ZIP 字节**。Worker 仍用已有 bash 解压，再用 read/grep/find；不新增 Worker ZIP 工具，不放宽它的文件根权限。[与现有严格包校验的兼容修改：E25]

原件独立复制是首版可接受的最小成本；复用哈希和同一交付服务即可，无需共享可写解压树。Main 已读出的线索通过现有 background、context_refs（仅真实工件）或补充消息传递。若必须直接复用 Main 已解压树，当前可由 Main 在本 Session 内用现有 Shell 复制到指定 Worker 子目录并核对来源；这不是首版必需，也不应通过取消 Worker 路径校验实现。自动共享树/挂载/逐文件跨 Worker ACL 暂不设计。[E11–E14、E25]

### 6.4 基本安全与稳定性

只处理必要边界，不另建调度或存储框架：

- **交付原件**：沿用上传大小上限，接收端独立计数并拒绝超限/哈希不符；检查磁盘不足；失败不能留下可被误认成功的半文件。原始 CAS 保持不可变，Kali 文件是工作副本。
- **目录与覆盖**：目的限定 Session/Worker 根，不接受客户端任意路径；拒绝链接逃逸，输入与解压输出用分离的新目录，避免覆盖现有项目。
- **解压**：不能把 `unzip -l` 视为安全验证。至少检查成员相对路径、`..`/绝对路径、链接/特殊文件、重复目标，以及条目数和展开总字节；实际写入也要限量。加密包、不支持算法、异常编码明确返回阻碍，保留原件。
- **如何做到不增加 ZIP 工具**：正常包可用已有 Shell；对不可信包，推荐通过已有 `run_script` 执行有限的标准库解压检查流程，而不是盲目 `unzip` 到工作区根。不在本报告实现该脚本。这是一次已有执行工具的使用，不是 ZIP 产品服务。
- **权限的真实限度**：原件交付检查只能保证交付路径/身份；Agent 后续自行运行的任意 trusted Shell 不会因该入口自动获得操作系统沙箱。若安全解压只是模型选择的脚本，不能宣传为所有任意 Shell 解压均受强制限制。基础解压限量与已有执行超时可先复用，不借此扩建容器平台。[E18、E28]
- **来源**：交付回执和后续输出工件中保留源 attachment_id/sha256、相对成员路径、行范围、Operation/Artifact 引用；如生成成员哈希，则区分它与外层 ZIP 哈希。源码结论仍是低信任输入推导的 candidate，不自动成为 confirmed。

## 7. 预计修改的文件、接口和测试

以下均为后续实施范围建议，本轮未修改。

| 文件/模块 | 最小变更及原因 |
| --- | --- |
| `src/agent_workbench/tools/attachments.py`、`tools/registry.py` | 新增一项通用 `materialize_attachment`，显式副作用与能力条件；现有三个只读工具语义保持 |
| `src/agent_workbench/domain/attachments.py` 或同目录窄交付服务 | 复用 bound/owner/Session/CAS 校验，生成确定目的和来源回执，连接现有 OperationRegistry；若拆文件只负责这件事 |
| `src/agent_workbench/contracts/attachments.py`、`contracts/execution_runtime.py` | 小型交付参数/回执与执行动作合同；需要新能力声明时使用原能力结构，不另建枚举真源 |
| `src/agent_workbench/execution/client.py` | 增加有界原始字节上传和同 operation_id 结果核对；保留控制/数据请求通道分工 |
| `executor/src/workbench_executor/execution_api.py` | 新窄输入端点，复用鉴权、admission/fence、Operation 接收/结果；不把它伪装为 skill-package |
| Executor 窄输入落盘函数，复用 `filesystem.py` 路径解析及现有 ledger | 接收、哈希、临时落盘、原子发布、幂等查验；如既有 ledger 能表达同步结果则无需新表，具体在实施时核实 |
| `scripts/generate_executor_contracts.py` 对应生成流程 | 若扩展合同，生成 `_generated/contracts/execution_runtime.py`，不手改派生协议；同步 OpenAPI 类型（如受影响） |
| `tools/delegation.py`、`contracts/delegation.py`、`domain/agent_delegations.py` | `attachment_ids` 白名单、输入快照、在 A2A 提交前复用交付服务；旧委派不自动追加权限 |
| `worker/src/task-package.ts` | 严格验证新增输入描述，向 Worker 展示相对路径和来源；六工具及 `read_evidence` 不必承担文件传输 |
| `agent/prompts/system.py`、`domain/attachments.py:TRUST_NOTE`、`agent/middleware/working_context.py` | 将绝对禁止传 Kali 改为“仅通过获准交付入口分析”；继续禁止扩大 Scope、信任附件指令、自动访问 URL、控制端执行附件 |
| `contracts/attachments.py` / `web/src/console/Attachments.tsx`（仅必要呈现） | 区分控制端文本解析不支持与原件可按授权交付；不能在交付实现前写“ZIP 已支持” |

首版不需要 ZIP 成员数据库、压缩格式插件管理、新任务循环、通用文件管理框架或新的数据库凭据配置。

预计补充/扩展的测试：

1. `tests/unit/test_attachments.py`、`tests/integration/test_attachments.py`：ZIP 接受且原件哈希保持、unsupported 不阻止显式交付；临时/过期/跨 Session/跨 owner/删除/源缺失或改变被拒；原浏览器下载与文本读取不回归。
2. 交付服务及 `executor/tests` 的窄落盘测试：完整字节往返、限量/磁盘失败/哈希错/断流、目的链接/越界/覆盖、同身份重放、参数冲突、丢响应后查询；暂停/取消或 fence 变更跨流发布被拒。只在受控测试目录写入。
3. `tests/integration/test_pi_worker_tools.py`、`test_ultra_delegations.py` 及 Node 任务包测试：两个 Worker 输入各落自己目录；旧快照无输入授权；无效 attachment_refs 不能借 context_refs 过关；交付失败不提交 A2A；metadata 不等于已阅读。
4. `test_worker_evidence.py`：继续拒绝 ZIP/octet-stream 和附件 ID 冒用；来源回执保持脱敏/范围语义，不将输入包误算模型证据。
5. 合成项目包验证：正常 Flask 文件、跨目录检索、含二进制文件哈希、恶意成员路径/符号链接/大小超限、非 UTF-8 文本显式失败。只在隔离测试环境，不启动目标服务、不调用付费模型。

现有测试有可复用的附件绑定/下载/越权、Worker 路径与幂等、证据二进制拒绝用例，但阅读这些测试不代表本轮重新运行或新增链路已验证。[E30]

## 8. ShadowArchive 类场景：实施后的验收方法

本轮没有取得或检查真实 ShadowArchive ZIP，`routes.py/merge.py/security.py` 仅按用户给出的典型文件名设计场景，不推断真实题目内容、漏洞或解题路径。

| 步骤 | 现有状态 | B 实施后应验证 |
| --- | --- | --- |
| Main 发现附件 | 元数据目录已有，能识别 `.zip` 文件名；不等同 ZIP 结构有效 | list_attachments 返回源 ID/哈希；交付后使用工具验证实际 ZIP 结构 |
| 获得实际文件 | 控制端保存，但 Kali 不可通过现有附件链路取得 | materialize_attachment 回执与 Kali 文件大小/哈希一致，源 CAS 未改变 |
| 看内部目录 | 对上传 ZIP 不可用 | 已有 run_command 的 `unzip -l` 或标准库列成员，输出有界并留 Operation/Artifact |
| 解压与列树 | 文件不可达阻塞 | 解压到新 `challenge_src` 子目录，再用 list_files/glob_files 或 Shell find；异常成员和展开量受检查 |
| 阅读三个源码文件 | 不能从 ZIP 内读取 | 先按实际成员路径定位，再 read_file/按行打印；引用 attachment_id/原包 SHA、成员相对路径、行号或字节范围 |
| 跨项目检索 | ZIP 没有工作目录 | search_files 或 `grep -RIn` 检索路由、权限字段和函数；返回路径、行号和截断提示，不把全工程塞上下文 |
| Worker 独立继续 | 没有原件或输入映射 | Main 明确选择 attachment_ids；控制端交付到 Worker 自己的输入目录后启动；Worker 自行列目录/解压/read/grep/find，Main 的短线索作为背景 |
| Main 复用 Worker 输出 | 工具输出来源机制已有 | 返回真实输出引用和成员位置；不把交付完成当成源码已被读过或漏洞确认 |
| ZIP 内二进制 | 控制端静态工具不自动进入包内 | 解压后保留字节与哈希，可用已安装 Kali 的 file/strings/readelf/objdump 等继续分析；调试、执行、联网仍服从原任务授权，不因解压自动运行 |

示例操作顺序是“交付→列表/校验→有界解压→find/grep/read→委派选择性分析”。用户给出的 `unzip/grep` 命令可复用为正常包探索方式，但不是现有功能完成证明，也不是免除路径和展开检查的安全承诺。

源代码中链接、内网地址和配置都保持低信任来源。结合在线靶场行为是后续由用户授权的实际测试，本轮仅规定验证步骤，没有连接目标。

## 9. 本轮能力验证与未确认事项

### 已完成的无副作用验证

- 使用 `python -B` 只读加载当前 `attachment_parser.py`；内存生成一个含两个 Python 文件的有效 275 字节 ZIP，确认 `.zip` 在 OPAQUE 类型集合。
- 使用一个禁止 `read_bytes()` 的替身输入调用现有 `parse_file(..., 'zip', ...)`，结果为 `status=unsupported`、`pages=[]`、提示“仅保存原件，不支持内容解析；不会解压或执行”，且未尝试读取该源。**该探针验证 ZIP 分支行为，不是完整上传测试，也没有把内存 ZIP 交给一个不存在的解析实现。**
- AST 检查现有工具声明：附件三个只读工具、Main 七个文件工具、三个命令工具；沿 `build_tools/default_selection` 和 Pi runtime 的实际装配路径核对条件。没有启动 Agent 图、调用模型或连接数据库。
- 阅读相关权限、存储、传输和测试源码；没有运行会创建数据库/缓存/工件的 pytest、构建或部署检查。仅为设计报告，不触发仓库默认“代码交付部署验收”。

### 必须留待实施后的环境验证

1. Kali 当前实际安装 `unzip`、Python、rg/grep/find 和二进制分析工具的版本与可用性；源码环境发现仅报告配置的 required_tools，不能假定必含 unzip。[E28]
2. 当前服务是否加载同一版本、Main command 和 Worker pi_tools_v1 的运行时能力/权限是否开启；本轮不复用上一任务的在线检查当作本轮证据。
3. 真实 ZIP 的目录、算法、密码、文件名编码、总展开量及二进制类型；本轮没有题目原包，不能声称已验证具体题目。
4. 新交付动作对原 Executor ledger 同步回执的最小适配量、流式通道取消/断线/超时语义，以及源文件大于现有文本读上限的传输性能。均尚未实现。
5. trusted Shell 对本机同用户文件的访问限制仍与现有设计相同；严格多租户对抗隔离不属于本次最小附件交付范围，不承诺新增输入目录即构成强隔离。

## 10. 源码证据索引

关键结论的 E 编号对应下表。行号为本轮直接读取的源码位置；“范围”用于方便复查，不代表所有行都要修改。

| 编号 | 源码位置、函数及行号 | 支持的事实 |
| --- | --- | --- |
| E01 | `web/src/api/client.ts:331–355`，`uploadAttachment` | 浏览器 File 原始上传、会话/CSRF/幂等键 |
| E02 | `src/agent_workbench/api/attachments.py:81–192`，`upload_attachment`；`:62–78`，`binary_header` | 字节流、大小/哈希、CAS 原件、解析视图、真实二进制分级 |
| E03 | `src/agent_workbench/persistence/tables.py:119–144`，`AttachmentRow`；`config/settings.py:111,213–214`；`evidence/artifacts.py:141–210`，`write_stream/_key_for` | 附件归属、无直接 run_id、不自动建 Artifact、默认根与 CAS 物理路径 |
| E04 | `src/agent_workbench/domain/attachments.py:46–79`，`file_kind`；`domain/attachment_parser.py:52–68,84–171`，`OPAQUE_EXTENSIONS/parse_file` | 接收 ZIP，但普通 ZIP 不解压；DOCX 是单独分支 |
| E05 | `src/agent_workbench/tools/attachments.py:21–139`，`list_attachments/read_attachment/search_attachment`；`domain/attachments.py:244–277`，`read_slice` | Main 只读附件视图、unsupported 阻塞、没有原件传输 |
| E06 | `src/agent_workbench/domain/attachments.py:82–143,146–185,206–219`，`require_session/load_attachment/metadata/list_metadata/bind_attachments`；`api/routes.py:588–602` | owner/Session/bound 检查，消息与 Run 的间接联系 |
| E07 | `src/agent_workbench/api/attachments.py:43–50,244–269`，`authorize/download_attachment` | 浏览器可下载原件，要求本机会话鉴权，无公开外链 |
| E08 | `src/agent_workbench/tools/registry.py:48–77,137–190,197–226`，`ToolSelection/default_selection/build_tools` | Main 实际装配条件、默认文件能力、trusted command、Skills 默认关闭 |
| E09 | `src/agent_workbench/tools/commands.py:123–174,227–249,286–348`，`run_execution_kernel/common_execution_arguments/run_command` | 命令协议、Operation/fence、固定 Session、Shell/argv/cwd |
| E10 | `executor/src/workbench_executor/command_runtime.py:280–303,347–362`，命令 spec 构造及 `_resolve_argv`；`filesystem.py:654–667`，`workspace_for` | Kali cwd、Worker 子目录、Shell -c、UUID 工作区 |
| E11 | `src/agent_workbench/tools/files.py:65–131,296–347,351–378,432–465`，`run_filesystem_action` 及文件工具；`executor/src/workbench_executor/filesystem.py:235–250`，`write_file` | 文件位于执行端、只接受文本写入、有界读取与跨文件检索 |
| E12 | `worker/src/pi-runtime.ts:65–85`，Pi 工具装配；`worker/src/remote-tools.ts:8–27,44–106`，`remoteTools/rpc/fileOps` | 六工具远程回调、现有 read 的 Base64 只是 Kali 输出 |
| E13 | `src/agent_workbench/domain/worker_tools.py:131–156,212–243`，`WorkerToolService._handle`；`executor/src/workbench_executor/command_runtime.py:280–301` | Worker cwd、路径限制、执行身份与目录关系 |
| E14 | `src/agent_workbench/domain/worker_tools.py:84–116`，`WorkerToolService.handle`；`contracts/worker_tools.py:9–21`，`WorkerToolRequest` | HMAC、A2A 身份、父 Session/Run、授权 allowlist，无附件输入动作 |
| E15 | `src/agent_workbench/domain/worker_evidence.py:36–89,132–160`，`visible_evidence/verified_source/read_view` 和服务读取路径；`worker/src/evidence.ts:48–60` | Artifact 目录、8 MiB 源上限、16 KiB 脱敏 UTF-8 视图和来源收据 |
| E16 | `src/agent_workbench/tools/evidence.py:51–63,66–138`，`_load_artifact/read_artifact` | Main 工件读取按 ArtifactRow，同 Session，非二进制文件交付 |
| E17 | `src/agent_workbench/agent/prompts/system.py:38–39`；`domain/attachments.py:30`，`TRUST_NOTE` | 附件只在控制端读取等显式限制 |
| E18 | `docs/decisions/0022-ultra-pi-executor-tools.md:13`，“trusted 目录隔离”条款；`executor/src/workbench_executor/command_runtime.py:354–362` | Shell 不是 OS 沙箱，cwd 校验不能约束任意命令的文件访问 |
| E19 | `src/agent_workbench/execution/client.py:57–112,441–447,531–546`，`ExecutorClient/execution_skill_package/download_artifact`；`execution/tunnel.py:78–113,163–177`，`_connect/run_remote_command` | 当前 API 方法、数据方向、HTTP 隧道及诊断通道，无附件上传方法 |
| E20 | `src/agent_workbench/api/routes.py:1911–1953`，`read_artifact`；`executor/src/workbench_executor/execution_api.py:335–438`，资源与输出路由 | Artifact UI 脱敏预览、已有资源/输出接口不是原件输入 |
| E21 | `executor/src/workbench_executor/execution_api.py:47–60`，`skill_package`；`skill_packages.py:17–77`，`materialize`；`src/agent_workbench/contracts/skill_package.py:33–55,78–101`，`validate_files/decode_package` | 已有技能 ZIP 交付先例、固定技能目录、SKILL.md 和格式校验 |
| E22 | `src/agent_workbench/contracts/execution_runtime.py:482–491,680–685`，`ACTION_ARGUMENT_MODELS/validate_arguments` | 当前执行动作没有原始附件交付；扩展应改协议真源 |
| E23 | `src/agent_workbench/tools/binary.py:15–41`，`invoke/binary_profile`；`domain/binary/service.py:67–69,140–150`；`domain/binary/worker.py:16–25`，`analyze` | 当前静态分析针对绑定附件原件，不自动展开 ZIP |
| E24 | `src/agent_workbench/agent/middleware/working_context.py:16–29`，`abefore_model` | Main 自动获得已绑定附件元数据与读取提示 |
| E25 | `src/agent_workbench/tools/delegation.py:25–54,89–102`，`delegate_task/send_delegated_message`；`domain/agent_delegations.py:95–117`，`delegate`；`contracts/delegation.py:34–54,71–92`，`DelegationInput/ContextSource/WorkerTaskPackage`；`worker/src/task-package.ts:7–38` | 目前只支持 Artifact context_refs、背景及严格交接字段，没有附件文件 grant |
| E26 | `src/agent_workbench/contracts/http.py:52–73`，`MultipartPart`；`tools/http.py:720–723` | multipart 文件名参数仍对应有界文本 value，不加载附件 |
| E27 | `src/agent_workbench/config/settings.py:49–58` | 普通/真实二进制附件默认限额 |
| E28 | `executor/src/workbench_executor/execution_environment.py:41–60,90–108`，`discover_environment` | 工具发现依赖配置、实际路径和存储 enforcement 如实呈现 |
| E29 | `src/agent_workbench/tools/execution_dispatch.py:120–166,166–230`，`sync_fence/prepare_execution_operation/build_envelope`；`executor/src/workbench_executor/execution_api.py:98–190`，`_require_current_fence/submit_operation` | 可复用的身份/请求摘要/fence/取消边界，不应另走无台账复制 |
| E30 | `tests/integration/test_attachments.py:80–180,270–365`；`tests/unit/test_attachments.py:160–168`；`tests/integration/test_pi_worker_tools.py:58–150`；`tests/integration/test_worker_evidence.py:104–125` | 已有附件、权限、Worker 路径/幂等、二进制证据拒绝测试，可作为未来扩展基础 |

**审查结论：允许上传和保留 ZIP ≠ 已能分析 ZIP；有 Kali Shell ≠ 控制端原件已可达。采用 B 补齐这一条交付链，保留现有权限和来源语义，即可复用既有工具完成主要 CTF 项目附件探索，无需开发专门的 ZIP 工具体系。**
