# CivicX Mobile Application (`mobile/`)

Flutter Android/iOS client for **CivicX** (*"Don't fill a complaint. Just show the problem."*), connected directly to the shared FastAPI backend, MongoDB Atlas (`one_click_report`), Gemini Vision, Groq (`openai/gpt-oss-120b`), ChromaDB RAG, Cloudinary, and LangGraph Per-User Gmail Tracking pipeline.

---

## 1. Architecture & Directory Structure

```text
mobile/
  lib/
    core/          # AppConfig (emulator/LAN/prod URLs), AppTheme (M3), Dio ApiClient, SecureStorage, Validators
    models/        # Typed User, Complaint, AnalysisDraft, TrackingDetails, GmailStatus, Notification models
    services/      # Geolocator LocationService, Compressed ImageService, OAuthService (GoogleSignIn + AppLinks), FCM
    repositories/  # Auth, Complaint, Tracking, Gmail, Notification REST & NDJSON stream calls
    providers/     # Riverpod StateNotifiers for session, dashboard, camera/AI flow, history, Gmail & preferences
    routes/        # GoRouter navigation + deep link route (civicx://oauth/gmail)
    widgets/       # Brand logo, StatusBadge, DemoModeBanner, ComplaintCard, LoadingSkeleton, 5-tab BottomNavShell
    features/      # Splash, Onboarding (3 pages), Auth + Linking, Home, Camera + AI Stream, Review, Detail, Gmail, Profile
  android/         # AndroidManifest (camera, GPS, deep-link civicx://oauth), Gradle 8 + Kotlin build scripts
  ios/             # Info.plist (NSCameraUsageDescription, NSLocationWhenInUseUsageDescription, civicx URL scheme)
  assets/images/   # Official CivicX logos & demo preview assets
  test/            # Dart unit & widget tests
```

---

## 2. Backend Connectivity Configuration

**Never hardcode `localhost` for physical Android devices** and **never store API/OAuth secrets in Flutter**.

| Target Environment | `--dart-define` Flags |
|---|---|
| **Android Emulator** | `--dart-define=CIVICX_ENV=emulator --dart-define=CIVICX_API_BASE_URL=http://10.0.2.2:8000` |
| **Physical Android Device (LAN)** | `--dart-define=CIVICX_ENV=device --dart-define=CIVICX_API_BASE_URL=http://<YOUR_PC_LAN_IP>:8000` |
| **Production Release (HTTPS)** | `--dart-define=CIVICX_ENV=production --dart-define=CIVICX_API_BASE_URL=https://<YOUR_BACKEND_DOMAIN> --dart-define=CIVICX_ALLOW_DEMO_GALLERY=false` |

> When running FastAPI locally for a physical phone over Wi-Fi, launch uvicorn on `0.0.0.0:8000` (`uvicorn app.main:app --host 0.0.0.0 --port 8000`) and ensure Windows Firewall permits inbound TCP `8000`.

---

## 3. OAuth & Firebase Setup Requirements

### A. Google Sign-In (`POST /api/auth/google/id-token`)
1. The mobile app fetches `GOOGLE_CLIENT_ID` (Web Client ID used as `serverClientId`) dynamically from `GET /api/auth/google/url` — **zero Google secrets are stored in Flutter**.
2. In **Google Cloud Console -> APIs & Services -> Credentials**:
   - Create/register an **Android OAuth Client ID** with package name `com.civicx.app` and your debug/release signing **SHA-1** fingerprint (`keytool -list -v -keystore ...`).
   - Keep the existing Web OAuth Client ID (`GOOGLE_CLIENT_ID`) configured in backend `.env`.

### B. Separate Per-User Gmail OAuth (`civicx://oauth/gmail`)
1. Mobile opens `GET /api/auth/gmail/url?platform=mobile` in Chrome Custom Tabs / external browser.
2. Google redirects to backend callback `GMAIL_REDIRECT_URI` (`https://<backend>/api/auth/gmail/callback` or `http://localhost:8000/api/auth/gmail/callback`).
3. Backend validates PKCE + CSRF state, stores Fernet-encrypted tokens in `gmail_connections`, and redirects `302` to `civicx://oauth/gmail?gmail=connected`, handled automatically by Android `<intent-filter>` and iOS `CFBundleURLSchemes`.

### C. Firebase Cloud Messaging (Future Push Notifications)
1. Place `google-services.json` under `mobile/android/app/` and `GoogleService-Info.plist` under `mobile/ios/Runner/`.
2. Enable `com.google.gms.google-services` Gradle plugin in `android/app/build.gradle` and pass `--dart-define=CIVICX_FCM_ENABLED=true`.
3. Provide `FIREBASE_PROJECT_ID` / `FIREBASE_CREDENTIALS_JSON` on the backend; the mobile app automatically calls `POST /api/notifications/device-token`.

---

## 4. Build, Test & Release APK Instructions

```bash
cd mobile

# 1. Install Flutter dependencies
flutter pub get

# 2. Static analysis & automated Dart unit/widget tests
flutter analyze
flutter test

# 3. Run in debug mode (Android Emulator pointing to local backend)
flutter run --dart-define=CIVICX_ENV=emulator --dart-define=CIVICX_API_BASE_URL=http://10.0.2.2:8000 --dart-define=CIVICX_ALLOW_DEMO_GALLERY=true

# 4. Build Android APK (Release)
flutter build apk --release \
  --dart-define=CIVICX_ENV=production \
  --dart-define=CIVICX_API_BASE_URL=https://civicx-api.onrender.com \
  --dart-define=CIVICX_ALLOW_DEMO_GALLERY=false
```

