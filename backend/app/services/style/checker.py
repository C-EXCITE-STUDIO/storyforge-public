"""風格自檢系統（V4 → V5 多語言）

純規則引擎，不調 LLM。即時返回檢查報告。

V5 多語言改進：
- 從 adapter 讀取 sensory_domains / forbidden / sentence_endings
- 語言特定的代詞、時間詞、收束詞映射
- 保持向後兼容：zh-TW/zh-CN 使用原有硬編碼中文關鍵詞作為 fallback

V4 自檢規則：
1. subject_ratio — 非人主語 >= 50%
2. sensory_shift — 至少 1 次感官通道轉移
3. imagery_domains — >=2 個意象域
4. temporal_distortion — 必須包含時間扭曲效果
5. no_explicit_conclusion — 結尾不能收束意義
6. forbidden_pattern — 禁用詞檢測
7. repetition — 連續句式重複
"""

import re
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field


@dataclass
class StyleIssue:
    """單個風格問題"""
    rule: str          # 違反的規則名
    location: str      # 出問題的文本片段
    description: str   # 問題描述


@dataclass
class StyleReport:
    """風格檢查報告"""
    score: float                    # 0.0-1.0
    issues: List[StyleIssue] = field(default_factory=list)
    passes: bool = True

    @property
    def issue_count(self) -> int:
        return len(self.issues)


# === 中文硬編碼關鍵詞（fallback） ===

SENSORY_KEYWORDS = {
    "visual": ["光", "影", "暗", "亮", "色", "看", "映", "閃", "照", "視",
               "亮", "黑", "白", "紅", "藍", "透明", "模糊", "清", "霧"],
    "touch": ["觸", "碰", "冷", "熱", "溫", "涼", "指尖", "掌心", "皮膚",
              "麻", "痛", "癢", "粗", "滑", "乾", "濕"],
    "sound": ["聲", "音", "響", "靜", "吵", "嗡", "鳴", "碎", "低語",
              "寂", "呼", "風聲", "腳步", "呼吸"],
    "spatial": ["遠", "近", "空", "窄", "闊", "高", "低", "深", "邊",
               "界", "縫", "隙", "走廊", "角落", "門"],
    "olfactory": ["氣味", "香", "臭", "腥", "煙", "味", "聞"],
}

TEMPORAL_KEYWORDS = {
    "delay": ["遲", "慢", "停頓", "猶豫", "懸停", "凝固", "定格", "暫停"],
    "freeze": ["凝", "凍", "靜止", "不動", "停", "滯", "止", "石化"],
    "overlap": ["疊", "交", "重", "混", "融", "滲", "透", "染", "浸"],
}

CONCLUSION_KEYWORDS = [
    "這就是", "所以", "總之", "綜上所述", "他明白了", "她終於理解",
    "因此", "換句話說", "由此可見", "歸根結底", "總的來說",
    "這就是為什麼", "他意識到", "她知道", "答案",
]

# === 語言特定的補充映射 ===

_LANG_PRONOUNS: Dict[str, List[str]] = {
    "zh-TW": ["他", "她", "我", "你", "他們", "她們", "我們", "你們", "它", "牠", "祂"],
    "zh-CN": ["他", "她", "我", "你", "他们", "她们", "我们", "你们", "它"],
    "ja": ["私", "彼", "彼女", "僕", "俺", "我々", "彼ら", "彼女たち", "あたし", "自分"],
    "en": ["he", "she", "i", "you", "they", "we", "him", "her", "them", "us",
           "his", "her", "my", "your", "their", "our"],
}

_LANG_TEMPORAL: Dict[str, Dict[str, List[str]]] = {
    "ja": {
        "delay": ["遅", "ゆっくり", "ためらい", "止ま", "固ま"],
        "freeze": ["凍", "静止", "動か", "止", "石"],
        "overlap": ["重な", "交わ", "混じ", "溶け", "滲", "染み"],
    },
    "en": {
        "delay": ["slow", "pause", "hesitat", "linger", "suspend", "froze"],
        "freeze": ["freez", "still", "motionless", "petrif", "stopped"],
        "overlap": ["overlap", "blend", "bleed", "seep", "soak", "merge", "layer"],
    },
}

