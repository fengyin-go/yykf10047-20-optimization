"""业务路由汇总：通用资源路由按模块分派，结论送审工作流路由优先注册。"""
from app.routers import conclusion_workflow, resource

# 顺序敏感：conclusion_workflow 含 /api/conclusion/... 的静态/多级路径，
# 必须先于通用资源路由的 /api/{module}/{entry_id}（int 路径参数）注册。
ROUTERS = [conclusion_workflow, resource]
