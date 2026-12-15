import { show } from "./viewer.js";
const options = {
  resolution: ["Steps per cell", 1, 3],
  roughness: ["Roughness (m)", 0, 1, 0.01],
  elevation: ["Elevation ×", 0, 5, 0.01],
  max_slope: ["Max slope (°)", 1, 70, 0.1],
  trench_depth: ["Trench depth (m)", 0, 6, 0.1],
  trench_width: ["Trench width (m)", 2, 10, 0.1],
  crater_depth: ["Crater depth (m)", 0, 10, 0.1],
  crater_diameter: ["Crater span (m)", 4, 60, 0.1],
  cover_height: ["Cover height (m)", 0.3, 5, 0.1],
  structure_density: ["Structure density", 0, 100],
  complexity: ["Complexity", 0, 2],
  triangle_budget: ["Triangles", 1, 2000000],
  object_budget: ["Objects", 1, 100000],
  player_radius: ["Player radius (m)", 0.1, 1.5, 0.01],
};
function settings(defaults) {
  for (const [name, value] of Object.entries(defaults)) {
    const [text, min, max, step = 1] = options[name];
    const input = document.createElement("input");
    Object.assign(input, {
      type: "number",
      name,
      value,
      min,
      max,
      step,
      required: true,
    });
    input.addEventListener("invalid", () => {
      input.closest("details").open = true;
    });
    const label = document.createElement("label");
    label.append(text, input);
    $(
      name.endsWith("budget") || name === "player_radius"
        ? "#limits"
        : "#geometry",
    ).append(label);
  }
}
const presets = window.presets;
const $ = (selector) => document.querySelector(selector);
const form = $("form"),
  fields = form.elements,
  size = $("#size");
for (const [name, [w, h]] of Object.entries(presets)) {
  size.add(
    new Option(
      name[0].toUpperCase() + name.slice(1) + " · " + w + " × " + h,
      name,
    ),
  );
}
size.add(new Option("Custom", "custom"));
function laneLimit() {
  fields.lanes.max = 1 + Math.floor((fields.height.value - 13) / 7);
}
size.onchange = () => {
  if (size.value === "custom") return;
  [fields.width.value, fields.height.value] = presets[size.value];
  laneLimit();
  fields.lanes.value = Math.min(fields.lanes.value, fields.lanes.max);
};
size.value = "medium";
size.onchange();
fields.width.oninput = fields.height.oninput = () => {
  size.value = "custom";
  laneLimit();
};
for (const slider of form.querySelectorAll("[type=range]")) {
  slider.oninput = () => (slider.previousElementSibling.value = slider.value);
  slider.oninput();
}
function download(id, data, type, stem) {
  const a = $("#" + id);
  if (a.href) URL.revokeObjectURL(a.href);
  a.href = URL.createObjectURL(new Blob([data], { type }));
  a.download = stem + "." + id;
  return a.href;
}
$("#randomize").onclick = () => {
  fields.seed.value = crypto.getRandomValues(new Uint32Array(1))[0];
  form.requestSubmit();
};
form.onsubmit = async (event) => {
  event.preventDefault();
  if ($("button[type=submit]").disabled) return;
  $("#status").classList.remove("warning");
  const query = new URLSearchParams(new FormData(form));
  form.querySelectorAll("button").forEach((b) => (b.disabled = true));
  $("#message").textContent = "";
  $("#status").textContent = "Generating…";
  try {
    const response = await fetch("/layout?" + query);
    if (!response.ok) throw Error(await response.text());
    const { layout: m, svg, metadata, glb } = await response.json();
    const buffer = Uint8Array.from(atob(glb), (c) => c.charCodeAt(0)).buffer;
    await show(buffer, metadata);
    const stem = m.profile + "-" + m.seed;
    download("glb", buffer, "model/gltf-binary", stem);
    download("meta", JSON.stringify(metadata), "application/json", stem);
    $("#meta").download = stem + ".metadata.json";
    $("#obj").href = "/obj?" + query;
    $("#obj").download = stem + ".zip";
    $("#downloads").hidden = false;
    download("json", JSON.stringify(m), "application/json", stem);
    $("img").src = download("svg", svg, "image/svg+xml", stem);
    $("#title").textContent = m.profile.toUpperCase() + " / " + m.seed;
    $("#stats").textContent =
      m.width +
      " × " +
      m.height_cells +
      " cells · " +
      m.config.lanes +
      " lanes · " +
      (m.config.symmetric ? "Symmetric" : "Asymmetric");
    const checks = [
      ...Object.entries(m.checks),
      ...Object.entries(metadata.checks),
    ];
    const failed = checks.filter(([, passed]) => !passed).map(([name]) => name);
    $("#status").classList.toggle("warning", !!failed.length);
    $("#status").textContent = failed.length
      ? "Review required · " + failed.join(", ")
      : "✓ " + checks.length + " checks passed";
    if (matchMedia("(max-width:790px)").matches && scrollY > 0)
      $("section").scrollIntoView();
  } catch (error) {
    $("#message").textContent = error.message;
    $("#status").textContent = "Generation failed";
  } finally {
    form.querySelectorAll("button").forEach((b) => (b.disabled = false));
  }
};

try {
  $("#randomize").disabled = true;
  const response = await fetch("/options");
  if (!response.ok) throw Error(await response.text());
  settings(await response.json());
  form.querySelectorAll("button").forEach((b) => (b.disabled = false));
  form.requestSubmit();
} catch (error) {
  $("#status").textContent = "Settings unavailable";
  $("#message").textContent = error.message;
}
