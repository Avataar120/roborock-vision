"""Photo of a detected object, as large as possible."""

import logging
from typing import Any

from roborock.exceptions import RoborockException

_LOGGER = logging.getLogger(__name__)


async def read_photo(trait: Any, name: str) -> bytes:
    """Return the full image when possible, otherwise the thumbnail."""
    try:
        # Uses internal parts of python-roborock: if an update moves them, only the
        # full size is lost.
        from .full_photo import read_full_photo

        return await read_full_photo(trait, name)
    except (ImportError, AttributeError, TypeError, RoborockException) as err:
        _LOGGER.debug("No full photo (%s), using the thumbnail", type(err).__name__)
    return (await trait.get_photo(name)).image_content
