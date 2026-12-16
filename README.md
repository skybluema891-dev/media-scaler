# Media Scaler

Windows / macOS 共通のFlutterソースで動く、画像・動画のアップスケール／ダウンスケールアプリです。このブランチの開発版は 1.2.12+17、一般公開版は v1.2.5（2026年12月16日時点）です。

配布先は [GitHub Releases](https://github.com/skybluema891-dev/media-scaler/releases/latest) です。GitHub接続と更新運用は [自動リリースと更新通知](docs/自動リリースと更新通知.md) を参照してください。更新先は設定済みです。以前の1.1.2からは最初の1回だけ手動インストールしてください。

## 主な機能

- 画像・動画の複数選択、ドラッグ＆ドロップ
- サイズ変換は0.25～4倍の8段階、短辺480p～2160p、または指定した幅・高さの枠
- ファイルごとに元の寸法、仕上がり予定、拡大・縮小・同じサイズを表示
- 縦横比維持、縦向き素材対応
- 順次処理、進捗、残り時間、キャンセル
- H.264 / H.265、GPUエンコード自動検出、CPUフォールバック
- GPUの実動作テスト、GPU別高速プリセット、CPU高速プリセット
- 設定保存、重複しない出力名、日本語エラー、ログ
- ライト／ダーク／OS連動テーマ
- 起動時・手動の更新確認、OS／CPU別ダウンロード案内、バージョンスキップ

AI高画質化（Real-ESRGAN）は2・3・4倍の倍率を個別に保持します。オフラインモデル、画像比較プレビューを搭載しています。AI動画は通常のサイズ変換より大幅に時間がかかります。最初のフレームを処理するまでは、処理段階・経過時間と動くバーを表示します。動画エンコーダーへ渡したフレーム数を表示し、総数を推定できるときに進捗率を示します。GPU失敗時は未処理分をCPUで続行します。保存が終わるまでは100%になりません。

## Windowsで起動する

スタートメニューの「Media Scaler」を開いてください。展開済みのアプリは、同梱ファイルと同じフォルダにある `Media Scaler.exe` から起動できます。

Windows では旧版と同じインストール ID と `%APPDATA%\com.example\media_scaler` を使用し、設定とログを引き継ぎます。

## 両OSの開発と引き継ぎ

Windows 2 と MacBook は作業の開始・終了時に同じ [開発引き継ぎ](docs/開発引き継ぎ.md) を使います。Codexが開始時に読み、終了時に結果を更新・検査して作業ブランチへpushします。製品コードは共通で、受け入れは各OSで行います。各端末の手順は [Windows 2引き継ぎ手順](docs/Windows2引き継ぎ.md) と [MacBookでの開発と受け入れ](docs/MacBook開発.md) を参照してください。

1. Flutter SDKを用意します。
2. Windows版にはFFmpegとFFprobeが同梱済みです。macOS版は `FFmpeg導入ガイド.txt` を参照してください。
3. プロジェクト直下で次を実行します。

```powershell
flutter pub get
flutter run -d windows
```

macOSでは `flutter run -d macos` を使用します。

## ビルド

```powershell
pwsh -File scripts/build_windows.ps1
```

```bash
bash scripts/build_macos.sh
```

WindowsビルドではGPL版FFmpegが実行ファイルの隣へ自動コピーされます。再配布時は同梱した `FFMPEG-LICENSE.txt` を保持し、`FFmpeg導入ガイド.txt` の注意事項を確認してください。

詳しい操作方法は `パラメーター設定ガイド.txt`、配布用ビルドは `ビルドと配布ガイド.txt` を参照してください。
