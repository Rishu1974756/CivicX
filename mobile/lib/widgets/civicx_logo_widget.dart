import 'package:flutter/material.dart';

class CivicXLogoWidget extends StatelessWidget {
  final double height;
  final bool iconOnly;

  const CivicXLogoWidget({
    super.key,
    this.height = 44,
    this.iconOnly = false,
  });

  @override
  Widget build(BuildContext context) {
    final assetPath = iconOnly
        ? 'assets/images/civicx_icon.png'
        : 'assets/images/civicx_logo_compact.png';
    return Image.asset(
      assetPath,
      height: height,
      fit: BoxFit.contain,
      errorBuilder: (_, __, ___) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: height,
            height: height,
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF2563EB), Color(0xFF059669)],
              ),
              borderRadius: BorderRadius.circular(12),
            ),
            child: const Icon(Icons.location_city_rounded, color: Colors.white),
          ),
          if (!iconOnly) ...[
            const SizedBox(width: 10),
            const Text(
              'CivicX',
              style: TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w800,
                color: Color(0xFF0F172A),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
