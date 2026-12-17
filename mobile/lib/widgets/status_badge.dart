import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

class StatusBadge extends StatelessWidget {
  final String status;

  const StatusBadge({super.key, required this.status});

  @override
  Widget build(BuildContext context) {
    final lower = status.toLowerCase();
    Color bg = const Color(0xFFEFF6FF);
    Color fg = AppTheme.primaryBlueDark;
    if (lower.contains('resolved')) {
      bg = const Color(0xFFECFDF5);
      fg = AppTheme.secondaryGreen;
    } else if (lower.contains('failed') || lower.contains('rejected')) {
      bg = const Color(0xFFFEF2F2);
      fg = AppTheme.dangerRed;
    } else if (lower.contains('action') || lower.contains('unavailable')) {
      bg = const Color(0xFFFFFBEB);
      fg = AppTheme.accentAmber;
    } else if (lower.contains('assigned') || lower.contains('progress')) {
      bg = const Color(0xFFEEF2FF);
      fg = const Color(0xFF4338CA);
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: fg.withValues(alpha: 0.25)),
      ),
      child: Text(
        status,
        style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: fg),
      ),
    );
  }
}
