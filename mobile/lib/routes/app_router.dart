import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../features/auth/forgot_password_screen.dart';
import '../features/auth/google_link_screen.dart';
import '../features/auth/login_screen.dart';
import '../features/auth/register_screen.dart';
import '../features/auth/terms_privacy_screen.dart';
import '../features/camera/ai_analysis_screen.dart';
import '../features/camera/camera_capture_screen.dart';
import '../features/complaints/complaint_detail_screen.dart';
import '../features/complaints/complaint_review_screen.dart';
import '../features/complaints/my_complaints_screen.dart';
import '../features/complaints/submission_result_screen.dart';
import '../features/gmail/gmail_connection_screen.dart';
import '../features/home/home_dashboard_screen.dart';
import '../features/notifications/notifications_screen.dart';
import '../features/onboarding/onboarding_screen.dart';
import '../features/profile/edit_profile_screen.dart';
import '../features/profile/help_support_screen.dart';
import '../features/profile/preferences_screen.dart';
import '../features/profile/profile_screen.dart';
import '../features/splash/splash_screen.dart';
import '../providers/auth_provider.dart';
import '../widgets/bottom_nav_shell.dart';

final routerProvider = Provider<GoRouter>((ref) {
  final authStatus = ref.watch(authControllerProvider.select((s) => s.status));

  return GoRouter(
    initialLocation: '/splash',
    redirect: (context, state) {
      final path = state.uri.path;
      final isPublic = path == '/splash' ||
          path == '/onboarding' ||
          path == '/login' ||
          path == '/register' ||
          path == '/forgot-password' ||
          path == '/google-link' ||
          path == '/terms-privacy';

      if (authStatus == AuthSessionStatus.checking) {
        return path == '/splash' ? null : '/splash';
      }
      if (authStatus == AuthSessionStatus.unauthenticated && !isPublic) {
        return '/login';
      }
      return null;
    },
    routes: [
      GoRoute(path: '/splash', builder: (_, __) => const SplashScreen()),
      GoRoute(path: '/onboarding', builder: (_, __) => const OnboardingScreen()),
      GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, __) => const RegisterScreen()),
      GoRoute(path: '/forgot-password', builder: (_, __) => const ForgotPasswordScreen()),
      GoRoute(
        path: '/google-link',
        builder: (_, state) {
          final extra = (state.extra as Map<String, dynamic>?) ?? const {};
          return GoogleLinkScreen(
            linkToken: (extra['linkToken'] ?? '').toString(),
            email: (extra['email'] ?? '').toString(),
            message: (extra['message'] ?? '').toString(),
          );
        },
      ),
      GoRoute(
        path: '/terms-privacy',
        builder: (_, state) => TermsPrivacyScreen(
          initialTab: state.uri.queryParameters['tab'] ?? 'privacy',
        ),
      ),

      // Authenticated 4-branch Bottom Navigation Shell + Central Report FAB
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) => BottomNavShell(navigationShell: navigationShell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(path: '/home', builder: (_, __) => const HomeDashboardScreen()),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(path: '/complaints', builder: (_, __) => const MyComplaintsScreen()),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(path: '/notifications', builder: (_, __) => const NotificationsScreen()),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(path: '/profile', builder: (_, __) => const ProfileScreen()),
            ],
          ),
        ],
      ),

      // Focused Full-Screen Workflows
      GoRoute(path: '/camera-report', builder: (_, __) => const CameraCaptureScreen()),
      GoRoute(path: '/ai-analysis', builder: (_, __) => const AiAnalysisScreen()),
      GoRoute(path: '/complaint-review', builder: (_, __) => const ComplaintReviewScreen()),
      GoRoute(path: '/submission-result', builder: (_, __) => const SubmissionResultScreen()),
      GoRoute(
        path: '/complaints/:id',
        builder: (_, state) => ComplaintDetailScreen(
          internalComplaintId: state.pathParameters['id'] ?? '',
        ),
      ),
      GoRoute(path: '/gmail-connection', builder: (_, __) => const GmailConnectionScreen()),
      GoRoute(path: '/edit-profile', builder: (_, __) => const EditProfileScreen()),
      GoRoute(path: '/preferences', builder: (_, __) => const PreferencesScreen()),
      GoRoute(path: '/help-support', builder: (_, __) => const HelpSupportScreen()),

      // Deep link catch-all for civicx://oauth/gmail
      GoRoute(
        path: '/oauth/gmail',
        builder: (context, _) {
          WidgetsBinding.instance.addPostFrameCallback((_) => context.go('/gmail-connection'));
          return const Scaffold(body: Center(child: CircularProgressIndicator()));
        },
      ),
    ],
  );
});
