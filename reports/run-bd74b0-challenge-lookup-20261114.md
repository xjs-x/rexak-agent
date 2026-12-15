# RUN-bd74b0 题目定位排查（2026-11-14）

Run `bd74b059-ce53-4eca-a117-218b7c6a0b32` 的目标是 `The Last 3 Minutes`，当前处于用户暂停状态。它以 `AUTHORED-6953BB87` 调用 `get_challenge` 得到 `challenge_not_found`（404），调用 `list_challenge_attachments` 得到 `token_competition_forbidden`（403）。这些错误来自平台单题与未限定比赛的附件接口，不证明题目或实例不存在。Run 之后成功物化已提供的附件并在 Kali 中读取源码，四次 `run_command` 已成功。

同一令牌的只读 `list_competition_challenges` 在 TPCTF Human-AI Track 和 Agent Track 均能找到该 ID；当前账号的 Agent Track 队伍显示 `running_instances=1`，Human-AI Track 为 0。带 Agent Track 比赛 ID 的直接附件列表返回 200；`get_challenge` 即使带比赛 ID 仍返回 404。平台 `list_instances` 返回空，因此不能用它否定队伍中的运行实例。

已为 `ctfy_call_tool` 的 `get_challenge` 与 `list_challenge_attachments` 增加只读回退：在原平台接口返回相应错误时，若调用明确指定比赛，或当前账号只有一个含运行实例的比赛，就从该比赛的题目列表查找完全相同的题目 ID。比赛归属不唯一时保留原错误，不猜测。当前令牌的真实只读验证中，两项调用都从原错误恢复为成功，返回 Agent Track 的该题及 1 个附件元数据。

本轮未恢复 Run、启动新实例、访问靶机、提交答案或调用模型。运行中控制服务仍是旧进程，尚未加载这项修改。附件二进制下载接口未改；当前 Run 已持有本地附件。完整解题和 VPN 连通性未验证。
