"""Puts the page, font and three.js into one file.   python build.py path/to/node_modules
Needs: npm install three@0.147.0 qrcode-generator@2.0.4 @fontsource-variable/geist"""
import base64, pathlib, sys
here, nm = pathlib.Path(__file__).parent, pathlib.Path(sys.argv[1])
read = lambda p: pathlib.Path(p).read_text(encoding="utf-8")
f = base64.b64encode((nm / "@fontsource-variable/geist/files/geist-latin-wght-normal.woff2").read_bytes()).decode()
font = "@font-face{font-family:'Geist';font-weight:100 900;src:url(data:font/woff2;base64,%s) format('woff2')}" % f
files = [nm / "three/build/three.min.js", nm / "qrcode-generator/dist/qrcode.js"] + [here / "src" / x for x in ("demo.js", "plan.js", "plant.js", "how.js", "app.js")]
tags = "\n".join("<script>\n" + read(p).replace("</script", "<\\/script") + "\n</script>" for p in files)
(here / "web").mkdir(exist_ok=True)
(here / "web/index.html").write_text(read(here / "src/page.html").replace("/*FONTS*/", font).replace("<!--LIBS-->", "<script>const CONTROLS=" + read(here / "src/controls.json").replace("<", "\\u003c") + "</script>\n" + tags), encoding="utf-8", newline="\n")
(here / "web/controls.json").write_text(read(here / "src/controls.json"), encoding="utf-8", newline="\n")
(here / "web/remote.html").write_text(read(here / "src/remote.html").replace("/*FONTS*/", font), encoding="utf-8", newline="\n")
print("built")
