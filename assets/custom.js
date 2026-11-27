/* Améliore l'accessibilité clavier des lignes de messages rendues comme boutons. */
document.addEventListener("keydown", function (event) {
  if (event.key !== "Enter" && event.key !== " ") return;
  const row = event.target.closest('[role="button"][tabindex="0"]');
  if (!row) return;
  event.preventDefault();
  row.click();
});
