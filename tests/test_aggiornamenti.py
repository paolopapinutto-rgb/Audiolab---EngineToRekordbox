import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from engine2rb import aggiornamenti as a


def test_scelta(monkeypatch):
    monkeypatch.setattr(a, "__version__", "0.9")
    url = f"https://github.com/{a.DEPOSITO}/releases/download/v0.10/{a.pacchetto()}"
    r = {"tag_name": "v0.10", "assets": [{"name": a.pacchetto(), "browser_download_url": url}]}
    assert a.scegli(r) == ("0.10", url)
    r["assets"][0]["browser_download_url"] = "https://altro.example/x.zip"
    assert a.scegli(r) == ("0.10", a.PAGINA)
    assert a.scegli({"tag_name": "v0.9"}) is None and a.scegli({"tag_name": "v0.8.5"}) is None
