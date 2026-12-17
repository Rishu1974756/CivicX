import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/complaint_model.dart';
import '../repositories/complaint_repository.dart';
import 'dashboard_provider.dart';

class ComplaintsListState {
  final List<ComplaintModel> items;
  final String statusFilter;
  final String searchQuery;
  final int page;
  final int totalPages;
  final bool loading;
  final bool loadingMore;
  final String? errorMessage;

  const ComplaintsListState({
    this.items = const [],
    this.statusFilter = 'ALL',
    this.searchQuery = '',
    this.page = 1,
    this.totalPages = 1,
    this.loading = false,
    this.loadingMore = false,
    this.errorMessage,
  });

  ComplaintsListState copyWith({
    List<ComplaintModel>? items,
    String? statusFilter,
    String? searchQuery,
    int? page,
    int? totalPages,
    bool? loading,
    bool? loadingMore,
    String? errorMessage,
    bool clearError = false,
  }) {
    return ComplaintsListState(
      items: items ?? this.items,
      statusFilter: statusFilter ?? this.statusFilter,
      searchQuery: searchQuery ?? this.searchQuery,
      page: page ?? this.page,
      totalPages: totalPages ?? this.totalPages,
      loading: loading ?? this.loading,
      loadingMore: loadingMore ?? this.loadingMore,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }

  List<ComplaintModel> get filteredItems {
    final q = searchQuery.trim().toLowerCase();
    if (q.isEmpty) return items;
    return items.where((c) {
      return c.categoryName.toLowerCase().contains(q) ||
          c.authorityName.toLowerCase().contains(q) ||
          c.referenceNumber.toLowerCase().contains(q) ||
          c.address.toLowerCase().contains(q) ||
          (c.governmentId ?? '').toLowerCase().contains(q);
    }).toList();
  }
}

class ComplaintsController extends StateNotifier<ComplaintsListState> {
  final ComplaintRepository _repo;

  ComplaintsController(this._repo) : super(const ComplaintsListState());

  Future<void> loadInitial({String? statusFilter}) async {
    final nextFilter = statusFilter ?? state.statusFilter;
    state = state.copyWith(loading: true, statusFilter: nextFilter, page: 1, clearError: true);
    try {
      final res = await _repo.listMyComplaints(status: nextFilter, page: 1, limit: 15);
      state = state.copyWith(
        items: res.complaints,
        page: res.page,
        totalPages: res.totalPages,
        loading: false,
      );
    } catch (e) {
      state = state.copyWith(loading: false, errorMessage: e.toString());
    }
  }

  Future<void> loadMore() async {
    if (state.loadingMore || state.page >= state.totalPages) return;
    state = state.copyWith(loadingMore: true);
    try {
      final nextPage = state.page + 1;
      final res = await _repo.listMyComplaints(status: state.statusFilter, page: nextPage, limit: 15);
      state = state.copyWith(
        items: [...state.items, ...res.complaints],
        page: res.page,
        totalPages: res.totalPages,
        loadingMore: false,
      );
    } catch (e) {
      state = state.copyWith(loadingMore: false, errorMessage: e.toString());
    }
  }

  void setSearchQuery(String query) {
    state = state.copyWith(searchQuery: query);
  }
}

final complaintsControllerProvider = StateNotifierProvider<ComplaintsController, ComplaintsListState>((ref) {
  return ComplaintsController(ref.watch(complaintRepositoryProvider));
});
