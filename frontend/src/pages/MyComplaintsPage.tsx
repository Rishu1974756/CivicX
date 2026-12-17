import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Camera, ChevronLeft, ChevronRight, FileText } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import {
  ComplaintCard,
  ComplaintFilters,
  ComplaintTable,
  type ComplaintStatusFilter,
  type DateRangeFilter,
  type SortOption,
} from "../components/complaints";
import { Button, ComplaintListSkeleton, EmptyState, ErrorState } from "../components/shared";
import { useIsDesktop } from "../hooks/useMediaQuery";
import type { ComplaintRecord } from "../types/api";

const PAGE_SIZE = 10;

const SEVERITY_RANK: Record<string, number> = {
  CRITICAL: 4,
  HIGH: 3,
  MEDIUM: 2,
  LOW: 1,
};

export const MyComplaintsPage: React.FC = () => {
  const navigate = useNavigate();
  const isDesktop = useIsDesktop();

  const [complaints, setComplaints] = useState<ComplaintRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [checkingUpdates, setCheckingUpdates] = useState(false);
  const [updateNote, setUpdateNote] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState<ComplaintStatusFilter>("ALL");
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [sectorFilter, setSectorFilter] = useState("ALL");
  const [dateRange, setDateRange] = useState<DateRangeFilter>("all");
  const [sortBy, setSortBy] = useState<SortOption>("newest");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim().toLowerCase());
      setPage(1);
    }, 220);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadComplaints = useCallback(async (selectedStatus: ComplaintStatusFilter) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listMyComplaints(
        selectedStatus === "ALL" ? undefined : { status: selectedStatus },
      );
      setComplaints(data.complaints);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load your complaint history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadComplaints(statusFilter);
  }, [loadComplaints, statusFilter]);

  useEffect(() => {
    const hasActiveDemo = complaints.some(
      (c) =>
        (c.app_mode === "demo" || c.is_demo) &&
        !["closed", "citizen_confirmed_resolution", "rejected"].includes(c.internal_status || ""),
    );
    if (!hasActiveDemo || typeof apiClient.checkTrackingUpdates !== "function") return;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      void apiClient
        .checkTrackingUpdates()
        .then((res) => {
          if (res.updates_applied > 0) {
            setUpdateNote(`Applied ${res.updates_applied} new authority email update(s).`);
            void loadComplaints(statusFilter);
          }
        })
        .catch(() => {});
    }, 10_000);
    return () => window.clearInterval(timer);
  }, [complaints, loadComplaints, statusFilter]);

  const handleCheckUpdates = async () => {
    if (typeof apiClient.checkTrackingUpdates !== "function") return;
    setCheckingUpdates(true);
    setUpdateNote(null);
    try {
      const res = await apiClient.checkTrackingUpdates();
      setUpdateNote(
        res.updates_applied > 0
          ? `Applied ${res.updates_applied} complaint status update(s) from your Gmail thread.`
          : res.message || "Checked complaint Gmail threads — no new authority replies yet.",
      );
      if (res.updates_applied > 0) {
        await loadComplaints(statusFilter);
      }
    } catch (err) {
      setUpdateNote(err instanceof ApiError ? err.message : "Could not check Gmail updates right now.");
    } finally {
      setCheckingUpdates(false);
    }
  };

  const availableSectors = useMemo(() => {
    const unique = new Set<string>();
    complaints.forEach((c) => {
      if (c.category_name) unique.add(c.category_name);
    });
    return Array.from(unique).sort();
  }, [complaints]);

  const filteredComplaints = useMemo(() => {
    const nowMs = Date.now();
    const list = complaints.filter((c) => {
      if (sectorFilter !== "ALL" && c.category_name !== sectorFilter) return false;
      if (dateRange !== "all") {
        const createdMs = new Date(c.created_at).getTime();
        const maxAgeDays = dateRange === "7d" ? 7 : 30;
        if (!Number.isNaN(createdMs) && nowMs - createdMs > maxAgeDays * 86400_000) {
          return false;
        }
      }
      if (debouncedSearch) {
        const haystack = [
          c.category_name,
          c.authority_name,
          c.address,
          c.city,
          c.state,
          c.internal_complaint_id,
          c.reference_number,
          c.government_id,
          c.formal_description,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(debouncedSearch)) return false;
      }
      return true;
    });

    return [...list].sort((a, b) => {
      if (sortBy === "oldest") {
        return new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
      }
      if (sortBy === "severity") {
        const diff = (SEVERITY_RANK[b.severity.toUpperCase()] ?? 0) - (SEVERITY_RANK[a.severity.toUpperCase()] ?? 0);
        if (diff !== 0) return diff;
      }
      return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
    });
  }, [complaints, dateRange, debouncedSearch, sectorFilter, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filteredComplaints.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedComplaints = filteredComplaints.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const hasActiveFilters =
    statusFilter !== "ALL" ||
    searchInput.trim() !== "" ||
    sectorFilter !== "ALL" ||
    dateRange !== "all";

  const clearAllFilters = () => {
    setStatusFilter("ALL");
    setSearchInput("");
    setDebouncedSearch("");
    setSectorFilter("ALL");
    setDateRange("all");
    setSortBy("newest");
    setPage(1);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F172A]">My Complaints</h2>
          <p className="text-xs sm:text-sm text-[#64748B]">
            Track submissions, review authority handoff steps, and sync official statuses.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          {typeof apiClient.checkTrackingUpdates === "function" ? (
            <Button
              type="button"
              variant="outline"
              loading={checkingUpdates}
              onClick={() => void handleCheckUpdates()}
              className="flex-1 sm:flex-initial"
            >
              Check for Updates
            </Button>
          ) : null}
          <Button type="button" onClick={() => navigate("/report")} className="flex-1 sm:flex-initial">
            <Camera className="h-4 w-4" aria-hidden="true" />
            Report Problem
          </Button>
        </div>
      </div>

      {updateNote ? (
        <div className="rounded-2xl border border-blue-200 bg-blue-50/70 px-4 py-2.5 text-xs text-blue-950">
          {updateNote}
        </div>
      ) : null}

      <ComplaintFilters
        statusFilter={statusFilter}
        onStatusChange={(s) => {
          setStatusFilter(s);
          setPage(1);
        }}
        searchQuery={searchInput}
        onSearchChange={setSearchInput}
        sectorFilter={sectorFilter}
        onSectorChange={(sec) => {
          setSectorFilter(sec);
          setPage(1);
        }}
        availableSectors={availableSectors}
        dateRange={dateRange}
        onDateRangeChange={(d) => {
          setDateRange(d);
          setPage(1);
        }}
        sortBy={sortBy}
        onSortChange={(s) => {
          setSortBy(s);
          setPage(1);
        }}
        onClearAll={clearAllFilters}
        hasActiveFilters={hasActiveFilters}
      />

      {error ? (
        <ErrorState
          title="Could not load complaints"
          message={error}
          onRetry={() => void loadComplaints(statusFilter)}
        />
      ) : null}

      {loading ? (
        <ComplaintListSkeleton rows={4} />
      ) : pagedComplaints.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No complaints match this filter yet."
          description={
            hasActiveFilters
              ? "Try adjusting your search query, status pill, or date range."
              : "You haven't reported any civic problems yet. Capture your first issue photo to get started."
          }
          action={
            hasActiveFilters ? (
              <Button type="button" variant="outline" onClick={clearAllFilters}>
                Clear Filters
              </Button>
            ) : (
              <Button type="button" onClick={() => navigate("/report")}>
                <Camera className="h-4 w-4" aria-hidden="true" />
                Report Your First Issue
              </Button>
            )
          }
        />
      ) : (
        <>
          {isDesktop ? (
            <ComplaintTable complaints={pagedComplaints} />
          ) : (
            <div className="space-y-3">
              {pagedComplaints.map((c) => (
                <ComplaintCard key={c.internal_complaint_id} complaint={c} />
              ))}
            </div>
          )}

          {totalPages > 1 ? (
            <div className="flex items-center justify-between rounded-2xl border border-[#E2E8F0] bg-white px-4 py-3 text-xs sm:text-sm">
              <span className="text-[#64748B]">
                Page <strong className="text-[#0F172A]">{safePage}</strong> of{" "}
                <strong className="text-[#0F172A]">{totalPages}</strong> ({filteredComplaints.length} results)
              </span>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  Prev
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
};

export default MyComplaintsPage;
