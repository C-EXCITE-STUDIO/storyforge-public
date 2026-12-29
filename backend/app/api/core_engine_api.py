import json
import uuid
import asyncio
import traceback
from flask import request, Response, stream_with_context
from . import core_engine_bp
from ..services.drafting_service import DraftingService
from ..services.schemas.story_models import AuthorIntent
from ..utils.logger import get_logger
from ..models.database import SessionLocal, StoryProjectDB, SceneNodeDB

logger = get_logger('storyforge.api.core_engine')


def _run_async_gen_to_sync(async_gen):
    """將 async generator 轉為 sync generator，供 stream_with_context 使用。"""
    loop = asyncio.new_event_loop()
    try:
        gen = async_gen.__aiter__()
        while True:
            try:
                coro = gen.__anext__()
                # __anext__ 返回 coroutine，用 await 獲取結果
                item = loop.run_until_complete(_await_anext(coro))
                yield item
            except StopAsyncIteration:
                break
    finally:
        loop.close()


async def _await_anext(coro):
    """Helper: await the __anext__ coroutine and return the value."""
    return await coro


@core_engine_bp.route('/scene/start', methods=['POST'])
def start_scene():
    """
    階段 1：初始化推演並生成初稿
    """
    data = request.get_json()
    if not data:
        return {"success": False, "error": "缺少請求體"}, 400

    project_id = data.get('project_id')
    world_rules = data.get('world_rules', '')
    characters = data.get('characters', [])
    base_context = data.get('base_context', '')
    intent_data = data.get('author_intent', {})
    chaos_level = data.get('chaos_level', 0.5)

    if not project_id:
        return {"success": False, "error": "缺少 project_id"}, 400

    try:
        author_intent = AuthorIntent(
            theme=intent_data.get('theme', ''),
            tone=intent_data.get('tone', ''),
            must_include=intent_data.get('must_include', [])
        )
    except Exception as e:
        return {"success": False, "error": f"作者意圖格式錯誤: {str(e)}"}, 400

    service = DraftingService()

    def generate():
        async def _async_gen():
            try:
                async for event in service.generate_initial_draft_stream(
                    project_id, base_context, author_intent, characters, float(chaos_level)
                ):
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except Exception as e:
                logger.error(f"初稿生成異常: {traceback.format_exc()}")
                yield f"data: {json.dumps({'step': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

        for chunk in _run_async_gen_to_sync(_async_gen()):
            yield chunk

    return Response(stream_with_context(generate()), mimetype='text/event-stream')


@core_engine_bp.route('/scene/iterate', methods=['POST'])
def iterate_scene():
    """
    階段 2：根據反饋執行單次迭代
    """
    data = request.get_json()
    if not data or not data.get('scene_id'):
        return {"success": False, "error": "缺少 scene_id"}, 400

    scene_id = data.get('scene_id')
    human_feedback = data.get('human_feedback', '')
    force_complete = data.get('force_complete', False)

    service = DraftingService()

    def generate():
        async def _async_gen():
            try:
                async for event in service.run_iteration_stream(scene_id, human_feedback, force_complete):
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except Exception as e:
                logger.error(f"迭代異常: {traceback.format_exc()}")
                yield f"data: {json.dumps({'step': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

        for chunk in _run_async_gen_to_sync(_async_gen()):
            yield chunk

    return Response(stream_with_context(generate()), mimetype='text/event-stream')
