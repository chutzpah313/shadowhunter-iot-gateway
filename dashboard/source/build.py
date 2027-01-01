"""Puts the page, fonts and libraries into single files.   python build.py path/to/node_modules
Needs: npm install three@0.147.0 qrcode-generator@2.0.4 @fontsource/ibm-plex-sans"""
import base64, pathlib, sys
here, nm = pathlib.Path(__file__).parent, pathlib.Path(sys.argv[1])
read = lambda p: pathlib.Path(p).read_text(encoding="utf-8")
font = lambda w: "@font-face{font-family:'IBM Plex Sans';font-weight:%d;src:url(data:font/woff2;base64,%s) format('woff2')}" % (w, base64.b64encode((nm / f"@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-{w}-normal.woff2").read_bytes()).decode())
fonts = "\n".join(font(w) for w in (400, 500, 600))
scripts = [nm / "three/build/three.min.js", nm / "three/examples/js/controls/OrbitControls.js", nm / "qrcode-generator/dist/qrcode.js"]
scripts += [here / "src" / f for f in ("board.js", "net.js", "demo.js", "map.js", "scene.js", "app.js")]
tags = "\n".join("<script>\n" + read(p).replace("</script", "<\\/script") + "\n</script>" for p in scripts)
(here / "web").mkdir(exist_ok=True)
(here / "web/index.html").write_text(read(here / "src/page.html").replace("/*FONTS*/", fonts).replace("<!--LIBS-->", tags), encoding="utf-8", newline="\n")
(here / "web/remote.html").write_text(read(here / "src/remote.html").replace("/*FONTS*/", fonts), encoding="utf-8", newline="\n")
print("built")
