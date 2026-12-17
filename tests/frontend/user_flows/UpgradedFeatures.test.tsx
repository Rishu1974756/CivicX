import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ComplaintDetailPage } from "../../../frontend/src/pages/ComplaintDetailPage";
import { NotificationsPage } from "../../../frontend/src/pages/NotificationsPage";
import { ProfilePage } from "../../../frontend/src/pages/ProfilePage";
import { AIProcessing } from "../../../frontend/src/components/reporting/AIProcessing";
import { SubmissionConfirmation } from "../../../frontend/src/components/reporting/SubmissionConfirmation";
import { AuthProvider } from "../../../frontend/src/context/AuthContext";
import { apiClient, setStoredToken } from "../../../frontend/src/api/client";
import type { AnalyzeProgressEvent, ComplaintRecord, PreparedComplaintDraft, UserProfile } from "../../../frontend/src/types/api";

vi.mock("../../../frontend/src/api/client", async () => {
  const actual = await vi.importActual<typeof import("../../../frontend/src/api/client")>(
    "../../../frontend/src/api/client",
  );
  return {
    ...actual,
    apiClient: {
      ...actual.apiClient,
      listNotifications: vi.fn(),
      markNotificationRead: vi.fn(),
      markAllNotificationsRead: vi.fn(),
      checkTrackingUpdates: vi.fn(),
      getComplaintDetail: vi.fn(),
      getTrackingStatus: vi.fn(),
      submitResolutionFeedback: vi.fn(),
      simulateDemoReply: vi.fn(),
      getGmailStatus: vi.fn(),
      getGmailAuthUrl: vi.fn(),
      disconnectGmail: vi.fn(),
      getMe: vi.fn(),
    },
  };
});

