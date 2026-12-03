# WebComPy コントリビューションガイド

## はじめに

WebComPy は PyScript 上で動作する Python フロントエンドフレームワークです。
このプロジェクトでは AI エージェントを活用した開発を前提としています。
人間・AI エージェントを問わず、すべてのコントリビューターが同じワークフローで協業します。

**AI エージェントへ**: 技術的な詳細（コマンド、フレームワークの不変条件、ファイル→スペックマッピング、Git 規約）については [AGENTS.md](AGENTS.md)（英語）を参照してください。

---

## 開発環境のセットアップ

### 前提条件

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

### インストール

```bash
git clone https://github.com/kniwase/WebComPy.git
cd WebComPy
uv sync
```

このプロジェクトは [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/)
構成で、`packages/` 以下に4つのパッケージがあります:
- `packages/webcompy/` — コアブラウザランタイム（外部依存ゼロ）
- `packages/webcompy-server/` — サーバーサイドレンダリング
- `packages/webcompy-cli/` — CLIツール（開発サーバー、SSG、プロジェクト生成）
- `packages/webcompy-testing/` — テストユーティリティ

個別パッケージのwheelをビルドする場合（例: PyScript用）:

```bash
uv build --package webcompy
uv build --package webcompy-server
```

E2E テストに Playwright が必要な場合（任意）:

```bash
uv sync --group dev
uv run playwright install chromium
```

### クイックコマンド

```bash
uv run python -m webcompy start --dev --app docs_app.bootstrap:app     # 開発サーバー
uv run python -m webcompy generate --app docs_app.bootstrap:app         # 静的サイト生成
uv run ruff check .                                                   # リンター
uv run ruff format .                                                   # フォーマッター
uv run pyright                                                         # 型チェック
uv run python -m pytest tests/ --tb=short                             # ユニットテストのみ
scripts/run-e2e-tests.sh                                               # E2Eテスト (core + docs, prod + static)
```

