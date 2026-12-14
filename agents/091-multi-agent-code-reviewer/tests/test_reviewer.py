"""Tests run with stdlib unittest (no installs) and are pytest-compatible.

Run: PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from code_reviewer import review_source  # noqa: E402
from code_reviewer.cli import main as cli_main  # noqa: E402
from code_reviewer.report import to_json, to_markdown  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def rules(source):
    return {f.rule_id for f in review_source(source).findings}


class SecurityChecks(unittest.TestCase):
    def test_hardcoded_secret(self):
        self.assertIn("SEC001", rules('api_key = "sk-real-looking-123"\n'))

    def test_env_secret_not_flagged(self):
        self.assertNotIn("SEC001", rules('import os\napi_key = os.environ["K"]\n'))

    def test_placeholder_secret_not_flagged(self):
        self.assertNotIn("SEC001", rules('password = "changeme"\n'))

    def test_eval_flagged(self):
        self.assertIn("SEC002", rules("def f(x):\n    '''d'''\n    return eval(x)\n"))

    def test_eval_in_comment_not_flagged(self):
        self.assertNotIn("SEC002", rules("# never use eval(x) here\nx = 1\n"))

    def test_sql_fstring_flagged(self):
        src = "def f(c, u):\n    '''d'''\n    return c.execute(f'SELECT * FROM t WHERE n={u}')\n"
        self.assertIn("SEC007", rules(src))

    def test_sql_parameterized_not_flagged(self):
        src = "def f(c, u):\n    '''d'''\n    return c.execute('SELECT * FROM t WHERE n=?', (u,))\n"
        self.assertNotIn("SEC007", rules(src))

    def test_pickle_and_shell_and_md5(self):
        src = ("import pickle, subprocess, hashlib\n"
               "def f(b, c):\n    '''d'''\n"
               "    subprocess.run(c, shell=True)\n"
               "    return pickle.loads(b), hashlib.md5(b).hexdigest()\n")
        self.assertTrue({"SEC003", "SEC006", "SEC005"} <= rules(src))

    def test_yaml_unsafe_vs_safe(self):
        self.assertIn("SEC004", rules("import yaml\nx = yaml.load(data)\n"))
        self.assertNotIn("SEC004", rules("import yaml\nx = yaml.safe_load(data)\n"))

    def test_tls_verify_false(self):
        self.assertIn("SEC008", rules("import requests\nrequests.get(u, verify=False)\n"))


class CorrectnessAndStyle(unittest.TestCase):
    def test_bare_except_and_mutable_default(self):
        src = "def f(items=[]):\n    '''d'''\n    try:\n        pass\n    except:\n        pass\n"
        self.assertTrue({"BUG001", "BUG002"} <= rules(src))

    def test_none_comparison_and_open_without_with(self):
        src = "def f(p):\n    '''d'''\n    fh = open(p)\n    return fh == None\n"
        self.assertTrue({"BUG003", "BUG004"} <= rules(src))

    def test_todo_fixme_and_long_line(self):
        src = "# TODO: later\n# FIXME: broken\nx = '" + "a" * 130 + "'\n"
        self.assertIn("STY001", rules(src))
        self.assertIn("STY002", rules(src))

    def test_long_function(self):
        body = "\n".join(f"    x{i} = {i}" for i in range(55))
        self.assertIn("STY003", rules(f"def big():\n    '''d'''\n{body}\n"))

    def test_syntax_error_still_reports_secret(self):
        state = review_source('password = "hunter2-real"\ndef broken(:\n')
        self.assertTrue({"BUG000", "SEC001"} <= {f.rule_id for f in state.findings})


class PipelineAndReports(unittest.TestCase):
    def test_trace_order_and_verdict_blocks_on_critical(self):
        state = review_source('password = "hunter2-real"\n')
        self.assertEqual(state.trace, ["parse", "security_reviewer",
                                       "correctness_reviewer", "style_reviewer",
                                       "coordinator"])
        self.assertTrue(state.verdict.startswith("REQUEST CHANGES"))
        self.assertEqual(state.summary["by_severity"]["critical"], 1)

    def test_clean_code_approved(self):
        with open(os.path.join(ROOT, "samples", "clean_app.py")) as fh:
            state = review_source(fh.read())
        self.assertEqual(state.findings, [])
        self.assertTrue(state.verdict.startswith("APPROVE"))

    def test_vulnerable_sample_findings(self):
        with open(os.path.join(ROOT, "samples", "vulnerable_app.py")) as fh:
            state = review_source(fh.read())
        found = {f.rule_id for f in state.findings}
        self.assertTrue({"SEC001", "SEC002", "SEC003", "SEC005", "SEC006",
                         "SEC007", "BUG001", "BUG002"} <= found)
        self.assertGreaterEqual(state.summary["total"], 10)

    def test_json_and_markdown_reports(self):
        state = review_source('password = "hunter2-real"\n', filename="x.py")
        data = json.loads(to_json(state))
        self.assertEqual(data["findings"][0]["severity"], "critical")
        self.assertIn("REQUEST CHANGES", to_markdown(state))

    def test_findings_sorted_by_severity_then_line(self):
        state = review_source("# TODO: x\npassword = 'hunter2-real'\n")
        ranks = [f.severity.rank for f in state.findings]
        self.assertEqual(ranks, sorted(ranks))

    def test_cli_exit_codes(self):
        vuln = os.path.join(ROOT, "samples", "vulnerable_app.py")
        clean = os.path.join(ROOT, "samples", "clean_app.py")
        self.assertEqual(cli_main([vuln, "--format", "json"]), 1)
        self.assertEqual(cli_main([clean]), 0)
        self.assertEqual(cli_main(["/nonexistent/file.py"]), 2)

    def test_ollama_absent_degrades_gracefully(self):
        os.environ["OLLAMA_HOST"] = "http://127.0.0.1:9"  # nothing listening
        try:
            state = review_source("x = 1\n", use_llm=True)
        finally:
            del os.environ["OLLAMA_HOST"]
        self.assertIn("skipped", state.llm_status)
        self.assertEqual(state.llm_comments, "")


if __name__ == "__main__":
    unittest.main()