describe("Upgraded CivicX Notifications, Demo Confirmation & Resolution Verification UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders NotificationsPage, runs Check for Updates, and marks notifications read", async () => {
    const user = userEvent.setup();
    vi.mocked(apiClient.listNotifications).mockResolvedValue({
      unread_count: 1,
      notifications: [
        {
          id: "n1",
          notification_id: "NOTIF-1",
          complaint_id: "OCR-2026-001",
          title: "Inspection Scheduled",
          message: "Field engineer assigned to inspect pothole.",
          category: "status_update",
          read: false,
          created_at: "2026-12-16T10:00:00Z",
        },
      ],
    });
    vi.mocked(apiClient.markNotificationRead).mockResolvedValue({ marked_read: true, id: "n1" });
    vi.mocked(apiClient.checkTrackingUpdates).mockResolvedValue({
      status: "completed",
      fetched_count: 1,
      relevant_count: 1,
      updates_applied: 1,
      queued_for_review: 0,
      duplicates_skipped: 0,
      errors: [],
      results: [],
    });

    render(
      <MemoryRouter>
        <NotificationsPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Inspection Scheduled")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mark read" }));
    expect(apiClient.markNotificationRead).toHaveBeenCalledWith("n1");

    await user.click(screen.getByRole("button", { name: /Check for Updates/i }));
    expect(apiClient.checkTrackingUpdates).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(/1 relevant email\(s\)/i)).toBeInTheDocument();
  });

  it("displays clear Demo Mode intended vs actual recipient in SubmissionConfirmation", () => {
    const draft: PreparedComplaintDraft = {
      analysis_id: "ANL-DEMO1",
      user_id: "u1",
      app_mode: "demo",
      image_hash: "abc",
      image_mime_type: "image/jpeg",
      sector: "roads",
      sector_label: "Roads",
      issue_type: "road_pothole_damage",
      issue_label: "Potholes or Road Surface Damage",
      severity: "HIGH",
      confidence: 0.91,
      visual_evidence: ["Deep cavity"],
      authority_id: "ap_cdma_puraseva",
      authority_name: "AP CDMA",
      integration_method: "official_portal_handoff",
      authority_portal_url: "https://cdma.ap.gov.in",
      authority_configured: false,
      category_id: "POT_1",
      category_name: "Road Pothole",
      eligible_authorities: [],
      demo_mode_info: {
        app_mode: "demo",
        is_demo_mode: true,
        intended_authority_name: "AP CDMA",
        intended_authority_email: "grievance@cdma.ap.gov.in",
        actual_demo_recipient: "judge-demo@example.com",
        demo_email_configured: true,
        notice: "DEMONSTRATION ONLY",
      },
      location: {
        latitude: 16.5062,
        longitude: 80.648,
        formatted_address: "MG Road, Vijayawada",
      },
      formal_description: "Deep pothole.",
      public_safety_impact: "Hazard",
      action_required: "Repair",
      suggested_landmark: "Near Circle",
      rag_sources: [],
      rag_status: "verified",
      status: "Prepared",
      created_at: "2026-12-16T10:00:00Z",
    };
    const citizen: UserProfile = {
      id: "u1",
      email: "c@example.com",
      full_name: "Citizen Demo",
      mobile_number: "9876543210",
    };

    render(
      <SubmissionConfirmation
        draft={draft}
        user={citizen}
        dirtyEdited={false}
        submitting={false}
        discarding={false}
        onConfirmSubmit={vi.fn()}
        onDiscard={vi.fn()}
      />,
    );

    expect(screen.getByText(/Demonstration Only Mode/i)).toBeInTheDocument();
    expect(screen.getByText("judge-demo@example.com")).toBeInTheDocument();
    expect(screen.getByText(/grievance@cdma.ap.gov.in/i)).toBeInTheDocument();
  });

  it("prompts 'Has the problem actually been fixed?' and preserves official status on citizen dispute", async () => {
    const user = userEvent.setup();
    const resolvedComp: ComplaintRecord = {
      internal_complaint_id: "OCR-2026-999",
      reference_number: "CIVICX-2026-999",
      user_id: "u1",
      app_mode: "demo",
      is_demo: true,
      authority_id: "swachhata_mohua",
      authority_name: "Swachhata MoHUA",
      sector: "garbage",
      category_id: "3",
      category_name: "Garbage Dump",
      submission_method: "official_email",
      submission_result: { success: true, message: "Demo delivered" },
      status: "Government Resolved",
      internal_status: "authority_reports_resolution",
      government_status: "Simulated Authority Resolution",
      image_hash: "h",
      image_evidence_status: "SAVED",
      latitude: 16.5062,
      longitude: 80.648,
      address: "Vijayawada",
      severity: "MEDIUM",
      confidence: 0.9,
      visual_evidence: ["Garbage"],
      formal_description: "Garbage dump.",
      public_safety_impact: "Odor",
      action_required: "Clean",
      rag_sources: [],
      created_at: "2026-12-16T10:00:00Z",
      updated_at: "2026-12-16T11:00:00Z",
    };

    vi.mocked(apiClient.getComplaintDetail).mockResolvedValue(resolvedComp);
    vi.mocked(apiClient.getTrackingStatus).mockResolvedValue({
      internal_complaint_id: "OCR-2026-999",
      reference_number: "CIVICX-2026-999",
      authority_id: "swachhata_mohua",
      authority_name: "Swachhata MoHUA",
      submission_method: "official_email",
      status: "Government Resolved",
      supports_status_retrieval: false,
      status_history: [],
      submissions: [],
      email_updates: [],
    });
    vi.mocked(apiClient.submitResolutionFeedback).mockResolvedValue({
      ...resolvedComp,
      internal_status: "citizen_disputed_resolution",
      resolution_feedback: { status: "still_unresolved", comments: "Still dirty" },
    });

    render(
      <MemoryRouter initialEntries={["/complaints/OCR-2026-999"]}>
        <Routes>
          <Route path="/complaints/:internalId" element={<ComplaintDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/The authority reports that this issue has been resolved\./i)).toBeInTheDocument();
    expect(screen.getByText(/Has the problem actually been fixed\?/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "No, problem still exists" }));
    await waitFor(() => {
      expect(apiClient.submitResolutionFeedback).toHaveBeenCalledWith(
        "OCR-2026-999",
        expect.objectContaining({ resolution_status: "still_unresolved" }),
      );
    });
  });

  it("renders all 6 live AIProcessing stages and partial findings immediately", () => {
    const progress: Record<string, AnalyzeProgressEvent> = {
      optimizing_photo: { stage: "optimizing_photo", status: "completed", ms: 42 },
      identifying_problem: {
        stage: "identifying_problem",
        status: "completed",
        ms: 1920,
        data: { issue_label: "Potholes or Road Surface Damage", severity: "HIGH" },
      },
      detecting_location: {
        stage: "detecting_location",
        status: "completed",
        ms: 480,
        data: { formatted_address: "MG Road, Vijayawada, Andhra Pradesh" },
      },
      finding_authority: {
        stage: "finding_authority",
        status: "completed",
        ms: 2,
        data: { authority_name: "AP CDMA / Puraseva" },
      },
      retrieving_rag: {
        stage: "retrieving_rag",
        status: "in_progress",
      },
    };

    render(<AIProcessing previewUrl={null} mode="analyzing" stageProgress={progress} />);

    expect(screen.getByText("Optimizing photograph")).toBeInTheDocument();
    expect(screen.getByText("Identifying civic problem")).toBeInTheDocument();
    expect(screen.getByText("Detecting location")).toBeInTheDocument();
    expect(screen.getByText("Finding responsible authority")).toBeInTheDocument();
    expect(screen.getByText("Retrieving government information")).toBeInTheDocument();
    expect(screen.getByText("Preparing complaint")).toBeInTheDocument();
    expect(screen.getByText(/Potholes or Road Surface Damage \(HIGH\)/i)).toBeInTheDocument();
    expect(screen.getByText(/MG Road, Vijayawada, Andhra Pradesh/i)).toBeInTheDocument();
    expect(screen.getByText(/AP CDMA \/ Puraseva/i)).toBeInTheDocument();
    expect(screen.getByText("1920 ms")).toBeInTheDocument();
  });

  it("displays Connect Gmail button on SubmissionConfirmation when disconnected and shows connected sender when connected", async () => {
    const user = userEvent.setup();
    const onConnect = vi.fn();
    const draft: PreparedComplaintDraft = {
      analysis_id: "ANL-GM1",
      user_id: "u1",
      app_mode: "demo",
      image_hash: "abc",
      image_mime_type: "image/jpeg",
      sector: "garbage",
      sector_label: "Garbage",
      issue_type: "garbage_dump",
      issue_label: "Garbage Dump",
      severity: "HIGH",
      confidence: 0.9,
      visual_evidence: ["Garbage"],
      authority_id: "swachhata_mohua",
      authority_name: "Swachhata MoHUA",
      integration_method: "official_email",
      authority_portal_url: "https://swachhata.mohua.gov.in",
      authority_configured: false,
      category_id: "3",
      category_name: "Garbage Dump",
      eligible_authorities: [],
      demo_mode_info: {
        app_mode: "demo",
        is_demo_mode: true,
        intended_authority_name: "Swachhata MoHUA",
        actual_demo_recipient: "rishu1974756@gmail.com",
        demo_email_configured: true,
        notice: "DEMONSTRATION ONLY",
      },
      location: { latitude: 16.5, longitude: 80.6, formatted_address: "Vijayawada" },
      formal_description: "Garbage pile",
      public_safety_impact: "Odor",
      action_required: "Clean",
      suggested_landmark: "Main Rd",
      rag_sources: [],
      rag_status: "verified",
      status: "Prepared",
      created_at: "2026-12-16T10:00:00Z",
    };

    const { rerender } = render(
      <SubmissionConfirmation
        draft={draft}
        user={{ id: "u1", email: "c@example.com", full_name: "Citizen", mobile_number: "9876543210" }}
        gmailStatus={{ connected: false, connection_status: "disconnected", oauth_configured: true }}
        onConnectGmail={onConnect}
        dirtyEdited={false}
        submitting={false}
        discarding={false}
        onConfirmSubmit={vi.fn()}
        onDiscard={vi.fn()}
      />,
    );

    expect(screen.getByText(/Not connected yet/i)).toBeInTheDocument();
    const connectBtn = screen.getByRole("button", { name: /Connect Gmail/i });
    await user.click(connectBtn);
    expect(onConnect).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Confirm & Submit/i })).toBeDisabled();

    rerender(
      <SubmissionConfirmation
        draft={draft}
        user={{ id: "u1", email: "c@example.com", full_name: "Citizen", mobile_number: "9876543210" }}
        gmailStatus={{
          connected: true,
          connection_status: "connected",
          gmail_email: "citizen.sender@gmail.com",
          has_send_scope: true,
          has_readonly_scope: true,
          oauth_configured: true,
          is_same_as_demo_authority: false,
        }}
        onConnectGmail={onConnect}
        dirtyEdited={false}
        submitting={false}
        discarding={false}
        onConfirmSubmit={vi.fn()}
        onDiscard={vi.fn()}
      />,
    );

    expect(screen.getByText("citizen.sender@gmail.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Confirm & Submit/i })).toBeEnabled();
  });

  it("renders Gmail connection management on ProfilePage and supports disconnect", async () => {
    const user = userEvent.setup();
    setStoredToken("test-jwt-token");
    vi.mocked(apiClient.getMe).mockResolvedValue({
      user: {
        id: "u1",
        email: "citizen@example.com",
        full_name: "Citizen One",
        mobile_number: "9876543210",
        auth_provider: "local",
        auth_providers: ["local"],
      },
      login_history: [],
    });
    vi.mocked(apiClient.getGmailStatus).mockResolvedValue({
      connected: true,
      connection_status: "connected",
      gmail_email: "citizen.sender@gmail.com",
      has_send_scope: true,
      has_readonly_scope: true,
      last_sync_at: "2026-12-17T06:00:00Z",
      oauth_configured: true,
    });
    vi.mocked(apiClient.disconnectGmail).mockResolvedValue({
      disconnected: true,
      revoked_at_google: true,
      message: "Gmail account disconnected and stored OAuth tokens permanently deleted.",
    });

    render(
      <MemoryRouter initialEntries={["/profile?gmail=connected"]}>
        <AuthProvider>
          <ProfilePage />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Gmail Submission & Auto-Tracking/i)).toBeInTheDocument();
    expect(await screen.findByText("citizen.sender@gmail.com")).toBeInTheDocument();
    expect(screen.getByText(/gmail\.send: Granted/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Disconnect Gmail/i }));
    await waitFor(() => expect(apiClient.disconnectGmail).toHaveBeenCalledTimes(1));
  });
});
