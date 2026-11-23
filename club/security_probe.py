"""Intentionally unsafe, never imported or called: isolated LR6 CI gate demo."""
import subprocess

def never_called(command):
    return subprocess.run(command, shell=True, check=True)
