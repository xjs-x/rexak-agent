# Kali Pwn 工具环境补齐与最小验收

日期：2026-11-08（北京时间）。本次不运行 CTF、不连接真实目标、不调用付费模型、不切换生产模型服务、不执行全量回归、不 commit/push。

## 1. 实际运行环境与安装边界

- 当前执行岛身份 `kali-01`，服务版本 `0.1.0`、协议 1，生产 boot ID `3135933-681aa2e84113`，PID `3135933`；启动时间 `2026-11-07T03:26:28.293888+00:00`。
- Linux 用户 `kali`、UID 1000；服务 cwd `/home/kali/rexak-agent-executor`；服务解释器 `/home/kali/rexak-agent-executor/.venv/bin/python`，底层可执行文件 `/usr/bin/python3.13`，Python `3.13.12`。
- 生产 PATH：`/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/games:/usr/games`。Shell 为 `/bin/bash -c`，非登录、非交互，不会自动读取 `.profile`、`.bashrc` 或激活用户 venv。
- Main 默认命令 cwd 是 `<workspace_root>/<session_id>`；Pi bash 默认 cwd 是其下 `.rexak/workers/<delegation_id>`。Worker HOME、TMPDIR、XDG 目录分别指向该 Worker 的 `.home`、`.tmp` 等私有目录；PATH 沿用 Executor 最小白名单环境。因此不能依赖 `/home/kali` 的 shell 配置或用户 site-packages。
- 初始系统 `/usr/bin/python3`、Executor venv、旧 `/home/kali/xak-venv` 均没有 `pwn`、`elftools`、`ropgadget`；系统有 capstone，但 Executor venv 没有。不能把某个解释器的安装状态等同于其他解释器。
- 核对 dpkg、常用安装目录的实际文件及现有 venv 位置，而非仅用 `which`。`gdb` 为 `unknown ok not-installed`，其他缺失项没有对应已安装包；GDB/checksec/ROPgadget 在受检目录也无可执行文件。没有宣称穷尽扫描所有挂载点。
- `/health active_jobs=1` 实际来自一个 `running` PTY：`4be4256d-ba39-4738-a2d8-60e18a77bae3`，PID `3328015`，start ticks `36836333`。普通活动 Job 为 0；22 个历史 unknown Job 保留。没有关闭、取消或清理此生产终端。
- `sudo -n true` 返回“需要密码”；`/usr/bin`、`/usr/local/bin` 不可写。APT 模拟安装 GDB/checksec/patchelf/GEF 会升级 3 个现有包并新增 12 个包，其中包含系统库。因此本次没有执行系统安装、升级或服务重启。

## 2. 实际补齐方式

新增独立目录：`/home/kali/rexak-agent-data/toolchains/pwn-20261108`，不改已有工作区、系统 Python 或 Executor venv。

1. 使用现有 Kali APT 源及其包元数据下载官方 `.deb`，以 `dpkg-deb -x` 解包到 `sysroot`；未使用 `dpkg -i`、未执行包维护脚本、未改 dpkg 数据库。包名、版本和 SHA256 留在该目录 `packages.json`。
2. 下载 GDB、checksec、patchelf、GEF，以及 GDB 实际所需的 libdebuginfod、libdw/libelf、libipt、libpython3.14 与标准库、source-highlight。GDB 的 Python 3.14 是独立嵌入运行时，不替换系统 Python 3.13。
3. `bin/gdb`、`bin/patchelf` 包装器仅在其子进程内设置独立库目录；GDB 显式指定独立 data-directory/PYTHONHOME，并关闭 debuginfod 网络下载。`bin/checksec` 指向官方解包脚本。
4. `/usr/bin/python3 -m venv .../venv` 创建专用 Pwn Python 环境。没有使用 `--break-system-packages`。直接 PyPI 安装曾在 240 秒操作超时后结束；随后使用 HTTPS 清华 PyPI 镜像继续安装。最终版本与实际结果见下文验收记录。
5. 新增 `activate.sh`，只在当前 bash 内增加工具和专用 Python PATH，不写入全局 profile，也不改变现有进程环境。

Main 和 Worker 的 bash 均使用同一个显式入口：

