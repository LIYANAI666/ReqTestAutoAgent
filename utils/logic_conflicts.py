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

四个检测通道（优先级从高到低，同一用例只报第一条）：
  1. strong_reject —— 「仍可/均可」条款对「被拒绝/失败」断言；
  2. polarity      —— 通用极性反转（要求共享核心动作词 + 字面重合）；
  3. direction     —— 计时方向写反（倒计时 → 递增）；
  4. synonym       —— 同义/角色对调反转（主队↔客队、HOME↔主队 等称谓改写）。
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


# ---------------------------------------------------------------------------
# 同义改写检测（第四通道 synonym）
#
# 前三个通道都依赖「字面重合」：用例若把需求的术语改写成同义/近义说法，
# 重合度归零，检测器失效。典型盲区：
#
#   PRD   主队受罚、客队无罚时，客队显示 Power Play
#   用例  客队受罚时，主队显示 Power Play   ← 角色对调，字面几乎全重合却语义相反
#   用例  HOME 受罚时 AWAY 显示 Power Play  ← 称谓改写，字面零重合
#
# 这里从需求原文抽取两类关系：
#   1. 同义表 —— 「主队名 为空时显示 HOME」这类等价声明，把中文称谓与
#      英文标识绑定（主队 ↔ HOME、客队 ↔ AWAY）；
#   2. 对偶对 —— 「主队在左、客队在右」「分别维护两个名额」这类句式里，
#      成对出现的角色（主队 / 客队）互为相反角色。
#
# 检测逻辑：断言与条款各含对偶对的一方（角色被对调），且极性相反时，
# 即便字面零重合也判为冲突。
# ---------------------------------------------------------------------------


def extract_entity_aliases(text: str) -> Dict[str, set]:
    """从需求原文抽取「中文称谓 ↔ 英文标识」的同义关系。

    核心对齐信号是「方位」（左/右）——需求里常见成对布局声明：
        「主队在左、客队在右」
        「统一 HOME 左、AWAY 右」
    两者通过「左」「右」对齐，可推出 主队↔HOME、客队↔AWAY。

    返回 {中文称谓: {英文标识, ...}}。
    """
    aliases: Dict[str, set] = {}

    # 抽取「X 在左、Y 在右」（中文侧）
    cn_left = cn_right = None
    for m in re.finditer(
        r"([\u4e00-\u9fff]{2,4})(?:在左|左侧)(?:、|,|，|\s)+([\u4e00-\u9fff]{2,4})(?:在右|右侧)",
        text or "",
    ):
        left, right = _strip_role_prefix(m.group(1)), _strip_role_prefix(m.group(2))
        if _looks_like_role(left) and _looks_like_role(right):
            cn_left, cn_right = left, right
            break

    # 抽取「A 左、B 右」（英文侧）
    en_left = en_right = None
    for m in re.finditer(
        r"\b([A-Z]{2,6})\s*(?:左|左侧)\s*(?:、|,|，|\s)+\s*([A-Z]{2,6})\s*(?:右|右侧)",
        text or "",
    ):
        en_left, en_right = m.group(1), m.group(2)
        break

    # 对齐：中文左 ↔ 英文左，中文右 ↔ 英文右
    if cn_left and en_left:
        aliases.setdefault(cn_left, set()).add(en_left)
    if cn_right and en_right:
        aliases.setdefault(cn_right, set()).add(en_right)

    # 兜底：显式「X、Y 名称 … 分别显示 `A`、`B`」
    # 「名称」可能紧跟在第二个角色后（「主队、客队名称」），需要非贪婪地把
    # 「名称」从角色词里剥掉，只保留「主队」「客队」。
    for m in re.finditer(
        r"([\u4e00-\u9fff]{2,4})、([\u4e00-\u9fff]{2,4}?)(?:名称|颜色|背景色)?[^。|]{0,40}?分别显示\s*`?([A-Z]{2,6})`?、`?([A-Z]{2,6})`?",
        text or "",
    ):
        left, right, en_a, en_b = m.group(1), m.group(2), m.group(3), m.group(4)
        if _looks_like_role(left) and _looks_like_role(right):
            aliases.setdefault(left, set()).add(en_a)
            aliases.setdefault(right, set()).add(en_b)

    return aliases


def _looks_like_role(word: str) -> bool:
    """判断中文词是否像「角色/称谓」（队、方、名、组、色、端、屏）。"""
    return any(word.endswith(suffix) for suffix in ("队", "方", "名", "组", "色", "端", "屏", "牌"))


