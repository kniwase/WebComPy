# WebComPy

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md)
[![ja](https://img.shields.io/badge/lang-ja-green.svg)](README.ja.md)

## WebComPy とは

[WebComPy](https://github.com/kniwase/WebComPy) は、[Pyodide](https://pyodide.org/) を使ってブラウザ上で動作するローカルファースト志向の Python フロントエンドフレームワークです。コンポーネント、ルーティング、状態管理、データ層をすべて Python で記述でき、標準 Python のツールを使って同じコードベースをインタラクティブな静的サイト（SSG）、CDN 版 Pyodide を使う単一 HTML ファイル、または SSR / ASGI アプリとして配信できます。現在は `0.0.x` の開発段階です。

### 機能

- **同一コア上の 2 つの記述スタイル** — 宣言的 DSL（`@define_component()`、`webcompy.elements`、`with reactive_view:`）と命令的ビルダー（`webcompy.flow`、`@define_flow_component()`、`FlowUI`）が共通のリアクティブコア上で相互運用
- **細粒度リアクティビティ** — `Signal`、`Computed`、`ReactiveList`、`ReactiveDict` が状態変化に応じて該当する DOM だけを更新
- **スコープ付き CSS と UI ツールキット** — `webcompy.css.StyleSheet`、ライト / ダーク対応のテーマ・デザイントークン、データテーブル、インラインエディタ、SVG チャート、`Figure` / MathML、パラメータフォーム、チャット UI、`CodeBlock`、オーバーレイなどを備えたファーストパーティのコンポーネント群
- **ビルトインルーター** — `Router` / `SubRouter` による History / Hash モード、パスパラメータ、ナビゲーションガード、遅延ロード
- **隔離 Web Workers** — `WebWorker`、`WorkerPoolExecutor`、Worker 単位の依存パッケージ分離、P2P `MessageChannel` 通信
- **ローカルファーストのデータ層とストレージ** — `webcompy.data`、`SqliteWorkerConnection`、`webcompy.files`、`use_indexed_db`、`QueryContract` / `MutationContract` / `StreamingQueryContract`、SWR キャッシュに加え、`webcompy-server` に CPython 向け `webcompy_server.data` を同梱
- **柔軟な配信形式** — `generate --single-file` による CDN 版 Pyodide の単一 HTML 出力、静的サイト生成（SSG）、`--standalone` によるローカルアセット同梱（オフライン配信）、SSR / `prebuild` ASGI 統合、PWA
- **非同期・通信・DI・プラグイン** — `async` ライフサイクルフック、`AsyncResult`、HTTP / SSE / WebSocket / JSON-RPC クライアント、`provide()` / `inject()`、`WebComPyPlugin`
- **テスト・検査・型情報** — ブラウザ不要の `TestRenderer`（`webcompy-testing`）、ヘッドレス Chromium を使う `inspect` CLI（`webcompy-cli`）、`.pyi` 型スタブ

## はじめ方

### ブラウザでライブデモを試す

ローカルに何もインストールせず、ブラウザ上で動作を試せます。

- [ローカル SQLite 分析デモ](https://webcompy.net/documents/examples/local-sqlite-analytics)
- [Flow UI ガイド・デモ](https://webcompy.net/documents/basic/flow-ui)
- [Flow UI チュートリアル（指標ダッシュボード）](https://webcompy.net/documents/guides/flow-layout-and-metrics)
- [データテーブル・エディタ UI](https://webcompy.net/documents/ui/data)
- [チャート・サイエンス UI](https://webcompy.net/documents/ui/charts-and-science)
- [ToDo サンプル（宣言的 DSL）](https://webcompy.net/documents/examples/todo)

### CLI で開発する

**uv（推奨）**

```bash
uv init my-project && cd my-project
uv add webcompy-cli
uv run webcompy run app.py                       # 単一スクリプトをホットリロード付きで起動
uv run webcompy generate app.py --single-file    # 単一の ./app.html（CDN 版 Pyodide）を出力
uv run webcompy init                             # プロジェクト構成を作成
uv run webcompy start --dev                      # ホットリロード付きでプロジェクトの開発サーバーを起動
uv run webcompy generate                         # 静的サイトを生成
uv run webcompy generate --single-file           # CDN 版 Pyodide を使う単一の index.html を出力
```

**poetry**

```bash
poetry new my-project && cd my-project
poetry add webcompy-cli
poetry run webcompy run app.py                       # 単一スクリプトをホットリロード付きで起動
poetry run webcompy generate app.py --single-file    # 単一の ./app.html（CDN 版 Pyodide）を出力
poetry run webcompy init                             # プロジェクト構成を作成
poetry run webcompy start --dev                      # ホットリロード付きでプロジェクトの開発サーバーを起動
poetry run webcompy generate                         # 静的サイトを生成
poetry run webcompy generate --single-file           # CDN 版 Pyodide を使う単一の index.html を出力
```

**pip**

```bash
mkdir my-project && cd my-project
pip install webcompy-cli
webcompy run app.py                       # 単一スクリプトをホットリロード付きで起動
webcompy generate app.py --single-file    # 単一の ./app.html（CDN 版 Pyodide）を出力
webcompy init                             # プロジェクト構成を作成
webcompy start --dev                      # ホットリロード付きでプロジェクトの開発サーバーを起動
webcompy generate                         # 静的サイトを生成
webcompy generate --single-file           # CDN 版 Pyodide を使う単一の index.html を出力
```

単一スクリプトでは PEP 723 の `# /// script` ブロックによる `dependencies` や `[tool.webcompy]` 設定も利用できます。`python -m webcompy` も同じコマンドのエイリアスとして引き続き利用可能です。

WebComPy は Pyodide 上で動作するため、同じく Pyodide を基盤とする PyScript にパッケージとして追加すれば、CLI なしの単一 HTML でも `app.run()` を試せます（[Standalone HTML with PyScript (no CLI)](https://webcompy.net/documents/getting-started/installation#standalone-html-with-pyscript-no-cli)・英語）。

### テスト

```bash
pip install webcompy-testing
```

## ドキュメントとデモ

- [webcompy.net](https://webcompy.net/)
  - [ドキュメント](https://webcompy.net/documents/)
  - [What is WebComPy](https://webcompy.net/documents/getting-started/what-is-webcompy) / [Why WebComPy](https://webcompy.net/documents/getting-started/why-webcompy)
  - [Flow UI ガイド](https://webcompy.net/documents/basic/flow-ui)
  - [データ層・キャッシュガイド](https://webcompy.net/documents/advanced/data-contracts-and-cache) / [ローカル SQLite・同期ガイド](https://webcompy.net/documents/advanced/local-sqlite-and-sync)
  - [ライブサンプル（ToDo）](https://webcompy.net/documents/examples/todo) / [ローカル SQLite 分析デモ](https://webcompy.net/documents/examples/local-sqlite-analytics)
  - [LLM 向けドキュメント目次 (`llms.txt`)](https://webcompy.net/llms.txt) — インデックスのみ / 単一ファイルバンドル: [軽量バンドル (`llms-small.txt`)](https://webcompy.net/llms-small.txt)・[全文バンドル (`llms-full.txt`)](https://webcompy.net/llms-full.txt)
  - [ソースコード](https://github.com/kniwase/WebComPy/tree/main/docs_app/)

## サンプルコード

```python
import uuid

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import DOMEvent, DomNodeRef, button, div, input_, label, li, p, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, use_reactive_dict, use_state


class ToDoItemStyles(StyleSheet):
    root = {
        "li": {
            "color": "#2d8fdd",
            "border-left": "solid 6px #2d8fdd",
            "background": "#f1f8ff",
            "line-height": "1.5",
            "margin": "5px",
            "padding": "5px",
            "list-style-type": "none",
        }
    }


@define_component(cls=ToDoItemStyles.root)
def ToDoItem(context: ComponentContext[dict]):
    input_ref = DomNodeRef()

    def on_change_state(_: DOMEvent):
        context.props["done"].value = input_ref.checked

    with reactive_view:
        return li[
            label[
                input_(
                    type="checkbox",
                    on_change=on_change_state,
                    ref=input_ref,
                )
            ],
            " ",
            span(
                style="text-decoration: line-through;" if context.props["done"].value else ""
            )[context.props["title"]],
        ]


@define_component()
def TodoApp(_: ComponentContext[None]):
    input_ref = DomNodeRef()
    data = use_reactive_dict(
        lambda: {
            str(uuid.uuid4()): {
                "title": use_state(lambda: "Try WebComPy"),
                "done": use_state(lambda: False),
            },
            str(uuid.uuid4()): {
                "title": use_state(lambda: "Create WebComPy project"),
                "done": use_state(lambda: False),
            },
        }
    )

    def append_item(_: DOMEvent):
        title = input_ref.value
        if title:
            data[str(uuid.uuid4())] = {
                "title": Signal(title),
                "done": Signal(False),
            }
        input_ref.value = ""

    def remove_done_items(_: DOMEvent):
        keys_to_remove = [k for k, v in data.value.items() if v["done"].value]
        for k in keys_to_remove:
            del data[k]

    with reactive_view:
        return div[
            p[
                "Title: ",
                input_(ref=input_ref),
                button(on_click=append_item)["Add ToDo"],
                button(on_click=remove_done_items)["Remove Done Items"],
            ],
            ul[[ToDoItem(key=k, title=v["title"], done=v["done"]) for k, v in data.items()]],
        ]


app = WebComPyApp(root_component=TodoApp)
```

トップダウンで書きたい場合は、同じコンポーネントモデル上で命令的な Flow UI ビルダーも使えます。

```python
from webcompy.flow import FlowUI, define_flow_component


@define_flow_component()
def GreetingPanel(ui: FlowUI) -> None:
    ui.heading("Hello Flow UI!", level=1)
    name = ui.text_input(placeholder="Your name")
    ui.text(name)
```

## コントリビューション

開発ワークフロー、AI エージェントの使い方、PR プロセスについては [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) を参照してください。
コマンドや技術規約の詳細は [AGENTS.md](AGENTS.md)（英語）を参照してください。

## ライセンス

このプロジェクトは MIT ライセンスで公開されています。詳細は [LICENSE.txt](LICENSE.txt) を参照してください。
