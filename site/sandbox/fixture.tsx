// Optional artwork capture only. Use the actual Zerus cards and package reader
// with synthetic projections and an in-browser replacement for native IPC.
import { mockIPC } from "@tauri-apps/api/mocks";
import { render } from "solid-js/web";
import "./src/ui/styles/base.css";
import "./src/ui/styles/app.css";
import "./src/ui/styles/detail.css";
import { applySkin, skin } from "./src/skin/runtime";
import { settingsReady } from "./src/store/settings";
import { applyBatch } from "./src/store/catalog";
import { emptyBatch } from "./src/types";
import { activityHistogram, activityBreakdown } from "./src/extensions/activityBreakdown";
import { useInspectorPackages } from "./src/extensions/inspectorPackages";
import { OverviewMetrics } from "./src/ui/screens/OverviewMetrics";
import { PackageProgress, PackageSubagents } from "./src/ui/sessions/SessionPackageCards";
import { PackageActivity } from "./src/ui/sessions/PackageActivity";
import { PackageGroups } from "./src/ui/sessions/PackageGroups";
import catalog from "./catalog.json";

async function mount() {
  await settingsReady;
  applySkin(skin());
  const item = catalog.entries.find(e => e.manifest.id === location.hash.slice(1))!;
  const { manifest, digest } = item;
  mockIPC((command, data) => {
    switch (command) {
      case "plugin:event|listen": return data.handler;
      case "plugin:event|unlisten": return;
      case "extension_packages_list":
        return {revision: 1, packages: [{manifest, digest, enabled: true, source: "local", previous: null}]};
      default: throw new Error(command);
    }
  });
  applyBatch({...emptyBatch(), computers: [{computer: "", status: "live", attempt: 0}]});
  const events = [
    ...Array(37).fill(["PreToolUse", "PostToolUse"]).flat(),
    ...Array(2).fill(["PreToolUse", "PostToolUseFailure"]).flat(),
    ...Array(6).fill("UserPromptSubmit"), ...Array(12).fill("AgentMessage"), "Stop",
  ];
  const histogram = activityHistogram(events.length, i => events[i]);
  render(() => {
    const cards = useInspectorPackages();
    return <main class="insp-body">
      <PackageSubagents sources={cards()["package-subagents"]} read={() => ({working: 3, attention: 1, total: 6})} />
      <PackageActivity sources={cards()["package-activity"]} read={() => activityBreakdown(histogram)} />
      <PackageProgress sources={cards()["package-progress"]}
        read={() => ({done: 8, working: 1, pending: 3, total: 12, partial: false})} />
      <PackageGroups sources={cards()["package-groups"]} read={() => histogram} />
      <OverviewMetrics stats={() => ({active: 9, all: 32, attention: 1, offline: 0})} />
    </main>;
  }, document.body);
}
void mount();
