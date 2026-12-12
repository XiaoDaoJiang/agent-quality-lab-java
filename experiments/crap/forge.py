"""Run one report-only crap4java round against one file in a disposable Maven checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


def parse_report(text):
    """Parse the upstream table, preserving the displayed (rounded) values."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines.count("CRAP Report") != 1:
        raise ValueError("expected one CRAP Report")
    lines = lines[lines.index("CRAP Report") + 1:]
    if (len(lines) < 4 or not re.fullmatch("=+", lines[0])
            or lines[1].split() != ["Method", "Class", "CC", "Cov%", "CRAP"]
            or not re.fullmatch("-+", lines[2])):
        raise ValueError("missing table header or method rows")
    rows = []
    for line in lines[3:]:
        if re.fullmatch(r"CRAP threshold exceeded: \d+\.\d+ > 8\.0", line):
            continue
        match = re.fullmatch(r"(\S+)\s+(\S+)\s+([1-9]\d*)\s+(\d+\.\d)%\s+(\d+\.\d)", line)
        if not match:
            raise ValueError(f"incomplete or unmeasured method row: {line}")
        method, owner, cc, coverage, score = match.groups()
        if float(coverage) > 100:
            raise ValueError(f"invalid coverage for {owner}.{method}")
        rows.append(dict(method=method, **{"class": owner}, cc=int(cc),
                         coveragePercent=float(coverage), crap=float(score)))
    if not rows:
        raise ValueError("no measured methods")
    return rows


def assess(cli_exit, text):
    if cli_exit not in (0, 2):
        raise ValueError(f"upstream CLI exited {cli_exit}")
    rows = parse_report(text)
    if cli_exit == 0 and (any(row["crap"] > 8 for row in rows)
                          or re.search(r"^CRAP threshold exceeded:", text, re.MULTILINE)):
        raise ValueError("CLI success conflicts with its threshold report")
    return ("threshold_met" if cli_exit == 0 else "needs_work"), rows


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_stamp(path):
    if path.is_file():
        stat = path.stat()
        return stat.st_ino, stat.st_ctime_ns, stat.st_mtime_ns, stat.st_size
    return None


def verify_xml(data, rows, source):
    """Require a one-to-one match for ordinary, executable methods in the source file."""
    tree = ET.fromstring(data)
    owners = {row["class"] for row in rows}
    if len(owners) != 1 or next(iter(owners)).rpartition(".")[2] != source.stem:
        raise ValueError("ambiguous report owner for source file")
    expected_package = next(iter(owners)).rpartition(".")[0].replace(".", "/")
    measured = {}
    for package in tree.findall("package"):
        if package.get("name") != expected_package:
            continue
        for cls in package.findall("class"):
            if cls.get("sourcefilename") != source.name:
                continue
            owner = cls.attrib["name"].replace("/", ".")
            for method in cls.findall("method"):
                name = method.attrib["name"]
                if name in ("<init>", "<clinit>") or name.startswith(("lambda$", "access$")):
                    continue
                counter = method.find("counter[@type='INSTRUCTION']")
                key = owner, name
                if key in measured or counter is None:
                    raise ValueError(f"ambiguous overload or missing instruction counter: {owner}.{name}")
                hit, miss = (int(counter.attrib[k]) for k in ("covered", "missed"))
                if min(hit, miss) < 0 or hit + miss == 0:
                    raise ValueError(f"invalid instruction counter: {owner}.{name}")
                measured[key] = 100 * hit / (hit + miss)
    for row in rows:
        key = row["class"], row["method"]
        percent = measured.pop(key, None)
        if percent is None or abs(percent - row["coveragePercent"]) > 0.050000001:
            raise ValueError(f"no matching JaCoCo instruction coverage for {key[0]}.{key[1]}")
    if measured:
        raise ValueError(f"JaCoCo methods missing from CLI report: {sorted(measured)}")


def execute(args):
    project = args.project.resolve(strict=True)
    source = (project / args.source).resolve(strict=True)
    relative = source.relative_to(project)
    if source.suffix != ".java" or not source.is_file():
        raise ValueError("source must be one Java file inside the project")
    module = next((p for p in source.parents if p.is_relative_to(project)
                   and (p / "pom.xml").is_file()), None)
    if module is None:
        raise ValueError("no enclosing Maven module in project")
    jar = args.jar.resolve(strict=True)
    target = module / "target"
    xml = target / "site/jacoco/jacoco.xml"
    out = args.out.resolve()
    if out.is_relative_to((target / "site/jacoco").resolve()):
        raise ValueError("output must be outside the JaCoCo directory cleared by upstream")
    out.mkdir(parents=True, exist_ok=False)
    log = out / "cli.log"
    command = [args.java, "-Dfile.encoding=UTF-8", "-Duser.language=en", "-Duser.country=US",
               "-jar", str(jar), relative.as_posix()]
    record = dict(project=str(project), module=str(module), source=relative.as_posix(),
                  command=command, status="invalid", exitCode=1, cliExitCode=None, methods=[])
    try:
        record.update(sourceSha256=sha256(source.read_bytes()), jarSha256=sha256(jar.read_bytes()))
        target.mkdir(exist_ok=True)
        lock = target / ".crap4java-forge.lock"
        with lock.open("x"):
            pass
        try:
            previous = file_stamp(xml)
            with log.open("wb") as stream:
                proc = subprocess.run(command, cwd=project, stdout=stream, stderr=subprocess.STDOUT)
            record["cliExitCode"] = proc.returncode
            status, methods = assess(proc.returncode, log.read_text(encoding="utf-8", errors="replace"))
            if file_stamp(xml) in (None, previous):
                raise ValueError("missing or stale module JaCoCo XML")
            data = xml.read_bytes()
            (out / "jacoco.xml").write_bytes(data)
            verify_xml(data, methods, source)
            if sha256(source.read_bytes()) != record["sourceSha256"]:
                raise ValueError("source changed during the analysis")
            record.update(status=status, exitCode=proc.returncode, methods=methods,
                          jacocoSha256=sha256(data))
        finally:
            lock.unlink()
    except (OSError, ValueError, KeyError, ET.ParseError) as error:
        record["error"] = str(error)
    (out / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{record['status']}  {out / 'result.json'}")
    if "error" in record:
        print(record["error"], file=sys.stderr)
    return record["exitCode"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("project", "source", "jar", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--java", default="java", help="upstream CLI JVM executable")
    try:
        args = parser.parse_args()
    except SystemExit as usage:
        # Reserve exit 2 for the upstream threshold, including on malformed CLI invocations.
        return 0 if usage.code == 0 else 1
    try:
        return execute(args)
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
