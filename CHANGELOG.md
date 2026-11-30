# Changelog

利用者に影響する主な変更を記録します。
既存の履歴は Git のコミットと `pyproject.toml` のバージョン変更から整理しました。
日付は各バージョンが記録されたコミットの日付であり、公開日を保証するものではありません。
各バージョンの項目には、次のバージョン更新までの変更を含めています。
`Unreleased` は、最新のバージョン更新後の変更です。

## [Unreleased]

### Added

- `correct` コマンドを追加しました。保存した文字起こしの固有名詞・人名・製品名・専門用語と、その表記の誤りを、生成AIで単語単位に直します。生成AIが返す置換は、元の文字列がそのセグメントにあることを確かめてから当て、言い回しは直しません。`--context-file`（繰り返し可）で用語集や議題などの参考テキストを渡せます。`suggest-phrases` で候補を作って `phrase_list` で文字起こしし直す流れは手間がかかり、`phrase_list` はAzureでしか使えず、関係ない箇所まで補完されることがあったためです。
- 直しても `transcript_*.jsonl` は音声認識の元の文のまま残し、`.md`・`.txt`・`.srt` を直した内容で作り直します。変換ログ `transcript_*.corrections.json` に、実行ごとの接続先・モデル・参考テキスト・置換・退けた置換を残し、manifestに新しいハッシュとともに記録します。`correct --revert` で元のファイルに戻せ、`--redo` で元のJSONLから直し直せます。生成した後に手で編集した文字起こしは、直すことも戻すこともしません。manifest schema は 4 のままです。
- `transcribe --correct` で、文字起こしの後に続けて直せます。接続先と参考テキストは文字起こしの前に確かめます。`pull` では、source に `correction`（`context_files` を書ける）を書くと、新しい文字起こしを直します。直すのに失敗しても文字起こしはそのまま残し、結果の `correction_failures_count` に数えて終了コード `2` を返します。

### Changed

- 生成AIの接続先を、このCLIの設定の `genai_profiles` に書くようにしました（設定の非互換変更）。tkn-genai-bridge の設定ファイル `~/.tkn/genai_bridge/config.yaml` は読まず、検証した接続先を Bridge の `Runtime` に直接渡します。このCLIを入れるだけで `correct`・`suggest-phrases` を使え、Bridge を別に入れて設定する手順は要りません。ほかの tkn 系 CLI（tkn_doc_summarizer など）と同じ作りにそろえるための変更です。組み込みの接続先は `codex-default`・`claude-default`・`copilot-default`・`antigravity-default` です。後の設定ファイルは、同じ名前の接続先に項目ごとに重ねます。`cli.executable` の相対パスは、それを書いた設定ファイルのフォルダを基準にします。接続先の誤りは、生成の前に、項目の場所とエラーの種類だけを示すerrorにします（値は表示しません）。
- 接続先を `generation.genai_profile` で直接選ぶようにしました。`generation.active_profile` と `generation.profiles`（中の `bridge_profile` を含む）はなくなりました。`generation.genai_profile: <genai_profilesの名前>` に書き換えてください。Bridge の設定で `codex-default` などの中身を変えていた場合や、組み込みにない名前を使っていた場合は、その接続先を `genai_profiles` に写してください。`genai_profiles` にない名前はerrorになり、ほかの接続先に切り替えません。
- 設定schemaを `5.0.0` にし、文字起こしprofileの書き方を変えました（設定の非互換変更）。使うprofileは、`transcription.active.mode` と `transcription.active.profile` に分けず、`transcription.profile: local/NAME`（または `cloud/NAME`）の1つで書きます。`--profile` と `sources.<name>.profile` と同じ書き方です。別々の設定ファイルが `mode` と `profile` を片方ずつ上書きして、ない組み合わせになることがなくなります。profileの定義は、`transcription.local.profiles`・`transcription.cloud.profiles` から `transcription_profiles.local`・`transcription_profiles.cloud` に移し、`provider` をprofileごとに書きます（`local` は `faster-whisper`、`cloud` は `azure-speech-fast`。合わない組み合わせはerror）。新しい名前のprofileには `provider` が要ります。組み込みや前の設定ファイルにあるprofileの一部の項目だけを変えるときは、書かなくて構いません。選ぶ場所（`transcription.profile`・`generation.genai_profile`）と、定義の場所（`transcription_profiles`・`genai_profiles`）を、同じ形にそろえるための変更です。`config list`・`config profiles` の出力の項目は変えていません（`active_mode_source` と `active_profile_source` は同じ値になります）。
- schema `4.x` 以前の設定ファイルを読まなくなりました。このCLIを使っているのは作者だけで、古い形の読み替えと移行の処理を保つ必要がないためです。古い設定ファイルは、移す経路がないことを示すerrorになります。`config init <path>` が書く見本の形に合わせて書き直し、`schema_version` を `"5.0.0"` にしてください。`config migrate` は、設定ファイル1つが現在のschemaで書かれているかを確かめるだけになり、ファイルを書き換えません。schema 1・2の読み替え、`generation.active_profile`・`generation.profiles` の書き換え方を示すerror、設定schemaの版ごとの確認（`sources` は `3.2.0` 以上、など）もなくしました。
- `--generation-profile` を `--genai-profile`（`genai_profiles` の名前を渡す）に変えました。古いオプションは、新しいオプションを示すerrorになります。`suggest-phrases`・`transcribe --suggest-phrases` の結果と、候補フォルダの `manifest.json` では、`generation_profile`・`bridge_profile` をなくして `genai_profile` を記録し、`manifest.json` の `schema_version` を `2.0.0` にしました。以前に作った候補フォルダは書き換えません。`config list` は `genai_profiles` とその出典も表示します。更新後は `uv tool install . --reinstall` を実行してください。

