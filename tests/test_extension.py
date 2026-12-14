"""The Chrome extension (extension/) ships the same first stage as the site and the study page."""

import json
from pathlib import Path

EXT = Path("extension")
STUDY = Path("web/study")


def test_manifest_is_valid_mv3_with_narrow_permissions():
    m = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    assert m["manifest_version"] == 3
    assert set(m["permissions"]) == {"storage", "contextMenus", "activeTab", "scripting"}
    assert "host_permissions" not in m  # no blanket access to every site
    for script in m["content_scripts"]:
        assert all(u.startswith("https://") and not u.startswith("https://*") for u in script["matches"])
    for size, path in m["icons"].items():
        assert (EXT / path).is_file(), size


def test_same_detector_and_model_as_the_site():
    assert (EXT / "gozcu.js").read_bytes() == (STUDY / "gozcu.js").read_bytes()
    assert (EXT / "model.json").read_bytes() == (STUDY / "model.json").read_bytes()


def test_no_network_calls_in_the_extension():
    """Texts never leave the device: the only fetch is the bundled model."""
    for name in ("background.js", "content.js", "popup.js"):
        src = (EXT / name).read_text(encoding="utf-8")
        assert "XMLHttpRequest" not in src and "sendBeacon" not in src and "WebSocket" not in src
        for line in src.splitlines():
            if "fetch(" in line:
                assert "chrome.runtime.getURL(\"model.json\")" in line


def test_locales_have_the_same_keys():
    tr = json.loads((EXT / "_locales/tr/messages.json").read_text(encoding="utf-8"))
    en = json.loads((EXT / "_locales/en/messages.json").read_text(encoding="utf-8"))
    assert tr.keys() == en.keys()


def test_store_limits():
    """The Chrome Web Store refuses a name over 75 or a description over 132 characters."""
    for lang in ("tr", "en"):
        msgs = json.loads((EXT / f"_locales/{lang}/messages.json").read_text(encoding="utf-8"))
        assert len(msgs["name"]["message"]) <= 75, lang
        assert len(msgs["description"]["message"]) <= 132, lang
