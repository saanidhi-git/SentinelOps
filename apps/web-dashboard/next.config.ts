import type { NextConfig } from "next";

const config: NextConfig = {
  // Everything the server needs in one folder, for a small Docker image.
  output: "standalone",
  outputFileTracingRoot: __dirname,
  poweredByHeader: false,
  // Do not write files for AI tools into this folder.
  agentRules: false,
  experimental: { agentUpgrade: false },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "same-origin" },
          // Nobody may put the approve button inside their own page.
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
        ],
      },
    ];
  },
};

export default config;
