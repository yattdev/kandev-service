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
        self.assertEqual(receipt['source_scope'], 'selected-closure-v2')
        self.assertLess(receipt['source_bytes'], 1024)
        with tarfile.open(self.archive) as archive:
            names = archive.getnames()
            self.assertIn('backend/src/test/java/FreshInstallMigrationTest.java', names)
            self.assertIn('.kandev-test-worker/maven-repository/synthetic.jar', names)
            self.assertNotIn('omitted-large-file', names)
            self.assertNotIn('selected-inputs.json', names)
        self.assertEqual(receipt['selected_metadata_sha256'], worker.selected_metadata_identity(self.root, selected))
        self.assertFalse(receipt['whole_task_metadata_verified'])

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

    def test_unselected_candidate_drift_is_outside_selected_assurance(self):
        selected = self.select()
        receipt = worker.seal_selected_source(self.root, self.archive, selected)
        (self.root / 'new-unselected-deliverable').write_text('new current candidate')
        self.assertEqual(receipt['selected_metadata_sha256'], worker.selected_metadata_identity(self.root, selected))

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


    def test_selected_sealing_never_calls_whole_workspace_census(self):
        selected=self.select()
        with mock.patch.object(worker,'source_metadata_identity',side_effect=AssertionError('unrelated census forbidden')):
            result=worker.seal_selected_source(self.root,self.archive,selected)
        self.assertEqual(result['metadata_scope'],'selected-closure-v2')
        self.assertFalse(result['whole_task_metadata_verified'])
        self.assertNotIn('whole_task_metadata_sha256',result)

    def test_root_is_not_enumerated_and_omitted_paths_are_not_opened(self):
        omitted=self.root/'unrelated';omitted.mkdir();(omitted/'private.env').write_text('synthetic secret sentinel')
        original_scandir=os.scandir;original_open=os.open
        def scandir(path):
            actual=Path(os.readlink('/proc/self/fd/'+str(path))) if isinstance(path,int) else Path(path)
            self.assertNotEqual(actual,self.root);self.assertFalse(actual.is_relative_to(omitted))
            return original_scandir(path)
        def open_(path,flags,*args,**kwargs):
            if isinstance(path,(str,bytes,os.PathLike)):
                value=os.fsdecode(path);self.assertNotIn('unrelated',value)
            return original_open(path,flags,*args,**kwargs)
        # No real /proc reads: fd paths are tracked by the test's synthetic opens.
        directories={}
        def tracked_open(path,flags,*args,**kwargs):
            fd=open_(path,flags,*args,**kwargs)
            parent=directories.get(kwargs.get('dir_fd'))
            actual=Path(os.fsdecode(path))
            directories[fd]=(parent/actual if parent and not actual.is_absolute() else actual)
            return fd
        dup=os.dup
        def tracked_dup(fd):
            result=dup(fd);directories[result]=directories[fd];return result
        def tracked_scandir(fd):
            actual=directories[fd];self.assertNotEqual(actual,self.root);self.assertFalse(actual.is_relative_to(omitted))
            return original_scandir(fd)
        with mock.patch.object(worker.os,'open',side_effect=tracked_open),mock.patch.object(worker.os,'dup',side_effect=tracked_dup),mock.patch.object(worker.os,'scandir',side_effect=tracked_scandir):
            selected=self.select();worker.seal_selected_source(self.root,self.archive,selected)

    def test_private_inputs_reject_before_open_even_from_forged_manifest(self):
        private=self.root/'backend/.env';private.write_text('synthetic credential')
        with self.assertRaises(worker.WorkerError):self.manifest(['backend/.env'])
        with self.assertRaises(worker.WorkerError):self.manifest(['backend'])
        document=self.manifest();document['files'][0]['path']='backend/.env'
        with self.assertRaises(worker.WorkerError):self.select(document)

    def test_unrelated_sibling_changes_do_not_invalidate_selected_scope(self):
        selected=self.select();before=worker.selected_metadata_identity(self.root,selected)
        (self.root/'omitted-dir').mkdir();(self.root/'backend/omitted-sibling').mkdir()
        (self.root/'omitted-dir/file').write_text('unrelated')
        self.assertEqual(worker.selected_metadata_identity(self.root,selected),before)
        worker.seal_selected_source(self.root,self.archive,selected)
        self.assertEqual(worker.selected_metadata_identity(self.root,selected),before)

    def test_closure_budget_counts_root_ancestors_and_control_at_boundary(self):
        document=self.manifest()
        paths,_=worker.selected_layout(document,'selected-inputs.json')
        required=len(paths);path_bytes=sum(len(os.fsencode(p)) for p in paths)
        self.assertGreater(required,len(document['files'])+len(document['directories']))
        with mock.patch.object(worker,'MAX_FILES',required),mock.patch.object(worker,'MAX_SELECTION_MANIFEST',path_bytes):
            self.assertEqual(worker.selected_layout(document,'selected-inputs.json')[0],paths)
        with mock.patch.object(worker,'MAX_FILES',required-1),self.assertRaises(worker.WorkerError):
            worker.selected_layout(document,'selected-inputs.json')
        with mock.patch.object(worker,'MAX_SELECTION_MANIFEST',path_bytes-1),self.assertRaises(worker.WorkerError):
            worker.selected_layout(document,'selected-inputs.json')

    def test_generation_budget_counts_transit_ancestors_before_opening_children(self):
        opened=mock.Mock(wraps=worker.selection_open)
        with mock.patch.object(worker,'MAX_FILES',3),mock.patch.object(worker,'selection_open',opened),self.assertRaises(worker.WorkerError):
            self.manifest(['backend/src'])
        self.assertEqual([call.args[1] for call in opened.call_args_list],['backend/src'])

    def test_content_bytes_at_and_above_unchanged_quota(self):
        document=self.manifest();size=sum(e['bytes'] for e in document['files'])
        with mock.patch.object(worker,'MAX_SOURCE',size):self.manifest()
        with mock.patch.object(worker,'MAX_SOURCE',size-1),self.assertRaises(worker.WorkerError):self.manifest()

    def test_selected_ownership_mode_file_and_control_changes_reject(self):
        for field in ('identity','mode','control'):
            with self.subTest(field=field):
                selected=self.select()
                if field=='identity':selected['document']['files'][0]['identity'][-1]+=1
                elif field=='mode':(self.root/'backend/pom.xml').chmod(0o600)
                else:self.control.rename(self.root/'old-manifest');self.control.write_text('{}')
                with self.assertRaises(worker.WorkerError):worker.selected_metadata_identity(self.root,selected)
                (self.root/'backend/pom.xml').chmod(0o644)

    def test_ancestor_replacement_and_forged_closure_are_denied(self):
        document=self.manifest();document['ancestors'][0]['identity'][1]+=1
        with self.assertRaises(worker.WorkerError):self.select(document)
        document=self.manifest();document['ancestors'].append({'path':'unrelated','identity':[1]*5})
        with self.assertRaises(worker.WorkerError):self.select(document)

    def test_all_private_path_forms_deny_before_open(self):
        for value in ('.git/config','backend/.env.production','.copilot/session','.ssh/id_rsa',
                      '.kandev/task-instructions.env','.kandev-test-worker/private.json','.git-credentials',
                      'src/.aws/credentials'):
            with self.subTest(path=value),mock.patch.object(worker,'selection_open') as opened,self.assertRaises(worker.WorkerError):
                self.manifest([value])
            opened.assert_not_called()

    def test_legacy_v1_preserves_its_whole_task_assurance(self):
        document=worker._build_source_manifest_v1(self.root,self.cwd,self.owner,ARGV,
            ['backend/pom.xml','backend/src'],PROVENANCE)
        selected=self.select(document)
        self.assertEqual(selected['document']['version'],1)
        with mock.patch.object(worker,'source_metadata_identity',side_effect=worker.WorkerError('legacy whole-root quota')):
            with self.assertRaisesRegex(worker.WorkerError,'legacy whole-root quota'):
                worker.seal_selected_source(self.root,self.archive,selected)

    def test_copy_checks_file_descriptor_identity_before_archiving(self):
        selected=self.select();target=self.root/'backend/pom.xml'
        original=tarfile.TarFile.addfile;copied=[];changed=False
        def addfile(archive,record,fileobj=None):
            nonlocal changed
            if record.isdir() and not changed:
                data=target.read_bytes();target.unlink();target.write_bytes(data);target.chmod(0o600);changed=True
            if record.name=='backend/pom.xml':copied.append(record.name)
            return original(archive,record,fileobj)
        with mock.patch.object(tarfile.TarFile,'addfile',side_effect=addfile,autospec=True),self.assertRaisesRegex(worker.WorkerError,'identity changed before copy'):
            worker.seal_selected_source(self.root,self.archive,selected)
        self.assertEqual(copied,[]);self.assertFalse(self.archive.exists())

    def test_copy_checks_transit_parent_identity_before_using_its_mode(self):
        selected=self.select();target=self.root/'backend';original=worker.selection_open;changed=False
        # Metadata preflight opens transit parents too; target the byte copier
        # after its exclusive archive has been created.
        def opened(fd,path):
            nonlocal changed
            if path=='backend' and self.archive.exists() and not changed:
                target.chmod(0o700);changed=True
            return original(fd,path)
        with mock.patch.object(worker,'selection_open',side_effect=opened),self.assertRaisesRegex(worker.WorkerError,'ancestor changed before copy'):
            worker.seal_selected_source(self.root,self.archive,selected)
        self.assertFalse(self.archive.exists())

    def test_worker_control_exception_is_only_an_unarchived_sibling(self):
        worker.selected_path('.kandev-test-worker/source-manifest.json',control=True)
        for path in ('.kandev-test-worker/maven-repository/private.json','.kandev-test-worker/hidden/manifest.json'):
            with self.assertRaises(worker.WorkerError):worker.selected_path(path,control=True)


if __name__ == '__main__':
    unittest.main()
