import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
const network = {
  host: "127.0.0.1",
  port: 5174,
  strictPort: true,
  proxy: { "/api": "http://127.0.0.1:8001", "/ready": "http://127.0.0.1:8001" },
};
export default defineConfig({
  plugins: [react(), tailwind()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: "chart-core",
              test: /echarts[\\/]lib[\\/](core|coord|component|model|view|util)/,
            },
            { name: "renderer", test: /zrender/ },
            { name: "charts", test: /echarts[\\/]lib[\\/]chart/ },
            { name: "react", test: /react-dom/ },
          ],
        },
      },
    },
  },
  server: network,
  preview: network,
});
