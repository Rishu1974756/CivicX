import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/preferences_provider.dart';
import '../../providers/report_flow_provider.dart';
import '../../widgets/error_banner.dart';

class AiAnalysisScreen extends ConsumerStatefulWidget {
  const AiAnalysisScreen({super.key});

  @override
  ConsumerState<AiAnalysisScreen> createState() => _AiAnalysisScreenState();
}

class _AiAnalysisScreenState extends ConsumerState<AiAnalysisScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _startAnalysis());
  }

  Future<void> _startAnalysis() async {
    final lang = ref.read(preferencesControllerProvider).language;
    final ok = await ref.read(reportFlowControllerProvider.notifier).runAiAnalysis(language: lang);
    if (ok && mounted) {
      context.pushReplacement('/complaint-review');
    }
  }

  @override
  Widget build(BuildContext context) {
    final flow = ref.watch(reportFlowControllerProvider);
    final orderedKeys = const [
      'optimizing_photo',
      'identifying_problem',
      'detecting_location',
      'finding_authority',
      'retrieving_rag',
      'preparing_complaint',
    ];

    return Scaffold(
      appBar: AppBar(
        title: const Text('Analyzing Civic Issue'),
        automaticallyImplyLeading: false,
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (flow.capturedPhoto != null)
                ClipRRect(
                  borderRadius: BorderRadius.circular(18),
                  child: Image.file(flow.capturedPhoto!.file, height: 150, fit: BoxFit.cover),
                ),
              const SizedBox(height: 18),
              const Text(
                'Processing your photograph with real backend AI services...',
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: AppTheme.inkPrimary),
              ),
              const SizedBox(height: 14),
              Expanded(
                child: ListView.separated(
                  itemCount: orderedKeys.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 10),
                  itemBuilder: (context, idx) {
                    final k = orderedKeys[idx];
                    final stage = flow.stages[k];
                    final status = stage?.status ?? 'pending';
                    return Container(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      decoration: BoxDecoration(
                        color: AppTheme.surfaceWhite,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: status == 'completed'
                              ? AppTheme.secondaryGreen.withValues(alpha: 0.45)
                              : status == 'in_progress'
                                  ? AppTheme.primaryBlue
                                  : AppTheme.borderLight,
                        ),
                      ),
                      child: Row(
                        children: [
                          _StageStatusIcon(status: status),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              stage?.label ?? k,
                              style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600),
                            ),
                          ),
                          if (stage?.ms != null)
                            Text(
                              '${stage!.ms!.round()} ms',
                              style: const TextStyle(fontSize: 11.5, color: AppTheme.inkMuted),
                            ),
                        ],
                      ),
                    );
                  },
                ),
              ),
              if (flow.errorMessage != null) ...[
                ErrorBanner(message: flow.errorMessage!, onRetry: _startAnalysis),
                const SizedBox(height: 12),
              ],
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () {
                        ref.read(reportFlowControllerProvider.notifier).cancelAnalysis();
                        context.pop();
                      },
                      child: const Text('Cancel'),
                    ),
                  ),
                  if (!flow.analyzing && flow.errorMessage != null) ...[
                    const SizedBox(width: 12),
                    Expanded(
                      child: ElevatedButton(
                        onPressed: _startAnalysis,
                        child: const Text('Retry Analysis'),
                      ),
                    ),
                  ],
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StageStatusIcon extends StatelessWidget {
  final String status;

  const _StageStatusIcon({required this.status});

  @override
  Widget build(BuildContext context) {
    if (status == 'completed') {
      return const Icon(Icons.check_circle_rounded, color: AppTheme.secondaryGreen, size: 22);
    }
    if (status == 'in_progress') {
      return const SizedBox(
        width: 20,
        height: 20,
        child: CircularProgressIndicator(strokeWidth: 2.2, color: AppTheme.primaryBlue),
      );
    }
    if (status == 'failed') {
      return const Icon(Icons.cancel_rounded, color: AppTheme.dangerRed, size: 22);
    }
    return const Icon(Icons.radio_button_unchecked_rounded, color: AppTheme.inkMuted, size: 20);
  }
}
