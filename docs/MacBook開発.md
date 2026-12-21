# MacBookでの開発と受け入れ

作業開始時は [開発引き継ぎ](開発引き継ぎ.md) の作業ブランチと基点を、最新のGitHubと照合する。既存のGitと設定を保護し、専用親の開発環境内にMac用の作業ツリーを置く。完成アプリとユーザーデータは既存領域を使う。終了時は [AGENTS.md](../AGENTS.md) に沿って共通の記録を更新する。

端末内の開発ルートに共通managerのschema 4対応表 `app-layout.json` を置く。開発は `.`、完成・データは対応する既存領域のローカルパスを指定し、`data_mode` は `portable`。対応表はGit対象外。共通managerで `context` を確認してから `test --defer` と `build --version <版> --defer` を実行する。app-workflow.jsonがネイティブOSを判定して該当スクリプトを呼ぶ。

Flutter 3.47.3、Xcode、Homebrewのffmpeg-fullとdylibbundler、Python 3.13を使う。FlutterはPATHまたは `tools/sdk/flutter/bin` から解決する。端末内venvの `python -m pip install -r ai_worker/requirements.txt`、`python scripts/prepare_tools.py`、`python scripts/build_worker.py` でAI依存を復元。公開用の認証は [macOSの署名と公証](macOS正式署名と公証.md) を参照する。

Intel向けのGitHub Actionsは、macOS 15用MacPortsからFFmpegを導入する。署名済みバイナリアーカイブを優先し、依存のアーカイブ公開前はMacPortsがソースから補う。Intel向けのHomebrew公式バイナリがないため。Apple Siliconのローカル開発・CIは `brew install ffmpeg-full dylibbundler` を使う。通常の `ffmpeg` にはWebPエンコーダーが含まれないため、ビルド前に必要なコーデックを点検する。

Flutter 3.47.3の `parseOtoolArchitectureSections` は括弧を含むディレクトリで、`otool -D` の見出しを解析できず止まる。該当する場合はこのプロジェクト専用のFlutter SDKを用意し、次のパッチをそのSDKのGitルートで適用する。共有SDKには適用しない。

```sh
git -C tools/sdk/flutter apply "$PWD/config/flutter-3.47.3-macos-path.patch"
```

Mac候補は `EXPECTED_ARCH=$(uname -m) RELEASE_VERSION=<版> bash scripts/verify_macos_candidate.sh` でZIP・DMGから検査する。

ローカル管理版は署名と設定を済ませてから検証する。公開用ZIPやDMGには端末固有の設定を含めない。共通managerの稼働台帳を使い、同じMacの同じIDで以下の順に進める。既存の同名完成版は置き換えない。

1. task planで版、保護対象、復旧方法、検証器と実機条件を登録する。deployment は `zip-members`、artifact は開発元の `build/candidate/Mac-<CPU>-<版>/signed-local.zip`、installed は完成領域の `Mac-<CPU>-<版>` の絶対パスとする。CPUはそのMacのplatform.machine()に合わせる。更新した手順とソースを先に保存する。
2. 対象版のReleaseビルド後、managerの `run --purpose prepare -- python3 -B scripts/promote_local_macos.py --version <版> --task-id <既存ID> --prepare` を使う。元の.appを保全し、別の候補にruntime.jsonを加えて外側をローカル用に再署名する。ZIPには通常ファイルの全内容、コメントにはファイル種別・権限と内部リンクの照合値を記録する。ZIPは管理用の照合資料。アプリのリンクを復元するための配布パッケージには使わない。
3. `task bind --version <版>` で数値版とZIPを固定し、計画した項目をtask measureで実測する。設定先は版別配置先からの相対位置になるため、候補の動作試験は正式版に影響しない同じ相対構成の試験領域で行う。未達はtask failureで原因と対処を記録する。ソース・検証器・候補が変われば対象を再固定して再検証する。
4. 合格後はmanagerの `run --purpose promote -- python3 -B scripts/promote_local_macos.py --version <版> --task-id <既存ID>` を使用する。task preとGitHub上の登録枝・コミット、署名、全ファイル、権限、リンクを再照合する。同じ.appを版別に配置し、task deployedで照合する。配置中と配置後に再署名しない。失敗時は旧版と既存設定を維持し、配置済みの調査対象を消さずに確認する。
5. 完成領域の `Mac-<CPU>-<版>/media_scaler.app` を通常起動し、設定、再起動、変換、音声、速度、品質、更新と既存機能を実測する。同じpromoteコマンドに `--verify-installed` を付け、事後実測の前後に版別配置を再確認する。計画の全条件と引継ぎを確認し、task final、finish、task auditを同じIDで行う。
6. 配置手順自体はMac上で `python3 -B scripts/verify_local_macos.py` を共通の検証ラッパーから実行する。専用の小さな署名済みテストアプリを使う。製品実機試験や公開署名・公証の判定は別に行う。