```bash
. /home/kali/rexak-agent-data/toolchains/pwn-20261108/activate.sh
export TERM="${TERM:-xterm}"
python3 your_script.py
gdb -nx -batch -ex 'break main' -ex run ./your_local_program
checksec --file=./your_local_program
ROPgadget --binary ./your_local_program
```

专用解释器绝对路径：`/home/kali/rexak-agent-data/toolchains/pwn-20261108/venv/bin/python3`。每次 bash 调用都需要显式加载；前一次调用的激活不会传递到下一次。只需 Python 时也可直接使用解释器绝对路径。

**限制：生产服务默认 PATH 未修改，默认 `/usr/bin/python3` 仍无这些 Pwn Python 包。不能宣称裸 `gdb` 或未激活的 `python3 -c 'import pwn'` 已在生产默认环境通过。** 若未来需要默认自动发现，须在活动资源结束且具备管理员权限后另行完成系统包安装或服务启动 PATH 配置；本次没有修改 Prompt、委派协议、架构或工具接口来绕过这一边界。

## 3. 验收方法与证据边界

- 不向现有生产 `/execution/v1` 提交新 Job，避免修改已有台账。在同一台 Kali、同一用户、同一已安装 Executor Python 包上启动临时回环 Executor，使用随机端口、独立 token 和独立数据目录，服务初始 PATH 与生产一致。
- 经真实 HTTP `/execution/v1/control` 和 `/execution/v1/operations` 执行 bash；Main 使用 Session cwd，Worker 使用绑定 `delegation_id/revision=1` 的 `worker_workspace_id`，由实际 CommandRuntime 设置私有 HOME/TMPDIR。没有只用 SSH 命令替代 Executor 验收。
- 本地 fixture 是有界 `fgets` 回显 C 程序，含 `marker(41)` 和可读全局变量；GCC 开启调试符号、Canary、PIE、NX、Full RELRO。没有构造漏洞、payload 或访问外部服务。
- 静态、GDB 批处理、Python stdin/stdout 和 PTY 均针对本次自建 fixture。超时仅作用于本次测试 GDB；清理仅针对本次隔离实例创建的资源。
- 生产 Worker `/health` 仍为 `pi / bailian / deepseek-v4.1-flash`，没有切换它或提交会启动模型的 A2A 任务。
- 当前生产 Executor 安装的 26 个 Python 源文件与本机逐项 SHA256 一致；保留原生产服务进程。仅交付环境和报告，没有应用代码变更，因此未做无关前端构建或全仓依赖更新。

### Worker 分段定向验证

- `uv run pytest tests/integration/test_pi_worker_tools.py::test_pending_cancel_and_path_boundary tests/integration/test_pi_worker_tools.py::test_timeout_and_unresolved_operation_keep_distinct_outcomes -q`：**2 passed**。使用测试自建独立 PostgreSQL 库和临时工件目录，远端 Executor 为 Fake；没有写入日常数据库。
- `npx tsx --test test/remote-tools.test.ts`（worker 目录）：**8 passed**。覆盖官方工具适配、bash ToolCall 幂等、传输不确定性及 Mock 清理行为，不调用真实模型。
- 上述 Mock 分段通过不能等同于“生产 Pi→控制端→生产 Executor 同笔完整链路通过”。完整生产 Pi 链路本次**未验证**；真实工具执行层由独立 Executor 验收补充。

## 4. 工具清单与实际执行验收

本节 `T` 表示 `/home/kali/rexak-agent-data/toolchains/pwn-20261108`；“通过”均限定在显式激活后的本次独立 Executor 实例，不能外推到未激活的生产默认 PATH。

