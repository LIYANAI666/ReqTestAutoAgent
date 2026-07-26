"""
UI测试API路由
提供UI测试用例生成相关的API接口
"""
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from agents.ui import UITestGeneratorAgent
from core.models.ui_test import (
    UITestCase,
    UITestSuite,
    BrowserType,
)


router = APIRouter(prefix="/ui-tests", tags=["UI测试"])


# ==================== 请求模型 ====================

class UITestGenerationRequest(BaseModel):
    """UI测试用例生成请求"""
    requirement_id: str = Field(..., description="需求ID")
    ui_description: Optional[str] = Field(None, description="UI描述")
    test_data: Optional[Dict[str, Any]] = Field(None, description="测试数据")
    browsers: Optional[List[str]] = Field(
        default=["chrome"],
        description="浏览器列表"
    )
    base_url: str = Field(
        default="http://localhost:3000",
        description="测试基础URL"
    )
    generate_code: bool = Field(
        default=True,
        description="是否生成Playwright代码"
    )


class UITestSuiteGenerationRequest(BaseModel):
    """UI测试套件生成请求"""
    requirement_id: str = Field(..., description="需求ID")
    ui_description: str = Field(..., description="UI描述")
    test_data: Optional[Dict[str, Any]] = Field(None, description="测试数据")
    browsers: List[str] = Field(
        default=["chrome"],
        description="浏览器列表"
    )
    base_url: str = Field(
        default="http://localhost:3000",
        description="测试基础URL"
    )


# ==================== 响应模型 ====================

class UITestCaseResponse(BaseModel):
    """UI测试用例响应"""
    test_id: str
    title: str
    description: Optional[str]
    page: str
    priority: str
    steps_count: int
    tags: List[str]


class UITestGenerationResponse(BaseModel):
    """UI测试用例生成响应"""
    success: bool
    message: str
    data: Dict[str, Any]


# ==================== 全局实例 ====================

_ui_test_agent: Optional[UITestGeneratorAgent] = None


def get_ui_test_agent() -> UITestGeneratorAgent:
    """获取UI测试Agent实例"""
    global _ui_test_agent
    if _ui_test_agent is None:
        _ui_test_agent = UITestGeneratorAgent()
    return _ui_test_agent


# ==================== API接口 ====================

