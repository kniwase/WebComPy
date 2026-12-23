// @ts-check
/** @type {import("@stryker-mutator/api/core").StrykerOptions} */
export default {
  testRunner: "vitest",
  vitest: {
    configFile: "vitest.config.ts",
    related: true,
  },
  coverageAnalysis: "off",
  mutate: ["src/**/*.ts", "!src/**/*.d.ts"],
  reporters: ["progress", "clear-text", "json"],
  jsonReporter: {
    fileName: "reports/mutation/mutation.json",
  },
  thresholds: {
    high: 80,
    low: 60,
    break: null,
  },
  concurrency: "50%",
};
