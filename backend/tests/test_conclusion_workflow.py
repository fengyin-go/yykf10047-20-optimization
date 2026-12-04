"""结论项目化送审工作流的领域测试：覆盖验收剧本的关键不变量。

这些测试直接走领域服务（与 HTTP 路由同一套逻辑），使用带唯一后缀的
项目名/报告编号，避免与示例数据和其它测试互相干扰。
"""
from __future__ import annotations

import uuid

import pytest

from app.services import SERVICES
from app.services.conclusion import ConclusionService, project_matches
from app.workflow_store import WorkflowStore


@pytest.fixture()
def conclusion() -> ConclusionService:
    service = SERVICES["conclusion"]
    assert isinstance(service, ConclusionService)
    return service


@pytest.fixture()
def workflow(tmp_path, monkeypatch) -> WorkflowStore:
    """把工作流表指向临时库，回执/台账测试互不污染。"""
    wf = WorkflowStore(tmp_path / "workflow.sqlite3")
    monkeypatch.setattr("app.services.conclusion.workflow_store", wf)
    return wf


def _register(service: ConclusionService, report_no: str, project: str, short: str, **extra):
    values = {
        "结论编号": report_no,
        "结论简称": short,
        "所属项目": project,
        "关联方案": f"PROT-{project}",
        "结论摘要": f"{report_no} 摘要",
        "数据附件": f"{report_no}.dat",
        "负责人": f"{project}-负责人",
        "附注": "pytest",
    }
    values.update(extra)
    entry, missing = service.create_entry(values)
    assert entry is not None, f"登记失败，缺字段：{missing}"
    return entry


