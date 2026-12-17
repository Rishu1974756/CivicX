import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/auth_provider.dart';
import '../../widgets/error_banner.dart';

class GoogleLinkScreen extends ConsumerStatefulWidget {
  final String linkToken;
  final String email;
  final String message;

  const GoogleLinkScreen({
    super.key,
    required this.linkToken,
    required this.email,
    required this.message,
  });

  @override
  ConsumerState<GoogleLinkScreen> createState() => _GoogleLinkScreenState();
}

class _GoogleLinkScreenState extends ConsumerState<GoogleLinkScreen> {
  final _passwordCtrl = TextEditingController();
  bool _obscure = true;

  @override
  void dispose() {
    _passwordCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_passwordCtrl.text.isEmpty) return;
    final ok = await ref.read(authControllerProvider.notifier).completeGoogleLinking(
          linkToken: widget.linkToken,
          password: _passwordCtrl.text,
        );
    if (ok && mounted) {
      context.go('/home');
    }
  }

  @override
  Widget build(BuildContext context) {
    final authState = ref.watch(authControllerProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Verify Account Ownership')),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFFEFF6FF),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Text(
                  '${widget.message}\n\nAccount: ${widget.email}',
                  style: const TextStyle(fontSize: 13.5, color: AppTheme.inkPrimary),
                ),
              ),
              const SizedBox(height: 16),
              if (authState.errorMessage != null) ...[
                ErrorBanner(message: authState.errorMessage!),
                const SizedBox(height: 12),
              ],
              TextField(
                controller: _passwordCtrl,
                obscureText: _obscure,
                decoration: InputDecoration(
                  labelText: 'Existing CivicX Password',
                  prefixIcon: const Icon(Icons.lock_outline_rounded),
                  suffixIcon: IconButton(
                    onPressed: () => setState(() => _obscure = !_obscure),
                    icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined),
                  ),
                ),
              ),
              const SizedBox(height: 18),
              ElevatedButton(
                onPressed: authState.loadingAction ? null : _submit,
                child: authState.loadingAction
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                      )
                    : const Text('Verify & Link Google Account'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
