from types import SimpleNamespace
from unittest import mock

from django.test import TestCase, override_settings
from firebase_admin import messaging

from .models import PushDevice, Visit
from .notify import process_visit, send_push


@override_settings(FIREBASE_SERVICE_ACCOUNT_FILE='/nonexistent.json')
class VisitLoggingTests(TestCase):
    def setUp(self):
        # Run the background job inline and without network calls.
        patcher = mock.patch('visitors.middleware.process_visit_async')
        self.job = patcher.start()
        self.addCleanup(patcher.stop)

    def test_records_request_details_and_hides_secrets(self):
        self.client.get('/?ref=x', HTTP_USER_AGENT='Mozilla/5.0 (Windows NT 10.0) Chrome/120.0 Safari/537.36',
                        HTTP_REFERER='https://google.com/', HTTP_X_FORWARDED_FOR='8.8.8.8, 10.0.0.1',
                        HTTP_COOKIE='sessionid=secret')
        v = Visit.objects.get()
        self.assertEqual((v.ip, v.path, v.query_string, v.status_code), ('8.8.8.8', '/', 'ref=x', 200))
        self.assertEqual((v.browser, v.os, v.device, v.is_bot), ('Chrome', 'Windows', 'Desktop', False))
        self.assertEqual(v.headers['Cookie'], '[hidden]')
        self.assertTrue(v.is_new_visitor)
        self.job.assert_called_once()
        self.assertTrue(self.job.call_args.kwargs['notify'])

    def test_returning_visitor_reuses_cookie(self):
        self.client.get('/')
        self.client.get('/')
        first, second = Visit.objects.order_by('id')
        self.assertEqual(first.visitor_id, second.visitor_id)
        self.assertFalse(second.is_new_visitor)

    def test_static_and_service_worker_not_recorded(self):
        self.client.get('/static/css/style.css')
        self.client.get('/firebase-messaging-sw.js')
        self.assertEqual(Visit.objects.count(), 0)

    def test_admin_pages_recorded_without_notification(self):
        self.client.get('/admin/login/')
        self.assertEqual(Visit.objects.count(), 1)
        self.assertFalse(self.job.call_args.kwargs['notify'])


class PushTests(TestCase):
    def setUp(self):
        self.good = PushDevice.objects.create(token='good-token')
        self.stale = PushDevice.objects.create(token='stale-token')
        patcher = mock.patch('visitors.notify.firebase_app', return_value=object())
        patcher.start()
        self.addCleanup(patcher.stop)

    def _response(self):
        return SimpleNamespace(
            success_count=1, failure_count=1,
            responses=[SimpleNamespace(success=True, exception=None),
                       SimpleNamespace(success=False, exception=messaging.UnregisteredError('gone'))],
        )

    def test_sends_to_all_devices_and_disables_stale_tokens(self):
        with mock.patch('firebase_admin.messaging.send_each_for_multicast', return_value=self._response()) as send:
            sent, failed = send_push('Title', 'Body', link='https://example.com/admin/', data={'visit_id': 5})
        message = send.call_args.args[0]
        self.assertEqual(message.tokens, ['good-token', 'stale-token'])
        self.assertEqual(message.notification.title, 'Title')
        self.assertEqual(message.data, {'visit_id': '5'})
        self.assertEqual((sent, failed), (1, 1))
        self.stale.refresh_from_db()
        self.good.refresh_from_db()
        self.assertFalse(self.stale.is_active)
        self.assertIsNotNone(self.good.last_used_at)

    def test_process_visit_marks_notified(self):
        visit = Visit.objects.create(visitor_id='abc', method='GET', path='/', full_url='http://x/', ip='127.0.0.1',
                                     browser='Chrome', os='Android', is_new_visitor=True)
        with mock.patch('firebase_admin.messaging.send_each_for_multicast', return_value=self._response()) as send:
            process_visit(visit.pk, admin_url='https://example.com/admin/visitors/visit/1/')
        visit.refresh_from_db()
        self.assertTrue(visit.notified)
        self.assertEqual(visit.country, 'Local network')
        self.assertIn('New visitor', send.call_args.args[0].notification.title)
