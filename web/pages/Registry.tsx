import { useState } from "react";
import { Bot, RefreshCw, Blocks, PackageCheck } from "lucide-react";
import { Badge, Empty, Panel, Table, Tabs } from "../ui/kit";
import { Facts, useActions } from "../ui/actions";
import { useACX, type Row } from "../ui/state";

export function Host() {
  const { s, act, toast } = useACX();
  const host = s.host || {};
  const platforms: Row[] = host.platforms || [];
  return (
    <div className="stack">
      <Panel
        title="模型调用方式"
        extra={<Badge tone="green">宿主管理</Badge>}
      >
        <div className="host-model">
          <span className="host-model-icon"><Bot size={23} /></span>
          <div>
            <strong>{host.modelName || "由宿主当前会话提供"}</strong>
            <p>ACX 直接使用 WorkBuddy、Claude、Codex 等 Agent 平台当前会话中的模型。</p>
          </div>
        </div>
        <div className="host-points">
          <div><b>不重复接入</b><span>不要求在 ACX 中添加模型供应商或 API 地址</span></div>
          <div><b>不保存密钥</b><span>不读取、不保存宿主模型 API Key</span></div>
          <div><b>职责分离</b><span>宿主模型负责推理与生成，ACX 负责知识、记忆、策略和事实核验</span></div>
        </div>
      </Panel>
      <Panel
        title="已检测 Agent 平台"
        extra={<button onClick={async () => {
          try {
            await act("host-scan");
            toast("宿主与插件清单已重新扫描");
          } catch {
            /* Runtime feedback */
          }
        }}><RefreshCw size={15} />重新扫描</button>}
      >
        {platforms.length ? (
          <Table
            rows={platforms}
            cols={[
              ["name", "平台"],
              ["scope", "发现范围"],
              ["skillsCount", "技能数"],
              ["pluginsCount", "插件数"],
              ["status", "状态"],
            ]}
            onView={(r) => <></>}
          />
        ) : (
          <Empty
            text="尚未检测到 Agent 平台目录"
            hint="在宿主安装并启用 ACX Skill 后重新扫描。预览环境不会读取本机目录。"
          />
        )}
        <p className="help">{host.note || "宿主目录只读扫描，不会修改平台配置。"}</p>
      </Panel>
      <Panel title="运行边界">
        <Facts rows={[
          ["模型选择", "由 Agent 宿主负责"],
          ["模型生成", "由当前 Agent 会话负责"],
          ["ACX Runtime", "检索知识、召回记忆、整理认知上下文、执行事实核验"],
          ["独立模型 API", "不需要"],
          ["扫描时间", host.scannedAt ? new Date(host.scannedAt).toLocaleString("zh-CN", { hour12: false }) : "—"],
        ]} />
      </Panel>
    </div>
  );
}

export function Skills() {
  const { s, act, toast } = useACX();
  const a = useActions();
  const [tab, setTab] = useState("已安装技能");
  const skills: Row[] = s.skills || [];
  const plugins: Row[] = s.plugins || [];
  return (
    <div className="stack">
      <Panel
        title="宿主插件与技能清单"
        extra={
          <button className="primary" onClick={async () => {
            try {
              await act("host-scan");
              toast("已读取 Agent 平台的安装清单");
            } catch {
              /* Runtime feedback */
            }
          }}>
            <RefreshCw size={15} />扫描已安装资源
          </button>
        }
      >
        <div className="host-model">
          <span className="host-model-icon"><PackageCheck size={22} /></span>
          <div>
            <strong>读取宿主现有安装，不重复造一套插件管理器</strong>
            <p>展示 WorkBuddy 用户技能、内置插件、市场插件、连接器技能，以及其他已检测 Agent 平台的 Skill。</p>
          </div>
        </div>
        <div className="summaryline">
          <span>{skills.length} 个已发现技能</span>
          <span>{plugins.length} 个已发现插件或连接器</span>
          <span>{(s.host?.platforms || []).length} 个宿主平台</span>
        </div>
        <Tabs items={["已安装技能", "已安装插件"]} value={tab} onChange={setTab} />
        {tab === "已安装技能" ? (
          skills.length ? (
            <Table
              rows={skills}
              cols={[
                ["name", "技能名称"],
                ["host", "所属平台"],
                ["source", "安装来源"],
                ["version", "版本"],
                ["status", "发现状态"],
              ]}
              onView={(r) => a.detail(
                r.name,
                <Facts rows={[
                  ["说明", r.description],
                  ["所属平台", r.host],
                  ["安装来源", r.source],
                  ["版本", r.version],
                  ["技能目录", r.path],
                  ["关键词", r.tags || "未声明"],
                  ["管理方式", "启用、禁用、更新和卸载由宿主平台管理"],
                ]} />,
              )}
            />
          ) : (
            <Empty text="没有发现已安装技能" hint="支持的宿主目录中尚未发现 SKILL.md。" />
          )
        ) : plugins.length ? (
          <Table
            rows={plugins}
            cols={[
              ["name", "插件名称"],
              ["marketplace", "市场或来源"],
              ["version", "版本"],
              ["skillsCount", "附带技能"],
              ["status", "状态"],
            ]}
            onView={(r) => a.detail(
              r.name,
              <Facts rows={[
                ["插件名称", r.name],
                ["市场或来源", r.marketplace],
                ["版本", r.version],
                ["安装来源", r.source],
                ["附带技能", r.skillsCount],
                ["插件目录", r.path],
                ["管理方式", "插件生命周期由 Agent 宿主管理；ACX 仅只读读取"],
              ]} />,
            )}
          />
        ) : (
          <Empty text="没有发现插件缓存" hint="WorkBuddy 插件缓存和连接器目录为空，或当前平台不提供本地插件目录。" />
        )}
        <p className="help">
          ACX 只读取清单与 SKILL.md 元数据，不执行插件代码、不修改宿主文件，也不代替宿主执行启用或卸载。
        </p>
      </Panel>
    </div>
  );
}