コマンドの詳細は [AGENTS.md](AGENTS.md#commands-reference)（英語）を参照してください。

---

## 開発ワークフロー

WebComPy は [OpenSpec](https://github.com/fission-ai/openspec) によるスペック駆動開発を採用しています。
重要な変更は以下のライフサイクルに従います。

```
探索 → 提案 → 実装 → 仕様同期 → アーカイブ
```

### 探索（Explore）

問題の調査、アプローチの比較、要件の明確化を行います。

- [Discussions](https://github.com/kniwase/WebComPy/discussions) で質問する
- `openspec/specs/` 以下の既存スペックを確認する
- 関連する Discussion や PR を確認する
- `/opsx-explore`（OpenCode / Claude Code）または `/openspec-explore`（Antigravity / Claude Code）を実行する

### 提案（Propose）

変更提案を作成し、設計・スペック・タスクを定義します。

1. **変更に名前を付ける**: `<type>-<short-description>` 形式（例: `feat-list-reconciliation`）。
   タイプは `feat`、`fix`、`refactor`、`docs`、`chore`、`test`、`perf` のいずれかを使用します。
2. **アーティファクトを作成する**: OpenSpec スキルを使って `openspec/changes/<name>/` 配下に各ファイルを作成します。
   - `openspec-new-change` で変更用ディレクトリのひな形を作成
   - `openspec-propose` で各アーティファクトを順に作成（または `openspec-ff-change` で一括作成）
   - `proposal.md` — 背景・動機、スコープ、対象外（Non-goals）、既知の課題
   - `design.md` — 技術的アプローチと設計判断
   - `specs/` — 開発者視点での振る舞い定義
   - `tasks.md` — 実装タスク（各 2 時間以内の粒度）
3. **アーティファクトをコミットする**: コミットメッセージ規約（`<type>: <description>`）に従い、`git add` と `git commit` を実行します。

### 実装（Apply Changes）

`openspec-apply-change` スキルを使って提案のタスクを実装します。

- `tasks.md` の順にタスクを進め、1 タスク 1 コミットを目安にします
- すべてのタスクが完了すると、変更のステータスが `complete` になります
- プロポーザルと実装を 1 つの PR にまとめる場合、同じブランチ上で「仕様同期」より前に実装を行います
- プロポーザル単独 PR の場合、プロポーザル PR がマージされてから実装を開始します

### 仕様同期（Sync Specs）

実装 PR を提出する前（変更のステータスが `complete` になった後）に必ず実行します:

1. `openspec-sync-specs` で差分スペック（delta specs）を `openspec/changes/<name>/specs/` から
   メインスペック `openspec/specs/<capability>/spec.md` にマージします
2. `openspec/specs/` 配下の変更をコミットメッセージ規約に従ってコミットします

プロポーザル単独 PR では不要です（ステータスは `in-progress` のままにします）。

### アーカイブ（Archive）

実装 PR を提出する前（変更のステータスが `complete` になった後）に必ず実行します:

1. `openspec-archive-change` で変更ディレクトリを `openspec/changes/<name>/` から
   `openspec/changes/archive/YYYY-MM-DD-<name>/` に移動します
2. 移動をコミットメッセージ規約に従ってコミットします

完了済み（`complete`）の変更がアーカイブされていない場合、CI の `openspec-check` ジョブによってマージがブロックされます。PR 提出前に必ずアーカイブを完了してください。

プロポーザル単独 PR では不要です（ステータスは `in-progress` のままにします）。

PR 提出の具体的な手順については、**プルリクエストプロセス** セクションを参照してください。

### スペック記述ガイドライン

- **開発者またはエンドユーザーの視点**から記述します（内部実装の詳細ではなく利用側の視点）
- `## Purpose` で目的と解決する課題を説明します
- `## Requirements` に `### Requirement:` と `#### Scenario:` ブロックを `WHEN/THEN/AND` 形式で記述します
- クラス階層やメソッドシグネチャではなく、**外から観測できる振る舞い**を記述します
- ユーザー視点の挙動が変わらない内部リファクタリングでは、スペックの変更は不要です

---

## AI エージェントの活用

再利用可能なドメイン知識は `.agents/skills/`、スラッシュコマンドは `.agents/commands/` を唯一の正本（SSOT）として管理しています。権限サンドボックスが必要な場面向けに 2 つの薄いラッパーエージェント（`webcompy-reviewer`、`webcompy-inspector`）を用意していますが、サンドボックスが不要な場合はスキルを直接読み込んでください。

### 対応コーディングハーネス

| ハーネス | プロジェクトルール | スキル検出 | スラッシュコマンド | サンドボックス付きエージェント |
|---|---|---|---|---|
| **OpenCode** | `AGENTS.md` | `.agents/skills/`（ネイティブ） | `.opencode/commands/` → `.agents/commands/`（`/opsx-*`） | `.opencode/agents/*.md`（CI でも使用） |
| **Antigravity** | `AGENTS.md` | `.agents/skills/`（ネイティブ） | `/<skill-name>`（例: `/openspec-propose`、`/webcompy-review`） | 組み込みサブエージェント + スキル |
| **Claude Code** | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/` → `.agents/skills/` | `.claude/commands/` → `.agents/commands/`（`/opsx-*`、`/<skill-name>`） | `.claude/agents/*.md` |
| **Codex CLI / Cursor / Gemini CLI** | `AGENTS.md` | `.agents/skills/`（ネイティブ） | 各ハーネス標準またはスキル呼び出し | 各ハーネス固有 |

### 利用可能なスキルとエージェント

スキル（対応ハーネスが `description` に応じて自動で読み込みます。直接呼び出すことも可能です）:

| スキル | 用途 |
|---|---|
| `webcompy-review` | WebComPy 変更のスペック駆動コードレビュー |
| `webcompy-inspect` | `webcompy inspect` CLI によるブラウザ検証 |
| `webcompy-browser-development` | ブラウザサイドランタイム（reactive、elements、router、browser API） |
| `webcompy-server-development` | サーバーサイド（CLI、開発サーバー、SSG） |
| `webcompy-component-development` | UI コンポーネントと docs_app |
| `webcompy-docs-development` | docs_app のドキュメントサイト |
| `webcompy-local-ci` | ローカルでの lint / typecheck / ユニットテスト実行 |

エージェント（権限サンドボックス付き、対応スキルをロード）:

| エージェント | 責務 |
|---|---|
| `webcompy-reviewer` | OpenSpec スペックに基づく PR レビュー（CI は OpenCode で実行、ローカルの Claude Code は `.claude/agents/` を利用） |
| `webcompy-inspector` | `webcompy inspect` によるブラウザ検証（サブエージェント専用） |

### タスク委譲の例

```text
"リアクティブリストのリコンシリエーションを実装して"
→ webcompy-browser-development スキル

"CLI のヘルプテキストを更新して"
→ webcompy-server-development スキル

"プッシュ前に CI チェックを実行して"
→ webcompy-local-ci スキル

"この差分をスペックに対してレビューして"
→ webcompy-review スキル（サンドボックス付きで呼び出すなら webcompy-reviewer サブエージェント）
```

### AI エージェントとの言語について

- AI エージェントとのコミュニケーションは**日本語で問題ありません**
- AI エージェントは内部処理を英語で行いますが、日本語での指示を理解します
- コードや公式ドキュメントは英語です（AGENTS.md の言語ルールに従う）
- Discussions への投稿は英語・日本語のどちらでも構いません（PR のタイトル・本文は英語で記述します）

### レビューの仕組み

すべての PR は CI 通過後、CI 上の OpenCode `webcompy-reviewer` エージェントによってレビューされます。レビュアーは:

1. 変更ファイルをサブシステムごとに分類
2. 対応する OpenSpec スペックを参照
3. スペック違反、ロジックバグ、設計上の問題をチェック
4. 構造化されたレビューを PR に投稿

レビューの判定は `approved`（承認）または `changes_requested`（変更要求）です。
`changes_requested` の場合は対応するまでマージできません。

---

## 変更の作成

### ブランチモデル

このリポジトリは単一の常設開発ブランチと、ワークフロー管理のリリース用ポインタブランチで運用します（詳細は `openspec/specs/release-process/spec.md` を参照）：

- `main` — デフォルトの開発統合ブランチ。機能追加・修正・ドキュメント・リリース準備 PR（`chore/release-<version>`）はすべて `main` へマージします（Squash マージに対応しており、バックマージ PR は不要です）。Cloudflare Pages は `main` から `dev.webcompy.net` と PR プレビューをビルドします。
- `release` — リポジトリ全体の**最新安定リリース時点**を指すワークフロー管理ポインタブランチ。人間が `release` へ直接 PR を出すことはなく、安定版の PyPI 公開成功後に Release ワークフローが自動更新し、Cloudflare Pages が `webcompy.net` を自動ビルドします。
- `support/<major>.<minor>.x`（必要時のみ）— `main` に未リリースの破壊的変更が入っている状態で旧バージョンへ緊急パッチを出す場合のみタグから作成し、`hotfix/*` PR のみを受け付けます。

### ブランチ命名

```
<type>/<description>        # 例: feat/add-di-system, fix/reactive-update-order
chore/release-<version>     # main 向けリリース準備 PR（例: chore/release-0.0.14）
hotfix/<description>        # support/<major>.<minor>.x 向け緊急修正 PR
```

### コミットメッセージ

```
<type>: <description>

Co-Authored-By: <harness-name> <noreply@...>
```

タイプ: `feat`、`fix`、`refactor`、`docs`、`chore`、`test`、`style`、`perf`

AI アシストによるコミットでは、使用したコーディングハーネスの標準 `Co-Authored-By:` フッター（例: `opencode <noreply@opencode.ai>`、`Claude <noreply@anthropic.com>`、`Antigravity <noreply@google.com>`）を付与してください。人間のみのコミットでは省略可能です。

### コード規約

- Python 3.12+、型アノテーション必須
- `uv` によるパッケージ管理（`uv add` + `uv lock`）
- コード内コメント禁止（明示的に指示された場合を除く）
- コンポーネントクラスは `@component_template`、`@on_before_rendering` を使用
- リアクティブ状態のプリミティブは `openspec/specs/reactive/spec.md` と `openspec/specs/composables/spec.md` で規定

重要な不変条件（デュアル環境アーキテクチャ、DI スコープルール、リアクティブ契約など）については
[openspec/SPEC_INDEX.md](openspec/SPEC_INDEX.md#framework-invariants)（英語）を参照してください。

### テスト

ユニットテストと E2E テストは物理的に別のディレクトリに配置され、異なる
コマンドで実行します:

- ユニットテスト: `uv run python -m pytest tests/ --tb=short`（`tests/` 配下のみ実行）
- E2E テスト: `scripts/run-e2e-tests.sh`（正規のエントリポイント。`WEBCOMPY_RUN_E2E=1` を自動設定）
- 単一グループの E2E: `scripts/run-e2e-tests.sh <group-name>`
- E2E テストを直接実行（`uv run pytest e2e/` など）すると、環境変数
  `WEBCOMPY_RUN_E2E=1` 未設定時は `pytest.UsageError` で失敗します。
- E2E テストファイルを追加したら `scripts/run-e2e-tests.sh` のグループ定義と
  `.github/workflows/ci.yml` の両方を更新してください。

---

## プルリクエストプロセス

### PR 提出（Submit）

- **テンプレート**: `.github/PULL_REQUEST_TEMPLATE.md`（すべての PR で共通）
- **PR タイトルと本文の言語**: `AGENTS.md` の Language Rules に従い、PR のタイトルと本文（Description、Related Resources、チェックリストの説明など）は **必ず英語で** 作成してください。AI エージェントが PR を下書きする場合も、チャット上の使用言語にかかわらず英語で出力します。
- **PR タイトルのプレフィックス**によって CI の挙動が変わります:
  - `chore:` — コードチェック（lint、typecheck、test、E2E）をスキップし、CI は OpenSpec 検証と AI レビューのみを実行します。プロポーザル単独 PR に適しています。
  - `feat:`、`fix:`、`refactor:`、`docs:`、`chore:`、`test:`、`style:`、`perf:` — すべてのチェックを実行します。実装 PR に適しています。
- **PR の構成**（プロポーザル単独にするか、実装とまとめるか）は PR 作成時に判断します:
  - 大規模または議論が必要な変更 → `chore:` で先にプロポーザル PR を出し、マージ後に実装 PR を作成します
  - 小規模または単体で完結する変更 → プロポーザルと実装を 1 つの PR にまとめます
- **プロポーザル単独 PR の CI 挙動**: PR タイトルが `chore:` で始まりコード変更を含まない場合、lint・typecheck・test はスキップされ、OpenSpec 検証と AI レビューのみが実行されます。

### プッシュ前の確認

1. **ローカル CI チェック** — `webcompy-local-ci` スキルを使用（lint、typecheck、ユニットテスト）。公開 API、コアコンセプト、CLI オプション、または `docs_app/` を変更した場合は必要に応じて `docs_app/llms_preamble.md` を更新し、`python3 scripts/check_llms_docs.py` が通ることを確認してください
2. **コードレビュー** — `webcompy-review` スキルを使用（サンドボックス付きで呼び出す場合は `webcompy-reviewer` エージェント）

### PR のライフサイクル

1. `.github/PULL_REQUEST_TEMPLATE.md` を使って PR を作成します
2. CI がバリデーションとコードチェックを実行します（`chore:` PR はコードチェックをスキップ）
3. AI レビューが PR コメントとして結果を投稿します
4. レビュー指摘に対応します
5. すべてのチェックが通ったらマージします

### マージ条件

- すべての CI チェックを通過していること
- AI レビューによる承認を得ていること（または指摘への対応が完了していること）
- 完了済みで未アーカイブの OpenSpec 変更が残っていないこと（CI で確認）

---

## リリース

### バージョニング

公開する 4 パッケージ（`webcompy`、`webcompy-server`、`webcompy-cli`、`webcompy-testing`）は同一の PEP 440 バージョン（lockstep）を共有し、5 箇所のバージョン定義（各 `packages/*/pyproject.toml` の `[project].version` と `packages/webcompy/src/webcompy/_version.py`）および内部パッケージ間の `==<version>` 依存ピンを一致させます。安定版 `X.Y.Z` とプレリリース `X.Y.ZaN` / `X.Y.ZbN` / `X.Y.ZrcN` に対応し、メジャーバージョン `0` の間は破壊的変更でマイナーバージョンを上げます。

`scripts/bump_version.py` で全バージョン定義と内部依存ピンを一括更新・検証できます：

```bash
python3 scripts/bump_version.py 0.0.14                         # 明示指定（0.0.14rc1 等のプレリリースも可）
python3 scripts/bump_version.py --next patch                   # major|minor|patch|a|b|rc 増分
python3 scripts/bump_version.py --check --base-ref origin/main # バージョン・内部ピン・増加検証
python3 scripts/bump_version.py --list-changes                 # 最新 v* タグ以降の変更一覧（下書き補助）
```

バージョン更新後は必ず `uv lock` を実行し、更新された `uv.lock` をリリース PR に含めてください（CI で `uv lock --check` を検証します）。

### CHANGELOG ポリシー

`CHANGELOG.md` は Keep a Changelog 形式で管理し、リリースごとに日付付きセクション（`## [X.Y.Z] - YYYY-MM-DD`、新しい順）をリリース PR 内で追加します（機能 PR ごとの追記によるコンフリクトを回避するため）。`origin` に該当タグが未存在であることと、有効な日付付きセクションが存在することの 2 条件が公開ゲート（Release Intent Gate）になります。

### リリース手順

1. `main` から `chore/release-<version>` ブランチ（例: `chore/release-0.0.14` や `chore/release-0.0.14rc1`）を作成します。
2. `python3 scripts/bump_version.py <version>` と `uv lock` を実行し、`CHANGELOG.md` に `## [<version>] - YYYY-MM-DD` セクションを追記します。
3. `main` 向け PR を作成します。CI の `release-guards` がブランチ名、バージョン・内部ピン整合、`uv lock --check`、タグ未重複、`CHANGELOG.md` 厳格検証、および 4 パッケージの `uv build`＋クリーン環境スモークテスト（`scripts/verify_built_distributions.py`）をマージ前に検証します。
4. PR を `main` へマージすると `.github/workflows/release.yml` が最小権限の 4 ジョブ構成で自動実行されます：
   - `prepare-and-build`（`contents: read`）: Release Intent Gate 判定、4 パッケージのビルド＋スモークテスト、配布物 Artifact 保存
   - `publish-pypi`（`environment: release`, `id-token: write`）: OIDC Trusted Publishing による依存順公開（`webcompy` → `webcompy-server` → `webcompy-cli`, `webcompy-testing`）、`--check-url` によるファイル単位冪等性、PEP 740 Digital Attestations 付与
   - `finalize-release`（`contents: write`）: 注釈付きタグ `v<version>` の自動作成・push、**安定版のみ** `release` ポインタブランチ自動更新（Cloudflare Pages が `webcompy.net` を自動再ビルド）、Job Summary への CHANGELOG 抜粋・タグ・Artifact 案内出力
5. push された `v<version>` タグと Job Summary の内容をもとに、GitHub Release ページを手動で作成・公開します（ワークフローでは `gh release create` を実行しません）。

手動実行（`workflow_dispatch`）では次の 2 モードが利用できます：
- `testpypi-dry-run`: CI 作業ツリー上のみで一時バージョン `<version>.dev<run_number>` を付与し、`testpypi` 環境で TestPyPI へのビルド・スモーク・OIDC 公開を何度でもリハーサルできます（タグ・PyPI・`release` ブランチには一切影響しません）。
- `recover-release`: 一時障害からの復旧用に `main` / `support/*.x` 上で冪等な公開・タグ・ポインタ更新を再実行します。

### 初回リリース移行ランブック（手動設定）

本変更マージ後にメンテナが 1 度だけ行う外部設定（リポジトリ内に Cloudflare 設定ファイルや API トークンは置きません）：

1. GitHub の Deployment Environments として `release`（本番 PyPI 用）と `testpypi`（TestPyPI dry-run 用）を作成する。
2. PyPI 上で `webcompy-server`、`webcompy-cli`、`webcompy-testing` のドラフトプロジェクトを作成し、4 パッケージすべてに OIDC Trusted Publisher（`kniwase/WebComPy` / ワークフロー `release.yml` / 環境 `release`）を登録する。TestPyPI 側も同様に環境 `testpypi` で 4 パッケージ分を登録する。
3. 初期の `release` ブランチを `main` から作成し（`git push origin main:refs/heads/release`）、GitHub Ruleset で `release` に **削除禁止（Restrict deletions）** を設定する（`release` 向け PR は `ci.yml` の `release-guards` が自動で拒否します。なお push／force-push 制限を Ruleset で有効化すると標準の `GITHUB_TOKEN` はバイパスできず `release.yml` の更新が止まるため、push までロックする場合は専用の GitHub App バイパス設定が必要です）。
4. Cloudflare Pages 側で既存ビルドスクリプトを維持したまま 2 プロジェクト構成にする：
   - 新規プロジェクトを作成し、Production ブランチを `main`、ドメインを `dev.webcompy.net`、**Preview deployments を有効**（PR 作成検知・プレビュー維持）、環境変数 `WEBCOMPY_DOCS_VARIANT=dev`（Production / Preview 双方）を設定する。
   - 既存プロジェクト（`webcompy.net`）の Production ブランチを `main` → `release` へ切り替え、Preview deployments を無効化する（環境変数なし）。
   - `dev.webcompy.net` で開発版バナーと `<meta name="robots" content="noindex, nofollow">` が出力され、`webcompy.net` には一切出ないことを確認する。
5. `.github/workflows/release.yml` を `workflow_dispatch`（`mode=testpypi-dry-run`）で手動実行し、ビルド・スモーク・TestPyPI OIDC 公開の一連の流れを確認する。
6. 必要に応じて `0.0.14rc1`（`chore/release-0.0.14rc1` → `main`、`release` ブランチと `webcompy.net` は更新されない）で PyPI / PyScript 実機解決を確認したのち、初回自動リリース **`v0.0.14`** を `chore/release-0.0.14` → `main` で公開し、付与された `v0.0.14` タグから GitHub Release ページを手動作成する。

---

## バグ報告・機能要望・質問

このリポジトリでは GitHub Issues を無効化しています。バグ報告・機能要望・質問は
[GitHub Discussions](https://github.com/kniwase/WebComPy/discussions)
をご利用ください（投稿言語は英語・日本語のどちらでも構いません。テンプレート定義は
[.github/DISCUSSION_TEMPLATE/](.github/DISCUSSION_TEMPLATE/) にあります）。

- **バグ報告**（[`Bug Reports`](https://github.com/kniwase/WebComPy/discussions/new?category=bug-reports)）:
  環境（ブラウザ／サーバー）、バージョン、再現手順を明記してください。
- **機能要望・アイデア**（[`Ideas`](https://github.com/kniwase/WebComPy/discussions/new?category=ideas)）:
  解決したい課題と提案内容を記載してください。大きな機能追加は OpenSpec ワークフローに沿って進めます。
- **質問**（[`Q&A`](https://github.com/kniwase/WebComPy/discussions/new?category=q-a)）:
  使い方や環境構築、設計に関する質問を投稿してください。

---

## ヘルプ

- [Discussions](https://github.com/kniwase/WebComPy/discussions) — バグ報告、機能要望・アイデア、Q&A、お知らせ、事例紹介
- [WebComPy Docs](https://webcompy.net/) — フレームワークのドキュメントとデモ
