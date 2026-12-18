import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext";
import AuthSplitShell from "../components/AuthSplitShell";
import Alert from "../components/ui/Alert";
import Button from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Login() {
  const { login } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const onSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await login(email, password);
      navigate("/profile");
    } catch (err) {
      setError(err.message || "Connexion impossible.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitShell title={t.auth.loginTitle} subtitle={t.auth.loginSubtitle}>
      <form onSubmit={onSubmit} className="space-y-4">
        <Input
          label={t.auth.email}
          name="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Input
          label={t.auth.password}
          name="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error ? <Alert variant="error">{error}</Alert> : null}
        <Button type="submit" disabled={loading} className="w-full">
          {loading ? t.auth.submittingLogin : t.auth.submitLogin}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        {t.auth.noAccount}{" "}
        <Link to="/register" className="font-medium text-primary underline underline-offset-4">
          {t.auth.goRegister}
        </Link>
      </p>
    </AuthSplitShell>
  );
}
