import 'package:flutter/foundation.dart';

/// Safe logging utility that masks Bearer JWTs, OAuth tokens, and sensitive fields.
class AppLogger {
  AppLogger._();

  static final RegExp _tokenPattern = RegExp(
    r'(Bearer\s+[A-Za-z0-9\-_\.]+|token["\s:=]+[A-Za-z0-9\-_\.]+|AIza[0-9A-Za-z\-_]+)',
    caseSensitive: false,
  );

  static String redact(String raw) {
    return raw.replaceAll(_tokenPattern, '[REDACTED]');
  }

  static void info(String tag, String message) {
    if (kDebugMode) {
      debugPrint('[$tag] ${redact(message)}');
    }
  }

  static void warn(String tag, String message) {
    if (kDebugMode) {
      debugPrint('[WARN][$tag] ${redact(message)}');
    }
  }
}