|工具|初始状态 / 实际处理|实际版本与入口|已执行结果|
|---|---|---|---|
|GDB|确实缺失；官方包独立解包并补齐运行库|18.1（Debian 18.1-3）；`T/bin/gdb` → `T/sysroot/usr/bin/gdb`|Main/Worker 批处理、断点、寄存器、调用栈、内存；PTY；超时清理均通过|
|pwntools|三个受检解释器均不可导入；安装到专用 venv|4.15.0；`T/venv/lib/python3.13/site-packages/pwn`|Main/Worker 导入、ELF 保护/符号读取、启动本地进程、stdin/stdout 交互和退出通过|
|checksec|缺失；官方包独立解包|2.6.0；`T/bin/checksec` → `T/sysroot/usr/bin/checksec`|Main/Worker 均输出 Full RELRO、Canary found、NX enabled、PIE enabled|
|pyelftools|缺失；专用 venv|0.33；`T/venv/lib/python3.13/site-packages/elftools`|导入并读取 `.symtab` 通过|
|ROPgadget|缺失；专用 venv|7.7；`T/venv/bin/ROPgadget`|Main/Worker 均扫描本次小 ELF，返回 `ret` gadget 及非零 gadget 计数|
|binutils|已安装，不重装|2.46（dpkg 2.46-3）；`/usr/bin/readelf`、`objdump`、`nm`、`strings`|ELF Header/符号表、反汇编、全局符号、字符串读取通过|
|GCC|已安装，不重装|15.2.0（Debian 15.2.0-17）；`/usr/bin/gcc`|编译含调试符号、全部四类保护的 fixture 通过|
|Make|已安装，不重装|4.4.1；`/usr/bin/make`|执行本次 Makefile 编译通过|
|Python3|系统/Executor 版本相同但包集合不同；新增专用 venv|3.13.12；`T/venv/bin/python3`，底层 `/usr/bin/python3.13`|通过 bash 执行 Python 分析与本地进程交互通过；`pip check` 无依赖冲突，`requirements.lock` 已保存|
|GEF|选择官方包，不另装 pwndbg|Kali 包 2026.01-0kali2；`T/sysroot/usr/share/gdb/gef.py`|GDB 18.1 + 嵌入 Python 3.14.8 加载 93 命令 / 5 函数；在 marker 断点输出 registers、stack、code、threads、trace 上下文通过|
|patchelf|缺失；官方包独立解包|0.18.0；`T/bin/patchelf`|读取 fixture 的 `/lib64/ld-linux-x86-64.so.2` 通过；未修改 ELF 或实际切换 libc/ld|
|socat|已安装，不重装|1.8.1.1；`/usr/bin/socat` → `/usr/bin/socat1`|STDIN→STDOUT 无网络传输 `SOCAT_LOCAL_OK` 通过；未测试 TCP 服务模式|
|radare2|已有，不另装 Rizin|`/usr/bin/radare2` 自报 6.0.5，dpkg 包版本 6.0.4+dfsg-1；分别保留原始事实|读取 fixture ELF `iI`，报告架构、位数、Canary、NX、PIE/Full RELRO 通过；不据此宣称完整逆向功能全通过|
|gdb-multiarch|缺失，按需暂不安装|无|本次只有原生 x86-64 fixture，没有跨架构需求，未验证|

### 静态、动态和进程交互结果

- **静态分析通过**：Main 与 Worker 各自编译自己的 fixture；readelf 读取 Header 和符号表，objdump 输出 marker 反汇编，nm/strings 定位符号和回显格式。pyelftools 读取真实符号表，pwntools 确认 `PIE=True / NX=True / Canary=True / RELRO=Full`，ROPgadget 找到实际 gadget。
- **GDB 批处理通过**：`break marker` → `run` 命中 `n=41`，`info registers rip rsp rbp` 读出寄存器，`bt` 包含 marker/main，`x/wd &fixture_value` 与 `print n` 均为 41；继续执行后程序正常退出。Main 和 Worker 两种 cwd 均执行成功。
- **pwntools 进程交互通过**：本地子进程输出 `READY`，脚本发送 `PWN_TOOLCHAIN_OK`，收到 `ECHO:PWN_TOOLCHAIN_OK:42`，子进程退出 0。导入和实际进程交互均在选定 venv Python 下完成。
- **GDB PTY 通过**：经真实 `terminal_open / terminal_send` 逐条输入断点、运行、寄存器、bt 和内存命令，最后 `quit`；终端资源 `exited / exit_code=0`。初次验收脚本对 `Breakpoint 1, marker` 的连续文本断言未处理 ANSI 颜色，因此脚本返回失败；随后对已保存原始输出去除 ANSI 后核对全部标记通过，没有重复运行已成功的 PTY 调试。这是验收脚本断言问题，不是 GDB 执行失败。
- **超时和清理通过**：只对测试 GDB 执行嵌入 Python `sleep(30)`，Executor 操作超时为 2 秒；实际记录 `termination_reason=execution_timeout`、退出码 1、不可变完成回执 `group_confirmed_exited=true`。原 Main/Worker 测试 Job 与补充检查也核对进程组退出证据；最后按工具链路径检查 `/proc`，无本次工具链或隔离 Executor 残留进程。
- **GEF 兼容性通过（本次基础上下文范围）**：实际载入官方脚本后在本地程序断点显示寄存器、栈、代码、线程及 trace；`version` 输出 GDB 18.1 / GDB-Python 3.14。没有写全局 `.gdbinit`，使用时需显式 `-ex 'source T/sysroot/usr/share/gdb/gef.py'`。未验证其所有插件、远程调试或非 x86-64 功能。

