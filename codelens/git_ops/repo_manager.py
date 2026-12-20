"""Clone, pull and list branches of a GitHub repository."""

import logging
import os
import re
import subprocess
from pathlib import Path

LOGGER = logging.getLogger(__name__)
GITHUB_URL = re.compile(r"^https://github\.com/[\w.-]+/[\w.-]+?(\.git)?/?$")


class RepoError(Exception):
    """Raised when a repository cannot be cloned or updated."""


class RepoManager:
    """Handles every Git operation CodeLens Lite needs."""

    def __init__(self, workspace="workspace", runner=subprocess.run):
        self.workspace = Path(workspace)
        self._runner = runner

    @staticmethod
    def is_valid_url(url):
        """Return True if the text looks like a GitHub repository URL."""
        return bool(GITHUB_URL.match(url.strip()))

    @staticmethod
    def repo_name(url):
        """'https://github.com/a/b.git' -> 'b'."""
        return url.strip().rstrip("/").split("/")[-1].removesuffix(".git")

    @staticmethod
    def explain(stderr):
        """Turn a git error message into a clear sentence."""
        text = stderr.lower()
        if "could not resolve host" in text or "timed out" in text or "failed to connect" in text:
            return "Network error: check your internet connection."
        if (
            "not found" in text
            or "authentication" in text
            or "could not read username" in text
            or "403" in text
        ):
            return "Repository not found, or it is private (no access)."
        return stderr.strip() or "Git command failed."

    def _run(self, args, cwd=None):
        """Run a git command and return its output, or raise RepoError."""
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
        try:
            result = self._runner(
                ["git", *args],
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
        except FileNotFoundError as error:
            raise RepoError("Git is not installed or not on PATH.") from error
        except subprocess.TimeoutExpired as error:
            raise RepoError("Git took too long: check your network.") from error
        if result.returncode != 0:
            raise RepoError(self.explain(result.stderr))
        return result.stdout

    def clone(self, url):
        """Clone the repository, or pull it if it was cloned before."""
        if not self.is_valid_url(url):
            raise RepoError(
                f"Invalid GitHub URL: {url!r}. " "Expected https://github.com/<owner>/<repo>"
            )
        self.workspace.mkdir(parents=True, exist_ok=True)
        target = self.workspace / self.repo_name(url)
        if (target / ".git").exists():
            LOGGER.info("%s already cloned, pulling instead", target.name)
            self.pull(target)
        else:
            LOGGER.info("Cloning %s into %s", url, target)
            self._run(["clone", "--quiet", url.strip(), str(target)])
        return target

    def pull(self, path):
        """Get the latest changes."""
        return self._run(["pull", "--quiet"], cwd=path)

    def list_branches(self, path):
        """Return all local and remote branch names."""
        output = self._run(["branch", "-a", "--format=%(refname:short)"], cwd=path)
        return [line.strip() for line in output.splitlines() if line.strip()]
