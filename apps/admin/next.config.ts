import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  transpilePackages: ["@prayerpath/api-client", "@prayerpath/auth"],
};

export default config;
