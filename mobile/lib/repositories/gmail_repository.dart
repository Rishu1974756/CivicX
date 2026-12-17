import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../models/gmail_model.dart';

class GmailRepository {
  final ApiClient _api;

  GmailRepository(this._api);

  Future<GmailConnectionStatus> getStatus() async {
    final json = await _api.getJson(ApiEndpoints.gmailStatus);
    return GmailConnectionStatus.fromJson(json);
  }

  Future<Map<String, dynamic>> disconnect() {
    return _api.postJson(ApiEndpoints.gmailDisconnect);
  }
}
