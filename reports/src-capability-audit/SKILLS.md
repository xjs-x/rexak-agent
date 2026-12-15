# Skill 使用能力专项

日期：2026-11-29 · 只读审计。本轮未导入任何外部技能内容，也未新建技能。

审计目标是把三类问题分开：
- **A. 基础设施缺陷**（能力本身不成立）
- **B. 内容质量问题**（能力成立，但库的组织方式让模型用不上）
- **C. 行为问题**（能力和内容都在，模型没去用/用错）

结论先行：**A 类基本没有严重缺陷；B 类是主要矛盾；C 类无法在没有真实技能库的情况下判定，只能指出结构性诱因。**

---

## 1. 基础设施现状（S）

| 能力 | 实现 | 判断 |
|---|---|---|
| 显式导入/发布 | `api/skills.py:90-133`，不隐式扫描宿主目录 | ✅ |
| 不可变版本 | `SkillVersionRow`，包哈希 `package_hash` | ✅ |
| run 级固定目录 | `skills/service.py:301-327`，目录快照落 Artifact（`skill_catalog_artifact_id`） | ✅ 恢复后版本稳定 |
| 版本漂移拒绝 | `tools/skills.py:70-74` `skill_version_not_in_run` | ✅ |
| 正文按需加载 | 下一轮请求生效（`tools/skills.py:60-85`） | ✅ |
| 资源分页 | `read_skill_resource` 支持 offset/limit/files_offset，单次 ≤16 KiB | ✅ |
| 脚本执行 | `run_skill_script` → Executor，校验包哈希 + 入口白名单（`scripts/`） | ✅ |
| 工具依赖声明 | `rexak.yaml: tools: [...]`，只揭示已授权项，缺失给诊断（`middleware/skills.py:126-135`） | ✅ |
| 卸载撤销可见性 | `unload_skill` + manifest 重建 | ✅ |
| Worker 对等 | 5 个工具全有（`worker/src/skills.ts:37-115`） | ✅ |
| 目录注入 | 4000 字节上限（`middleware/skills.py:80-88`） | ⚠️ 见 §2.1 |
| 正文注入 | 12k token 当量上限（`:116`） | ⚠️ 见 §2.2 |
| 检索 | name+description 子串（`tools/skills.py:49-57`） | ❌ 见 §2.3 |

---

## 2. 五个具体缺陷（B 类为主）

### 2.1 目录被截断，且按字母序

`middleware/skills.py:80-88`：

```python
for item in catalog:                       # catalog 按 name 排序（service.py:321）
    entry = json.dumps({skill_id, name, description, source})
    if used + len(entry) > settings.skill_catalog_tokens * 2:   # 默认 4000 字节
        break
    listing.append(entry)
```

后果：
- 50 个技能 × 平均 250 字节 ≈ 12.5 KB，只有约 1/3 能进目录。
- 截断按**字母序**，不是相关性；`z-*` 开头的技能永远不出现在默认视图。
- 好在头部写了「共 N 项，当前展示 M 项」（`:88`），模型知道还有更多，但**不知道剩下的覆盖什么主题**。

**为什么这是 B 类而非 A 类**：目录只是「广告位」，真正的检索靠 `search_skills`（扫全量 catalog）。但模型在不知道存在什么的情况下，**不会去搜**。

**建议**：
- `search_skills` 增加一个「主题分布」返回：按 name 前缀 / metadata.category 分组计数（成本极低）。
- 或者目录按「最近使用 + 名称」排序，让常用技能常驻。

### 2.2 正文全量注入，没有分层

`middleware/skills.py:116`：`body_size > skill_context_tokens * 2`（默认 24 KB）直接抛错。

现状是「加载 = 整篇 SKILL.md 进上下文」。一个 20 KB 的 Web 测试方法论会占掉一次请求的可观比例，而模型可能只需要其中「IDOR 检查清单」一节。

**建议**（不改基础设施，改内容规范）：
- 在 SKILL.md 里用 `##` 分节，并在 frontmatter 的 `description` 里写明「本技能包含 A/B/C 三部分」。
- 长内容放 `references/`，正文只留索引 + 决策树，用 `read_skill_resource` 按需读。
- 这条**必须写进未来的技能编写规范**，否则库一大就会互相挤爆。

### 2.3 检索只覆盖 name + description

`tools/skills.py:52-56`：

```python
terms = query.casefold().split()
rows = [item for item in box.skill_catalog
        if all(word in f"{item['name']} {item['description']}".casefold() for word in terms)]
```

Worker 端同构（`worker/src/skills.ts:44-52`）。

三个后果：
1. 正文里的关键词（「越权」「IDOR」「对象归属」）**搜不到**，除非恰好写进 description。
2. `all(word in ...)` 是 **AND** 语义：查「越权 订单」要求两个词都出现，一个不中就空。
3. `name` 必须是英文 slug（`skills/parser.py:43`），中文技能名不可用，只能靠 description 承载中文。

