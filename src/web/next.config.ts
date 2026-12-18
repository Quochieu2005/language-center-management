import type { NextConfig } from "next";

// Origins (host names, no scheme/port) allowed to load dev resources when the
// app is opened from another machine, e.g. DEV_ALLOWED_ORIGINS=10.0.0.5. Set it
// in .env.local, which is not committed.
const allowedDevOrigins = (process.env.DEV_ALLOWED_ORIGINS ?? "")
  .split(",")
  .map((origin) => origin.trim())
  .filter(Boolean);

const nextConfig: NextConfig = {
  // Keep Cache Components disabled: Ant Design's SSR style registry creates
  // runtime IDs while rendering, which the prerender cache rejects.
  allowedDevOrigins,
};

export default nextConfig;
