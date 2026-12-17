/// Centralized FastAPI endpoint constants shared with the CivicX web app.
class ApiEndpoints {
  ApiEndpoints._();

  // Health & App Mode
  static const String health = '/health';

  // Auth & Account
  static const String register = '/api/auth/register';
  static const String login = '/api/auth/login';
  static const String logout = '/api/auth/logout';
  static const String forgotPassword = '/api/auth/forgot-password';
  static const String me = '/api/auth/me';
  static const String profile = '/api/auth/profile';
  static const String preferences = '/api/auth/preferences';
  static const String account = '/api/auth/account';

  // Google Auth
  static const String googleUrl = '/api/auth/google/url';
  static const String googleCallback = '/api/auth/google/callback';
  static const String googleIdToken = '/api/auth/google/id-token';
  static const String googleLink = '/api/auth/google/link';

  // Per-User Gmail OAuth
  static const String gmailUrl = '/api/auth/gmail/url';
  static const String gmailStatus = '/api/auth/gmail/status';
  static const String gmailDisconnect = '/api/auth/gmail/disconnect';

  // Authorities & Geo
  static const String authorities = '/api/authorities';
  static const String registry = '/api/authorities/registry';
  static const String sectors = '/api/authorities/sectors';
  static const String resolveAuthority = '/api/authorities/resolve';
  static const String states = '/api/authorities/states';
  static const String cities = '/api/authorities/cities';

  // Complaints Lifecycle
  static const String analyzeComplaint = '/api/complaints/analyze';
  static String updateDraft(String analysisId) => '/api/complaints/drafts/$analysisId';
  static String changeCategory(String analysisId) => '/api/complaints/drafts/$analysisId/change-category';
  static String reselectAuthority(String analysisId) => '/api/complaints/drafts/$analysisId/reselect-authority';
  static String discardDraft(String analysisId) => '/api/complaints/drafts/$analysisId';
  static const String confirmComplaint = '/api/complaints/confirm';
  static const String myComplaints = '/api/complaints';
  static String complaintDetail(String id) => '/api/complaints/$id';
  static String retryComplaint(String id) => '/api/complaints/$id/retry';
  static String citizenReference(String id) => '/api/complaints/$id/citizen-reference';
  static String resolutionFeedback(String id) => '/api/complaints/$id/resolution-feedback';
  static String followUp(String id) => '/api/complaints/$id/follow-up';
  static String simulateDemoReply(String id) => '/api/complaints/demo/simulate-reply/$id';

  // Tracking & Gmail Agent
  static const String checkTrackingUpdates = '/api/tracking/check-updates';
  static String trackingStatus(String id) => '/api/tracking/$id';
  static String syncComplaint(String id) => '/api/tracking/$id/sync';

  // Notifications & Push Tokens
  static const String notifications = '/api/notifications';
  static String markNotificationRead(String id) => '/api/notifications/$id/read';
  static const String markAllNotificationsRead = '/api/notifications/read-all';
  static const String deviceToken = '/api/notifications/device-token';
}
