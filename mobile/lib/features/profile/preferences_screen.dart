import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/constants/app_constants.dart';
import '../../models/user_model.dart';
import '../../providers/preferences_provider.dart';

class PreferencesScreen extends ConsumerStatefulWidget {
  const PreferencesScreen({super.key});

  @override
  ConsumerState<PreferencesScreen> createState() => _PreferencesScreenState();
}

class _PreferencesScreenState extends ConsumerState<PreferencesScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(preferencesControllerProvider.notifier).load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final prefs = ref.watch(preferencesControllerProvider);
    final ctrl = ref.read(preferencesControllerProvider.notifier);

    return Scaffold(
      appBar: AppBar(title: const Text('Notifications & Language')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: DropdownButtonFormField<String>(
                key: ValueKey('lang_${prefs.language}'),
                initialValue: prefs.language,
                decoration: const InputDecoration(
                  labelText: 'Preferred Complaint Language (Regional Support)',
                ),
                items: AppConstants.supportedLanguages
                    .map(
                      (lang) => DropdownMenuItem(
                        value: lang['code'],
                        child: Text('${lang['label']} (${lang['nativeLabel']})'),
                      ),
                    )
                    .toList(),
                onChanged: (val) {
                  if (val != null) {
                    ctrl.update(UserPreferencesModel(
                      language: val,
                      pushEnabled: prefs.pushEnabled,
                      emailUpdatesEnabled: prefs.emailUpdatesEnabled,
                      resolutionAlertsEnabled: prefs.resolutionAlertsEnabled,
                      gmailExpiryAlertsEnabled: prefs.gmailExpiryAlertsEnabled,
                    ));
                  }
                },
              ),
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: Column(
              children: [
                SwitchListTile(
                  value: prefs.pushEnabled,
                  title: const Text('Push Notifications (FCM Ready)'),
                  onChanged: (v) => ctrl.update(UserPreferencesModel(
                    language: prefs.language,
                    pushEnabled: v,
                    emailUpdatesEnabled: prefs.emailUpdatesEnabled,
                    resolutionAlertsEnabled: prefs.resolutionAlertsEnabled,
                    gmailExpiryAlertsEnabled: prefs.gmailExpiryAlertsEnabled,
                  )),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  value: prefs.emailUpdatesEnabled,
                  title: const Text('Authority Gmail Reply Alerts'),
                  onChanged: (v) => ctrl.update(UserPreferencesModel(
                    language: prefs.language,
                    pushEnabled: prefs.pushEnabled,
                    emailUpdatesEnabled: v,
                    resolutionAlertsEnabled: prefs.resolutionAlertsEnabled,
                    gmailExpiryAlertsEnabled: prefs.gmailExpiryAlertsEnabled,
                  )),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  value: prefs.resolutionAlertsEnabled,
                  title: const Text('Resolution Verification Prompts'),
                  onChanged: (v) => ctrl.update(UserPreferencesModel(
                    language: prefs.language,
                    pushEnabled: prefs.pushEnabled,
                    emailUpdatesEnabled: prefs.emailUpdatesEnabled,
                    resolutionAlertsEnabled: v,
                    gmailExpiryAlertsEnabled: prefs.gmailExpiryAlertsEnabled,
                  )),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
