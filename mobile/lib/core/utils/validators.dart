/// Client-side input validators aligned with CivicX FastAPI Pydantic rules.
class Validators {
  Validators._();

  static final RegExp _emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  static String? email(String? value) {
    final cleaned = (value ?? '').trim();
    if (cleaned.isEmpty) return 'Email address is required.';
    if (!_emailRegex.hasMatch(cleaned) || cleaned.length > 254) {
      return 'Enter a valid email address.';
    }
    return null;
  }

  static String? fullName(String? value) {
    final cleaned = (value ?? '').trim();
    if (cleaned.length < 2) return 'Full name must be at least 2 characters.';
    if (cleaned.length > 100) return 'Full name must be 100 characters or fewer.';
    return null;
  }

  static String? indianMobile(String? value) {
    var digits = (value ?? '').replaceAll(RegExp(r'\D'), '');
    if (digits.length == 12 && digits.startsWith('91')) {
      digits = digits.substring(2);
    } else if (digits.length == 11 && digits.startsWith('0')) {
      digits = digits.substring(1);
    }
    if (!RegExp(r'^[6-9]\d{9}$').hasMatch(digits)) {
      return 'Enter a valid 10-digit Indian mobile number.';
    }
    return null;
  }

  static String? password(String? value) {
    final raw = value ?? '';
    if (raw.length < 8) return 'Password must be at least 8 characters.';
    if (raw.length > 72) return 'Password cannot exceed 72 characters.';
    return null;
  }

  static String? nonEmpty(String? value, String label) {
    if ((value ?? '').trim().isEmpty) return '$label is required.';
    return null;
  }
}
