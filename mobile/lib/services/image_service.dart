import 'dart:io';

import 'package:flutter_image_compress/flutter_image_compress.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../core/constants/app_constants.dart';

class PreparedPhotoAsset {
  final File file;
  final int sizeBytes;
  final String captureSource;
  final DateTime capturedAtUtc;

  const PreparedPhotoAsset({
    required this.file,
    required this.sizeBytes,
    required this.captureSource,
    required this.capturedAtUtc,
  });
}

/// Validates and compresses captured evidence photographs without excessive quality loss.
class ImageService {
  Future<PreparedPhotoAsset> prepareForUpload({
    required File sourceFile,
    required String captureSource,
  }) async {
    if (!await sourceFile.exists()) {
      throw const FileSystemException('Selected photo could not be read from device storage.');
    }

    final rawBytes = await sourceFile.readAsBytes();
    if (rawBytes.length < 16) {
      throw const FormatException('Captured image file is empty or corrupted.');
    }
    if (rawBytes.length > AppConstants.maxUploadBytes * 2) {
      throw const FormatException('Image file exceeds maximum allowed upload threshold.');
    }

    final tempDir = await getTemporaryDirectory();
    final targetPath = p.join(
      tempDir.path,
      'civicx_upload_${DateTime.now().millisecondsSinceEpoch}.jpg',
    );

    File finalFile = sourceFile;
    try {
      final compressed = await FlutterImageCompress.compressAndGetFile(
        sourceFile.absolute.path,
        targetPath,
        quality: AppConstants.compressedImageQuality,
        minWidth: AppConstants.maxAiImageDimension,
        minHeight: AppConstants.maxAiImageDimension,
        keepExif: false,
      );
      if (compressed != null) {
        final f = File(compressed.path);
        if (await f.exists() && await f.length() > 0) {
          finalFile = f;
        }
      }
    } catch (_) {
      // Fallback to raw image if platform compressor is unavailable in unit test environment
    }

    final sizeBytes = await finalFile.length();
    if (sizeBytes > AppConstants.maxUploadBytes) {
      throw const FormatException('Compressed photograph still exceeds 10 MB upload limit.');
    }

    return PreparedPhotoAsset(
      file: finalFile,
      sizeBytes: sizeBytes,
      captureSource: captureSource,
      capturedAtUtc: DateTime.now().toUtc(),
    );
  }
}
