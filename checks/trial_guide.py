"""Run every command in TRIAL.md from a fresh download, in order, and time each one."""
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

GUIDE = (Path(__file__).resolve().parents[1] / "TRIAL.md").read_text(encoding="utf8")
EXPECTED = {"bad": (1, "NOT SAFE"), "good": (0, "SAFE"), "undersized": (3, "NOT ENOUGH EVIDENCE")}
SHELLS = {"PowerShell": ["powershell", "-NoProfile", "-Command"],
          "Command Prompt": ["cmd", "/c"]} if sys.platform == "win32" else {"bash": ["bash", "-c"]}


def follow(shell, prefix, commands, folder):
    for command in commands:
        typed = command if sys.platform == "win32" else re.sub(r"^python ", "python3 ", command)
        if typed.startswith("cd "):
            # Each command starts a new shell, so remember the folder here.
            folder = folder / typed[3:]
            assert folder.is_dir(), folder
            print(f"{shell:<15}{'':>9}  {typed}")
            continue
        start = time.perf_counter()
        done = subprocess.run([*prefix, typed], cwd=folder, capture_output=True, text=True,
                              encoding="utf8", errors="replace")
        seconds = time.perf_counter() - start
        print(f"{shell:<15}{seconds:>7.2f} s  {typed}")
        case = re.search(r"runs/samples/(\w+)", typed)
        code, verdict = EXPECTED[case[1]] if case else (0, None)
        # PowerShell -Command reports any failure as 1, so compare the words as well.
        assert done.returncode == code or shell == "PowerShell" and code and done.returncode == 1, (
            typed, done.returncode, done.stdout, done.stderr)
        if verdict:
            lines = done.stdout.splitlines()
            assert lines[0] == f"VERDICT: {verdict}", lines[0]
            if case[1] == "bad":
                for line in re.search(r"```text\n(.*?)```", GUIDE, re.S)[1].splitlines():
                    assert line in lines, line
    return folder


commands = [line for block in re.findall(r"```sh\n(.*?)```", GUIDE, re.S)
            for line in block.splitlines() if line.strip()]
after_download = commands[3:]
archive = re.search(r"https://\S+?\.zip", GUIDE)[0]
print(sys.version.split()[0], sys.platform, "|", len(commands), "commands")
for shell, prefix in SHELLS.items():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
        start = time.perf_counter()
        follow(shell, prefix, commands, Path(place))
        print(f"{shell}: Git route, {time.perf_counter() - start:.1f} s in total\n")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
    import urllib.request
    import zipfile
    start, target = time.perf_counter(), Path(place) / "trial.zip"
    urllib.request.urlretrieve(archive, target)
    # Windows unzips into a folder named after the file, so copy that layout.
    zipfile.ZipFile(target).extractall(Path(place) / "trial")
    root = next((Path(place) / "trial").iterdir())
    assert (root / "README.md").is_file()
    shell, prefix = next(iter(SHELLS.items()))
    follow(shell, prefix, after_download, root)
    print(f"{shell}: ZIP route, {time.perf_counter() - start:.1f} s in total")