### Fixed

- `transcribe` が、`folders.output` と `--output-dir` に書いた `{year}` を年に置き換えず、`{year}` という名前のフォルダに保存していたのを直しました。`pull` の `output_dir` と同じく、入力ファイルの作成日時（作成日時を記録しないOSでは更新日時）の年に置き換えます。`transcribe --suggest-phrases` も同じです。`folders.output` に `{year}` 以外の `{...}` を書くと、設定のerrorになります。以前に `{year}` フォルダへ保存した文字起こしは移しません。
- tkn-genai-bridge を 0.10.0（24d9d6c）から 27ac8e4（0.11.0）に更新しました。Claude Code で生成するたびに `~/.claude/projects` へ空のフォルダが増えないようにし、強制終了で残った一時フォルダを次の実行の最初の生成で消すようにしました。以前の版の Bridge が残したフォルダは消しません。

## [0.18.0] - 2026-11-10

### Added

- `pull` に `--ignore-min-age` を追加しました。その回だけ、source の `min_age_seconds` を使わず、最終更新から間もないファイルも処理します。録音を止めた直後に処理したいときに使います。結果に `ignore_min_age` を出します。更新後は `uv tool install . --reinstall` を実行してください。

## [0.17.0] - 2026-11-09

### Added

- `sources` の `archive.name` に `created-time-original` を追加しました。保管名を、作成日時と元のファイル名をつないだ名前（例: `20260102T030405+0900_Recording.flac`）にします。文字起こしの成果物のフォルダ名も、この保管名から作ります。
- 設定schemaを `3.3.0` にしました。`created-time-original` を使う設定ファイルは `schema_version: "3.3.0"` 以上にしてください。既存の `3.0.x`～`3.2.x` の設定は編集せずに使えます。manifest schemaは変更しません。更新後は `uv tool install . --reinstall` を実行してください。

## [0.16.0] - 2026-11-09

### Added

- `pull` コマンドを追加しました。設定の `sources` に書いた入力フォルダから新しいファイルを探し、原本を保管してから、source ごとのプロファイルで文字起こしします。保管ではサイズとSHA-256を照合し、`archive.delete_source: true` なら、文字起こしの成功と入力ファイルが変わっていないことを確かめてから入力ファイルを消します。Windowsでは、ほかのプログラムが開けない状態で照合して消し、録音アプリなどがまだ開いているファイルは残します。入力ファイルへのリンクは保管済みのコピーとみなしません。失敗したファイルは残し、再実行で続きから進めます。失敗が1件でもあれば終了コードは `2` です。
- 設定に `sources` を追加し、設定schemaを `3.2.0` にしました。入力フォルダごとに出力先・対象パターン・待ち時間・プロファイル・原本の保管先を決められます。出力先と保管先には `{year}` を書けます。`sources` を使う設定ファイルは `schema_version: "3.2.0"` 以上にしてください。既存の `3.0.x`・`3.1.x` の設定は編集せずに使えます。
- 文字起こしの成果物に、時刻を除いた本文だけのテキスト `transcript_*.txt` を追加しました。生成AIのプロンプトへそのまま貼れます。manifest の `outputs.text` に記録します。manifest schema は 4 のままです。

### Changed

- `config list` の結果に、設定した `sources` を表示します。
- ツール版が変わると生成IDが変わるため、既存の音声を同じ設定で文字起こしし直すと、`.txt` を含む新しい成果物を別名で作ります。以前の成果物は残ります。更新後は `uv tool install . --reinstall` を実行してください。

## [0.15.0] - 2026-10-29

### Changed

