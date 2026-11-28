#!/usr/bin/env python3
"""Review selection must not silently activate a different source candidate."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest

control = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/install-task-image-inspect.py'))
select = control['reviewed_source']


class OverlaySelectionTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.review=self.root/'reviewed.json'
        self.source=self.root/'operations.py.txt'
        self.source.write_bytes(b'reviewed overlay')
        self.manifest={'candidate_source':self.source.name,
                       'candidate_sha256':hashlib.sha256(self.source.read_bytes()).hexdigest()}

    def test_exact_reviewed_overlay(self):
        self.assertEqual(select(self.manifest,self.review),b'reviewed overlay')

    def test_changed_overlay_denied(self):
        self.source.write_bytes(b'changed after review')
        with self.assertRaises(SystemExit):select(self.manifest,self.review)

    def test_paths_and_nonstring_names_denied(self):
        for name in ('../operations.py.txt',str(self.source),'subdir/operations.py.txt',{},None):
            with self.subTest(name=name),self.assertRaises(SystemExit):
                select({**self.manifest,'candidate_source':name},self.review)

    def test_symlink_even_to_same_directory_denied(self):
        alias=self.root/'alias.txt';alias.symlink_to(self.source)
        with self.assertRaises(SystemExit):
            select({**self.manifest,'candidate_source':alias.name},self.review)

    def test_legacy_selection_still_checks_source_digest(self):
        source=control['ROOT']/'scripts/kandev-agent-docker-operations.py'
        manifest={'candidate_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
        self.assertEqual(select(manifest,self.review),source.read_bytes())
        with self.assertRaises(SystemExit):select({'candidate_sha256':'0'*64},self.review)


if __name__=='__main__':unittest.main(verbosity=2)
