import 'dart:io';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../core/config/app_config.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/date_formatter.dart';
import '../../providers/auth_provider.dart';
import '../../providers/report_flow_provider.dart';
import '../../services/location_service.dart';
import '../../widgets/error_banner.dart';

class CameraCaptureScreen extends ConsumerStatefulWidget {
  const CameraCaptureScreen({super.key});

  @override
  ConsumerState<CameraCaptureScreen> createState() => _CameraCaptureScreenState();
}

class _CameraCaptureScreenState extends ConsumerState<CameraCaptureScreen> {
  CameraController? _cameraController;
  bool _initializing = true;
  bool _capturing = false;
  bool _flashOn = false;
  bool _permissionDenied = false;
  String? _error;

  File? _capturedFile;
  CapturedGpsSnapshot? _capturedGps;
  String _captureSource = 'live_camera';

  @override
  void initState() {
    super.initState();
    _initCameraAndLocation();
  }

  Future<void> _initCameraAndLocation() async {
    setState(() {
      _initializing = true;
      _permissionDenied = false;
      _error = null;
    });

    final camPerm = await Permission.camera.request();
    if (!camPerm.isGranted) {
      setState(() {
        _initializing = false;
        _permissionDenied = true;
        _error = 'Camera permission is required to capture live civic problem photographs.';
      });
      return;
    }

    try {
      final cameras = await availableCameras();
      if (cameras.isEmpty) {
        setState(() {
          _initializing = false;
          _error = 'No device camera found.';
        });
        return;
      }
      final backCam = cameras.firstWhere(
        (c) => c.lensDirection == CameraLensDirection.back,
        orElse: () => cameras.first,
      );
      final ctrl = CameraController(backCam, ResolutionPreset.high, enableAudio: false);
      await ctrl.initialize();
      if (!mounted) {
        await ctrl.dispose();
        return;
      }
      setState(() {
        _cameraController = ctrl;
        _initializing = false;
      });
    } catch (e) {
      setState(() {
        _initializing = false;
        _error = 'Unable to open live camera: $e';
      });
    }
  }

  @override
  void dispose() {
    _cameraController?.dispose();
    super.dispose();
  }

  Future<void> _capturePhoto() async {
    final ctrl = _cameraController;
    if (ctrl == null || !ctrl.value.isInitialized || _capturing) return;

    setState(() {
      _capturing = true;
      _error = null;
    });
    try {
      // Acquire fresh high-accuracy GPS snapshot right alongside shutter capture
      final gpsFuture = ref.read(locationServiceProvider).captureFreshLocation();
      final xFile = await ctrl.takePicture();
      final gps = await gpsFuture;

      setState(() {
        _capturedFile = File(xFile.path);
        _capturedGps = gps;
        _captureSource = 'live_camera';
        _capturing = false;
      });
    } catch (e) {
      setState(() {
        _capturing = false;
        _error = e.toString();
      });
    }
  }

  Future<void> _pickDemoGalleryPhoto() async {
    if (!AppConfig.allowDemoGallery || AppConfig.isProduction) return;
    setState(() {
      _capturing = true;
      _error = null;
    });
    try {
      final picker = ImagePicker();
      final xFile = await picker.pickImage(source: ImageSource.gallery);
      if (xFile == null) {
        setState(() => _capturing = false);
        return;
      }
      final gps = await ref.read(locationServiceProvider).captureFreshLocation();
      setState(() {
        _capturedFile = File(xFile.path);
        _capturedGps = gps;
        _captureSource = 'gallery_demo';
        _capturing = false;
      });
    } catch (e) {
      setState(() {
        _capturing = false;
        _error = e.toString();
      });
    }
  }

  Future<void> _toggleFlash() async {
    final ctrl = _cameraController;
    if (ctrl == null || !ctrl.value.isInitialized) return;
    final next = !_flashOn;
    await ctrl.setFlashMode(next ? FlashMode.torch : FlashMode.off);
    setState(() => _flashOn = next);
  }

