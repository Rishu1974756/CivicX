import 'dart:io' show Platform;

enum CivicXEnvironment { emulator, device, production }

/// Environment-aware backend URL & security configuration for CivicX Mobile.
/// Supports Android Emulator (`10.0.2.2`), Physical LAN Devices, and HTTPS Production.
/// Never embeds API secrets or OAuth client secrets.
class AppConfig {
  AppConfig._();

  static const String _rawEnv = String.fromEnvironment(
    'CIVICX_ENV',
    defaultValue: 'emulator',
  );

  static const String _rawBaseUrl = String.fromEnvironment(
    'CIVICX_API_BASE_URL',
    defaultValue: '',
  );

  static const bool allowDemoGallery = bool.fromEnvironment(
    'CIVICX_ALLOW_DEMO_GALLERY',
    defaultValue: false,
  );

  static const bool fcmEnabled = bool.fromEnvironment(
    'CIVICX_FCM_ENABLED',
    defaultValue: false,
  );

  static CivicXEnvironment get environment {
    switch (_rawEnv.toLowerCase()) {
      case 'production':
      case 'prod':
        return CivicXEnvironment.production;
      case 'device':
      case 'lan':
        return CivicXEnvironment.device;
      default:
        return CivicXEnvironment.emulator;
    }
  }

  static bool get isProduction => environment == CivicXEnvironment.production;

  /// Resolves safe API base URL:
  /// - Emulator (Android): http://10.0.2.2:8000 (iOS Simulator: http://127.0.0.1:8000)
  /// - Physical LAN Device: set via `--dart-define=CIVICX_API_BASE_URL=http://<LAN_IP>:8000`
  /// - Production: must use HTTPS URL (`--dart-define=CIVICX_API_BASE_URL=https://...`)
  static String resolveBaseUrl({String? overrideBaseUrl}) {
    final explicit = (overrideBaseUrl ?? _rawBaseUrl).trim();
    if (explicit.isNotEmpty) {
      final cleaned = explicit.endsWith('/') ? explicit.substring(0, explicit.length - 1) : explicit;
      if (isProduction && !cleaned.startsWith('https://')) {
        throw StateError('Production mobile builds require HTTPS backend URL.');
      }
      return cleaned;
    }

    switch (environment) {
      case CivicXEnvironment.production:
        throw StateError(
          'Production backend HTTPS URL must be provided via --dart-define=CIVICX_API_BASE_URL=https://...',
        );
      case CivicXEnvironment.device:
        throw StateError(
          'Physical device mode requires your development LAN IP via --dart-define=CIVICX_API_BASE_URL=http://<LAN_IP>:8000 (never localhost).',
        );
      case CivicXEnvironment.emulator:
        try {
          if (Platform.isIOS) return 'http://127.0.0.1:8000';
        } catch (_) {
          // Safe fallback in non-dart:io test environments
        }
        return 'http://10.0.2.2:8000';
    }
  }

  /// Safe resolved base URL with non-throwing fallback for initial widget bootstrap/tests.
  static String get baseUrl {
    try {
      return resolveBaseUrl();
    } catch (_) {
      return 'http://10.0.2.2:8000';
    }
  }
}
