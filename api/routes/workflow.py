"""
线性测试用例生成工作流 API 路由

流程：上传(原型图/需求文档) → 测试点思维导图(主/子功能) → 生成测试用例(表格)
支持思维导图与测试用例的增删改查。
"""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from pydantic import BaseModel, Field

from services.workflow_service import get_workflow_service
from api.dependencies import get_current_user_id
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/workflow", tags=["线性测试用例生成"])


def get_user_id(user_id: str = Depends(get_current_user_id)) -> str:
    """当前登录用户 ID（统一走签名 token 校验，禁止匿名兜底）"""
    return user_id


# ==================== 请求模型 ====================

class MindMapSaveInput(BaseModel):
    analysis_id: str = Field(..., description="分析ID")
    map_data: Dict[str, Any] = Field(..., description="完整思维导图数据")
    structure: Optional[Dict[str, Any]] = Field(
        default=None, description="规范化业务树（前端画布结构），用于版本快照追溯"
    )
    change_summary: Optional[str] = Field(default=None, description="本次保存的变更摘要")


class TestCaseInput(BaseModel):
    case_no: Optional[str] = Field(default=None, description="用例编号，留空自动生成")
    main_function: str = Field(default="", description="主功能")
    sub_function: str = Field(default="", description="子功能")
    priority: str = Field(default="P2", description="优先级")
    title: str = Field(..., description="用例标题")
    preconditions: str = Field(default="", description="预设条件")
    steps: List[str] = Field(default_factory=list, description="测试步骤")
    expected_result: str = Field(default="", description="预期结果")
    test_result: str = Field(default="未执行", description="测试结果")


class TestCaseUpdateInput(BaseModel):
    case_no: Optional[str] = None
    main_function: Optional[str] = None
    sub_function: Optional[str] = None
    priority: Optional[str] = None
    title: Optional[str] = None
    preconditions: Optional[str] = None
    steps: Optional[List[str]] = None
    expected_result: Optional[str] = None
    test_result: Optional[str] = None


class AnalysisUpdateInput(BaseModel):
    """人工编辑 AI 需求分析成果"""
    summary: Optional[str] = Field(default=None, description="分析摘要")
    test_points: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="测试点列表（label/priority/description）"
    )
    requirement_analysis: Optional[Dict[str, Any]] = Field(
        default=None, description="结构化需求事实"
    )


class AnalysisGenerateInput(BaseModel):
    """按项目 + 版本生成需求分析"""
    project_id: str = Field(..., description="项目ID")
    version_id: str = Field(..., description="版本ID")


# ==================== 端点 ====================

