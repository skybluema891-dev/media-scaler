"""Check that the shared development handoff has all required fields."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import unicodedata
import re
import sys

HANDOFF = Path(__file__).resolve().parents[1] / "docs" / "開発引き継ぎ.md"
FIELDS = (
    "最終更新日時",
    "作業実行端末",
    "作業目的",
    "共通実装担当",
    "作業ブランチ",
    "基点SHA",
    "変更範囲",
    "実装完了内容",
    "開発版",
    "Windows担当・実機確認結果",
    "Mac担当・実機確認結果",
    "GitHub Actionsの確認結果",
    "統合後の製品SHA",
    "Windows完成版・配置先",
    "Mac完成版・配置先",
    "GitHub一般公開版",
    "署名・公証・正式公開の状態",
    "修正済みの不具合",
    "未完了事項・残件",
    "次に必要な作業",
    "次回作業を担当する端末",
    "検証記録・PRへのリンク",
    "不要ファイルの整理結果",
)
PLACEHOLDER = re.compile(r"(?:TODO|TBD|未記入|未入力|記入待ち|[-–—]+|<[^>]+>)", re.I)
STATUS = re.compile(r"^(?:対象外|未確認)(?=$|[\s（(:：。])")


def validate(markdown):
    markdown = markdown.replace("\r\n", "\n")
    sections = re.split(r"^##[ \t]+(.+?)[ \t]*$", markdown, flags=re.M)
    fields = {}
    errors = []
    for title, body in zip(sections[1::2], sections[2::2]):
        if title not in FIELDS:
            continue
        if title in fields:
            errors.append(f"{title} が重複しています")
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
        fields[title] = body.strip()

    for title in FIELDS:
        if title not in fields:
            errors.append(f"{title} がありません")
            continue
        body = fields[title]
        if not body or PLACEHOLDER.fullmatch(body):
            errors.append(f"{title} を記入してください")
            continue
        status = STATUS.match(body)
        if status:
            reason = body[status.end():].strip(" \t\r\n（）：():。")
            if not reason or PLACEHOLDER.fullmatch(reason):
                errors.append(f"{title} の状態に具体的な理由を添えてください")
    return errors


ROOT = HANDOFF.parents[1]
RECORD = HANDOFF.relative_to(ROOT).as_posix()
CHECK_ONLY = {"scripts/check_handoff.py", "scripts/test_handoff.py",
              ".github/workflows/handoff.yml"}


def requires_record(path):
    return (path not in CHECK_ONLY and not path.endswith(".md") and
            (path.startswith(("lib/", "test/", "ai_worker/", "windows/", "macos/",
                              "windows_launcher/", "tools/", "config/", "packaging/",
                              "scripts/", ".github/workflows/")) or
             path in {"pubspec.yaml", "pubspec.lock", "app-workflow.json",
                      "analysis_options.yaml", "THIRD_PARTY_NOTICES.txt",
                      "パラメーター設定ガイド.txt"}))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8-sig")


def ci_base(event):
    if "pull_request" in event:
        return git("merge-base", event["pull_request"]["base"]["sha"], "HEAD").strip()
    before = event["before"]
    if before.strip("0"):
        return before
    # First branch push: compare with the default branch, not an unrelated parent.
    default = "origin/" + event["repository"]["default_branch"]
    try:
        base = git("merge-base", default, "HEAD").strip()
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:
            raise
        base = None
    if base and base != git("rev-parse", "HEAD").strip():
        return base
    # Orphan or first push of the default branch.
    if base and event["ref"] != "refs/heads/" + event["repository"]["default_branch"]:
        return base
    return subprocess.check_output(
        ["git", "hash-object", "-w", "-t", "tree", "--stdin"], cwd=ROOT, input=b""
    ).decode().strip()


def changes(base, staged=False, committed=False):
    args = ["--cached"] if staged or committed else []
    files = git("diff", "--name-only", "--no-renames", "-z", *args, base, "--")
    if not staged and not committed:
        files += git("ls-files", "-z", "--others", "--exclude-standard")
    return {unicodedata.normalize("NFC", name) for name in files.split("\0") if name}


def check_changes(paths):
    if RECORD not in paths and any(map(requires_record, paths)):
        return ["製品・テスト・配布変更に対応する開発引き継ぎの更新がありません"]
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    base = parser.add_mutually_exclusive_group()
    base.add_argument("--base", default="HEAD", help="compare working tree with this commit")
    base.add_argument("--ci", action="store_true", help="read GitHub push or PR event")
    parser.add_argument("--staged", action="store_true", help="only inspect the index")
    args = parser.parse_args()
    try:
        revision = args.base
        if args.ci:
            event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
            revision = ci_base(event)
        text = git("show", ":" + RECORD) if args.staged else HANDOFF.read_text(encoding="utf-8-sig")
        errors = validate(text) + check_changes(changes(revision, args.staged, args.ci))
    except (OSError, UnicodeError, subprocess.CalledProcessError) as error:
        print(f"引き継ぎ記録またはGit差分を読めません: {error}", file=sys.stderr)
        return 1
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"引き継ぎ記録の必須{len(FIELDS)}項目を確認しました。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
