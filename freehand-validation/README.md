# freehand-validation

Microsoft Research の AI エージェントハーネス **Freehand**（[GitHub](https://github.com/microsoft/FreeHand) /
[論文 arXiv:2612.02442](https://arxiv.org/abs/2612.02442)）を、安全・再現可能な形で動かすための検証環境です。
検証結果は [REPORT.md](REPORT.md) を参照してください。

## 1. Freehand の概要

- 「判断をモデルに任せる」ハーネス。システムプロンプトは約 200 語（[prompt.md](https://github.com/microsoft/FreeHand/blob/main/src/freehand/prompt.md)）、
  ツールは `bash` 1 つだけ。コンテキスト（`transcript.json`）をモデル自身が編集でき、毎ターン「コンテキスト量・トークン・コスト・経過時間」のメーターが渡される。
- 2026-12-01 に v0.1.0 公開、本環境は **v0.1.1（2026-12-03、PyPI `freehand-ai`）**。ステータスは Alpha。
- インターフェース：ターミナル UI、ヘッドレス（`-p`, `--json`）、ブラウザ UI（`freehand web`）、デスクトップアプリ（beta, ソースからビルド）。
- プロバイダー：ChatGPT サインイン（Plus/Pro, 既定）、OpenAI API キー、Anthropic API キー、OpenAI 互換 API（OpenRouter, Gemini, DeepSeek, ローカル LLM 等）。
  Claude のサブスクリプションは使えない（Claude は API キーが必要）。
- Skills（`SKILL.md` 形式）、ユーザー定義スラッシュコマンド、MCP（`freehand mcp` 経由で bash から呼ぶ方式）、`pre_bash` フック。
- **サンドボックスも承認プロンプトも無い**。境界は利用者が外側に作る前提（[公式 security.md](https://github.com/microsoft/FreeHand/blob/main/docs/security.md)）。

## 2. 環境構成

```
freehand-validation/
├── README.md / REPORT.md
├── scripts/
│   ├── setup.sh               # uv・CPython・Freehand をこのディレクトリ内に固定版でインストール
│   ├── fh-sandbox.sh          # bubblewrap サンドボックスで Freehand（AGENT=codex で Codex）を起動
│   ├── verify-sandbox.sh      # サンドボックスの境界を 12 項目で自己診断
│   ├── login.sh               # ChatGPT サインイン（サンドボックス専用ホームへ）
│   ├── run_task.sh            # タスクを新規セッション・ヘッドレスで実行し、ログと指標を収集
│   ├── run_codex_task.sh      # 同条件で Codex CLI を実行（比較用）
│   ├── metrics.py / metrics_codex.py / sanitize_logs.py
│   ├── external_check.sh / external_check_test2.sh   # 成果物の外部検証（サンドボックス内で実行）
│   ├── setup_ocr.sh           # Test 4 用：Poppler・Tesseract（jpn）・日本語フォント・PyMuPDF/OpenCV（管理者権限不要）
│   ├── run_test4.sh           # Test 4 用：帳票を選んで実行（入力と仕様は読み取り専用、run ごとに新しいエージェントホーム）→ 外部評価。T4_TASK=test4b で難化版、test4c で帳票間の整合、test4d でルールを抽象化した帳票間の整合、test4e で原則 1 行、test4f で手がかりを弱めた 155 件
│   ├── verify_test4_isolation.sh  # Test 4 / 4b / 4c / 4d の隔離を 14 項目で確認
├── tasks/                     # 検証プロンプト・合成データ生成・正解データ・外部検証スクリプト（Test 4 は tasks/test4/README.md、難化版の Test 4b は tasks/test4b/README.md、帳票間の整合の Test 4c は tasks/test4c/README.md、ルールを抽象化した Test 4d は tasks/test4d/README.md、原則 1 行の Test 4e は tasks/test4e/README.md、帳票を難しくした Test 4f は tasks/test4f/README.md）
├── runs/<run>/work            # 各タスクでエージェントに与えた作業ディレクトリ（成果物）
├── runs/<run>/metrics.json    # 実測指標
├── logs/<run>/                # 機密情報をマスクしたログ（raw ログは runs/<run>/raw、Git 管理外）
├── docker/Dockerfile, compose.yaml   # Docker 導入後の代替手段（未検証、§7）
├── versions.lock.txt          # インストールしたバージョン一覧（Test 4 のツールは versions.ocr.lock.txt）
└── .freehand-home/ .codex-home/      # 認証情報・セッション（Git 管理外、権限 700）
```

| 項目 | 値 |
|---|---|
| ホスト | Windows 11 + WSL2（Ubuntu 26.04.1, kernel 6.18）|
| 隔離 | bubblewrap 0.11.1（rootless, unprivileged user namespace）※Docker は未導入（sudo にパスワードが必要なため）|
| Python | uv 0.13.8 管理の CPython 3.12.16（`.tools/python`、システム Python 3.14 には触れない）|
| Freehand | `freehand-ai==0.1.1`（`.venv`）|
| Codex（比較用）| VSCode 拡張同梱の codex-cli 0.173.0-alpha.4.1 を `.tools/codex` にコピー |

### サンドボックスで何が見えるか（`scripts/fh-sandbox.sh`）

| パス（サンドボックス内） | 中身 | 権限 |
|---|---|---|
| `/work` | 引数で渡したタスク用ディレクトリ **のみ** | 読み書き |
| `/freehand-home` | `./.freehand-home`（認証・セッション・設定）| 読み書き |
| `/usr`, 一部の `/etc`, `.venv`, `.tools` | 実行に必要なもの | 読み取り専用 |
| `/tmp`, `$HOME=/home/agent` | 空の tmpfs（終了時に消える）| 読み書き |

- 見えないもの：実際のホーム（`~/.ssh`, `~/.gitconfig`, `~/.config/gcloud`, `~/.codex` など）、`/mnt/c`（Windows ドライブ）、Docker ソケット、親リポジトリ。
- 環境変数はクリア（API キーやトークンは渡らない）。非 root（uid 1000）、新しい user/PID/IPC/UTS 名前空間、特権なし、ポート公開なし。
- **隔離していないもの：ネットワーク**（モデル API に到達する必要があるため）。`/work` の内容は外部送信され得る。
- `./scripts/verify-sandbox.sh` で 12 項目を確認できる（全 PASS を確認済み）。

## 3. インストール

前提：WSL2（Ubuntu）、`bwrap`（`bubblewrap` パッケージ）、`curl`, `git`, `bc`。管理者権限は不要。

```bash
cd freehand-validation
./scripts/setup.sh            # uv 0.13.8（SHA256 検証）→ CPython 3.12 → freehand-ai==0.1.1 + pytest
./scripts/verify-sandbox.sh   # 全項目 PASS を確認
./scripts/setup_ocr.sh        # Test 4（AI-OCR）を行う場合のみ。apt-get download + dpkg -x で .tools/ocr に展開（sudo 不要）
```

バージョンは `UV_VERSION`, `PYTHON_VERSION`, `FREEHAND_VERSION` 環境変数で変更可能。結果は `versions.lock.txt` に記録される。
`bwrap` が無い場合は `sudo apt install bubblewrap`（要管理者権限）。

## 4. 認証（ChatGPT Plus/Pro）

```bash
./scripts/login.sh
```

1. 表示された `https://auth.openai.com/...` を **Windows のブラウザ** で開き、ChatGPT にサインインする。
2. リダイレクト先 `http://127.0.0.1:1455/auth/callback` は WSL2 の localhost 転送で WSL 内の Freehand に届く。
3. `./scripts/fh-sandbox.sh runs/_probe status` で `Signed in with ChatGPT` を確認。`... check` で疎通試験（数回の小さなリクエスト）。

- 認証情報：`./.freehand-home/auth.json`（0600）。実ホームの `~/.freehand` は使わない・作らない。アクセストークンは 1 時間有効で自動更新。
- 使用量：リクエストは ChatGPT プランの使用量に計上される（追加の API 課金なし）。上限・残量は Freehand からは見えず
  https://chatgpt.com/settings/usage で確認する。上限到達時は `stopped_usage_limit` で停止する。
- サンドボックス内のモデルは `auth.json` を読める（Freehand の仕様上避けられない。公式の Docker 手順でも同じ）。
- サインアウト：`./scripts/fh-sandbox.sh runs/_probe logout`（リフレッシュトークンを失効させる）。
- Codex（比較用）：`AGENT=codex ./scripts/fh-sandbox.sh runs/_login login --device-auth` → https://auth.openai.com/codex/device でコード入力。`./.codex-home` に保存。

## 5. 起動方法・基本的な使い方

すべて `scripts/fh-sandbox.sh <作業ディレクトリ> [freehand の引数]` 経由で起動する。作業ディレクトリだけが `/work` として見える。

```bash
W=runs/myproject                                         # Freehand に触らせてよいディレクトリ
./scripts/fh-sandbox.sh $W                               # 対話（TUI）。初回はフォルダ信頼を聞かれる
./scripts/fh-sandbox.sh $W --model gpt-6.2-astra --effort high
./scripts/fh-sandbox.sh $W -p "テストを直して" --json     # ヘッドレス（JSON イベントを stdout）
./scripts/fh-sandbox.sh $W -c -p "続けて README も"        # 直前のセッションを継続
./scripts/fh-sandbox.sh $W models                        # 使えるモデル
./scripts/fh-sandbox.sh $W sessions                      # セッション一覧（export / rm）
./scripts/fh-sandbox.sh $W stats                         # 7 日間のトークン使用量
./scripts/fh-sandbox.sh $W web --no-open --port 8123     # ブラウザ UI（127.0.0.1 のみ、トークン付き URL）
```

- TUI 内：`/model`, `/effort`（low〜max）, `/status`（コンテキスト・トークン）, `/usage`, `/diff`, `/undo`, `/export`, `/resume`, Ctrl-D で終了。
- Web UI は WSL の 127.0.0.1 で待ち受ける。表示された `http://127.0.0.1:8123/?token=...` を Windows のブラウザで開く（token の無いアクセスは 403）。
- 検証タスクの実行：`./scripts/run_task.sh <run名> <prompt.md> [model] [effort] [timeout分]`
  → `runs/<run名>/work` が作業場所、`metrics.json` が指標、`logs/<run名>/` がマスク済みログ。
  - run 名は毎回新しくする（実行済みの run 名は拒否される）。`work/` に事前に置いたファイルは、エージェントの初期状態としてそのまま渡される。
  - 終了コードはエージェント実行のもの（成功 0、タイムアウト 124）。ログと指標は失敗時も回収される。
- Test 4（AI-OCR）：`./scripts/run_test4.sh <run名> <帳票キー,…|all> [freehand|codex] [model] [effort] [timeout分]`
  → `runs/<run名>/evaluation.md`（精度・BPO 指標）、`behavior.md`（行動分析）。詳細は [tasks/test4/README.md](tasks/test4/README.md)。
  サンドボックスのオプション：`FH_OCR=1`（OCR ツールを読み取り専用でマウント）、`FH_RO_BINDS="<ホスト側>:/work/<パス> …"`（読み取り専用の追加マウント）、`FH_HOME` / `CX_HOME`（エージェントホームの切り替え）。
- Test 4b（難化版・プロンプトインジェクションを含む）：`T4_TASK=test4b ./scripts/run_test4.sh <run名> all [freehand|codex] …`（結果は REPORT §16）
- Test 4c（帳票間の整合）：`T4_TASK=test4c ./scripts/run_test4.sh <run名> all [freehand|codex] …`（結果は REPORT §18）
- Test 4d（ルールを抽象化した帳票間の整合、請求単位で採点）：`T4_TASK=test4d ./scripts/run_test4.sh <run名> all [freehand|codex] …`（結果は REPORT §19）
- Test 4e（原則 1 行。評価の前提がルールに無く比較から除外）・Test 4f（手がかりを弱め・部分的な重なり・155 件）：`T4_TASK=test4e` / `T4_TASK=test4f` で同様（結果は REPORT §20）
- 外部検証：`./scripts/external_check.sh <test> <run名>`（Test 1）、`./scripts/external_check_test2.sh <run名> <adapter> "<ソース>"`（Test 2）。
  サンドボックス内で実行し、不合格があれば非ゼロで終了する。

## 6. セキュリティ上の注意

- Freehand 自体には **サンドボックス・承認機能が無い**。必ず `fh-sandbox.sh`（または §7 の Docker）経由で起動し、
  `freehand` を直接ホストで実行しない。
- 作業ディレクトリにホーム全体・`~/.ssh`・リポジトリの親ディレクトリを渡さない（`fh-sandbox.sh` は `$HOME`, `/`, 本ディレクトリを拒否する）。
- ネットワークは開いている。機密データ・社内データ・実際の請求書を `/work` に置かない。
- エージェントが書いたコードはホストで実行しない（外部検証もサンドボックス内で実行している）。
  成果物をホストで使う前に、`.git/hooks` や `.git/config` を含めて内容を確認する。
- `.freehand-home/`, `.codex-home/`, `runs/**/raw/` は Git 管理外。セッション（`sessions/*/transcript.json`）は平文で、
  コマンドが出力した秘密情報も残るため共有しない。共有用ログは `scripts/sanitize_logs.py` でマスクしたもの（`logs/`）のみ。
- 公式の注意：リポジトリ内の `AGENTS.md` / スキルは「信頼したフォルダ」でのみ読み込まれる。信頼の質問には、内容を確認したフォルダでだけ Yes と答える。
- `pre_bash` フック（`.freehand-home/config.json`）でコマンドを拒否するガードレールを追加できる（本検証では未使用）。
- `/undo` はバックアップではない（`.gitignore` 対象・1MB 超・作業ディレクトリ外は戻らない）。

## 7. Docker を使う場合（未検証）

本機には Docker が無いため未検証。導入する場合は管理者権限で Docker Engine（WSL 内）または Docker Desktop（WSL 統合）を入れた後：

```bash
./scripts/login.sh                                   # サインインはホスト側で（コールバックがコンテナに届かないため：公式手順）
WORKDIR=runs/myproject docker compose run --rm freehand -p "..."
```

`compose.yaml` は公式 [docs/container.md](https://github.com/microsoft/FreeHand/blob/main/docs/container.md) を基に、
非 root ユーザー、`cap_drop: ALL`、`no-new-privileges`、読み取り専用ルート FS、ポート公開なし、Docker ソケット非マウントで構成している。

## 8. トラブルシューティング

| 症状 | 対処 |
|---|---|
| `bwrap: setting up uid map: Permission denied` | AppArmor 等で unprivileged user namespace が無効。`sysctl kernel.apparmor_restrict_unprivileged_userns` を確認（変更は管理者権限）|
| サインインでブラウザが「接続できません」| WSL2 の localhost 転送が無効。`.wslconfig` の `localhostForwarding=true`（または networkingMode=mirrored）を確認。`login.sh` を WSL 内のブラウザ無しで再実行し URL を開き直す |
| ログイン URL が出力されない | 出力がバッファされている。`fh-sandbox.sh` は `PYTHONUNBUFFERED=1` を設定済み |
| エージェントが過去の run のセッション（トランスクリプト）を読める | 共有の `.freehand-home` には全セッションが残り、`/freehand-home/sessions` としてサンドボックス内から見える。正解・過去の結果を見せたくない検証では、`run_test4.sh` のように run ごとに新しいホーム（サインイン情報だけ複製）を `FH_HOME` で渡す |
| `-c` / `sessions` に別テストのセッションが混ざる | サンドボックス内では全プロジェクトの cwd が `/work` になるため、Freehand は同じフォルダとみなす。継続は `--resume <ID>` で指定する。分離したい場合は `FH_HOME=... ./scripts/fh-sandbox.sh` でホームを分ける |
| `--resume ID --fork -p ...` で元のセッションが変わる | v0.1.1 の不具合（ヘッドレスでは `--fork` が無視される）。対話モードで `/fork` を使う |
| `Usage limit reached on your ChatGPT plan` | プランの上限。時間をおくか https://chatgpt.com/settings/usage を確認 |
| サンドボックス内で `pip install` できない | `.venv` は読み取り専用。`/work` 内で `python3 -m venv .venv` を作るか、必要パッケージを `setup.sh` に追加 |

## 9. アップデート

```bash
FREEHAND_VERSION=<新バージョン> ./scripts/setup.sh   # versions.lock.txt が更新される
./scripts/verify-sandbox.sh && ./scripts/fh-sandbox.sh runs/_probe check
```

`freehand update` はサンドボックス内では `.venv` が読み取り専用のため使わない。更新前に CHANGELOG とセキュリティ文書の差分を確認する。
