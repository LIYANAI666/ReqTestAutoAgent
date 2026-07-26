"""
综合测试用例生成API接口
提供多种测试类型的生成能力
"""
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel, ConfigDict, Field

from orchestrator.main_orchestrator import get_orchestrator
from agents.requirement import RequirementParserAgent
from core.models.base import TestCaseType
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/testcases", tags=["测试用例生成"])


# ==================== 请求/响应模型 ====================

class TestCaseGenerationRequest(BaseModel):
    """测试用例生成请求"""
    requirement_text: str = Field(..., description="需求文本描述")
    test_types: Optional[List[str]] = Field(None, description="测试类型列表")
    project_id: Optional[str] = Field(None, description="项目ID")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "requirement_text": "用户登录功能：用户输入用户名和密码，系统验证后登录成功，失败则提示错误信息",
                "test_types": ["集成测试", "系统测试", "回归测试", "性能测试", "安全测试"],
                "project_id": "PRJ-001"
            }
        }
    )


class TestCaseGenerationResponse(BaseModel):
    """测试用例生成响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="消息")
    total_cases: int = Field(..., description="生成的用例总数")
    generated_types: List[str] = Field(..., description="生成的测试类型")
    results: Optional[dict] = Field(None, description="各类型测试用例详情")
    exploratory_guidance: Optional[dict] = Field(None, description="探索性测试指导")


class AvailableTestTypesResponse(BaseModel):
    """可用测试类型响应"""
    types: List[dict] = Field(..., description="可用测试类型列表")


# ==================== API接口 ====================

@router.post("/generate", response_model=TestCaseGenerationResponse, summary="生成综合测试用例")
async def generate_test_cases(request: TestCaseGenerationRequest):
    """
    根据需求文本生成多种类型的测试用例
    
    支持的测试类型：
    - 集成测试：验证模块间交互
    - 系统测试：验证端到端业务流程
    - 回归测试：验证变更不影响现有功能
    - 性能测试：验证系统性能指标
    - 安全测试：验证系统安全性
    - 兼容性测试：验证多环境兼容性
    - 冒烟测试：快速验证核心功能
    - 可用性测试：验证用户体验
    - 探索性测试：生成测试指导
    """
    try:
        logger.info(f"开始生成测试用例，测试类型: {request.test_types}")
        
        # 1. 解析需求
        parser_agent = RequirementParserAgent()
        parse_result = parser_agent.run({"text": request.requirement_text})
        
        if not parse_result.is_success():
            raise HTTPException(status_code=400, detail=f"需求解析失败: {parse_result.error}")
        
        requirement = parse_result.data["requirement"]
        logger.info(f"需求解析完成: {requirement.req_id}")
        
        # 2. 生成测试用例
        orchestrator = get_orchestrator()
        result = orchestrator.execute_comprehensive_generation(
            requirement=requirement,
            test_types=request.test_types
        )
        
        if result.get("success"):
            return TestCaseGenerationResponse(
                success=True,
                message="测试用例生成成功",
                total_cases=result["metrics"]["total_cases"],
                generated_types=result["metrics"]["types"],
                results=result["results"],
                exploratory_guidance=result.get("exploratory_guidance")
            )
        else:
            raise HTTPException(status_code=500, detail="测试用例生成失败")
    
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"生成测试用例异常: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"生成测试用例异常: {str(e)}")


@router.get("/types", response_model=AvailableTestTypesResponse, summary="获取可用测试类型")
async def get_available_test_types():
    """
    获取所有可用的测试类型及其描述
    """
    type_descriptions = {
        TestCaseType.INTEGRATION: "验证模块间交互，检测接口调用和数据流转",
        TestCaseType.SYSTEM: "验证端到端业务流程，确保完整业务场景正确执行",
        TestCaseType.REGRESSION: "验证代码变更不影响现有功能，标记受影响的用例",
        TestCaseType.PERFORMANCE: "验证系统性能指标，包括响应时间、吞吐量、并发能力",
        TestCaseType.SECURITY: "验证系统安全性，检测SQL注入、XSS攻击等安全漏洞",
        TestCaseType.COMPATIBILITY: "验证多浏览器、多设备、多环境下的兼容性",
        TestCaseType.SMOKE: "快速验证核心功能，确保系统基本功能正常",
        TestCaseType.USABILITY: "验证用户体验，评估界面友好性和操作便捷性",
        TestCaseType.EXPLORATORY: "生成探索性测试指导，辅助测试人员发现潜在问题",
        TestCaseType.UI: "验证用户界面功能，生成Playwright测试代码",
        TestCaseType.API: "验证接口功能，生成API测试用例",
        TestCaseType.UNIT: "验证单元功能，生成单元测试用例",
        TestCaseType.E2E: "端到端测试，验证完整用户流程"
    }
    
    types = [
        {"type": tc_type.value, "description": type_descriptions.get(tc_type, "")}
        for tc_type in TestCaseType
    ]
    
    return AvailableTestTypesResponse(types=types)


@router.post("/generate/integration", summary="生成集成测试用例")
async def generate_integration_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成集成测试用例
    """
    return await _generate_specific_type(requirement_text, ["集成测试"])


