#!/usr/bin/env python3
"""
Template functionality tests for the yamanashi-event-stream-x application.
Tests YAML template loading, date formatting, and post text generation.
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

# Mock dependencies before importing app to avoid dependency issues  
sys.modules['boto3'] = MagicMock()
sys.modules['tweepy'] = MagicMock()
sys.modules['botocore.exceptions'] = MagicMock()

# Import yaml for actual template loading
import yaml

# Add consumer directory to path to import app
consumer_dir = Path(__file__).parent.parent / "consumer"
sys.path.insert(0, str(consumer_dir))

try:
    import app
    TEMPLATE_AVAILABLE = True
except ImportError as e:
    TEMPLATE_AVAILABLE = False
    print(f"Warning: Could not import app module - template tests will be skipped: {e}")


class FixedDatetime(datetime):
    """datetime whose now() is fixed, so year-dependent output is stable."""
    
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 3, 1, 12, 0, tzinfo=tz)


def test_template_config_loading():
    """Test that template configuration loads correctly."""
    print("=== Template Configuration Loading Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    try:
        # Check that template config is loaded via function
        template_config = app.get_template_config()
        assert template_config is not None, "Template config should not be None"
        assert 'template' in template_config, "Template config should have 'template' key"
        assert 'limits' in template_config, "Template config should have 'limits' key"
        assert 'formatting' in template_config, "Template config should have 'formatting' key"
        
        # Check template structure
        template = template_config['template']
        assert 'header' in template, "Template should have header"
        assert 'place_format' in template, "Template should have place_format"
        assert 'group_format' in template, "Template should have group_format"
        
        print("✅ Template configuration loaded successfully")
        return True
        
    except Exception as e:
        print(f"❌ Template loading failed: {e}")
        return False


@patch('app.datetime', FixedDatetime)
def test_date_formatting():
    """Test date formatting with year logic and trailing dash."""
    print("\n=== Date Formatting Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    try:
        # Test current year (2026) - should not include year
        result_2026 = app.format_started_at('2026-03-30T19:00:00+09:00')
        expected_2026 = '3/30(月) 19:00-'
        assert result_2026 == expected_2026, f"Expected '{expected_2026}', got '{result_2026}'"
        print(f"✅ Current year format: {result_2026}")
        
        # Test different year (2027) - should include year
        result_2027 = app.format_started_at('2027-02-01T09:00:00+09:00')
        expected_2027 = '2027/2/1(月) 9:00-'
        assert result_2027 == expected_2027, f"Expected '{expected_2027}', got '{result_2027}'"
        print(f"✅ Different year format: {result_2027}")
        
        # Test past year (2025) - should include year
        result_2025 = app.format_started_at('2025-12-15T14:30:00+09:00')
        expected_2025 = '2025/12/15(月) 14:30-'
        assert result_2025 == expected_2025, f"Expected '{expected_2025}', got '{result_2025}'"
        print(f"✅ Past year format: {result_2025}")
        
        # Test UTC to JST conversion
        result_utc = app.format_started_at('2026-03-30T10:00:00Z')
        expected_utc = '3/30(月) 19:00-'  # 10:00 UTC = 19:00 JST
        assert result_utc == expected_utc, f"Expected '{expected_utc}', got '{result_utc}'"
        print(f"✅ UTC to JST conversion: {result_utc}")
        
        return True
        
    except Exception as e:
        print(f"❌ Date formatting test failed: {e}")
        return False


@patch('app.datetime', FixedDatetime)
def test_post_text_generation():
    """Test post text generation with various combinations."""
    print("\n=== Post Text Generation Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    try:
        # Test minimal event (required fields only)
        minimal_event = {
            'uid': 'minimal-test',
            'title': 'シンプルイベント',
            'started_at': '2026-04-01T14:30:00Z',
            'event_url': 'https://example.com/minimal'
        }
        
        minimal_result = app.build_post_text(minimal_event)
        expected_lines = [
            '🆕✨山梨の新着イベント情報',
            '',
            'シンプルイベント',
            '🗓️4/1(水) 23:30-',
            'https://example.com/minimal'
        ]
        expected_minimal = '\n'.join(expected_lines)
        
        assert minimal_result == expected_minimal, f"Minimal post mismatch:\nExpected:\n{expected_minimal}\nActual:\n{minimal_result}"
        print("✅ Minimal event post generation")
        
        # Test full event (all optional fields)
        full_event = {
            'uid': 'full-test',
            'title': 'Pythonもくもく会',
            'started_at': '2026-03-30T19:00:00+09:00',
            'event_url': 'https://example.com/events/123',
            'place': '山梨県立図書館',
            'group_name': '山梨Python会',
            'hash_tag': '#yamanashi #python'
        }
        
        full_result = app.build_post_text(full_event)
        
        # Check exact post structure and order
        expected_full_lines = [
            '🆕✨山梨の新着イベント情報',
            '',
            'Pythonもくもく会',
            '🗓️3/30(月) 19:00-',
            '📍山梨県立図書館',
            '👥山梨Python会',
            'https://example.com/events/123 #yamanashi #python'
        ]
        expected_full = '\n'.join(expected_full_lines)
        
        assert full_result == expected_full, f"Full post order mismatch:\nExpected:\n{expected_full}\nActual:\n{full_result}"
        print("✅ Full event post generation (order verified)")
        
        print("✅ Full event post generation")
        
        # Test event with different year
        future_event = {
            'uid': 'future-test',
            'title': '新年イベント',
            'started_at': '2027-01-01T09:00:00+09:00',
            'event_url': 'https://example.com/2027'
        }
        
        future_result = app.build_post_text(future_event)
        assert '🗓️2027/1/1(金) 9:00-' in future_result
        print("✅ Future year event post generation")
        
        return True
        
    except Exception as e:
        print(f"❌ Post text generation test failed: {e}")
        return False


@patch('app.datetime', FixedDatetime)
def test_text_truncation():
    """Test text truncation functionality with long content."""
    print("\n=== Text Truncation Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    try:
        # Create an event with very long title
        long_event = {
            'uid': 'long-test',
            'title': 'これは非常に長いイベントタイトルでX（旧Twitter）の文字数制限280文字を超えることを想定したテストケースです。実際の投稿時には適切に切り詰められることを確認します。',
            'started_at': '2026-03-30T19:00:00+09:00',
            'event_url': 'https://example.com/very-long-url-for-testing-truncation',
            'place': '山梨県立図書館の非常に長い会議室名',
            'group_name': '山梨Python会の長いグループ名'
        }
        
        long_result = app.build_post_text(long_event)
        
        # Check that result is within character limit
        template_config = app.get_template_config()
        max_length = template_config['limits']['max_length']
        assert len(long_result) <= max_length, f"Post length {len(long_result)} exceeds limit {max_length}"
        
        # Check that essential elements are preserved
        assert '🆕✨山梨の新着イベント情報' in long_result
        assert '🗓️3/30(月) 19:00-' in long_result
        assert 'https://example.com/very-long-url-for-testing-truncation' in long_result
        
        print(f"✅ Text truncation (length: {len(long_result)}/{max_length})")
        
        return True
        
    except Exception as e:
        print(f"❌ Text truncation test failed: {e}")
        return False


def test_hash_tag_handling():
    """Test hash tag processing."""
    print("\n=== Hash Tag Handling Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    try:
        # Test with hash tag
        with_hashtag = {
            'uid': 'hashtag-test',
            'title': 'テストイベント',
            'started_at': '2026-03-30T19:00:00+09:00',
            'event_url': 'https://example.com/hashtag',
            'hash_tag': '#テスト #山梨'
        }
        
        result_with = app.build_post_text(with_hashtag)
        assert 'https://example.com/hashtag #テスト #山梨' in result_with
        print("✅ With hash tag")
        
        # Test without hash tag
        without_hashtag = {
            'uid': 'no-hashtag-test',
            'title': 'テストイベント',
            'started_at': '2026-03-30T19:00:00+09:00',
            'event_url': 'https://example.com/no-hashtag'
        }
        
        result_without = app.build_post_text(without_hashtag)
        assert result_without.endswith('https://example.com/no-hashtag')
        print("✅ Without hash tag")
        
        return True
        
    except Exception as e:
        print(f"❌ Hash tag handling test failed: {e}")
        return False


def test_error_handling():
    """Test error handling for invalid inputs."""
    print("\n=== Error Handling Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    try:
        # Test invalid date format
        invalid_date = app.format_started_at('invalid-date')
        assert invalid_date == 'invalid-date', "Should return original string for invalid date"
        print("✅ Invalid date handling")
        
        # Test with missing optional fields (should not crash)
        minimal_event = {
            'uid': 'error-test',
            'title': 'エラーテスト',
            'started_at': '2026-03-30T19:00:00+09:00',
            'event_url': 'https://example.com/error'
        }
        
        result = app.build_post_text(minimal_event)
        assert result is not None and len(result) > 0
        print("✅ Missing optional fields handling")
        
        return True
        
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False


def test_event_url_resolution():
    """Test resolving the post URL via the event hub redirect."""
    print("\n=== Event URL Resolution Test ===")
    
    if not TEMPLATE_AVAILABLE:
        print("❌ SKIPPED: Template not available")
        return False
    
    uid = 'event_123@connpass.com'
    original = 'https://example.connpass.com/event/123/'
    hub_url = 'https://hub.yamanashi.dev/event/123'
    
    try:
        cases = [
            (301, hub_url, hub_url),
            (302, hub_url, hub_url),
            (302, '/event/123', hub_url),      # relative Location
            (301, None, original),             # no Location
            (301, 'javascript:x', original),   # not a web URL
            (302, 'http://', original),        # no host
            (302, 'https://hub.yamanashi.dev', original),   # hub top page
            (302, 'https://hub.yamanashi.dev/', original),
            (302, '/?from=event', original),
            (302, '/event/event_123%40connpass.com', original),  # requested URL
            (302, '/event/event_123@connpass.com/', original),
            # raw UTF-8 as decoded by http.client, a space, and an existing escape
            (302, 'https://e.com/イベ ント%20a?x=1&y=2'.encode().decode('latin-1'),
             'https://e.com/%E3%82%A4%E3%83%99%20%E3%83%B3%E3%83%88%20a?x=1&y=2'),
            (200, None, original),
            (404, None, original),
        ]
        for status, location, expected in cases:
            with patch('app.http.client.HTTPSConnection') as conn_class:
                conn = conn_class.return_value
                conn.getresponse.return_value.status = status
                conn.getresponse.return_value.getheader.return_value = location
                result = app.resolve_event_url(uid, original)
                assert result == expected, f"{status} {location}: got {result}"
                assert conn.request.call_args.args == ('GET', '/event/event_123%40connpass.com')
            print(f"✅ Status {status}, Location {location}")
        
        with patch('app.http.client.HTTPSConnection') as conn_class:
            conn_class.return_value.request.side_effect = TimeoutError('timed out')
            assert app.resolve_event_url(uid, original) == original
        print("✅ Falls back on network error")
        
        # The deadline covers the whole lookup, not each socket operation
        with patch('app.http.client.HTTPSConnection') as conn_class, \
             patch('app.HUB_TIMEOUT_SECONDS', 0.1):
            conn_class.return_value.request.side_effect = lambda *a, **k: time.sleep(1)
            started = time.monotonic()
            assert app.resolve_event_url(uid, original) == original
            assert time.monotonic() - started < 0.8
        print("✅ Falls back when the overall deadline passes")
        
        with patch('app.http.client.HTTPSConnection') as conn_class:
            response = conn_class.return_value.getresponse.return_value
            response.status = 301
            response.getheader.return_value = hub_url
            assert app.resolve_event_url(123456, original) == hub_url
        print("✅ Accepts a non-string uid")
        
        # The handler posts the resolved URL but records the original one
        detail = {
            'uid': uid,
            'title': 'テストイベント',
            'started_at': '2026-03-30T19:00:00+09:00',
            'event_url': original
        }
        event = {
            'source': 'yamanashi.tech.events',
            'detail-type': 'event.created',
            'detail': detail
        }
        with patch('app.resolve_event_url', return_value=hub_url), \
             patch('app.is_posted', return_value=False), \
             patch('app.DRY_RUN', False), \
             patch('app.post_to_x') as post, \
             patch('app.mark_posted') as mark:
            response = app.lambda_handler(event, None)
            assert response['statusCode'] == 200, response
            assert post.call_args.args[0].endswith(hub_url)
            assert mark.call_args.args[0]['event_url'] == original
        print("✅ Handler uses resolved URL in post text")
        
        return True
        
    except Exception as e:
        print(f"❌ Event URL resolution test failed: {e}")
        return False


def run_all_tests():
    """Run all template tests."""
    print("🧪 Running Template Functionality Tests")
    print("=" * 50)
    
    tests = [
        test_template_config_loading,
        test_date_formatting,
        test_post_text_generation,
        test_text_truncation,
        test_hash_tag_handling,
        test_error_handling,
        test_event_url_resolution
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"❌ Test {test.__name__} crashed: {e}")
    
    print("\n" + "=" * 50)
    print(f"🧪 Test Results: {passed}/{total} passed")
    
    if passed == total:
        print("🎉 All template tests passed!")
    else:
        print("⚠️  Some tests failed - check output above")
    
    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)