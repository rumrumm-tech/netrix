import xml.etree.ElementTree as ET
from pathlib import Path

I18N = Path(__file__).resolve().parents[2] / "src" / "netrix" / "data" / "i18n"


def test_turkish_catalogue_is_complete_and_compiled():
    ts = I18N / "netrix_tr.ts"
    messages = list(ET.parse(ts).iter("message"))
    assert messages, "no strings extracted"
    unfinished = [m.findtext("source") for m in messages
                  if m.find("translation").get("type") == "unfinished"
                  or not (m.findtext("translation") or "").strip()]
    assert unfinished == []
    qm = ts.with_suffix(".qm")
    assert qm.exists()
    assert qm.stat().st_mtime >= ts.stat().st_mtime - 1, "run: python tools/i18n.py --no-update"
