import { useState, useEffect } from "react";
import { logoutUser } from "../api";
import { AuthContext } from "./AuthContextInternal";
import { resetLiveLogSocket } from "../components/liveLogSocket";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(localStorage.getItem("cm_token"));
  const [user, setUser] = useState(localStorage.getItem("cm_user"));
  const [role, setRole] = useState(localStorage.getItem("cm_role") || "user");
  const [permissions, setPermissions] = useState(
    JSON.parse(localStorage.getItem("cm_permissions") || "[]"),
  );
  const [onboarded, setOnboarded] = useState(
    localStorage.getItem("cm_onboarded") === "1",
  );
  const [theme, setTheme] = useState(
    localStorage.getItem("cm_theme") || "dark",
  );
  const loading = false;

  useEffect(() => {
    const syncFromStorage = () => {
      setToken(localStorage.getItem("cm_token"));
      setUser(localStorage.getItem("cm_user"));
      setRole(localStorage.getItem("cm_role") || "user");
      setPermissions(JSON.parse(localStorage.getItem("cm_permissions") || "[]"));
      setOnboarded(localStorage.getItem("cm_onboarded") === "1");
    };

    window.addEventListener("cm-auth-changed", syncFromStorage);
    return () => window.removeEventListener("cm-auth-changed", syncFromStorage);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("cm_theme", theme);
  }, [theme]);

  const login = (
    tok,
    username,
    userRole = "user",
    perms = [],
    isOnboarded = false,
  ) => {
    localStorage.setItem("cm_token", tok);
    localStorage.setItem("cm_user", username);
    localStorage.setItem("cm_role", userRole);
    localStorage.setItem("cm_permissions", JSON.stringify(perms));
    localStorage.setItem("cm_onboarded", isOnboarded ? "1" : "0");

    setToken(tok);
    setUser(username);
    setRole(userRole);
    setPermissions(perms);
    setOnboarded(isOnboarded);
    resetLiveLogSocket();
  };

  const logout = async () => {
    try {
      await logoutUser();
    } catch {
      /* ignore — token blacklist best effort */
    }
    resetLiveLogSocket();
    localStorage.removeItem("cm_token");
    localStorage.removeItem("cm_user");
    localStorage.removeItem("cm_role");
    localStorage.removeItem("cm_permissions");
    localStorage.removeItem("cm_onboarded");

    setToken(null);
    setUser(null);
    setRole("user");
    setPermissions([]);
    setOnboarded(false);
    window.dispatchEvent(new Event("cm-auth-changed"));
  };

  const markOnboarded = () => {
    localStorage.setItem("cm_onboarded", "1");
    setOnboarded(true);
  };

  const can = (permission) => permissions.includes(permission);
  const toggleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        role,
        permissions,
        can,
        onboarded,
        markOnboarded,
        login,
        logout,
        loading,
        theme,
        toggleTheme,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
