import type { NextConfig } from "next";

// Em desenvolvimento, a API Python roda à parte (uv run uvicorn ...) e o Next repassa
// /api para ela. Na Vercel, quem faz isso é o vercel.json, antes de chegar ao Next.
const API_LOCAL = process.env.API_LOCAL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  async rewrites() {
    if (process.env.NODE_ENV !== "development") return [];
    return [{ source: "/api/:caminho*", destination: `${API_LOCAL}/api/:caminho*` }];
  },
};

export default nextConfig;