- CLI 全体の既定結果を `key=value` 一覧へ統一し、`--json` で機械処理用 JSON を出力します。
- `--json` とログ量の指定をコマンドの前後・多段サブコマンドの間で使用できます。
  引数・設定・実行時エラー、中断時にも選択形式で結果を出します。
- cleanup の skip・失敗件数と対象パス、候補生成の確認案内を CLI 結果へ追加しました。
  全詳細を両形式で表示し、Python API、保存成果物、dry-run、副作用、終了コードの意味を維持します。

## [0.14.2] - 2026-10-21

### Fixed

- `transcribe --suggest-phrases` の保存先を通常の文字起こしと統一しました。余分な `transcript/` 階層を作らず、音声ごとのフォルダ内に文字起こしと `vocabulary/` をまとめます。既存の成果物は自動移動しません。

## [0.14.1] - 2026-10-21

### Fixed

- `transcribe --suggest-phrases` でも `folders.output` と既定の出力先を使えるよう修正しました。`--output-dir` の明示指定は不要です。

## [0.14.0] - 2026-10-21

### Changed

- `prepare` を `transcribe --suggest-phrases` に統合し、単体の `phrases suggest` を `suggest-phrases` に変更しました。旧コマンドは削除しました。候補ファイルを保存したらコマンドは終了します。

- `--profile` と `--config` を対象コマンドの後にも指定可能にし、README の例をコマンド先頭の順序に統一しました。

## [0.13.1] - 2026-10-21

### Changed

- 成果物名とメディアフォルダ名の項目区切りを `__` から `_` に変更しました。例: `meeting_<音声ID>/transcript_cloud_japanese-meeting_<生成ID>.jsonl`。元ファイル名・プロファイル名に含まれる文字は保持します。
- 設定schemaとmanifest schemaは変更しません。更新後は `uv tool install . --reinstall` を実行してください。

## [0.13.0] - 2026-10-21

### Changed

- `transcribe` は出力先ルート内に「元ファイル名＋元メディアSHA-256の先頭12桁」のフォルダを作成します。日本語名を保持し、同名・異内容の入力を分離します。旧出力は自動移動しません。
- local/cloud共通で全編の `audio.flac` を最終成果物として保存します。作業ファイルの削除や `cleanup` 後も残り、同じメディアの別プロファイルでは検証して共有します。
- 文字起こしは `transcript__<mode>__<profile>__<fingerprint先頭12桁>.*` に統一しました。設定・用語・ツール版の変更で新しい結果を追加し、過去の結果を残します。
- manifest schema 4にFLACのハッシュ・サイズ、音声トラックと変換条件を記録し、成果物パスを相対化しました。旧schema 1～3の検証は継続します。
- `prepare` の `transcript/` 内にも同じメディア単位の保存構成を適用します。`--overwrite` は同じ生成IDの文字起こしの修復に使い、共有FLACを上書きしません。
- 設定schemaの変更はありません。更新後は `uv tool install . --reinstall` で再インストールしてください。

## [0.12.0] - 2026-10-21

### Added

- `prepare` を追加しました。文字起こしと用語候補生成を一括実行し、人による用語確認で停止します。成果物は指定先の `transcript/` と `vocabulary/` に保存します。
- 生成設定を文字起こし前に検査し、候補生成失敗後は完成済みの文字起こしを再利用できます。既存の用語候補は上書きしません。
- `prepare --dry-run` による通信・保存なしの確認と、`--json` による両工程の結果出力に対応しました。

## [0.11.0] - 2026-10-20

### Added

- Azure用語リストにUTF-8外部ファイルを指定できる `phrase_list.files` と、実行ごとに追加する `transcribe --phrase-file` に対応しました。重複を除いて上限を検査し、用語の変更を再認識・再開判定に反映します。
- `phrases suggest` を追加しました。Tkn GenAI Bridgeを使って文字起こしJSONLから用語候補を生成し、引用照合済みの理由・時刻と編集用の `phrases.txt` を保存します。人による確認後に明示的に再文字起こしできます。
- `generation` 設定と `--generation-profile`、参考文書の `--context-file`、通信も保存もしない `--dry-run` に対応しました。確認済みファイルを守るため、候補出力は新規フォルダに限ります。

- `transcribe --json` を追加し、文字起こし結果を機械可読な JSON で取得できるようにしました。
- この CHANGELOG を追加しました。

### Changed

- 設定schemaを `3.1.0` にしました。既存の `3.0.x` は編集せず使えます。空の `phrase_list:` は用語指定なしとして扱います。

- Azure Speech Fast Transcription の受付上限を公式仕様に合わせ、音声は2時間未満から5時間未満、送信用FLACは250 MB未満から500 MB未満へ緩和しました。送信前の確認は維持し、localの処理条件は変更していません。

