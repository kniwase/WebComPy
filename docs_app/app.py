import os

from webcompy.app import WebComPyApp, WebComPyAppConfig

from .layout import DocsRoot
from .router import router


def create_docs_app(*, is_dev: bool | None = None) -> WebComPyApp:
    resolved_is_dev = os.environ.get("WEBCOMPY_DOCS_VARIANT", "") == "dev" if is_dev is None else is_dev
    meta: dict[str, dict[str, str]] = {
        "charset": {
            "charset": "utf-8",
        },
        "viewport": {
            "name": "viewport",
            "content": "width=device-width, initial-scale=1.0",
        },
        "description": {
            "name": "description",
            "content": "WebComPy is Python frontend framework on Browser",
        },
        "keywords": {
            "name": "keywords",
            "content": "python,framework,browser,frontend,client-side",
        },
    }
    if resolved_is_dev:
        meta["robots"] = {
            "name": "robots",
            "content": "noindex, nofollow",
        }
    else:
        meta["google-site-verification"] = {
            "name": "google-site-verification",
            "content": "qRIOGfRioPW7wInrUcunEcZZICOQK1VGZgsP-mlGicA",
        }

    docs_app = WebComPyApp(
        root_component=DocsRoot,
        router=router,
        config=WebComPyAppConfig(base_url="/", plugins=["docs_app.plugins:ErudaPlugin"]),
    )
    docs_app.set_html_attr("lang", "en")
    docs_app.set_head(
        {
            "title": "WebComPy - Python Frontend Framework",
            "meta": meta,
            "link": [
                {
                    "rel": "icon",
                    "href": "/favicon.ico",
                },
                {
                    "rel": "stylesheet",
                    "href": "/styles/components.css",
                },
                {
                    "rel": "stylesheet",
                    "href": "/_webcompy-ui/prose.css",
                },
                {
                    "rel": "alternate",
                    "type": "text/markdown",
                    "href": "/llms.txt",
                    "title": "LLM Documentation Index",
                },
            ],
        }
    )
    return docs_app


app = create_docs_app()
