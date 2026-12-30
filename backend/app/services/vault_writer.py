"""VaultWriter — 模擬結果寫回 Obsidian Vault

將 SQLite 中鎖定的敘事文本導出為 Markdown 文件，
寫入 Vault 的 `90_模擬輸出/` 目錄，可在 Obsidian 中直接閱讀。
"""

import os
from typing import Optional

from ..models.database import SessionLocal
from ..repositories.simulation_repository import SimulationRepository
from ..utils.logger import get_logger

logger = get_logger('storyforge.vault_writer')


class VaultWriter:
    """模擬結果導出到 Obsidian Vault"""

    def export_session(self, session_id: str, vault_path: str) -> str:
        """導出指定會話的所有輪次到 Vault

        Args:
            session_id: 模擬會話 ID
            vault_path: Vault 根目錄絕對路徑

        Returns:
            寫入的文件絕對路徑

        Raises:
            ValueError: 會話不存在
        """
        with SessionLocal() as db:
            repo = SimulationRepository(db)
            session = repo.get_session(session_id)
            if not session:
                raise ValueError(f"會話不存在: {session_id}")
            rounds = repo.get_all_rounds(session_id)

        md = self._build_markdown(session, rounds)

        output_dir = os.path.join(vault_path, "90_模擬輸出")
        os.makedirs(output_dir, exist_ok=True)
        filename = f"{session_id}.md"
        filepath = os.path.join(output_dir, filename)

        import tempfile
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=output_dir, delete=False) as f:
            f.write(md)
        os.replace(f.name, filepath)

        logger.info(f"已導出模擬會話 {session_id} 到 {filepath}（{len(rounds)} 輪）")
        return filepath

    def _build_markdown(self, session, rounds) -> str:
        """組裝 Markdown 文本（含 frontmatter + 各輪敘事）"""
        total_chars = sum(len(r.narrative_summary or '') for r in rounds)
        created = session.created_at.isoformat() if session.created_at else ''

        parts = [
            "---",
            "type: simulation_output",
            f"session_id: \"{session.id}\"",
            f"project_id: \"{session.project_id}\"",
            f"total_rounds: {len(rounds)}",
            f"total_chars: {total_chars}",
            f"created_at: \"{created}\"",
            "---",
            "",
            f"# 模擬輸出 — {session.id}",
            "",
            f"> 總輪次：{len(rounds)} | 總字數：{total_chars} | 建立時間：{created[:10] if created else 'N/A'}",
            "",
        ]

        for rnd in rounds:
            narrative = rnd.narrative_summary or ''
            char_count = len(narrative)

            # 嘗試從 scene_config 提取場景信息
            scene_info = ''
            if rnd.scene_config:
                import json
                try:
                    cfg = json.loads(rnd.scene_config) if isinstance(rnd.scene_config, str) else rnd.scene_config
                    scene = cfg.get('scene', cfg.get('location', ''))
                    focus = cfg.get('focus_character', cfg.get('character', ''))
                    if scene:
                        scene_info = f" | 場景: {scene}"
                    if focus:
                        scene_info += f" | 聚焦: {focus}"
                except (json.JSONDecodeError, AttributeError):
                    pass

            parts.append("---")
            parts.append("")
            parts.append(f"## 第{rnd.round_num}輪")
            parts.append(f"> 字數: {char_count}{scene_info}")
            parts.append("")
            if narrative:
                parts.append(narrative)
            else:
                parts.append("*（本輪無敘事文本）*")
            parts.append("")

        parts.append("---")
        parts.append("")
        parts.append("## 統計")
        parts.append("")
        parts.append(f"| 指標 | 數值 |")
        parts.append(f"|------|------|")
        parts.append(f"| 總字數 | {total_chars} |")
        parts.append(f"| 輪次 | {len(rounds)} |")
        parts.append(f"| 平均每輪 | {total_chars // len(rounds) if rounds else 0} |")

        return "\n".join(parts)
