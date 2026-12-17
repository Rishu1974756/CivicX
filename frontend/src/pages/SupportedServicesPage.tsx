import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Building2, Camera, ExternalLink, Globe, Info, MapPin, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import { ErrorState, SkeletonBlock } from "../components/shared";
import { IntegrationMethodBadge } from "../components/StatusBadge";
import type {
  AuthorityIntegrationItem,
  AuthorityMetadataSummary,
  GovRegistrySummaryResponse,
  IndianCityRecord,
  IndianStateRecord,
  SectorSummary,
} from "../types/api";

function getHonestAvailabilityLabel(
  authority: AuthorityMetadataSummary,
  integration?: AuthorityIntegrationItem,
): { text: string; tone: string } {
  if (integration?.access_status === "authorized" || (authority.submission_method === "official_api" && authority.configured)) {
    return { text: "Direct API Ready", tone: "bg-emerald-50 text-[#059669] border-emerald-200" };
  }
  if (integration?.access_status === "approval_required" || (authority.submission_method === "official_api" && !authority.configured)) {
    return { text: "Official API (Credentials Pending)", tone: "bg-amber-50 text-amber-800 border-amber-200" };
  }
  if (authority.submission_method === "official_email" || integration?.access_status === "email_accepted") {
    return { text: "Official Grievance Email", tone: "bg-blue-50 text-[#2563EB] border-blue-200" };
  }
  if (authority.submission_method === "official_portal_handoff") {
    return { text: "Official Portal Handoff", tone: "bg-amber-50 text-amber-800 border-amber-200" };
  }
  return { text: "Manual Assistance", tone: "bg-slate-100 text-[#64748B] border-slate-200" };
}

