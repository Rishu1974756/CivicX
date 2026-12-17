import 'package:geolocator/geolocator.dart';
import '../core/constants/app_constants.dart';

class CapturedGpsSnapshot {
  final double latitude;
  final double longitude;
  final double accuracyMeters;
  final DateTime capturedAtUtc;
  final String locationSource;

  const CapturedGpsSnapshot({
    required this.latitude,
    required this.longitude,
    required this.accuracyMeters,
    required this.capturedAtUtc,
    this.locationSource = 'device_gps',
  });

  bool get isAccuracyPoor => accuracyMeters > AppConstants.acceptableGpsAccuracyMeters;
}

/// Acquires fresh high-accuracy device GPS coordinates via Geolocator.
/// Never falls back silently to IP-based geolocation.
class LocationService {
  Future<CapturedGpsSnapshot> captureFreshLocation() async {
    final serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      throw const LocationServiceDisabledException();
    }

    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.denied) {
      throw const PermissionDeniedException('Location permission was denied. Enable location to pinpoint the civic issue.');
    }
    if (permission == LocationPermission.deniedForever) {
      throw const PermissionDeniedException(
        'Location permission is permanently denied. Please enable it in Android Settings -> Apps -> CivicX -> Permissions.',
      );
    }

    final pos = await Geolocator.getCurrentPosition(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        timeLimit: Duration(seconds: 15),
      ),
    );

    return CapturedGpsSnapshot(
      latitude: pos.latitude,
      longitude: pos.longitude,
      accuracyMeters: pos.accuracy,
      capturedAtUtc: DateTime.now().toUtc(),
      locationSource: 'device_gps',
    );
  }

  Future<CapturedGpsSnapshot?> tryGetLastKnownLocation() async {
    try {
      final perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) {
        return null;
      }
      final pos = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.medium,
          timeLimit: Duration(seconds: 8),
        ),
      );
      return CapturedGpsSnapshot(
        latitude: pos.latitude,
        longitude: pos.longitude,
        accuracyMeters: pos.accuracy,
        capturedAtUtc: DateTime.now().toUtc(),
      );
    } catch (_) {
      return null;
    }
  }
}
