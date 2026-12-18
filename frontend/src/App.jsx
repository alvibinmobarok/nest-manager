import { Suspense } from "react";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { PlugZap, ShieldAlert } from "lucide-react";
import { AuthProvider, RequireAuth, useAuth } from "./lib/auth";
import { publicRoutes, routes } from "./lib/registry";
import Layout from "./components/Layout";
import { Button, Empty, Loading, UiProvider } from "./components/ui";

function FullScreen({ children }) {
  return <div className="min-h-dvh grid place-items-center p-6">{children}</div>;
}

/** Waits for /api/auth/config and explains plainly when the API can't be reached. */
function Boot({ children }) {
  const { status, bootError, boot } = useAuth();
  if (status === "loading")
    return (
      <FullScreen>
        <Loading label="Starting NestManager" />
      </FullScreen>
    );
  if (status === "offline")
    return (
      <FullScreen>
        <div className="max-w-md text-center">
          <PlugZap className="size-8 mx-auto text-brass" aria-hidden />
          <h1 className="font-display text-3xl font-semibold mt-3">Unable to start NestManager</h1>
          <p className="text-ink-soft mt-2">
            {bootError?.message}
          </p>
          <Button className="mt-5" onClick={boot}>
            Try again
          </Button>
        </div>
      </FullScreen>
    );
  if (status === "misconfigured")
    return (
      <FullScreen>
        <div className="max-w-md text-center">
          <ShieldAlert className="size-8 mx-auto text-red" aria-hidden />
          <h1 className="font-display text-3xl font-semibold mt-3">Supabase sign-in isn't set up</h1>
          <p className="text-ink-soft mt-2">The server uses Supabase accounts, but this site has no VITE_SUPABASE_URL or publishable key. Add them to the frontend environment and rebuild.</p>
        </div>
      </FullScreen>
    );
  return children;
}

function NoAccess() {
  return (
    <Empty icon={ShieldAlert} title="Your account can't open this page" action={<Link className="underline font-medium" to="/">Go to your home page</Link>}>
      Ask the property manager if you think you need access.
    </Empty>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <UiProvider>
        <AuthProvider>
          <Boot>
            <Suspense fallback={<Loading />}>
              <Routes>
                {publicRoutes.map((r) => (
                  <Route key={r.path} path={r.path} element={r.element} />
                ))}
                <Route
                  element={
                    <RequireAuth>
                      <Layout />
                    </RequireAuth>
                  }
                >
                  {routes.map((r) => (
                    <Route
                      key={r.path}
                      path={r.path}
                      element={
                        r.roles ? (
                          <RequireAuth roles={r.roles} fallback={<NoAccess />}>
                            {r.element}
                          </RequireAuth>
                        ) : (
                          r.element
                        )
                      }
                    />
                  ))}
                </Route>
              </Routes>
            </Suspense>
          </Boot>
        </AuthProvider>
      </UiProvider>
    </BrowserRouter>
  );
}
