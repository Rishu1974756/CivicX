import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/date_formatter.dart';
import '../../providers/auth_provider.dart';
import '../../providers/gmail_provider.dart';
import '../../services/oauth_service.dart';
import '../../widgets/error_banner.dart';
import '../../widgets/loading_skeleton.dart';

class GmailConnectionScreen extends ConsumerStatefulWidget {
  const GmailConnectionScreen({super.key});

  @override
  ConsumerState<GmailConnectionScreen> createState() => _GmailConnectionScreenState();
}

class _GmailConnectionScreenState extends ConsumerState<GmailConnectionScreen> {
  StreamSubscription<GmailCallbackEvent>? _sub;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(gmailControllerProvider.notifier).refreshStatus();
    });
    _sub = ref.read(oauthServiceProvider).watchGmailCallbacks().listen((evt) {
      ref.read(gmailControllerProvider.notifier).handleCallbackEvent(evt);
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final gmail = ref.watch(gmailControllerProvider);
    final st = gmail.status;

    return Scaffold(
      appBar: AppBar(title: const Text('Gmail Submission & Tracking')),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () => ref.read(gmailControllerProvider.notifier).refreshStatus(),
          child: ListView(
            padding: const EdgeInsets.all(18),
            children: [
              if (gmail.loading)
                const LoadingSkeleton(height: 150)
              else
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(18),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Icon(
                              st.connected ? Icons.mark_email_read_rounded : Icons.mail_outline_rounded,
                              color: st.connected ? AppTheme.secondaryGreen : AppTheme.accentAmber,
                              size: 28,
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    st.isSameAsDemoAuthority
                                        ? 'Switch Citizen Gmail Required'
                                        : st.connected
                                            ? 'Gmail Connected'
                                            : 'Gmail Not Connected',
                                    style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
                                  ),
                                  Text(
                                    st.gmailEmail ?? 'No sender Gmail linked yet',
                                    style: const TextStyle(fontSize: 13, color: AppTheme.inkMuted),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const Divider(height: 24),
                        _InfoRow(label: 'Connection Status', value: st.connectionStatus),
                        _InfoRow(label: 'gmail.send Scope', value: st.hasSendScope ? 'Granted' : 'Pending'),
                        _InfoRow(label: 'gmail.readonly Scope', value: st.hasReadonlyScope ? 'Granted' : 'Pending'),
                        _InfoRow(
                          label: 'Last Thread Sync',
                          value: st.lastSyncAt != null ? DateFormatter.formatReadable(st.lastSyncAt) : 'Not synced yet',
                        ),
                      ],
                    ),
                  ),
                ),
              const SizedBox(height: 14),
              if (st.isSameAsDemoAuthority) ...[
                Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFFFBEB),
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: AppTheme.accentAmber),
                  ),
                  child: Text(
                    'Connected Gmail (${st.gmailEmail}) matches the configured Demo Authority inbox (${st.demoAuthorityEmail}). '
                    'Please connect a different citizen Gmail account to send demo complaints cleanly.',
                    style: const TextStyle(fontSize: 12.5, color: Color(0xFF78350F)),
                  ),
                ),
                const SizedBox(height: 12),
              ],
              if (gmail.feedbackMessage != null) ...[
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFECFDF5),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: AppTheme.secondaryGreen.withValues(alpha: 0.4)),
                  ),
                  child: Text(gmail.feedbackMessage!, style: const TextStyle(fontSize: 12.5)),
                ),
                const SizedBox(height: 12),
              ],
              if (gmail.errorMessage != null) ...[
                ErrorBanner(message: gmail.errorMessage!),
                const SizedBox(height: 12),
              ],
              const Card(
                child: Padding(
                  padding: EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Requested Permissions & Privacy Guarantee',
                        style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                      ),
                      SizedBox(height: 8),
                      Text(
                        '• Google Login & Gmail Authorization are separate.\n'
                        '• gmail.send dispatches confirmed complaints directly from your Gmail.\n'
                        '• gmail.readonly reads authority replies strictly inside active complaint threads.\n'
                        '• CivicX never reads unrelated personal emails and encrypts OAuth tokens on the backend (never stored in the mobile app).',
                        style: TextStyle(fontSize: 12.5, color: AppTheme.inkMuted, height: 1.45),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 18),
              ElevatedButton.icon(
                onPressed: gmail.busy ? null : () => ref.read(gmailControllerProvider.notifier).connectGmail(),
                icon: const Icon(Icons.link_rounded),
                label: Text(st.connected ? 'Reconnect / Switch Gmail' : 'Connect Gmail'),
              ),
              if (st.gmailEmail != null) ...[
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: gmail.busy ? null : () => ref.read(gmailControllerProvider.notifier).disconnectGmail(),
                  icon: const Icon(Icons.link_off_rounded, color: AppTheme.dangerRed),
                  label: const Text(
                    'Disconnect Gmail & Delete Tokens',
                    style: TextStyle(color: AppTheme.dangerRed),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  final String label;
  final String value;

  const _InfoRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: const TextStyle(fontSize: 12.5, color: AppTheme.inkMuted)),
          Text(value, style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
        ],
      ),
    );
  }
}
