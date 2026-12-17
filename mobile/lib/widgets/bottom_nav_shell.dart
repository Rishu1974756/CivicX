import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/theme/app_theme.dart';
import '../providers/notifications_provider.dart';

/// Five-tab Material 3 navigation shell keeping a prominent center Camera Report action.
class BottomNavShell extends ConsumerWidget {
  final StatefulNavigationShell navigationShell;

  const BottomNavShell({super.key, required this.navigationShell});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final unreadCount = ref.watch(notificationsControllerProvider.select((s) => s.unreadCount));
    final currentIdx = navigationShell.currentIndex;

    return Scaffold(
      body: navigationShell,
      floatingActionButtonLocation: FloatingActionButtonLocation.centerDocked,
      floatingActionButton: FloatingActionButton.large(
        heroTag: 'civicx_center_report_fab',
        onPressed: () => context.push('/camera-report'),
        backgroundColor: AppTheme.primaryBlue,
        foregroundColor: Colors.white,
        shape: const CircleBorder(),
        tooltip: 'Report Civic Issue',
        child: const Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.camera_alt_rounded, size: 28),
            Text('Report', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700)),
          ],
        ),
      ),
      bottomNavigationBar: BottomAppBar(
        color: AppTheme.surfaceWhite,
        surfaceTintColor: Colors.transparent,
        elevation: 8,
        notchMargin: 8,
        shape: const CircularNotchedRectangle(),
        child: SizedBox(
          height: 64,
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              _NavTabButton(
                icon: Icons.home_rounded,
                label: 'Home',
                selected: currentIdx == 0,
                onTap: () => navigationShell.goBranch(0, initialLocation: currentIdx == 0),
              ),
              _NavTabButton(
                icon: Icons.assignment_outlined,
                label: 'Complaints',
                selected: currentIdx == 1,
                onTap: () => navigationShell.goBranch(1, initialLocation: currentIdx == 1),
              ),
              const SizedBox(width: 64), // Center notch spacer for Camera FAB
              _NavTabButton(
                icon: Icons.notifications_outlined,
                label: 'Alerts',
                selected: currentIdx == 2,
                badgeCount: unreadCount,
                onTap: () => navigationShell.goBranch(2, initialLocation: currentIdx == 2),
              ),
              _NavTabButton(
                icon: Icons.person_outline_rounded,
                label: 'Profile',
                selected: currentIdx == 3,
                onTap: () => navigationShell.goBranch(3, initialLocation: currentIdx == 3),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _NavTabButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool selected;
  final int badgeCount;
  final VoidCallback onTap;

  const _NavTabButton({
    required this.icon,
    required this.label,
    required this.selected,
    required this.onTap,
    this.badgeCount = 0,
  });

  @override
  Widget build(BuildContext context) {
    final color = selected ? AppTheme.primaryBlue : AppTheme.inkMuted;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Badge.count(
              count: badgeCount,
              isLabelVisible: badgeCount > 0,
              child: Icon(icon, color: color, size: 22),
            ),
            const SizedBox(height: 2),
            Text(
              label,
              style: TextStyle(
                fontSize: 11,
                fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                color: color,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
