import os
import subprocess
from pathlib import Path

REPOS_DIR = Path(os.environ.get("REPOS_DIR", "/tmp/repos"))


def repo_path(project_id: str, role: str) -> Path:
    return REPOS_DIR / project_id / role


def clone_or_pull(project_id: str, role: str, url: str) -> tuple[bool, str]:
    path = repo_path(project_id, role)
    try:
        if path.exists():
            result = subprocess.run(
                ["git", "-C", str(path), "pull"],
                capture_output=True, text=True, timeout=300,
            )
            if result.returncode != 0:
                return False, result.stderr.strip()
            return True, "Pulled successfully"
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                ["git", "clone", "--depth=1", url, str(path)],
                capture_output=True, text=True, timeout=300,
            )
            if result.returncode != 0:
                return False, result.stderr.strip()
            return True, "Cloned successfully"
    except subprocess.TimeoutExpired:
        return False, "Timeout: repo too large or network too slow"
    except Exception as e:
        return False, str(e)
