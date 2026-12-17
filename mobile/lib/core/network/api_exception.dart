/// Typed HTTP/Network error mapped cleanly from CivicX FastAPI JSON error envelopes.
class ApiException implements Exception {
  final String message;
  final int statusCode;
  final String errorCode;
  final Map<String, dynamic> details;

  const ApiException({
    required this.message,
    this.statusCode = 500,
    this.errorCode = 'API_ERROR',
    this.details = const {},
  });

  bool get isUnauthorized => statusCode == 401;
  bool get isGmailNotConnected => details['code'] == 'GMAIL_NOT_CONNECTED';
  bool get isNetworkError => errorCode == 'NETWORK_ERROR' || errorCode == 'TIMEOUT';

  @override
  String toString() => message;
}