### Release Signing & Google Play Store Preparation
1. Generate an upload keystore:
   ```bash
   keytool -genkey -v -keystore ~/civicx-upload-key.jks -keyalg RSA -keysize 2048 -validity 10000 -alias civicx
   ```
2. Create `mobile/android/key.properties` (excluded from Git via `.gitignore`):
   ```properties
   storePassword=<keystore_password>
   keyPassword=<key_password>
   keyAlias=civicx
   storeFile=<absolute_path_to_civicx-upload-key.jks>
   ```
3. Build Android App Bundle for Play Store (`flutter build appbundle --release ...`). Output AAB sits under `mobile/build/app/outputs/bundle/release/app-release.aab`.

---

## 5. Completed Mobile Features

- **Backend Mobile Support (`backend/`)**:
  - `POST /api/auth/google/id-token` (Android/iOS native Google Sign-In ID token verification + safe account linking to existing email accounts with password verification).
  - `GET /api/auth/google/url` exposes public `server_client_id` (`GOOGLE_CLIENT_ID`) without exposing secrets.
  - `GET /api/auth/gmail/url?platform=mobile` + `/api/auth/gmail/callback` deep-link redirect (`civicx://oauth/gmail?gmail=connected|denied|error`) with PKCE & CSRF state validation.
  - `GET/PUT /api/auth/preferences` (preferred language prep `en`, `hi`, `te`, `ta`, `kn`, `mr`, plus push/email/resolution/Gmail alert flags).
  - `POST/DELETE /api/notifications/device-token` (FCM push device token registry endpoints).
  - `POST /api/complaints/analyze` enforces `capture_source=live_camera` for mobile requests when `APP_MODE=production` while permitting demo gallery fallback in `APP_MODE=demo`.
- **Flutter Application (`mobile/lib/`)**:
  - **Splash & Onboarding**: Token validation auto-routing + 3-screen first-launch onboarding flow.
  - **Authentication**: Email/Password login, Remember Me, Registration (Full Name, 10-digit Indian mobile, Email, Password, explicit Terms consent), Forgot Password, Google Sign-In ID token flow, Google Account Linking screen, and clickable Terms/Privacy policy screen.
  - **Home Dashboard & 5-Tab Shell**: Personalized greeting, live device GPS indicator, Hero camera report CTA, live citizen complaint stats, unread notification badge, Gmail connection card, recent complaints/updates, and bottom navigation (`Home`, `My Complaints`, prominent center camera `Report`, `Notifications`, `Profile`).
  - **Live Camera Capture & AI Stream**: Live camera preview (`camera`), fresh Geolocator coordinates/accuracy check, image compression (`flutter_image_compress`), real-time 6-stage NDJSON AI analysis screen with Retry/Cancel, plus demo gallery toggle gated behind `--dart-define=CIVICX_ALLOW_DEMO_GALLERY`.
  - **Review, Submission & Gmail OAuth**: Editable issue category & responsible authority revalidation, address/description/landmark editing, map browser handoff, Demo Mode authority banner, duplicate-nearby warning, idempotent submission lock (`client_submission_id`), and dedicated per-user Gmail connection & deep-link OAuth management.
  - **Tracking, Resolution Verification & Profile**: Searchable/paginated complaint list, 6-stage lifecycle timeline kept separate from authority-reported physical completion %, authority reply feed, interactive citizen resolution verification (with optional camera evidence capture), notification center with "Check for Updates", profile edit, regional language preferences prep, and account deletion.

---

## 6. Pending Verification & External Configuration Requirements

1. **Local Flutter / Android SDK Missing on Current Build Host**:
   - The current Windows workstation does not have `flutter`, `dart`, `java`, or the Android SDK (`ANDROID_HOME`) installed.
   - Consequently, `flutter pub get`, `flutter analyze`, `flutter test`, and `flutter build apk --release` have **not** been executed locally yet (only static Python AST/import/XML checks ran against the 68 Dart files and 4 XML files). Run the commands in Section 4 on a machine with Flutter SDK + Android Studio installed before building the signed APK.
2. **Google Cloud Console OAuth Clients**:
   - Register an **Android OAuth Client ID** (`com.civicx.app` + debug/release SHA-1 fingerprint) alongside the existing `GOOGLE_CLIENT_ID` Web Client ID for `google_sign_in`.
   - Ensure Gmail OAuth client (`GMAIL_CLIENT_ID` / `GMAIL_CLIENT_SECRET`) includes your active backend `GMAIL_REDIRECT_URI` (localhost or deployed HTTPS) and test citizen test-user access while unverified in Google Cloud Console.
3. **Firebase Cloud Messaging (Optional Push Notifications)**:
   - Add `google-services.json` (`mobile/android/app/`) and `GoogleService-Info.plist` (`mobile/ios/Runner/`), configure `FIREBASE_PROJECT_ID` / `FIREBASE_CREDENTIALS_JSON` in backend `.env`, and build with `--dart-define=CIVICX_FCM_ENABLED=true`.
4. **Release Keystore & Physical Device Testing**:
   - Create `mobile/android/key.properties` pointing to your `.jks` keystore prior to Play Store release, and run live physical-device tests (camera capture, GPS, deep-link return to `civicx://oauth/gmail`, Gmail send & LangGraph thread sync) against your LAN or Render HTTPS backend.
