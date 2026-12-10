/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  env: {
    // URL de la API: se define en Vercel (Settings → Environment Variables → NEXT_PUBLIC_API_URL).
    // En local, por defecto apunta al backend en localhost.
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1",
  },
};

module.exports = nextConfig;
