import io
import json
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout

from screen_audit.cli import main


def run_cli(*args):
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            code = main(list(args))
        except SystemExit as exc:
            code = exc.code
    return code, stdout.getvalue(), stderr.getvalue()


class CLILanguageTests(unittest.TestCase):
    def test_chinese_cancer_alias_does_not_change_default_language(self):
        args = ("report", "--cancer", "乳腺癌", "--budget", "2")
        default = run_cli(*args)
        self.assertEqual(default, run_cli(*args, "--lang", "en"))
        self.assertEqual(default[0], 0)
        self.assertIn("Breast Carcinoma", default[1])
        self.assertNotRegex(default[1], r"[\u4e00-\u9fff]")

    def test_language_position_and_report_values(self):
        args = ("report", "--cancer", "breast", "--budget", "2")
        result = run_cli("--lang", "zh", *args)
        self.assertEqual(result, run_cli(*args, "--lang", "zh"))
        self.assertEqual(result[0], 0)
        for value in ("乳腺癌", "Olaparib", "317/583", "336/583"):
            self.assertIn(value, result[1])

    def test_each_command_has_chinese_help(self):
        for command in ([], ["report"], ["benchmark"], ["evaluate"], ["cancers"], ["train"]):
            with self.subTest(command=command):
                code, help_text, errors = run_cli(*command, "--lang", "zh", "--help")
                self.assertEqual((code, errors), (0, ""))
                self.assertRegex(help_text, r"[\u4e00-\u9fff]")
                self.assertIn("--lang", help_text)

    def test_cancer_list_in_both_languages(self):
        english = run_cli("cancers")[1].splitlines()
        chinese = run_cli("cancers", "--lang", "zh")[1].splitlines()
        self.assertEqual((len(english), len(chinese)), (12, 12))
        self.assertTrue(all(re.search(r"[\u4e00-\u9fff]", name) for name in chinese))
        self.assertTrue(any("乳腺癌" in name for name in chinese))

    def test_machine_readable_results_are_language_independent(self):
        for args in (("cancers",), ("report", "--cancer", "breast", "--budget", "1"),
                     ("benchmark", "--panel", "gdsc_matrix", "--budget", "2")):
            with self.subTest(args=args):
                english = run_cli(*args, "--json")
                chinese = run_cli(*args, "--lang", "zh", "--json")
                self.assertEqual((english[0], chinese[0]), (0, 0))
                self.assertEqual(json.loads(english[1]), json.loads(chinese[1]))

    def test_invalid_cancer_reports_a_localized_error(self):
        code, stdout, stderr = run_cli("report", "--lang", "zh", "--cancer", "invalid", "--budget", "1")
        self.assertEqual((code, stdout), (2, ""))
        self.assertIn("invalid", stderr)
        self.assertRegex(stderr, r"[\u4e00-\u9fff]")
