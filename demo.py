from notebook import record_step, record_pitfall, record_code, record_test_result, save_note

def main():
    print("=== 演示：协作开发/测试笔记记录工具 ===")
    print()
    
    print("1️⃣ 记录关键步骤")
    record_step(
        step="初始化项目环境",
        details="1. 安装 Python 3.10+；2. 创建虚拟环境；3. 安装依赖包",
        tags=["环境搭建", "初始化"]
    )
    print()
    
    print("2️⃣ 记录踩坑点")
    record_pitfall(
        problem="数据库连接超时",
        solution="将连接超时时间从10秒增加到30秒，优化SQL查询语句",
        tags=["数据库", "bug修复"]
    )
    print()
    
    print("3️⃣ 记录代码片段")
    code_example = """def fibonacci(n):
    if n <= 1:
        return n
    return fibonacci(n-1) + fibonacci(n-2)"""
    record_code(
        code=code_example,
        language="python",
        description="斐波那契数列递归实现",
        tags=["算法", "Python"]
    )
    print()
    
    print("4️⃣ 记录测试结果")
    record_test_result(
        test_name="用户登录测试",
        result="通过",
        details="测试用例：用户名密码正确、用户名错误、密码错误、空输入",
        tags=["测试", "登录模块"]
    )
    print()
    
    print("5️⃣ 自定义笔记")
    save_note(
        title="项目周总结",
        content="## 本周工作总结\n\n- 完成用户模块开发\n- 修复3个Bug\n- 编写测试用例20个",
        category="总结",
        tags=["周报", "总结"]
    )
    
    print("🎉 所有笔记已保存到印象笔记「项目笔记」笔记本!")

if __name__ == "__main__":
    main()