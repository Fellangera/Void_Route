import logging
import os
import re
import subprocess
from typing import Optional

from common.process import WIN_CREATE_NO_WINDOW

logger = logging.getLogger("VoidRoute.Engine")


def get_local_version(binary_path: str) -> Optional[str]:
    if not binary_path or not os.path.isfile(binary_path):
        return None
    try:
        result = subprocess.run(
            [binary_path, "version"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=10, creationflags=WIN_CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Could not read version of %s: %s", binary_path, exc)
        return None
    match = re.search(r"(\d+\.\d+\.\d+)", result.stdout.decode(errors="ignore"))
    return match.group(1) if match else None
