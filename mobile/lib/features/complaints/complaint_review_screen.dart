import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/auth_provider.dart';
import '../../providers/gmail_provider.dart';
import '../../providers/report_flow_provider.dart';
import '../../widgets/demo_mode_banner.dart';
import '../../widgets/error_banner.dart';

class ComplaintReviewScreen extends ConsumerStatefulWidget {
  const ComplaintReviewScreen({super.key});

  @override
  ConsumerState<ComplaintReviewScreen> createState() => _ComplaintReviewScreenState();
}

class _ComplaintReviewScreenState extends ConsumerState<ComplaintReviewScreen> {
  final _descCtrl = TextEditingController();
  final _landmarkCtrl = TextEditingController();
  final _addressCtrl = TextEditingController();
  bool _sharePersonalInfo = true;
  bool _locationConfirmed = true;
  bool _explicitConsent = false;
  String? _seededAnalysisId;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(gmailControllerProvider.notifier).refreshStatus();
    });
  }

  @override
  void dispose() {
    _descCtrl.dispose();
    _landmarkCtrl.dispose();
    _addressCtrl.dispose();
    super.dispose();
  }

  void _syncEditorsIfNeeded(String analysisId, String desc, String landmark, String address) {
    if (_seededAnalysisId != analysisId) {
      _seededAnalysisId = analysisId;
      _descCtrl.text = desc;
      _landmarkCtrl.text = landmark;
      _addressCtrl.text = address;
    }
  }

  Future<void> _openMap(double lat, double lon, String? osmUrl) async {
    final uri = Uri.parse(osmUrl ?? 'https://www.openstreetmap.org/?mlat=$lat&mlon=$lon#map=18/$lat/$lon');
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  Future<void> _submit() async {
    if (!_explicitConsent) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please confirm the problem accuracy before submitting.')),
      );
      return;
    }
    final ok = await ref.read(reportFlowControllerProvider.notifier).confirmAndSubmit(
          formalDescription: _descCtrl.text,
          landmark: _landmarkCtrl.text,
          sharePersonalInfo: _sharePersonalInfo,
          locationConfirmed: _locationConfirmed,
        );
    if (ok && mounted) {
      context.pushReplacement('/submission-result');
    }
  }

  @override
  Widget build(BuildContext context) {
    final flow = ref.watch(reportFlowControllerProvider);
    final gmail = ref.watch(gmailControllerProvider);
    final user = ref.watch(authControllerProvider.select((s) => s.user));
    final draft = flow.draft;

    if (draft == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Review Complaint')),
        body: Center(
          child: ElevatedButton(
            onPressed: () => context.go('/home'),
            child: const Text('Return to Dashboard'),
          ),
        ),
      );
    }

    _syncEditorsIfNeeded(
      draft.analysisId,
      draft.formalDescription,
      draft.suggestedLandmark,
      draft.location.formattedAddress,
    );

    final demo = draft.demoModeInfo;
    final isDemo = demo?.isDemoMode ?? (draft.appMode == 'demo');
    final needsGmailForDemo = isDemo && ((demo?.actualDemoRecipient ?? '').isNotEmpty || (demo?.demoEmailConfigured ?? false));
    final gmailReady = gmail.status.connected && !gmail.status.isSameAsDemoAuthority;
    final blockedByGmail = needsGmailForDemo && !gmailReady;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Review & Confirm'),
        actions: [
          TextButton(
            onPressed: flow.submitting
                ? null
                : () async {
                    await ref.read(reportFlowControllerProvider.notifier).discardCurrentDraft();
                    if (context.mounted) context.go('/home');
                  },
            child: const Text('Discard'),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 36),
          children: [
            if (isDemo) ...[
              DemoModeBanner(
                subtitle: 'From (Your Gmail): ${gmail.status.gmailEmail ?? "Not connected"}\n'
                    'Intended Authority: ${demo?.intendedAuthorityName ?? draft.authorityName}\n'
                    'Actual Demo Recipient: ${demo?.actualDemoRecipient ?? "Configured Demo Inbox"}',
              ),
              const SizedBox(height: 12),
            ],

            if (blockedByGmail) ...[
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFFFEF2F2),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: AppTheme.dangerRed.withValues(alpha: 0.4)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      gmail.status.isSameAsDemoAuthority
                          ? 'Your connected Gmail matches the Demo Authority inbox. Switch to a different citizen Gmail account before submitting.'
                          : 'Connect your Gmail account to dispatch this complaint from your Gmail and enable reply tracking.',
                      style: const TextStyle(fontSize: 12.5, color: Color(0xFF991B1B)),
                    ),
                    const SizedBox(height: 10),
                    ElevatedButton.icon(
                      onPressed: () => context.push('/gmail-connection'),
                      icon: const Icon(Icons.mail_outline_rounded),
                      label: Text(gmail.status.isSameAsDemoAuthority ? 'Switch Gmail Account' : 'Connect Gmail'),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 12),
            ],

            if (draft.duplicateWarning?.hasSimilarNearby == true) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFEFF6FF),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: AppTheme.primaryBlue.withValues(alpha: 0.3)),
                ),
                child: Text(
                  draft.duplicateWarning!.warningMessage,
                  style: const TextStyle(fontSize: 12.5, color: AppTheme.inkPrimary),
                ),
              ),
              const SizedBox(height: 12),
            ],

            if (flow.capturedPhoto != null)
              ClipRRect(
                borderRadius: BorderRadius.circular(18),
                child: Image.file(flow.capturedPhoto!.file, height: 190, width: double.infinity, fit: BoxFit.cover),
              ),
            const SizedBox(height: 14),

            // Category & AI Classification (Citizen-Correctable)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Detected Issue & Authority', style: TextStyle(fontWeight: FontWeight.w800)),
                        if (draft.confidence != null)
                          Text(
                            'AI Confidence ${(draft.confidence! * 100).round()}%',
                            style: const TextStyle(fontSize: 11.5, color: AppTheme.inkMuted),
                          ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    if (flow.canonicalIssues.isNotEmpty)
                      DropdownButtonFormField<String>(
                        key: ValueKey('issue_${draft.issueType}'),
                        initialValue: flow.canonicalIssues.any((i) => i.id == draft.issueType)
                            ? draft.issueType
                            : null,
                        decoration: const InputDecoration(labelText: 'Issue Category (Change to revalidate)'),
                        items: flow.canonicalIssues
                            .map((i) => DropdownMenuItem(value: i.id, child: Text(i.label, overflow: TextOverflow.ellipsis)))
                            .toList(),
                        onChanged: flow.updatingDraft
                            ? null
                            : (val) {
                                if (val != null && val != draft.issueType) {
                                  ref.read(reportFlowControllerProvider.notifier).changeIssueCategory(val);
                                }
                              },
                      )
                    else
                      Text('${draft.issueLabel} (${draft.severity})', style: const TextStyle(fontWeight: FontWeight.w600)),
                    const SizedBox(height: 12),
                    if (draft.eligibleAuthorities.isNotEmpty)
                      DropdownButtonFormField<String>(
                        key: ValueKey('auth_${draft.authorityId}'),
                        initialValue: draft.eligibleAuthorities.any((a) => a.authorityId == draft.authorityId)
                            ? draft.authorityId
                            : null,
                        decoration: const InputDecoration(labelText: 'Responsible Government Authority'),
                        items: draft.eligibleAuthorities
                            .map(
                              (a) => DropdownMenuItem(
                                value: a.authorityId,
                                child: Text(a.authorityName, overflow: TextOverflow.ellipsis),
                              ),
                            )
                            .toList(),
                        onChanged: flow.updatingDraft
                            ? null
                            : (val) {
                                if (val != null && val != draft.authorityId) {
                                  ref.read(reportFlowControllerProvider.notifier).reselectAuthority(val);
                                }
                              },
                      ),
                    if (draft.ambiguityInfo?.isAmbiguous == true) ...[
                      const SizedBox(height: 8),
                      Text(
                        draft.ambiguityInfo!.ambiguityReason ??
                            'Jurisdiction depends on road ownership. Confirm the right authority above.',
                        style: const TextStyle(fontSize: 12, color: AppTheme.accentAmber),
                      ),
                    ],
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),

            // GPS, Map Preview & Editable Location
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Location Verification', style: TextStyle(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 6),
                    Text(
                      'Coordinates: ${draft.location.latitude.toStringAsFixed(6)}, ${draft.location.longitude.toStringAsFixed(6)}',
                      style: const TextStyle(fontSize: 12, color: AppTheme.inkMuted),
                    ),
                    const SizedBox(height: 8),
                    TextField(
                      controller: _addressCtrl,
                      maxLines: 2,
                      decoration: const InputDecoration(labelText: 'Detected / Corrected Address'),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            onPressed: () => _openMap(
                              draft.location.latitude,
                              draft.location.longitude,
                              draft.location.osmUrl,
                            ),
                            icon: const Icon(Icons.map_outlined, size: 18),
                            label: const Text('Open Map Pin'),
                          ),
                        ),
                        const SizedBox(width: 8),
                        ElevatedButton(
                          onPressed: flow.updatingDraft
                              ? null
                              : () => ref.read(reportFlowControllerProvider.notifier).updateDraftLocationOrText(
                                    formattedAddress: _addressCtrl.text,
                                  ),
                          child: const Text('Update Location'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),

            // Formal Complaint Content
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Prepared Formal Grievance', style: TextStyle(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 6),
                    Text('Subject: ${draft.subject}', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _descCtrl,
                      maxLines: 5,
                      decoration: const InputDecoration(labelText: 'Formal Complaint Description'),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _landmarkCtrl,
                      decoration: const InputDecoration(labelText: 'Nearest Landmark'),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),

            if (draft.ragSources.isNotEmpty)
              Card(
                child: ExpansionTile(
                  title: Text(
                    'Official Reference Guidelines (${draft.ragSources.length})',
                    style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700),
                  ),
                  children: draft.ragSources
                      .map(
                        (s) => ListTile(
                          dense: true,
                          title: Text(s.sourceName, style: const TextStyle(fontWeight: FontWeight.w600)),
                          subtitle: Text(s.snippet, style: const TextStyle(fontSize: 12)),
                        ),
                      )
                      .toList(),
                ),
              ),
            const SizedBox(height: 12),

            CheckboxListTile(
              value: _locationConfirmed,
              onChanged: (v) => setState(() => _locationConfirmed = v ?? true),
              title: const Text('Photo accurately matches this exact location', style: TextStyle(fontSize: 13)),
              controlAffinity: ListTileControlAffinity.leading,
              contentPadding: EdgeInsets.zero,
            ),
            CheckboxListTile(
              value: _sharePersonalInfo,
              onChanged: (v) => setState(() => _sharePersonalInfo = v ?? true),
              title: Text(
                'Share citizen contact (${user?.email ?? ''}) for authority updates',
                style: const TextStyle(fontSize: 13),
              ),
              controlAffinity: ListTileControlAffinity.leading,
              contentPadding: EdgeInsets.zero,
            ),
            CheckboxListTile(
              value: _explicitConsent,
              onChanged: (v) => setState(() => _explicitConsent = v ?? false),
              title: const Text(
                'Is this really the problem you want to report? I approve submitting this complaint.',
                style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
              ),
              controlAffinity: ListTileControlAffinity.leading,
              contentPadding: EdgeInsets.zero,
            ),

            if (flow.errorMessage != null) ...[
              ErrorBanner(message: flow.errorMessage!),
              const SizedBox(height: 12),
            ],

            ElevatedButton.icon(
              onPressed: (flow.submitting || flow.updatingDraft || blockedByGmail) ? null : _submit,
              style: ElevatedButton.styleFrom(backgroundColor: AppTheme.secondaryGreen),
              icon: flow.submitting
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : const Icon(Icons.check_circle_outline_rounded),
              label: Text(flow.submitting ? 'Submitting...' : 'Confirm & Submit Complaint'),
            ),
          ],
        ),
      ),
    );
  }
}
