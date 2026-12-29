from flask import request, jsonify
from datetime import datetime
import asyncio
import logging

from ..services.cockpit.validator import LogicValidator

from . import cockpit_bp

logger = logging.getLogger(__name__)
validator = LogicValidator()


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


@cockpit_bp.route('/commit', methods=['POST'])
def commit_outline():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "No data provided"}), 400

    storyline_id = data.get('storyline_id')
    outline_text = data.get('outline_text')
    world_laws = data.get('world_laws', [])
    characters = data.get('characters', [])

    if not outline_text:
        return jsonify({"success": False, "error": "No outline text provided"}), 400

    result = _run_await(validator.validate_outline(
        outline=outline_text,
        world_laws=world_laws,
        characters=characters
    ))

    return jsonify({
        "success": True,
        "is_valid": result.is_valid,
        "errors": [
            {
                "error_type": e.error_type,
                "message": e.message,
                "suggestion": e.suggestion
            } for e in result.errors
        ]
    })
