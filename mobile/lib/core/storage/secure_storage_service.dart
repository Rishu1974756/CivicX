import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Encrypted secure storage for JWT access tokens and saved draft payloads,
/// paired with non-sensitive onboarding/remember-me flags in SharedPreferences.
class SecureStorageService {
  static const String _jwtTokenKey = 'civicx_jwt_access_token';
  static const String _rememberedEmailKey = 'civicx_remembered_email';
  static const String _onboardingCompleteKey = 'civicx_onboarding_done';
  static const String _savedDraftKey = 'civicx_local_saved_draft';

  final FlutterSecureStorage _secureStorage;

  SecureStorageService({FlutterSecureStorage? secureStorage})
      : _secureStorage = secureStorage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
            );

  Future<void> saveToken(String token) => _secureStorage.write(key: _jwtTokenKey, value: token);

  Future<String?> getToken() => _secureStorage.read(key: _jwtTokenKey);

  Future<void> clearToken() => _secureStorage.delete(key: _jwtTokenKey);

  Future<void> saveRememberedEmail(String? email) async {
    final prefs = await SharedPreferences.getInstance();
    if (email == null || email.trim().isEmpty) {
      await prefs.remove(_rememberedEmailKey);
    } else {
      await prefs.setString(_rememberedEmailKey, email.trim().toLowerCase());
    }
  }

  Future<String?> getRememberedEmail() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_rememberedEmailKey);
  }

  Future<void> setOnboardingComplete(bool completed) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_onboardingCompleteKey, completed);
  }

  Future<bool> isOnboardingComplete() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_onboardingCompleteKey) ?? false;
  }

  /// Securely save an unsubmitted local draft (never auto-submitted without explicit confirmation).
  Future<void> savePendingDraft(Map<String, dynamic> draftJson) async {
    await _secureStorage.write(key: _savedDraftKey, value: jsonEncode(draftJson));
  }

  Future<Map<String, dynamic>?> getPendingDraft() async {
    final raw = await _secureStorage.read(key: _savedDraftKey);
    if (raw == null || raw.isEmpty) return null;
    try {
      final decoded = jsonDecode(raw);
      return decoded is Map<String, dynamic> ? decoded : null;
    } catch (_) {
      return null;
    }
  }

  Future<void> clearPendingDraft() => _secureStorage.delete(key: _savedDraftKey);

  Future<void> clearAllSessionData() async {
    await _secureStorage.delete(key: _jwtTokenKey);
    await _secureStorage.delete(key: _savedDraftKey);
  }
}
