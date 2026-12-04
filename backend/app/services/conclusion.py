"""实验结论领域服务。

在通用资源骨架之上补齐「按项目归属筛选 + 跨页按编号选择 + 批量送审回执」
这条业务链：

- 结论记录带「所属项目」与「结论简称」，同名简称在不同项目下互不串扰；
- 列表默认最新资料优先（迟到的更新/登记排到页首），但选择一律按内部 id
  与结论编号回查，页序变化不会改变本次选择；
- 选择会话、批次回执、项目审阅台账持久化在 workflow_store；
- 批次逐条按实际状态核对：可继续的执行送审，已撤回/越项目/不存在的分别
  记账，中断后可按选择或批次恢复核对。
"""
from __future__ import annotations

import re
from typing import Any

from app.store import store
from app.services.base import BaseModuleService
from app.workflow_store import now_text, workflow_store


def normalize_project(value: Any) -> str:
    """把项目名归一化为可比较的键：去空白、去常见前缀、大小写折叠。"""
    text = str(value or "").strip()
    text = re.sub(r"\s+", "", text)
    for prefix in ("项目", "Project", "project", "PROJECT"):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    return text.casefold()


def project_scope_keys(scope: str | int | None) -> set[str]:
    """打开某个项目时，把可能出现的项目标识写法都归一成匹配键集合。"""
    if scope is None or str(scope).strip() == "":
        return set()
    raw = str(scope).strip()
    keys = {raw.casefold(), normalize_project(raw)}
    if raw.isdigit():
        project = store.find("project", int(raw))
        if project:
            keys.add(normalize_project(project.get("项目名称")))
            keys.add(str(project.get("id")).casefold())
    else:
        for row in store.rows("project"):
            if (
                normalize_project(row.get("项目名称")) == normalize_project(raw)
                or str(row.get("id")) == raw
            ):
                keys.add(normalize_project(row.get("项目名称")))
                keys.add(str(row.get("id")).casefold())
                break
    return {key for key in keys if key}


def project_matches(row: dict[str, Any], scope: str | int | None) -> bool:
    """结论记录是否属于当前打开的项目（精确归属匹配，不做子串猜测）。"""
    keys = project_scope_keys(scope)
    if not keys:
        return True
    for field in ("所属项目", "项目名称", "项目编号", "project"):
        value = row.get(field)
        if value is None or str(value).strip() == "":
            continue
        if str(value).strip().casefold() in keys or normalize_project(value) in keys:
            return True
    return False


