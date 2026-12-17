import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../config/app_config.dart';
import '../storage/secure_storage_service.dart';
import '../utils/app_logger.dart';
import 'api_exception.dart';

/// Shared Dio API client with JWT authentication, error mapping, and NDJSON streaming support.
class ApiClient {
  final Dio _dio;
  final SecureStorageService _storage;
  final void Function()? _onUnauthorized;

  ApiClient({
    required SecureStorageService storage,
    String? baseUrl,
    void Function()? onUnauthorized,
    Dio? dio,
  })  : _storage = storage,
        _onUnauthorized = onUnauthorized,
        _dio = dio ??
            Dio(
              BaseOptions(
                baseUrl: AppConfig.resolveBaseUrl(overrideBaseUrl: baseUrl),
                connectTimeout: const Duration(seconds: 20),
                receiveTimeout: const Duration(seconds: 45),
                sendTimeout: const Duration(seconds: 45),
                headers: const {'Accept': 'application/json'},
              ),
            ) {
    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          final token = await _storage.getToken();
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          handler.next(options);
        },
        onError: (err, handler) {
          AppLogger.warn('ApiClient', '${err.requestOptions.path}: ${err.type.name}');
          if (err.response?.statusCode == 401) {
            _onUnauthorized?.call();
          }
          handler.next(err);
        },
      ),
    );
  }

  String get baseUrl => _dio.options.baseUrl;

  Future<Map<String, dynamic>> getJson(
    String path, {
    Map<String, dynamic>? queryParameters,
  }) async {
    try {
      final res = await _dio.get<dynamic>(path, queryParameters: queryParameters);
      return _ensureMap(res.data);
    } on DioException catch (e) {
      throw _mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> postJson(
    String path, {
    Object? data,
    Map<String, dynamic>? queryParameters,
  }) async {
    try {
      final res = await _dio.post<dynamic>(path, data: data, queryParameters: queryParameters);
      return _ensureMap(res.data);
    } on DioException catch (e) {
      throw _mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> putJson(
    String path, {
    Object? data,
  }) async {
    try {
      final res = await _dio.put<dynamic>(path, data: data);
      return _ensureMap(res.data);
    } on DioException catch (e) {
      throw _mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> deleteJson(
    String path, {
    Map<String, dynamic>? queryParameters,
  }) async {
    try {
      final res = await _dio.delete<dynamic>(path, queryParameters: queryParameters);
      return _ensureMap(res.data);
    } on DioException catch (e) {
      throw _mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> postMultipart(
    String path, {
    required FormData formData,
  }) async {
    try {
      final res = await _dio.post<dynamic>(
        path,
        data: formData,
        options: Options(contentType: 'multipart/form-data'),
      );
      return _ensureMap(res.data);
    } on DioException catch (e) {
      throw _mapDioError(e);
    }
  }

  /// Streams real-time NDJSON progress stages from `/api/complaints/analyze`.
  Stream<Map<String, dynamic>> streamNdjsonMultipart(
    String path, {
    required FormData formData,
    CancelToken? cancelToken,
  }) async* {
    try {
      final response = await _dio.post<ResponseBody>(
        path,
        data: formData,
        cancelToken: cancelToken,
        options: Options(
          responseType: ResponseType.stream,
          headers: const {'Accept': 'application/x-ndjson'},
          receiveTimeout: const Duration(seconds: 90),
        ),
      );
      final body = response.data;
      if (body == null) {
        throw const ApiException(message: 'Empty analysis stream from server.');
      }
      var buffer = '';
      await for (final Uint8List chunk in body.stream) {
        buffer += utf8.decode(chunk, allowMalformed: true);
        while (true) {
          final idx = buffer.indexOf('\n');
          if (idx < 0) break;
          final line = buffer.substring(0, idx).trim();
          buffer = buffer.substring(idx + 1);
          if (line.isEmpty) continue;
          final decoded = jsonDecode(line);
          if (decoded is Map<String, dynamic>) {
            yield decoded;
          }
        }
      }
      final tail = buffer.trim();
      if (tail.isNotEmpty) {
        final decoded = jsonDecode(tail);
        if (decoded is Map<String, dynamic>) {
          yield decoded;
        }
      }
    } on DioException catch (e) {
      throw _mapDioError(e);
    }
  }

  Map<String, dynamic> _ensureMap(dynamic data) {
    if (data is Map<String, dynamic>) return data;
    if (data is String && data.trim().isNotEmpty) {
      final decoded = jsonDecode(data);
      if (decoded is Map<String, dynamic>) return decoded;
    }
    return {};
  }

  ApiException _mapDioError(DioException e) {
    if (e.type == DioExceptionType.cancel) {
      return const ApiException(message: 'Request cancelled.', statusCode: 499, errorCode: 'CANCELLED');
    }
    if (e.type == DioExceptionType.connectionTimeout ||
        e.type == DioExceptionType.receiveTimeout ||
        e.type == DioExceptionType.sendTimeout) {
      return const ApiException(
        message: 'Server timed out while processing your request. Please try again.',
        statusCode: 504,
        errorCode: 'TIMEOUT',
      );
    }
    if (e.type == DioExceptionType.connectionError) {
      return ApiException(
        message: 'Cannot reach CivicX backend at $baseUrl. Check your internet connection or server URL.',
        statusCode: 503,
        errorCode: 'NETWORK_ERROR',
      );
    }
    final status = e.response?.statusCode ?? 500;
    final raw = e.response?.data;
    if (raw is Map<String, dynamic>) {
      final msg = (raw['message'] ?? raw['detail'] ?? 'Request failed ($status)').toString();
      final errCode = (raw['error'] ?? 'HTTP_ERROR').toString();
      final details = raw['details'] is Map<String, dynamic>
          ? raw['details'] as Map<String, dynamic>
          : const <String, dynamic>{};
      return ApiException(message: msg, statusCode: status, errorCode: errCode, details: details);
    }
    return ApiException(
      message: e.message ?? 'Unexpected server error ($status).',
      statusCode: status,
      errorCode: 'HTTP_ERROR',
    );
  }
}
