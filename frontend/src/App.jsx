import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./AuthContext";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import { I18nProvider } from "./i18n/I18nContext";
import Admin from "./pages/Admin";
import Asnaf from "./pages/Asnaf";
import Assistant from "./pages/Assistant";
import Banking from "./pages/Banking";
import Dashboard from "./pages/Dashboard";
import Documents from "./pages/Documents";
import Finances from "./pages/Finances";
import Home from "./pages/Home";
import Institution from "./pages/Institution";
import Login from "./pages/Login";
import Notifications from "./pages/Notifications";
import OAuthConsent from "./pages/OAuthConsent";
import PrivacyPolicy from "./pages/PrivacyPolicy";
import Profile from "./pages/Profile";
import Register from "./pages/Register";
import Sitemap from "./pages/Sitemap";
import TermsOfService from "./pages/TermsOfService";
import ZakatResult from "./pages/ZakatResult";

export default function App() {
  return (
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<Home />} />
              <Route path="login" element={<Login />} />
              <Route path="register" element={<Register />} />
              <Route path="privacy" element={<PrivacyPolicy />} />
              <Route path="terms" element={<TermsOfService />} />
              <Route path="sitemap" element={<Sitemap />} />
              <Route
                path="oauth/consent"
                element={
                  <ProtectedRoute>
                    <OAuthConsent />
                  </ProtectedRoute>
                }
              />
              <Route
                path="profile"
                element={
                  <ProtectedRoute>
                    <Profile />
                  </ProtectedRoute>
                }
              />
              <Route
                path="dashboard"
                element={
                  <ProtectedRoute>
                    <Dashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="finances"
                element={
                  <ProtectedRoute>
                    <Finances />
                  </ProtectedRoute>
                }
              />
              <Route
                path="banking"
                element={
                  <ProtectedRoute>
                    <Banking />
                  </ProtectedRoute>
                }
              />
              <Route
                path="documents"
                element={
                  <ProtectedRoute>
                    <Documents />
                  </ProtectedRoute>
                }
              />
              <Route
                path="zakat"
                element={
                  <ProtectedRoute>
                    <ZakatResult />
                  </ProtectedRoute>
                }
              />
              <Route
                path="asnaf"
                element={
                  <ProtectedRoute>
                    <Asnaf />
                  </ProtectedRoute>
                }
              />
              <Route
                path="assistant"
                element={
                  <ProtectedRoute>
                    <Assistant />
                  </ProtectedRoute>
                }
              />
              <Route
                path="notifications"
                element={
                  <ProtectedRoute>
                    <Notifications />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin"
                element={
                  <ProtectedRoute>
                    <Admin />
                  </ProtectedRoute>
                }
              />
              <Route
                path="institution"
                element={
                  <ProtectedRoute>
                    <Institution />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  );
}
