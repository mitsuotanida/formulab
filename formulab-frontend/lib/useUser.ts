"use client";
import { useEffect, useState } from "react";
import { getStoredUser, type User } from "@/lib/auth";

/** Usuario guardado en el navegador. Es null en el primer render (evita desajustes de hidratación). */
export function useStoredUser(): User | null {
  const [user, setUser] = useState<User | null>(null);
  useEffect(() => {
    const sync = () => setUser(getStoredUser());
    sync();
    window.addEventListener("formulab:user", sync);
    return () => window.removeEventListener("formulab:user", sync);
  }, []);
  return user;
}
