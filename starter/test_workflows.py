"""Static policy for the demo's keyless CI. No workflow needs a credential."""
from pathlib import Path
import re
import unittest

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
CREDENTIAL = re.compile(
    r"\b(?:secrets|CLOUDFLARE_ACCOUNT_ID|(?:\w+_)?API_?(?:KEY|TOKEN)|"
    r"\w+_(?:TOKEN|SECRET|PASSWORD)|github\s*(?:\.\s*|\[\s*['\"])token)\b",
    re.I,
)
DUMP = re.compile(
    r"(?:^|[|&;:]\s*)\s*(?:printenv\b|(?:env|set|Get-ChildItem\s+env:)\s*$)"
    r"|toJSON\s*\(\s*(?:env|github)\s*\)"
    r"|os\.environ\b(?!\s*(?:\[|\.(?:get|setdefault)\s*\())"
    r"|process\.env\b(?!\s*(?:\[|\.\w))",
    re.I | re.M,
)


def check_workflow(name, text):
    # No model queue ships with this demo. An eventual queue needs its own
    # explicit, reviewed policy before it can use even one credential.
    if CREDENTIAL.search(text) or DUMP.search(text):
        raise ValueError(f"{name} references credentials or dumps an environment")


class WorkflowTests(unittest.TestCase):
    def test_all_workflows(self):
        files = [f for f in WORKFLOWS.iterdir() if f.suffix.lower() in (".yml", ".yaml")]
        self.assertTrue(files)
        for path in files:
            with self.subTest(name=path.name):
                check_workflow(path.name, path.read_text(encoding="utf-8"))

    def test_reject_references_and_prints_without_echoing_input(self):
        for name in ("tests.yaml", "model-queue.yml"):
            for example in (
                "env: {token: " + "$" + "{{ secrets.X }}}",
                "run: echo $CLOUDFLARE_API_TOKEN",
                "run: echo " + "$" + "{{ secrets['PRIVATE_MODEL'] }}",
                "run: |\n  printenv",
                "run: echo " + "$" + "{{ toJson(env) }}",
                "run: python -c 'import os; print(os.environ)'",
                "run: Get-ChildItem Env:",
                "run: echo $AZURE_OPENAI_API_KEY",
                "run: echo $MISTRAL_API_KEY",
                "run: echo " + "$" + "{{ github.token }}",
                "run: echo " + "$" + "{{ github['token'] }}",
                "run: node -e 'console.log(process.env)'",
            ):
                with self.subTest(name=name), self.assertRaises(ValueError) as error:
                    check_workflow(name, example)
                self.assertNotIn(example, str(error.exception))

    def test_browser_build_uses_a_supported_runner(self):
        text = (WORKFLOWS / "heavy.yml").read_text(encoding="utf-8")
        targets = re.findall(r"^\s*runs-on:\s*([^\s#]+)", text, flags=re.MULTILINE)
        self.assertIn("playwright==1.58.0", text)
        self.assertTrue(targets)
        self.assertEqual(set(targets), {"ubuntu-24.04"},
                         "Upgrade Playwright and its supported runner together")

    def test_keyless_workflow(self):
        check_workflow("tests.yml", "run: python -m unittest discover -s starter")
        check_workflow("tests.yaml", "run: python -c 'import os; print(os.environ.get(\"CI\"))'")
        check_workflow("tests.yaml", "run: node -e 'console.log(process.env.CI)'")
