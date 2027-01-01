"""Install an independent public-only monitor under the signed-in Mac user."""

import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys


def install(product):
    if not re.fullmatch("[a-z]+", product):
        raise ValueError(product)
    label = "com.mparanza." + product + ".public-health"
    root = (
        Path.home()
        / "Library"
        / "Application Support"
        / "OrbitaFactory"
        / "monitor"
        / product
    )
    agent = Path.home() / "Library" / "LaunchAgents" / (label + ".plist")
    if agent.exists():
        raise FileExistsError(agent)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    (root / product).mkdir(exist_ok=True)
    source = Path(__file__).parent
    shutil.copyfile(source / "factory.py", root / "factory.py")
    shutil.copyfile(source / product / "profile.json", root / product / "profile.json")
    entry = dict(
        Label=label,
        WorkingDirectory=str(root),
        RunAtLoad=True,
        StartInterval=1800,
        ProgramArguments=[
            "/usr/bin/python3",
            "-I",
            str(root / "factory.py"),
            product,
            "monitor-local",
        ],
        StandardErrorPath=str(root / "monitor.log"),
        ProcessType="Background",
    )
    agent.parent.mkdir(exist_ok=True)
    with agent.open("xb") as f:
        plistlib.dump(entry, f)
    subprocess.run(
        ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(agent)], check=True
    )
    print(agent)


if __name__ == "__main__":
    install(sys.argv[1])
