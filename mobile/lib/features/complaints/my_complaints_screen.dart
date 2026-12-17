import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/complaints_provider.dart';
import '../../widgets/complaint_card.dart';
import '../../widgets/error_banner.dart';
import '../../widgets/loading_skeleton.dart';

class MyComplaintsScreen extends ConsumerStatefulWidget {
  const MyComplaintsScreen({super.key});

  @override
  ConsumerState<MyComplaintsScreen> createState() => _MyComplaintsScreenState();
}

class _MyComplaintsScreenState extends ConsumerState<MyComplaintsScreen> {
  final _searchCtrl = TextEditingController();

  static const _filters = [
    {'label': 'All', 'value': 'ALL'},
    {'label': 'Submitted', 'value': 'Submitted'},
    {'label': 'In Progress', 'value': 'Government Assigned'},
    {'label': 'Resolved', 'value': 'Government Resolved'},
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(complaintsControllerProvider.notifier).loadInitial();
    });
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final st = ref.watch(complaintsControllerProvider);
    final items = st.filteredItems;

    return Scaffold(
      appBar: AppBar(title: const Text('My Complaints')),
      body: Column(
        children: [
          Container(
            color: AppTheme.surfaceWhite,
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
            child: Column(
              children: [
                TextField(
                  controller: _searchCtrl,
                  onChanged: (q) => ref.read(complaintsControllerProvider.notifier).setSearchQuery(q),
                  decoration: InputDecoration(
                    hintText: 'Search reference ID, category, authority...',
                    prefixIcon: const Icon(Icons.search_rounded),
                    suffixIcon: _searchCtrl.text.isNotEmpty
                        ? IconButton(
                            onPressed: () {
                              _searchCtrl.clear();
                              ref.read(complaintsControllerProvider.notifier).setSearchQuery('');
                            },
                            icon: const Icon(Icons.clear_rounded),
                          )
                        : null,
                  ),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  height: 36,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    itemCount: _filters.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 8),
                    itemBuilder: (context, idx) {
                      final f = _filters[idx];
                      final selected = st.statusFilter == f['value'];
                      return ChoiceChip(
                        label: Text(f['label']!),
                        selected: selected,
                        onSelected: (_) {
                          ref.read(complaintsControllerProvider.notifier).loadInitial(statusFilter: f['value']);
                        },
                      );
                    },
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () => ref.read(complaintsControllerProvider.notifier).loadInitial(),
              child: st.loading
                  ? ListView(
                      padding: const EdgeInsets.all(16),
                      children: const [
                        LoadingSkeleton(height: 102),
                        SizedBox(height: 10),
                        LoadingSkeleton(height: 102),
                        SizedBox(height: 10),
                        LoadingSkeleton(height: 102),
                      ],
                    )
                  : st.errorMessage != null && items.isEmpty
                      ? ListView(
                          padding: const EdgeInsets.all(16),
                          children: [
                            ErrorBanner(
                              message: st.errorMessage!,
                              onRetry: () => ref.read(complaintsControllerProvider.notifier).loadInitial(),
                            ),
                          ],
                        )
                      : items.isEmpty
                          ? ListView(
                              padding: const EdgeInsets.all(32),
                              children: const [
                                Icon(Icons.assignment_outlined, size: 42, color: AppTheme.inkMuted),
                                SizedBox(height: 10),
                                Text(
                                  'No complaints match your filter.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(fontWeight: FontWeight.w700),
                                ),
                              ],
                            )
                          : ListView.builder(
                              padding: const EdgeInsets.fromLTRB(16, 12, 16, 100),
                              itemCount: items.length + (st.page < st.totalPages ? 1 : 0),
                              itemBuilder: (context, idx) {
                                if (idx == items.length) {
                                  return Padding(
                                    padding: const EdgeInsets.symmetric(vertical: 10),
                                    child: OutlinedButton(
                                      onPressed: st.loadingMore
                                          ? null
                                          : () => ref.read(complaintsControllerProvider.notifier).loadMore(),
                                      child: st.loadingMore
                                          ? const SizedBox(
                                              width: 18,
                                              height: 18,
                                              child: CircularProgressIndicator(strokeWidth: 2),
                                            )
                                          : const Text('Load More Complaints'),
                                    ),
                                  );
                                }
                                final c = items[idx];
                                return Padding(
                                  padding: const EdgeInsets.only(bottom: 10),
                                  child: ComplaintCard(
                                    complaint: c,
                                    onTap: () => context.push('/complaints/${c.internalComplaintId}'),
                                  ),
                                );
                              },
                            ),
            ),
          ),
        ],
      ),
    );
  }
}
