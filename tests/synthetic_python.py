"""Interpreter for synthetic emulator processes, not the app test runner."""

from pathlib import Path
import sys

# A Windows repo-local venv interpreter is inside Git and correctly refused by
# launch_game. Use its installed base interpreter for the synthetic emulator;
# app CLI subprocesses must still use sys.executable to exercise the venv.
SYNTHETIC_PYTHON = str(Path(getattr(sys, "_base_executable", sys.executable)).resolve())
