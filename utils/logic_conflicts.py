"""条款与用例断言之间的逻辑极性冲突检测。

参数锚定（``utils.requirement_facts``）只保证「数字对得上」，抓不到「数字全对、
语义读反」。真实冒烟里的典型样本：

    PRD   运行中或暂停时均可按分钟 ±1、秒 ±1 修正
    用例  启动主钟倒计时后执行 +1 秒修正 → 时间修正被禁止

两侧参数一致、结构合法、锚点全中，唯独允许 / 禁止的极性相反。这类错误在
结构校验、锚点校验里都是满分，只能靠比对「主体 + 动作 + 允许/禁止」的极性
才能发现。

做法：
  1. 把需求切成条款（按行 → 句末标点 → 逗号顿号），只保留带模态词的；
  2. 把用例预期切成断言分句，同样标注极性；
  3. 用实字重合度把用例对齐到最相关的若干条款；
  4. 断言极性与条款极性相反、且字面重合足够高的配对，判为冲突。
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Tuple

# 条款切分
_LINE_SPLIT = re.compile(r"[\r\n]+")
_SENT_SPLIT = re.compile(r"[。；;！!？?]")
# 条款不按顿号切：「按分钟 ±1、秒 ±1 修正」里的顿号是列举，切开会把动作词
# 「修正」甩到后一个分句，导致条款与断言失去共享动作词。
_CLAUSE_SUB_SPLIT = re.compile(r"[，,]")
# 断言按顿号切：用例里的顿号多是并列断言（「SOG 保持 5、GOAL 保持 3」）
_ASSERT_SUB_SPLIT = re.compile(r"[，,、]")
_TABLE_ROW = re.compile(r"^\s*\|")
_HEADING = re.compile(r"^\s*#{1,6}\s")
_FENCE = re.compile(r"^\s*```")

# 否定式：只收「操作不被许可」，不收「状态不再如此」。
# 「不再显示」「不会自动」描述的是状态迁移，不是许可反转，收进来会把
# 大量正确用例判成冲突。
_NEG = (
    "不允许",
    "不支持",
    "不自动",
    "不可",
    "不得",
    "禁止",
    "不能",
    "无法",
    "不应",
)
# 肯定式：只收显式许可。单字「可」容易命中「可见」「可用」「可点击」这类
# 可得性形容词，以及「路径需要的加时」这类动词用法，因此单独用正则限定。
_POS_WORDS = ("均可", "仍可", "可以", "允许", "支持", "也可", "还可")
_POS_RE = re.compile(r"(?<![不未])可(?![见用点执编选读写视靠变否])")

# 动作词：断言与条款必须共享至少一个，才允许比较极性。
# 没有这层约束时，「水印不可见」会去和「水印可见时…」配对（前者是状态描述，
# 后者是触发条件），产生大量假阳性。
_ACTIONS = (
    "修正", "修改", "编辑", "删除", "新增", "添加", "保存", "加载", "恢复", "重置", "清空",
    "显示", "隐藏", "展示", "切换", "启动", "停止", "暂停", "继续", "开始", "结束", "推进",
    "回退", "撤销", "计分", "判定", "保留", "覆盖", "刷新", "提交", "确认", "取消", "导出",
    "导入", "上传", "下载", "登录", "注册", "校验", "限制", "触发", "更新", "同步", "计算",
    "排序", "过滤", "搜索", "发送", "接收", "播放", "录制", "预览", "缩放", "裁剪", "关闭",
    "打开", "启用", "禁用", "绑定", "解绑", "授权", "认证", "缓存", "重试", "超时", "过期",
    "迁移", "兼容", "加密", "解密", "录入", "调整", "分配", "占用", "跳变", "增加",
)

# 用例里表达「该操作没生效」的显式说法（比条款用词更口语）
_NEG_CASE = _NEG + (
    "被禁止",
    "被阻止",
    "被拦截",
    "被拒绝",
    "不生效",
    "未生效",
    "不响应",
    "无响应",
    "不可用",
    "不可点击",
    "置灰",
    "禁用",
    "无法执行",
    "失败",
    "不新增",
)

# 高频虚字与否定副词，不参与字面重合计算。
# 只收纯虚词：「上/下/能/会/要/有/过/使」看起来像虚词，实际参与「上限」
# 「功能」「会话」「过期」等关键实词，停用后会把条款和断言拆散。
_STOP_CHARS = set(
    "的了和与及或在为是对将把被由并且但如果则即也都就还又很更最这那其之该等"
    "不未无非否"
)


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def _content_chars(text: str) -> set:
    return {c for c in _squash(text) if "\u4e00" <= c <= "\u9fff" and c not in _STOP_CHARS}


def _polarity(text: str, extra_neg: Tuple[str, ...] = ()) -> int:
    """+1 允许 / 强制，-1 禁止，0 无模态。"""
    body = _squash(text)
    for word in tuple(extra_neg) + _NEG:
        if word in body:
            return -1
    if any(word in body for word in _POS_WORDS) or _POS_RE.search(body):
        return 1
    return 0


def _actions_of(text: str) -> set:
    """提取文本中的动作词（不展开别名）。

    polarity 通道需要「字面同一动作」才比较极性，别名展开会把「计分面板」
    里的定语「计分」扩成「增加/进球」，误配到不相干条款。
    """
    body = _squash(text)
    return {word for word in _ACTIONS if word in body}


# 模态词：否定/许可谓词。核心动作 = 模态词附近窗口内出现的动作词，
# 它才是真正被许可/禁止的操作；远离模态词的动作只是背景（「切换后…隐藏」里
# 「切换」是背景条件，「隐藏」才是被否定的动作）。
_MODAL_WORDS = _NEG + _POS_WORDS + (
    "被禁止", "被拒绝", "被阻止", "被拦截", "不生效", "未生效", "无法执行",
    "不可用", "不可点击", "置灰", "禁用", "失败", "不新增",
)
_MODAL_WINDOW = 6


def _core_actions(text: str) -> set:
    """断言里被模态词直接修饰的动作词（真正被许可/禁止的操作）。

    动作词可能在模态词之前（「修正未生效」「计分失败」）或之后
    （「不可用」「禁止修正」），所以窗口取模态词前后各一段。
    窗口内若动作词是定语（「普通计分面板」里的「计分」），则不算核心动作。
    """
    body = _squash(text)
    core: set = set()
    for modal in _MODAL_WORDS:
        index = body.find(modal)
        while index >= 0:
            before = body[max(0, index - _MODAL_WINDOW): index]
            after = body[index + len(modal): index + len(modal) + _MODAL_WINDOW]
            for word in _ACTIONS:
                if word not in before and word not in after:
                    continue
                if _is_noun_modifier(text, word):
                    continue
                core.add(word)
            index = body.find(modal, index + 1)
    return core


# 动作别名：表达同一操作域的不同说法。只收语义确定同域的组，
# 不做「显示↔隐藏」「启动↔停止」这类反义/近义泛化。
_ACTION_ALIASES = {
    "计分": {"计分", "增加", "进球"},
    "修正": {"修正", "调整"},
}


def _expand_actions(actions: set) -> set:
    """把动作词按语义别名展开（仅 strong_reject 通道使用）。

    「普通计分失败」的「计分」与「仍可增加未达上限的进球」的「增加」是同一
    操作域，不展开会导致强拒绝通道漏报 TC-0035/0036。
    """
    expanded: set = set(actions)
    for action in actions:
        for group in _ACTION_ALIASES.values():
            if action in group:
                expanded |= group
    return expanded


# 动作词后紧跟这些名词后缀时，它是定语而非被许可的动作：
# 「普通计分面板不可见」里的「计分」修饰「面板」，「恢复失败计数」里的
# 「恢复」修饰「失败计数」，都不能拿去和「均可计分」「支持…恢复」配对。
_NOUN_SUFFIX = (
    "面板", "记录", "入口", "按钮", "列表", "区域", "字段", "栏", "页", "窗口", "控件",
    "失败", "计数", "次数", "状态", "结果", "数据", "信息", "队列",
)


def _is_noun_modifier(text_value: str, action: str) -> bool:
    body = _squash(text_value)
    index = body.find(action)
    if index < 0:
        return False
    tail = body[index + len(action): index + len(action) + 2]
    return any(tail.startswith(suffix) for suffix in _NOUN_SUFFIX)


def extract_rule_clauses(text: str) -> List[Dict[str, Any]]:
    """把需求正文切成带极性的条款。"""
    clauses: List[Dict[str, Any]] = []
    section = ""
    in_fence = False

    for raw in _LINE_SPLIT.split(text or ""):
        line = raw.rstrip()
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _HEADING.match(line):
            section = line.lstrip("# ").strip()
            continue
        if not line.strip() or _TABLE_ROW.match(line):
            continue

        for sentence in _SENT_SPLIT.split(line):
            for piece in _CLAUSE_SUB_SPLIT.split(sentence):
                piece = piece.strip(" -*\t")
                chars = _content_chars(piece)
                if len(chars) < 3:
                    continue
                polarity = _polarity(piece)
                if polarity == 0:
                    continue
                clauses.append(
                    {
                        "clause_id": f"C{len(clauses) + 1:03d}",
                        "section": section,
                        "text": piece,
                        "polarity": polarity,
                        "chars": sorted(chars),
                        "actions": sorted(_actions_of(piece)),
                    }
                )
    return clauses


def _case_assertions(case: Dict[str, Any]) -> List[Dict[str, Any]]:
    expected = str(case.get("expected_result") or "")
    out: List[Dict[str, Any]] = []
    for sentence in _SENT_SPLIT.split(expected):
        for piece in _ASSERT_SUB_SPLIT.split(sentence):
            piece = piece.strip()
            chars = _content_chars(piece)
            if len(chars) < 2:
                continue
            polarity = _polarity(piece, _NEG_CASE)
            if polarity == 0:
                continue
            out.append(
                {
                    "text": piece,
                    "polarity": polarity,
                    "chars": sorted(chars),
                    "actions": sorted(_actions_of(piece)),
                }
            )
    return out


def _case_blob(case: Dict[str, Any]) -> str:
    parts = [
        str(case.get("title") or ""),
        str(case.get("preconditions") or ""),
        str(case.get("expected_result") or ""),
    ]
    steps = case.get("steps")
    if isinstance(steps, (list, tuple)):
        parts.extend(str(step) for step in steps)
    elif isinstance(steps, str):
        parts.append(steps)
    return " ".join(parts)


def _overlap(left: set, right: set) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / min(len(left), len(right))


# 计时方向：PRD 明确「使用倒计时」，用例若断言「递增 / 累加 / 正计时」即为反向。
_DIR_DOWN = ("倒计时", "递减")
_DIR_UP = ("递增", "累加", "正计时")
_TIMING_SUBJECT = ("主钟", "计时")
# 「SOG 递增」「每秒递增时间戳」是正确用法，不能算方向反转
_NON_TIMING_SUBJECT = (
    "SOG", "射正", "比分", "罚时", "GOAL", "得分", "进球",
    "时间戳", "帧率", "音量", "序号", "编号", "轮次",
)


# 强许可 / 强拒绝：字面重合不高但语义确定反转的组合。
# 「仍可增加未达上限的进球」对「计分被拒绝」——只共享「增加」两个字，
# 靠通用阈值会漏；但「仍可」+「被拒绝」本身已是充分信号。
_STRONG_ALLOW = ("仍可", "均可", "也可", "还可", "可以", "允许", "支持")
_STRONG_REJECT = (
    "被拒绝",
    "被禁止",
    "被阻止",
    "被拦截",
    "不生效",
    "未生效",
    "无法执行",
    "不新增",
    "失败",
)


def _detect_strong_reject(
    case_list: List[Dict[str, Any]],
    clauses: List[Dict[str, Any]],
    min_overlap: float = 0.20,
) -> List[Dict[str, Any]]:
    strong_clauses = [clause for clause in clauses if any(w in clause["text"] for w in _STRONG_ALLOW)]
    if not strong_clauses:
        return []

    conflicts: List[Dict[str, Any]] = []
    for case in case_list:
        expected = str(case.get("expected_result") or "")
        if not any(word in expected for word in _STRONG_REJECT):
            continue
        for assertion in _case_assertions(case):
            if assertion["polarity"] >= 0:
                continue
            if not any(word in assertion["text"] for word in _STRONG_REJECT):
                continue
            a_chars = set(assertion["chars"])
            for clause in strong_clauses:
                # 动作词必须共享（按别名展开）：断言与条款讲的是同一个操作才谈得上
                # 极性反转。否则「庆祝水印更新」会因泛化词（恢复/切换/新）误配到
                # 「支持离开页面…后的恢复」这类宽泛条款。
                shared_actions = _expand_actions(set(assertion["actions"])) & _expand_actions(set(clause["actions"]))
                if not shared_actions:
                    continue
                # 字面交集至少 3 个实字：低于此值时「计分面板不可见」会误配
                # 「暂停或归零均可计分」这类只共享「计分」两个字的条款。
                inter = a_chars & set(clause["chars"])
                if len(inter) < 3:
                    continue
                score = _overlap(a_chars, set(clause["chars"]))
                if score < min_overlap:
                    continue
                conflicts.append(
                    {
                        "case": case.get("case_no") or case.get("title"),
                        "title": case.get("title"),
                        "kind": "strong_reject",
                        "clause_id": clause["clause_id"],
                        "clause": clause["text"],
                        "clause_polarity": clause["polarity"],
                        "assertion": assertion["text"],
                        "assertion_polarity": assertion["polarity"],
                        "shared_action": sorted(inter),
                        "overlap": round(score, 2),
                        "confidence": "medium",
                    }
                )
                break
            else:
                continue
            break
    return conflicts


def detect_direction_conflicts(
    cases: Iterable[Dict[str, Any]], requirement_text: str
) -> List[Dict[str, Any]]:
    """检测计时方向被写反（PRD 倒计时 → 用例递增）。"""
    if not any(word in (requirement_text or "") for word in _DIR_DOWN):
        return []

    conflicts: List[Dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, dict):
            continue
        blob = _case_blob(case)
        if not any(word in blob for word in _TIMING_SUBJECT):
            continue
        hits: List[str] = []
        for word in _DIR_UP:
            for match in re.finditer(re.escape(word), blob):
                before = blob[max(0, match.start() - 12): match.start()]
                after = blob[match.end(): match.end() + 12]
                if any(item in before or item in after for item in _NON_TIMING_SUBJECT):
                    continue
                hits.append(word)
        if not hits:
            continue
        conflicts.append(
            {
                "case": case.get("case_no") or case.get("title"),
                "title": case.get("title"),
                "kind": "direction",
                "assertion": sorted(set(hits))[0],
                "clause": "需求规定使用倒计时",
                "confidence": "high",
            }
        )
    return conflicts


def _detect_polarity_conflicts(
    case_list: List[Dict[str, Any]],
    clauses: List[Dict[str, Any]],
    min_overlap: float,
    top_k: int,
    skip: set,
) -> Tuple[List[Dict[str, Any]], int]:
    conflicts: List[Dict[str, Any]] = []
    checked = 0

    for case in case_list:
        if case.get("case_no") in skip:
            continue
        assertions = _case_assertions(case)
        if not assertions:
            continue
        checked += len(assertions)
        case_chars = _content_chars(_case_blob(case))
        if len(case_chars) < 3:
            continue

        scored: List[Tuple[float, Dict[str, Any]]] = []
        for clause in clauses:
            clause_chars = set(clause["chars"])
            if len(case_chars & clause_chars) < 2:
                continue
            scored.append((_overlap(case_chars, clause_chars), clause))
        scored.sort(key=lambda item: -item[0])
        candidates = [clause for _, clause in scored[:top_k]]

        for assertion in assertions:
            a_chars = set(assertion["chars"])
            # 核心动作：被模态词直接修饰的操作，才是真正被许可/禁止的对象。
            # 「切换为运动B后入口隐藏」里「切换」是背景条件、「隐藏」才是被否定
            # 的动作，只有后者能和「均可计分/允许修正」这类条款比较极性。
            a_actions = _core_actions(assertion["text"])
            if not a_actions:
                continue
            for clause in candidates:
                if clause["polarity"] == assertion["polarity"]:
                    continue
                shared = a_actions & set(clause["actions"])
                if not shared:
                    continue
                c_chars = set(clause["chars"])
                if len(a_chars & c_chars) < 2:
                    continue
                score = _overlap(a_chars, c_chars)
                if score < min_overlap:
                    continue
                conflicts.append(
                    {
                        "case": case.get("case_no") or case.get("title"),
                        "title": case.get("title"),
                        "kind": "polarity",
                        "clause_id": clause["clause_id"],
                        "clause": clause["text"],
                        "clause_polarity": clause["polarity"],
                        "assertion": assertion["text"],
                        "assertion_polarity": assertion["polarity"],
                        "shared_action": sorted(shared),
                        "overlap": round(score, 2),
                        "confidence": "high" if score >= 0.5 else "medium",
                    }
                )
                break
            else:
                continue
            break

    return conflicts, checked


def detect_logic_conflicts(
    cases: Iterable[Dict[str, Any]],
    clauses: List[Dict[str, Any]],
    requirement_text: str = "",
    min_overlap: float = 0.40,
    top_k: int = 4,
) -> Dict[str, Any]:
    """按主题对齐后比较极性，返回可定位的冲突清单。

    三个通道按优先级依次运行，同一条用例只保留最先命中的一条冲突：
      1. strong_reject —— 「仍可/均可」条款对「被拒绝/失败」断言，字面重合低但语义确定；
      2. polarity      —— 通用极性反转，要求共享动作词且字面重合 >= min_overlap；
      3. direction     —— 计时方向写反（倒计时 → 递增）。
    """
    case_list = [case for case in cases if isinstance(case, dict)]
    if not case_list:
        return {
            "conflict_count": 0,
            "conflict_ratio": 0.0,
            "conflicts": [],
            "by_kind": {},
            "checked_assertions": 0,
            "total_cases": 0,
        }

    conflicts: List[Dict[str, Any]] = []
    seen: set = set()

    for item in _detect_strong_reject(case_list, clauses):
        if item["case"] not in seen:
            conflicts.append(item)
            seen.add(item["case"])

    polarity_conflicts, checked = _detect_polarity_conflicts(
        case_list, clauses, min_overlap, top_k, seen
    )
    for item in polarity_conflicts:
        if item["case"] not in seen:
            conflicts.append(item)
            seen.add(item["case"])

    for item in detect_direction_conflicts(case_list, requirement_text):
        if item["case"] not in seen:
            conflicts.append(item)
            seen.add(item["case"])

    by_kind: Dict[str, int] = {}
    for conflict in conflicts:
        by_kind[conflict["kind"]] = by_kind.get(conflict["kind"], 0) + 1

    return {
        "conflict_count": len(conflicts),
        "conflict_ratio": round(len(conflicts) / len(case_list), 4),
        "conflicts": conflicts,
        "by_kind": by_kind,
        "checked_assertions": checked,
        "total_cases": len(case_list),
        "total_clauses": len(clauses),
    }
