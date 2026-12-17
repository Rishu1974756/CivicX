class GmailConnectionStatus {
  final bool connected;
  final String connectionStatus;
  final String? gmailEmail;
  final List<String> grantedScopes;
  final bool hasSendScope;
  final bool hasReadonlyScope;
  final String? tokenExpiry;
  final String? connectedAt;
  final String? lastSyncAt;
  final bool oauthConfigured;
  final bool isSameAsDemoAuthority;
  final String? demoAuthorityEmail;
  final String? message;

  const GmailConnectionStatus({
    this.connected = false,
    this.connectionStatus = 'disconnected',
    this.gmailEmail,
    this.grantedScopes = const [],
    this.hasSendScope = false,
    this.hasReadonlyScope = false,
    this.tokenExpiry,
    this.connectedAt,
    this.lastSyncAt,
    this.oauthConfigured = false,
    this.isSameAsDemoAuthority = false,
    this.demoAuthorityEmail,
    this.message,
  });

  factory GmailConnectionStatus.fromJson(Map<String, dynamic> json) {
    return GmailConnectionStatus(
      connected: json['connected'] == true,
      connectionStatus: (json['connection_status'] ?? 'disconnected').toString(),
      gmailEmail: json['gmail_email'] as String?,
      grantedScopes: (json['granted_scopes'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          const [],
      hasSendScope: json['has_send_scope'] == true,
      hasReadonlyScope: json['has_readonly_scope'] == true,
      tokenExpiry: json['token_expiry'] as String?,
      connectedAt: json['connected_at'] as String?,
      lastSyncAt: json['last_sync_at'] as String?,
      oauthConfigured: json['oauth_configured'] == true,
      isSameAsDemoAuthority: json['is_same_as_demo_authority'] == true,
      demoAuthorityEmail: json['demo_authority_email'] as String?,
      message: json['message'] as String?,
    );
  }
}
