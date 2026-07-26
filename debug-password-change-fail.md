# Debug Session: password-change-fail

**Status:** [OPEN]
**Started:** 2026-06-19 15:20
**Symptom:** 密码修改接口返回400 "旧密码错误或新密码不符合要求"，但登录成功且新密码符合规范

## Hypotheses
1. `verify_token` 返回的 user_data 中 `user_id` 字段名不匹配
2. `get_by_id` 使用 `user_id` 字符串但查询条件不匹配
3. `bcrypt.checkpw` 旧密码验证失败 - 存储的密码哈希格式不对
4. `validate_password` 抛出异常但被静默捕获
5. token 验证后 user_data 为空或缺少必要字段

## Evidence Log
(待收集)