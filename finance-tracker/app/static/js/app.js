// Confirmação de exclusão sem scripts inline (compatível com CSP estrita).
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (evento) => {
      const mensagem = form.getAttribute("data-confirm");
      if (mensagem && !window.confirm(mensagem)) {
        evento.preventDefault();
      }
    });
  });
});
