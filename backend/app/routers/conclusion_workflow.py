"""实验结论项目化送审工作流接口。

这些静态/多级路径在路由汇总中先于通用资源路由注册，避免被
``/api/{module}/{entry_id}``（entry_id 为 int）抢先匹配。

接口围绕验收剧本设计：

- GET  /api/conclusion/project-options   可打开的项目清单
- GET  /api/conclusion/project-summary    项目待审清单（与筛选清单对账）
- POST /api/conclusion/selection          保存跨页选择并按 id 回查
- GET  /api/conclusion/selection/{sid}    恢复选择会话并核对各项状态
- POST /api/conclusion/batches           按编号批量送审，返回回执
- POST /api/conclusion/batch-submit       同上（别名）
- GET  /api/conclusion/batches            回执列表
- GET  /api/conclusion/batches/{bid}      回执详情（含实时核对）
- POST /api/conclusion/batches/{bid}/resume 中断恢复续处理
- GET  /api/conclusion/receipts           回执列表（别名）
- GET  /api/conclusion/receipts/{bid}     回执详情（别名）
- GET  /api/conclusion/ledger             项目审阅台账
- GET  /api/conclusion/history/{id}       结论操作历史
- GET  /api/conclusion/{id}/history       结论操作历史（另一路径）
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.schemas import BatchPayload, SelectionPayload
from app.services import SERVICES

router = APIRouter(prefix="/api/conclusion", tags=["结论送审工作流"])


def conclusion_service():
    service = SERVICES.get("conclusion")
    if service is None:  # pragma: no cover - 注册表始终包含 conclusion
        raise HTTPException(status_code=404, detail="未知业务模块：conclusion")
    return service


@router.get("/project-options")
def project_options() -> dict:
    return conclusion_service().project_options()


@router.get("/project-summary")
def project_summary(project: str = Query(..., description="当前打开的项目名称/编号")) -> dict:
    return conclusion_service().project_summary(project)


@router.get("/pending")
def pending_checklist(project: str = Query(...)) -> dict:
    """项目待审清单：与结论筛选清单使用同一项目归属口径。"""
    return conclusion_service().project_summary(project)


@router.post("/selection")
def save_selection(payload: SelectionPayload) -> dict:
    service = conclusion_service()
    return service.save_selection(
        project=payload.project or "",
        ids=payload.ids,
        query=payload.query,
        selection_id=payload.selection_id,
    )


@router.get("/selection/{selection_id}")
def get_selection(selection_id: str) -> dict:
    detail = conclusion_service().get_selection_detail(selection_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"选择会话 {selection_id} 不存在")
    return detail


@router.post("/batches")
def create_batch(payload: BatchPayload) -> dict:
    result = conclusion_service().submit_batch(
        project=payload.project,
        ids=payload.ids,
        report_nos=payload.report_nos,
        selection_id=payload.selection_id,
        action=payload.action,
        query=payload.query,
    )
    if not result.get("ok"):
        # 业务校验失败仍以 200 + ok=false 返回，与统一动作接口约定一致。
        return result
    return result


@router.post("/batch-submit")
def batch_submit_alias(payload: BatchPayload) -> dict:
    return create_batch(payload)


@router.get("/batches")
def list_batches(project: str | None = Query(default=None)) -> dict:
    return conclusion_service().list_receipts(project=project)


@router.get("/batches/{batch_id}")
def get_batch(batch_id: str) -> dict:
    detail = conclusion_service().get_batch_detail(batch_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"送审回执 {batch_id} 不存在")
    return detail


@router.post("/batches/{batch_id}/resume")
def resume_batch(batch_id: str) -> dict:
    result = conclusion_service().resume_batch(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"送审批次 {batch_id} 不存在")
    return result


@router.get("/receipts")
def list_receipts_alias(project: str | None = Query(default=None)) -> dict:
    return conclusion_service().list_receipts(project=project)


@router.get("/receipts/{batch_id}")
def get_receipt_alias(batch_id: str) -> dict:
    return get_batch(batch_id)


@router.get("/ledger")
def ledger(
    project: str | None = Query(default=None),
    batch_id: str | None = Query(default=None),
) -> dict:
    return conclusion_service().list_ledger(project=project, batch_id=batch_id)


@router.get("/history/{entry_id}")
def history_by_prefix(entry_id: int) -> dict:
    result = conclusion_service().get_history(entry_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"实验结论 {entry_id} 不存在或已归档")
    return result


@router.get("/{entry_id}/history")
def history_by_suffix(entry_id: int) -> dict:
    return history_by_prefix(entry_id)
