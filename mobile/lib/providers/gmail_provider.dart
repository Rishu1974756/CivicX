import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/gmail_model.dart';
import '../repositories/gmail_repository.dart';
import '../services/oauth_service.dart';
import 'auth_provider.dart';

final gmailRepositoryProvider = Provider<GmailRepository>((ref) {
  return GmailRepository(ref.watch(apiClientProvider));
});

class GmailState {
  final GmailConnectionStatus status;
  final bool loading;
  final bool busy;
  final String? feedbackMessage;
  final String? errorMessage;

  const GmailState({
    this.status = const GmailConnectionStatus(),
    this.loading = false,
    this.busy = false,
    this.feedbackMessage,
    this.errorMessage,
  });

  GmailState copyWith({
    GmailConnectionStatus? status,
    bool? loading,
    bool? busy,
    String? feedbackMessage,
    bool clearFeedback = false,
    String? errorMessage,
    bool clearError = false,
  }) {
    return GmailState(
      status: status ?? this.status,
      loading: loading ?? this.loading,
      busy: busy ?? this.busy,
      feedbackMessage: clearFeedback ? null : (feedbackMessage ?? this.feedbackMessage),
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class GmailController extends StateNotifier<GmailState> {
  final GmailRepository _repo;
  final OAuthService _oauth;

  GmailController(this._repo, this._oauth) : super(const GmailState());

  Future<void> refreshStatus() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final status = await _repo.getStatus();
      state = state.copyWith(status: status, loading: false);
    } catch (e) {
      state = state.copyWith(loading: false, errorMessage: e.toString());
    }
  }

  Future<void> connectGmail() async {
    state = state.copyWith(busy: true, clearError: true, clearFeedback: true);
    try {
      await _oauth.launchPerUserGmailConsent();
      state = state.copyWith(
        busy: false,
        feedbackMessage: 'Complete consent in Google to authorize Gmail submission & reply tracking.',
      );
    } catch (e) {
      state = state.copyWith(busy: false, errorMessage: e.toString());
    }
  }

  Future<void> handleCallbackEvent(GmailCallbackEvent evt) async {
    if (evt.status == 'connected') {
      await refreshStatus();
      state = state.copyWith(
        feedbackMessage: 'Gmail account authorized successfully for sending complaints and tracking replies.',
        clearError: true,
      );
    } else if (evt.status == 'denied') {
      state = state.copyWith(
        errorMessage: evt.message ?? 'Gmail permission authorization was declined.',
      );
    } else {
      state = state.copyWith(
        errorMessage: evt.message ?? 'Gmail connection failed. Please try again.',
      );
    }
  }

  Future<void> disconnectGmail() async {
    state = state.copyWith(busy: true, clearError: true, clearFeedback: true);
    try {
      final res = await _repo.disconnect();
      await refreshStatus();
      state = state.copyWith(
        busy: false,
        feedbackMessage: (res['message'] ?? 'Gmail disconnected securely.').toString(),
      );
    } catch (e) {
      state = state.copyWith(busy: false, errorMessage: e.toString());
    }
  }
}

final gmailControllerProvider = StateNotifierProvider<GmailController, GmailState>((ref) {
  return GmailController(ref.watch(gmailRepositoryProvider), ref.watch(oauthServiceProvider));
});
