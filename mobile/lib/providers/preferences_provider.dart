import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/user_model.dart';
import '../repositories/auth_repository.dart';
import 'auth_provider.dart';

class PreferencesController extends StateNotifier<UserPreferencesModel> {
  final AuthRepository _repo;

  PreferencesController(this._repo) : super(const UserPreferencesModel());

  Future<void> load() async {
    try {
      state = await _repo.getPreferences();
    } catch (_) {
      // Retain default preferences offline
    }
  }

  Future<void> update(UserPreferencesModel updated) async {
    state = updated;
    try {
      state = await _repo.updatePreferences(updated);
    } catch (_) {
      // Surface via local UI if needed
    }
  }
}

final preferencesControllerProvider =
    StateNotifierProvider<PreferencesController, UserPreferencesModel>((ref) {
  return PreferencesController(ref.watch(authRepositoryProvider));
});