def extract_role_pairs(text: str) -> List[List[str]]:
    """从需求原文抽取「对偶角色对」。

    依据句式：
        「主队在左、客队在右」→ [主队, 客队]
        「主客队」合写 → [主队, 客队]
    返回成对角色（去重）。
    """
    pairs: List[List[str]] = []
    seen: set = set()

    def add(left: str, right: str) -> None:
        left, right = left.strip(), right.strip()
        if not left or not right or left == right:
            return
        key = tuple(sorted((left, right)))
        if key in seen:
            return
        seen.add(key)
        pairs.append([left, right])

    # 模式 A：「主队在左、客队在右」—— 角色词后紧跟方位词
    for m in re.finditer(
        r"([\u4e00-\u9fff]{2,4})在左(?:、|,|，|\s)+([\u4e00-\u9fff]{2,4})在右",
        text or "",
    ):
        left, right = m.group(1), m.group(2)
        # 去掉角色词前可能贪心吞入的修饰前缀（分区/固定/普通）
        left = _strip_role_prefix(left)
        right = _strip_role_prefix(right)
        if _looks_like_role(left) and _looks_like_role(right):
            add(left, right)

    # 模式 B：合写「主客队」「主客方」→ 拆出对偶
    for m in re.finditer(r"(主)(客)(队|方)", text or ""):
        add("主" + m.group(3), "客" + m.group(3))

    return pairs


def _strip_role_prefix(word: str) -> str:
    """去掉角色词前的修饰前缀（分区主队 → 主队，固定主队 → 主队）。"""
    for prefix in ("分区", "固定", "普通", "当前", "默认", "指定", "本", "对"):
        if word.startswith(prefix) and word != prefix:
            return word[len(prefix):]
    return word


def _extract_role_attributions(text: str, pairs: List[List[str]], aliases: Dict[str, set]) -> List[Dict[str, Any]]:
    """从原文抽取「角色 → 结果」的归属关系（成对绑定）。

    不依赖极性条款（`extract_rule_clauses` 会把「主队受罚、客队显示 Power Play」
    按逗号切散，「主队受罚」无模态词被丢弃）。这里按「子句」抽取，把同一句里
    「角色X受罚」「角色Y显示优势」绑成一对，供 synonym 通道判断归属是否对调。

    子句边界用逗号/分号/句号切分，保证「主队受罚」与「客队显示 Power Play」
    来自同一句话（而非全篇混合）。
    """
    attributions: List[Dict[str, Any]] = []
    role_words = {role for pair in pairs for role in pair}
    # 英文标识 → 中文角色 的反向映射，用于把 HOME/AWAY 归一化到 主队/客队
    en_to_cn: Dict[str, str] = {}
    for cn, ens in aliases.items():
        for en in ens:
            en_to_cn[en] = cn

    # 按「句号/分号/换行」切句子，保持因果配对的局部性；逗号/顿号是句子内部的
    # 并列，不能切（「主队受罚、客队显示 Power Play」的因果对被逗号隔开）。
    sentences = re.split(r"[。；;！!？?\n]", text or "")
    for sentence in sentences:
        normalized = sentence
        for en, cn in en_to_cn.items():
            normalized = normalized.replace(en, cn)
        if not any(role in normalized for role in role_words):
            continue
        states: Dict[str, set] = {}
        for role in role_words:
            for m in re.finditer(re.escape(role), normalized):
                tail = normalized[m.end(): m.end() + 12]
                state_match = re.match(
                    r"([^，,。；;]{0,10}?)(受罚|无罚|显示|展示|优势|罚时|进球|隐藏|不可见|可见|领先|落后|获胜|失败)",
                    tail,
                )
                if state_match:
                    states.setdefault(role, set()).add(state_match.group(2))
        if states:
            attributions.append({"roles": states, "text": sentence.strip()})

    return attributions


