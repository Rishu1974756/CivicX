import 'package:intl/intl.dart';

class DateFormatter {
  DateFormatter._();

  static String formatReadable(String? iso) {
    if (iso == null || iso.trim().isEmpty) return 'N/A';
    final parsed = DateTime.tryParse(iso)?.toLocal();
    if (parsed == null) return iso;
    return DateFormat('dd MMM yyyy, hh:mm a').format(parsed);
  }

  static String formatShortDate(String? iso) {
    if (iso == null || iso.trim().isEmpty) return 'N/A';
    final parsed = DateTime.tryParse(iso)?.toLocal();
    if (parsed == null) return iso;
    return DateFormat('dd MMM yyyy').format(parsed);
  }
}
