import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name) / "sample"
        shutil.copytree(ROOT / "sample", self.base)

    def run_pipeline(self, **env):
        keep = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT")}
        return subprocess.run([sys.executable, str(ROOT / "pipeline.py")], capture_output=True, text=True,
                              env={**keep, "BASE_DIR": str(self.base), "SKIP_DEPLOY": "true", **env})

    def product(self):
        return json.loads((self.base / "product_schema/1001.json").read_text(encoding="utf-8"))

    def test_merges_once_and_rates(self):
        for _ in range(2):  # the second run must add nothing
            r = self.run_pipeline()
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.product()["reviews"]), 2)
        self.assertEqual(self.product()["aggregateRating"]["ratingValue"], 4.5)
        self.assertEqual(len(json.loads((self.base / "product-schema.json").read_text(encoding="utf-8"))), 1)

    def test_unknown_product_fails_the_run(self):
        f = self.base / "reviews.json"
        rows = json.loads(f.read_text(encoding="utf-8"))
        f.write_text(json.dumps(rows + [{**rows[0], "product_id": "9999"}]), encoding="utf-8")
        self.assertEqual(self.run_pipeline().returncode, 1)

    def test_dry_run_writes_nothing(self):
        before = self.product()
        self.assertEqual(self.run_pipeline(DRY_RUN="true").returncode, 0)
        self.assertEqual(self.product(), before)
        self.assertFalse((self.base / "product-schema.json").exists())


if __name__ == "__main__":
    unittest.main()
