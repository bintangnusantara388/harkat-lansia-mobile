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

    with harkat_app.app.test_client() as client:
        resp = client.get("/")
        resp.raise_for_status if hasattr(resp, "raise_for_status") else None
        assert resp.status_code == 200, f"Unexpected status {resp.status_code}"
        html = resp.get_data(as_text=True)

    # Make asset links relative for GitHub Pages subpath hosting
    html = html.replace('href="/static/', 'href="./static/')
    html = html.replace('src="/static/', 'src="./static/')
    html = html.replace(
        "window.HARKAT_CATALOG =",
        "window.HARKAT_STATIC_MODE = true;\n    window.HARKAT_CATALOG =",
    )

    with open(os.path.join(DOCS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    with open(os.path.join(DOCS_DIR, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")

    print(f"Static GitHub Pages build generated in {DOCS_DIR}")


if __name__ == "__main__":
    build()
