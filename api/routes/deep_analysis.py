"""
深度需求分析 API 路由

提供三次迭代工作流的 RESTful API 端点：
- PDF上传与解析
- 深度需求分析
- 思维导图生成与编辑
- 测试用例生成
- 迭代反馈与优化
"""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from pydantic import BaseModel, Field

from services.iteration_service import IterationManager
from core.models.deep_analysis import IterationFeedback, WorkflowResponse
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/deep-analysis", tags=["深度需求分析"])

# 全局迭代管理器实例（应用启动时初始化）
_iteration_manager: Optional[IterationManager] = None


def get_iteration_manager() -> IterationManager:
    """获取迭代管理器单例"""
    global _iteration_manager
    if _iteration_manager is None:
        _iteration_manager = IterationManager()
    return _iteration_manager


# ==================== 请求/响应模型 ====================

class RequirementTextInput(BaseModel):
    """需求文本输入"""
    text: str = Field(..., description="需求文档文本内容", min_length=1)
    source_name: Optional[str] = Field(default=None, description="文档名称")


class MindMapEditInput(BaseModel):
    """思维导图编辑输入"""
    analysis_id: str = Field(..., description="分析ID")
    edited_nodes: List[Dict[str, Any]] = Field(..., description="编辑后的节点列表")


class FeedbackInput(BaseModel):
    """迭代反馈输入"""
    analysis_id: str = Field(..., description="分析ID")
    feedback: str = Field(..., description="反馈内容")
    rating: int = Field(default=3, ge=1, le=5, description="满意度评分")
    specific_issues: List[str] = Field(default_factory=list, description="具体问题")
    desired_improvements: List[str] = Field(default_factory=list, description="期望改进")


class RegenerateInput(BaseModel):
    """重新生成测试用例输入"""
    analysis_id: str = Field(..., description="分析ID")
    selected_methods: Optional[List[str]] = Field(
        default=None,
        description="选中的测试方法，如['equivalence_class', 'boundary_value', 'cause_effect']"
    )


# ==================== API 端点 ====================

@router.post("/upload-pdf", response_model=WorkflowResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    manager: IterationManager = Depends(get_iteration_manager)
):
    """
    上传PDF需求文档并启动工作流

    1. 接收PDF文件
    2. 解析PDF内容
    3. 启动第一次迭代分析
    """
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="仅支持PDF文件格式")

    try:
        # 读取PDF文件内容
        content = await file.read()

        # 保存临时文件用于解析
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            # 解析PDF
            from utils.document_parser.pdf_parser import PDFParser
            parser = PDFParser()
            parse_result = parser.parse(tmp_path)

            if not parse_result.get("success"):
                raise HTTPException(
                    status_code=400,
                    detail=f"PDF解析失败: {parse_result.get('error')}"
                )

            requirement_text = parse_result.get("content", "")
            if not requirement_text.strip():
                raise HTTPException(status_code=400, detail="PDF内容为空，无法分析")

            # 启动工作流
            result = manager.start_workflow(
                requirement_text=requirement_text,
                source_file=file.filename
            )

            return result

        finally:
            # 清理临时文件
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"PDF上传处理失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")


@router.post("/analyze-text", response_model=WorkflowResponse)
async def analyze_text(
    input_data: RequirementTextInput,
    manager: IterationManager = Depends(get_iteration_manager)
):
    """
    直接输入需求文本进行分析

    接收文本形式的需求描述，启动第一次迭代分析。
    """
    try:
        result = manager.start_workflow(
            requirement_text=input_data.text,
            source_file=input_data.source_name
        )
        return result
    except Exception as e:
        logger.error(f"文本分析失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@router.get("/status/{analysis_id}", response_model=WorkflowResponse)
async def get_status(
    analysis_id: str,
    manager: IterationManager = Depends(get_iteration_manager)
):
    """
    获取工作流状态

    查询指定分析ID的当前迭代进度和状态。
    """
    try:
        result = manager.get_iteration_status(analysis_id)
        return result
    except Exception as e:
        logger.error(f"获取状态失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取状态失败: {str(e)}")


@router.put("/mindmap/edit", response_model=WorkflowResponse)
async def edit_mindmap(
    edit_input: MindMapEditInput,
    manager: IterationManager = Depends(get_iteration_manager)
):
    """
    编辑思维导图

    保存用户对思维导图的结构调整、内容增删和优化修改。
    支持的操作：
    - 修改节点标签、描述、优先级
    - 新增/删除节点
    - 调整节点层级关系
    """
    try:
        result = manager.save_mindmap_edits(
            analysis_id=edit_input.analysis_id,
            edited_nodes=edit_input.edited_nodes
        )
        return result
    except Exception as e:
        logger.error(f"编辑思维导图失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"编辑失败: {str(e)}")


@router.post("/testcases/regenerate", response_model=WorkflowResponse)
async def regenerate_testcases(
    regenerate_input: RegenerateInput,
    manager: IterationManager = Depends(get_iteration_manager)
):
    """
    基于已确认的思维导图重新生成测试用例

    应用等价类划分、边界值分析、因果图法等测试方法，
    系统化地编写测试用例。
    """
    try:
        result = manager.regenerate_testcases(
            analysis_id=regenerate_input.analysis_id,
            selected_methods=regenerate_input.selected_methods
        )
        return result
    except Exception as e:
        logger.error(f"重新生成测试用例失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.post("/iterate", response_model=WorkflowResponse)
async def submit_iteration_feedback(
    feedback_input: FeedbackInput,
    manager: IterationManager = Depends(get_iteration_manager)
):
    """
    提交迭代反馈，触发下一轮优化

    用户提交反馈后，系统将基于反馈进行优化：
    - 补充遗漏的需求点
    - 改进思维导图结构
    - 提升测试用例质量
    """
    try:
        feedback = IterationFeedback(
            iteration_id=f"FB-{feedback_input.analysis_id}",
            feedback=feedback_input.feedback,
            rating=feedback_input.rating,
            specific_issues=feedback_input.specific_issues,
            desired_improvements=feedback_input.desired_improvements
        )

        result = manager.submit_feedback(
            analysis_id=feedback_input.analysis_id,
            feedback=feedback
        )
        return result
    except Exception as e:
        logger.error(f"提交迭代反馈失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"提交失败: {str(e)}")


@router.get("/test-methods", response_model=Dict[str, Any])
async def get_test_methods():
    """
    获取可用的测试方法列表及说明

    返回所有支持的测试方法及其描述、适用场景和示例。
    """
    from services.test_method_engine import TestMethodEngine
    from core.models.deep_analysis import TestMethod

    engine = TestMethodEngine()
    methods = {}

    for method in TestMethod:
        methods[method.value] = engine.get_method_description(method)

    return {
        "success": True,
        "total": len(methods),
        "methods": methods
    }