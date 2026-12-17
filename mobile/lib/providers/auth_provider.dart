import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/network/api_client.dart';
import '../core/network/api_exception.dart';
import '../core/storage/secure_storage_service.dart';
import '../core/utils/app_logger.dart';
import '../models/auth_models.dart';
import '../models/user_model.dart';
import '../repositories/auth_repository.dart';
import '../services/draft_storage_service.dart';
import '../services/image_service.dart';
import '../services/location_service.dart';
import '../services/oauth_service.dart';
import '../services/push_notification_service.dart';

enum AuthSessionStatus { checking, authenticated, unauthenticated }

class AuthState {
  final AuthSessionStatus status;
  final UserModel? user;
  final bool onboardingComplete;
  final bool loadingAction;
  final String? errorMessage;

  const AuthState({
    this.status = AuthSessionStatus.checking,
    this.user,
    this.onboardingComplete = false,
    this.loadingAction = false,
    this.errorMessage,
  });

  AuthState copyWith({
    AuthSessionStatus? status,
    UserModel? user,
    bool clearUser = false,
    bool? onboardingComplete,
    bool? loadingAction,
    String? errorMessage,
    bool clearError = false,
  }) {
    return AuthState(
      status: status ?? this.status,
      user: clearUser ? null : (user ?? this.user),
      onboardingComplete: onboardingComplete ?? this.onboardingComplete,
      loadingAction: loadingAction ?? this.loadingAction,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

final Provider<SecureStorageService> secureStorageProvider = Provider<SecureStorageService>((ref) => SecureStorageService());

final Provider<ApiClient> apiClientProvider = Provider<ApiClient>((ref) {
  final storage = ref.watch(secureStorageProvider);
  return ApiClient(
    storage: storage,
    onUnauthorized: () {
      ref.read(authControllerProvider.notifier).forceSessionExpired();
    },
  );
});

final Provider<AuthRepository> authRepositoryProvider = Provider<AuthRepository>((ref) {
  return AuthRepository(ref.watch(apiClientProvider));
});

final oauthServiceProvider = Provider<OAuthService>((ref) {
  return OAuthService(apiClient: ref.watch(apiClientProvider));
});

final locationServiceProvider = Provider<LocationService>((ref) => LocationService());
final imageServiceProvider = Provider<ImageService>((ref) => ImageService());
final draftStorageServiceProvider = Provider<DraftStorageService>((ref) {
  return DraftStorageService(storage: ref.watch(secureStorageProvider));
});
final pushNotificationServiceProvider = Provider<PushNotificationService>((ref) {
  return PushNotificationService(apiClient: ref.watch(apiClientProvider));
});

class AuthController extends StateNotifier<AuthState> {
  final AuthRepository _repo;
  final SecureStorageService _storage;
  final OAuthService _oauth;
  final PushNotificationService _push;

  AuthController({
    required AuthRepository repo,
    required SecureStorageService storage,
    required OAuthService oauth,
    required PushNotificationService push,
  })  : _repo = repo,
        _storage = storage,
        _oauth = oauth,
        _push = push,
        super(const AuthState());

  Future<void> bootstrap() async {
    final onboarded = await _storage.isOnboardingComplete();
    final token = await _storage.getToken();
    if (token == null || token.isEmpty) {
      state = state.copyWith(
        status: AuthSessionStatus.unauthenticated,
        onboardingComplete: onboarded,
        clearUser: true,
      );
      return;
    }
    try {
      final user = await _repo.getMe();
      state = state.copyWith(
        status: AuthSessionStatus.authenticated,
        user: user,
        onboardingComplete: onboarded,
        clearError: true,
      );
      await _push.initAndSyncToken();
    } catch (_) {
      await _storage.clearAllSessionData();
      state = state.copyWith(
        status: AuthSessionStatus.unauthenticated,
        onboardingComplete: onboarded,
        clearUser: true,
      );
    }
  }

  Future<void> completeOnboarding() async {
    await _storage.setOnboardingComplete(true);
    state = state.copyWith(onboardingComplete: true);
  }

  Future<bool> signIn({
    required String email,
    required String password,
    required bool rememberMe,
  }) async {
    state = state.copyWith(loadingAction: true, clearError: true);
    try {
      final res = await _repo.login(email: email, password: password);
      await _storage.saveToken(res.accessToken);
      await _storage.saveRememberedEmail(rememberMe ? email : null);
      state = state.copyWith(
        status: AuthSessionStatus.authenticated,
        user: res.user,
        loadingAction: false,
      );
      await _push.initAndSyncToken();
      return true;
    } on ApiException catch (e) {
      state = state.copyWith(loadingAction: false, errorMessage: e.message);
      return false;
    } catch (_) {
      state = state.copyWith(loadingAction: false, errorMessage: 'Sign-in failed. Please try again.');
      return false;
    }
  }

  Future<bool> register({
    required String fullName,
    required String mobileNumber,
    required String email,
    required String password,
    required bool termsAccepted,
  }) async {
    state = state.copyWith(loadingAction: true, clearError: true);
    try {
      final res = await _repo.register(
        fullName: fullName,
        mobileNumber: mobileNumber,
        email: email,
        password: password,
        termsAccepted: termsAccepted,
      );
      await _storage.saveToken(res.accessToken);
      await _storage.saveRememberedEmail(email);
      state = state.copyWith(
        status: AuthSessionStatus.authenticated,
        user: res.user,
        loadingAction: false,
      );
      await _push.initAndSyncToken();
      return true;
    } on ApiException catch (e) {
      state = state.copyWith(loadingAction: false, errorMessage: e.message);
      return false;
    } catch (_) {
      state = state.copyWith(loadingAction: false, errorMessage: 'Registration failed.');
      return false;
    }
  }

  Future<GoogleSignInChallengeResult?> signInWithGoogle() async {
    state = state.copyWith(loadingAction: true, clearError: true);
    try {
      final idToken = await _oauth.signInAndGetGoogleIdToken();
      final result = await _repo.googleIdTokenSignIn(idToken);
      if (!result.requiresLinking && result.accessToken != null && result.user != null) {
        await _storage.saveToken(result.accessToken!);
        state = state.copyWith(
          status: AuthSessionStatus.authenticated,
          user: result.user,
          loadingAction: false,
        );
        await _push.initAndSyncToken();
      } else {
        state = state.copyWith(loadingAction: false);
      }
      return result;
    } on ApiException catch (e) {
      state = state.copyWith(loadingAction: false, errorMessage: e.errorCode == 'CANCELLED' ? null : e.message);
      return null;
    } on PlatformException catch (e) {
      final msg = OAuthService.formatGooglePlatformError(
        code: e.code,
        message: e.message,
        details: e.details?.toString(),
      );
      state = state.copyWith(loadingAction: false, errorMessage: e.code == 'sign_in_canceled' ? null : msg);
      return null;
    } catch (e) {
      state = state.copyWith(
        loadingAction: false,
        errorMessage: AppLogger.redact('Google authentication error: $e'),
      );
      return null;
    }
  }

  Future<bool> completeGoogleLinking({
    required String linkToken,
    required String password,
  }) async {
    state = state.copyWith(loadingAction: true, clearError: true);
    try {
      final res = await _repo.linkGoogleAccount(linkToken: linkToken, password: password);
      await _storage.saveToken(res.accessToken);
      state = state.copyWith(
        status: AuthSessionStatus.authenticated,
        user: res.user,
        loadingAction: false,
      );
      return true;
    } on ApiException catch (e) {
      state = state.copyWith(loadingAction: false, errorMessage: e.message);
      return false;
    }
  }

  Future<bool> updateProfile({required String fullName, required String mobileNumber}) async {
    state = state.copyWith(loadingAction: true, clearError: true);
    try {
      final updated = await _repo.updateProfile(fullName: fullName, mobileNumber: mobileNumber);
      state = state.copyWith(user: updated, loadingAction: false);
      return true;
    } on ApiException catch (e) {
      state = state.copyWith(loadingAction: false, errorMessage: e.message);
      return false;
    }
  }

  Future<void> logout() async {
    await _repo.logout();
    await _storage.clearAllSessionData();
    state = state.copyWith(status: AuthSessionStatus.unauthenticated, clearUser: true, clearError: true);
  }

  Future<bool> deleteAccount() async {
    state = state.copyWith(loadingAction: true, clearError: true);
    try {
      await _repo.deleteAccount();
      await _storage.clearAllSessionData();
      state = state.copyWith(
        status: AuthSessionStatus.unauthenticated,
        clearUser: true,
        loadingAction: false,
      );
      return true;
    } on ApiException catch (e) {
      state = state.copyWith(loadingAction: false, errorMessage: e.message);
      return false;
    }
  }

  void forceSessionExpired() {
    if (state.status == AuthSessionStatus.unauthenticated) return;
    _storage.clearToken();
    state = state.copyWith(
      status: AuthSessionStatus.unauthenticated,
      clearUser: true,
      errorMessage: 'Session expired. Please sign in again.',
    );
  }
}

final StateNotifierProvider<AuthController, AuthState> authControllerProvider =
    StateNotifierProvider<AuthController, AuthState>((ref) {
  return AuthController(
    repo: ref.watch(authRepositoryProvider),
    storage: ref.watch(secureStorageProvider),
    oauth: ref.watch(oauthServiceProvider),
    push: ref.watch(pushNotificationServiceProvider),
  );
});
