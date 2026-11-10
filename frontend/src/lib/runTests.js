// One isolated file at a time; Node old space is not an aggregate memory limit.
import { spawnSync } from "node:child_process";
const files = [
  "./expertCriterion.test.js",
  "./expertCriterionPanel.test.js",
  "./committeeArchive.test.js",
  "./arrhythmiaOverlay.test.js",
  "./arrhythmiaVisibility.test.js",
  "./ownV3Inference.test.js",
  "./v3Cadence.test.js",
  "./v3Contexts.test.js",
  "./v3ReplayEof.test.js",
  "./ownInference.test.js",
  "./mitbihDemo.test.js",
  "./mitbihDemoCases.test.js",
  "./mitbihLibrary.test.js",
  "./mitbihLibrarySelector.test.js",
  "./inferencePresentation.test.js",
  "./signalHierarchy.test.js",
  "./heartRatePresentation.test.js",
  "./fcVisualRetention.test.js",
  "./fcVisualRetentionHook.test.js",
  "./monitorPresentation.test.js",
  "./replaySourceControls.test.js",
  "./analyticalIdentity.test.js",
  "./inferenceClient.test.js",
  "./inferenceServiceStatus.test.js",
  "./referenceReplayClock.test.js",
  "./issue142Mode.test.js",
  "./analyticalConsumer.test.js",
  "./ecgIngestion.test.js",
  "./ecgAnalyticalPipeline.test.js",
  "./ecgHooksIntegration.test.js",
  "./ecgCaptureSelection.test.js",
  "./ecgCsv.test.js",
  "./ecgStatus.test.js",
  "./ecgUiPolicy.test.js",
  "./ecgCore.test.js",
  "./signalObservation.test.js",
  "./pulseEvidence.test.js",
  "./eventPresentation.test.js"
];
for (const file of files) {
  const result = spawnSync(process.execPath, ["--max-old-space-size=1024", "--test", "--test-concurrency=1", new URL(file, import.meta.url).pathname], { stdio: "inherit", timeout: 120000 });
  if (result.error || result.status !== 0) { console.error("Failed file:", file, result.error?.message || result.signal || result.status); process.exit(1); }
}
