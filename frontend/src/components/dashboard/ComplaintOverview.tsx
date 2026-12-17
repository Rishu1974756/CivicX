import React from "react";
import { CheckCircle2, Clock, FileCheck2, FolderKanban } from "lucide-react";
import {
  isAwaitingCitizenComplaint,
  isEmailDispatchedComplaint,
  isOfficiallyRegisteredComplaint,
  isVerifiedResolvedComplaint,
} from "../../config/designTokens";
import type { ComplaintRecord } from "../../types/api";
import { DashboardStatsSkeleton } from "../shared/Skeleton";

interface ComplaintOverviewProps {
  complaints: ComplaintRecord[];
  loading: boolean;
}

export const ComplaintOverview: React.FC<ComplaintOverviewProps> = ({ complaints, loading }) => {
  if (loading) {
    return <DashboardStatsSkeleton />;
  }

  const totalReports = complaints.length;
  const awaitingSubmission = complaints.filter(
    (c) =>
      isAwaitingCitizenComplaint(c.status) ||
      c.internal_status === "awaiting_acknowledgement" ||
      (c.status === "Submitted" && !c.government_id),
  ).length;
  const officiallyRegistered = complaints.filter((c) => isOfficiallyRegisteredComplaint(c)).length;
  const inProgressCount = complaints.filter(
    (c) =>
      c.status === "Government Assigned" ||
      ["assigned", "inspection_scheduled", "inspection_completed", "work_scheduled", "in_progress"].includes(
        c.internal_status || "",
      ),
  ).length;
  const verifiedResolved = complaints.filter((c) => isVerifiedResolvedComplaint(c.status)).length;
  const citizenConfirmedResolved = complaints.filter(
    (c) =>
      c.resolution_feedback?.status === "confirmed_resolved" ||
      c.internal_status === "citizen_confirmed_resolution",
  ).length;
  const emailDispatched = complaints.filter((c) => isEmailDispatchedComplaint(c)).length;
  const demoCount = complaints.filter((c) => c.app_mode === "demo" || c.is_demo).length;

  const cards = [
    {
      label: "Total Reports",
      value: totalReports,
      hint:
        demoCount > 0
          ? `Includes ${demoCount} clearly labeled demo record(s)`
          : emailDispatched > 0
            ? `Includes ${emailDispatched} sent via official email`
            : "All reports created by you",
      icon: FolderKanban,
      accent: "text-[#0F172A] bg-slate-100",
    },
    {
      label: "Awaiting Acknowledgement",
      value: awaitingSubmission,
      hint: "Submitted or portal handoffs awaiting reply",
      icon: Clock,
      accent: "text-[#D97706] bg-amber-50",
    },
    {
      label: "Officially Registered",
      value: officiallyRegistered,
      hint: `${inProgressCount} currently in progress`,
      icon: FileCheck2,
      accent: "text-[#2563EB] bg-blue-50",
    },
    {
      label: "Resolved",
      value: verifiedResolved,
      hint: `${citizenConfirmedResolved} citizen-confirmed resolution(s)`,
      icon: CheckCircle2,
      accent: "text-[#059669] bg-emerald-50",
    },
  ];

  return (
    <section aria-label="Complaint summary metrics" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-white p-4 shadow-xs"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#64748B]">{card.label}</span>
              <span className={`inline-flex h-8 w-8 items-center justify-center rounded-xl ${card.accent}`}>
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
            </div>
            <p className="mt-2.5 text-2xl sm:text-3xl font-bold tracking-tight text-[#0F172A]">
              {card.value}
            </p>
            <p className="mt-1 text-[11px] leading-snug text-[#64748B]">{card.hint}</p>
          </div>
        );
      })}
    </section>
  );
};