class ConclusionService(BaseModuleService):
    MODULE = "conclusion"
    ENTITY = "实验结论"
    OPERATION_TERM = "结论审核"
    ACTION_HOLD = None
    # 「所属项目」「结论简称」是项目化送审的归属与同名简称字段；
    # 结论编号仍排在第一位，保留历史 keyword 查询语义。
    LIST_FIELDS = [
        "结论编号", "结论简称", "所属项目", "关联方案", "结论摘要",
        "数据附件", "负责人", "附注",
    ]
    REQUIRED_FIELDS = ["结论编号", "关联方案", "结论摘要"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"结论审核": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    SEARCH_FIELDS = ["结论编号", "结论简称", "结论摘要", "关联方案", "负责人"]
    SUBMIT_ACTION = "提交确认"

    # ------------------------------------------------------------------
    # 查询：项目范围硬限制 + 历史查询方式兼容 + 最新优先排序
    # ------------------------------------------------------------------
    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
        project: str | None = None,
        exclude_status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        filters = dict(filters or {})
        scope = project
        # 兼容 ?所属项目=X / ?project=X / ?项目=X 等多种传参。
        for alias in ("project", "project_name", "所属项目", "项目", "项目名称"):
            value = filters.pop(alias, None)
            if (scope is None or not str(scope).strip()) and value and str(value).strip():
                scope = str(value).strip()

        rows = list(store.rows(self.MODULE))
        if scope and str(scope).strip():
            rows = [row for row in rows if project_matches(row, scope)]

        for field, expected in filters.items():
            if field in self.LIST_FIELDS and str(expected).strip():
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]

        if keyword and keyword.strip():
            kw = keyword.strip().casefold()
            rows = [
                row for row in rows
                if any(kw in str(row.get(field, "")).casefold() for field in self.SEARCH_FIELDS)
            ]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        if exclude_status:
            excluded = {item.strip() for item in str(exclude_status).split(",") if item.strip()}
            rows = [row for row in rows if row.get("status") not in excluded]

        # 最新资料优先：迟到的更新/登记（updated_at/created_at 最新）排到页首；
        # 时间戳相同或历史记录缺时间戳时按内部 id 倒序，保证顺序稳定可复算。
        rows.sort(
            key=lambda row: (
                str(row.get("updated_at") or row.get("created_at") or ""),
                int(row.get("id", 0) or 0),
            ),
            reverse=True,
        )
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def after_action(self, entry, action):
        if action == "结论审核" and entry.get("status") == "已确认":
            pref = entry.get("关联方案", "")
            for row in store.rows("protocol"):
                if row.get("方案编号") == pref:
                    row["附注"] = (row.get("附注", "") + " [已被结论锁定]").strip()
                break

    # ------------------------------------------------------------------
    # 项目与待审清单核对
    # ------------------------------------------------------------------
    def project_options(self) -> dict[str, Any]:
        """汇总可打开的项目：项目模块登记的项目 + 结论上实际出现的归属。"""
        options: dict[str, dict[str, Any]] = {}
        for project in store.rows("project"):
            name = str(project.get("项目名称") or f"项目{project.get('id')}")
            options[name] = {
                "name": name,
                "project_id": project.get("id"),
                "owner": project.get("负责人", ""),
                "source": "project",
            }
        for row in store.rows(self.MODULE):
            name = str(row.get("所属项目") or "").strip()
            if name and name not in options:
                options[name] = {
                    "name": name,
                    "project_id": None,
                    "owner": row.get("负责人", ""),
                    "source": "conclusion",
                }
        result = []
        for name, option in options.items():
            rows = [row for row in store.rows(self.MODULE) if project_matches(row, name)]
            option = dict(option)
            option.update({
                "conclusion_count": len(rows),
                "draft_count": sum(1 for r in rows if r.get("status") == "草稿"),
                "submittable_count": sum(1 for r in rows if r.get("status") == "草稿"),
                "in_review_count": sum(1 for r in rows if r.get("status") == "待确认"),
                "confirmed_count": sum(1 for r in rows if r.get("status") == "已确认"),
                "withdrawn_count": sum(1 for r in rows if r.get("status") == "已撤回"),
            })
            result.append(option)
        result.sort(key=lambda item: (item["project_id"] is None, str(item["name"])))
        return {"projects": result}

    @staticmethod
    def _slim(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row.get("id"),
            "结论编号": row.get("结论编号", ""),
            "结论简称": row.get("结论简称") or row.get("结论摘要", ""),
            "结论摘要": row.get("结论摘要", ""),
            "所属项目": row.get("所属项目", ""),
            "负责人": row.get("负责人", ""),
            "status": row.get("status", ""),
            "updated_at": row.get("updated_at") or row.get("created_at", ""),
        }

    def project_summary(self, project: str) -> dict[str, Any]:
        """项目待审清单：按状态分组的全部归属结论，供筛选清单与台账对账。"""
        rows = [row for row in store.rows(self.MODULE) if project_matches(row, project)]
        groups: dict[str, list[dict[str, Any]]] = {status: [] for status in self.STATUS_ORDER}
        for row in rows:
            groups.setdefault(str(row.get("status", "")), []).append(self._slim(row))
        draft = groups.get("草稿", [])
        in_review = groups.get("待确认", [])
        withdrawn = groups.get("已撤回", [])
        confirmed = groups.get("已确认", [])
        pending_review = draft + in_review
        return {
            "project": project,
            "total": len(rows),
            "draft": draft,
            "in_review": in_review,
            "confirmed": confirmed,
            "withdrawn": withdrawn,
            # 项目待审清单 = 草稿（可送审）+ 待确认（已送审待审核）
            "pending_review": pending_review,
            "submittable_ids": [item["id"] for item in draft],
            "pending_ids": [item["id"] for item in pending_review if item["id"] is not None],
            "withdrawn_ids": [item["id"] for item in withdrawn if item["id"] is not None],
        }

    # ------------------------------------------------------------------
    # 按实际编号回查：同一次选择的所有结论都以 id 重新读当前记录
    # ------------------------------------------------------------------
    def resolve_items(
        self,
        ids: list[Any],
        project: str | None = None,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        seen: set[int] = set()
        for raw in ids or []:
            try:
                entry_id = int(raw)
            except (TypeError, ValueError):
                items.append({
                    "requested": raw, "id": None, "found": False, "in_scope": False,
                    "category": "invalid", "status": "",
                    "报告编号": str(raw or ""), "结论简称": "", "结论摘要": "",
                    "所属项目": "", "负责人": "",
                })
                continue
            if entry_id in seen:
                continue
            seen.add(entry_id)
            row = store.find(self.MODULE, entry_id)
            if row is None:
                items.append({
                    "requested": entry_id, "id": entry_id, "found": False,
                    "in_scope": False, "category": "missing", "status": "",
                    "报告编号": "", "结论简称": "", "结论摘要": "",
                    "所属项目": "", "负责人": "",
                })
                continue
            in_scope = not (project and str(project).strip()) or project_matches(row, project)
            status = str(row.get("status", ""))
            category = {
                "草稿": "ready",
                "待确认": "in_review",
                "已确认": "confirmed",
                "已撤回": "withdrawn",
            }.get(status, "other")
            items.append({
                "requested": entry_id,
                "id": entry_id,
                "found": True,
                "in_scope": bool(in_scope),
                "category": category if in_scope else "out_of_scope",
                "status": status,
                "报告编号": row.get("结论编号", ""),
                "结论简称": row.get("结论简称") or row.get("结论摘要", ""),
                "结论摘要": row.get("结论摘要", ""),
                "所属项目": row.get("所属项目", ""),
                "负责人": row.get("负责人", ""),
                "history": row.get("history", []),
            })
        return items

    def collect_targets(
        self,
        ids: list[Any] | None,
        report_nos: list[str] | None,
    ) -> tuple[list[int], list[dict[str, Any]]]:
        """把内部 id 与报告编号（结论编号）两种送审凭据归一成 id 列表。"""
        target_ids: list[int] = []
        unresolved: list[dict[str, Any]] = []
        for raw in ids or []:
            try:
                target_ids.append(int(raw))
            except (TypeError, ValueError):
                unresolved.append({
                    "requested": raw, "id": None, "found": False, "in_scope": False,
                    "category": "invalid", "status": "",
                    "报告编号": str(raw or ""), "结论简称": "", "结论摘要": "",
                    "所属项目": "", "负责人": "",
                })
        for no in report_nos or []:
            text = str(no or "").strip()
            if not text:
                continue
            row = next(
                (r for r in store.rows(self.MODULE)
                 if str(r.get("结论编号", "")).strip().casefold() == text.casefold()),
                None,
            )
            if row is None:
                unresolved.append({
                    "requested": text, "id": None, "found": False, "in_scope": False,
                    "category": "missing", "status": "",
                    "报告编号": text, "结论简称": "", "结论摘要": "",
                    "所属项目": "", "负责人": "",
                })
            else:
                target_ids.append(int(row["id"]))
        # 去重并保持选择顺序。
        unique: list[int] = []
        seen: set[int] = set()
        for entry_id in target_ids:
            if entry_id not in seen:
                seen.add(entry_id)
                unique.append(entry_id)
        return unique, unresolved

    # ------------------------------------------------------------------
    # 选择会话（跨页选择的服务端副本，中断后可恢复）
    # ------------------------------------------------------------------
    def save_selection(
        self,
        *,
        project: str,
        ids: list[Any],
        query: dict[str, Any] | None = None,
        selection_id: str | None = None,
    ) -> dict[str, Any]:
        target_ids, unresolved = self.collect_targets(ids, None)
        selection = workflow_store.save_selection(
            project=project or "",
            ids=target_ids,
            query=query or {},
            selection_id=selection_id,
        )
        items = self.resolve_items(selection["ids"], project)
        items.extend(unresolved)
        return {"ok": True, "selection": selection, "items": items,
                "summary": self._summarize_items(items)}

    def get_selection_detail(self, selection_id: str) -> dict[str, Any] | None:
        selection = workflow_store.get_selection(selection_id)
        if selection is None:
            return None
        items = self.resolve_items(selection["ids"], selection["project"])
        return {**selection, "items": items, "summary": self._summarize_items(items)}

    @staticmethod
    def _summarize_items(items: list[dict[str, Any]]) -> dict[str, int]:
        summary = {"total": len(items), "ready": 0, "withdrawn": 0, "in_review": 0,
                   "confirmed": 0, "missing": 0, "out_of_scope": 0, "invalid": 0, "other": 0}
        for item in items:
            category = item.get("category", "other")
            summary[category] = summary.get(category, 0) + 1
        return summary

    # ------------------------------------------------------------------
    # 批量送审 + 回执 + 台账同步 + 中断恢复
    # ------------------------------------------------------------------
    def submit_batch(
        self,
        *,
        project: str | None = None,
        ids: list[Any] | None = None,
        report_nos: list[str] | None = None,
        selection_id: str | None = None,
        action: str | None = None,
        query: dict[str, Any] | None = None,
        actor: str | None = None,
    ) -> dict[str, Any]:
        action = action or self.SUBMIT_ACTION
        if action not in self.ACTION_RULES:
            return {"ok": False, "message": f"动作「{action}」不属于结论模块可执行范围"}

        selection = None
        if selection_id:
            selection = workflow_store.get_selection(selection_id)
            if selection is not None:
                project = project or selection.get("project")
                query = query or selection.get("query")
                if not ids and not report_nos:
                    ids = selection.get("ids")

        target_ids, unresolved = self.collect_targets(ids, report_nos)
        if not target_ids and not unresolved:
            return {"ok": False, "message": "本次选择为空：请先在项目清单中勾选要送审的结论编号"}

        scope = project or ""
        batch = workflow_store.create_batch(
            project=scope,
            ids=target_ids,
            query=query or {},
            action=action,
            selection_id=selection_id if selection else None,
        )
        batch_id = batch["batch_id"]
        items: list[dict[str, Any]] = []
        counts: dict[str, int] = {
            "submitted": 0, "withdrawn": 0, "in_review": 0, "confirmed": 0,
            "out_of_scope": 0, "missing": 0, "failed": 0,
        }

        def record(item: dict[str, Any]) -> None:
            items.append(item)
            outcome = item["outcome"]
            counts[outcome] = counts.get(outcome, 0) + 1
            # 每处理一条就持久化回执，模拟/支持批量中断后的逐条恢复。
            workflow_store.update_batch(batch_id, items=items, status="processing", counts=counts)

        for entry_id in target_ids:
            resolved = self.resolve_items([entry_id], scope or None)[0]
            record(self._process_batch_item(resolved, action, batch_id, scope, actor))

        for missing in unresolved:
            missing_item = {
                **missing,
                "outcome": "missing", "ok": False,
                "message": "按编号未回查到对应结论，可能已归档或编号有误",
                "at": now_text(),
            }
            record(missing_item)

        receipt = workflow_store.update_batch(
            batch_id, items=items, status="completed", counts=counts
        ) or batch
        if selection is not None:
            workflow_store.link_selection_batch(selection["selection_id"], batch_id)

        submitted = counts["submitted"]
        withdrawn = counts["withdrawn"]
        message = (
            f"送审批次 {batch_id} 已处理 {len(items)} 条：成功送审 {submitted} 条"
            + (f"，已撤回 {withdrawn} 条（需重新挑选）" if withdrawn else "")
            + (f"，其他状态/异常 {sum(v for k, v in counts.items() if k not in ('submitted','withdrawn'))} 条"
               if any(v for k, v in counts.items() if k not in ("submitted", "withdrawn")) else "")
        )
        return {
            "ok": True,
            "message": message,
            **receipt,
            "items": items,
            "counts": counts,
        }

    def _process_batch_item(
        self,
        resolved: dict[str, Any],
        action: str,
        batch_id: str,
        project: str,
        actor: str | None,
    ) -> dict[str, Any]:
        base_item = {
            "requested": resolved.get("requested"),
            "id": resolved.get("id"),
            "found": resolved.get("found", False),
            "in_scope": resolved.get("in_scope", False),
            "category": resolved.get("category"),
            "status": resolved.get("status", ""),
            "报告编号": resolved.get("报告编号", ""),
            "结论简称": resolved.get("结论简称", ""),
            "结论摘要": resolved.get("结论摘要", ""),
            "所属项目": resolved.get("所属项目", ""),
            "负责人": resolved.get("负责人", ""),
            "at": now_text(),
        }
        if not resolved.get("found"):
            return {**base_item, "outcome": "missing", "ok": False,
                    "message": "按实际编号回查不到该结论"}
        if not resolved.get("in_scope"):
            return {**base_item, "outcome": "out_of_scope", "ok": False,
                    "message": f"该结论归属「{resolved.get('所属项目') or '其他项目'}」，不在当前项目「{project}」范围内，已拦截"}
        category = resolved.get("category")
        if category == "withdrawn":
            row = store.find(self.MODULE, int(resolved["id"]))
            return {
                **base_item,
                "outcome": "withdrawn", "ok": False,
                "message": "该结论在送审前已撤回，不能继续送审；可查看撤回历史并从原项目重新挑选",
                "history": (row or {}).get("history", []),
            }
        if category == "confirmed":
            return {**base_item, "outcome": "confirmed", "ok": True,
                    "message": "该结论已审核确认，无需重复送审"}
        if category == "in_review":
            return {**base_item, "outcome": "in_review", "ok": True,
                    "message": "该结论已处于待确认（送审中），沿用既有送审状态"}

        # 草稿（或其他可流转状态）：执行与单条动作完全相同的领域规则。
        entry, action_message = self.run_action(int(resolved["id"]), action, remark=actor)
        if entry is None:
            return {**base_item, "outcome": "failed", "ok": False, "message": action_message}
        from_status = resolved.get("status", "")
        to_status = entry.get("status", "")
        workflow_store.add_ledger_entry(
            batch_id=batch_id,
            project=project or str(entry.get("所属项目") or ""),
            conclusion_id=int(entry["id"]),
            report_no=str(entry.get("结论编号", "")),
            short_name=str(entry.get("结论简称") or entry.get("结论摘要", "")),
            action=action,
            from_status=from_status,
            to_status=to_status,
            message=action_message,
        )
        return {
            **base_item,
            "status": to_status,
            "outcome": "submitted", "ok": True,
            "message": action_message,
            "from_status": from_status,
            "to_status": to_status,
        }

    def get_batch_detail(self, batch_id: str) -> dict[str, Any] | None:
        batch = workflow_store.get_batch(batch_id)
        if batch is None:
            return None
        checks = self.resolve_items(batch.get("ids", []), batch.get("project") or None)
        groups = self._summarize_items(checks)
        return {**batch, "ok": True, "live_checks": checks, "live_summary": groups}

    def resume_batch(self, batch_id: str) -> dict[str, Any] | None:
        """中断恢复：按批次保存的编号重新核对，只继续处理仍可送审的条目。"""
        batch = workflow_store.get_batch(batch_id)
        if batch is None:
            return None
        action = batch.get("action") or self.SUBMIT_ACTION
        project = batch.get("project") or ""
        existing = {item.get("id"): item for item in batch.get("items", []) if item.get("id") is not None}
        items: list[dict[str, Any]] = []
        counts = {"submitted": 0, "withdrawn": 0, "in_review": 0, "confirmed": 0,
                  "out_of_scope": 0, "missing": 0, "failed": 0}
        for entry_id in batch.get("ids", []):
            resolved = self.resolve_items([entry_id], project or None)[0]
            prior = existing.get(int(entry_id))
            if prior and prior.get("outcome") == "submitted":
                item = prior
            elif resolved.get("category") == "ready":
                item = self._process_batch_item(resolved, action, batch_id, project, "resume")
            else:
                if resolved.get("found") and resolved.get("in_scope"):
                    item = self._process_batch_item(resolved, action, batch_id, project, "resume")
                else:
                    item = {
                        **(prior or {}),
                        "requested": resolved.get("requested"),
                        "id": resolved.get("id"),
                        "outcome": "missing" if not resolved.get("found") else "out_of_scope",
                        "ok": False,
                        "message": "恢复核对时记录已不可用",
                        "at": now_text(),
                    }
            items.append(item)
            counts[item["outcome"]] = counts.get(item["outcome"], 0) + 1
        receipt = workflow_store.update_batch(batch_id, items=items, status="completed", counts=counts) or batch
        return {**receipt, "ok": True, "message": "已按原选择编号恢复核对并续处理可继续的条目",
                "items": items, "counts": counts}

    def list_receipts(self, project: str | None = None) -> dict[str, Any]:
        batches = workflow_store.list_batches(project=project)
        return {"ok": True, "batches": batches}

    def list_ledger(self, project: str | None = None, batch_id: str | None = None) -> dict[str, Any]:
        return {"ok": True, "entries": workflow_store.list_ledger(project=project, batch_id=batch_id)}

    def get_history(self, entry_id: int) -> dict[str, Any] | None:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None
        return {"ok": True, "entry": entry, "history": entry.get("history", [])}