@router.post("/generate", response_model=UITestGenerationResponse)
async def generate_ui_test_cases(request: UITestGenerationRequest):
    """
    生成UI测试用例
    
    从需求生成UI测试用例和Playwright测试代码
    """
    try:
        # 获取Agent
        agent = get_ui_test_agent()
        
        # 获取需求
        from services.requirement_service import get_requirement_service
        req_service = get_requirement_service()
        requirement = req_service.get_requirement_by_id(request.requirement_id)
        
        if not requirement:
            raise HTTPException(status_code=404, detail="需求不存在")
        
        # 转换浏览器类型
        browsers = [BrowserType(b) for b in request.browsers] if request.browsers else [BrowserType.CHROME]
        
        # 生成测试用例
        result = agent.execute(
            requirement=requirement,
            ui_description=request.ui_description,
            test_data=request.test_data,
            browsers=browsers,
            base_url=request.base_url,
            generate_code=request.generate_code
        )
        
        # 转换为响应格式
        test_cases_data = [
            {
                "test_id": tc.test_id,
                "title": tc.title,
                "description": tc.description,
                "page": tc.page,
                "priority": tc.priority,
                "steps_count": len(tc.steps),
                "tags": tc.tags,
            }
            for tc in result["test_cases"]
        ]
        
        return UITestGenerationResponse(
            success=True,
            message="UI测试用例生成成功",
            data={
                "test_cases": test_cases_data,
                "test_suite_id": result["test_suite"].suite_id,
                "metrics": result["metrics"],
                "playwright_code_files": list(result["playwright_code"].keys()) if result["playwright_code"] else [],
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        return UITestGenerationResponse(
            success=False,
            message=f"生成失败: {str(e)}",
            data={}
        )


@router.post("/generate/suite")
async def generate_ui_test_suite(request: UITestSuiteGenerationRequest):
    """
    生成完整UI测试套件
    
    生成包含多个测试用例的完整测试套件
    """
    try:
        agent = get_ui_test_agent()
        
        # 获取需求
        from services.requirement_service import get_requirement_service
        req_service = get_requirement_service()
        requirement = req_service.get_requirement_by_id(request.requirement_id)
        
        if not requirement:
            raise HTTPException(status_code=404, detail="需求不存在")
        
        # 转换浏览器类型
        browsers = [BrowserType(b) for b in request.browsers]
        
        # 生成测试用例
        test_cases = agent.generate_ui_test_cases(
            requirement=requirement,
            ui_description=request.ui_description,
            test_data=request.test_data
        )
        
        # 生成测试套件
        test_suite = agent.generate_test_suite(
            requirement=requirement,
            test_cases=test_cases,
            browsers=browsers,
            base_url=request.base_url
        )
        
        # 生成Playwright代码
        playwright_code = agent.generate_playwright_code(test_suite)
        
        return {
            "success": True,
            "message": "UI测试套件生成成功",
            "data": {
                "suite_id": test_suite.suite_id,
                "suite_name": test_suite.name,
                "test_cases_count": len(test_suite.test_cases),
                "browsers": [b.value for b in test_suite.browsers],
                "playwright_code": playwright_code,
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cases/{test_id}")
async def get_ui_test_case(test_id: str):
    """
    获取UI测试用例详情
    """
    try:
        from services.testcase_service import get_testcase_service
        service = get_testcase_service()
        
        # 获取UI测试用例
        test_case = service.get_ui_test_case(test_id)
        
        if not test_case:
            raise HTTPException(status_code=404, detail="测试用例不存在")
        
        return {
            "success": True,
            "data": test_case
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/suite/{suite_id}")
async def get_ui_test_suite(suite_id: str):
    """
    获取UI测试套件详情
    """
    try:
        from services.testcase_service import get_testcase_service
        service = get_testcase_service()
        
        # 获取UI测试套件
        test_suite = service.get_ui_test_suite(suite_id)
        
        if not test_suite:
            raise HTTPException(status_code=404, detail="测试套件不存在")
        
        return {
            "success": True,
            "data": test_suite
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/code/generate")
async def generate_playwright_code(
    test_cases: List[UITestCase],
    browsers: List[str] = Query(default=["chrome"]),
    base_url: str = Query(default="http://localhost:3000")
):
    """
    生成Playwright测试代码
    
    根据测试用例列表生成Playwright测试代码
    """
    try:
        agent = get_ui_test_agent()
        
        # 转换为测试套件
        test_suite = UITestSuite(
            suite_id="temp-suite",
            name="Temporary Suite",
            project_id="temp",
            test_cases=test_cases,
            browsers=[BrowserType(b) for b in browsers],
            base_url=base_url
        )
        
        # 生成代码
        playwright_code = agent.generate_playwright_code(test_suite)
        
        return {
            "success": True,
            "message": "Playwright代码生成成功",
            "data": {
                "files": playwright_code,
                "files_count": len(playwright_code)
            }
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/export")
async def export_ui_test_suite(
    suite_id: str = Query(...),
    format: str = Query(default="playwright", pattern="^(playwright|pytest)$")
):
    """
    导出UI测试套件
    
    导出指定格式的测试套件代码
    """
    try:
        from services.testcase_service import get_testcase_service
        service = get_testcase_service()
        
        # 获取测试套件
        test_suite = service.get_ui_test_suite(suite_id)
        
        if not test_suite:
            raise HTTPException(status_code=404, detail="测试套件不存在")
        
        # 生成代码
        agent = get_ui_test_agent()
        playwright_code = agent.generate_playwright_code(test_suite)
        
        return {
            "success": True,
            "message": "导出成功",
            "data": {
                "suite_id": suite_id,
                "format": format,
                "files": playwright_code
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