- 新規ノートにダブルクォート付きの `created` を追加しました。設定の生成・移行で日時とWindowsパスの引用符を統一し、設定読込時の日時表記と小数秒精度を保持します。

- `config show` を `config list` に変更し、既定表示を 1 行に 1 つの `key=value` 形式にしました。
  従来の JSON 出力を使うスクリプトは `config list --json` に変更してください。
  更新後は `uv tool install . --reinstall` で再インストールしてください。設定ファイルの変更は不要です。

- `transcribe` の標準出力を、既定では読みやすいテキスト形式に変更しました。
  従来の JSON 出力を利用するスクリプトでは `--json` の指定が必要です。
- README を日本語に統合し、phrase list の用途とベンチマークの評価条件を明確化しました。

### Fixed

- 設定例を `src/audio_transcriber/resources/config.example.yaml` に配置し、
  `config init` が参照するリソースのパスを修正しました。

## [0.10.0] - 2026-09-05

### Added

- Azure Speech の不適切語フィルター設定と phrase list に対応しました。
- Azure 認証情報のキャッシュと、破損した認証レコードからの復旧処理を追加しました。

## [0.9.0] - 2026-09-05

### Changed

- Azure 認証を `InteractiveBrowserCredential` に変更し、ブラウザーでアカウントを
  選択してサインインする方式にしました。

## [0.8.0] - 2026-09-05

### Changed

- Azure Speech へのアップロード形式を WAV から可逆圧縮のモノラル 16 kHz FLAC に
  変更し、送信用ファイルの生成と検証を追加しました。

## [0.7.1] - 2026-09-05

### Fixed

- Windows で CUDA を使用する際、文字起こし前に必要なランタイム DLL を検証し、
  不足時に設定方法を案内するようにしました。

## [0.7.0] - 2026-09-04

### Changed

- 出力ファイル名に実行 mode と profile を含め、設定ごとの成果物を区別できるようにしました。
- manifest のスキーマをバージョン 3 に更新し、profile 情報を記録するようにしました。

### Fixed

- ローカル文字起こしの時刻が音声チャンクの範囲を超える場合、境界で切り詰め、
  完全に範囲外のセグメントを除外するようにしました。

### Documentation

- チャンク長の動作と CPU での文字起こし参考ベンチマークを追記しました。

## [0.6.0] - 2026-09-04

### Changed

- 設定スキーマを `3.0.0` に更新し、`local` / `cloud` の mode ごとに provider と
  名前付き profile を管理する構成に変更しました。
- 実行 mode ごとの設定型を分離し、パイプライン、ジョブ設定、fingerprint、CLI を
  新しい設定構造に合わせて更新しました。

## [0.5.0] - 2026-09-03

### Changed

- 設定スキーマを `2.0.0` に更新し、文字起こし設定の profile 選択に対応しました。
- profile と設定キーの検証を追加し、不正な設定に対するエラー表示を改善しました。

## [0.4.0] - 2026-09-03

### Added

- Azure Speech Fast Transcription によるクラウド文字起こしと、任意の話者ラベルに対応しました。
- クラウドへの音声送信に明示的な `--allow-cloud-upload` を必要とする仕組みを追加しました。

## [0.3.0] - 2026-09-03

### Added

- `config init` と `config migrate`、設定変更の `--dry-run`、強制置換時のバックアップを追加しました。
- 配布パッケージに設定例を同梱しました。

### Changed

- 設定の `schema_version` を整数から SemVer 文字列の `"1.0.0"` に変更しました。
  このバージョンでは旧整数形式を読み取り時に変換し、ファイルの更新は明示的な移行操作で行います。

## [0.2.1] - 2026-08-03

### Changed

- Markdown 出力のメタデータを YAML Frontmatter に変更しました。
- 音声ファイルに加え、動画内の音声ストリームを処理できることを CLI とドキュメントに明記し、
  動画入力のテストを追加しました。

## [0.2.0] - 2026-07-30

### Added

- WAV の整合性検証、永続的なジョブ状態管理、heartbeat による進捗記録を追加しました。
- ジョブの状態確認とクリーンアップ機能を追加しました。

### Changed

- 既定の出力先をカレントディレクトリに変更しました。

## [0.1.0] - 2026-07-30

### Added

- `ffmpeg` と `faster-whisper` を使用する、再開可能なローカル文字起こし CLI を追加しました。
- Markdown、SRT、JSONL、provenance manifest の出力に対応しました。
- 元ファイルを読み取り専用で扱い、出力確定前に SHA-256 を再確認する仕組みを追加しました。
