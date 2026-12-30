from flask import request, jsonify
import json
import traceback
from . import simulation_bp
from ..config import Config
from ..utils.logger import get_logger
from ..models.database import SessionLocal, SimulationSessionDB, SimulationRoundDB, CausalNodeDB, CausalEdgeDB
from ..models.project import ProjectManager
from ..repositories.simulation_repository import SimulationRepository
from ..repositories.project_repository import ProjectRepository
from ..repositories.character_repository import CharacterRepository
from ..services.simulation_service import SimulationService
from ..services.narrative_coordinator import NarrativeCoordinator
from ..services.evolution_service import EvolutionService
from ..services.memory_engine import MemoryEngine
from ..services.agents.mutation import MutationAgent
import asyncio

logger = get_logger('storyforge.api.simulation')


def _run_await(coro):
    """安全地在同步上下文中執行 async coroutine。"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
        else:
            return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


def _convert_profile_to_bgm(profile: dict) -> dict:
    """CharacterProfile dict → CharacterAgent 需要的 bgm_profile dict"""
    return {
        "identity": profile.get("identity_core") or profile.get("archetype"),
        "archetype": profile.get("archetype"),
        "core_desire": profile.get("core_desire"),
        "core_fear": profile.get("core_fear"),
        "beliefs": profile.get("beliefs") or [],
        "long_term_goal": profile.get("long_term_goal") or "",
        "current_motive": profile.get("current_motive") or profile.get("core_desire"),
        "status": profile.get("current_status", "正常"),
        "traits": profile.get("dynamic_traits") or profile.get("pressure_responses") or [],
    }

def get_sim_service(db):
    sim_repo = SimulationRepository(db)
    proj_repo = ProjectRepository(db)
    char_repo = CharacterRepository(db)
    
    # 初始化 OpenAI Client (與 NarrativeCoordinator 共享)
    from openai import OpenAI
    client = OpenAI(api_key=Config.LLM_API_KEY, base_url=Config.LLM_BASE_URL)
    
    semaphore = asyncio.Semaphore(5)

    # --- 可選：注入我式文體風格引擎 ---
    style_engine = None
    try:
        from ..services.style import WoshiStyleEngine
        style_engine = WoshiStyleEngine()
        logger.info("WoshiStyleEngine 已注入 NarrativeCoordinator")
    except Exception as e:
        logger.info(f"WoshiStyleEngine 未啟用 ({e})，使用默認風格")

    coordinator = NarrativeCoordinator(None, semaphore, style_engine=style_engine)
    evolution = EvolutionService(char_repo, proj_repo, MutationAgent())
    memory = MemoryEngine()
    
    # --- [NEW] 初始化因果引擎 ---
    from ..services.causal_engine import CausalGraphEngine
    causal_engine = CausalGraphEngine(db, client)
    
    return SimulationService(sim_repo, proj_repo, char_repo, coordinator, evolution, memory, causal_engine)

@simulation_bp.route('/run', methods=['POST'])
def run_narrative_simulation():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "請求體不能為空"}), 400

        project_id = data.get('project_id', 'default_project')

        with SessionLocal() as db:
            service = get_sim_service(db)
            session_id = _run_await(service.run_simulation(project_id, data))

            return jsonify({
                "success": True,
                "data": {
                    "session_id": session_id,
                    "message": "模擬完成"
                }
            })

    except Exception as e:
        logger.error(f"敘事模擬失敗: {traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/interactive/init', methods=['POST'])
def init_interactive_simulation():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "請求體不能為空"}), 400

        project_id = data.get('project_id', 'default')

        with SessionLocal() as db:
            service = get_sim_service(db)
            session_id = _run_await(service.init_interactive_session(project_id, data))

            return jsonify({
                "success": True,
                "data": {
                    "session_id": session_id,
                    "message": "會話已初始化"
                }
            })

    except Exception as e:
        logger.error(f"初始化交互式模擬失敗: {traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/interactive/step', methods=['POST'])
def step_interactive_simulation():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "請求體不能為空"}), 400

        session_id = data.get('session_id')
        director_interventions = data.get('director_interventions', {})

        if not session_id:
            return jsonify({"success": False, "error": "session_id 必填"}), 400

        with SessionLocal() as db:
            service = get_sim_service(db)
            result = _run_await(service.step_interactive_round(session_id, director_interventions))

            return jsonify({"success": True, "data": result})

    except Exception as e:
        logger.error(f"執行單步模擬失敗: {traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/cockpit/sandbox', methods=['POST'])
def cockpit_sandbox():
    """
    駕駛艙沙盒：對一段文字進行即時邏輯校驗（不改變數據庫狀態）
    """
    try:
        data = request.get_json() or {}
        text = data.get('text', '')
        world_laws = data.get('world_laws', [])
        characters = data.get('characters', [])

        if not text:
            return jsonify({"success": False, "error": "請輸入校驗文字"}), 400

        from ..services.narrative_coordinator import NarrativeCoordinator
        # 獲取單例或新建 (這裡簡單新建)
        with SessionLocal() as db:
            service = get_sim_service(db)
            coordinator = service.coordinator

            # 使用導演 Agent 進行快速評估
            analysis = _run_await(coordinator.director.pitch_next_scene(
                current_world_rules=str(world_laws),
                active_characters=characters,
                world_states={},
                clocks={},
                foreshadowing=[],
                last_round_summary=text
            ))

            # 轉換為前端需要的錯誤/建議格式
            return jsonify({
                "success": True,
                "data": {
                    "analysis": analysis.get("pitch_title", "沙盒校驗完成"),
                    "suggestions": [analysis.get("focus_points", "邏輯基本自洽")],
                    "errors": [] # 如果有嚴重衝突可以在此擴展
                }
            })
    except Exception as e:
        logger.error(f"沙盒校驗失敗: {traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/analyze-narrative', methods=['POST'])
def analyze_narrative():
    try:
        data = request.get_json()
        if not data: return jsonify({"success": False, "error": "请求体不能为空"}), 400
        graph_id = data.get('graph_id')
        project_id = data.get('project_id', '')
        world_context = data.get('world_context', '')
        if not graph_id: return jsonify({"success": False, "error": "graph_id 必填"}), 400
        from ..services.narrative_agent import NarrativeAnalyzer
        analyzer = NarrativeAnalyzer(api_key=Config.LLM_API_KEY, base_url=Config.LLM_BASE_URL, model_name=Config.LLM_MODEL_NAME)
        result = _run_await(analyzer.analyze(graph_id=graph_id, world_context=world_context, project_id=project_id or None))
        return jsonify({"success": True, "data": result.to_dict()})
    except Exception as e:
        logger.error(f"故事分析失敗: {traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/multi-timeline/init', methods=['POST'])
def init_multi_timeline():
    """初始化多時間線會話"""
    try:
        data = request.get_json() or {}
        project_id = data.get('project_id', 'default')

        with SessionLocal() as db:
            service = get_sim_service(db)
            session_id = _run_await(service.init_interactive_session(project_id, data))
            return jsonify({"success": True, "data": {"session_id": session_id}})
    except Exception as e:
        logger.error(f"初始化多時間線失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/multi-timeline/step', methods=['POST'])
def step_multi_timeline():
    """多時間線步進演算 (通用方案暫調用單步)"""
    try:
        data = request.get_json() or {}
        session_id = data.get('session_id')
        if not session_id:
            return jsonify({"success": False, "error": "session_id is required"}), 400

        with SessionLocal() as db:
            service = get_sim_service(db)
            result = _run_await(service.step_interactive_round(session_id, data.get('director_interventions')))
            return jsonify({"success": True, "data": result})
    except Exception as e:
        logger.error(f"多時間線步進失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/multi-timeline/what-if', methods=['POST'])
def create_what_if():
    """創建 What-If 平行分歧點"""
    try:
        data = request.get_json() or {}
        session_id = data.get('session_id')
        parent_round = data.get('parent_round', 0)
        premise = data.get('branch_premise', '新的分支')

        if not session_id:
            return jsonify({"success": False, "error": "session_id is required"}), 400

        with SessionLocal() as db:
            service = get_sim_service(db)
            storyline_id = _run_await(service.create_what_if_branch(session_id, parent_round, premise))
            return jsonify({"success": True, "data": {"storyline_id": storyline_id}})
    except Exception as e:
        logger.error(f"創建 What-If 失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/multi-timeline/storylines/<session_id>', methods=['GET'])
def get_session_storylines(session_id: str):
    """獲取會話中所有的時間線/分歧點"""
    try:
        from ..models.database import StorylineDB
        with SessionLocal() as db:
            storylines = db.query(StorylineDB).filter_by(session_id=session_id).order_by(StorylineDB.created_at).all()
            return jsonify({
                "success": True,
                "data": [
                    {
                        "id": s.id,
                        "title": s.title,
                        "current_round": s.current_round_index,
                        "status": s.status,
                        "created_at": s.created_at.isoformat() if s.created_at else None
                    } for s in storylines
                ]
            })
    except Exception as e:
        logger.error(f"獲取故事線失敗: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/multi-timeline/step-storyline', methods=['POST'])
def step_specific_storyline():
    """針對特定故事線進行推演"""
    try:
        data = request.get_json() or {}
        storyline_id = data.get('storyline_id')
        if not storyline_id:
            return jsonify({"success": False, "error": "storyline_id is required"}), 400

        with SessionLocal() as db:
            service = get_sim_service(db)
            result = _run_await(service.step_storyline_round(storyline_id, data.get('director_interventions')))
            return jsonify({"success": True, "data": result})
    except Exception as e:
        logger.error(f"故事線步進失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/causal/<session_id>', methods=['GET'])
def get_causal_graph(session_id: str):
    try:
        with SessionLocal() as db:
            nodes = db.query(CausalNodeDB).filter_by(session_id=session_id).order_by(CausalNodeDB.round_num).all()
            edges = db.query(CausalEdgeDB).filter_by(session_id=session_id).all()

            return jsonify({
                "success": True,
                "data": {
                    "nodes": [{"id": n.id, "event_summary": n.event_summary, "round_num": n.round_num, "storyline_id": n.storyline_id, "causal_weight": n.causal_weight, "characters_involved": n.characters_involved or [], "source_type": n.source_type, "source_id": n.source_id} for n in nodes],
                    "edges": [{"id": e.id, "source_id": e.source_node_id, "target_id": e.target_node_id, "causal_type": e.causal_type, "strength": e.strength, "confidence": e.confidence, "description": e.description, "mechanism": e.mechanism, "crosses_storyline": e.crosses_storyline} for e in edges]
                }
            })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/readers/evaluate', methods=['POST'])
def evaluate_by_readers():
    try:
        from ..services.agents.reader import ReaderSimulationAgent
        
        data = request.get_json() or {}
        text = data.get('text', '')
        session_id = data.get('session_id')

        if not text and session_id:
            with SessionLocal() as db:
                rounds = db.query(SimulationRoundDB).filter_by(session_id=session_id).order_by(SimulationRoundDB.round_num).all()
                if rounds:
                    text = "\n\n".join([r.narrative_summary for r in rounds[-2:] if r.narrative_summary])

        if not text.strip():
            return jsonify({"success": False, "error": "需要提供評估文本或有效的 session_id"}), 400

        agent = ReaderSimulationAgent()
        try:
            results = asyncio.run(agent.simulate_readers(text))
        except RuntimeError:
            loop = asyncio.new_event_loop()
            results = loop.run_until_complete(agent.simulate_readers(text))
            loop.close()

        return jsonify({"success": True, "data": [r.model_dump() for r in results]})
    except Exception as e:
        logger.error(f"讀者評估失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/prism/init', methods=['POST'])
def init_prism_session():
    """初始化棱鏡推演會話"""
    try:
        data = request.get_json() or {}
        project_id = data.get('project_id', 'default')

        with SessionLocal() as db:
            service = get_sim_service(db)
            session_id = _run_await(service.init_interactive_session(project_id, data))
            return jsonify({"success": True, "data": {"session_id": session_id}})
    except Exception as e:
        logger.error(f"棱鏡 session 初始化失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/prism/step', methods=['POST'])
def step_prism_cycle():
    """執行棱鏡循環推演"""
    try:
        data = request.get_json() or {}
        session_id = data.get('session_id')
        if not session_id: return jsonify({"success": False, "error": "session_id is required"}), 400

        with SessionLocal() as db:
            service = get_sim_service(db)
            result = _run_await(service.step_interactive_round(session_id))
            return jsonify({"success": True, "data": result})
    except Exception as e:
        logger.error(f"棱鏡 cycle 失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


# --- 模擬歷史查詢 API ---

@simulation_bp.route('/sessions/<project_id>', methods=['GET'])
def get_project_sessions(project_id: str):
    """獲取項目的所有模擬會話列表"""
    try:
        with SessionLocal() as db:
            repo = SimulationRepository(db)
            sessions = repo.get_project_sessions(project_id)
            return jsonify({
                "success": True,
                "data": [{
                    "id": s.id,
                    "project_id": s.project_id,
                    "total_rounds": s.total_rounds,
                    "status": s.status,
                    "created_at": s.created_at.isoformat() if s.created_at else None
                } for s in sessions]
            })
    except Exception as e:
        logger.error(f"獲取模擬會話列表失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/rounds/<session_id>', methods=['GET'])
def get_session_rounds(session_id: str):
    """獲取會話的所有輪次（含敘事文本）"""
    try:
        with SessionLocal() as db:
            repo = SimulationRepository(db)
            rounds = repo.get_all_rounds(session_id)
            return jsonify({
                "success": True,
                "data": [{
                    "id": r.id,
                    "round_num": r.round_num,
                    "narrative": r.narrative_summary,
                    "scene_config": json.loads(r.scene_config) if r.scene_config else {},
                    "actions": json.loads(r.actions) if r.actions else [],
                    "tension_change": r.tension_change,
                } for r in rounds]
            })
    except Exception as e:
        logger.error(f"獲取模擬輪次失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@simulation_bp.route('/export', methods=['POST'])
def export_simulation():
    """導出模擬會話到 Obsidian Vault"""
    try:
        data = request.get_json() or {}
        session_id = data.get('session_id')
        project_id = data.get('project_id')
        if not session_id or not project_id:
            return jsonify({"success": False, "error": "session_id 和 project_id 必填"}), 400

        project = ProjectManager.get_project(project_id)
        if not project or not project.vault_path:
            return jsonify({"success": False, "error": "項目未連結 Vault，請先在數據源頁面連結 Vault"}), 400

        with SessionLocal() as db:
            session = SimulationRepository(db).get_session(session_id)
            if not session or session.project_id != project_id:
                return jsonify(success=False, error="找不到此專案的推演會話"), 404

        from ..services.vault_writer import VaultWriter
        writer = VaultWriter()
        filepath = writer.export_session(session_id, project.vault_path)
        return jsonify({"success": True, "data": {"filepath": filepath}})
    except Exception as e:
        logger.error(f"導出模擬到 Vault 失敗: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500
