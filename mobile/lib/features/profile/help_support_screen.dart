import 'package:flutter/material.dart';

import '../../core/config/app_config.dart';
import '../../core/constants/app_constants.dart';
import '../../core/theme/app_theme.dart';

class HelpSupportScreen extends StatelessWidget {
  const HelpSupportScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Help & About CivicX')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('CivicX Mobile', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 4),
                  const Text(AppConstants.tagline, style: TextStyle(color: AppTheme.inkMuted)),
                  const Divider(height: 24),
                  Text('Environment: ${AppConfig.environment.name.toUpperCase()}'),
                  const SizedBox(height: 4),
                  Text('Backend URL: ${AppConfig.baseUrl}'),
                  const SizedBox(height: 12),
                  const Text(
                    'CivicX is an independent civic technology platform (not an official government app). '
                    'It connects citizens to authorized municipal APIs, verified portals, or citizen-authorized Gmail workflows.',
                    style: TextStyle(fontSize: 13, height: 1.45, color: AppTheme.inkMuted),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
