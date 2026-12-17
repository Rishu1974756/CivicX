import {
  AlertTriangle,
  Construction,
  Droplets,
  ExternalLink,
  Globe2,
  LampFloor,
  Mail,
  MapPin,
  ShieldAlert,
  ShowerHead,
  Trash2,
  Trees,
} from "lucide-react";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";
import type { AuthorityMetadataSummary, SectorSummary } from "../../types/api";
import { IntegrationMethodBadge } from "../StatusBadge";

interface SupportedServicesProps {
  authorities: AuthorityMetadataSummary[];
  sectors: SectorSummary[];
  loading: boolean;
  error: string | null;
}

interface CivicServiceDefinition {
  id: string;
  sectorKey: string;
  title: string;
  description: string;
  icon: typeof Trash2;
  fallbackAvailability: string;
}

const CIVIC_SERVICES: readonly CivicServiceDefinition[] = [
  {
    id: "garbage",
    sectorKey: "garbage",
    title: "Garbage and sanitation",
    description: "Overflowing public bins, illegal waste dumps, missed door-to-door pickup, and unswept streets.",
    icon: Trash2,
    fallbackAvailability: "Currently supported (Swachhata API / Portal Handoff)",
  },
  {
    id: "roads",
    sectorKey: "roads",
    title: "Road damage and potholes",
    description: "Potholes, broken asphalt, damaged footpaths, and construction debris obstructing civic roads.",
    icon: Construction,
    fallbackAvailability: "Official portal assistance (AP CDMA / CPGRAMS)",
  },
  {
    id: "manholes",
    sectorKey: "drainage_sewerage",
    title: "Open manholes",
    description: "Uncovered, broken, or displaced manhole covers posing immediate safety risks to pedestrians.",
    icon: AlertTriangle,
    fallbackAvailability: "Currently supported (Swachhata API / Portal Handoff)",
  },
  {
    id: "drainage",
    sectorKey: "drainage_sewerage",
    title: "Drainage problems",
    description: "Overflowing sewers, blocked storm drains, stagnant water logging, and septic tank overflow.",
    icon: Droplets,
    fallbackAvailability: "Currently supported (Swachhata API / Portal Handoff)",
  },
  {
    id: "street_lighting",
    sectorKey: "street_lighting",
    title: "Street lighting",
    description: "Non-functional, flickering, or damaged civic streetlights creating dark public zones.",
    icon: LampFloor,
    fallbackAvailability: "Official portal assistance (AP CDMA / CPGRAMS)",
  },
  {
    id: "water_supply",
    sectorKey: "water_supply",
    title: "Water supply",
    description: "Leaking municipal water pipelines, burst mains, and disrupted civic drinking water supply.",
    icon: ShowerHead,
    fallbackAvailability: "Official portal assistance (AP CDMA / CPGRAMS)",
  },
  {
    id: "public_toilets",
    sectorKey: "public_toilets",
    title: "Public toilets",
    description: "Unclean community restrooms, blocked drains, or missing water and lighting in public toilets.",
    icon: ShieldAlert,
    fallbackAvailability: "Currently supported (Swachhata API / Portal Handoff)",
  },
  {
    id: "environment",
    sectorKey: "environment",
    title: "Environmental issues",
    description: "Open garbage burning, hazardous roadside dumping, and localized pollution spots.",
    icon: Trees,
    fallbackAvailability: "Currently supported (Swachhata API / Portal Handoff)",
  },
];

function resolveServiceSupport(
  sectorKey: string,
  authorities: AuthorityMetadataSummary[],
  fallbackText: string,
): { label: string; tone: "supported" | "portal" | "planned" } {
  const matching = authorities.filter((a) => a.supported_sectors.includes(sectorKey));
  if (matching.some((a) => a.submission_method === "official_api")) {
    return { label: "API Supported", tone: "supported" };
  }
  if (matching.some((a) => a.submission_method === "official_portal_handoff")) {
    return { label: "Portal Assistance", tone: "portal" };
  }
  if (fallbackText.toLowerCase().includes("currently supported")) {
    return { label: "API Supported", tone: "supported" };
  }
  return { label: "Portal Assistance", tone: "portal" };
}

/**
 * Displays verified civic issue sectors, live registered authorities, and honest integration availability.
 */
