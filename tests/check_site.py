"""sestaveni neprazdneho katalogu s docasnym vydavatelem mimo produkcni vystup."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from fixtures import SignedCatalog
from public_index import ROOT
from site_data import build
from verified import verify_catalog


class Site(SignedCatalog):
    def runTest(self):
        self.add("science_lab", "1.0.0", ["library"], publisher="studio")
        self.add("science_lab", "1.10.0", ["library"], publisher="studio")
        withdrawn = dict(self.history[1], status="withdrawn")
        withdrawn.pop("listing")
        self.history.append(withdrawn)
        self.save()
        index = verify_catalog(self.root, trust=self.trust)
        (self.root / "public.json").write_bytes(index)
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "preview"
            try:
                build(self.root, preview=True)
                subprocess.run(
                    [
                        "corepack",
                        "pnpm",
                        "exec",
                        "astro",
                        "build",
                        "--outDir",
                        str(output),
                    ],
                    cwd=ROOT / "web",
                    check=True,
                )
                home = (output / "index.html").read_text()
                self.assertIn("/studio/science_lab/", home)
                self.assertIn("/demo/library/", home)
                detail = (output / "studio/science_lab/index.html").read_text()
                self.assertIn("v1.10.0", detail)
                self.assertIn("v1.0.0", detail)
                self.assertIn('href="/demo/library/"', detail)
                self.assertIn("Staženo", detail)
                self.assertNotIn('href="https://example.org/', detail)
                self.assertTrue(
                    json.loads((output / "public.json").read_bytes())["preview"]
                )
            finally:
                build(ROOT, preview=False)


if __name__ == "__main__":
    Site().debug()