管理版は初回だけ同じbundle IDのUserDefaultsを読み、「ユーザーデータ」の `shared_preferences.json` を作成する。旧設定を保存したまま、次回からは管理版のJSONを更新する。ログと比較用ファイルも同領域に保存する。公開版は元のUserDefaultsを使う。復旧時はアプリを閉じ、旧版と元の設定を使える状態で保持する。

同じ製品SHAをWindows 2で取得し、既存venv・SDK・Innoを再利用して `python -B scripts/manage_windows.py test --defer`、`python -B scripts/manage_windows.py build --version <版> --defer` で確認する。候補で通常画像・H.264/H.265・音声・GPU/CPU・AI・キャンセル・同名保護・保存と再起動を試し、版とSHA、パッケージハッシュ、結果を記録する。完了前に各端末で共通のfinishを使う。

## 共通の差分検査

Windows 2とMacBookで同じ `python -B scripts/check_handoff.py` を使う。既定はHEADと作業ツリー（未追跡を含む）、`--staged` はHEADとインデックスの差分とその記録本文、`--base <SHA>` は指定基点からの差分。製品・テスト・AI・OS別コード、設定・依存・同梱資料、ビルド・配布スクリプトとワークフローの範囲は `requires_record` が定義する。Markdownと引き継ぎ検査自体の変更だけなら記録の差分は要求しない。23項目の本文検査は毎回行う。

CIはブランチpushの直前SHA、初回は既定ブランチとの共通祖先（新規履歴なら空ツリー）、PRはbaseとの共通祖先からheadまでを比較する。公開・統合のためにCIでブランチを書き換えない。製品コミットで実装と未検証項目を記録し、実機結果は製品SHAを指す後続文書で追記する。差分検査は実機結果の真偽を判定しない。両OSの担当者は日付・バイナリ・SHAと証跡を照合する。`release.yml` 単独の変更で候補が必要なら、対象ブランチで `verify_candidate=true` を明示実行する。

## 完成版でのAI回帰確認

管理版を実際の配置先から起動する。MacのVulkan実行ファイルは長いUTF-8モデルパスで異常終了したため、モデルの親を作業ディレクトリとし、モデル名は短い相対指定に保つ。入力と出力は絶対パスのまま扱う。コンソールの短いパスだけで判定せず、完成版の「高速」で画像・動画を処理し、子プロセス、終了時の使用デバイス、フレーム数と復号を照合する。GPU処理中の停止、CPUでの停止、停止後の再変換、終了後の一時領域も確認する。

Finder試験では一覧を空にして、動画1本、続いて同じ動画を含む複数ファイルをFinderから直接ドロップする。各回のファイル名・件数・元寸法・予定寸法をその場で照合する。ファイル選択の結果と分けて記録する。 [1.2.12の実測と試験条件](MacBook受け入れ-20261216.md)
