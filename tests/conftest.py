"""Tests run in an isolated SAGA_HOME with mock media engines: no keys, no network, no cost."""
import os
import pathlib
import shutil
import tempfile

SRC = pathlib.Path(__file__).resolve().parent.parent
ROOT = pathlib.Path(tempfile.mkdtemp(prefix="saga_test_"))
shutil.copytree(SRC / "config", ROOT / "config")
# The shipped config is avatar-free for EVERY series (tests/test_avatar_free.py checks the real file). The legacy talking-head
# code paths (avatar scenes, lip-sync jobs) are still supported, so the other tests run them on a copy where only `reflexe` stays avatar-free.
import re  # noqa: E402
_sp = ROOT / "config" / "series.yaml"
_blocks = re.split(r"(?m)^(?=  [a-z_]+:\n)", _sp.read_text(encoding="utf-8"))
_sp.write_text("".join(b if b.startswith("  reflexe:") else b.replace("    avatar: none\n", "    avatar: allowed\n") for b in _blocks), encoding="utf-8")
(ROOT / "assets").symlink_to(SRC / "assets")
os.environ["SAGA_HOME"] = str(ROOT)
os.environ["SAGA_MOCK"] = "1"
os.environ.pop("SAGA_LLM", None)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def clean_output():
    from saga import config
    shutil.rmtree(config.OUTPUT_DIR, ignore_errors=True)
    shutil.rmtree(config.DATA_DIR, ignore_errors=True)
    shutil.rmtree(config.CACHE_DIR, ignore_errors=True)
    yield
