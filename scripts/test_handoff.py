import unittest
from unittest.mock import patch

import check_handoff as check


class HandoffChecks(unittest.TestCase):
    def test_product_requires_record_in_same_range(self):
        for path in ("lib/a.dart", "ai_worker/worker.py", "pubspec.lock",
                     "scripts/promote_local_windows.ps1", ".github/workflows/release.yml"):
            with self.subTest(path=path):
                self.assertTrue(check.check_changes({path, "README.md"}))
                self.assertFalse(check.check_changes({path, check.RECORD}))

    def test_docs_and_follow_up_report(self):
        self.assertFalse(check.check_changes({"docs/report.md"}))
        self.assertFalse(check.check_changes({check.RECORD}))

    def test_missing_or_empty_field(self):
        record = check.HANDOFF.read_text(encoding="utf-8-sig")
        self.assertFalse(check.validate(record))
        heading = "## " + check.FIELDS[-1]
        prefix = record.split(heading)[0]
        for suffix in ("", heading + "\n<!-- empty -->", heading + "\n未確認"):
            self.assertTrue(check.validate(prefix + suffix))

    def test_event_bases(self):
        self.assertEqual(check.ci_base({"before": "123abc"}), "123abc")
        with patch.object(check, "git", side_effect=["common", "head"]) as git:
            self.assertEqual(check.ci_base({"before": "0"*40,
                "repository": {"default_branch": "main"}}), "common")
            self.assertEqual(git.call_args_list[0].args, ("merge-base", "origin/main", "HEAD"))
        with patch.object(check, "git", return_value="ancestor") as git:
            self.assertEqual(check.ci_base({"pull_request": {"base": {"sha": "base"}}}), "ancestor")
            git.assert_called_once_with("merge-base", "base", "HEAD")
