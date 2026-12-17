export interface PasswordStrength {
  score: 0 | 1 | 2 | 3 | 4;
  label: "Too short" | "Weak" | "Fair" | "Good" | "Strong";
  barColor: string;
  textColor: string;
  hint: string;
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(email: string): boolean {
  const cleaned = email.trim();
  return cleaned.length > 0 && cleaned.length <= 254 && EMAIL_PATTERN.test(cleaned);
}

export function normalizeIndianMobile(value: string): string | null {
  let digits = value.replace(/\D/g, "");
  if (digits.length === 12 && digits.startsWith("91")) {
    digits = digits.slice(2);
  } else if (digits.length === 11 && digits.startsWith("0")) {
    digits = digits.slice(1);
  }
  if (digits.length !== 10 || !["6", "7", "8", "9"].includes(digits[0])) {
    return null;
  }
  return digits;
}

export function utf8ByteLength(value: string): number {
  return new TextEncoder().encode(value).length;
}

export function evaluatePasswordStrength(password: string): PasswordStrength {
  if (!password) {
    return {
      score: 0,
      label: "Too short",
      barColor: "bg-slate-200",
      textColor: "text-slate-500",
      hint: "Use at least 8 characters with letters, numbers, or symbols.",
    };
  }
  if (password.length < 8) {
    return {
      score: 1,
      label: "Too short",
      barColor: "bg-rose-500",
      textColor: "text-rose-600",
      hint: `${8 - password.length} more character${8 - password.length === 1 ? "" : "s"} required.`,
    };
  }
  if (utf8ByteLength(password) > 72) {
    return {
      score: 1,
      label: "Weak",
      barColor: "bg-rose-500",
      textColor: "text-rose-600",
      hint: "Password exceeds maximum 72 bytes.",
    };
  }

  let points = 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) points += 1;
  if (/\d/.test(password)) points += 1;
  if (/[^A-Za-z0-9]/.test(password) || password.length >= 12) points += 1;

  if (points <= 1) {
    return {
      score: 1,
      label: "Weak",
      barColor: "bg-amber-500",
      textColor: "text-amber-700",
      hint: "Add uppercase letters, numbers, or symbols to strengthen.",
    };
  }
  if (points === 2) {
    return {
      score: 2,
      label: "Fair",
      barColor: "bg-yellow-500",
      textColor: "text-yellow-700",
      hint: "Good start — adding numbers or symbols makes it stronger.",
    };
  }
  if (points === 3) {
    return {
      score: 3,
      label: "Good",
      barColor: "bg-sky-500",
      textColor: "text-sky-700",
      hint: "Strong mix of characters.",
    };
  }
  return {
    score: 4,
    label: "Strong",
    barColor: "bg-emerald-500",
    textColor: "text-emerald-700",
    hint: "Excellent password strength.",
  };
}
