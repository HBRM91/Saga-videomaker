import pathlib, shutil, subprocess
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_site_logic_node_tests_pass():
    files = sorted(str(p) for p in (ROOT / "tests" / "js").glob("*.test.js"))
    assert files
    r = subprocess.run(["node", "--test", *files], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1500:]
