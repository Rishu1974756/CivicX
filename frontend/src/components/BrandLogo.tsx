import { BRAND_CONFIG } from "../config/branding";

export type BrandLogoSize = "mobile" | "nav" | "auth" | "lg";
export type BrandLogoSurface = "light" | "dark";
export type BrandLogoVariant = "logo" | "icon";

interface BrandLogoProps {
  size?: BrandLogoSize;
  surface?: BrandLogoSurface;
  variant?: BrandLogoVariant;
  showTagline?: boolean;
  className?: string;
  taglineClassName?: string;
}

const SIZE_CLASSES: Record<BrandLogoSize, string> = {
  mobile: "h-8", // 32px (mobile nav 28-32px target)
  nav: "h-8 sm:h-9", // 32-36px (desktop nav 32-40px target)
  auth: "h-11 sm:h-12", // 44-48px (auth pages 40-56px target)
  lg: "h-16",
};

/**
 * Reusable official CivicX brand mark.
 * Preserves aspect ratio and avoids duplicating the "CivicX" text wordmark next to the graphic.
 */
export function BrandLogo({
  size = "nav",
  surface = "light",
  variant = "logo",
  showTagline = false,
  className = "",
  taglineClassName = "mt-1.5 text-[11px] font-medium text-slate-500",
}: BrandLogoProps) {
  const src =
    variant === "icon"
      ? BRAND_CONFIG.iconSrc
      : size === "mobile" || size === "nav"
        ? BRAND_CONFIG.compactLogoSrc
        : BRAND_CONFIG.logoSrc;

  const imgElement = (
    <img
      src={src}
      alt={BRAND_CONFIG.logoAlt}
      decoding="async"
      className={`${SIZE_CLASSES[size]} w-auto object-contain select-none ${
        variant === "icon" ? "rounded-xl" : ""
      } ${className}`}
    />
  );

  const wrappedLogo =
    surface === "dark" ? (
      <span className="inline-flex items-center justify-center rounded-xl bg-white/95 px-2.5 py-1 shadow-sm ring-1 ring-white/80">
        {imgElement}
      </span>
    ) : (
      imgElement
    );

  if (!showTagline) {
    return wrappedLogo;
  }

  return (
    <div className="inline-flex flex-col items-center text-center">
      {wrappedLogo}
      <p className={taglineClassName}>{BRAND_CONFIG.tagline}</p>
    </div>
  );
}
