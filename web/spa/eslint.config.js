// ESLint flat config (11-web.md 7-8): TypeScript, React hooks and jsx-a11y.
import js from "@eslint/js";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage", "node_modules", "src/types"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  jsxA11y.flatConfigs.recommended,
  reactHooks.configs.flat.recommended,
  {
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    rules: {
      // 11-web.md 8: no raw HTML injection anywhere in the SPA.
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: "Raw HTML is not allowed (11-web.md 8).",
        },
        {
          selector: "MemberExpression[property.name=/^(innerHTML|outerHTML)$/]",
          message: "Raw HTML is not allowed (11-web.md 8).",
        },
      ],
      "no-restricted-globals": ["error", "localStorage"],
    },
  },
  {
    // Tests read innerHTML to prove nothing raw got through.
    files: ["tests/**"],
    rules: { "no-restricted-syntax": "off" },
  },
);
