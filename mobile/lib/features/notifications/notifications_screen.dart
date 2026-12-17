import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/date_formatter.dart';
import '../../providers/dashboard_provider.dart';
import '../../providers/notifications_provider.dart';
import '../../widgets/error_banner.dart';
import '../../widgets/loading_skeleton.dart';

class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(notificationsControllerProvider.notifier).load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final st = ref.watch(notificationsControllerProvider);
    final checking = ref.watch(dashboardControllerProvider.select((s) => s.checkingEmailUpdates));

    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [
          TextButton(
            onPressed: checking
                ? null
                : () async {
                    await ref.read(dashboardControllerProvider.notifier).checkEmailUpdates();
                    await ref.read(notificationsControllerProvider.notifier).load();
                  },
            child: const Text('Check Gmail'),
          ),
          if (st.unreadCount > 0)
            TextButton(
              onPressed: () => ref.read(notificationsControllerProvider.notifier).markAllRead(),
              child: const Text('Mark All Read'),
            ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => ref.read(notificationsControllerProvider.notifier).load(),
        child: st.loading
            ? ListView(
                padding: const EdgeInsets.all(16),
                children: const [
                  LoadingSkeleton(height: 82),
                  SizedBox(height: 10),
                  LoadingSkeleton(height: 82),
                ],
              )
            : st.errorMessage != null && st.items.isEmpty
                ? ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      ErrorBanner(
                        message: st.errorMessage!,
                        onRetry: () => ref.read(notificationsControllerProvider.notifier).load(),
                      ),
                    ],
                  )
                : st.items.isEmpty
                    ? ListView(
                        padding: const EdgeInsets.all(32),
                        children: const [
                          Icon(Icons.notifications_none_rounded, size: 42, color: AppTheme.inkMuted),
                          SizedBox(height: 10),
                          Text(
                            'No notifications yet.',
                            textAlign: TextAlign.center,
                            style: TextStyle(fontWeight: FontWeight.w700),
                          ),
                          SizedBox(height: 4),
                          Text(
                            'Submission confirmations, authority replies, and resolution prompts appear here.',
                            textAlign: TextAlign.center,
                            style: TextStyle(fontSize: 12.5, color: AppTheme.inkMuted),
                          ),
                        ],
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.fromLTRB(16, 12, 16, 100),
                        itemCount: st.items.length,
                        itemBuilder: (context, idx) {
                          final n = st.items[idx];
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            color: n.read ? AppTheme.surfaceWhite : const Color(0xFFEFF6FF),
                            child: ListTile(
                              leading: Icon(
                                n.read ? Icons.notifications_outlined : Icons.notifications_active_rounded,
                                color: n.read ? AppTheme.inkMuted : AppTheme.primaryBlue,
                              ),
                              title: Text(
                                n.title,
                                style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                              ),
                              subtitle: Text(
                                '${n.message}\n${DateFormatter.formatReadable(n.createdAt)}',
                                style: const TextStyle(fontSize: 12),
                              ),
                              trailing: !n.read
                                  ? TextButton(
                                      onPressed: () => ref.read(notificationsControllerProvider.notifier).markRead(n.id),
                                      child: const Text('Read'),
                                    )
                                  : null,
                              onTap: () {
                                if (!n.read) {
                                  ref.read(notificationsControllerProvider.notifier).markRead(n.id);
                                }
                                if (n.complaintId.isNotEmpty) {
                                  context.push('/complaints/${n.complaintId}');
                                }
                              },
                            ),
                          );
                        },
                      ),
      ),
    );
  }
}
