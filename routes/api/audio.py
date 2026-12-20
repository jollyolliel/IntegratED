"""`POST /api/audio`: the stored clip of some words, or a 404. Any signed-in role.

The body is JSON: `{"text": "Which is the cat?"}`, or `{"ipa": "s"}` for a bare sound. The clip is
looked up as `helpers.audio_cache` names it, and never generated here. It is the signed-in twin of
`GET /audio/speak?text=…`: the words stay out of URLs and logs. The page keeps the bytes it fetched
(`window.ReadAloud`), so a page of audio buttons asks once per text, not once per tap; the blueprint
has its own limit, higher than the rest of `/api`, for the page that opens with many buttons.
"""

from flask import Blueprint, request
from flask_login import login_required

from extensions import limiter
from helpers import audio_cache
from routes.api import api_bp

audio_api = Blueprint("audio_api", __name__)
limiter.limit("240 per minute")(audio_api)


@audio_api.post("/audio")
@login_required
def api_audio():
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    return audio_cache.lookup(text=body.get("text"), ipa=body.get("ipa"))


api_bp.register_blueprint(audio_api)
