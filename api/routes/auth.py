"""
认证API路由
提供用户登录、登出等认证相关接口
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse, StreamingResponse
from typing import Optional
from pydantic import BaseModel

from api.deps import get_db
from api.models import (
    LoginRequest, 
    LoginByPhoneRequest,
    LoginByEmailRequest,
    SendSmsCodeRequest,
    SendEmailCodeRequest,
    RegisterRequest,
    RegisterByEmailRequest,
    RegisterResponse
)
from services.auth_service import AuthService
from config.settings import settings
from services.sms_service import SmsService
from services.registration_service import RegistrationService
from services.user_draft_service import UserDraftService
from utils.captcha import CaptchaGenerator

router = APIRouter(prefix="/auth", tags=["认证"])
security = HTTPBearer()


@router.post("/login", summary="用户登录（用户名+密码）")
async def login(
    request: LoginRequest,
    db=Depends(get_db)
):
    """
    用户登录接口（用户名+密码）
    
    Args:
        request: 登录请求体，包含用户名和密码
    
    Returns:
        登录结果，包含用户信息和token
    """
    auth_service = AuthService(db)
    result = auth_service.login(request.username, request.password)
    
    if not result["success"]:
        # 返回统一格式的错误响应，包含need_register标识
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={
                "success": False,
                "message": result["message"],
                "data": None,
                "need_register": result.get("need_register", False)
            }
        )
    
    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": result["data"]
    })


@router.post("/login/phone", summary="用户登录（手机号+验证码）")
async def login_by_phone(
    request: LoginByPhoneRequest,
    db=Depends(get_db)
):
    """
    用户登录接口（手机号+验证码）
    
    Args:
        request: 登录请求体，包含手机号和验证码
    
    Returns:
        登录结果，包含用户信息和token
    """
    auth_service = AuthService(db)
    result = auth_service.login_by_phone(request.phone, request.code)
    
    if not result["success"]:
        # 返回统一格式的错误响应，包含need_register标识
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={
                "success": False,
                "message": result["message"],
                "data": None,
                "need_register": result.get("need_register", False)
            }
        )
    
    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": result["data"]
    })


@router.post("/login/email", summary="用户登录（邮箱+密码）")
async def login_by_email(
    request: LoginByEmailRequest,
    db=Depends(get_db)
):
    """
    用户登录接口（邮箱+密码）
    
    Args:
        request: 登录请求体，包含邮箱、密码和可选验证码
    
    Returns:
        登录结果，包含用户信息和token
    """
    auth_service = AuthService(db)
    result = auth_service.login_by_email(request.email, request.password, request.code)
    
    if not result["success"]:
        # 返回统一格式的错误响应，包含need_register标识
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={
                "success": False,
                "message": result["message"],
                "data": None,
                "need_register": result.get("need_register", False)
            }
        )
    
    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": result["data"]
    })


@router.get("/captcha/image", summary="获取图形验证码")
async def get_captcha_image():
    """
    获取图形验证码图片接口
    
    Returns:
        验证码图片（PNG格式）
    """
    try:
        image_buffer, key = CaptchaGenerator.generate()
        # 将key放在响应头中返回
        return StreamingResponse(
            image_buffer,
            media_type="image/png",
            headers={"X-Captcha-Key": key}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成验证码失败: {str(e)}"
        )


@router.post("/send-sms-code", summary="发送短信验证码")
async def send_sms_code(
    request: SendSmsCodeRequest
):
    """
    发送短信验证码接口
    
    Args:
        request: 请求体，包含手机号和可选的图形验证码
    
    Returns:
        发送结果
    """
    result = SmsService.send_code(request.phone, request.captcha)
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["message"]
        )
    
    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": result["data"]
    })


@router.post("/send-email-code", summary="发送邮箱验证码")
async def send_email_code(
    request: SendEmailCodeRequest
):
    """
    发送邮箱验证码接口
    
    Args:
        request: 请求体，包含邮箱地址
    
    Returns:
        发送结果
    """
    result = SmsService.send_email_code(request.email)
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["message"]
        )
    
    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": result["data"]
    })


@router.post("/guest", summary="访客登录（登录页跳过登录）")
async def guest_login(
    request: Request,
    db=Depends(get_db)
):
    """
    访客登录：无需账号，直接以共享访客身份进入。

    本服务业务接口强制校验 token，纯前端访客会全量 401，因此这里签发真实 token。
    开关 ``GUEST_LOGIN_ENABLED=false`` 时返回 403。
    """
    if not getattr(settings, "GUEST_LOGIN_ENABLED", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="访客登录已关闭"
        )

    client_ip = request.client.host if request.client else ""
    user_agent = request.headers.get("user-agent", "")

    result = AuthService(db).login_as_guest(client_ip, user_agent)
    if not result["success"]:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "success": False,
                "message": result["message"],
                "data": None
            }
        )

    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": result["data"]
    })


@router.post("/logout", summary="用户登出")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """
    用户登出接口
    
    Args:
        credentials: 认证凭证（Bearer token）
    
    Returns:
        登出结果
    """
    token = credentials.credentials
    auth_service = AuthService(db)
    
    # 验证token获取用户信息
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的token"
        )
    
    # 执行登出操作
    auth_service.logout(user["user_id"], token)
    
    return JSONResponse(content={
        "success": True,
        "message": "登出成功",
        "data": None
    })


@router.get("/me", summary="获取当前用户信息")
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """
    获取当前登录用户信息
    
    Args:
        credentials: 认证凭证（Bearer token）
    
    Returns:
        当前用户信息
    """
    token = credentials.credentials
    auth_service = AuthService(db)
    
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的token"
        )
    
    return JSONResponse(content={
        "success": True,
        "message": "获取成功",
        "data": user
    })


class UpdateProfileRequest(BaseModel):
    """更新用户信息请求"""
    username: Optional[str] = None
    nickname: Optional[str] = None
    real_name: Optional[str] = None
    department: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    """修改密码请求"""
    old_password: str
    new_password: str


@router.put("/me", summary="更新当前用户个人信息")
async def update_current_user(
    request: UpdateProfileRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """更新当前登录用户的个人信息"""
    token = credentials.credentials
    auth_service = AuthService(db)
    
    update_data = request.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="至少需要提供一个更新字段")
    
    result = auth_service.update_user(token, update_data)
    if not result:
        raise HTTPException(status_code=401, detail="无效的token")
    
    return JSONResponse(content={
        "success": True,
        "message": "个人信息更新成功",
        "data": result
    })


@router.put("/me/password", summary="修改当前用户密码")
async def change_password(
    request: ChangePasswordRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """修改当前登录用户的登录密码"""
    token = credentials.credentials
    auth_service = AuthService(db)
    
    result = auth_service.change_password(token, request.old_password, request.new_password)
    if result is None:
        raise HTTPException(status_code=400, detail="Token无效或用户不存在")
    if not result.get("success", True):
        raise HTTPException(status_code=400, detail=result.get("message", "密码修改失败"))
    
    return JSONResponse(content={
        "success": True,
        "message": result["message"],
        "data": None
    })


class UserDraftRequest(BaseModel):
    """用户草稿数据请求"""
    nickname: Optional[str] = None
    real_name: Optional[str] = None
    department: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None


@router.put("/me/draft", summary="保存用户信息草稿（不持久化）")
async def save_user_draft(
    request: UserDraftRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """
    保存用户信息草稿，仅存储在草稿表，不写入UserEntity。
    草稿在用户点击"保存"按钮前不会影响实际用户数据。
    """
    token = credentials.credentials
    auth_service = AuthService(db)
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="无效的token")

    draft_service = UserDraftService(db)
    draft_data = request.model_dump(exclude_none=True)
    result = draft_service.save_draft(user["user_id"], draft_data)

    return JSONResponse(content={
        "success": True,
        "message": "草稿已保存",
        "data": result
    })


@router.get("/me/draft", summary="获取当前用户草稿")
async def get_user_draft(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """获取当前用户的草稿数据（如果有）"""
    token = credentials.credentials
    auth_service = AuthService(db)
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="无效的token")

    draft_service = UserDraftService(db)
    draft = draft_service.get_draft(user["user_id"])

    return JSONResponse(content={
        "success": True,
        "message": "获取成功",
        "data": {
            "draft": draft,
            "has_draft": draft is not None
        }
    })


@router.post("/me/draft/save", summary="确认保存草稿到用户信息")
async def commit_user_draft(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """
    确认保存：将草稿数据写入UserEntity并同步Redis缓存。
    此操作后，草稿被清除，用户信息被持久化更新。
    """
    token = credentials.credentials
    auth_service = AuthService(db)
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="无效的token")

    draft_service = UserDraftService(db)
    try:
        result = draft_service.commit_draft(user["user_id"], token)
        return JSONResponse(content={
            "success": True,
            "message": "个人信息已保存",
            "data": result
        })
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/me/draft", summary="丢弃用户信息草稿")
async def discard_user_draft(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db)
):
    """
    丢弃草稿：删除草稿表记录，不修改UserEntity。
    下次登录时将回显原始用户信息。
    """
    token = credentials.credentials
    auth_service = AuthService(db)
    user = auth_service.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="无效的token")

    draft_service = UserDraftService(db)
    draft_service.discard_draft(user["user_id"])

    return JSONResponse(content={
        "success": True,
        "message": "草稿已丢弃",
        "data": None
    })


@router.post("/register", summary="用户注册", response_model=RegisterResponse)
async def register(
    request: RegisterRequest,
    db=Depends(get_db)
):
    """
    用户注册接口（手机号+短信验证码方式）
    
    注册流程：
    1. 输入手机号获取短信验证码
    2. 设置登录账号（用户名或邮箱）
    3. 设置密码并完成注册
    
    用户名规则：
    - 长度：3-20 位
    - 必须以字母开头
    - 允许：大小写字母、数字、下划线
    - 禁止：特殊符号、敏感词
    
    邮箱规则：
    - 标准邮箱格式 xxx@xx.xx
    - 字符总长≤64位
    
    密码规则：
    - 长度：8-20 位
    - 必须包含大小写字母和数字
    - 不能是常见弱密码
    - 不能包含用户名/邮箱
    
    Args:
        request: 注册请求体，包含手机号、短信验证码、密码和可选的用户名/邮箱、昵称等
    
    Returns:
        注册结果
    """
    # 使用注册服务创建用户（包含完整的验证逻辑）
    user, error_msg = RegistrationService.create_user(
        db=db,
        phone=request.phone,
        sms_code=request.sms_code,
        password=request.password,
        username=request.username,
        email=request.email,
        nickname=request.nickname,
        real_name=request.real_name,
        department=request.department
    )
    
    if not user:
        # 检查是否是"已注册"错误
        is_exists_error = isinstance(error_msg, tuple) and error_msg[1] == "exists"
        if is_exists_error:
            return JSONResponse(content={
                "success": False,
                "message": error_msg[0],
                "data": None,
                "need_login": True
            })
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg
            )
    
    return RegisterResponse(
        success=True,
        message="注册成功",
        data=user.to_dict()
    )


@router.post("/register/email", summary="邮箱注册（无需短信验证码）", response_model=RegisterResponse)
async def register_by_email(
    request: RegisterByEmailRequest,
    db=Depends(get_db)
):
    """
    邮箱注册接口（邮箱+密码，无需短信验证码）
    
    简化注册流程，降低用户注册门槛：
    - 只需提供邮箱和密码即可完成注册
    - 用户名可选，不提供则自动使用邮箱前缀
    - 支持设置昵称和真实姓名
    
    密码规则：
    - 长度：8-20 位
    - 必须包含大小写字母和数字
    - 不能是常见弱密码
    
    Args:
        request: 注册请求体，包含邮箱、密码和可选信息
    
    Returns:
        注册结果
    """
    # 使用注册服务创建用户
    user, error_msg = RegistrationService.create_user_by_email(
        db=db,
        email=request.email,
        password=request.password,
        username=request.username,
        nickname=request.nickname,
        real_name=request.real_name,
        department=request.department
    )
    
    if not user:
        is_exists_error = isinstance(error_msg, tuple) and error_msg[1] == "exists"
        if is_exists_error:
            return JSONResponse(content={
                "success": False,
                "message": error_msg[0],
                "data": None,
                "need_login": True
            })
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg
            )
    
    return RegisterResponse(
        success=True,
        message="注册成功",
        data=user.to_dict()
    )
