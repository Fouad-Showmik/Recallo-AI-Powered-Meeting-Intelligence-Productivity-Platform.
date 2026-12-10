import {
  BrowserRouter,
  Navigate,
  Outlet,
  Route,
  Routes,
} from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./hooks/useAuth";

import AppLayout from "./components/layout/AppLayout";

import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import MeetingsPage from "./pages/MeetingsPage";
import AssistantPage from "./pages/AssistantPage";
import TranscriptsPage from "./pages/TranscriptsPage";

function FullScreenLoader() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <div className="flex flex-col items-center gap-4">
        <div className="h-9 w-9 animate-spin rounded-full border-4 border-indigo-600 border-t-transparent" />
        <p className="text-sm text-slate-500">
          Loading Recallo...
        </p>
      </div>
    </div>
  );
}

function ProtectedRoute() {
  const { user, loading } = useAuth();

  if (loading) {
    return <FullScreenLoader />;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

function ApplicationRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route index element={<DashboardPage />} />

          <Route
            path="analytics"
            element={
              <DashboardPage
                title="Analytics"
                subtitle="Explore your meeting statistics and productivity."
              />
            }
          />

          <Route
              path="assistant"
              element={<AssistantPage />}
          />

          <Route
            path="meetings"
            element={<MeetingsPage />}
          />
          <Route
            path="transcripts"
            element={<TranscriptsPage />}
          />

          <Route
            path="participants"
            element={
              <PlaceholderPage
                title="Participants"
                description="Manage your participant directory and meeting contacts."
                nextStep="Participant search, creation and directory management."
              />
            }
          />

          <Route
            path="transcripts"
            element={
              <PlaceholderPage
                title="Transcripts"
                description="Explore recorded meeting transcripts, summaries and extracted decisions."
                nextStep="Transcript browsing, summary details and processing status."
              />
            }
          />

          <Route
            path="action-items"
            element={
              <PlaceholderPage
                title="Action Items"
                description="Track outstanding tasks, owners and deadlines from your meetings."
                nextStep="Task listing, status updates and deadline management."
              />
            }
          />

          <Route
            path="meeting-memory"
            element={
              <PlaceholderPage
                title="Meeting Memory"
                description="Search previous meeting discussions and retrieve important context."
                nextStep="Semantic meeting-memory search interface."
              />
            }
          />

          <Route
            path="settings"
            element={
              <PlaceholderPage
                title="Settings"
                description="Manage your account, timezone and connected services."
                nextStep="Profile, Google Calendar connection and account settings."
              />
            }
          />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <ApplicationRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}