export function SupportedServices({ authorities, sectors, loading, error }: SupportedServicesProps) {
  const { ref, visible } = useRevealOnScroll<HTMLElement>();

  const badgeToneClass = {
    supported: "bg-emerald-50 text-[#059669] border-emerald-200",
    portal: "bg-blue-50 text-[#2563EB] border-blue-200",
    planned: "bg-slate-100 text-[#64748B] border-[#E2E8F0]",
  } as const;

  return (
    <section
      ref={ref}
      id="supported-services"
      className={`border-t border-[#E2E8F0] bg-[#F8FAFC] py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-12">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl space-y-2">
            <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2563EB]">Coverage &amp; Channels</p>
            <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
              One platform. Multiple civic problems.
            </h2>
            <p className="text-base text-[#64748B]">
              Verified civic sectors routed dynamically using live registry configuration—clearly distinguishing
              official API integrations from guided portal assistance and planned channels.
            </p>
          </div>

          {/* Transparent Integration Legend */}
          <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[#059669]">
              Currently supported
            </span>
            <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[#2563EB]">
              Official portal assistance
            </span>
            <span className="rounded-full border border-[#E2E8F0] bg-white px-3 py-1 text-[#64748B]">
              Planned integration / Email
            </span>
          </div>
        </div>

        {/* 8 Core Civic Problem Domains */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {CIVIC_SERVICES.map((svc) => {
            const Icon = svc.icon;
            const liveSector = sectors.find((s) => s.id === svc.sectorKey);
            const support = resolveServiceSupport(svc.sectorKey, authorities, svc.fallbackAvailability);
            return (
              <div
                key={svc.id}
                className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)] transition-all hover:border-slate-300 hover:shadow-sm"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-[#0F172A]">
                      <Icon className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
                    </span>
                    <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${badgeToneClass[support.tone]}`}>
                      {support.label}
                    </span>
                  </div>
                  <h3 className="mt-4 text-base font-bold text-[#0F172A]">{svc.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#64748B]">
                    {liveSector?.description || svc.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>

        {/* Planned Channel Disclosure Row */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex items-start gap-3.5 rounded-2xl border border-[#E2E8F0] bg-white p-5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-[#64748B]">
              <Mail className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-[#0F172A]">Email-based reporting</h3>
                <span className="rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 text-[10px] font-semibold text-[#64748B]">
                  Planned where accepted
                </span>
              </div>
              <p className="mt-1 text-xs leading-relaxed text-[#64748B]">
                Structured email grievance dispatch is planned strictly for municipalities that officially accept verified
                citizen emails—never used without documented acceptance.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-3.5 rounded-2xl border border-[#E2E8F0] bg-white p-5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-[#64748B]">
              <Globe2 className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-[#0F172A]">Additional state &amp; city adapters</h3>
                <span className="rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 text-[10px] font-semibold text-[#64748B]">
                  Planned integration
                </span>
              </div>
              <p className="mt-1 text-xs leading-relaxed text-[#64748B]">
                New municipal portals and state grievance APIs plug into the adapter registry via configuration without
                modifying core AI vision or complaint workflows.
              </p>
            </div>
          </div>
        </div>

        {/* Live Authority Catalog States */}
        {loading && (
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-5 text-center text-xs font-medium text-[#64748B]">
            Loading live civic sectors and registered authorities...
          </div>
        )}

        {error && (
          <div role="alert" className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs font-medium text-amber-800">
            {error}
          </div>
        )}

        {sectors.length > 0 && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-[#0F172A]">Canonical AI Taxonomy Sectors</h3>
              <span className="text-xs text-[#64748B]">{sectors.length} active detection sectors</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {sectors.map((sec) => (
                <span
                  key={sec.id}
                  className="rounded-xl border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F172A]"
                >
                  {sec.label}
                </span>
              ))}
            </div>
          </div>
        )}

        {authorities.length > 0 && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-lg font-bold text-[#0F172A]">Integrated Government Authorities</h3>
                <p className="text-xs text-[#64748B]">
                  Live registry metadata showing integration type, regional scope, and official portal URLs.
                </p>
              </div>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              {authorities.map((auth) => (
                <div
                  key={auth.authority_id}
                  className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <h4 className="text-sm font-bold text-[#0F172A]">{auth.authority_name}</h4>
                      <IntegrationMethodBadge method={auth.submission_method} />
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-[#64748B]">{auth.description}</p>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-[#E2E8F0] pt-3 text-xs text-[#64748B]">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5 text-[#059669]" aria-hidden="true" />
                      {auth.states.join(", ")}
                    </span>
                    <a
                      href={auth.official_portal_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-semibold text-[#2563EB] hover:underline"
                    >
                      <Globe2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Portal
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
