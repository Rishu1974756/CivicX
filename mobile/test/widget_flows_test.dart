import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:civicx_mobile/features/onboarding/onboarding_screen.dart';
import 'package:civicx_mobile/widgets/demo_mode_banner.dart';
import 'package:civicx_mobile/widgets/status_badge.dart';

void main() {
  testWidgets('Onboarding displays all 3 citizen stages with Next and Skip', (tester) async {
    await tester.pumpWidget(
      const ProviderScope(
        child: MaterialApp(home: OnboardingScreen()),
      ),
    );

    expect(find.text('See a Problem?'), findsOneWidget);
    expect(find.text('Skip'), findsOneWidget);

    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Capture and Report'), findsOneWidget);

    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Track Your Complaint'), findsOneWidget);
    expect(find.text('Get Started'), findsOneWidget);
  });

  testWidgets('StatusBadge and DemoModeBanner display truthful citizen status', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              StatusBadge(status: 'Government Resolved'),
              DemoModeBanner(subtitle: 'Sent ONLY to rishu1974756@gmail.com'),
            ],
          ),
        ),
      ),
    );

    expect(find.text('Government Resolved'), findsOneWidget);
    expect(find.textContaining('DEMONSTRATION ONLY'), findsOneWidget);
    expect(find.textContaining('rishu1974756@gmail.com'), findsOneWidget);
  });
}
