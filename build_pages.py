import json
import os
import shutil
import app as harkat_app

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(BASE_DIR, "docs")
STATIC_SRC = os.path.join(BASE_DIR, "static")
STATIC_DST = os.path.join(DOCS_DIR, "static")


def build():
    if os.path.exists(DOCS_DIR):
        shutil.rmtree(DOCS_DIR)
    os.makedirs(DOCS_DIR, exist_ok=True)
    shutil.copytree(STATIC_SRC, STATIC_DST)

    # Copy service worker to docs root and adapt shell URLs for subpath hosting
    sw_src = os.path.join(STATIC_SRC, "sw.js")
    if os.path.exists(sw_src):
        with open(sw_src, "r", encoding="utf-8") as f:
            sw_code = f.read()
        sw_code = sw_code.replace('"/",', '"./",').replace('"/static/', '"./static/')
        with open(os.path.join(DOCS_DIR, "sw.js"), "w", encoding="utf-8") as f:
            f.write(sw_code)

    # Make manifest paths relative for subpath hosting on GitHub Pages
    manifest_path = os.path.join(STATIC_DST, "manifest.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        manifest["start_url"] = "../"
        for icon in manifest.get("icons", []):
            if str(icon.get("src", "")).startswith("/static/"):
                icon["src"] = icon["src"].replace("/static/", "./")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)

    with harkat_app.app.test_client() as client:
        resp = client.get("/")
        assert resp.status_code == 200, f"Unexpected status {resp.status_code}"
        html = resp.get_data(as_text=True)

        poster_resp = client.get("/poster")
        assert poster_resp.status_code == 200, f"Unexpected poster status {poster_resp.status_code}"
        poster_html = poster_resp.get_data(as_text=True)

    # Make asset links relative for GitHub Pages subpath hosting
    html = html.replace('href="/static/', 'href="./static/')
    html = html.replace('src="/static/', 'src="./static/')
    html = html.replace('href="/poster"', 'href="./poster.html"')
    html = html.replace(
        "window.HARKAT_CATALOG =",
        "window.HARKAT_STATIC_MODE = true;\n    window.HARKAT_CATALOG =",
    )

    poster_html = poster_html.replace('href="/static/', 'href="./static/')
    poster_html = poster_html.replace('src="/static/', 'src="./static/')
    poster_html = poster_html.replace('href="/"', 'href="./"')

    assert 'href="/static/' not in html and 'src="/static/' not in html

    with open(os.path.join(DOCS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    with open(os.path.join(DOCS_DIR, "poster.html"), "w", encoding="utf-8") as f:
        f.write(poster_html)

    with open(os.path.join(DOCS_DIR, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")

    print(f"Static GitHub Pages build generated in {DOCS_DIR}")


if __name__ == "__main__":
    build()
