import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import {
  CallToAction,
  FAQSection,
  FeaturesGrid,
  HeroSection,
  HowItWorks,
  LandingFooter,
  LandingNavbar,
  PrivacySection,
  ProblemSection,
  SupportedServices,
  TechnologySection,
} from "../components/landing";
import type { AuthorityMetadataSummary, SectorSummary } from "../types/api";

/**
 * CivicX public homepage presenting interactive demonstration, workflow,
 * live supported services registry, architecture, privacy, FAQ, and citizen CTAs.
 */
export function HomePage() {
  const [authorities, setAuthorities] = useState<AuthorityMetadataSummary[]>([]);
  const [sectors, setSectors] = useState<SectorSummary[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setCatalogLoading(true);
    void Promise.allSettled([apiClient.listAuthorities(), apiClient.listSectors()]).then(([authRes, secRes]) => {
      if (!active) return;
      if (authRes.status === "fulfilled") setAuthorities(authRes.value.authorities);
      if (secRes.status === "fulfilled") setSectors(secRes.value.sectors);
      if (authRes.status === "rejected" && secRes.status === "rejected") {
        setCatalogError("Unable to load live authority catalog right now.");
      }
      setCatalogLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-[#0F172A]">
      <LandingNavbar />
      <main className="flex-1">
        <HeroSection />
        <ProblemSection />
        <HowItWorks />
        <SupportedServices
          authorities={authorities}
          sectors={sectors}
          loading={catalogLoading}
          error={catalogError}
        />
        <FeaturesGrid />
        <TechnologySection />
        <PrivacySection />
        <FAQSection />
        <CallToAction />
      </main>
      <LandingFooter />
    </div>
  );
}

export default HomePage;