初次 pwntools 导入在没有 TERM 的非交互环境输出 terminfo 警告，但 ELF 分析和进程交互成功，不影响这两项结果；命令示例给出 `TERM=xterm`。radare2 提示未应用 relocation，本次只读基本 ELF 信息，不将此当作完整重定位分析验收。

### 尚未完成项与最终状态

- **未完成：生产默认 PATH 自动可用、系统级包安装。** 当前有活动 PTY，且无免密管理员权限；本次只完成独立工具链与显式 bash 激活使用。不能写成系统环境已全部修复。
- **未验证：生产 Pi→控制端→生产 Executor 同笔完整链路。** 生产 Pi 绑定真实付费模型，禁止切换或启动模型；本次证明的是 Pi 工具/控制端 Mock 分段，加上同机真实 Executor Worker 工作区的实际工具执行能力。
- **未验证：跨架构、真实题目 libc/ld、远程调试、真实 exploit 效果、完整 GEF 插件集。** 未安装 gdb-multiarch、QEMU 全套、交叉编译器或特定 libc，无相应本次需求。
- 安装前后生产普通 Job 状态计数一致：cancelled 7、failed 105、succeeded 2534、unknown 22；活动终端仍为原 ID / PID / start ticks，生产 boot ID 未变。独立测试实例已退出，证据与无害 fixture 留存。
- 当前生产 Executor 安装源文件 26 项哈希与本机一致，未改执行端代码，不需同步或重启。没有进行应用代码交付，未触发前端构建、依赖更新或桌面入口重启。
- `uv run python scripts/check_encoding.py` 默认范围 **782 个文件通过**；本次报告及 10 个维护辅助脚本另经相同 `check_file` 规则检查，全部 UTF-8 无 BOM、无替换字符和乱码。未运行其他回归。

## 5. 证据位置

- 本机 `work/pwn-environment-before.log`：只读进程、PATH、解释器、包状态、文件定位、sudo 与 APT 候选。
- `work/pwn-package-probe.log`：生产活动 PTY、目录权限及 APT 模拟安装影响。
- `work/pwn-install.log`、`work/pwn-install-resume.log`：实际下载/解包/专用 Python 安装记录，包含首次下载超时。
- `work/pwn-worker-directed.log`、`work/pwn-worker-rpc.log`：少量定向测试结果。
- `work/pwn-deployment-check.log`：生产 Worker 健康、Executor 身份和 26 文件哈希一致性。
- `work/pwn-final-probe.log`：生产活动资源身份、台账状态计数和独立库依赖核对。
- `work/pwn-executor-smoke.log`、`work/pwn-acceptance-357d767688.json`：首次同机真实 Executor 验收（包含 ANSI 断言失败原始证据）。
- `work/pwn-remaining-smoke.log`、`work/pwn-acceptance-fbd5049f09.json`：仅补做未完成的 GDB 超时、GEF 上下文和 socat 交互，全部通过。Kali 对应完整证据目录为 `T/acceptance-357d767688` 与 `T/acceptance-fbd5049f09`；含独立台账、spec、原始输出、完成回执和本地 fixture。
- 本机辅助脚本位于 `work/pwn_*.py`；只用于本次维护，不进入 Agent 工具注册。

未修改网络隔离、iptables、Docker、授权范围、模型配置、System Prompt、委派协议、已有数据库和历史测试数据。未进行 Git commit/push。
