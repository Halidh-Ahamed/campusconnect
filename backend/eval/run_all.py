"""Run both evaluations and refresh the results block in the root README.
Run from backend/:  python -m eval.run_all"""
import re
from pathlib import Path

from eval import classifier_eval, matching_eval

ROOT = Path(__file__).parent.parent.parent
START, END = "<!-- results:start -->", "<!-- results:end -->"


def main():
    classifier_eval.main()
    matching_eval.main()
    res = ROOT / "docs" / "results"
    body = (res / "classifier_eval.md").read_text().replace("# Idea classifier evaluation", "#### Idea classifier") \
        .replace("\n## ", "\n##### ")
    body += "\n" + (res / "matching_eval.md").read_text().replace("# Matching evaluation (synthetic)", "#### Matching (synthetic)") \
        .replace("\n## ", "\n##### ")
    readme = ROOT / "README.md"
    text = readme.read_text()
    if START in text:
        text = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda _: f"{START}\n{body}\n{END}", text, flags=re.S)
        readme.write_text(text)
        print("README results updated.")


if __name__ == "__main__":
    main()