  Future<void> _proceedToAiAnalysis() async {
    if (_capturedFile == null || _capturedGps == null) return;
    try {
      await ref.read(reportFlowControllerProvider.notifier).setCapturedEvidence(
            rawPhoto: _capturedFile!,
            gps: _capturedGps!,
            captureSource: _captureSource,
          );
      if (mounted) context.push('/ai-analysis');
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final showDemoGallery = AppConfig.allowDemoGallery;

    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        foregroundColor: Colors.white,
        title: const Text(
          'Capture Civic Issue',
          style: TextStyle(color: Colors.white),
        ),
        actions: [
          if (_capturedFile == null && _cameraController != null)
            IconButton(
              onPressed: _toggleFlash,
              icon: Icon(_flashOn ? Icons.flash_on_rounded : Icons.flash_off_rounded),
              tooltip: 'Toggle Flash',
            ),
        ],
      ),
      body: SafeArea(
        child: _capturedFile != null
            ? _buildPreviewView()
            : _buildLiveCameraView(showDemoGallery),
      ),
    );
  }

  Widget _buildLiveCameraView(bool showDemoGallery) {
    if (_initializing) {
      return const Center(
        child: CircularProgressIndicator(color: Colors.white),
      );
    }
    if (_permissionDenied || _error != null && _cameraController == null) {
      return Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            ErrorBanner(message: _error ?? 'Camera unavailable.', onRetry: _initCameraAndLocation),
            const SizedBox(height: 16),
            ElevatedButton.icon(
              onPressed: openAppSettings,
              icon: const Icon(Icons.settings_outlined),
              label: const Text('Open App Settings'),
            ),
          ],
        ),
      );
    }

    return Column(
      children: [
        if (_error != null)
          Padding(
            padding: const EdgeInsets.all(12),
            child: ErrorBanner(message: _error!),
          ),
        Expanded(
          child: Stack(
            fit: StackFit.expand,
            children: [
              if (_cameraController != null) CameraPreview(_cameraController!),
              Positioned(
                top: 12,
                left: 16,
                right: 16,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.65),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Text(
                    'Center the civic problem cleanly. Fresh device GPS coordinates are recorded at capture.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Colors.white, fontSize: 12),
                  ),
                ),
              ),
            ],
          ),
        ),
        Container(
          color: Colors.black,
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: [
              if (showDemoGallery)
                TextButton.icon(
                  onPressed: _capturing ? null : _pickDemoGalleryPhoto,
                  icon: const Icon(Icons.photo_library_outlined, color: Colors.white70),
                  label: const Text('Demo Gallery', style: TextStyle(color: Colors.white70, fontSize: 12)),
                )
              else
                const SizedBox(width: 84),
              GestureDetector(
                onTap: _capturing ? null : _capturePhoto,
                child: Container(
                  width: 74,
                  height: 74,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    border: Border.all(color: Colors.white, width: 4),
                    color: _capturing ? Colors.white38 : AppTheme.primaryBlue,
                  ),
                  child: _capturing
                      ? const Padding(
                          padding: EdgeInsets.all(20),
                          child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2.5),
                        )
                      : const Icon(Icons.camera_alt_rounded, color: Colors.white, size: 32),
                ),
              ),
              const SizedBox(width: 84),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildPreviewView() {
    final gps = _capturedGps;
    return Container(
      color: AppTheme.backgroundSlate,
      child: Column(
        children: [
          Expanded(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(20),
                child: Image.file(_capturedFile!, fit: BoxFit.contain, width: double.infinity),
              ),
            ),
          ),
          Container(
            padding: const EdgeInsets.all(18),
            decoration: const BoxDecoration(
              color: AppTheme.surfaceWhite,
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_error != null) ...[
                  ErrorBanner(message: _error!),
                  const SizedBox(height: 10),
                ],
                if (gps != null) ...[
                  Row(
                    children: [
                      Icon(
                        Icons.location_on_rounded,
                        color: gps.isAccuracyPoor ? AppTheme.accentAmber : AppTheme.secondaryGreen,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'GPS: ${gps.latitude.toStringAsFixed(6)}, ${gps.longitude.toStringAsFixed(6)} (±${gps.accuracyMeters.round()}m)\n'
                          'Captured: ${DateFormatter.formatReadable(gps.capturedAtUtc.toIso8601String())}',
                          style: const TextStyle(fontSize: 12.5, color: AppTheme.inkPrimary),
                        ),
                      ),
                    ],
                  ),
                  if (gps.isAccuracyPoor)
                    const Padding(
                      padding: EdgeInsets.only(top: 6),
                      child: Text(
                        'GPS accuracy is >80m. You may step outdoors briefly or adjust address/location on the review screen.',
                        style: TextStyle(fontSize: 11.5, color: AppTheme.accentAmber),
                      ),
                    ),
                ],
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => setState(() {
                          _capturedFile = null;
                          _capturedGps = null;
                        }),
                        icon: const Icon(Icons.replay_rounded),
                        label: const Text('Retake'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      flex: 2,
                      child: ElevatedButton.icon(
                        onPressed: _proceedToAiAnalysis,
                        icon: const Icon(Icons.auto_awesome_rounded),
                        label: const Text('Analyze Issue'),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
