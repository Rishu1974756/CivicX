import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/report_flow_provider.dart';
import '../../widgets/demo_mode_banner.dart';
import '../../widgets/status_badge.dart';

class SubmissionResultScreen extends ConsumerWidget {
  const SubmissionResultScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final complaint = ref.watch(reportFlowControllerProvider.select((s) => s.submittedComplaint));
    if (complaint == null) {
      return Scaffold(
        body: Center(
          child: ElevatedButton(
            onPressed: () => context.go('/home'),
            child: const Text('Go to Home'),
          ),
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Submission Summary'),
        automaticallyImplyLeading: false,
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: AppTheme.surfaceWhite,
                borderRadius: BorderRadius.circular(22),
                border: Border.all(color: AppTheme.secondaryGreen.withValues(alpha: 0.4)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.check_circle_rounded, color: AppTheme.secondaryGreen, size: 32),
                      const SizedBox(width: 10),
                      Expanded(child: StatusBadge(status: complaint.status)),
                    ],
                  ),
                  const SizedBox(height: 14),
                  const Text(
                    'Complaint Submitted',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800),
                  ),
                  const SizedBox(height: 6),
                  Text(complaint.submissionMessage, style: const TextStyle(fontSize: 13.5)),
                  const Divider(height: 24),
                  Text(
                    'CivicX Reference ID: ${complaint.referenceNumber}',
                    style: const TextStyle(fontWeight: FontWeight.w700, color: AppTheme.primaryBlue),
                  ),
                  if (complaint.governmentId != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text(
                        'Official Ticket ID: ${complaint.governmentId}',
                        style: const TextStyle(fontWeight: FontWeight.w700, color: AppTheme.secondaryGreen),
                      ),
                    ),
                  if (complaint.senderEmail != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text('Sent From Gmail: ${complaint.senderEmail}'),
                    ),
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text('Responsible Authority: ${complaint.authorityName}'),
                  ),
                ],
              ),
            ),
            if (complaint.isDemo) ...[
              const SizedBox(height: 14),
              DemoModeBanner(
                subtitle: 'Recipient: ${complaint.demoRecipientEmail ?? "Demo Inbox"}\n'
                    'Reply tracking will monitor your complaint Gmail thread automatically.',
              ),
            ],
            const SizedBox(height: 20),
            ElevatedButton.icon(
              onPressed: () {
                ref.read(reportFlowControllerProvider.notifier).discardCurrentDraft();
                context.go('/complaints/${complaint.internalComplaintId}');
              },
              icon: const Icon(Icons.timeline_rounded),
              label: const Text('Track Complaint Lifecycle'),
            ),
            const SizedBox(height: 10),
            OutlinedButton(
              onPressed: () {
                ref.read(reportFlowControllerProvider.notifier).discardCurrentDraft();
                context.go('/home');
              },
              child: const Text('Back to Home Dashboard'),
            ),
          ],
        ),
      ),
    );
  }
}
