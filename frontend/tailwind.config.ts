import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        orion: { ink: "#07111f", panel: "#0d1b2c", line: "#1d3045", mint: "#6ce2b4", gold: "#e7bd75" }
      }
    }
  },
  plugins: []
};
export default config;
