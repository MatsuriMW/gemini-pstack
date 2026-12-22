"""Tests for bilingual GitHub Remote MCP Server setup guides and links."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "pstack"
sys.path.insert(0, str(REPO_ROOT / "tools"))

from validate import check_markdown_hygiene  # noqa: E402


class GithubMcpSetupGuideTests(unittest.TestCase):
    def test_github_mcp_setup_guides_hygiene_and_links(self) -> None:
        for rel_path, cross_link, readme_name, label in (
            (
                "docs/github-mcp-setup.md",
                "简体中文 | [English](github-mcp-setup.en.md)",
                "README.md",
                "**推荐**",
            ),
            (
                "docs/github-mcp-setup.en.md",
                "[简体中文](github-mcp-setup.md) | English",
                "README.en.md",
                "**Recommended**",
            ),
        ):
            doc_path = REPO_ROOT / rel_path
            self.assertTrue(doc_path.is_file(), rel_path)
            text = doc_path.read_text(encoding="utf-8")
            errs = check_markdown_hygiene(rel_path, text.splitlines())
            self.assertEqual(errs, [], (rel_path, errs))
            self.assertIn(cross_link, text, rel_path)
            self.assertNotIn("@GitHub MCP Server", text, rel_path)
            for token in (
                "https://gemini.google.com/customize/connectors",
                "https://api.githubcopilot.com/mcp/",
                "https://api.githubcopilot.com/mcp/readonly",
                "https://github.com/settings/developers",
                "Copy redirect URI",
                "@pstack doctor",
                "get_check_runs",
                "/mcp/x/actions",
            ):
                self.assertIn(token, text, (rel_path, token))

            readme = (REPO_ROOT / readme_name).read_text(encoding="utf-8")
            rows = [row for row in readme.splitlines() if rel_path in row and row.startswith("|")]
            self.assertEqual(len(rows), 1, (readme_name, rel_path))
            self.assertIn(label, rows[0], readme_name)
            self.assertIn("github-mcp-setup.md", readme, readme_name)
            self.assertIn("github-mcp-setup.en.md", readme, readme_name)

        zh_guide = (REPO_ROOT / "docs/github-mcp-setup.md").read_text(encoding="utf-8")
        self.assertIn("报告为未验证", zh_guide)
        en_guide = (REPO_ROOT / "docs/github-mcp-setup.en.md").read_text(encoding="utf-8")
        self.assertIn("report any unmounted capability as unverified", en_guide)

        install_txt = (REPO_ROOT / "INSTALL.md").read_text(encoding="utf-8")
        for token in (
            "docs/github-mcp-setup.md",
            "docs/github-mcp-setup.en.md",
            "https://gemini.google.com/customize/connectors",
            "https://api.githubcopilot.com/mcp/",
            "https://github.com/settings/developers",
        ):
            self.assertIn(token, install_txt, token)

        init_txt = (SKILL_DIR / "references/workflows/init.md").read_text(encoding="utf-8")
        for token in (
            "https://gemini.google.com/customize/connectors",
            "https://api.githubcopilot.com/mcp/",
            "https://github.com/settings/developers",
        ):
            self.assertIn(token, init_txt, token)


if __name__ == "__main__":
    unittest.main()
