import React from "react";
import { ArrowUpDown, Filter, Search, X } from "lucide-react";

export type ComplaintStatusFilter =
  | "ALL"
  | "Prepared"
  | "Awaiting Citizen Action"
  | "Submitted"
  | "Government Assigned"
  | "Government Resolved"
  | "Submission Failed";

export type DateRangeFilter = "all" | "7d" | "30d";
export type SortOption = "newest" | "oldest" | "severity";

const STATUS_PILLS: { value: ComplaintStatusFilter; label: string }[] = [
  { value: "ALL", label: "All" },
  { value: "Prepared", label: "Drafts" },
  { value: "Awaiting Citizen Action", label: "Awaiting Submission" },
  { value: "Submitted", label: "Submitted" },
  { value: "Government Assigned", label: "In Progress" },
  { value: "Government Resolved", label: "Resolved" },
  { value: "Submission Failed", label: "Failed" },
];

interface ComplaintFiltersProps {
  statusFilter: ComplaintStatusFilter;
  onStatusChange: (status: ComplaintStatusFilter) => void;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  sectorFilter: string;
  onSectorChange: (sector: string) => void;
  availableSectors: string[];
  dateRange: DateRangeFilter;
  onDateRangeChange: (range: DateRangeFilter) => void;
  sortBy: SortOption;
  onSortChange: (sort: SortOption) => void;
  onClearAll: () => void;
  hasActiveFilters: boolean;
}

export const ComplaintFilters: React.FC<ComplaintFiltersProps> = ({
  statusFilter,
  onStatusChange,
  searchQuery,
  onSearchChange,
  sectorFilter,
  onSectorChange,
  availableSectors,
  dateRange,
  onDateRangeChange,
  sortBy,
  onSortChange,
  onClearAll,
  hasActiveFilters,
}) => {
  return (
    <section
      aria-label="Filter and search complaints"
      className="rounded-3xl border border-[#E2E8F0] bg-white p-4 sm:p-5 shadow-xs space-y-4"
    >
      {/* Status Chips */}
      <div className="flex flex-wrap items-center gap-2">
        {STATUS_PILLS.map((pill) => {
          const active = statusFilter === pill.value;
          return (
            <button
              key={pill.value}
              type="button"
              onClick={() => onStatusChange(pill.value)}
              className={`min-h-[38px] rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/40 ${
                active
                  ? "border-[#2563EB] bg-[#2563EB] text-white shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#64748B] hover:border-slate-300 hover:text-[#0F172A]"
              }`}
            >
              {pill.label}
            </button>
          );
        })}
      </div>

      {/* Search & Dropdown Controls */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
        <div className="relative md:col-span-5">
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
            aria-hidden="true"
          />
          <input
            type="search"
            aria-label="Search complaints"
            placeholder="Search issue, authority, city, or reference ID..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] pl-10 pr-4 text-sm text-[#0F172A] placeholder:text-[#64748B] focus:bg-white focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
          />
        </div>

        <div className="md:col-span-3">
          <label className="sr-only" htmlFor="filter-sector">
            Category filter
          </label>
          <div className="relative">
            <Filter
              className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]"
              aria-hidden="true"
            />
            <select
              id="filter-sector"
              value={sectorFilter}
              onChange={(e) => onSectorChange(e.target.value)}
              className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] pl-9 pr-3 text-xs sm:text-sm font-medium text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none"
            >
              <option value="ALL">All Categories</option>
              {availableSectors.map((sector) => (
                <option key={sector} value={sector}>
                  {sector}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="md:col-span-2">
          <label className="sr-only" htmlFor="filter-date">
            Date range
          </label>
          <select
            id="filter-date"
            value={dateRange}
            onChange={(e) => onDateRangeChange(e.target.value as DateRangeFilter)}
            className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 text-xs sm:text-sm font-medium text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none"
          >
            <option value="all">Any Date</option>
            <option value="7d">Last 7 Days</option>
            <option value="30d">Last 30 Days</option>
          </select>
        </div>

        <div className="md:col-span-2 flex items-center gap-2">
          <div className="relative flex-1">
            <ArrowUpDown
              className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#64748B]"
              aria-hidden="true"
            />
            <select
              aria-label="Sort complaints"
              value={sortBy}
              onChange={(e) => onSortChange(e.target.value as SortOption)}
              className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] pl-9 pr-2 text-xs sm:text-sm font-medium text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none"
            >
              <option value="newest">Newest</option>
              <option value="oldest">Oldest</option>
              <option value="severity">Severity</option>
            </select>
          </div>

          {hasActiveFilters ? (
            <button
              type="button"
              onClick={onClearAll}
              title="Reset filters"
              aria-label="Reset filters"
              className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-xl border border-[#E2E8F0] bg-white text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A]"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : null}
        </div>
      </div>
    </section>
  );
};
