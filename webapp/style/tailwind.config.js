// Tailwind for the static web build (webapp/build.py), compiled once instead of
// by the cdn.tailwindcss.com script in every visitor's browser. Default theme,
// as the CDN used. Regenerate after any class change in the GUI:
//   npx -y tailwindcss@3.4.17 -c webapp/style/tailwind.config.js -i webapp/style/tailwind.in.css -o webapp/style/tailwind.css --minify
module.exports = {
  content: [
    "./standpoint/webgui.py",
    "./standpoint/*.py",
    "./standpoint/i18n/**/*.json",
    "./webapp/backend-pyodide.js",
    "./webapp/*.py",
  ],
};
