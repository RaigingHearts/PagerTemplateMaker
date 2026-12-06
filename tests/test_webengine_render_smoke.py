"""Hosted-runner smoke test for actual Qt WebEngine page rendering."""

import sys

import pytest
from PyQt5.QtCore import QUrl
from PyQt5.QtWebEngineWidgets import QWebEnginePage


def test_real_webengine_renders_html_css_japanese_and_relative_static_asset(
    qtbot, tmp_path
):
    """Exercise Chromium DOM/style/resource loading without a visible widget."""
    if sys.platform == "win32":
        pytest.skip(
            "QtWebEngine page initialization is unstable on the hosted "
            "Windows Server 2022 headless runner; retain this smoke test on Linux."
        )
    static_dir = tmp_path / "static"
    css_dir = static_dir / "css"
    image_dir = static_dir / "images"
    css_dir.mkdir(parents=True)
    image_dir.mkdir(parents=True)

    (css_dir / "style.css").write_text(
        "body { color: rgb(12, 34, 56); } "
        "#headline { font-size: 23px; }",
        encoding="utf-8",
    )
    (image_dir / "marker.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="9">'
        '<rect width="12" height="9" fill="#123456"/></svg>',
        encoding="utf-8",
    )
    html_file = tmp_path / "index.html"
    html_file.write_text(
        '<!doctype html><html><head><meta charset="utf-8">'
        '<link rel="stylesheet" href="static/css/style.css">'
        '</head><body><h1 id="headline">日本語プレビュー確認</h1>'
        '<img id="asset" src="static/images/marker.svg">'
        '</body></html>',
        encoding="utf-8",
    )

    page = QWebEnginePage()
    with qtbot.waitSignal(page.loadFinished, timeout=30000) as blocker:
        page.load(QUrl.fromLocalFile(str(html_file)))
    assert blocker.args == [True]

    results = []
    script = """
        (() => {
          const heading = document.getElementById('headline');
          const image = document.getElementById('asset');
          return {
            text: heading ? heading.textContent : null,
            color: heading ? getComputedStyle(heading).color : null,
            fontSize: heading ? getComputedStyle(heading).fontSize : null,
            imageComplete: !!image && image.complete,
            imageWidth: image ? image.naturalWidth : 0,
            imageHeight: image ? image.naturalHeight : 0
          };
        })()
    """
    page.runJavaScript(script, results.append)
    qtbot.waitUntil(lambda: bool(results), timeout=10000)

    rendered = results[0]
    assert rendered["text"] == "日本語プレビュー確認"
    assert rendered["color"] == "rgb(12, 34, 56)"
    assert rendered["fontSize"] == "23px"
    assert rendered["imageComplete"] is True
    assert rendered["imageWidth"] == 12
    assert rendered["imageHeight"] == 9
