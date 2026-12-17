import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/auth_provider.dart';
import '../../providers/gmail_provider.dart';

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(authControllerProvider.select((s) => s.user));
    final gmail = ref.watch(gmailControllerProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Profile & Settings')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 100),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Row(
                children: [
                  CircleAvatar(
                    radius: 28,
                    backgroundColor: AppTheme.primaryBlue.withValues(alpha: 0.12),
                    backgroundImage: (user?.profilePicture != null && user!.profilePicture!.isNotEmpty)
                        ? NetworkImage(user.profilePicture!)
                        : null,
                    child: (user?.profilePicture == null || user!.profilePicture!.isEmpty)
                        ? Text(
                            (user?.fullName.isNotEmpty == true ? user!.fullName[0] : 'C').toUpperCase(),
                            style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppTheme.primaryBlue),
                          )
                        : null,
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          user?.fullName ?? 'Citizen',
                          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                        ),
                        Text(user?.email ?? '', style: const TextStyle(fontSize: 13, color: AppTheme.inkMuted)),
                        if ((user?.mobileNumber ?? '').isNotEmpty)
                          Text(user!.mobileNumber, style: const TextStyle(fontSize: 12, color: AppTheme.inkMuted)),
                      ],
                    ),
                  ),
                  IconButton(
                    onPressed: () => context.push('/edit-profile'),
                    icon: const Icon(Icons.edit_outlined),
                    tooltip: 'Edit Profile',
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 14),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: Icon(
                    gmail.status.connected ? Icons.mark_email_read_outlined : Icons.mail_outline_rounded,
                    color: gmail.status.connected ? AppTheme.secondaryGreen : AppTheme.accentAmber,
                  ),
                  title: const Text('Connected Gmail Account', style: TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text(gmail.status.gmailEmail ?? 'Not connected'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/gmail-connection'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.tune_rounded),
                  title: const Text('Notifications & Language Settings', style: TextStyle(fontWeight: FontWeight.w600)),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/preferences'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.help_outline_rounded),
                  title: const Text('Help, Support & About CivicX', style: TextStyle(fontWeight: FontWeight.w600)),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/help-support'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.privacy_tip_outlined),
                  title: const Text('Privacy Policy & Terms', style: TextStyle(fontWeight: FontWeight.w600)),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/terms-privacy?tab=privacy'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: () async {
              await ref.read(authControllerProvider.notifier).logout();
              if (context.mounted) context.go('/login');
            },
            icon: const Icon(Icons.logout_rounded),
            label: const Text('Sign Out'),
          ),
          const SizedBox(height: 10),
          TextButton.icon(
            onPressed: () async {
              final confirmed = await showDialog<bool>(
                context: context,
                builder: (ctx) => AlertDialog(
                  title: const Text('Delete Account Permanently?'),
                  content: const Text(
                    'This revokes your Gmail authorization, erases encrypted OAuth tokens, and permanently deletes your CivicX citizen account.',
                  ),
                  actions: [
                    TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
                    TextButton(
                      onPressed: () => Navigator.pop(ctx, true),
                      child: const Text('Delete', style: TextStyle(color: AppTheme.dangerRed)),
                    ),
                  ],
                ),
              );
              if (confirmed == true) {
                final deleted = await ref.read(authControllerProvider.notifier).deleteAccount();
                if (deleted && context.mounted) context.go('/login');
              }
            },
            icon: const Icon(Icons.delete_forever_outlined, color: AppTheme.dangerRed),
            label: const Text('Delete Account & Stored Tokens', style: TextStyle(color: AppTheme.dangerRed)),
          ),
        ],
      ),
    );
  }
}
