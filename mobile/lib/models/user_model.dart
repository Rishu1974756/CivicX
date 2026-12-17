class UserModel {
  final String id;
  final String email;
  final String fullName;
  final String mobileNumber;
  final String? profilePicture;
  final bool profileCompleted;
  final bool emailVerified;
  final String authProvider;
  final List<String> authProviders;
  final String? lastLoginAt;
  final String? createdAt;

  const UserModel({
    required this.id,
    required this.email,
    required this.fullName,
    this.mobileNumber = '',
    this.profilePicture,
    this.profileCompleted = false,
    this.emailVerified = false,
    this.authProvider = 'local',
    this.authProviders = const ['local'],
    this.lastLoginAt,
    this.createdAt,
  });

  factory UserModel.fromJson(Map<String, dynamic> json) {
    final providers = (json['auth_providers'] as List<dynamic>?)
            ?.map((e) => e.toString())
            .toList() ??
        ['local'];
    return UserModel(
      id: (json['id'] ?? '').toString(),
      email: (json['email'] ?? '').toString(),
      fullName: (json['full_name'] ?? 'Citizen').toString(),
      mobileNumber: (json['mobile_number'] ?? json['mobile'] ?? '').toString(),
      profilePicture: json['profile_picture'] as String?,
      profileCompleted: json['profile_completed'] == true,
      emailVerified: json['email_verified'] == true,
      authProvider: (json['auth_provider'] ?? 'local').toString(),
      authProviders: providers,
      lastLoginAt: json['last_login_at'] as String?,
      createdAt: json['created_at'] as String?,
    );
  }
}

class UserPreferencesModel {
  final String language;
  final bool pushEnabled;
  final bool emailUpdatesEnabled;
  final bool resolutionAlertsEnabled;
  final bool gmailExpiryAlertsEnabled;

  const UserPreferencesModel({
    this.language = 'en',
    this.pushEnabled = true,
    this.emailUpdatesEnabled = true,
    this.resolutionAlertsEnabled = true,
    this.gmailExpiryAlertsEnabled = true,
  });

  factory UserPreferencesModel.fromJson(Map<String, dynamic> json) {
    return UserPreferencesModel(
      language: (json['language'] ?? 'en').toString(),
      pushEnabled: json['push_enabled'] != false,
      emailUpdatesEnabled: json['email_updates_enabled'] != false,
      resolutionAlertsEnabled: json['resolution_alerts_enabled'] != false,
      gmailExpiryAlertsEnabled: json['gmail_expiry_alerts_enabled'] != false,
    );
  }

  Map<String, dynamic> toJson() => {
        'language': language,
        'push_enabled': pushEnabled,
        'email_updates_enabled': emailUpdatesEnabled,
        'resolution_alerts_enabled': resolutionAlertsEnabled,
        'gmail_expiry_alerts_enabled': gmailExpiryAlertsEnabled,
      };
}