@router.post("/generate/system", summary="生成系统测试用例")
async def generate_system_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成系统测试用例
    """
    return await _generate_specific_type(requirement_text, ["系统测试"])


@router.post("/generate/regression", summary="生成回归测试用例")
async def generate_regression_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成回归测试用例
    """
    return await _generate_specific_type(requirement_text, ["回归测试"])


@router.post("/generate/performance", summary="生成性能测试用例")
async def generate_performance_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成性能测试用例
    """
    return await _generate_specific_type(requirement_text, ["性能测试"])


@router.post("/generate/security", summary="生成安全测试用例")
async def generate_security_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成安全测试用例
    """
    return await _generate_specific_type(requirement_text, ["安全测试"])


@router.post("/generate/compatibility", summary="生成兼容性测试用例")
async def generate_compatibility_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成兼容性测试用例
    """
    return await _generate_specific_type(requirement_text, ["兼容性测试"])


@router.post("/generate/smoke", summary="生成冒烟测试用例")
async def generate_smoke_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成冒烟测试用例
    """
    return await _generate_specific_type(requirement_text, ["冒烟测试"])


@router.post("/generate/usability", summary="生成可用性测试用例")
async def generate_usability_tests(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成可用性测试用例
    """
    return await _generate_specific_type(requirement_text, ["可用性测试"])


@router.post("/generate/exploratory", summary="生成探索性测试指导")
async def generate_exploratory_guidance(requirement_text: str = Body(..., embed=True)):
    """
    根据需求文本生成探索性测试指导
    """
    return await _generate_specific_type(requirement_text, ["探索性测试"])


# ==================== 辅助函数 ====================

async def _generate_specific_type(requirement_text: str, test_types: List[str]):
    """生成指定类型的测试用例"""
    try:
        # 解析需求
        parser_agent = RequirementParserAgent()
        parse_result = parser_agent.run({"text": requirement_text})
        
        if not parse_result.is_success():
            raise HTTPException(status_code=400, detail=f"需求解析失败: {parse_result.error}")
        
        requirement = parse_result.data["requirement"]
        
        # 生成测试用例
        orchestrator = get_orchestrator()
        result = orchestrator.execute_comprehensive_generation(
            requirement=requirement,
            test_types=test_types
        )
        
        if result.get("success"):
            return TestCaseGenerationResponse(
                success=True,
                message=f"{test_types[0]}生成成功",
                total_cases=result["metrics"]["total_cases"],
                generated_types=result["metrics"]["types"],
                results=result["results"],
                exploratory_guidance=result.get("exploratory_guidance")
            )
        else:
            raise HTTPException(status_code=500, detail=f"{test_types[0]}生成失败")
    
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"生成{test_types[0]}异常: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"生成{test_types[0]}异常: {str(e)}")
