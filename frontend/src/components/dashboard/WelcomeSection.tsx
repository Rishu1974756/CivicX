import React from "react";
import { AlertTriangle, ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { extractFirstName, getTimeOfDayGreeting } from "../../config/designTokens";
import type { UserProfile } from "../../types/api";

interface WelcomeSectionProps {
  user: UserProfile | null;
}

export const WelcomeSection: React.FC<WelcomeSectionProps> = ({ user }) => {
  const firstName = extractFirstName(user?.full_name);
  const greeting = getTimeOfDayGreeting();
  const missingMobile = Boolean(user && !user.mobile_number);

  return (
    <section aria-label="Citizen welcome header" className="space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
        <div>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0F172A]">
            {greeting}, {firstName}
          </h2>
          <p className="mt-1 text-sm sm:text-base text-[#64748B]">
            Let&apos;s make your community better, one report at a time.
          </p>
        </div>
      </div>

      {missingMobile ? (
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50/90 px-4 py-3 text-sm text-amber-900">
          <div className="flex items-start sm:items-center gap-2.5">
            <AlertTriangle className="mt-0.5 sm:mt-0 h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
            <p className="text-xs sm:text-sm">
              Your account doesn&apos;t have a mobile number yet. Add it anytime in Profile — some government authorities ask for a phone number during submission.
            </p>
          </div>
          <Link
            to="/profile"
            className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-amber-950 underline underline-offset-2 hover:text-[#D97706]"
          >
            Update Profile
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      ) : null}
    </section>
  );
};
