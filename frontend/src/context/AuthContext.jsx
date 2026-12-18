import { createContext, useContext, useState, useEffect } from "react";
import { adminLogin, adminMe } from "../api/adminApi.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("civicshield_token");
    if (token) {
      adminMe()
        .then((data) => {
          setUser(data);
        })
        .catch(() => {
          localStorage.removeItem("civicshield_token");
          setUser(null);
        })
        .finally(() => {
          setLoading(false);
        });
    } else {
      setLoading(false);
    }
  }, []);

  async function login(email, password) {
    const tokenResponse = await adminLogin(email, password);
    localStorage.setItem("civicshield_token", tokenResponse.access_token);
    try {
      const admin = await adminMe();
      setUser(admin);
      return admin;
    } catch (error) {
      localStorage.removeItem("civicshield_token");
      setUser(null);
      throw error;
    }
  }

  function logout() {
    localStorage.removeItem("civicshield_token");
    setUser(null);
  }

  const value = {
    user,
    loading,
    isAuthenticated: !!user,
    login,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
