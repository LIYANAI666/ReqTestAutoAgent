"""
测试验证API路由
提供3轮测试验证的执行、结果查询和报告生成接口
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from api.dependencies import get_current_user_id
from data.database import get_session
from services.verification_service import VerificationService
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/verification", tags=["测试验证"])


@router.post("/run/{round_num}", summary="执行指定轮次测试")
async def run_verification_round(
    round_num: int,
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """
    执行测试验证

    - round_num=1: 基础功能验证（登录、存储、缓存、字段约束）
    - round_num=2: 草稿与保存机制验证（草稿保存/丢弃/提交，未保存不影响回显）
    - round_num=3: 稳定性与边界验证（回显、版本管理、多次编辑一致性）
    """
    if round_num not in [1, 2, 3]:
        raise HTTPException(status_code=400, detail="轮次必须为1、2或3")

    service = VerificationService(session)
    if round_num == 1:
        results = service.run_round1(user_id)
    elif round_num == 2:
        results = service.run_round2(user_id)
    else:
        results = service.run_round3(user_id)

    passed = sum(1 for r in results if r["status"] == "pass")
    failed = sum(1 for r in results if r["status"] == "fail")

    return JSONResponse(content={
        "success": True,
        "message": f"第{round_num}轮测试完成",
        "data": {
            "round": round_num,
            "total": len(results),
            "passed": passed,
            "failed": failed,
            "results": results
        }
    })


@router.post("/run/all", summary="执行全部3轮测试")
async def run_all_verification(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """依次执行全部3轮测试验证"""
    service = VerificationService(session)
    all_results = []

    for round_num in [1, 2, 3]:
        if round_num == 1:
            results = service.run_round1(user_id)
        elif round_num == 2:
            results = service.run_round2(user_id)
        else:
            results = service.run_round3(user_id)
        all_results.extend(results)

    passed = sum(1 for r in all_results if r["status"] == "pass")
    failed = sum(1 for r in all_results if r["status"] == "fail")

    return JSONResponse(content={
        "success": True,
        "message": "全部3轮测试完成",
        "data": {
            "total": len(all_results),
            "passed": passed,
            "failed": failed,
            "pass_rate": f"{(passed / len(all_results) * 100):.1f}%" if all_results else "0%",
            "results": all_results
        }
    })


@router.get("/results", summary="获取测试结果")
async def get_verification_results(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """获取所有测试验证结果和统计"""
    service = VerificationService(session)
    data = service.get_all_results(user_id)
    return JSONResponse(content={
        "success": True,
        "data": data
    })


@router.get("/report", summary="生成测试报告")
async def generate_verification_report(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """生成Markdown格式的测试报告"""
    service = VerificationService(session)
    report = service.generate_test_report(user_id)
    filepath = service.save_report_to_file(report)

    return JSONResponse(content={
        "success": True,
        "message": "测试报告已生成",
        "data": {
            "report": report,
            "filepath": filepath
        }
    })


@router.post("/accounts", summary="创建测试账号")
async def create_test_accounts(
    user_id: str = Depends(get_current_user_id),
    session: Session = Depends(get_session)
):
    """
    创建符合字段约束的测试账号

    在完成3轮功能纠察后调用，创建用于验证的测试账号。
    账号信息包括用户名、密码、邮箱、手机号等必要属性。
    """
    service = VerificationService(session)
    accounts = service.create_test_accounts()

    created = sum(1 for a in accounts if a["status"] == "created")
    existed = sum(1 for a in accounts if a["status"] == "already_exists")

    return JSONResponse(content={
        "success": True,
        "message": f"测试账号处理完成: 新建{created}个, 已存在{existed}个",
        "data": {
            "accounts": accounts,
            "summary": {
                "total": len(accounts),
                "created": created,
                "already_exists": existed
            }
        }
    })


__all__ = ["router"]