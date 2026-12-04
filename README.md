# 实验记录协作台

实验室人员协同管理实验方案、试剂配制批次和观测记录，按项目归属核对实验结论。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 实验项目 | `project` | 实验项目 | 项目名称、立项日期、研究目标 |
| 实验方案 | `protocol` | 实验方案 | 方案编号、方案版本、适用范围 |
| 试剂配制 | `reagent` | 试剂配制 | 试剂名称、配制日期、批次编号 |
| 样本登记 | `sample` | 样本 | 样本编号、样本类型、采集日期 |
| 观测记录 | `observation` | 观测记录 | 观测时间、观测指标、测量数值 |
| 仪器校准 | `instrument` | 仪器校准 | 仪器名称、校准日期、校准结果 |
| 实验结论 | `conclusion` | 实验结论 | 结论编号、关联方案、结论摘要 |
| 偏差记录 | `deviation` | 偏差记录 | 偏差描述、发现时间、影响评估 |
| 温控日志 | `temperature` | 温控日志 | 记录时间、设定温度、实际温度 |
| 耗材领用 | `consumable` | 耗材领用 | 耗材名称、领用数量、领用日期 |
| 标本制作 | `specimen` | 标本制作 | 标本编号、来源样本、制作方法 |
| 培养监测 | `culture` | 培养监测 | 培养基批号、接种日期、生长状态 |
| 灭菌记录 | `sterilization` | 灭菌记录 | 灭菌方法、灭菌温度、持续时间 |
| 溶液标定 | `solution` | 溶液标定 | 溶液名称、标定日期、标定浓度 |
| 检测方法 | `method` | 检测方法 | 方法编号、方法来源、适用范围 |
| 方法验证 | `validation` | 方法验证 | 验证方法、验证参数、回收率值 |
| 废液处理 | `waste` | 废液处理 | 废液类型、产生日期、处理方式 |
| 安全巡检 | `safety` | 安全巡检 | 巡检日期、巡检区域、隐患描述 |
| 标准物质 | `reference` | 标准物质 | 物质名称、证书编号、定值日期 |
| 同行评审 | `review` | 同行评审 | 评审编号、评审意见、评审日期 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 实验结论：项目归属筛选与跨页批量送审

`conclusion` 模块在通用资源接口之外，新增了一条项目化送审工作流
（后端 `app/services/conclusion.py` + `app/routers/conclusion_workflow.py`
+ `app/workflow_store.py`，前端 `frontend/src/views/ConclusionView.vue`）：

- 结论新增 `所属项目`、`结论简称` 字段。项目 X / Y 即使登记相同简称，
  `GET /api/conclusion?project=X&keyword=<简称>` 也只返回 X 的报告；
  `project` 同时兼容 `所属项目`、`项目`、`project_name` 传参和项目编号。
- 结论列表默认按 `updated_at/created_at + id` 倒序，迟到的更新登记后排到页首；
  但跨页选择一律以结论内部 `id` / 报告编号（`结论编号`）为准，页序变化不影响原选择。
- 选择会话、批次回执、项目审阅台账持久化在同一 SQLite 库的
  `conclusion_selections` / `conclusion_batches` / `conclusion_ledger` 表。
- 每次动作都会写入结论行内 `history`（登记、动作、状态流转、时间）。

主要接口（均在 `/api/conclusion` 前缀下，工作流路由先于通用资源路由注册）：

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/project-options` | 可打开的项目清单及各状态结论计数 |
| GET | `/project-summary?project=X` | 项目待审清单（草稿/待确认/已确认/已撤回分组与 id 列表） |
| POST | `/selection` | 保存跨页选择 `{project, ids, query, selection_id}`，并按实际编号回查 |
| GET | `/selection/{selection_id}` | 恢复选择会话，返回每条当前状态分类（可继续/已撤回/…） |
| POST | `/batches`（别名 `/batch-submit`） | 按 `ids` 或 `report_nos` 批量送审，返回逐项回执并同步台账 |
| GET | `/batches`、`/batches/{id}`（别名 `/receipts`） | 回执列表 / 详情（含实时核对） |
| POST | `/batches/{id}/resume` | 中断恢复：按原编号重新核对并续处理可继续项 |
| GET | `/ledger?project=X` | 项目审阅台账 |
| GET | `/history/{id}`、`/{id}/history` | 单条结论的操作历史 |

通用查询方式保持兼容：`GET /api/conclusion?结论编号=CONC-0001`、
`?keyword=CONC-0001`、`?status=已撤回`、`?exclude_status=已撤回`、`page/size`
以及 `POST /api/conclusion/{id}/actions` 单条动作均不变。

验收剧本的端到端核对脚本（标准库实现，自带登记/撤回/插入页首/回执/恢复全流程断言）：

```bash
# 先启动后端（默认 127.0.0.1:8000），然后：
python3 verify/e2e_scenario.py http://127.0.0.1:8000
```

领域测试：`cd backend && .venv/bin/pytest tests/test_conclusion_workflow.py -q`。

前端访问 `/conclusion`（侧边栏「实验结论」）即进入项目送审工作台：
顶部选择/打开项目 → 分页表勾选（跨页保留在右侧选择篮，localStorage 与服务端会话双备份）
→ 「批量送审所选 N 条」→ 回执弹窗查看每项结果；撤回项可直接打开历史、
按回执原查询回到原项目重新挑选合法报告；右侧另有项目待审清单、送审回执与审阅台账。

