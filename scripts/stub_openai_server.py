"""最小 OpenAI 兼容桩服务（仅用于自检冒烟脚本的链路，不代表真实模型能力）
启动：python scripts/stub_openai_server.py --port 8799
"""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CASES_HINT = "请为下面这批测试点设计测试用例"


def _content_from(messages):
    for msg in reversed(messages):
        if msg.get("role") == "user":
            return msg.get("content") or ""
    return ""


def build_reply(prompt: str):
    if "梳理测试点" in prompt:
        return json.dumps({
            "summary": "优惠券中心：领取上限、状态流转、下单抵扣与金额下限。",
            "test_points": [
                {"label": "新人券限领一张", "priority": "P0", "description": "同一用户重复领取返回失败"},
                {"label": "累计领取达 5 张后拒绝", "priority": "P0", "description": "第 6 次领取返回上限提示"},
                {"label": "券过期后不可使用", "priority": "P1", "description": "过期券在下单页不展示"},
                {"label": "同一订单只用一张券", "priority": "P0", "description": "选择第二张券时替换而非叠加"},
                {"label": "实付金额不为负", "priority": "P1", "description": "券面额大于订单金额时实付为 0"},
                {"label": "取消支付后退券", "priority": "P1", "description": "取消支付后券回到可用状态"},
                {"label": "未登录领取跳登录页", "priority": "P2", "description": "未登录点击领取跳转登录并回跳"},
            ],
        }, ensure_ascii=False)

    if "测试点思维导图树" in prompt:
        return json.dumps({
            "root_node": {
                "node_type": "root", "label": "优惠券中心", "priority": "P0",
                "children": [
                    {"node_type": "main_function", "label": "优惠券领取", "priority": "P0",
                     "description": "领取规则与上限",
                     "children": [
                         {"node_type": "sub_function", "label": "新人券", "priority": "P0",
                          "children": [
                              {"node_type": "test_point", "label": "新人券限领一张", "priority": "P0",
                               "description": "同一用户重复领取返回失败"},
                              {"node_type": "test_point", "label": "累计领取达 5 张后拒绝", "priority": "P0",
                               "description": "第 6 次领取返回上限提示"},
                          ]},
                         {"node_type": "sub_function", "label": "未登录领取", "priority": "P2",
                          "children": [
                              {"node_type": "test_point", "label": "未登录领取跳登录页", "priority": "P2",
                               "description": "未登录点击领取跳转登录并回跳"},
                          ]},
                     ]},
                    {"node_type": "main_function", "label": "下单用券", "priority": "P0",
                     "description": "抵扣与金额计算",
                     "children": [
                         {"node_type": "sub_function", "label": "券选择", "priority": "P0",
                          "children": [
                              {"node_type": "test_point", "label": "同一订单只用一张券", "priority": "P0",
                               "description": "选择第二张券时替换而非叠加"},
                              {"node_type": "test_point", "label": "券过期后不可使用", "priority": "P1",
                               "description": "过期券在下单页不展示"},
                          ]},
                         {"node_type": "sub_function", "label": "金额计算", "priority": "P1",
                          "children": [
                              {"node_type": "test_point", "label": "实付金额不为负", "priority": "P1",
                               "description": "券面额大于订单金额时实付为 0"},
                          ]},
                     ]},
                ],
            },
        }, ensure_ascii=False)

    if CASES_HINT in prompt:
        cases = []
        for point_id, text, priority in re.findall(
            r"ID: (\S+) \| 测试点: (.+?) \| 优先级: (\S+)", prompt
        ):
            cases.append({
                "title": f"验证{text}",
                "test_point_id": point_id,
                "priority": priority,
                "preconditions": "用户已登录且处于优惠券中心",
                "steps": [f"构造满足「{text}」的订单与券", "执行领取或下单操作", "查看页面提示与券状态"],
                "expected_result": f"「{text}」按需求约束生效，页面提示与券状态一致",
            })
        return json.dumps(cases, ensure_ascii=False)

    if "提取常见的BUG模式和问题类型" in prompt:
        return json.dumps({
            "patterns": [
                {
                    "pattern_name": "优惠券叠加与状态竞争",
                    "description": "并发下单或重复提交时券被重复抵扣",
                    "severity": "HIGH",
                    "test_focus": ["同一订单只用一张券", "取消支付后退券"],
                }
            ]
        }, ensure_ascii=False)

    return json.dumps({
        "function_points": [
            {
                "name": "优惠券领取",
                "description": "用户领取优惠券 每人限领5张",
                "input_fields": ["用户ID"],
                "output_fields": ["领取结果"],
                "business_rules": ["同一用户同一券限领一张"],
            },
            {
                "name": "下单用券",
                "description": "下单时选择优惠券抵扣金额",
                "input_fields": ["订单ID", "券ID"],
                "output_fields": ["实付金额"],
                "business_rules": ["同一订单只用一张券"],
            },
        ],
        "business_rules": [{"text": "每人限领 5 张"}, {"text": "实付金额不为负"}],
        "exception_scenarios": [
            {"text": "下单用券-并发提交时重复抵扣"},
            {"text": "下单用券-券过期后仍被选用"},
        ],
        "input_fields": [{"name": "订单ID", "type": "string"}],
        "output_fields": ["实付金额"],
    }, ensure_ascii=False)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        prompt = _content_from(body.get("messages") or [])
        with open("data/stub_prompts.log", "a", encoding="utf-8") as fp:
            fp.write(f"\n===== len={len(prompt)} =====\n{prompt[:800]}\n")
        payload = {
            "id": "chatcmpl-stub",
            "object": "chat.completion",
            "created": 0,
            "model": body.get("model", "stub"),
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": build_reply(prompt)},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):  # 静默
        return


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    args = ap.parse_args()
    print(f"stub listening on 127.0.0.1:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
