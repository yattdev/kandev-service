#!/usr/bin/env python3
"""Synthetic selected-candidate tests. Network/live process/dispatch denied."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tarfile
import unittest
from unittest import mock
import test_test_worker as base

worker = base.worker
ARGV = ['mvn', '-B', '--no-transfer-progress', '-Dtest=FreshInstallMigrationTest', 'test']
PROVENANCE = {'control_sha256': 'a' * 64, 'policy_sha256': 'b' * 64}


class SelectionTests(base.OfflineCase):
    def setUp(self):
        super().setUp()
        self.root = self.base / 'task'
        (self.root / 'backend/src/test/java').mkdir(parents=True)
        (self.root / 'backend/pom.xml').write_text('<project>synthetic</project>')
        (self.root / 'backend/src/test/java/FreshInstallMigrationTest.java').write_text('synthetic untracked test')
        (self.root / '.kandev-test-worker/maven-repository').mkdir(parents=True)
        (self.root / '.kandev-test-worker/maven-repository/synthetic.jar').write_bytes(b'own task dependency')
        self.owner = {**base.OWNER, 'execution_workspace_path': str(self.root)}
        self.cwd = self.root / 'backend'
        self.archive = self.base / 'selected.tar'
        self.control = self.root / 'selected-inputs.json'

    def manifest(self, includes=None):
        return worker.build_source_manifest(self.root, self.cwd, self.owner, ARGV,
            includes or ['backend/pom.xml', 'backend/src', '.kandev-test-worker/maven-repository'], PROVENANCE)

    def select(self, document=None, argv=None, owner=None, provenance=None):
        self.control.write_text(json.dumps(document or self.manifest()))
        return worker.load_source_manifest(self.root, 'selected-inputs.json', self.cwd,
                                          owner or self.owner, argv or ARGV, provenance or PROVENANCE)

    def test_selected_source_supports_untracked_tests_cache_and_oversized_omitted_data(self):
        with (self.root / 'omitted-large-file').open('wb') as stream:
            stream.truncate(worker.MAX_SOURCE + 1)
        selected = self.select()
        receipt = worker.seal_selected_source(self.root, self.archive, selected)
        self.assertEqual(receipt['source_scope'], 'selected-files-v1')
        self.assertLess(receipt['source_bytes'], 1024)
        with tarfile.open(self.archive) as archive:
            names = archive.getnames()
            self.assertIn('backend/src/test/java/FreshInstallMigrationTest.java', names)
            self.assertIn('.kandev-test-worker/maven-repository/synthetic.jar', names)
            self.assertNotIn('omitted-large-file', names)
            self.assertNotIn('selected-inputs.json', names)
        self.assertEqual(receipt['whole_task_metadata_sha256'], worker.source_metadata_identity(self.root))

    def test_owner_root_cwd_command_control_and_policy_are_exact(self):
        document = self.manifest()
        for field, value in [('owner', {**self.owner, 'session_id': base.OTHER}), ('root', '/foreign'),
                             ('cwd', 'other'), ('argv_sha256', 'c' * 64),
                             ('control_sha256', 'c' * 64), ('policy_sha256', 'c' * 64)]:
            changed = {**document, field: value}
            with self.subTest(field=field), self.assertRaises(worker.WorkerError):
                self.select(changed)

    def test_relative_alias_foreign_and_duplicate_paths_are_denied(self):
        for path in ('../foreign', '/etc/passwd', '.', 'backend//src', 'backend/./pom.xml'):
            with self.subTest(path=path), self.assertRaises(worker.WorkerError):
                self.manifest([path])
        with self.assertRaises(worker.WorkerError):
            self.manifest(['backend/src', 'backend/src/test/java/FreshInstallMigrationTest.java'])

    def test_symlinks_hard_links_and_special_selected_children_are_not_silently_omitted(self):
        bad = self.root / 'backend/src/bad'
        foreign = self.base / 'outside'; foreign.write_text('synthetic secret sentinel')
        bad.symlink_to(foreign)
        with self.assertRaises(worker.WorkerError): self.manifest()
        bad.unlink()
        os.link(foreign, bad)
        with self.assertRaises(worker.WorkerError): self.manifest()
        bad.unlink()
        os.mkfifo(bad)
        with self.assertRaises(worker.WorkerError): self.manifest()

    def test_changed_manifest_or_selected_content_rejects_and_removes_only_own_archive(self):
        selected = self.select()
        (self.root / 'backend/pom.xml').write_text('changed candidate')
        with self.assertRaises(worker.WorkerError):
            worker.seal_selected_source(self.root, self.archive, selected)
        self.assertFalse(self.archive.exists())
        selected = self.select()
        self.control.write_text('{}')
        with self.assertRaises(worker.WorkerError):
            worker.seal_selected_source(self.root, self.archive, selected)
        self.assertFalse(self.archive.exists())

    def test_unselected_candidate_drift_is_still_detectable(self):
        selected = self.select()
        receipt = worker.seal_selected_source(self.root, self.archive, selected)
        (self.root / 'new-unselected-deliverable').write_text('new current candidate')
        self.assertNotEqual(receipt['whole_task_metadata_sha256'], worker.source_metadata_identity(self.root))

    def test_new_untracked_selected_child_invalidates_directory_membership(self):
        document = self.manifest()
        (self.root / 'backend/src/new-untracked-test.java').write_text('new selected deliverable')
        with self.assertRaisesRegex(worker.WorkerError, 'membership changed'):
            self.select(document)

    def test_empty_selected_directories_are_preserved_and_pinned(self):
        (self.root / 'backend/src/empty').mkdir()
        selected = self.select()
        worker.seal_selected_source(self.root, self.archive, selected)
        with tarfile.open(self.archive) as archive:
            self.assertTrue(archive.getmember('backend/src/empty').isdir())

    def test_control_inside_selected_directory_cannot_be_self_referential(self):
        self.control = self.root / 'backend/src/selection.json'
        self.control.write_text(json.dumps(self.manifest()))
        with self.assertRaises(worker.WorkerError):
            worker.load_source_manifest(self.root, 'backend/src/selection.json', self.cwd,
                                        self.owner, ARGV, PROVENANCE)

    def test_closed_schema_duplicate_keys_and_typed_owner_are_enforced(self):
        document = self.manifest()
        invalid = [dict(document, unexpected=True), dict(document, version=True),
                   dict(document, owner={**self.owner, 'ownership_generation': True}),
                   dict(document, directories=[*document['directories'], document['directories'][0]]),
                   dict(document, directories=[{'path': 'backend/src', 'identity': [False] * 7}]),
                   dict(document, files=[*document['files'], document['files'][0]])]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(worker.WorkerError):
                self.select(value)
        raw = json.dumps(document)
        self.control.write_text(raw[:-1] + ',"version":1}')
        with self.assertRaises(worker.WorkerError):
            worker.load_source_manifest(self.root, 'selected-inputs.json', self.cwd,
                                        self.owner, ARGV, PROVENANCE)

    def test_selected_parent_symlink_replacement_cannot_read_foreign_source(self):
        selected = self.select()
        moved = self.root / 'original-backend'
        (self.root / 'backend').rename(moved)
        foreign = self.base / 'foreign'; foreign.mkdir()
        (foreign / 'pom.xml').write_text('foreign sentinel never admitted')
        (self.root / 'backend').symlink_to(foreign, target_is_directory=True)
        with self.assertRaises(worker.WorkerError):
            worker.seal_selected_source(self.root, self.archive, selected)
        self.assertFalse(self.archive.exists())

    def test_traversal_metadata_and_parent_expansion_have_independent_bounds(self):
        with mock.patch.object(worker, 'MAX_FILES', 3), self.assertRaises(worker.WorkerError):
            self.manifest()
        with mock.patch.object(worker, 'MAX_FILES', 3), self.assertRaises(worker.WorkerError):
            worker.source_metadata_identity(self.root)
        deep = [{'path': 'a/b/c/d/e/f', 'bytes': 1, 'sha256': '0' * 64}]
        with mock.patch.object(worker, 'MAX_FILES', 4), self.assertRaises(worker.WorkerError):
            worker.selection_parents(deep)
        with mock.patch.object(worker, 'MAX_SELECTION_MANIFEST', 4), self.assertRaises(worker.WorkerError):
            worker.selection_parents(deep)

    def test_short_archive_write_is_failure_and_existing_archive_is_preserved(self):
        selected = self.select()
        original = os.fdopen
        class ShortWriter:
            def __init__(self, stream): self.stream = stream
            def __enter__(self): self.stream.__enter__(); return self
            def __exit__(self, *args): return self.stream.__exit__(*args)
            def write(self, data): return 0
        def fdopen(fd, mode, *args, **kwargs):
            stream = original(fd, mode, *args, **kwargs)
            return ShortWriter(stream) if mode == 'wb' else stream
        with mock.patch.object(worker.os, 'fdopen', side_effect=fdopen), self.assertRaises(worker.WorkerError):
            worker.seal_selected_source(self.root, self.archive, selected)
        self.assertFalse(self.archive.exists())
        self.archive.write_bytes(b'existing unrelated archive')
        with self.assertRaises(FileExistsError):
            worker.seal_selected_source(self.root, self.archive, selected)
        self.assertEqual(self.archive.read_bytes(), b'existing unrelated archive')


if __name__ == '__main__':
    unittest.main()
