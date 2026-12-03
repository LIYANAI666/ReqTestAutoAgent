"""P1-1 请求级用户模型上下文绑定测试。

绑定发生在鉴权中间件：请求内调用 get_llm_client() 会读到该请求的用户。
Agent 必须"按调用时"解析客户端（而非 __init__ 捕获），否则模块级单例服务
会把首个请求用户的模型配置泄漏给后续所有用户——后者由
tests/unit/test_llm_user_context.py::test_singleton_service_does_not_leak_first_user_model 覆盖。
"""


def test_request_binds_user_model_context(client, monkeypatch):
    import api.routes.bug as bug_route
    import integrations.llm.langchain_client as lc

    seen = []
    real_resolve = bug_route._resolve_requirement

    def spy_resolve(request, user_id):
        # 在请求处理函数内部读取上下文：此时鉴权中间件应已绑定用户。
        # 注意不能用 monkeypatch 替换 Depends(get_b_service) ——FastAPI 在建路由时
        # 已持有原函数引用，事后改模块属性不生效。
        seen.append(lc.get_llm_user_context())
        return real_resolve(request, user_id)

    monkeypatch.setattr(bug_route, "_resolve_requirement", spy_resolve)

    client.post(
        "/api/v1/bugs/correlate",
        json={"requirement_id": "REQ-NOT-EXIST", "historical_bug_ids": []},
    )

    assert seen, "请求未触达 BUG 关联接口"
    assert seen[0] == "test-user-001"
