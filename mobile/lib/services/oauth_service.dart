import 'dart:async';

import 'package:app_links/app_links.dart';
import 'package:flutter/services.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/constants/api_endpoints.dart';
import '../core/constants/app_constants.dart';
import '../core/network/api_client.dart';
import '../core/network/api_exception.dart';
import '../core/utils/app_logger.dart';

class GmailCallbackEvent {
  final String status; // connected | denied | error
  final String? message;

  const GmailCallbackEvent({required this.status, this.message});
}

/// Coordinates separate Google Login (`openid email profile`) and Per-User Gmail OAuth
/// (`gmail.send` + `gmail.readonly`) using system Custom Tabs and deep links (`civicx://oauth/gmail`).
/// Never stores Google OAuth client secrets inside the Flutter application.
class OAuthService {
  final ApiClient _apiClient;
  final AppLinks _appLinks;

  OAuthService({required ApiClient apiClient, AppLinks? appLinks})
      : _apiClient = apiClient,
        _appLinks = appLinks ?? AppLinks();

  /// Signs in with native Google Sign-In using backend-served public `serverClientId`,
  /// returning Google ID token for server-side cryptographic verification.
  Future<String> signInAndGetGoogleIdToken() async {
    final cfg = await _apiClient.getJson(ApiEndpoints.googleUrl);
    var serverClientId = (cfg['server_client_id'] as String?)?.trim();
    if (serverClientId == null || serverClientId.isEmpty) {
      final authUrl = (cfg['authorization_url'] ?? '').toString();
      serverClientId = Uri.tryParse(authUrl)?.queryParameters['client_id']?.trim();
    }
    if (serverClientId == null || serverClientId.isEmpty) {
      throw const ApiException(
        message: 'Google Sign-In is not configured on the CivicX backend yet.',
        statusCode: 503,
      );
    }

    final googleSignIn = GoogleSignIn(
      scopes: const ['email', 'profile'],
      serverClientId: serverClientId,
    );
    try {
      await googleSignIn.signOut();
    } catch (_) {
      // Ignore cleanup failures before prompting fresh account selection
    }

    GoogleSignInAccount? account;
    try {
      account = await googleSignIn.signIn();
    } on PlatformException catch (e) {
      final formatted = formatGooglePlatformError(
        code: e.code,
        message: e.message,
        details: e.details?.toString(),
      );
      final isCancelled = e.code == 'sign_in_canceled' ||
          (e.message ?? '').contains('12501') ||
          (e.details?.toString() ?? '').contains('12501');
      throw ApiException(
        message: formatted,
        statusCode: isCancelled ? 499 : 401,
        errorCode: isCancelled ? 'CANCELLED' : e.code,
      );
    }

    if (account == null) {
      throw const ApiException(message: 'Google Sign-In was cancelled.', statusCode: 499, errorCode: 'CANCELLED');
    }

    GoogleSignInAuthentication auth;
    try {
      auth = await account.authentication;
    } on PlatformException catch (e) {
      throw ApiException(
        message: formatGooglePlatformError(
          code: e.code,
          message: e.message,
          details: e.details?.toString(),
        ),
        statusCode: 401,
        errorCode: e.code,
      );
    }

    final idToken = auth.idToken;
    if (idToken == null || idToken.isEmpty) {
      throw const ApiException(
        message: 'Google returned no ID token. Verify serverClientId Web Client and matching Android OAuth Client in Google Cloud.',
        statusCode: 401,
      );
    }
    return idToken;
  }

  /// Translates Android/iOS GoogleSignIn PlatformException details into clear actionable diagnostics.
  static String formatGooglePlatformError({
    required String code,
    String? message,
    String? details,
  }) {
    final combined = '$code ${message ?? ''} ${details ?? ''}'.trim();
    if (code == 'sign_in_canceled' || combined.contains('12501')) {
      return 'Google Sign-In was cancelled.';
    }
    if (combined.contains('ApiException: 10') || combined.contains('DEVELOPER_ERROR')) {
      return 'Google Sign-In error (ApiException 10 / DEVELOPER_ERROR): Ensure Android OAuth Client for package com.civicx.app and matching APK SHA-1 fingerprint is configured in the same Google Cloud project as the backend Web Client ID.';
    }
    if (combined.contains('ApiException: 12500')) {
      return 'Google Sign-In error (ApiException 12500): Configure OAuth Consent Screen support email and add this Google account under Test Users if publishing status is Testing.';
    }
    if (combined.contains('ApiException: 7') || code == 'network_error') {
      return 'Google Sign-In network error (ApiException 7): Check mobile internet connection and try again.';
    }
    if (combined.contains('ApiException: 12502')) {
      return 'Google Sign-In is already in progress (ApiException 12502). Wait a moment and retry.';
    }
    final detailText = [message, details].where((s) => s != null && s.trim().isNotEmpty).join(' — ');
    return AppLogger.redact(
      detailText.isNotEmpty ? 'Google Sign-In error [$code]: $detailText' : 'Google Sign-In error [$code].',
    );
  }

  /// Launches separate Per-User Gmail OAuth consent in Chrome Custom Tabs / external browser.
  Future<void> launchPerUserGmailConsent() async {
    final data = await _apiClient.getJson(
      ApiEndpoints.gmailUrl,
      queryParameters: const {'platform': 'mobile', 'next': '/profile'},
    );
    final urlStr = (data['authorization_url'] ?? '').toString();
    if (urlStr.isEmpty) {
      throw const ApiException(message: 'Gmail authorization URL could not be prepared.');
    }
    final uri = Uri.parse(urlStr);
    final launched = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!launched) {
      throw const ApiException(message: 'Could not open external browser for Google Gmail consent.');
    }
  }

  /// Stream listening for `civicx://oauth/gmail?gmail=connected|denied|error` callbacks.
  Stream<GmailCallbackEvent> watchGmailCallbacks() {
    return _appLinks.uriLinkStream
        .where((uri) => uri.toString().startsWith(AppConstants.gmailCallbackDeepLinkPrefix))
        .map((uri) {
      final status = uri.queryParameters['gmail'] ?? 'error';
      final message = uri.queryParameters['message'];
      return GmailCallbackEvent(status: status, message: message);
    });
  }
}
