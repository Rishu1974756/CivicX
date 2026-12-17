import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/auth_provider.dart';

class _OnboardingPageData {
  final String title;
  final String subtitle;
  final IconData icon;
  final Color accent;
  final String? previewAsset;

  const _OnboardingPageData({
    required this.title,
    required this.subtitle,
    required this.icon,
    required this.accent,
    this.previewAsset,
  });
}

class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  final PageController _pageController = PageController();
  int _pageIndex = 0;

  static const _pages = [
    _OnboardingPageData(
      title: 'See a Problem?',
      subtitle:
          'Potholes, garbage piles, open manholes, broken streetlights or water leaks — you never need to figure out department portals.',
      icon: Icons.visibility_rounded,
      accent: AppTheme.primaryBlue,
      previewAsset: 'assets/images/civic_road_demo.jpg',
    ),
    _OnboardingPageData(
      title: 'Capture and Report',
      subtitle:
          'Snap a live photograph. CivicX detects the issue with Gemini Vision, pins accurate GPS coordinates, retrieves government guidelines, and drafts a formal grievance.',
      icon: Icons.camera_alt_rounded,
      accent: AppTheme.secondaryGreen,
      previewAsset: 'assets/images/civic_sanitation_demo.jpg',
    ),
    _OnboardingPageData(
      title: 'Track Your Complaint',
      subtitle:
          'Send from your authorized Gmail and let our backend LangGraph agent read authority replies, update progress timelines, and let you verify real fixes.',
      icon: Icons.track_changes_rounded,
      accent: AppTheme.primaryBlueDark,
    ),
  ];

  @override
  void dispose() {
    _pageController.dispose();
    super.dispose();
  }

  Future<void> _finish() async {
    await ref.read(authControllerProvider.notifier).completeOnboarding();
    if (mounted) context.go('/login');
  }

  @override
  Widget build(BuildContext context) {
    final isLast = _pageIndex == _pages.length - 1;
    return Scaffold(
      backgroundColor: AppTheme.surfaceWhite,
      body: SafeArea(
        child: Column(
          children: [
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                onPressed: _finish,
                child: const Text('Skip', style: TextStyle(fontWeight: FontWeight.w600)),
              ),
            ),
            Expanded(
              child: PageView.builder(
                controller: _pageController,
                itemCount: _pages.length,
                onPageChanged: (idx) => setState(() => _pageIndex = idx),
                itemBuilder: (context, idx) {
                  final p = _pages[idx];
                  return Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 16),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        if (p.previewAsset != null)
                          ClipRRect(
                            borderRadius: BorderRadius.circular(24),
                            child: Image.asset(
                              p.previewAsset!,
                              height: 210,
                              width: double.infinity,
                              fit: BoxFit.cover,
                            ),
                          )
                        else
                          Container(
                            width: 150,
                            height: 150,
                            decoration: BoxDecoration(
                              color: p.accent.withValues(alpha: 0.1),
                              shape: BoxShape.circle,
                            ),
                            child: Icon(p.icon, size: 72, color: p.accent),
                          ),
                        const SizedBox(height: 32),
                        Text(
                          p.title,
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 24,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.inkPrimary,
                          ),
                        ),
                        const SizedBox(height: 14),
                        Text(
                          p.subtitle,
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 15,
                            height: 1.5,
                            color: AppTheme.inkMuted,
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: List.generate(
                _pages.length,
                (i) => AnimatedContainer(
                  duration: const Duration(milliseconds: 220),
                  margin: const EdgeInsets.symmetric(horizontal: 4),
                  width: _pageIndex == i ? 24 : 8,
                  height: 8,
                  decoration: BoxDecoration(
                    color: _pageIndex == i ? AppTheme.primaryBlue : AppTheme.borderLight,
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(24),
              child: SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: () {
                    if (isLast) {
                      _finish();
                    } else {
                      _pageController.nextPage(
                        duration: const Duration(milliseconds: 300),
                        curve: Curves.easeOutCubic,
                      );
                    }
                  },
                  child: Text(isLast ? 'Get Started' : 'Next'),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
