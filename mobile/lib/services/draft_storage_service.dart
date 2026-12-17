import '../core/storage/secure_storage_service.dart';

/// Persists unsubmitted citizen draft edits securely when offline or returning from Gmail OAuth.
/// Never auto-submits saved drafts without explicit citizen confirmation.
class DraftStorageService {
  final SecureStorageService _storage;

  DraftStorageService({required SecureStorageService storage}) : _storage = storage;

  Future<void> saveDraftSnapshot({
    required String analysisId,
    required String formalDescription,
    required String landmark,
    required String authorityId,
    required String language,
    String? localImagePath,
  }) async {
    await _storage.savePendingDraft({
      'analysis_id': analysisId,
      'formal_description': formalDescription,
      'landmark': landmark,
      'authority_id': authorityId,
      'language': language,
      'local_image_path': localImagePath,
      'saved_at': DateTime.now().toUtc().toIso8601String(),
    });
  }

  Future<Map<String, dynamic>?> loadDraftSnapshot() => _storage.getPendingDraft();

  Future<void> clear() => _storage.clearPendingDraft();
}