export const SupportedServicesPage: React.FC = () => {
  const [authorities, setAuthorities] = useState<AuthorityMetadataSummary[]>([]);
  const [sectors, setSectors] = useState<SectorSummary[]>([]);
  const [states, setStates] = useState<IndianStateRecord[]>([]);
  const [cities, setCities] = useState<IndianCityRecord[]>([]);
  const [integrationsMap, setIntegrationsMap] = useState<Record<string, AuthorityIntegrationItem>>({});
  const [registryData, setRegistryData] = useState<GovRegistrySummaryResponse["registry"] | null>(null);

  const [selectedState, setSelectedState] = useState("ALL");
  const [selectedCity, setSelectedCity] = useState("ALL");
  const [selectedSector, setSelectedSector] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [authRes, secRes, statesRes, intRes] = await Promise.all([
        apiClient.listAuthorities(),
        apiClient.listSectors(),
        apiClient.listStates(),
        apiClient.listIntegrations(),
      ]);
      setAuthorities(authRes.authorities);
      setSectors(secRes.sectors);
      setStates(statesRes.states);
      const map: Record<string, AuthorityIntegrationItem> = {};
      intRes.integrations.forEach((item) => {
        map[item.id] = item;
      });
      setIntegrationsMap(map);
      if (typeof apiClient.getAuthorityRegistry === "function") {
        apiClient
          .getAuthorityRegistry()
          .then((reg) => setRegistryData(reg.registry))
          .catch(() => setRegistryData(null));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load supported government services.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDirectory();
  }, [loadDirectory]);

  useEffect(() => {
    if (selectedState === "ALL") {
      setCities([]);
      setSelectedCity("ALL");
      return;
    }
    let active = true;
    void apiClient.listCities(selectedState).then((res) => {
      if (active) {
        setCities(res.cities);
        setSelectedCity("ALL");
      }
    }).catch(() => {
      if (active) setCities([]);
    });
    return () => {
      active = false;
    };
  }, [selectedState]);

  const selectedStateObj = states.find((s) => s.id === selectedState || s.name === selectedState);
  const selectedCityObj = cities.find((c) => c.id === selectedCity || c.name === selectedCity);

  const filteredAuthorities = useMemo(() => {
    const q = search.trim().toLowerCase();
    return authorities.filter((auth) => {
      if (selectedSector !== "ALL" && !auth.supported_sectors.includes(selectedSector)) {
        return false;
      }
      if (selectedState !== "ALL" && !auth.states.includes("ALL")) {
        const stateNames = [selectedState, selectedStateObj?.name, selectedStateObj?.code]
          .filter(Boolean)
          .map((x) => x!.toLowerCase());
        const matchesState = auth.states.some((s) => stateNames.includes(s.toLowerCase()));
        if (!matchesState) return false;
      }
      if (selectedCity !== "ALL" && !auth.cities.includes("ALL")) {
        const cityName = (selectedCityObj?.name || selectedCity).toLowerCase();
        const matchesCity = auth.cities.some((c) => c.toLowerCase() === cityName);
        if (!matchesCity) return false;
      }
      if (q) {
        const hay = `${auth.authority_name} ${auth.description} ${auth.states.join(" ")} ${auth.cities.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [authorities, search, selectedCity, selectedCityObj?.name, selectedSector, selectedState, selectedStateObj?.code, selectedStateObj?.name]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F172A]">
            Supported Civic Services &amp; Authorities
          </h2>
          <p className="text-xs sm:text-sm text-[#64748B]">
            Explore verified civic issue categories and official routing availability across Indian states and municipalities.
          </p>
        </div>
        <Link
          to="/report"
          className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1D4ED8] shrink-0"
        >
          <Camera className="h-4 w-4" aria-hidden="true" />
          Report an Issue
        </Link>
      </div>

      {/* Filters */}
      {registryData?.coverage_summary ? (
        <section className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-3.5 shadow-xs">
            <p className="text-[11px] font-semibold text-[#64748B]">States Indexed</p>
            <p className="mt-1 text-xl font-bold text-[#0F172A]">
              {registryData.coverage_summary.states_covered ?? 28} / 28
            </p>
          </div>
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-3.5 shadow-xs">
            <p className="text-[11px] font-semibold text-[#64748B]">Union Territories</p>
            <p className="mt-1 text-xl font-bold text-[#0F172A]">
              {registryData.coverage_summary.union_territories_covered ?? 8} / 8
            </p>
          </div>
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-3.5 shadow-xs">
            <p className="text-[11px] font-semibold text-[#64748B]">Central Platforms</p>
            <p className="mt-1 text-xl font-bold text-[#0F172A]">
              {registryData.coverage_summary.central_platforms ?? 5}
            </p>
          </div>
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-3.5 shadow-xs">
            <p className="text-[11px] font-semibold text-[#64748B]">Shared ULB Platforms</p>
            <p className="mt-1 text-xl font-bold text-[#0F172A]">
              {registryData.coverage_summary.shared_providers ?? 3}
            </p>
          </div>
        </section>
      ) : null}

      <section className="rounded-3xl border border-[#E2E8F0] bg-white p-4 sm:p-5 shadow-xs space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]" aria-hidden="true" />
            <input
              type="search"
              placeholder="Search authority or city..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] pl-10 pr-3 text-sm text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none"
            />
          </div>

          <select
            aria-label="Filter by state"
            value={selectedState}
            onChange={(e) => setSelectedState(e.target.value)}
            className="min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 text-sm text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none"
          >
            <option value="ALL">All States &amp; UTs</option>
            {states.map((st) => (
              <option key={st.id} value={st.id}>
                {st.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by city"
            value={selectedCity}
            onChange={(e) => setSelectedCity(e.target.value)}
            disabled={selectedState === "ALL" || cities.length === 0}
            className="min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 text-sm text-[#0F172A] disabled:opacity-60 focus:bg-white focus:border-[#2563EB] focus:outline-none"
          >
            <option value="ALL">All Cities</option>
            {cities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by civic sector"
            value={selectedSector}
            onChange={(e) => setSelectedSector(e.target.value)}
            className="min-h-[44px] rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 text-sm text-[#0F172A] focus:bg-white focus:border-[#2563EB] focus:outline-none"
          >
            <option value="ALL">All Civic Sectors</option>
            {sectors.map((sec) => (
              <option key={sec.id} value={sec.id}>
                {sec.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-start gap-2 rounded-2xl border border-blue-100 bg-blue-50/70 px-3.5 py-2.5 text-xs text-slate-700">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#2563EB]" aria-hidden="true" />
          <span>
            CivicX honestly distinguishes Direct Government APIs from Official Portal Handoffs and Official Grievance Emails. Automated APIs require authorized municipal credentials.
          </span>
        </div>
      </section>

      {error ? (
        <ErrorState message={error} onRetry={() => void loadDirectory()} />
      ) : null}

      {/* Civic Sectors */}
      {!loading && sectors.length > 0 ? (
        <section aria-label="Supported civic issue sectors" className="space-y-3">
          <h3 className="text-base font-bold text-[#0F172A]">Recognized Civic Sectors ({sectors.length})</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {sectors.map((sec) => (
              <button
                key={sec.id}
                type="button"
                onClick={() => setSelectedSector((prev) => (prev === sec.id ? "ALL" : sec.id))}
                className={`rounded-2xl border p-4 text-left transition-all ${
                  selectedSector === sec.id
                    ? "border-[#2563EB] bg-blue-50/60 shadow-xs"
                    : "border-[#E2E8F0] bg-white hover:border-slate-300"
                }`}
              >
                <p className="text-sm font-bold text-[#0F172A]">{sec.label}</p>
                <p className="mt-1 text-xs text-[#64748B] line-clamp-2">{sec.description}</p>
              </button>
            ))}
          </div>
        </section>
      ) : null}

      {/* Registered Authorities */}
      <section aria-label="Registered government authorities" className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-bold text-[#0F172A]">
            Registered Authorities ({loading ? "..." : filteredAuthorities.length})
          </h3>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <SkeletonBlock key={i} className="h-44 w-full rounded-3xl" />
            ))}
          </div>
        ) : filteredAuthorities.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-[#E2E8F0] bg-white p-8 text-center">
            <Building2 className="mx-auto h-8 w-8 text-slate-400" aria-hidden="true" />
            <p className="mt-3 text-sm font-bold text-[#0F172A]">
              No registered local API matches this filter directly.
            </p>
            <p className="mt-1 text-xs sm:text-sm text-[#64748B]">
              Reset the location or sector filter to view national platforms like Swachhata or manual grievance guides.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredAuthorities.map((auth) => {
              const integration = integrationsMap[auth.authority_id];
              const badge = getHonestAvailabilityLabel(auth, integration);
              return (
                <article
                  key={auth.authority_id}
                  className="flex flex-col justify-between rounded-3xl border border-[#E2E8F0] bg-white p-5 shadow-xs space-y-4"
                >
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-[#2563EB]">
                          <Globe className="h-4 w-4" aria-hidden="true" />
                        </span>
                        <div>
                          <h4 className="text-sm sm:text-base font-bold text-[#0F172A]">
                            {auth.authority_name}
                          </h4>
                          <p className="text-[11px] uppercase tracking-wide font-semibold text-[#64748B]">
                            {auth.level} level
                          </p>
                        </div>
                      </div>
                      <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badge.tone}`}>
                        {badge.text}
                      </span>
                    </div>

                    <p className="text-xs sm:text-sm leading-relaxed text-[#64748B]">{auth.description}</p>

                    <div className="flex flex-wrap items-center gap-1.5 text-xs text-[#64748B]">
                      <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      <span>
                        Coverage:{" "}
                        <strong className="text-[#0F172A]">
                          {auth.states.includes("ALL") ? "Pan-India" : auth.states.join(", ")}
                        </strong>
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                    <IntegrationMethodBadge method={auth.submission_method} />
                    {auth.official_portal_url ? (
                      <a
                        href={auth.official_portal_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
                      >
                        Official Portal
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </a>
                    ) : null}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};

export default SupportedServicesPage;
