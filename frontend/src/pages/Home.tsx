import { useAuth } from "../auth";

// Stub landing page so the login/register flow has somewhere to land.
// M5 will replace this with the real editor + problem panel.
export default function Home() {
  const { user, logout } = useAuth();
  if (!user) return null;
  return (
    <div className="home">
      <header className="home-header">
        <h1>CodeCoach</h1>
        <div className="home-user">
          <span>{user.email}</span>
          <button type="button" onClick={logout}>
            Log out
          </button>
        </div>
      </header>
      <main>
        <p>
          You're in. The problem browser and editor land in M5 — for now this
          page just proves the auth flow works end-to-end.
        </p>
      </main>
    </div>
  );
}
