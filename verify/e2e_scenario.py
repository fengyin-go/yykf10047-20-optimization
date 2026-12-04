#!/usr/bin/env python3
"""验收剧本端到端核对（仅用标准库，直连运行中的后端）。

用法：
    python3 verify/e2e_scenario.py [base_url]

默认 http://127.0.0.1:8011 。脚本会按任务描述完整走一遍：
登记 X/Y 同简称报告 -> 按项目 X 检索只出 X -> 页一/页三各选一条 ->
插入迟到页首 -> 按编号回查仍可辨认 -> 提交前撤回一条 -> 批量送审回执
（一条已送审、一条已撤回）-> 回执可查、台账同步 -> 撤回项历史与原查询
-> 从 X 重挑合法报告 -> 选择恢复核对 -> 历史查询方式兼容。
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8011"

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"_raw": raw}


def get(path: str) -> dict:
    status, payload = call("GET", path)
    assert status == 200, f"GET {path} -> {status}: {payload}"
    return payload


def post(path: str, body: dict) -> dict:
    status, payload = call("POST", path, body)
    assert status == 200, f"POST {path} -> {status}: {payload}"
    return payload


def create_conclusion(report_no: str, project: str, short: str, summary: str) -> dict:
    return post("/api/conclusion", {
        "values": {
            "结论编号": report_no,
            "结论简称": short,
            "所属项目": project,
            "关联方案": f"PROT-{project}-01",
            "结论摘要": summary,
            "数据附件": f"附件-{report_no}.dat",
            "负责人": f"{project}项目负责人",
            "附注": "验收剧本登记",
        }
    })


def list_all(project: str | None = None, keyword: str | None = None,
             size: int = 5, **extra) -> list[dict]:
    items: list[dict] = []
    page = 1
    while True:
        qs = [f"page={page}", f"size={size}"]
        if project:
            qs.append(f"project={urllib.parse.quote(project)}")
        if keyword:
            qs.append(f"keyword={urllib.parse.quote(keyword)}")
        for key, value in extra.items():
            qs.append(f"{key}={urllib.parse.quote(str(value))}")
        result = get(f"/api/conclusion?{'&'.join(qs)}")
        items.extend(result["items"])
        if len(items) >= result["total"] or not result["items"]:
            return items
        page += 1


def main() -> int:
    import urllib.parse  # noqa: PLC0415

    print(f"== 目标服务 {BASE} ==")
    health = get("/api/health")
    check("健康检查", health.get("ok") is True, str(health))

    SHARED = "同源结论简称-验收"

    # 0) 登记 X / Y 两个项目（项目模块），让项目选择器有明确归属
    for name in ("X", "Y"):
        res = post("/api/project", {
            "values": {
                "项目名称": name,
                "立项日期": "2026-12-01",
                "研究目标": f"项目{name}的结论归属验收",
                "所属科室": "验收科室",
                "负责人": f"{name}负责人",
                "附注": "e2e",
            }
        })
        check(f"登记项目 {name}", res.get("ok") is True, str(res))

    # 1) 用相同简称登记 X 的 12 条（足够 3 页，size=5）与 Y 的 6 条
    x_ids: dict[str, int] = {}
    for i in range(1, 13):
        no = f"CONC-X-{i:03d}"
        res = create_conclusion(no, "X", SHARED, f"X 报告 {i}：{SHARED}（独有内容 {i}）")
        check(f"登记 X 报告 {no}", res.get("ok") and res["entry"]["id"] > 3, str(res)[:200])
        x_ids[no] = res["entry"]["id"]
    y_ids: dict[str, int] = {}
    for i in range(1, 7):
        no = f"CONC-Y-{i:03d}"
        res = create_conclusion(no, "Y", SHARED, f"Y 报告 {i}：{SHARED}（独有内容 {i}）")
        check(f"登记 Y 报告 {no}", res.get("ok"), str(res)[:200])
        y_ids[no] = res["entry"]["id"]

    # 2) 按 X + 相同简称检索：只出现 X 的报告
    x_hits = list_all(project="X", keyword=SHARED, size=5)
    check("按 X+同简称检索返回 12 条", len(x_hits) == 12, f"got {len(x_hits)}")
    check("X 检索结果全部归属 X", all(str(r.get("所属项目")) == "X" for r in x_hits),
          str([(r["结论编号"], r.get("所属项目")) for r in x_hits]))
    y_hits = list_all(project="Y", keyword=SHARED, size=5)
    check("按 Y+同简称检索只返回 6 条 Y", len(y_hits) == 6 and all(r.get("所属项目") == "Y" for r in y_hits),
          f"got {len(y_hits)}")
    # 中文归属参数与别名同样生效
    alias = get(f"/api/conclusion?{urllib.parse.urlencode({'所属项目': 'X', 'keyword': SHARED, 'size': 5})}")
    check("中文参数 所属项目=X 同样限域", alias["total"] == 12 and all(r["所属项目"] == "X" for r in alias["items"]),
          str(alias.get("total")))
    # 不带项目时同名简称确实跨 X/Y（说明项目限域是必要的）
    both = list_all(keyword=SHARED, size=5)
    check("不加项目时同简称跨 X/Y 共 18 条", len(both) == 18, f"got {len(both)}")

    # 3) 第 1 页与第 3 页各挑一条（size=5，最新优先排序）
    page1 = get("/api/conclusion?project=X&keyword=" + urllib.parse.quote(SHARED) + "&page=1&size=5")
    page3 = get("/api/conclusion?project=X&keyword=" + urllib.parse.quote(SHARED) + "&page=3&size=5")
    check("第 1 页有 5 条", len(page1["items"]) == 5, str(len(page1["items"])))
    check("第 3 页有 2 条", len(page3["items"]) == 2, str(len(page3["items"])))
    pick_a = page1["items"][0]   # 页首（最新的 X-012）
    pick_b = page3["items"][0]   # 第 3 页首条（X-002）
    check("选定两条来自不同页且编号不同",
          pick_a["id"] != pick_b["id"] and pick_a["结论编号"] != pick_b["结论编号"],
          f"{pick_a['结论编号']} / {pick_b['结论编号']}")
    id_a, id_b = pick_a["id"], pick_b["id"]
    no_a, no_b = pick_a["结论编号"], pick_b["结论编号"]

    # 4) 保存跨页选择（服务端会话 + 按 id 回查）
    query_snapshot = {"project": "X", "keyword": SHARED, "page_size": 5}
    sel = post("/api/conclusion/selection", {
        "project": "X", "ids": [id_a, id_b], "query": query_snapshot,
    })
    check("选择会话保存并回查 2 条", sel["ok"] and sel["selection"]["selection_id"] and len(sel["items"]) == 2,
          str(sel)[:300])
    check("回查条目编号与原选择一致",
          {i["id"] for i in sel["items"]} == {id_a, id_b}
          and {i["报告编号"] for i in sel["items"]} == {no_a, no_b},
          str(sel["items"]))
    sid = sel["selection"]["selection_id"]

    # 5) X 的更新资料迟到，登记后排到页首
    late = create_conclusion("CONC-X-LATE", "X", SHARED, f"X 迟到的更新资料：{SHARED}")
    id_late = late["entry"]["id"]
    page1_after = get("/api/conclusion?project=X&keyword=" + urllib.parse.quote(SHARED) + "&page=1&size=5")
    check("迟到更新排到新页首", page1_after["items"][0]["id"] == id_late,
          f"head={page1_after['items'][0].get('结论编号')}")
    # 新页序下原选择仍可按编号辨认
    recheck = post("/api/conclusion/selection", {"project": "X", "ids": [id_a, id_b], "query": query_snapshot,
                                                 "selection_id": sid})
    by_id = {i["id"]: i for i in recheck["items"]}
    check("插入页首后原条目仍按实际编号辨认",
          by_id[id_a]["报告编号"] == no_a and by_id[id_b]["报告编号"] == no_b,
          str([(i["id"], i["报告编号"]) for i in recheck["items"]]))

    # 6) 提交前把页三那条撤回
    wd = post(f"/api/conclusion/{id_b}/actions", {"action": "撤回记录", "remark": "验收：提交前撤回"})
    check("页三条目撤回成功", wd.get("ok") and wd["entry"]["status"] == "已撤回", str(wd)[:200])
    hist_b = get(f"/api/conclusion/{id_b}/history")
    actions_b = [e["action"] for e in hist_b["history"]]
    check("撤回项留有完整历史（登记+撤回记录）",
          "登记" in actions_b and "撤回记录" in actions_b and hist_b["entry"]["status"] == "已撤回",
          str(actions_b))

    # 7) 批量送审同一次选择（两条都按编号提交）
    receipt = post("/api/conclusion/batches", {
        "project": "X", "ids": [id_a, id_b], "selection_id": sid,
        "query": query_snapshot, "action": "提交确认",
    })
    check("批量送审返回回执", receipt.get("ok") and receipt.get("batch_id"), str(receipt)[:300])
    bid = receipt["batch_id"]
    outcomes = {item["id"]: item for item in receipt["items"] if item.get("id")}
    check("未撤回的页一条目送审成功",
          outcomes[id_a]["outcome"] == "submitted" and outcomes[id_a]["to_status"] == "待确认",
          str(outcomes.get(id_a)))
    check("撤回条目在批次中被核对为 withdrawn 且未被复活",
          outcomes[id_b]["outcome"] == "withdrawn" and outcomes[id_b]["status"] == "已撤回",
          str(outcomes.get(id_b)))
    check("回执计数正确", receipt["counts"].get("submitted") == 1 and receipt["counts"].get("withdrawn") == 1,
          str(receipt["counts"]))
    check("回执保存了原查询", receipt.get("query", {}).get("project") == "X"
          and receipt["query"].get("keyword") == SHARED, str(receipt.get("query")))

    # 8) 回执仍可查（列表 + 详情），另一条送审回执可追溯
    batch_list = get("/api/conclusion/batches?project=X")
    check("回执列表包含本批次", any(b["batch_id"] == bid for b in batch_list["batches"]),
          str([b["batch_id"] for b in batch_list["batches"]]))
    detail = get(f"/api/conclusion/batches/{bid}")
    check("回执详情可查且含实时核对", detail["batch_id"] == bid and "live_checks" in detail, str(detail)[:200])
    receipt_a = next((it for it in detail["items"] if it.get("id") == id_a), None)
    check("成功条目的送审回执明细可查",
          receipt_a and receipt_a["outcome"] == "submitted" and receipt_a["报告编号"] == no_a,
          str(receipt_a)[:200])

    # 9) 结果同步到项目审阅台账
    ledger = get("/api/conclusion/ledger?project=X")
    ledger_rows = [e for e in ledger["entries"] if e["batch_id"] == bid]
    check("台账同步本次批次（含成功送审记录）",
          any(e["conclusion_id"] == id_a and e["report_no"] == no_a and e["to_status"] == "待确认"
              for e in ledger_rows),
          str([(e["conclusion_id"], e["report_no"], e["batch_id"]) for e in ledger_rows]))

    # 10) 按回执打开撤回项历史（回执内嵌历史 + 独立历史接口）
    receipt_b = next(it for it in detail["items"] if it.get("id") == id_b)
    check("回执内携带撤回项历史快照",
          any(h.get("action") == "撤回记录" for h in receipt_b.get("history", [])),
          str(receipt_b.get("history"))[:200])
    hist_again = get(f"/api/conclusion/history/{id_b}")
    check("历史接口（/history/{id}）可打开撤回项历史",
          hist_again["entry"]["结论编号"] == no_b and any(h["action"] == "撤回记录" for h in hist_again["history"]))

    # 11) 按回执原查询回到 X，能重新挑合法报告
    restored = list_all(project=receipt["query"]["project"], keyword=receipt["query"]["keyword"], size=5)
    check("按原查询恢复后仍限定 X 且含迟到条目",
          all(r["所属项目"] == "X" for r in restored) and any(r["id"] == id_late for r in restored),
          f"n={len(restored)}")
    summary = get("/api/conclusion/project-summary?project=X")
    check("项目待审清单包含可继续条目且撤回单独分组",
          id_b in summary["withdrawn_ids"] and len(summary["submittable_ids"]) >= 1,
          f"draft={summary['submittable_ids']} withdrawn={summary['withdrawn_ids']}")
    # 从 X 重新挑一条合法（草稿）报告，按报告编号送审
    legal = next(r for r in restored if r["status"] == "草稿" and r["id"] not in (id_a, id_b, id_late))
    repick = post("/api/conclusion/batches", {
        "project": "X", "report_nos": [legal["结论编号"]], "query": receipt["query"],
    })
    check("从 X 重挑合法报告并按编号送审成功",
          repick.get("ok") and repick["items"][0]["outcome"] == "submitted"
          and repick["items"][0]["报告编号"] == legal["结论编号"], str(repick)[:300])
    ledger2 = get(f"/api/conclusion/ledger?batch_id={repick['batch_id']}")
    check("重挑送审同样同步台账", len(ledger2["entries"]) == 1
          and ledger2["entries"][0]["report_no"] == legal["结论编号"], str(ledger2)[:200])
    # 撤回项可用 exclude_status 从合法候选中排除
    candidates = get("/api/conclusion?project=X&exclude_status=" + urllib.parse.quote("已撤回") + "&size=200")
    check("候选查询可排除已撤回报告",
          all(r["status"] != "已撤回" for r in candidates["items"]) and candidates["total"] >= 12,
          f"total={candidates['total']}")

    # 12) 中断恢复：选择会话核对已撤回 vs 可继续（取两条未被前文触碰的 X 报告）
    rec_withdraw, rec_keep = "CONC-X-004", "CONC-X-005"
    s2 = post("/api/conclusion/selection", {"project": "X", "ids": [x_ids[rec_withdraw], x_ids[rec_keep]]})
    sid2 = s2["selection"]["selection_id"]
    post(f"/api/conclusion/{x_ids[rec_withdraw]}/actions", {"action": "撤回记录"})
    recovered = get(f"/api/conclusion/selection/{sid2}")
    cats = {i["id"]: i["category"] for i in recovered["items"]}
    check("恢复选择：分别核对已撤回与可继续",
          cats[x_ids[rec_withdraw]] == "withdrawn" and cats[x_ids[rec_keep]] == "ready",
          str(cats))
    # 对第一个混合批次执行 resume：不应把已撤回项复活，成功项保持
    resume = call("POST", f"/api/conclusion/batches/{bid}/resume", {})[1]
    check("批次恢复接口可执行且撤回项仍撤回",
          resume.get("ok") and any(i["id"] == id_b and i["outcome"] == "withdrawn" for i in resume["items"])
          and all(i["id"] != id_b or i["status"] == "已撤回" for i in resume["items"]),
          str(resume)[:300])

    # 13) 历史报告查询方式兼容（种子 CONC-0001）
    legacy_field = get("/api/conclusion?" + urllib.parse.urlencode({"结论编号": "CONC-0001"}))
    check("历史查询方式：按结论编号字段过滤仍可用",
          legacy_field["total"] == 1 and legacy_field["items"][0]["结论编号"] == "CONC-0001",
          str(legacy_field)[:200])
    legacy_kw = get("/api/conclusion?keyword=CONC-0001")
    check("历史查询方式：keyword 仍能回查旧报告",
          any(r["结论编号"] == "CONC-0001" for r in legacy_kw["items"]), str(legacy_kw)[:200])
    legacy_detail = get("/api/conclusion/1")
    check("历史报告详情接口兼容", legacy_detail["结论编号"] == "CONC-0001")

    # 14) 越项目编号被拦截：把 Y 的 id 放进 X 批次
    cross = post("/api/conclusion/batches", {"project": "X", "ids": [y_ids["CONC-Y-001"]]})
    check("跨项目选择被范围拦截（Y 报告不会进入 X 送审）",
          cross["items"][0]["outcome"] == "out_of_scope" and cross["items"][0]["status"] != "待确认",
          str(cross)[:300])

    print(f"\n== 结果：{passed} passed, {failed} failed ==")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