@router.post("/upload")
async def upload(
    file: Optional[UploadFile] = File(default=None),
    text: Optional[str] = Form(default=None),
    project_id: Optional[str] = Form(default=None),
    requirement_id: Optional[str] = Form(default=None),
    version_id: Optional[str] = Form(default=None),
    user_id: str = Depends(get_user_id)
):
    """上传 UI 原型图或需求文档，梳理测试点"""
    service = get_workflow_service()
    try:
        if file is not None:
            content = await file.read()
            result = service.ingest_file(
                file.filename or "未命名",
                content,
                user_id,
                project_id=project_id,
                requirement_id=requirement_id,
                version_id=version_id,
            )
        elif text and text.strip():
            result = service.ingest_text(
                text,
                user_id,
                project_id=project_id,
                requirement_id=requirement_id,
                version_id=version_id,
            )
        else:
            raise HTTPException(status_code=400, detail="请上传文件或输入需求文本")

        # 自动生成思维导图
        mind_map = service.build_mindmap(result["analysis_id"], user_id)
        return {
            "success": True,
            "message": "测试点梳理与思维导图生成完成",
            "analysis_id": result["analysis_id"],
            "data": {
                "summary": result["summary"],
                "source_name": result["source_name"],
                "source_type": result["source_type"],
                "test_points": result["test_points"],
                "mind_map": mind_map,
            }
        }
    except HTTPException:
        raise
    except ValueError as e:
        logger.warning(f"上传分析参数错误: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.opt(exception=True).error(f"上传分析失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@router.get("/analyses")
async def list_analyses(
    limit: int = 20,
    project_id: Optional[str] = None,
    version_id: Optional[str] = None,
    user_id: str = Depends(get_user_id)
):
    """列出当前用户的需求分析记录（可按项目/版本过滤）"""
    service = get_workflow_service()
    items = service.list_analyses(
        user_id, limit=limit, project_id=project_id, version_id=version_id
    )
    return {"success": True, "total": len(items), "data": {"items": items}}


@router.post("/analyses/generate")
async def generate_analysis(
    input_data: AnalysisGenerateInput,
    user_id: str = Depends(get_user_id)
):
    """按「项目 + 版本」汇总该版本资料并生成 AI 需求分析"""
    service = get_workflow_service()
    try:
        result = service.generate_from_version(
            input_data.project_id, input_data.version_id, user_id
        )
        return {
            "success": True,
            "message": "需求分析已生成",
            "data": {
                "analysis_id": result["analysis_id"],
                "summary": result["summary"],
                "test_points": result["test_points"],
                "mind_map": result.get("mind_map"),
                "version": result.get("version"),
            },
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.opt(exception=True).error(f"按版本生成分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.put("/analyses/{analysis_id}")
async def update_analysis(
    analysis_id: str,
    input_data: AnalysisUpdateInput,
    user_id: str = Depends(get_user_id)
):
    """人工编辑 AI 需求分析成果（摘要 / 测试点 / 结构化事实）

    保存后下游脑图标记待同步、关联用例标记待复核，由 /sync 显式传播。
    """
    service = get_workflow_service()
    try:
        result = service.update_analysis(
            analysis_id,
            user_id,
            summary=input_data.summary,
            test_points=input_data.test_points,
            requirement_analysis=input_data.requirement_analysis,
        )
        return {"success": True, "message": "分析成果已保存", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/analyses/{analysis_id}/sync")
async def sync_analysis(
    analysis_id: str,
    user_id: str = Depends(get_user_id)
):
    """按当前分析成果重建脑图，并把结构变更传播到测试用例"""
    from services.consistency_service import get_consistency_service

    try:
        result = get_consistency_service().sync_analysis_downstream(analysis_id, user_id)
        return {"success": True, "message": "已同步到思维导图与测试用例", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.opt(exception=True).error(f"同步下游失败: {e}")
        raise HTTPException(status_code=500, detail=f"同步失败: {str(e)}")


@router.get("/analyses/{analysis_id}")
async def get_analysis(
    analysis_id: str,
    user_id: str = Depends(get_user_id)
):
    """获取单条需求分析详情（测试点 + 思维导图 + 用例数量）"""
    service = get_workflow_service()
    detail = service.get_analysis_detail(analysis_id, user_id)
    if not detail:
        raise HTTPException(status_code=404, detail="未找到分析记录")
    return {"success": True, "data": detail}


@router.post("/mindmap/build")
async def build_mindmap(
    input_data: MindMapSaveInput,
    user_id: str = Depends(get_user_id)
):
    """重新生成思维导图"""
    service = get_workflow_service()
    try:
        mind_map = service.build_mindmap(input_data.analysis_id, user_id)
        return {"success": True, "message": "思维导图已生成", "data": {"mind_map": mind_map}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.put("/mindmap")
async def save_mindmap(
    input_data: MindMapSaveInput,
    user_id: str = Depends(get_user_id)
):
    """保存用户编辑后的思维导图（同时写入不可变版本快照）"""
    service = get_workflow_service()
    try:
        mind_map = service.save_mindmap(
            input_data.analysis_id,
            user_id,
            input_data.map_data,
            structure=input_data.structure,
            change_summary=input_data.change_summary,
        )
        return {"success": True, "message": "思维导图已保存", "data": {"mind_map": mind_map}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存失败: {str(e)}")


@router.get("/mindmap/versions")
async def list_mindmap_versions(
    analysis_id: str,
    user_id: str = Depends(get_user_id)
):
    """查询某次分析下的思维导图版本列表（仅元数据）"""
    service = get_workflow_service()
    items = service.list_mindmap_versions(analysis_id, user_id)
    return {"success": True, "total": len(items), "data": {"items": items}}


@router.get("/mindmap/versions/{version_id}")
async def get_mindmap_version(
    version_id: str,
    user_id: str = Depends(get_user_id)
):
    """获取指定版本快照（用于加载历史版本到画布）"""
    service = get_workflow_service()
    version = service.get_mindmap_version(version_id, user_id)
    if not version:
        raise HTTPException(status_code=404, detail="未找到该版本")
    return {"success": True, "data": {"version": version}}


@router.get("/mindmap")
async def get_mindmap(
    analysis_id: str,
    user_id: str = Depends(get_user_id)
):
    """获取思维导图"""
    service = get_workflow_service()
    mind_map = service.get_mindmap(analysis_id, user_id)
    if not mind_map:
        raise HTTPException(status_code=404, detail="未找到思维导图")
    return {"success": True, "data": {"mind_map": mind_map}}


@router.post("/testcases/generate")
async def generate_testcases(
    input_data: MindMapSaveInput,
    user_id: str = Depends(get_user_id)
):
    """基于思维导图生成测试用例（数量由 Agent 判断）"""
    service = get_workflow_service()
    try:
        cases = service.generate_testcases(input_data.analysis_id, user_id)
        return {"success": True, "message": f"已生成 {len(cases)} 条测试用例", "data": {"test_cases": cases}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.get("/testcases")
async def list_testcases(
    analysis_id: str,
    user_id: str = Depends(get_user_id)
):
    """查询测试用例列表"""
    service = get_workflow_service()
    cases = service.list_testcases(analysis_id, user_id)
    return {"success": True, "total": len(cases), "data": {"test_cases": cases}}


@router.post("/testcases")
async def create_testcase(
    input_data: TestCaseInput,
    analysis_id: str,
    user_id: str = Depends(get_user_id)
):
    """新增测试用例"""
    service = get_workflow_service()
    try:
        case = service.create_testcase(analysis_id, user_id, input_data.model_dump())
        return {"success": True, "message": "测试用例已新增", "data": case}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"新增失败: {str(e)}")


@router.put("/testcases/{case_id}")
async def update_testcase(
    case_id: int,
    input_data: TestCaseUpdateInput,
    user_id: str = Depends(get_user_id)
):
    """编辑测试用例"""
    service = get_workflow_service()
    data = {k: v for k, v in input_data.model_dump().items() if v is not None}
    case = service.update_testcase(case_id, user_id, data)
    if not case:
        raise HTTPException(status_code=404, detail="未找到测试用例")
    return {"success": True, "message": "测试用例已更新", "data": case}


@router.delete("/testcases/{case_id}")
async def delete_testcase(
    case_id: int,
    user_id: str = Depends(get_user_id)
):
    """删除测试用例"""
    service = get_workflow_service()
    ok = service.delete_testcase(case_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="未找到测试用例")
    return {"success": True, "message": "测试用例已删除"}