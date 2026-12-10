import js from "@eslint/js";
import globals from "globals";

export default [
  {
    ignores: [
      ".venv/**",
      "app/static/dist/**",
      "node_modules/**",
      "Legacy/**",
      "Grundfos_Design_Manual/**",
    ],
  },
  js.configs.recommended,
  {
    files: ["frontend/**/*.js", "*.config.js"],
    languageOptions: {
      ecmaVersion: "latest",
      globals: {
        ...globals.browser,
        ...globals.node,
      },
      sourceType: "module",
    },
  },
];
