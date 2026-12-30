/** @type {import('next').NextConfig} */
const backend = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig = {
  reactStrictMode: true,
  // Same-origin /api calls are proxied to the FastAPI backend. This keeps the
  // session cookie first-party (cookies work on Safari too) and removes CORS.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
