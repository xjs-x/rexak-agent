import { SkillLibrary } from "../SkillLibrary";

export function SkillsPage({ sessionId, sessionTitle }: { sessionId: string; sessionTitle: string }) {
  return (
    <div className="rx-content">
      <div className="rx-page-head">
        <div>
          <div className="rx-page-title">Skill 库</div>
          <div className="rx-page-sub">外部 Skill 的安装、版本与资源；加载状态按对话隔离，分轮提交避免版本竞争。</div>
        </div>
      </div>
      {!sessionId ? (
        <div className="rx-card"><div className="rx-empty">先在"对话"中选择一个任务，再管理其 Skill 加载状态。</div></div>
      ) : (
        <div className="rx-card">
          <div className="rx-card-head"><div className="rx-card-title">Skill 管理{sessionTitle ? <span className="rx-card-sub">{sessionTitle}</span> : null}</div></div>
          <div className="rx-card-body">
            <SkillLibrary sessionId={sessionId} />
          </div>
        </div>
      )}
    </div>
  );
}
