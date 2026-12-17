import 'user_model.dart';

class AuthTokenResponse {
  final String accessToken;
  final UserModel user;

  const AuthTokenResponse({required this.accessToken, required this.user});

  factory AuthTokenResponse.fromJson(Map<String, dynamic> json) {
    return AuthTokenResponse(
      accessToken: (json['access_token'] ?? '').toString(),
      user: UserModel.fromJson((json['user'] as Map<String, dynamic>?) ?? const {}),
    );
  }
}

class GoogleSignInChallengeResult {
  final String status;
  final bool requiresLinking;
  final String? accessToken;
  final UserModel? user;
  final String? linkToken;
  final String? email;
  final String? fullName;
  final String? message;

  const GoogleSignInChallengeResult({
    required this.status,
    required this.requiresLinking,
    this.accessToken,
    this.user,
    this.linkToken,
    this.email,
    this.fullName,
    this.message,
  });

  factory GoogleSignInChallengeResult.fromJson(Map<String, dynamic> json) {
    return GoogleSignInChallengeResult(
      status: (json['status'] ?? 'authenticated').toString(),
      requiresLinking: json['requires_linking'] == true ||
          json['status'] == 'requires_account_linking',
      accessToken: json['access_token'] as String?,
      user: json['user'] is Map<String, dynamic>
          ? UserModel.fromJson(json['user'] as Map<String, dynamic>)
          : null,
      linkToken: json['link_token'] as String?,
      email: json['email'] as String?,
      fullName: json['full_name'] as String?,
      message: json['message'] as String?,
    );
  }
}