class TestProjectScopedSearch:
    def test_same_short_name_isolated_by_project(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        x_project, y_project = f"X-{tag}", f"Y-{tag}"
        short = f"同名简称-{tag}"
        x_rows = [_register(conclusion, f"TC-X-{tag}-{i}", x_project, short) for i in range(1, 4)]
        y_rows = [_register(conclusion, f"TC-Y-{tag}-{i}", y_project, short) for i in range(1, 3)]

        items, total = conclusion.list_entries(project=x_project, keyword=short, page=1, size=20)
        assert total == 3
        assert {row["id"] for row in items} == {row["id"] for row in x_rows}
        assert all(project_matches(row, x_project) for row in items)

        y_items, y_total = conclusion.list_entries(project=y_project, keyword=short)
        assert y_total == 2
        assert {row["id"] for row in y_items} == {row["id"] for row in y_rows}

        # 中文归属参数走 filters 别名也能限域
        alias_items, alias_total = conclusion.list_entries(
            filters={"所属项目": x_project}, keyword=short)
        assert alias_total == 3
        assert all(row["所属项目"] == x_project for row in alias_items)

    def test_late_update_ranks_first_but_ids_stable(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        project = f"P-{tag}"
        short = f"页序简称-{tag}"
        first = _register(conclusion, f"TC-ORD-{tag}-1", project, short)
        second = _register(conclusion, f"TC-ORD-{tag}-2", project, short)

        page1, total = conclusion.list_entries(project=project, keyword=short, page=1, size=1)
        assert total == 2
        assert page1[0]["id"] == second["id"]  # 最新登记排页首

        late = _register(conclusion, f"TC-ORD-{tag}-LATE", project, short)
        page1_after, _ = conclusion.list_entries(project=project, keyword=short, page=1, size=1)
        assert page1_after[0]["id"] == late["id"]  # 迟到资料插到新页首

        # 页序变化后，按实际 id 回查仍是原来两条
        resolved = conclusion.resolve_items([first["id"], second["id"]], project)
        assert {item["id"] for item in resolved} == {first["id"], second["id"]}
        assert all(item["category"] == "ready" for item in resolved)

    def test_legacy_query_still_works(self, conclusion, workflow):
        items, total = conclusion.list_entries(filters={"结论编号": "CONC-0001"})
        assert total == 1 and items[0]["结论编号"] == "CONC-0001"
        kw_items, _ = conclusion.list_entries(keyword="CONC-0002")
        assert any(row["结论编号"] == "CONC-0002" for row in kw_items)


class TestBatchSubmission:
    def test_mixed_batch_withdrawn_and_submitted(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        project = f"BATCH-X-{tag}"
        short = f"送审简称-{tag}"
        alive = _register(conclusion, f"TC-B-{tag}-A", project, short)
        withdrawn = _register(conclusion, f"TC-B-{tag}-W", project, short)

        # 保存跨页选择
        saved = conclusion.save_selection(
            project=project, ids=[alive["id"], withdrawn["id"]],
            query={"project": project, "keyword": short})
        sid = saved["selection"]["selection_id"]
        assert saved["summary"]["ready"] == 2

        # 提交前撤回其中一条
        w_entry, msg = conclusion.run_action(withdrawn["id"], "撤回记录", remark="测试撤回")
        assert w_entry is not None and w_entry["status"] == "已撤回"
        assert any(h["action"] == "撤回记录" for h in w_entry["history"])

        receipt = conclusion.submit_batch(
            project=project, ids=[alive["id"], withdrawn["id"]],
            selection_id=sid, query={"project": project, "keyword": short})
        assert receipt["ok"] is True
        assert receipt["counts"]["submitted"] == 1
        assert receipt["counts"]["withdrawn"] == 1

        by_id = {item["id"]: item for item in receipt["items"]}
        assert by_id[alive["id"]]["outcome"] == "submitted"
        assert by_id[alive["id"]]["to_status"] == "待确认"
        assert by_id[withdrawn["id"]]["outcome"] == "withdrawn"
        # 撤回项没有被批次复活
        assert conclusion.get_entry(withdrawn["id"])["status"] == "已撤回"
        assert conclusion.get_entry(alive["id"])["status"] == "待确认"

        # 回执可查
        detail = conclusion.get_batch_detail(receipt["batch_id"])
        assert detail is not None and detail["live_summary"]["withdrawn"] == 1
        assert detail["query"]["project"] == project

        # 台账同步
        ledger = workflow.list_ledger(project=project, batch_id=receipt["batch_id"])
        assert len(ledger) == 1
        assert ledger[0]["conclusion_id"] == alive["id"]
        assert ledger[0]["report_no"] == alive["结论编号"]
        assert ledger[0]["to_status"] == "待确认"

        # 撤回项历史可按编号打开
        history = conclusion.get_history(withdrawn["id"])
        actions = [h["action"] for h in history["history"]]
        assert "登记" in actions and "撤回记录" in actions

    def test_submit_by_report_numbers_and_repick(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        project = f"REPICK-{tag}"
        short = f"重挑简称-{tag}"
        bad = _register(conclusion, f"TC-R-{tag}-W", project, short)
        good = _register(conclusion, f"TC-R-{tag}-G", project, short)
        conclusion.run_action(bad["id"], "撤回记录")

        # 按回执原查询回到项目，排除撤回项后能挑到合法报告
        candidates, total = conclusion.list_entries(
            project=project, keyword=short, exclude_status="已撤回")
        assert total == 1 and candidates[0]["id"] == good["id"]

        receipt = conclusion.submit_batch(
            project=project, report_nos=[good["结论编号"]], query={"project": project})
        assert receipt["ok"]
        assert receipt["items"][0]["outcome"] == "submitted"
        assert receipt["items"][0]["报告编号"] == good["结论编号"]

        # 用报告编号误填已撤回项 -> 批次记为 withdrawn，不复活
        again = conclusion.submit_batch(project=project, report_nos=[bad["结论编号"]])
        assert again["items"][0]["outcome"] == "withdrawn"
        assert conclusion.get_entry(bad["id"])["status"] == "已撤回"

    def test_cross_project_id_blocked(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        x = f"CROSS-X-{tag}"
        y = f"CROSS-Y-{tag}"
        x_row = _register(conclusion, f"TC-CX-{tag}", x, f"cross-{tag}")
        y_row = _register(conclusion, f"TC-CY-{tag}", y, f"cross-{tag}")

        receipt = conclusion.submit_batch(project=x, ids=[y_row["id"], x_row["id"]])
        by_id = {item["id"]: item for item in receipt["items"]}
        assert by_id[y_row["id"]]["outcome"] == "out_of_scope"
        assert by_id[x_row["id"]]["outcome"] == "submitted"
        # Y 的记录状态不变
        assert conclusion.get_entry(y_row["id"])["status"] == "草稿"

    def test_selection_recovery_reconciles_states(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        project = f"RECOVER-{tag}"
        short = f"恢复简称-{tag}"
        a = _register(conclusion, f"TC-REC-{tag}-A", project, short)
        b = _register(conclusion, f"TC-REC-{tag}-B", project, short)
        saved = conclusion.save_selection(project=project, ids=[a["id"], b["id"]])
        sid = saved["selection"]["selection_id"]

        conclusion.run_action(a["id"], "撤回记录")
        detail = conclusion.get_selection_detail(sid)
        categories = {item["id"]: item["category"] for item in detail["items"]}
        assert categories[a["id"]] == "withdrawn"
        assert categories[b["id"]] == "ready"

        # 批次中断恢复：resume 只处理可继续项，撤回项保持撤回
        receipt = conclusion.submit_batch(project=project, ids=[a["id"], b["id"]], selection_id=sid)
        resumed = conclusion.resume_batch(receipt["batch_id"])
        assert resumed is not None
        outcomes = {item["id"]: item["outcome"] for item in resumed["items"]}
        assert outcomes[a["id"]] == "withdrawn"
        assert outcomes[b["id"]] == "submitted"

    def test_project_summary_matches_filter_scope(self, conclusion, workflow):
        tag = uuid.uuid4().hex[:8]
        project = f"SUM-{tag}"
        short = f"清单简称-{tag}"
        drafts = [_register(conclusion, f"TC-SUM-{tag}-D{i}", project, short) for i in range(2)]
        withdrawn = _register(conclusion, f"TC-SUM-{tag}-W", project, short)
        conclusion.run_action(withdrawn["id"], "撤回记录")

        summary = conclusion.project_summary(project)
        assert summary["total"] == 3
        assert set(summary["submittable_ids"]) == {row["id"] for row in drafts}
        assert summary["withdrawn_ids"] == [withdrawn["id"]]
        # 筛选清单（不带状态过滤）与项目归属总量对得上
        items, total = conclusion.list_entries(project=project, keyword=short, size=200)
        assert total == summary["total"] == len(items)
