import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../models/auth_models.dart';
import '../models/user_model.dart';

class AuthRepository {
  final ApiClient _api;

  AuthRepository(this._api);

  Future<AuthTokenResponse> login({
    required String email,
    required String password,
  }) async {
    final json = await _api.postJson(
      ApiEndpoints.login,
      data: {'email': email.trim(), 'password': password},
    );
    return AuthTokenResponse.fromJson(json);
  }

  Future<AuthTokenResponse> register({
    required String fullName,
    required String mobileNumber,
    required String email,
    required String password,
    required bool termsAccepted,
  }) async {
    final json = await _api.postJson(
      ApiEndpoints.register,
      data: {
        'full_name': fullName.trim(),
        'mobile_number': mobileNumber.trim(),
        'email': email.trim(),
        'password': password,
        'terms_accepted': termsAccepted,
      },
    );
    return AuthTokenResponse.fromJson(json);
  }

  Future<GoogleSignInChallengeResult> googleIdTokenSignIn(String idToken) async {
    final json = await _api.postJson(
      ApiEndpoints.googleIdToken,
      data: {'id_token': idToken},
    );
    return GoogleSignInChallengeResult.fromJson(json);
  }

  Future<AuthTokenResponse> linkGoogleAccount({
    required String linkToken,
    required String password,
  }) async {
    final json = await _api.postJson(
      ApiEndpoints.googleLink,
      data: {'link_token': linkToken, 'password': password},
    );
    return AuthTokenResponse.fromJson(json);
  }

  Future<Map<String, dynamic>> forgotPassword(String email) {
    return _api.postJson(ApiEndpoints.forgotPassword, data: {'email': email.trim()});
  }

  Future<UserModel> getMe() async {
    final json = await _api.getJson(ApiEndpoints.me);
    return UserModel.fromJson((json['user'] as Map<String, dynamic>?) ?? json);
  }

  Future<UserModel> updateProfile({
    required String fullName,
    required String mobileNumber,
  }) async {
    final json = await _api.putJson(
      ApiEndpoints.profile,
      data: {'full_name': fullName.trim(), 'mobile_number': mobileNumber.trim()},
    );
    return UserModel.fromJson(json);
  }

  Future<UserPreferencesModel> getPreferences() async {
    final json = await _api.getJson(ApiEndpoints.preferences);
    return UserPreferencesModel.fromJson(json);
  }

  Future<UserPreferencesModel> updatePreferences(UserPreferencesModel prefs) async {
    final json = await _api.putJson(ApiEndpoints.preferences, data: prefs.toJson());
    return UserPreferencesModel.fromJson(json);
  }

  Future<void> logout() async {
    try {
      await _api.postJson(ApiEndpoints.logout);
    } catch (_) {
      // Clear local session regardless of network reachability
    }
  }

  Future<void> deleteAccount() async {
    await _api.deleteJson(ApiEndpoints.account);
  }
}
