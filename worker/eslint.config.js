import ts from "typescript-eslint";
export default [
  ...ts.configs.recommended,
  {
    rules: {
      "no-constant-condition": "error",
      "no-debugger": "error",
      "no-eval": "error",
    },
  },
];
