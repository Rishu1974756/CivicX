import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

class TermsPrivacyScreen extends StatelessWidget {
  final String initialTab;

  const TermsPrivacyScreen({super.key, this.initialTab = 'privacy'});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(initialTab == 'terms' ? 'Terms of Service' : 'Privacy Policy & Data Use'),
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: const [
            Text(
              'CivicX Privacy Policy & Google Limited Use Commitment',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: AppTheme.inkPrimary),
            ),
            SizedBox(height: 12),
            Text(
              '1. Purpose & Platform Status\n'
              'CivicX is an independent civic grievance reporting assistant. In Demo Mode, complaints are sent strictly to the configured demo inbox for evaluation and never filed with official government authorities.\n\n'
              '2. Camera & Location Privacy\n'
              'Live photographs and GPS coordinates are captured strictly with your permission to identify civic issues and route complaints. All EXIF tracking metadata is stripped by the backend before cloud storage.\n\n'
              '3. Separate Per-User Gmail Authorization\n'
              'Google Sign-In only verifies your identity (openid, email, profile). Optional Gmail authorization requests gmail.send and gmail.readonly solely to submit confirmed complaints from your account and read authority replies inside those complaint threads. Unrelated personal emails are never scanned or used to train AI models.\n\n'
              '4. Token Security & Account Deletion\n'
              'All Gmail OAuth tokens are encrypted at rest on the CivicX backend using Fernet encryption. You can disconnect Gmail or permanently delete your account and stored tokens anytime from Profile.',
              style: TextStyle(fontSize: 14, height: 1.5, color: AppTheme.inkPrimary),
            ),
          ],
        ),
      ),
    );
  }
}
