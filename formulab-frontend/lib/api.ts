import axios from "axios";
import Cookies from "js-cookie";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

const api = axios.create({ baseURL: API_URL, withCredentials: false });

api.interceptors.request.use((config) => {
  const token = Cookies.get("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    // Clave provisoria: hasta cambiarla solo se puede usar la pantalla de cambio de clave.
    if (err.response?.status === 403 && err.response?.data?.detail?.code === "password_change_required"
        && typeof window !== "undefined" && !window.location.pathname.startsWith("/cambiar-clave")) {
      window.location.href = "/cambiar-clave";
      return Promise.reject(err);
    }
    const isAuthCall = typeof err.config?.url === "string" && err.config.url.includes("/auth/");
    // Sin token (cookie vencida) FastAPI responde 403 "Not authenticated": se trata igual que un 401.
    const notAuthenticated = err.response?.status === 401
      || (err.response?.status === 403 && err.response?.data?.detail === "Not authenticated");
    if (notAuthenticated && !isAuthCall && !err.config?._retried) {
      const refresh = Cookies.get("refresh_token");
      if (refresh) {
        err.config._retried = true;
        try {
          // Una sola renovación compartida: el token de refresco es de un solo uso, así que
          // si varias peticiones lo renuevan a la vez, las demás fallan y la sesión se pierde.
          refreshing = refreshing ?? renewSession(refresh).finally(() => { refreshing = null; });
          const accessToken = await refreshing;
          err.config.headers.Authorization = `Bearer ${accessToken}`;
          return api(err.config);
        } catch (e) {
          if ((e as { _renewFailed?: boolean })?._renewFailed) endSession();
          else return Promise.reject(e);
        }
      } else {
        endSession();
      }
    }
    return Promise.reject(err);
  }
);

let refreshing: Promise<string> | null = null;

async function renewSession(refresh: string): Promise<string> {
  try {
    const { data } = await axios.post(`${API_URL}/auth/refresh`, { refresh_token: refresh });
    Cookies.set("access_token", data.access_token, { expires: 1 / 24, sameSite: "lax" });
    Cookies.set("refresh_token", data.refresh_token, { expires: 30, sameSite: "lax" });
    return data.access_token;
  } catch (e) {
    // Solo se cierra la sesión si el servidor rechazó el token; un fallo de red no debe expulsar al usuario.
    if (axios.isAxiosError(e) && e.response && (e.response.status === 401 || e.response.status === 403)) {
      throw Object.assign(new Error("session_expired"), { _renewFailed: true });
    }
    throw e;
  }
}

function endSession() {
  Cookies.remove("access_token");
  Cookies.remove("refresh_token");
  if (typeof window !== "undefined") {
    localStorage.removeItem("formulab_user");
    if (!window.location.pathname.startsWith("/login")) window.location.href = "/login";
  }
}

export default api;
