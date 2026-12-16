# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import subprocess
from html import escape
d=Path(__file__).resolve().parent
js=subprocess.check_output([str(d/"node_modules/.bin/esbuild"),"lae_pilot.mjs","--bundle","--format=iife",
                            "--platform=browser","--loader:.svg=text","--minify"],cwd=d,text=True)
assert "</script" not in js.lower()
page=(d/"lae_pilot.html").read_text().replace("/*__BUNDLE__*/",js)
license_paths = ("GPL-3.0.txt", "chess.js.txt", "zod.txt", "mcp-core.txt")
notices = "\n\n".join((d/"licenses"/name).read_text() for name in license_paths)
page = page.replace("</body>", "<details><summary>Código y licencias</summary>"
    '<p>Fuente: <a href="https://github.com/jmvargasdev/cloud-execution-engine/tree/cee/lae-native-pilot/web/cve" target="_blank" rel="noopener noreferrer">CVE en CEE</a>. '
    'Cburnett: Colin M. L. Burnett, GPL-2.0 o posterior; distribución del conjunto CVE bajo GPL-3.0 o posterior.</p>'
    '<pre style="white-space:pre-wrap">' + escape(notices) + "</pre></details></body>")
assert len(page.encode()) <= 950_000
(d.parent.parent/"cee/lae_widget.html").write_text(page,encoding="utf-8")
print("CVE wrapper bytes:",len(page.encode()))

from hashlib import sha256
print("CVE published bundle SHA-256:",sha256(page.encode("utf-8")).hexdigest())