def _detect_synonym_conflicts(
    case_list: List[Dict[str, Any]],
    clauses: List[Dict[str, Any]],
    requirement_text: str,
) -> List[Dict[str, Any]]:
    """检测「同义/角色对调」导致的反转。

    盲区：前三个通道都依赖字面重合，用例把需求的术语改写成同义/近义说法
    （主队→HOME、客队→AWAY）或把角色对调（主队↔客队）时重合度归零或失效。

    这里用两个独立信号：
      1. 归属对调 —— 从原文抽「角色 → 结果」的归属关系（如「主队受罚、客队
         显示 Power Play」），用例若把归属方对调即冲突；
      2. 称谓改写 —— 用例用英文标识（HOME/AWAY）而条款用中文（主队/客队），
         二者同义但字面零重合，靠别名表对齐后仍按极性比对。
    """
    pairs = extract_role_pairs(requirement_text)
    aliases = extract_entity_aliases(requirement_text)
    if not pairs:
        return []

    # 把「主队/HOME」「客队/AWAY」归一到同一角色槽
    def roles_of(text_value: str) -> set:
        found: set = set()
        for left, right in pairs:
            for role in (left, right):
                if role in text_value:
                    found.add(role)
        for cn, ens in aliases.items():
            if any(en in text_value for en in ens):
                found.add(cn)
        return found

    conflicts: List[Dict[str, Any]] = []
    seen: set = set()

    # 信号一：归属对调。需求里「角色A受罚、角色B显示优势」这类归属，用例若
    # 把「受罚方」与「优势方」对调，即语义反转。这是字面重合几乎满分却读反的
    # 典型盲区，前三个通道抓不到。
    attributions = _extract_role_attributions(requirement_text, pairs, aliases)
    # 从需求归属里提炼「受罚方 → 优势方」的成对绑定（同一句子内的因果）
    req_bindings: List[Tuple[str, str]] = []  # (受罚角色, 优势角色)
    for attr in attributions:
        states = attr["roles"]
        # 受罚方：明确「受罚」，且非「无罚」
        penalized = [r for r, ss in states.items() if "受罚" in ss and "无罚" not in ss]
        # 优势方：「无罚/显示/展示/优势」，且非「受罚」
        advantaged = [
            r for r, ss in states.items()
            if (ss & {"无罚", "显示", "展示", "优势"}) and "受罚" not in ss
        ]
        for p in penalized:
            for adv in advantaged:
                if p != adv:
                    req_bindings.append((p, adv))

    for case in case_list:
        if not isinstance(case, dict):
            continue
        blob = _case_blob(case)
        blob_roles = roles_of(blob)
        if len(blob_roles) < 1:
            continue
        case_attr = _extract_role_attributions(blob, pairs, aliases)
        case_bindings: List[Tuple[str, str]] = []
        for attr in case_attr:
            states = attr["roles"]
            penalized = [r for r, ss in states.items() if "受罚" in ss and "无罚" not in ss]
            advantaged = [
                r for r, ss in states.items()
                if (ss & {"无罚", "显示", "展示", "优势"}) and "受罚" not in ss
            ]
            for p in penalized:
                for adv in advantaged:
                    if p != adv:
                        case_bindings.append((p, adv))

        # 判定对调：需求绑定 (A受罚,B优势)，用例绑定 (B受罚,A优势)
        swapped = False
        for req_p, req_a in req_bindings:
            for case_p, case_a in case_bindings:
                # 需求「A受罚→B优势」，用例「B受罚→A优势」即对调
                if case_p == req_a and case_a == req_p:
                    swapped = True
                    break
            if swapped:
                break
        if swapped and case.get("case_no") not in seen:
            conflicts.append(
                {
                    "case": case.get("case_no") or case.get("title"),
                    "title": case.get("title"),
                    "kind": "synonym",
                    "clause_id": "",
                    "clause": "需求归属绑定：" + "；".join(
                        f"{p}受罚→{a}优势" for p, a in req_bindings
                    ),
                    "clause_polarity": 1,
                    "assertion": "用例归属绑定：" + "；".join(
                        f"{p}受罚→{a}优势" for p, a in case_bindings
                    ),
                    "assertion_polarity": -1,
                    "shared_action": sorted(
                        {r for p, a in req_bindings + case_bindings for r in (p, a)}
                    ),
                    "overlap": 0.0,
                    "confidence": "high",
                }
            )
            seen.add(case.get("case_no"))
            continue

    # 信号二：极性对调（称谓改写后字面零重合，靠别名表对齐）
    for case in case_list:
        if not isinstance(case, dict) or case.get("case_no") in seen:
            continue
        blob = _case_blob(case)
        case_roles = roles_of(blob)
        if len(case_roles) < 1:
            continue
        assertions = _case_assertions(case)
        if not assertions:
            continue
        for assertion in assertions:
            a_roles = roles_of(assertion["text"])
            if not a_roles:
                continue
            for clause in clauses:
                c_roles = roles_of(clause["text"])
                if not c_roles:
                    continue
                # 角色对调：断言用 A、条款用 B（A≠B 但同属一个对偶对）
                swapped = False
                shared_pair = None
                for left, right in pairs:
                    if (left in a_roles and right in c_roles) or (
                        right in a_roles and left in c_roles
                    ):
                        swapped = True
                        shared_pair = (left, right)
                        break
                if not swapped:
                    continue
                # 归属结果也必须一致（都讲「显示 Power Play」这类同一结果），
                # 否则只是「一个讲主队一个讲客队」的无关搭配。
                a_chars = set(assertion["chars"])
                c_chars = set(clause["chars"])
                inter = a_chars & c_chars
                # 除角色词外，还要共享结果相关的实字（显示/优势/罚时等）
                if len(inter) < 2:
                    continue
                # 极性相反
                if clause["polarity"] == assertion["polarity"]:
                    continue
                if clause["polarity"] == 0 or assertion["polarity"] == 0:
                    continue
                conflicts.append(
                    {
                        "case": case.get("case_no") or case.get("title"),
                        "title": case.get("title"),
                        "kind": "synonym",
                        "clause_id": clause["clause_id"],
                        "clause": clause["text"],
                        "clause_polarity": clause["polarity"],
                        "assertion": assertion["text"],
                        "assertion_polarity": assertion["polarity"],
                        "shared_action": list(shared_pair or []),
                        "overlap": round(_overlap(a_chars, c_chars), 2),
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

    四个通道按优先级依次运行，同一条用例只保留最先命中的一条冲突：
      1. strong_reject —— 「仍可/均可」条款对「被拒绝/失败」断言，字面重合低但语义确定；
      2. polarity      —— 通用极性反转，要求共享动作词且字面重合 >= min_overlap；
      3. direction     —— 计时方向写反（倒计时 → 递增）；
      4. synonym       —— 同义/角色对调反转（主队↔客队、HOME↔主队 等称谓改写）。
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

    for item in _detect_synonym_conflicts(case_list, clauses, requirement_text):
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