_LANG_CONCLUSION: Dict[str, List[str]] = {
    "ja": ["つまり", "だから", "結局", "要するに", "つまるところ", "そういうわけで",
           "彼は悟った", "彼女は理解した", "答え"],
    "en": ["in conclusion", "therefore", "so it turns out", "he realized", "she understood",
           "the answer is", "in other words", "to summarize", "ultimately",
           "he finally understood", "she knew that"],
}

_LANG_SENTENCE_ENDINGS: Dict[str, str] = {
    "zh-TW": r'[。！？\n]',
    "zh-CN": r'[。！？\n]',
    "ja": r'[。！？\n]',
    "en": r'[.!?]\s*\n',
}


class StyleChecker:
    """風格自檢器（V5 多語言版）

    V4 規則（保持）：
    - subject_ratio: 非人主語 >= 50%
    - sensory_shift: 至少 1 次感官通道轉移
    - imagery_domains: >=2 個意象域
    - temporal_distortion: 必須包含 delay/freeze/overlap
    - no_explicit_conclusion: 結尾不能收束意義

    V5 改進：
    - 從 adapter 讀取 sensory_domains, forbidden, sentence_endings
    - 語言特定的代詞、時間詞、收束詞
    - 中文 fallback 使用硬編碼關鍵詞
    """

    def __init__(self, style_def=None, adapter=None):
        self.style_def = style_def
        self.adapter = adapter or {}
        self._threshold = 0.7
        self._lang = self.adapter.get("lang", "zh-TW")

    def check(self, text: str) -> StyleReport:
        """執行全部檢查，返回報告"""
        issues: List[StyleIssue] = []

        if not text:
            return StyleReport(score=1.0, issues=[], passes=True)

        has_style = self.style_def and not self.style_def.is_empty()

        # === 舊版規則（保留） ===
        if has_style:
            issues.extend(self._check_forbidden(text))

        issues.extend(self._check_repetition(text))
        issues.extend(self._check_ending_summary(text))

        # === V4 規則（有風格定義時啟用） ===
        if has_style:
            issues.extend(self._check_subject_ratio(text))
            issues.extend(self._check_sensory_shift(text))
            issues.extend(self._check_imagery_domains(text))
            issues.extend(self._check_temporal_distortion(text))

        # 計算分數
        base_score = 1.0
        penalty = min(len(issues) * 0.1, 0.5)
        score = max(base_score - penalty, 0.0)

        return StyleReport(
            score=score,
            issues=issues,
            passes=score >= self._threshold,
        )

    # === 語言感知輔助方法 ===

    def _get_sensory_keywords(self) -> Dict[str, List[str]]:
        """獲取感官關鍵詞：優先從 adapter，fallback 到硬編碼"""
        adapter_domains = self.adapter.get("sensory_domains", {})
        if adapter_domains:
            # adapter 用 domain 名作 key，值是關鍵詞列表
            # 直接使用 adapter 的感官域作為關鍵詞源
            return adapter_domains
        return SENSORY_KEYWORDS

    def _get_pronouns(self) -> List[str]:
        """獲取人稱代詞列表"""
        return _LANG_PRONOUNS.get(self._lang, _LANG_PRONOUNS["zh-TW"])

    def _get_temporal_keywords(self) -> Dict[str, List[str]]:
        """獲取時間扭曲關鍵詞"""
        if self._lang in ("zh-TW", "zh-CN"):
            return TEMPORAL_KEYWORDS
        return _LANG_TEMPORAL.get(self._lang, TEMPORAL_KEYWORDS)

    def _get_conclusion_keywords(self) -> List[str]:
        """獲取收束性結尾關鍵詞"""
        if self._lang in ("zh-TW", "zh-CN"):
            return CONCLUSION_KEYWORDS
        return _LANG_CONCLUSION.get(self._lang, CONCLUSION_KEYWORDS)

    def _get_sentence_endings_pattern(self) -> str:
        """獲取句末分割正則"""
        return _LANG_SENTENCE_ENDINGS.get(self._lang, r'[。！？\n]')

    def _get_forbidden_patterns(self) -> List[str]:
        """合併 style_def 和 adapter 的禁用模式"""
        patterns = []
        if self.style_def:
            patterns.extend(self.style_def.forbidden_patterns)
        patterns.extend(self.adapter.get("forbidden", []))
        return patterns

    # === V4 新規則 ===

    def _check_subject_ratio(self, text: str) -> List[StyleIssue]:
        """V4: 非人主語比例 >= 50%"""
        issues = []
        pattern = self._get_sentence_endings_pattern()
        sentences = re.split(pattern, text)
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 4]

        if len(sentences) < 3:
            return issues

        human_pronouns = self._get_pronouns()

        # 英文需要大小寫不敏感匹配
        case_insensitive = (self._lang == "en")

        human_subjects = 0
        non_human_subjects = 0

        for s in sentences:
            head = s[:15] if case_insensitive else s[:10]
            search_text = head.lower() if case_insensitive else head
            search_pronouns = [p.lower() for p in human_pronouns] if case_insensitive else human_pronouns

            # 英文用單詞邊界匹配，避免子串誤判
            if case_insensitive:
                has_human = any(
                    re.search(r'\b' + re.escape(p) + r'\b', search_text)
                    for p in search_pronouns
                )
            else:
                has_human = any(p in search_text for p in search_pronouns)

            if has_human:
                human_subjects += 1
            else:
                non_human_subjects += 1

        total = human_subjects + non_human_subjects
        if total == 0:
            return issues

        ratio = non_human_subjects / total
        if ratio < 0.5:
            issues.append(StyleIssue(
                rule="subject_ratio",
                location="全段",
                description=f"非人主語比例 {ratio:.0%}，低於 50%（人 {human_subjects} / 非人 {non_human_subjects}）",
            ))

        return issues

    def _check_sensory_shift(self, text: str) -> List[StyleIssue]:
        """V4: 至少 1 次感官通道轉移（從 adapter 或 fallback 讀取）"""
        issues = []
        sensory_kw = self._get_sensory_keywords()

        found_channels: Set[str] = set()
        for channel, keywords in sensory_kw.items():
            for kw in keywords:
                if kw in text:
                    found_channels.add(channel)
                    break

        if len(found_channels) < 2:
            issues.append(StyleIssue(
                rule="sensory_shift",
                location="全段",
                description=f"僅使用 {len(found_channels)} 個感官通道（需 >=2 並有轉移）",
            ))

        return issues

    def _check_imagery_domains(self, text: str) -> List[StyleIssue]:
        """V4: >=2 個意象域"""
        issues = []

        imagery_engine = {}
        if self.style_def and hasattr(self.style_def, 'imagery_engine'):
            imagery_engine = self.style_def.imagery_engine

        required_domains = imagery_engine.get("required_domains",
                                             ["light", "air", "boundary", "time"])
        min_domains = imagery_engine.get("min_domains", 2)

        # 中文意象域關鍵詞
        domain_keywords_zh = {
            "light": ["光", "影", "暗", "亮", "日", "月", "星", "照", "映", "燈"],
            "air": ["風", "氣", "空氣", "氣息", "呼吸", "飄", "浮", "散"],
            "boundary": ["門", "窗", "牆", "邊", "界", "線", "縫", "隔", "岸"],
            "time": ["時", "秒", "分", "刻", "瞬", "久", "遲", "早", "鐘"],
        }

        # 英文/日文意象域關鍵詞
        domain_keywords_en = {
            "light": ["light", "shadow", "dark", "bright", "sun", "moon", "star", "gleam", "glow"],
            "air": ["wind", "breath", "air", "float", "drift", "scatter", "breeze"],
            "boundary": ["door", "window", "wall", "edge", "border", "threshold", "shore"],
            "time": ["time", "moment", "instant", "second", "clock", "hour", "eternity"],
        }

        domain_keywords_ja = {
            "light": ["光", "影", "闇", "明", "日", "月", "星", "輝", "映"],
            "air": ["風", "息", "空気", "漂", "浮", "散"],
            "boundary": ["扉", "窓", "壁", "境", "界", "線", "岸"],
            "time": ["時", "瞬", "刻", "永遠", "間"],
        }

        if self._lang == "en":
            domain_kw = domain_keywords_en
        elif self._lang == "ja":
            domain_kw = domain_keywords_ja
        else:
            domain_kw = domain_keywords_zh

        covered = 0
        for domain in required_domains:
            keywords = domain_kw.get(domain, domain_keywords_zh.get(domain, []))
            if any(kw in text for kw in keywords):
                covered += 1

        if covered < min_domains and len(text) > 300:
            issues.append(StyleIssue(
                rule="imagery_domains",
                location="全段",
                description=f"僅覆蓋 {covered}/{len(required_domains)} 個意象域（需 >= {min_domains}）",
            ))

        return issues

    def _check_temporal_distortion(self, text: str) -> List[StyleIssue]:
        """V4: 必須包含時間扭曲效果"""
        issues = []

        temporal_kw = self._get_temporal_keywords()
        found_effects = []
        for effect, keywords in temporal_kw.items():
            for kw in keywords:
                if kw in text:
                    found_effects.append(effect)
                    break

        if not found_effects and len(text) > 200:
            issues.append(StyleIssue(
                rule="temporal_distortion",
                location="全段",
                description="缺少時間扭曲效果（delay/freeze/overlap）",
            ))

        return issues

    # === 舊版規則（保留，V5 加強） ===

    def _check_forbidden(self, text: str) -> List[StyleIssue]:
        """檢查禁用模式（合併 style_def + adapter）"""
        issues = []
        patterns = self._get_forbidden_patterns()
        for pattern in patterns:
            if pattern in text:
                idx = text.index(pattern)
                start = max(0, idx - 10)
                end = min(len(text), idx + len(pattern) + 10)
                issues.append(StyleIssue(
                    rule="forbidden_pattern",
                    location=text[start:end],
                    description=f"禁用模式「{pattern}」",
                ))
        return issues

    def _check_repetition(self, text: str) -> List[StyleIssue]:
        """檢查連續句式重複"""
        issues = []
        pattern = self._get_sentence_endings_pattern()
        sentences = re.split(pattern, text)
        sentences = [s.strip() for s in sentences if s.strip()]

        pattern_stems = []
        for s in sentences:
            stem = s[:6] if len(s) >= 6 else s
            pattern_stems.append(stem)

        consecutive = 1
        for i in range(1, len(pattern_stems)):
            if pattern_stems[i] == pattern_stems[i - 1]:
                consecutive += 1
                if consecutive >= 3:
                    issues.append(StyleIssue(
                        rule="repetition",
                        location=sentences[i][:30],
                        description=f"連續 {consecutive} 個相同句式開頭",
                    ))
            else:
                consecutive = 1

        return issues

    def _check_ending_summary(self, text: str) -> List[StyleIssue]:
        """V4/舊版: 檢查段末是否收束意義"""
        issues = []
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        conclusion_kw = self._get_conclusion_keywords()

        for para in paragraphs[-2:]:
            last_sentence = para.rstrip()[-30:] if len(para) > 30 else para
            for kw in conclusion_kw:
                if kw in last_sentence:
                    issues.append(StyleIssue(
                        rule="no_explicit_conclusion",
                        location=last_sentence,
                        description=f"段末收束性表達「{kw}」",
                    ))
                    break

        return issues
