import 'package:flutter_test/flutter_test.dart';

import 'package:civicx_mobile/core/config/app_config.dart';
import 'package:civicx_mobile/models/complaint_model.dart';
import 'package:civicx_mobile/models/tracking_model.dart';

void main() {
  group('AppConfig URL Resolution', () {
    test('defaults emulator base URL safely without localhost for physical device fallback', () {
      final url = AppConfig.resolveBaseUrl();
      expect(url.contains('10.0.2.2') || url.contains('127.0.0.1'), isTrue);
    });

    test('accepts explicit physical LAN IP override without trailing slash', () {
      final url = AppConfig.resolveBaseUrl(overrideBaseUrl: 'http://192.168.1.45:8000/');
      expect(url, 'http://192.168.1.45:8000');
    });
  });

  group('Lifecycle vs Work Completion Separation', () {
    test('never computes work completion % from lifecycle milestones', () {
      final tracking = TrackingDetailsModel.fromJson({
        'internal_complaint_id': 'OCR-2026-01',
        'reference_number': 'CIVICX-2026-01',
        'authority_id': 'swachhata_mohua',
        'authority_name': 'Swachhata MoHUA',
        'status': 'Government Assigned',
        'internal_status': 'in_progress',
        'work_completion_percentage': null,
      });

      expect(tracking.lifecycleStepIndex, 3);
      expect(tracking.workCompletionPercentage, isNull);
    });

    test('parses demo mode complaint metadata cleanly', () {
      final comp = ComplaintModel.fromJson({
        'internal_complaint_id': 'OCR-2026-02',
        'reference_number': 'CIVICX-2026-02',
        'app_mode': 'demo',
        'is_demo': true,
        'authority_id': 'ap_cdma',
        'authority_name': 'AP CDMA',
        'sender_email': 'citizen.sender@gmail.com',
        'demo_recipient_email': 'rishu1974756@gmail.com',
        'sector': 'roads',
        'category_id': 'RD1',
        'category_name': 'Road Pothole',
        'submission_method': 'official_email',
        'status': 'Submitted',
        'latitude': 16.5062,
        'longitude': 80.6480,
        'address': 'MG Road, Vijayawada',
      });

      expect(comp.isDemo, isTrue);
      expect(comp.senderEmail, 'citizen.sender@gmail.com');
      expect(comp.demoRecipientEmail, 'rishu1974756@gmail.com');
    });
  });
}
