import importlib.util, pathlib
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

def load():
    spec = importlib.util.spec_from_file_location("site_bundle", ROOT / "tools" / "site_bundle.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def test_every_site_file_is_bundled():
    mod = load()
    files = mod.collect_files()
    site = ROOT / "docs" / "bank" / "site"
    on_disk = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    assert set(files) == on_disk
    for key in ("index.html", "app.js", "app.css", "banque.js", "sources.js", "studio.js", "editor.js"):
        assert key in files, key

def test_binary_is_base64_and_text_is_inline(tmp_path):
    mod = load()
    (tmp_path / "a.js").write_text("let a=1;", encoding="utf-8")
    (tmp_path / "f.woff2").write_bytes(b"\x00\x01")
    files = mod.collect_files(tmp_path)
    assert files["a.js"] == {"type": "text/javascript; charset=utf-8", "body": "let a=1;"}
    assert files["f.woff2"] == {"type": "font/woff2", "b64": "AAE="}

def test_unknown_type_is_rejected(tmp_path):
    mod = load()
    (tmp_path / "x.exe").write_bytes(b"MZ")
    with pytest.raises(SystemExit):
        mod.collect_files(tmp_path)
