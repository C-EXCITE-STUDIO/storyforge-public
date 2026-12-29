"""
Frontmatter 解析器
解析 Markdown 文件中的 YAML frontmatter，返回結構化數據
"""

from dataclasses import dataclass, field
from typing import Dict, Any

import yaml


@dataclass
class ParsedMarkdown:
    """解析結果"""
    metadata: Dict[str, Any] = field(default_factory=dict)
    content: str = ""
    raw_text: str = ""


def parse_frontmatter(text: str) -> ParsedMarkdown:
    """
    解析包含 YAML frontmatter 的 Markdown 文本。

    格式：
        ---
        key: value
        ---
        正文內容

    無 frontmatter 時 metadata = {}，content = 原始文本。
    """
    if not text:
        return ParsedMarkdown(raw_text=text)

    stripped = text.strip()

    # 檢查是否以 --- 開頭
    if not stripped.startswith('---'):
        return ParsedMarkdown(content=text, raw_text=text)

    # 找到閉合的 ---
    # 跳過開頭的 ---
    rest = stripped[3:]

    # 找到下一個 ---（必須在行首）
    close_idx = None
    for i, line in enumerate(rest.split('\n'), 1):
        if line.strip() == '---':
            close_idx = i
            break

    if close_idx is None:
        # 沒有閉合的 ---，當作普通文本
        return ParsedMarkdown(content=text, raw_text=text)

    # 提取 frontmatter 和正文
    lines = rest.split('\n')
    yaml_text = '\n'.join(lines[:close_idx - 1])
    content = '\n'.join(lines[close_idx:]).strip()

    # 解析 YAML
    metadata = {}
    if yaml_text.strip():
        try:
            metadata = yaml.safe_load(yaml_text) or {}
            if not isinstance(metadata, dict):
                metadata = {}
        except yaml.YAMLError:
            metadata = {}

    return ParsedMarkdown(
        metadata=metadata,
        content=content,
        raw_text=text,
    )
