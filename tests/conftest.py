"""Tests run in an isolated SAGA_HOME with mock media engines: no keys, no network, no cost."""
import os
import pathlib
import shutil
import tempfile

SRC = pathlib.Path(__file__).resolve().parent.parent
ROOT = pathlib.Path(tempfile.mkdtemp(prefix="saga_test_"))
shutil.copytree(SRC / "config", ROOT / "config")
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
