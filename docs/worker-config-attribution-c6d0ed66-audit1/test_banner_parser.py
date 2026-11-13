"""Owned synthetic bytes only; no real logs or application execution."""
import hashlib
import importlib.util
import json
from pathlib import Path
import types
import unittest

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
source=HERE/'banner-parser-candidate.py.txt'
parser=types.ModuleType('inert_banner_candidate')
exec(compile(source.read_bytes(),str(source),'exec'),parser.__dict__)
legacy=types.ModuleType('unchanged_v2')
old=REPO/'scripts/kandev-worker-job-evidence.py'
raw=old.read_bytes()
assert len(raw)==12716 and hashlib.sha256(raw).hexdigest()=='a99cb2f670afaba54d744c21af9db558863fb235e79bcb5bdee6fb8cb4d09e31'
exec(compile(raw,str(old),'exec'),legacy.__dict__)
BANNER=b'The following 1 profile is active: "test"'

class BannerTests(unittest.TestCase):
    def test_known_single_banner(self):
        self.assertEqual(parser.markers(BANNER)['known_test_active_banner_text_candidates'],1)
    def test_logger_prefix_and_both_streams(self):
        result=parser.project(b'[INFO] : '+BANNER,b'2026-11-13 INFO : '+BANNER)
        self.assertEqual(result['totals']['known_test_active_banner_text_candidates'],2)
    def test_multi_profile_redaction(self):
        result=parser.project(b'The following 2 profiles are active: "test", "PRIVATE_SYNTHETIC_NAME"',b'')
        self.assertEqual(result['totals']['known_test_active_banner_text_candidates'],1)
        self.assertNotIn('PRIVATE_SYNTHETIC_NAME',json.dumps(result))
    def test_other_and_fallback_redact_names(self):
        result=parser.project(b'The following 1 profile is active: "PRIVATE_SYNTHETIC_NAME"',
                             b'No active profile set, falling back to 1 default profile: "PRIVATE_SYNTHETIC_NAME"')
        self.assertEqual(result['totals']['other_active_banner_text_candidates_redacted'],1)
        self.assertEqual(result['totals']['default_profile_banner_text_candidates_redacted'],1)
        self.assertNotIn('PRIVATE_SYNTHETIC_NAME',json.dumps(result))
    def test_inactive_text_demonstrates_v2_false_positive(self):
        text=b'profiles are inactive: "test"'
        self.assertEqual(legacy.markers(text)['known_test_active_profile_marker_count'],1)
        self.assertEqual(parser.markers(text)['known_test_active_banner_text_candidates'],0)
    def test_merged_context_text_demonstrates_v2_false_positive(self):
        text=b'Failure context: activeProfiles = ["test"], selectors = [spring.profiles.active]'
        self.assertEqual(legacy.markers(text)['known_test_active_profile_marker_count'],1)
        self.assertEqual(parser.markers(text)['known_test_active_banner_text_candidates'],0)
    def test_explanatory_text_is_not_a_banner(self):
        text=b'configured profiles may become active: "test"'
        self.assertEqual(legacy.markers(text)['known_test_active_profile_marker_count'],1)
        self.assertEqual(parser.markers(text)['known_test_active_banner_text_candidates'],0)
    def test_invalid_grammar_and_count_do_not_match(self):
        for text in (b'The following 1 profiles are active: "test"', b'The following 2 profiles are active: "test"',
                     b'The following 0 profiles are active: "test"', b'The following 1 profile is active: \'test\''):
            with self.subTest(text=text):self.assertEqual(parser.markers(text)['known_test_active_banner_text_candidates'],0)
    def test_trailing_diagnostic_text_is_not_matched(self):
        self.assertEqual(parser.markers(BANNER+b' (diagnostic echo)')['known_test_active_banner_text_candidates'],0)
    def test_quoted_banner_echo_still_is_not_an_authenticated_event(self):
        result=parser.project(b'cached message: '+BANNER,b'')
        self.assertEqual(result['totals']['known_test_active_banner_text_candidates'],1)
        self.assertFalse(result['matching_text_is_authenticated_boot_event'])
        self.assertFalse(result['per_context_profile_activation_proven'])
        self.assertFalse(result['resource_consumption_proven'])
    def test_empty_input_is_not_inactivity_proof(self):
        result=parser.project(b'',b'')
        self.assertEqual(sum(result['totals'].values()),0)
        self.assertFalse(result['zero_count_proves_inactive_profile'])
    def test_no_unbounded_integer_conversion(self):
        self.assertEqual(parser.markers(b'The following '+b'9'*5000+b' profiles are active: "test"')['known_test_active_banner_text_candidates'],0)
    def test_type_and_combined_size_bound(self):
        for args in (('private',b''),(b'',None)):
            with self.assertRaises(ValueError):parser.project(*args)
        previous=parser.MAX_STREAM_BYTES
        try:
            parser.MAX_STREAM_BYTES=2
            with self.assertRaises(ValueError):parser.project(b'aa',b'b')
        finally:parser.MAX_STREAM_BYTES=previous
    def test_control_and_canary_bodies_never_export(self):
        result=parser.project(b'PRIVATE_SYNTHETIC_BODY\n'+BANNER,b'\x1b[31mPRIVATE_SYNTHETIC_BODY')
        self.assertNotIn('PRIVATE_SYNTHETIC_BODY',json.dumps(result))
        self.assertFalse(result['root_cause_proven'])
    def test_accepted_legacy_source_preserved(self):
        self.assertEqual(hashlib.sha256(old.read_bytes()).hexdigest(),
                         'a99cb2f670afaba54d744c21af9db558863fb235e79bcb5bdee6fb8cb4d09e31')

if __name__=='__main__':unittest.main()
