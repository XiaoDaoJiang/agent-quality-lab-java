"""Run the single-rule PMD experiment from any directory with a local PMD 7.30.0 CLI."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RULE = "BrokenNullCheck"


def scan(cli, directory, name, sources):
    files = directory / (name + ".txt")
    files.write_text("".join(str(path) + "\n" for path in sources), encoding="utf-8")
    report = directory / (name + ".xml")
    command = [cli, "check", "--file-list", str(files), "-R",
               "category/java/errorprone.xml/" + RULE, "--use-version", "java-8",
               "--no-cache", "-f", "xml", "-r", str(report)]
    result = subprocess.run(command, check=False)
    if result.returncode not in (0, 4):
        raise RuntimeError(f"{name}: PMD failed with exit {result.returncode}")
    xml = ET.parse(report).getroot()
    if (xml.tag != "{http://pmd.sourceforge.net/report/2.0.0}pmd"
            or xml.get("version") != "7.30.0"
            or any(child.tag.rsplit("}", 1)[-1] != "file" for child in xml)):
        raise RuntimeError(f"{name}: unexpected PMD report, version or processing error")
    hits = [(Path(node.attrib["name"]).resolve(), item.attrib["rule"], int(item.attrib["beginline"]))
            for node in xml for item in node.findall("{*}violation")]
    if result.returncode != (4 if hits else 0):
        raise RuntimeError(f"{name}: report disagrees with exit code {result.returncode}")
    print(f"{name}: {len(sources)} inputs, {len(hits)} findings, exit {result.returncode}")
    return hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pmd", required=True, help="Path to the PMD launcher")
    args = parser.parse_args()
    cli = str(Path(args.pmd).resolve(strict=True))
    parent = ROOT / ".lab/pmd-evaluation"
    parent.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
    print(f"Evidence: {directory}", flush=True)
    for name in ("BadNullGuard", "GoodNullGuard"):
        source = directory / (name + ".java")
        shutil.copyfile(HERE / (source.name + ".txt"), source)
        expected = [(source, RULE, 5)] if name == "BadNullGuard" else []
        if scan(cli, directory, name, [source]) != expected:
            raise RuntimeError(f"{name}: unexpected fixture result")
    sources = []
    for module in ("domain-core", "app"):
        for kind in ("main", "test"):
            group = sorted((ROOT / module / "src" / kind / "java").rglob("*.java"))
            if not group:
                raise RuntimeError(f"No Java inputs for {module}/{kind}")
            sources.extend(group)
    hits = scan(cli, directory, "modules", sources)
    (directory / "findings.json").write_text(json.dumps(
        [(str(path.relative_to(ROOT)), rule, line) for path, rule, line in hits], indent=2
    ) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
