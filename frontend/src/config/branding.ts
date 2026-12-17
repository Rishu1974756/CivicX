import civicxIcon from "../assets/civicx-icon.png";
import civicxLogoCompact from "../assets/civicx-logo-compact.png";
import civicxLogo from "../assets/civicx-logo.png";

/**
 * Centralized application branding configuration and visual design tokens.
 * Update assets, palette, or copy here to propagate across the CivicX frontend.
 */
export const BRAND_THEME = {
  colors: {
    primaryBlue: "#2563EB",
    primaryBlueHover: "#1D4ED8",
    emeraldGreen: "#059669",
    deepNavy: "#0F172A",
    secondaryText: "#64748B",
    white: "#FFFFFF",
    softBackground: "#F8FAFC",
    border: "#E2E8F0",
  },
  fonts: {
    sans: '"Plus Jakarta Sans", "Inter", system-ui, sans-serif',
  },
} as const;

export const LANDING_NAV_ITEMS = [
  { id: "hero", label: "Home", href: "#hero" },
  { id: "how-it-works", label: "How It Works", href: "#how-it-works" },
  { id: "features", label: "Features", href: "#features" },
  { id: "supported-services", label: "Supported Services", href: "#supported-services" },
  { id: "faq", label: "FAQ", href: "#faq" },
] as const;

export const BRAND_CONFIG = {
  name: "CivicX",
  tagline: "Don't fill a complaint. Just show the problem.",
  subtitle: "Citizen Civic Grievance Platform",
  disclaimer: "CivicX is an independent civic-tech platform and is not an official government application.",
  description:
    "AI-powered civic complaint reporting platform for citizens. Snap a photo, lock GPS automatically, and submit with confidence.",
  logoSrc: civicxLogo,
  compactLogoSrc: civicxLogoCompact,
  iconSrc: civicxIcon,
  logoAlt: "CivicX",
  defaultDocumentTitle: "CivicX — Don't fill a complaint. Just show the problem.",
} as const;

export function formatPageTitle(pageTitle?: string): string {
  if (!pageTitle) return BRAND_CONFIG.defaultDocumentTitle;
  return `${pageTitle} | ${BRAND_CONFIG.name}`;
}
