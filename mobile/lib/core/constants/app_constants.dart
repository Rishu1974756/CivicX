/// Application constants, supported civic languages, and deep link identifiers.
class AppConstants {
  AppConstants._();

  static const String appName = 'CivicX';
  static const String tagline = "Don't fill a complaint. Just show the problem.";
  static const String githubRepoUrl = 'https://github.com/Rishu1974756/CivicX';

  // Deep link schemes (OAuth callbacks return into CivicX Mobile)
  static const String oauthDeepLinkScheme = 'civicx';
  static const String gmailCallbackDeepLinkPrefix = 'civicx://oauth/gmail';

  // Image validation bounds matching backend settings
  static const int maxUploadBytes = 10 * 1024 * 1024; // 10 MB
  static const int maxAiImageDimension = 1600;
  static const int compressedImageQuality = 82;

  // GPS accuracy threshold warning in meters
  static const double acceptableGpsAccuracyMeters = 80.0;

  // Supported Citizen Languages (English active; Telugu, Hindi & regional prep)
  static const List<Map<String, String>> supportedLanguages = [
    {'code': 'en', 'label': 'English', 'nativeLabel': 'English'},
    {'code': 'hi', 'label': 'Hindi', 'nativeLabel': 'हिन्दी'},
    {'code': 'te', 'label': 'Telugu', 'nativeLabel': 'తెలుగు'},
    {'code': 'ta', 'label': 'Tamil', 'nativeLabel': 'தமிழ்'},
    {'code': 'kn', 'label': 'Kannada', 'nativeLabel': 'ಕನ್ನಡ'},
    {'code': 'mr', 'label': 'Marathi', 'nativeLabel': 'मराठी'},
  ];

  // Canonical civic issue stages matching backend & LangGraph agent
  static const List<String> lifecycleStages = [
    'Submitted',
    'Acknowledged',
    'Registered',
    'In Progress',
    'Authority Resolved',
    'Citizen Verified',
  ];
}
