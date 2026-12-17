import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../models/tracking_model.dart';

class TrackingRepository {
  final ApiClient _api;

  TrackingRepository(this._api);

  Future<TrackingDetailsModel> getTrackingStatus(String internalId) async {
    final json = await _api.getJson(ApiEndpoints.trackingStatus(internalId));
    return TrackingDetailsModel.fromJson(json);
  }

  Future<Map<String, dynamic>> syncOfficialStatus(String internalId) {
    return _api.postJson(ApiEndpoints.syncComplaint(internalId));
  }

  Future<Map<String, dynamic>> checkGmailUpdates() {
    return _api.postJson(ApiEndpoints.checkTrackingUpdates);
  }
}
