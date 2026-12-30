import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/space-grotesk/latin-700.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "./style.css";
import { initReplay } from "./replay.js";

initReplay(document.querySelector("#lab")).catch((error) => {
  document.querySelector("#flight-phase").textContent = "Replay unavailable";
  const message = document.querySelector("#lab-error");
  message.textContent = `The replay could not load. ${error.message}`;
  message.hidden = false;
});

const viewer = document.querySelector("#viewer");
function loadInspector() {
  import("./viewer.js").then(({ initViewer }) => initViewer(viewer)).catch(() => {
    document.querySelector("#viewer-hint").textContent = "The 3D inspector could not load.";
  });
}

if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    observer.disconnect();
    loadInspector();
  }, { rootMargin: "240px" });
  observer.observe(viewer);
} else {
  loadInspector();
}
