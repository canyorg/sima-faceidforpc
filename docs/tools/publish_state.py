"""Puts one indicator state on screen: publish_state.py KEY LANGUAGE. Run as root."""
import pwd
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
from sima.messages import Messages  # noqa: E402
from sima.status import Status  # noqa: E402

key, language = sys.argv[1:]
Status("/run/sima").show(pwd.getpwuid(0).pw_name, key, Messages(language)(key))
