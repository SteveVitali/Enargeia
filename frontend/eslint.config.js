import tseslint from "typescript-eslint";
export default tseslint.config(
  ...tseslint.configs.recommended,
  {
    files: ["**/*.ts", "**/*.tsx"],
    rules: { "@typescript-eslint/no-explicit-any": "error" },
  },
  {
    // Type-aware: a test must await, return or explicitly `void` each promise.
    files: ["tests/**/*.ts"],
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      "@typescript-eslint/no-floating-promises": [
        "error",
        {
          // node:test registers each test; the runner awaits it.
          allowForKnownSafeCalls: [
            {
              from: "package",
              package: "node:test",
              name: ["test", "describe", "it", "suite"],
            },
          ],
        },
      ],
      // The exemption above matches by name, so it also covers a subtest
      // (`t.test(...)`, a TestContext method of the same name), which the
      // runner does not await for its parent. A subtest is awaited or `void`ed.
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "ExpressionStatement > CallExpression[callee.type='MemberExpression'][callee.property.name=/^(test|describe|it|suite)$/]",
          message:
            "Await the subtest (or `void` it explicitly): only module-level node:test registrations are known safe.",
        },
      ],
    },
  },
);
