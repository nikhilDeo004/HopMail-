import { Navigate, Route, Routes } from "react-router-dom";

import AppShell from "@/components/layout/AppShell";
import PageTitle from "@/components/layout/PageTitle";
import ProtectedRoute from "@/routes/ProtectedRoute";

import AdminAnalytics from "@/pages/admin/Analytics";
import AdminClients from "@/pages/admin/Clients";
import AdminDashboard from "@/pages/admin/Dashboard";
import AdminErrorLogs from "@/pages/admin/ErrorLogs";
import AdminMessages from "@/pages/admin/Messages";
import AdminRequests from "@/pages/admin/Requests";
import AdminSettings from "@/pages/admin/Settings";
import NotificationEmails from "@/pages/admin/NotificationEmails";

import AccessStatus from "@/pages/client/AccessStatus";
import Analytics from "@/pages/client/Analytics";
import ClassificationProfile from "@/pages/client/ClassificationProfile";
import Dashboard from "@/pages/client/Dashboard";
import Mails from "@/pages/client/Mails";
import Settings from "@/pages/client/Settings";
import SetupForm from "@/pages/client/SetupForm";
import Team from "@/pages/client/Team";
import Tutorial from "@/pages/client/Tutorial";

import Notifications from "@/pages/Notifications";
import AcceptInvite from "@/pages/public/AcceptInvite";
import Landing from "@/pages/public/Landing";
import NotFound from "@/pages/public/NotFound";
import { ForgotPassword, ResetPassword } from "@/pages/public/PasswordPages";
import SignIn from "@/pages/public/SignIn";
import SignUp from "@/pages/public/SignUp";
import VerifyOtp from "@/pages/public/VerifyOtp";
import Watch from "@/pages/public/Watch";
import WhyHopMail from "@/pages/public/WhyHopMail";
import Privacy from "@/pages/public/Privacy";
import Terms from "@/pages/public/Terms";


export default function App() {
  return (
    <>
      <PageTitle />
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/signin" element={<SignIn />} />
        <Route path="/signup" element={<SignUp />} />
        <Route path="/verify-otp" element={<VerifyOtp />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/accept-invite" element={<AcceptInvite />} />
        <Route path="/watch/:videoId" element={<Watch />} />
        <Route path="/why-hopmail" element={<WhyHopMail />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/terms" element={<Terms />} />

        <Route element={<ProtectedRoute roles={["ClientHead"]} />}>
          <Route path="/client/tutorial" element={<Tutorial />} />
          <Route path="/client/setup" element={<SetupForm />} />
        </Route>

        <Route element={<ProtectedRoute roles={["ClientHead", "DeptHead"]} />}>
          <Route path="/status" element={<AccessStatus />} />
        </Route>

        <Route element={<ProtectedRoute roles={["ClientHead", "DeptHead", "Admin"]} />}>
          <Route element={<AppShell />}>
            <Route path="/notifications" element={<Notifications />} />
          </Route>
        </Route>

        <Route element={<ProtectedRoute roles={["ClientHead"]} needActive />}>
          <Route element={<AppShell />}>
            <Route path="/client" element={<Dashboard />} />
            <Route path="/client/mails" element={<Mails />} />
            <Route path="/client/analytics" element={<Analytics />} />
            <Route path="/client/profile" element={<ClassificationProfile />} />
            <Route path="/client/team" element={<Team />} />
            <Route path="/client/settings" element={<Settings />} />
          </Route>
        </Route>

        <Route element={<ProtectedRoute roles={["DeptHead"]} needActive />}>
          <Route element={<AppShell />}>
            <Route path="/department" element={<Dashboard />} />
            <Route path="/department/mails" element={<Mails />} />
            <Route path="/department/analytics" element={<Analytics />} />
            <Route path="/department/settings" element={<Settings />} />
          </Route>
        </Route>

        <Route element={<ProtectedRoute roles={["Admin"]} />}>
          <Route element={<AppShell />}>
            <Route path="/admin" element={<AdminDashboard />} />
            <Route path="/admin/requests" element={<AdminRequests />} />
            <Route path="/admin/clients" element={<AdminClients />} />
            <Route path="/admin/analytics" element={<AdminAnalytics />} />
            <Route path="/admin/error-logs" element={<AdminErrorLogs />} />
            <Route path="/admin/messages" element={<AdminMessages />} />
            <Route path="/admin/settings" element={<AdminSettings />} />
            <Route
              path="/admin/notification-emails"
              element={<NotificationEmails />}
            />
          </Route>
        </Route>

        <Route path="/home" element={<Navigate to="/" replace />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
