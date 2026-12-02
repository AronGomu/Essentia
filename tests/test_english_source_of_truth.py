from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "cards_mse" / "00_drafts"
INTENTIONAL_UNINCLUDED_CARDS: dict[str, set[str]] = {
    # Empty draft shell: Nekroz cards live only in active development.
    "03_YGO_Nekroz.mse-set": set(),
}
EMPTY_DRAFT_PROJECTS = {"02_YGO_Shaddoll.mse-set", "03_YGO_Nekroz.mse-set"}
# D-001: the live lifecycle is cards_mse/{00_drafts,01_alpha,02_beta,03_release}
# plus a per-package open/locked status. Every token below names a path scheme
# that the restructuring retired; none of them may reappear in tracked content.
STALE_PATH_TOKENS = (
    "MSE_projects",
    "rule_reviews",
    "cards_mse/02_alpha",
    "cards_mse/04_beta",
    "cards_mse/06_released",
    "01_pre_alpha",
    "03_pre_beta",
    "05_pre_release",
)
# D-017: docs/ADR/** and CHANGELOG.md keep the legacy paths verbatim as decision
# evidence, and PROJECT_RESTRUCTURING_PLAN.md documents the superseded scheme in
# its appendix. .pi-subagents/ holds frozen transcripts of past agent runs -- the
# same category of historical record, machine-written and never re-read as repo
# content. This test file is skipped because the legacy-root assertion above must
# keep naming MSE_projects and rule_reviews literally.
STALE_PATH_EXEMPT_PREFIXES = ("docs/ADR/", ".pi-subagents/")
STALE_PATH_EXEMPT_FILES = (
    "CHANGELOG.md",
    "PROJECT_RESTRUCTURING_PLAN.md",
    "tests/test_english_source_of_truth.py",
)
FRENCH_MARKERS = re.compile(
    r"[àâçéèêëîïôùûüÿœæ]|"
    r"\b(?:votre|depuis|ciblez|carte|cartes|créature|créatures|détruisez|"
    r"exilez|piochez|défaussez|envoyez|renvoyez|mettez|cherchez|révélez|"
    r"choisissez|contrôlez|bibliothèque|cimetière|adversaire|coût|capacité|"
    r"lorsque|sacrifiez|jusqu’à)\b",
    re.IGNORECASE,
)


def card_name(card_path: Path) -> str:
    text = card_path.read_text(encoding="utf-8-sig")
    match = re.search(r"(?m)^\tname:\s*(.+)$", text)
    assert match is not None
    return match.group(1).strip()


def render_name(name: str) -> str:
    safe = name.replace(":", " -").replace('"', "'").replace("/", " - ")
    return "".join(char for char in safe if char not in "<>|?*") + ".png"


