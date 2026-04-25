import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ProblemsList from "./pages/ProblemsList";
import ProblemDetail from "./pages/ProblemDetail";
import Dashboard from "./pages/Dashboard";

export default function App() {
  const auth = useAuth();

  if (auth.status === "loading") {
    return <div className="center">Loading…</div>;
  }

  const authed = auth.status === "authed";

  return (
    <Routes>
      <Route
        path="/login"
        element={authed ? <Navigate to="/dashboard" replace /> : <Login />}
      />
      <Route
        path="/register"
        element={authed ? <Navigate to="/dashboard" replace /> : <Register />}
      />
      <Route
        path="/dashboard"
        element={authed ? <Dashboard /> : <Navigate to="/login" replace />}
      />
      <Route
        path="/problems"
        element={authed ? <ProblemsList /> : <Navigate to="/login" replace />}
      />
      <Route
        path="/problems/:slug"
        element={authed ? <ProblemDetail /> : <Navigate to="/login" replace />}
      />
      <Route path="/" element={<Navigate to={authed ? "/dashboard" : "/login"} replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
