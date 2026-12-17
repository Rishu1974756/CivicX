import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/date_formatter.dart';
import '../../providers/auth_provider.dart';
import '../../providers/dashboard_provider.dart';
import '../../providers/gmail_provider.dart';
import '../../providers/notifications_provider.dart';
import '../../widgets/complaint_card.dart';
import '../../widgets/error_banner.dart';
import '../../widgets/loading_skeleton.dart';

class HomeDashboardScreen extends ConsumerStatefulWidget {
  const HomeDashboardScreen({super.key});

  @override
  ConsumerState<HomeDashboardScreen> createState() => _HomeDashboardScreenState();
}

class _HomeDashboardScreenState extends ConsumerState<HomeDashboardScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(dashboardControllerProvider.notifier).loadDashboard();
      ref.read(gmailControllerProvider.notifier).refreshStatus();
      ref.read(notificationsControllerProvider.notifier).load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authControllerProvider.select((s) => s.user));
    final dash = ref.watch(dashboardControllerProvider);
    final gmail = ref.watch(gmailControllerProvider);
    final unreadCount = ref.watch(notificationsControllerProvider.select((s) => s.unreadCount));

    final summary = dash.summary;
    final pendingCount = summary.awaitingAcknowledgement + summary.awaitingAction;
    final resolvedCount = summary.authorityReportedResolution > 0
        ? summary.authorityReportedResolution
        : summary.resolved;

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            CircleAvatar(
              radius: 18,
              backgroundColor: AppTheme.primaryBlue.withValues(alpha: 0.12),
              backgroundImage: (user?.profilePicture != null && user!.profilePicture!.isNotEmpty)
                  ? NetworkImage(user.profilePicture!)
                  : null,
              child: (user?.profilePicture == null || user!.profilePicture!.isEmpty)
                  ? Text(
                      (user?.fullName.isNotEmpty == true ? user!.fullName[0] : 'C').toUpperCase(),
                      style: const TextStyle(fontWeight: FontWeight.w700, color: AppTheme.primaryBlue),
                    )
                  : null,
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Hello, ${user?.fullName.split(' ').first ?? 'Citizen'}',
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: AppTheme.inkPrimary),
                    overflow: TextOverflow.ellipsis,
                  ),
                  Text(
                    dash.currentLocation != null
                        ? 'GPS ${dash.currentLocation!.latitude.toStringAsFixed(4)}, ${dash.currentLocation!.longitude.toStringAsFixed(4)}'
                        : 'CivicX Citizen Workspace',
                    style: const TextStyle(fontSize: 11, color: AppTheme.inkMuted),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          IconButton(
            onPressed: () => context.go('/notifications'),
            tooltip: 'Notifications',
            icon: Badge.count(
              count: unreadCount,
              isLabelVisible: unreadCount > 0,
              child: const Icon(Icons.notifications_none_rounded),
            ),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          await Future.wait([
            ref.read(dashboardControllerProvider.notifier).loadDashboard(silent: true),
            ref.read(gmailControllerProvider.notifier).refreshStatus(),
            ref.read(notificationsControllerProvider.notifier).load(),
          ]);
        },
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 100),
          children: [
            // Hero Report CTA Card
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [AppTheme.primaryBlue, AppTheme.secondaryGreen],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(22),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    "Don't fill a complaint.\nJust show the problem.",
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                      height: 1.2,
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Capture a live photo and CivicX handles classification, GPS lookup, government routing, and drafting.',
                    style: TextStyle(fontSize: 12.5, color: Colors.white70, height: 1.4),
                  ),
                  const SizedBox(height: 16),
                  SizedBox(
                    width: double.infinity,
                    child: ElevatedButton.icon(
                      onPressed: () => context.push('/camera-report'),
                      icon: const Icon(Icons.camera_alt_rounded),
                      label: const Text('Report an Issue Now'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: AppTheme.primaryBlueDark,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),

            // Gmail Connection Status Banner
            InkWell(
              onTap: () => context.push('/gmail-connection'),
              borderRadius: BorderRadius.circular(16),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                decoration: BoxDecoration(
                  color: AppTheme.surfaceWhite,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(
                    color: gmail.status.connected
                        ? AppTheme.secondaryGreen.withValues(alpha: 0.4)
                        : AppTheme.accentAmber.withValues(alpha: 0.45),
                  ),
                ),
                child: Row(
                  children: [
                    Icon(
                      gmail.status.connected ? Icons.mark_email_read_outlined : Icons.mail_lock_outlined,
                      color: gmail.status.connected ? AppTheme.secondaryGreen : AppTheme.accentAmber,
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            gmail.status.connected
                                ? 'Gmail Connected: ${gmail.status.gmailEmail ?? ''}'
                                : 'Connect Gmail for Email Submission & Tracking',
                            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
                            overflow: TextOverflow.ellipsis,
                          ),
                          Text(
                            gmail.status.connected
                                ? 'Replies tracked automatically in complaint threads'
                                : 'Required to dispatch complaints from your Gmail',
                            style: const TextStyle(fontSize: 11.5, color: AppTheme.inkMuted),
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right_rounded, color: AppTheme.inkMuted),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 14),

            if (dash.updateBanner != null) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFEFF6FF),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Text(dash.updateBanner!, style: const TextStyle(fontSize: 12.5)),
              ),
              const SizedBox(height: 12),
            ],
            if (dash.errorMessage != null) ...[
              ErrorBanner(
                message: dash.errorMessage!,
                onRetry: () => ref.read(dashboardControllerProvider.notifier).loadDashboard(),
              ),
              const SizedBox(height: 12),
            ],

            // Statistics Grid (Real Backend Counts Only)
            Row(
              children: [
                Expanded(
                  child: _StatTile(label: 'Total', value: summary.total, color: AppTheme.inkPrimary),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _StatTile(label: 'Pending', value: pendingCount, color: AppTheme.accentAmber),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: _StatTile(label: 'In Progress', value: summary.inProgress, color: AppTheme.primaryBlue),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _StatTile(label: 'Resolved', value: resolvedCount, color: AppTheme.secondaryGreen),
                ),
              ],
            ),
            const SizedBox(height: 18),

            // Recent Complaints Header + Check Updates
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Recent Complaints',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: AppTheme.inkPrimary),
                ),
                TextButton.icon(
                  onPressed: dash.checkingEmailUpdates
                      ? null
                      : () => ref.read(dashboardControllerProvider.notifier).checkEmailUpdates(),
                  icon: dash.checkingEmailUpdates
                      ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2))
                      : const Icon(Icons.sync_rounded, size: 16),
                  label: const Text('Check Updates', style: TextStyle(fontSize: 12.5)),
                ),
              ],
            ),
            const SizedBox(height: 8),
            if (dash.loading) ...[
              const LoadingSkeleton(height: 92),
              const SizedBox(height: 10),
              const LoadingSkeleton(height: 92),
            ] else if (dash.recentComplaints.isEmpty)
              const Card(
                child: Padding(
                  padding: EdgeInsets.all(20),
                  child: Column(
                    children: [
                      Icon(Icons.inbox_outlined, size: 34, color: AppTheme.inkMuted),
                      SizedBox(height: 8),
                      Text(
                        'No complaints reported yet.',
                        style: TextStyle(fontWeight: FontWeight.w700),
                      ),
                      SizedBox(height: 4),
                      Text(
                        'Tap the central Report camera button whenever you spot a civic problem.',
                        textAlign: TextAlign.center,
                        style: TextStyle(fontSize: 12.5, color: AppTheme.inkMuted),
                      ),
                    ],
                  ),
                ),
              )
            else
              ...dash.recentComplaints.map(
                (c) => Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: ComplaintCard(
                    complaint: c,
                    onTap: () => context.push('/complaints/${c.internalComplaintId}'),
                  ),
                ),
              ),

            if (dash.latestUpdates.isNotEmpty) ...[
              const SizedBox(height: 16),
              const Text(
                'Latest Authority Updates',
                style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: AppTheme.inkPrimary),
              ),
              const SizedBox(height: 8),
              ...dash.latestUpdates.take(3).map(
                    (n) => Card(
                      margin: const EdgeInsets.only(bottom: 8),
                      child: ListTile(
                        leading: Icon(
                          n.read ? Icons.notifications_none : Icons.notifications_active_rounded,
                          color: n.read ? AppTheme.inkMuted : AppTheme.primaryBlue,
                        ),
                        title: Text(n.title, style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700)),
                        subtitle: Text(
                          '${n.message}\n${DateFormatter.formatReadable(n.createdAt)}',
                          style: const TextStyle(fontSize: 12),
                        ),
                        onTap: n.complaintId.isNotEmpty
                            ? () => context.push('/complaints/${n.complaintId}')
                            : null,
                      ),
                    ),
                  ),
            ],
          ],
        ),
      ),
    );
  }
}

class _StatTile extends StatelessWidget {
  final String label;
  final int value;
  final Color color;

  const _StatTile({required this.label, required this.value, required this.color});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppTheme.surfaceWhite,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppTheme.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: const TextStyle(fontSize: 12, color: AppTheme.inkMuted)),
          const SizedBox(height: 4),
          Text(
            value.toString(),
            style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: color),
          ),
        ],
      ),
    );
  }
}