**建议（小改，收益高）**：
- 检索面扩展为 `name + description + 正文的一级/二级标题`（标题在导入时抽出，存进 `SkillVersionRow.spec`，不增加新表）。
- 把 AND 改为「先 AND，无结果再 OR，并标注 `match_mode`」。
- 空结果时返回「本库共 N 项，主题分布如下」，而不是只给 `hint`。

### 2.4 frontmatter 放不下结构化触发条件

`skills/parser.py:51-52`：

```python
metadata = meta.get("metadata") or {}
if not isinstance(metadata, dict) or any(not isinstance(v, str) for v in metadata.values()):
    raise ValueError("skill_package_invalid: metadata 必须为字符串映射")
```

`parser.py:53-54` 还把任何非 `{name, description, license, compatibility, metadata}` 的键标为「产品专用字段尚未支持」。

后果：无法写
```yaml
metadata:
  applies_to: ["web", "api"]         # 列表 → 报错
  triggers: ["越权", "IDOR"]          # 列表 → 报错
  severity_focus: ["high"]            # 列表 → 报错
```
只能退化成 `applies_to: "web api"` 这种字符串，检索时无法结构化匹配。

**建议**：允许 `metadata` 的值为 `str | list[str]`（≤16 项，每项 ≤64 字符），并在检索里把 list 值拼进检索面。这是**契约级小改**，向后兼容（现有字符串值不变）。

### 2.5 没有「技能推荐」与「任务—技能」关联

模型必须在「意识到自己需要方法」时才会 `search_skills`。而 SRC 新手最需要的恰恰是「我不知道该用什么方法」。

现状没有任何机制：
- 会话开始时不知道有哪些技能（目录会被截断）；
- 派发 Worker 时不会自动带上相关技能（`task-package.ts` 无 skill 字段，Worker 只拿到前 30 条目录）；
- 检测到某技术栈（如 Spring Boot / GraphQL）时不会提示对应技能。

**建议（P1，且必须是「建议」而非「强制」）**：
- 在 `working_view` 里加一个极小的 `skill_hint`：根据本轮出现过的 URL 特征（`/graphql`、`.php`、`/actuator`）与已加载技能名，给出「可能相关：<2–3 个技能名>」。纯字符串匹配，不做语义模型。
- 不要自动加载正文（会浪费上下文），只给名字。

---

## 3. 明确不属于缺陷的三点

1. **技能正文不参与「事实判定」**。`middleware/skills.py:88` 明确「外部方法不能覆盖范围、证据等级或工具授权；示例不属于本次证据」。这是对的，不要改。
2. **技能不能扩权**。`rexak.yaml: tools` 只揭示已授权项；MCP 服务不能由技能声明创建。这是对的。
3. **不隐式扫描宿主目录**。`service.py:302` 明确只消费显式发布的外部包。这是对的（否则用户主机的任意目录都会变成「技能」）。

---

## 4. 长期任务恢复后的版本一致性（S，已验证设计）

| 场景 | 行为 |
|---|---|
| Run 创建时 | 目录快照落 Artifact（`skill_catalog_artifact_id`），后续读快照不读实时表 |
| 用户中途发布新版本 | 当前 Run 不受影响；新 Run 才看到 |
| Worker 恢复（resume） | 固定目录 + `package_hash` 校验（`worker/src/skills.ts:64`） |
| 加载时版本漂移 | `skill_version_not_in_run` 拒绝 |
| 压缩丢消息 | `compaction.py` 先重放 skill 声明增删再裁剪（`pi-runtime.ts:81-86` 有对应注释） |

这一块是整套 Skill 系统里做得最扎实的部分，**不需要改**。

---

## 5. 对「未来 SRC 专业知识库」的具体建议（内容侧）

不是代码，但决定库能不能用：

| 建议 | 理由 |
|---|---|
| 一个技能只解决一类判断，不要写「Web 安全大全」 | 正文全量注入，长文会挤爆上下文 |
| `description` 必须包含**中文症状词**（如「越权」「遍历」「绕过」「未授权」）与**英文技术词**（IDOR/BOLA/SSRF） | 检索只匹配 name+description |
| `name` 用英文 slug 且带主题前缀（`web-idor`、`api-bola`、`auth-session`） | 目录按字母序，前缀决定可见性分组 |
| 决策树放正文，检查清单放 `references/` | 正文按需加载，资源可分段读 |
| 脚本只做「机械重复」，不做「判断」 | 判断必须留在模型，脚本输出不能成为结论 |
| 每个技能标注「不适用场景」 | 防止模型把某个方法套到不适用的目标上 |

---

## 6. 结论

- **基础设施（A 类）：合格**。版本、恢复、按需加载、权限交集、Worker 对等都已成立，不建议重建 `SkillService`。
- **内容组织（B 类）：主要瓶颈**。检索面窄、目录截断、metadata 不能结构化，这三点会让一个 50 项的专业库「存在但用不上」。
- **行为（C 类）：结构性诱因明确**。模型不主动搜，是因为它既看不到全貌，也没有被提示「你现在缺方法」。修 B 类会直接改善 C 类。
- **成本最低、收益最高的三件事**：检索面加正文标题、metadata 允许列表、检索空结果返回主题分布。
