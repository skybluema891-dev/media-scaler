"""Check that the shared development handoff has all required fields."""
from pathlib import Path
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


def main():
    try:
        errors = validate(HANDOFF.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as error:
        print(f"引き継ぎ記録を読めません: {error}", file=sys.stderr)
        return 1
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"引き継ぎ記録の必須{len(FIELDS)}項目を確認しました。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