class EnglishSourceOfTruthTests(unittest.TestCase):
    def test_requested_legacy_roots_are_absent(self) -> None:
        for relative in (
            "MSE_projects",
            "mse",
            "rule_reviews",
            "docs/French",
            "FRENCH_ARCHIVE_SHA256SUMS",
            "website_implementation_plan.md",
            "website_validation_report.md",
            "DECKLISTS_ALPHA_0.1.md",
        ):
            self.assertFalse((ROOT / relative).exists(), relative)

    def test_print_output_root_is_never_tracked(self) -> None:
        """Prints are one-off build output, so root print/ must stay ignored."""
        self.assertIn("/print/", (ROOT / ".gitignore").read_text(encoding="utf-8"))
        tracked = subprocess.run(
            ["git", "ls-files", "--", "print"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(tracked.stdout.strip(), "")

    def test_stale_lifecycle_paths_are_absent_from_tracked_files(self) -> None:
        """Dead pre-stage directories and pre-rename tool paths must not return."""
        listing = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        offenders: list[str] = []
        scanned = 0
        for relative in listing.stdout.split("\0"):
            if not relative:
                continue
            if relative.startswith(STALE_PATH_EXEMPT_PREFIXES):
                continue
            if relative in STALE_PATH_EXEMPT_FILES:
                continue
            path = ROOT / relative
            if not path.is_file():
                continue
            try:
                text = path.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                # .mse-set members, images and PDFs are tracked; they carry no prose.
                continue
            scanned += 1
            for token in STALE_PATH_TOKENS:
                if token in text:
                    offenders.append(f"{relative}: {token}")
        self.assertTrue(scanned, "no UTF-8 tracked files were scanned")
        self.assertEqual(offenders, [], "stale lifecycle paths:\n" + "\n".join(offenders))

    def test_five_draft_projects_are_english_and_complete(self) -> None:
        projects = sorted(DRAFTS.glob("*/*.mse-set"))
        self.assertEqual(len(projects), 5)
        for project in projects:
            with self.subTest(project=project.name):
                set_text = (project / "set").read_text(encoding="utf-8-sig")
                self.assertIn("set_language: EN", set_text)
                self.assertIn("card_language: English", set_text)
                self.assertRegex(set_text, r"(?m)^\ttitle: Essentia -- ")
                self.assertRegex(set_text, r"(?m)^\tartist: DRAFT$")
                includes = re.findall(r"(?m)^include_file:\s*(.+)$", set_text)
                self.assertEqual(len(includes), len(set(includes)))
                if project.name in EMPTY_DRAFT_PROJECTS:
                    self.assertEqual(includes, [])
                    self.assertEqual({path.name for path in project.glob("card *")}, set())
                    continue
                self.assertTrue(includes)
                for include in includes:
                    self.assertTrue((project / include).is_file(), include)
                all_cards = {path.name for path in project.glob("card *")}
                self.assertEqual(
                    all_cards - set(includes),
                    INTENTIONAL_UNINCLUDED_CARDS.get(project.name, set()),
                )
                for card_path in project.glob("card *"):
                    text = card_path.read_text(encoding="utf-8-sig")
                    self.assertNotRegex(text, FRENCH_MARKERS)
                    image = re.search(r"(?m)^\timage:\s*(.+)$", text)
                    if image and image.group(1).strip():
                        image_ref = image.group(1).strip()
                        image_path = project / image_ref
                        self.assertTrue(image_path.is_file(), image_path)
                        with Image.open(image_path) as value:
                            value.verify()
                        if project.name == "00_YGO_Non_Archetype.mse-set":
                            self.assertRegex(
                                image_ref,
                                r"^mse_images/(creatures|fusion|synchro|xyz|link|noncreatures)/(imported|embedded)/",
                            )
                render_paths = list((project / "render").glob("*.png"))
                if render_paths:
                    expected = {render_name(card_name(project / name)) for name in includes}
                    self.assertEqual(expected, {path.name for path in render_paths})

    def test_modular_docs_and_adrs_exist(self) -> None:
        required = {
            "CONTEXT.md",
            "DESIGN.md",
            "RULES.md",
            "KEYWORDS.md",
            "RELEASES.md",
            "MSE.md",
            "design/CONVERSION.md",
            "design/BALANCE.md",
            "design/FRAMES.md",
            "rules/DECK_BUILDING.md",
            "rules/ZONES.md",
            "rules/CARD_TYPES.md",
            "rules/SUMMONING.md",
            "rules/TEMPLATING.md",
            "keywords/ACTIONS.md",
            "keywords/EVENTS.md",
            "keywords/ABILITIES.md",
            "keywords/COSTS_AND_PROCEDURES.md",
            "ADR/README.md",
        }
        self.assertTrue(all((ROOT / "docs" / path).is_file() for path in required))
        self.assertTrue((ROOT / "docs" / "GLOSSARY.md").is_file())
        for archetype in ("01_burning_abyss", "02_shaddoll", "03_nekroz", "04_spellbook"):
            self.assertEqual(
                {"CONTEXT.md", "DESIGN.md", "RULES.md", "KEYWORDS.md"},
                {path.name for path in (ROOT / "docs" / archetype).glob("*.md")},
            )
            self.assertFalse((ROOT / "docs" / archetype / "CHANGELOG.md").exists())
        accepted = ROOT / "docs" / "ADR" / "accepted"
        proposed = ROOT / "docs" / "ADR" / "proposed"
        self.assertGreaterEqual(len(list(accepted.glob("000*.md"))), 7)
        self.assertTrue((proposed / "0003-nekroz-reconciliation.md").is_file())
        self.assertIn(
            "Status: AWAITING_USER",
            (proposed / "0003-nekroz-reconciliation.md").read_text(encoding="utf-8"),
        )

    def test_card_workflows_reject_locked_packages(self) -> None:
        for skill in (
            "add-ygo-card",
            "fix-mse-cards",
            "normalize-card-formatting",
            "update-card-from-ai",
        ):
            text = (ROOT / f".agents/skills/{skill}/SKILL.md").read_text(
                encoding="utf-8-sig"
            )
            self.assertRegex(text, r"(?i)locked")
            self.assertRegex(text, r"(?i)never edit|reject")

    def test_print_pdf_defaults_read_public_packages_only(self) -> None:
        script = ROOT / ".script" / "generate_print_pdfs.py"
        spec = importlib.util.spec_from_file_location("generate_print_pdfs", script)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        folders = module.discover_render_folders([])
        self.assertTrue(
            all(path.parent.parent.name in {"01_alpha", "02_beta", "03_release"} for path in folders)
        )
        self.assertTrue(
            any(path.parent.name == "LOTA-0001-Alpha_0.1" for path in folders)
        )

    def test_identity_metadata_does_not_duplicate_card_fields(self) -> None:
        script = ROOT / ".script" / "release_package.py"
        spec = importlib.util.spec_from_file_location("release_package", script)
        assert spec and spec.loader
        release_package = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(release_package)
        data = json.loads((ROOT / "website/content/identities.json").read_text())
        self.assertIn(data["schemaVersion"], release_package.IDENTITY_SCHEMA_VERSIONS)
        for identity in data["cards"]:
            self.assertNotIn("currentName", identity)
            self.assertNotIn("formerNames", identity)
            self.assertTrue(identity["sources"])
            self.assertTrue(all("/card " in source for source in identity["sources"]))


if __name__ == "__main__":
    unittest.main()
