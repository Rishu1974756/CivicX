import 'dart:io';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/constants/app_constants.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/date_formatter.dart';
import '../../providers/complaint_detail_provider.dart';
import '../../widgets/demo_mode_banner.dart';
import '../../widgets/error_banner.dart';
import '../../widgets/loading_skeleton.dart';
import '../../widgets/status_badge.dart';

class ComplaintDetailScreen extends ConsumerStatefulWidget {
  final String internalComplaintId;

  const ComplaintDetailScreen({super.key, required this.internalComplaintId});

  @override
  ConsumerState<ComplaintDetailScreen> createState() => _ComplaintDetailScreenState();
}

class _ComplaintDetailScreenState extends ConsumerState<ComplaintDetailScreen> {
  final _feedbackNotesCtrl = TextEditingController();
  File? _verificationPhoto;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(complaintDetailControllerProvider.notifier).load(widget.internalComplaintId);
    });
  }

  @override
  void dispose() {
    _feedbackNotesCtrl.dispose();
    super.dispose();
  }

  Future<void> _captureVerificationPhoto() async {
    final picker = ImagePicker();
    final xFile = await picker.pickImage(source: ImageSource.camera, imageQuality: 80);
    if (xFile != null && mounted) {
      setState(() => _verificationPhoto = File(xFile.path));
    }
  }

  @override
  Widget build(BuildContext context) {
    final st = ref.watch(complaintDetailControllerProvider);
    final complaint = st.complaint;
    final tracking = st.tracking;

    return Scaffold(
      appBar: AppBar(title: Text(complaint?.referenceNumber ?? 'Complaint Details')),
      body: st.loading
          ? ListView(
              padding: const EdgeInsets.all(16),
              children: const [
                LoadingSkeleton(height: 180),
                SizedBox(height: 12),
                LoadingSkeleton(height: 220),
              ],
            )
          : st.errorMessage != null && complaint == null
              ? Padding(
                  padding: const EdgeInsets.all(16),
                  child: ErrorBanner(
                    message: st.errorMessage!,
                    onRetry: () => ref.read(complaintDetailControllerProvider.notifier).load(widget.internalComplaintId),
                  ),
                )
              : complaint == null
                  ? const Center(child: Text('Complaint not found.'))
                  : RefreshIndicator(
                      onRefresh: () => ref.read(complaintDetailControllerProvider.notifier).load(widget.internalComplaintId),
                      child: ListView(
                        padding: const EdgeInsets.fromLTRB(16, 12, 16, 40),
                        children: [
                          if (complaint.isDemo) ...[
                            DemoModeBanner(
                              subtitle: 'Sent From: ${complaint.senderEmail ?? "Citizen Gmail"}\n'
                                  'Intended Authority: ${complaint.authorityName}\n'
                                  'Actual Demo Inbox: ${complaint.demoRecipientEmail ?? "Demo Inbox"}',
                            ),
                            const SizedBox(height: 12),
                          ],
                          if (st.actionMessage != null) ...[
                            Container(
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(
                                color: const Color(0xFFEFF6FF),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: Text(st.actionMessage!, style: const TextStyle(fontSize: 12.5)),
                            ),
                            const SizedBox(height: 12),
                          ],

                          // Evidence Photo & Primary Status
                          if ((complaint.imageUrl ?? '').isNotEmpty)
                            ClipRRect(
                              borderRadius: BorderRadius.circular(20),
                              child: CachedNetworkImage(
                                imageUrl: complaint.imageUrl!,
                                height: 210,
                                width: double.infinity,
                                fit: BoxFit.cover,
                              ),
                            ),
                          const SizedBox(height: 12),
                          Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      StatusBadge(status: complaint.status),
                                      const Spacer(),
                                      Text(
                                        complaint.severity,
                                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 10),
                                  Text(
                                    complaint.categoryName,
                                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(complaint.authorityName, style: const TextStyle(color: AppTheme.inkMuted)),
                                  const SizedBox(height: 8),
                                  Text(complaint.address, style: const TextStyle(fontSize: 13)),
                                  if ((tracking?.governmentId ?? complaint.governmentId ?? '').isNotEmpty)
                                    Padding(
                                      padding: const EdgeInsets.only(top: 8),
                                      child: Text(
                                        'Official Registration ID: ${tracking?.governmentId ?? complaint.governmentId}',
                                        style: const TextStyle(
                                          fontWeight: FontWeight.w700,
                                          color: AppTheme.secondaryGreen,
                                        ),
                                      ),
                                    ),
                                  if (tracking?.lastStatusSyncAt != null)
                                    Padding(
                                      padding: const EdgeInsets.only(top: 4),
                                      child: Text(
                                        'Last Synced: ${DateFormatter.formatReadable(tracking!.lastStatusSyncAt)}',
                                        style: const TextStyle(fontSize: 11.5, color: AppTheme.inkMuted),
                                      ),
                                    ),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(height: 12),

                          // Lifecycle Milestones (Separate from Physical Work Completion %)
                          Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text('Complaint Lifecycle', style: TextStyle(fontWeight: FontWeight.w800)),
                                  const SizedBox(height: 12),
                                  ...List.generate(AppConstants.lifecycleStages.length, (i) {
                                    final activeIdx = tracking?.lifecycleStepIndex ?? 0;
                                    final reached = i <= activeIdx;
                                    return Padding(
                                      padding: const EdgeInsets.symmetric(vertical: 4),
                                      child: Row(
                                        children: [
                                          Icon(
                                            reached ? Icons.check_circle_rounded : Icons.radio_button_unchecked,
                                            size: 20,
                                            color: reached ? AppTheme.secondaryGreen : AppTheme.inkMuted,
                                          ),
                                          const SizedBox(width: 10),
                                          Text(
                                            AppConstants.lifecycleStages[i],
                                            style: TextStyle(
                                              fontSize: 13.5,
                                              fontWeight: reached ? FontWeight.w700 : FontWeight.w500,
                                              color: reached ? AppTheme.inkPrimary : AppTheme.inkMuted,
                                            ),
                                          ),
                                        ],
                                      ),
                                    );
                                  }),
                                  if (tracking?.workCompletionPercentage != null) ...[
                                    const Divider(height: 20),
                                    Text(
                                      'Authority-Reported Physical Work Completion: ${tracking!.workCompletionPercentage}%',
                                      style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
                                    ),
                                    const SizedBox(height: 6),
                                    LinearProgressIndicator(
                                      value: (tracking.workCompletionPercentage! / 100.0).clamp(0.0, 1.0),
                                      color: AppTheme.secondaryGreen,
                                    ),
                                  ],
                                  if (tracking?.expectedCompletionDate != null)
                                    Padding(
                                      padding: const EdgeInsets.only(top: 8),
                                      child: Text(
                                        'Expected Completion Date: ${tracking!.expectedCompletionDate}',
                                        style: const TextStyle(fontSize: 12.5, color: AppTheme.inkPrimary),
                                      ),
                                    ),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(height: 12),

                          // Tracking Sync Buttons
                          Row(
                            children: [
                              Expanded(
                                child: OutlinedButton.icon(
                                  onPressed: st.syncing
                                      ? null
                                      : () => ref
                                          .read(complaintDetailControllerProvider.notifier)
                                          .checkEmailReplies(widget.internalComplaintId),
                                  icon: const Icon(Icons.mark_email_unread_outlined, size: 18),
                                  label: const Text('Check Gmail'),
                                ),
                              ),
                              const SizedBox(width: 10),
                              Expanded(
                                child: ElevatedButton.icon(
                                  onPressed: st.syncing
                                      ? null
                                      : () => ref
                                          .read(complaintDetailControllerProvider.notifier)
                                          .syncGovernmentApi(widget.internalComplaintId),
                                  icon: const Icon(Icons.sync_rounded, size: 18),
                                  label: const Text('Sync Official'),
                                ),
                              ),
                            ],
                          ),

                          if (complaint.isDemo) ...[
                            const SizedBox(height: 10),
                            Card(
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    const Text(
                                      'Demo Authority Reply Simulator',
                                      style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w800),
                                    ),
                                    const SizedBox(height: 8),
                                    Wrap(
                                      spacing: 8,
                                      runSpacing: 8,
                                      children: [
                                        ActionChip(
                                          label: const Text('Acknowledge'),
                                          onPressed: st.syncing
                                              ? null
                                              : () => ref
                                                  .read(complaintDetailControllerProvider.notifier)
                                                  .simulateDemoStage(widget.internalComplaintId, 'acknowledgement'),
                                        ),
                                        ActionChip(
                                          label: const Text('Work Started (45%)'),
                                          onPressed: st.syncing
                                              ? null
                                              : () => ref
                                                  .read(complaintDetailControllerProvider.notifier)
                                                  .simulateDemoStage(widget.internalComplaintId, 'work_started'),
                                        ),
                                        ActionChip(
                                          label: const Text('Authority Resolved'),
                                          onPressed: st.syncing
                                              ? null
                                              : () => ref
                                                  .read(complaintDetailControllerProvider.notifier)
                                                  .simulateDemoStage(widget.internalComplaintId, 'resolution'),
                                        ),
                                      ],
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ],

                          // Citizen Resolution Verification Section
                          if (tracking?.lifecycleStepIndex == 4 || complaint.status == 'Government Resolved') ...[
                            const SizedBox(height: 14),
                            Card(
                              child: Padding(
                                padding: const EdgeInsets.all(16),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.stretch,
                                  children: [
                                    const Text(
                                      'Citizen Verification: Has the problem actually been fixed?',
                                      style: TextStyle(fontWeight: FontWeight.w800),
                                    ),
                                    const SizedBox(height: 6),
                                    const Text(
                                      'CivicX never closes your complaint automatically until you verify the result.',
                                      style: TextStyle(fontSize: 12, color: AppTheme.inkMuted),
                                    ),
                                    const SizedBox(height: 10),
                                    TextField(
                                      controller: _feedbackNotesCtrl,
                                      maxLines: 2,
                                      decoration: const InputDecoration(labelText: 'Verification Notes (optional)'),
                                    ),
                                    const SizedBox(height: 8),
                                    OutlinedButton.icon(
                                      onPressed: _captureVerificationPhoto,
                                      icon: const Icon(Icons.camera_alt_outlined),
                                      label: Text(
                                        _verificationPhoto == null
                                            ? 'Capture Verification Photo (Optional)'
                                            : 'Verification Photo Ready',
                                      ),
                                    ),
                                    const SizedBox(height: 10),
                                    Row(
                                      children: [
                                        Expanded(
                                          child: OutlinedButton(
                                            onPressed: st.submittingFeedback
                                                ? null
                                                : () => ref
                                                    .read(complaintDetailControllerProvider.notifier)
                                                    .submitResolutionFeedback(
                                                      internalId: widget.internalComplaintId,
                                                      resolutionStatus: 'still_unresolved',
                                                      comments: _feedbackNotesCtrl.text,
                                                      evidencePhoto: _verificationPhoto,
                                                    ),
                                            child: const Text('Still Unresolved'),
                                          ),
                                        ),
                                        const SizedBox(width: 10),
                                        Expanded(
                                          child: ElevatedButton(
                                            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.secondaryGreen),
                                            onPressed: st.submittingFeedback
                                                ? null
                                                : () => ref
                                                    .read(complaintDetailControllerProvider.notifier)
                                                    .submitResolutionFeedback(
                                                      internalId: widget.internalComplaintId,
                                                      resolutionStatus: 'confirmed_resolved',
                                                      comments: _feedbackNotesCtrl.text,
                                                      evidencePhoto: _verificationPhoto,
                                                    ),
                                            child: const Text('Yes, Resolved'),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ],

                          // Authority Email Updates & Status History
                          if ((tracking?.emailMessages.isNotEmpty ?? false)) ...[
                            const SizedBox(height: 14),
                            const Text('Authority Email Replies', style: TextStyle(fontWeight: FontWeight.w800)),
                            const SizedBox(height: 6),
                            ...tracking!.emailMessages.map(
                              (m) => Card(
                                margin: const EdgeInsets.only(bottom: 8),
                                child: ListTile(
                                  title: Text(m.subject ?? 'Authority Reply', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                                  subtitle: Text(
                                    '${m.summary ?? ""}\nFrom: ${m.sender ?? "Authority"}',
                                    style: const TextStyle(fontSize: 12),
                                  ),
                                ),
                              ),
                            ),
                          ],

                          if ((tracking?.statusHistory.isNotEmpty ?? false)) ...[
                            const SizedBox(height: 14),
                            const Text('Timeline History', style: TextStyle(fontWeight: FontWeight.w800)),
                            const SizedBox(height: 6),
                            ...tracking!.statusHistory.map(
                              (h) => Card(
                                margin: const EdgeInsets.only(bottom: 8),
                                child: ListTile(
                                  dense: true,
                                  title: Text(h.newStatus, style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text(
                                    '${h.remarks ?? h.source}\n${DateFormatter.formatReadable(h.createdAt)}',
                                    style: const TextStyle(fontSize: 11.5),
                                  ),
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
