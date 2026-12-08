import sys
import venv
import subprocess
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"

if os.name == "nt":
    PYTHON = VENV / "Scripts" / "python.exe"
else:
    PYTHON = VENV / "bin" / "python"

if __name__ == "__main__":
    if not PYTHON.exists():
        print("Creating virtual environment")
        venv.create(VENV, with_pip=True)

    if Path(sys.prefix).resolve() != VENV.resolve():
        sys.exit(subprocess.call([
            str(PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]
        ]))

    try:
        import PySide6
    except ImportError:
        print("Installing PySide6 to load the game")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "PySide6"
        ])

    from ui import main

    main()