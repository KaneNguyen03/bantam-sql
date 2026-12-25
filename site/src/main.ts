const app = document.querySelector<HTMLElement>("#app");

if (app) {
  const heading = document.createElement("h1");
  heading.textContent = "Bantam SQL";

  const status = document.createElement("p");
  status.textContent =
    "A small model that writes SQL, measured against large frontier models. Nothing is built yet.";

  app.replaceChildren(heading, status);
}
