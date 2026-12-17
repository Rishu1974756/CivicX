import 'package:flutter_test/flutter_test.dart';

import 'package:civicx_mobile/core/utils/app_logger.dart';
import 'package:civicx_mobile/core/utils/validators.dart';
import 'package:civicx_mobile/services/oauth_service.dart';

void main() {
  group('Validators', () {
    test('validates emails, Indian mobile numbers, and passwords strictly', () {
      expect(Validators.email('bad-email'), isNotNull);
      expect(Validators.email('citizen@example.com'), isNull);

      expect(Validators.indianMobile('12345'), isNotNull);
      expect(Validators.indianMobile('+91 9876543210'), isNull);

      expect(Validators.password('short'), isNotNull);
      expect(Validators.password('ValidPass@2026'), isNull);
    });
  });

  group('Log Secret Redaction', () {
    test('masks bearer tokens and Google API keys cleanly', () {
      const sample = 'Header Authorization Bearer eyJhbGciOiJIUzI1NiJ9.secret and AIzaSyDummyKey12345';
      final redacted = AppLogger.redact(sample);
      expect(redacted.contains('eyJhbGci'), isFalse);
      expect(redacted.contains('AIzaSy'), isFalse);
      expect(redacted.contains('[REDACTED]'), isTrue);
    });
  });

  group('Google Sign-In Diagnostics', () {
    test('surfaces actionable ApiException 10 and 12500 errors instead of generic messages', () {
      final devErr = OAuthService.formatGooglePlatformError(
        code: 'sign_in_failed',
        message: 'com.google.android.gms.common.api.ApiException: 10: ',
      );
      expect(devErr.contains('ApiException 10'), isTrue);
      expect(devErr.contains('com.civicx.app'), isTrue);

      final consentErr = OAuthService.formatGooglePlatformError(
        code: 'sign_in_failed',
        message: 'com.google.android.gms.common.api.ApiException: 12500: ',
      );
      expect(consentErr.contains('ApiException 12500'), isTrue);

      final genericCodeErr = OAuthService.formatGooglePlatformError(
        code: 'play_services_error',
        message: 'Missing service',
      );
      expect(genericCodeErr.contains('[play_services_error]'), isTrue);
      expect(genericCodeErr.contains('Missing service'), isTrue);
    });
  });
}
