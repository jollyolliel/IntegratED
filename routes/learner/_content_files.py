"""Skills-check media: the photos and recorded sounds an item shows or plays, served from the bucket."""

import mimetypes

from flask import abort

from helpers.storage import get_bucket
from routes.learner import learner_bp

#: Only these bucket folders are reachable here; everything else in the bucket (worksheets, backups) is not.
_PUBLIC_PREFIXES = ("content/images/skills/", "content/audio/")
_ALLOWED_TYPES = {"image/webp", "image/png", "image/jpeg", "audio/mpeg", "audio/mp4", "audio/ogg", "audio/wav"}


@learner_bp.route("/content-file/<path:key>")
def content_file(key: str):
    """Stream one skills-check photo or sound; 404 for any key outside the two content folders."""
    parts = key.split("/")
    if not key.startswith(_PUBLIC_PREFIXES) or ".." in parts or "" in parts or "\\" in key:
        abort(404)
    mimetype = mimetypes.guess_type(key)[0]
    if mimetype not in _ALLOWED_TYPES:
        abort(404)
    bucket = get_bucket()
    if not bucket.exists(key):
        abort(404)
    return bucket.send(key, mimetype)
