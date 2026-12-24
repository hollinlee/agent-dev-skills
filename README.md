# agent-dev-skills

面向 GPT / Codex 的工程与科研技能。工程任务由当前会话担任主管，按交付物委派具名智能体。主管定目标、查进度、审原始产物、决定返修或换人。工作有依赖时逐项交接，只有真正独立的任务才启动蜂群。保留 [oil-dev-skills](https://github.com/oil-oil/oil-dev-skills) 和 [oil-ui](https://github.com/oil-oil/oil-ui) 的资产登记、文件边界、文档与界面检查。

## 快速上手

```bash
npx skills add hollinlee/agent-dev-skills
```

上方命令安装远端版本。试用本地改动请直接使用本仓库的 `skills/`。工程套件建议一起安装六个 `dev-*` 目录，保留相邻布局。脚本从目标项目根目录运行，按实际安装位置替换 `skills/` 前缀。静态检查使用 Python 3.9+ 和 Git，共用 `dev-delegate/scripts/dev_contract.py`，无需调用模型。

| 想做什么 | 在 Codex 中输入 |
| --- | --- |
| 完整交付 | `$dev-delegate 改造订单导出。先调研筛选与导出链路，让设计师负责交互。完成后从第二页独立试用，核对全部匹配记录。` |
| 排查问题 | `$dev-delegate 只调查导出超时。追踪真实入口，区分事实和假设，给我最小复现。` |
| 100× 优化 | `$dev-delegate 尝试让批量导出快 100 倍。先测基线，保持 CSV 内容、行序和错误行为。用同一批输入实测，说明收益、代价与瓶颈。` |
| Shift Left | `$dev-delegate 这次又漏了 ID 为 0 的记录。修好并 shift left，让旧错在最早可行的检查里失败，证明合法输入仍通过。` |
| 复杂改造 | `$dev-delegate 规划并实施导出流式化，先比较可行方案，用峰值内存和输出等价性验收。` |
| 只审不改 | `$dev-review 审查当前改动，给出能复现的回归、位置和证据缺口。不要改文件。` |

## 视觉设计基础

[design-foundations](skills/design-foundations/SKILL.md) 由 [dev-ui](skills/dev-ui/SKILL.md)、[figure-designer](skills/figure-designer/SKILL.md) 和 [shtu-slides](skills/shtu-slides/SKILL.md) 共用。安装时将它与所用技能并列放在同一个 `skills/` 内，单独使用时也可直接调用 `$design-foundations`。

从[六套规范的适用范围](skills/design-foundations/references/sources.md)选择当前媒介的做法。用[成品几何检查](skills/design-foundations/references/measure.md)复查真实渲染中的错位和分组，再按目标设备、印刷栏宽或投影距离目检。

## 为什么保留六个工程技能

`dev-delegate` 统一管理岗位、模型档位和任务状态。其余五个技能保存可复用的方法和脚本。角色名只标识专员职责，多个同岗实例可使用同一方法。用户可以直接调用某项技能，调度仍遵循同一套规则。受派专员只完成当前交付物。

| 技能 | 使用时机 | 输出或检查 |
| --- | --- | --- |
| [dev-delegate](skills/dev-delegate/SKILL.md) | 开发入口、具名派工、优化与监督 | 依赖、模型路由、并行检查、进度和主管签收 |
| [dev-plan](skills/dev-plan/SKILL.md) | 跨模块变更、设计取舍、需要保留的计划 | 文件范围、复用与清理项、验收条件、写入前预检 |
| [dev-review](skills/dev-review/SKILL.md) | 审查 diff、独立试用 | 代码证据、真实入口与反例，分别出具结论 |
| [dev-ui](skills/dev-ui/SKILL.md) | 界面设计、改版、评审 | 复用 Token、可选三方向预览、静态扫描与浏览器检查 |
| [dev-docs](skills/dev-docs/SKILL.md) | 文档盘点和同步 | 断链、过时引用、重复文档与变更影响 |
| [dev-govern](skills/dev-govern/SKILL.md) | 首次接入、规则治理和清理草稿 | 登记表、文档白名单、同步和收尾检查 |

### 从分工到验收

| 阶段 | 怎样交接 |
| --- | --- |
| 调查 | Iris 查原始资料或复现条件。两个独立问题可分给两个具名实例 |
| 设计 | Lin 定技术契约，Mira 做人物、视觉或交互设计，Quinn 用反例挑战关键假设 |
| 实施 | Kai 按单一行为实现并自测。涉及文档时，Page 对照已确定的接口修订说明 |
| 验收 | 主管核实产物。Vera 审查 diff，Echo 在独立上下文操作同一版本，修复后重验 |
| 攻坚 | Sage 仅接收常规路径无法解决的具体难题，使用最高档模型。解决后交回原岗位 |

查看[订单任务示例](skills/dev-delegate/references/team.example.json)和[主管操作指南](skills/dev-delegate/references/supervision.md)。其中页面与导出调查可以并行。两份证据签收后才设计接口。界面实现等设计交稿，审查和试用等两端整合。主管默认每 2 分钟或到里程碑检查进展，直接询问阻碍。对照产物给出差距、修正要求和复验例。反馈后同样失败就先停旧实例，再交给新实例。

`supervise.py` 记录原生代理的派单与签收，提示何时跟进，检查声明过的依赖、文件和独占资源。启动、联络、停止与质量判断由主管通过宿主完成。脚本不在后台轮询。可用 `python3 skills/dev-delegate/scripts/crew.py` 查看岗位和模型档位，按需导出项目级代理配置。

### 小修与计划

小修直接给 Kai 一项明确的修改，主管核对差异，再由 Echo 试用。只需串行交接时可省略任务记录。需要文件边界检查时直接运行 `python3 skills/dev-review/scripts/verify_gate.py --allowed-files "src/date.py,tests/test_date.py"`。只要求讨论或审查时保留源码原样。

跨会话或复杂任务可以保留计划。下面用 `export-stream` 举例。

```bash
python3 skills/dev-plan/scripts/init_task.py --task-id export-stream --title "降低导出内存峰值"
# 按 dev-plan 填好 .dev/tasks/export-stream/plan.md，再将 status 改为 ready
python3 skills/dev-review/scripts/verify_gate.py --task-id export-stream --preflight
# 实施，核实并运行项目检查，按 acceptance 复测实际行为
python3 skills/dev-review/scripts/verify_gate.py --task-id export-stream
```

预检仅校验声明，最终静态检查针对整个未提交工作区。脚本不自动执行 `fast_checks`，也不能证明行为正确。已有用户改动应单独核对。没有登记表时，脚本默认允许的 Markdown 为 `README.md` 和 `AGENTS.md`。涉及 UI 时补实际交互，性能任务保留可比较的输入、输出与计时数据。详见[实验与纠错提示](skills/dev-delegate/references/experiments.md)。

### 项目接入与迁移

- 需要项目治理时运行 `python3 skills/dev-govern/scripts/govern.py init`。登记实际共享资产和正式文档。收尾前按 [dev-govern](skills/dev-govern/SKILL.md) 运行 `sync-check`，修订文档并验证。`finish` 会删除指定的任务草稿，应在验收和清理授权满足后使用。
- 迁移时对照[协作模板](skills/dev-govern/references/AGENTS.example.md)，更新旧 `AGENTS.md` 中单会话、固定模型和无条件并行的约定，保留项目审批与权限。旧计划仍支持原字段。新版计划增加 `acceptance`，预检前须核实内容并把 `draft` 改为 `ready`。
- 优先调用宿主开放的原生子代理。需要进程沙箱、Profile 或旧路由时可使用 [CLI 通道](skills/dev-delegate/references/cli.md)。同一任务只选一个通道。既有 `delegate.yaml` 仅影响 CLI，角色映射会覆盖档位映射。启动前核对模型，无法独立试用时明确标出缺口。
- 工作方式参考 OpenAI 的[技能加载](https://learn.chatgpt.com/docs/build-skills)、[子代理](https://learn.chatgpt.com/docs/agent-configuration/subagents)和[非交互式执行](https://learn.chatgpt.com/docs/non-interactive-mode)说明。

## 工程方法与出处

Lauren Tan（@poteto）在 [All Code Is Slop (Except Mine)](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine) 中用 **The Poteto Pyramid** 解释校验成本。优先把错误挡在代码结构和静态检查里，再用验证补足运行时行为和关键不变量。自然语言与人工审查留给需要判断的部分。这里将这个顺序用于交接。派工前检查依赖与文件范围，提交后运行验证，最后由主管核对原始产物与试用证据。

| 主题 | 在本套件中的应用 |
| --- | --- |
| [100× 目标](https://x.com/poteto/status/2126754224843473374)与[实证要求](https://x.com/poteto/status/2127183911050690606) | 允许探索不同算法。报告同口径结果，区分挑战目标与实测收益 |
| [Shift Left](https://x.com/poteto/status/2134680206749352047)、[工程清单](https://x.com/poteto/status/2130046873268334977)与[持续维护](https://x.com/poteto/status/2129302748898484386) | 复现纠错，提取约束，验证旧错会失败且正常输入仍通过 |
| [复述问题](https://x.com/poteto/status/2104744961904394699)、[领域术语](https://x.com/poteto/status/2128224903812006072)与[自动化目标](https://x.com/poteto/status/2123159537016533493) | 先明确用户结果，再选择路径和可观察指标 |
| [pstack 实践](https://x.com/poteto/status/2097732320606507506)、[避免集中式流程](https://x.com/poteto/status/2129382835240710394)与[开源技能](https://github.com/cursor/plugins/tree/main/pstack/skills) | 用小实验解决设计争议，按任务加载方法，主管只派所需岗位 |

中文辅助阅读包括[演讲译文](https://x.com/leo_xiaolei/status/2120808164962525310)、[资料索引](https://x.com/boss_leo_liu/status/2130271276753457356)与[对话示例](https://x.com/SUOHA_AI/status/2129810628533440681)。[实验提示词](skills/dev-delegate/references/experiments.md)基于这些资料改写。岗位名、模型分档、跟进时间和签收流程为本仓库的设计。

## 学术科研、论文写作与汇报技能

论文写作、润色与中译英统一用 [`paper-writer`](skills/paper-writer/SKILL.md)。起草时按问题和证据安排篇幅。润色时保留原有论证和作者风格，涉及科学含义的改动单独列出。

论文写作、润色、图表设计与投稿审读改编自普林斯顿大学 Zhuang Liu 的 [Writing Guide](https://github.com/zlab-princeton-internal/writing-guide) 和 [Figure & Table Guide](https://github.com/zlab-princeton-internal/figure-guide)，两份原作均采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。选题、文献核验、评测方法、润色、图表核验与审稿检查等内容也吸收并改写自 [HKUSTDial/Supervisor-Skills](https://github.com/HKUSTDial/Supervisor-Skills)。保留相关衍生技能及 `rebuttal-guidance` 的 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 声明，`drawio-reconstruction` 沿用 MIT 许可。

| 技能 | 适用场景 |
| --- | --- |
| [`idea-evaluator`](skills/idea-evaluator/SKILL.md) | 从研究想法和异常结果中发现问题，比较方向，设计能区分不同解释的验证 |
| [`deep-research`](skills/deep-research/SKILL.md) | 探索领域、聚焦问题或撰写综述，精读关键论文，核验文献身份与具体结论 |
| [`paper-writer`](skills/paper-writer/SKILL.md) | 提炼研究主线、规划大纲、起草论文、润色或中译英，核对证据和引用 |
| [`figure-designer`](skills/figure-designer/SKILL.md) | 设计或评审科研图表，检查数据表达、图注和最终版面 |
| [`drawio-reconstruction`](skills/drawio-reconstruction/SKILL.md) | 把现有图表或截图重建为可编辑的 Draw.io 文件 |
| [`pre-submission-reviewer`](skills/pre-submission-reviewer/SKILL.md) | 模拟同行评审，判断贡献与证据，或检查投稿文件和刊会要求。可按需结合 |
| [`rebuttal-guidance`](skills/rebuttal-guidance/SKILL.md) | 分析审稿意见，规划补充实验，起草、压缩或审读中英文 rebuttal 和修稿回复 |
| [`shtu-slides`](skills/shtu-slides/SKILL.md) | 按上科大风格制作和检查学术汇报，支持 [PPTX](skills/shtu-slides/references/authoring.md) 与 [LaTeX Beamer](skills/shtu-slides/references/beamer.md) |

上科大汇报沿用 [SHTU-Beamer](https://github.com/piaozhx/SHTU-Beamer) 的校色和导航风格。[PowerPoint 示例](skills/shtu-slides/assets/shtu-template.pptx)包含一套母版和十种版式。

### 和科研导师讨论选题

可以带着一条观察开始。例如「$idea-evaluator 随机选样追平了我的复杂策略。我手头只有训练日志。哪些解释值得查？先看什么最能改变判断？」

技能会区分观察与猜想，指出哪些主张需要收窄，给出能影响下一步决策的验证建议。明确要求打分时才给分。参见[选题与实验设计示例](skills/idea-evaluator/references/worked-examples.md)。

### 从文献调研发现研究机会

例如「$deep-research 我想了解调度算法如何权衡平均延迟和尾部延迟。先梳理研究脉络，遇到结论相反的关键论文就精读原文，检查负载、分位数和评测协议，最后指出值得验证的问题。」

调研可以从宽主题逐步聚焦，也可以从实验中的异常回溯文献。查看[关键论文精读方法](skills/deep-research/references/close-reading.md)和[引用核验协议](skills/deep-research/references/citation-protocol.md)。若关键原文缺失，报告会说明哪些判断仍无法核实。需要具体设计实验时，可将证据和未解问题交给 `idea-evaluator`。

### 从论文主张到图表证据

可对照两份中文原文，参见 [Writing Guide 中文版](https://github.com/zlab-princeton-internal/writing-guide/blob/09252b89402e7c0ee8ae8d6e63168c9a10aa519a/README_CN.md) 和 [Figure & Table Guide 中文版](https://github.com/zlab-princeton-internal/figure-guide/blob/9efba2eb4b2bbfc72a6ae0563c2f147dbf2eee6e/README_CN.md)。示例为本仓库自拟，字体、篇幅和排版以目标刊会要求为准。

1. **动笔前先试讲。** 用两三句话说清楚读者遇到了什么困难、工作改变了什么、证据在哪些条件下成立。引言先交代有依据的矛盾。正文优先呈现能检验主张的对照和例外，结论再说读者据此能做什么判断。
2. **遮住正文读图。** 按[科研图表指南](skills/figure-designer/SKILL.md)检查主图能否突出关键操作，再试着只凭实验图表和图注复述比较对象、条件和发现。把复述与摘要逐项比对。原指南的[流程图取舍](https://github.com/zlab-princeton-internal/figure-guide/blob/9efba2eb4b2bbfc72a6ae0563c2f147dbf2eee6e/examples/compare_pipeline_cn.png)和[字号对照](https://github.com/zlab-princeton-internal/figure-guide/blob/9efba2eb4b2bbfc72a6ae0563c2f147dbf2eee6e/examples/compare_page_cn.png)可直接用于组内讨论。
3. **改完再读一遍成稿。** [润色](skills/paper-writer/SKILL.md#润色已有文稿)时保留会改变结论的限定词。[投稿前检查](skills/pre-submission-reviewer/SKILL.md)时对照源文件与最终 PDF，复核图注、附录、引用和投稿摘要，按实际栏宽检查最小刻度。

#### 这张表能支持“全面领先”吗？

以下为模拟数据。三种方法在相同测试集上评估，每种设置测一次。延迟用同一设备、批大小 1 测量。粗体表示各列最优观测值，含并列。

| 方法 | 12 GPU·h 准确率 ↑ | 24 GPU·h 准确率 ↑ | 两档预算下的单样本延迟 ↓ |
| --- | ---: | ---: | ---: |
| Baseline | 78.2% | **81.1%** | 17 ms |
| Sparse | **79.4%** | 80.8% | **13 ms** |
| Hybrid | **79.4%** | 80.5% | 19 ms |

**结果段**可以写成“Sparse 在两档预算下的延迟均最低，为 13 ms。训练预算为 12 GPU·h 时，Sparse 与 Hybrid 的准确率并列最高。预算为 24 GPU·h 时，Sparse 的准确率比 Baseline 低 0.3 个百分点。”

**结论**可以进一步指出，在这组观测中，若按 24 GPU·h 下的准确率选方法，会选 Baseline。若要求单样本延迟低于 15 ms，三个候选中只有 Sparse 满足。单次测量无法说明这个差距是否稳定。

---

## 本地测试

```bash
python3 -m unittest discover -s tests -v
```

测试在临时目录验证依赖、并行冲突、换人、过期回报、独立试用和清理条件。CLI 测试使用模拟进程，不消耗外部模型调用。
