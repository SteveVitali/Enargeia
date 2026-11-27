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
    },
  },
  {
    // node:test unit tests only: Playwright's `test.describe(...)` and
    // `test.use(...)` in tests/browser/ are synchronous registrations.
    files: ["tests/unit/**/*.ts"],
    rules: {
      // The exemption above matches by name, so it also covers a subtest
      // (`t.test(...)`, a TestContext method of the same name). The parent
      // still waits for it before it ends, but the parent's code after the
      // call runs before the subtest finishes, so `void` is not safe either:
      // a subtest is awaited (ADR-100 §6).
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "ExpressionStatement > CallExpression[callee.type='MemberExpression'][callee.property.name=/^(test|describe|it|suite)$/]",
          message:
            "Await the subtest: the parent's later code would otherwise run before it finishes.",
        },
        {
          selector:
            "ExpressionStatement > UnaryExpression[operator='void'] > CallExpression[callee.type='MemberExpression'][callee.property.name=/^(test|describe|it|suite)$/]",
          message:
            "Await the subtest: `void` lets the parent's later code run before it finishes.",
        },
      ],
    },
  },
);
